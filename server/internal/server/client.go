package server

import (
	"context"
	"errors"
	"log"
	"math"
	"net/http"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/trace"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/rate"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// rttPingInterval is how often the server sends its own WebSocket-level
// ping control frame to measure this connection's RTT. This is distinct
// from the app-level ping/pong (PROTOCOL.md MsgPing/MsgPong): that pair
// carries a client-local clock the server only echoes, so it cannot be used
// as the server's own RTT measurement (PROTOCOL.md "fire" — rewind is
// bounded by "the server's own smoothed RTT/2 ... never a client value").
const rttPingInterval = 3 * time.Second

// rttSmoothing is the EWMA weight given to each new RTT sample (1/n).
const rttSmoothing = 5

// entity is one body in the world. The connection's input moves this
// entity — a lookup, not an identity: in M1 it is the player's own body,
// and from M2 a player in a pilot seat drives the vehicle instead.
type entity struct {
	ID   uint32
	Name string
	// Body is a character's model + gender id from its row ("" for a
	// guest). Not on the wire yet (Phase 16 PR B).
	Body string
	// Hair is a character's hair piece id from its row ("" for a guest);
	// it goes out as a `worn` event, slot hair, after each spawn (lookFrames).
	Hair string
	// Skin and Suit are a character's palette ids ("" for a guest), slots
	// skin and suit beside hair (Phase 21).
	Skin     string
	Suit     string
	Faction  string // beside them, slot faction: a guest's too (factions.go)
	Lamp     string // slot lamp: lampOn, or nothing (lamps.go)
	State    sim.State
	PrevLook sim.Vec

	Health int // current hit points (PROTOCOL "health"); players are not
	// damageable in Phase 2 (GDD "Health and damage"), so this only ever
	// reflects the def's max_health.

	// Ephemeral per-connection weapon state (docs/PROTOCOL.md "fire").
	// Not persisted: store.Player carries no magazine/reserve field yet
	// (internal/server/cmd.go, OpReload).
	EquippedWeapon string // last primary item id observed, to detect a re-equip
	Magazine       int
	Paid           int       // how many of them came out of the bag: only those go back into it
	PaidItem       string    // and what they are
	LastFireTick   uint32    // tick of the last accepted shot (0 = never fired)
	FiringTick     uint32    // tick a shot last resolved, for the snapshot's firing flag
	LastSwingTick  uint32    // tick+1 of the last accepted melee swing (0 = never)
	Bloom          sim.Bloom // cone-of-fire growth (Phase 28); reset on a weapon switch
	ReloadUntil    uint32    // Phase 32: the tick a reload ends; shots before it are dropped
	SwapUntil      uint32    // the tick another weapon is up: shots and swings before it are dropped (docs/MOVES.md "Weapon swap")
}

// msg is one outbound frame on the client's outbound queue.
type msg struct {
	data   []byte
	pooled bool // data came from the server's snapPool
	// replay is what a joiner is told of the world, written in order; data is
	// unused. One entry whatever the size of the world: a frame each
	// overflowed the queue and killed the joiner at about 26 players online.
	replay [][]byte
}

// client is one WebSocket connection and the entity it drives.
type client struct {
	taken *mesh.Taken // the character as the database gave it to this host (mesh.go); reader only
	// elsewhere is its vehicles in other places, as the database last said;
	// not known until the first look (mesh.go, meshNews). Under s.mu.
	elsewhere                 []vehicleRow
	elsewhereKnown, newsAsked bool
	seatToken                 string
	replay                    bool
	training                  *trainingRoom
	landing                   *sim.State // reserved until public spawn, under server.mu
	deployed                  bool       // reader only
	// session is the join span's context: cmd spans hang off it, so one
	// trace in Tempo is one player session (join, then its commands).
	session context.Context

	// vitals is this player's health, death timer and regen state. Server-side
	// only: the client renders what the snapshot and events tell it, and never
	// decides it died (docs/GDD.md, "Player death and respawn").
	vitals sim.Vitals
	srv    *Server
	// link is the connection, nil while a mesh host keeps the body without
	// one (stream.go). Written under srv.mu.
	link   atomic.Pointer[link]
	hand   chan struct{} // closed when another connection takes the body over; under srv.mu
	ending bool          // it waited long enough and is being saved; under srv.mu
	id     uint32
	entity *entity      // nil until hello succeeds
	ident  *identity    // nil until hello succeeds
	rate   *rate.Bucket // nil until hello succeeds
	// chatRate is the chat line's own bucket (Phase 20), apart from rate
	// so a chatty player's shop cmds are unaffected. Nil until hello.
	chatRate *rate.Bucket

	input  atomic.Pointer[protocol.Input] // the input this tick applies (popInput)
	ackSeq atomic.Uint32                  // seq of the input last applied

	// wieldMelee is the hand `wield` picked: the melee slot's weapon when
	// true (heldItem). Per connection, never persisted: a join holds the gun.
	wieldMelee atomic.Bool

	// inQ holds inputs received but not yet applied, oldest first. One is
	// applied per tick, so two arriving inside one tick (network jitter)
	// both run instead of the earlier one vanishing -- which the client had
	// predicted, and then had to be corrected for.
	inMu sync.Mutex
	inQ  []protocol.Input

	// seatVehicle/seat are this body's occupancy (0 = on foot). Guarded by
	// srv.mu: written by board/disembark/freeSeat, read by the tick loop
	// and snapshotRows, all under the same lock.
	seatVehicle uint32
	seat        uint16

	// Who does nothing for long makes room for who waits (idle.go).
	active         atomic.Int64   // Unix ms of the last thing it did
	lastInput      protocol.Input // reader only
	lampTick       uint32         // when its lamp was switched last (lamps.go)
	warned, picked time.Time      // under srv.mu

	// sees is who of the far ones (sight.go) this player was told of; appeared
	// and vanished are those of this tick, for the snapshot; more: others are
	// near who were not told of yet. Guarded by srv.mu.
	sees               map[uint32]bool
	appeared, vanished []uint32
	more               bool
	lookedFrom         [3]float64

	// coming: let into the world, not in it yet (admit). Guarded by srv.mu.
	coming bool

	// Phase 10 party state, guarded by srv.mu like the seat fields.
	// pendingInvite is the entity id of the latest inviter (newest wins),
	// 0 when none.
	party         *party
	partyTold     []byte // the last roster sent, on a mesh host
	pendingInvite uint32
	// scoutTargets mirrors this player's active scout missions (mission id
	// → zone origin dir) for the once-a-second sweep. Guarded by srv.mu;
	// rebuilt by refreshScoutCache on every mission mutation.
	scoutTargets map[string][3]float64

	// Phase 11 skill accumulators, all guarded by srv.mu. Metre counters
	// are fed by the tick loop and drained by the once-a-second skill
	// sweep; xpPending batches awards between flushes; discovered mirrors
	// the persisted POI set; lastPos anchors the per-tick deltas.
	xpPending    map[string]int64
	sprintMeters float64
	driveMeters  float64
	flyMeters    float64
	discovered   map[string]bool
	lastPos      [3]float64
	hasLastPos   bool
	airborneAt   float64 // Time the pilot's ship left the ground, 0 grounded
	// sprintMult/driveMult/flightMult are the movement efficacy multipliers,
	// recomputed from levels at join and on every level-up so the step reads
	// them without touching the identity lock. 0 until set = the 1.0
	// identity (sim.effMult).
	sprintMult float64
	driveMult  float64
	flightMult float64
	// Phase 30 (gear.go), guarded by srv.mu: the armor per zone and the
	// carry state as of the identity generation gearGen, the wear owed to
	// worn instances (applied outside s.mu by the gear sweep), and the
	// shot / swing counters weapon wear is paid from.
	gear        sim.Protection
	carry       sim.Carry
	gearGen     uint64
	gearSent    bool
	gearLast    string // the last `gear` body sent, to skip repeats
	wearPending []sim.Wear
	deathWear   bool
	// Phase 31 (softdeath.go), guarded by srv.mu: the revive/execute this
	// player is channelling, and the tick their aggressor flag runs out.
	down           downChannel
	breach         breachState // breaking into a vehicle (locks.go)
	shownWork      string      // the channel everybody has been told of (acts.go)
	aggressorUntil uint32
	// outlawUntil is the same for who hurt a guest or one of their own faction: that
	// is no war, and the guards of their own capital hunt them too.
	outlawUntil uint32
	// fightUntil is the tick up to which a quit does not take the body along.
	fightUntil uint32
	// Its faction and standing (factions.go), guarded by srv.mu: the row follows
	// once a second. standOwed is what changed since it last did, and foeUntil the
	// tick until which a faction's guards hunt it.
	allies     store.Allegiance
	standOwed  map[string]int
	standDirty bool
	foeUntil   map[string]uint32
	// Whom it drags, and who drags it (drag.go). Guarded by srv.mu.
	drags, heldBy *client
	crawled       bool // it lay on its belly at its last step
	// usesPending: shots and swings owed to weapon instances' Uses (loop
	// defaults: the count lives on the instance, sim.UseUID), paid by the
	// gear sweep like wearPending.
	usesPending []sim.Use
	// lootExtra is
	// the extra-roll chance on a kill's loot table (Scavenging), and
	// lootExtraPOI the same inside a discovered POI (the Recon synergy).
	lootExtra    float64
	lootExtraPOI float64
	// respawnAt is the place on the frontier it chose to come back at (capture.go).
	respawnAt string
	chose     bool // said so, or that it wants none
	waited    int  // ticks its coming back has waited for that
	hauled    int  // cases sold that made no point of standing yet
	// lootCharm is the worn accessories' loot_extra (refreshGear).
	lootCharm float64
	// reconRange is Recon's discovery_range bonus (refreshSkillMults):
	// the discovery radius is scoutDiscoveryMeters × (1 + reconRange).
	reconRange float64
	// gather is the Phase 12 channel, guarded by srv.mu (gather.go).
	gather gatherState
	// craft is the Phase 22 craft channel, guarded by srv.mu (craft.go).
	craft craftState
	// pickup is the Phase 23 pick-up channel, guarded by srv.mu
	// (structures.go).
	pickup pickUpState
	// cooldowns is Phase 13's per-item ready-at map for `use`, guarded by
	// srv.mu; per connection, never persisted.
	cooldowns map[string]time.Time
	// buyback is what this connection sold, newest last, capped at
	// buybackMax (shop.go); guarded by srv.mu, never persisted — WoW's
	// rule: log out and the shop has moved it on.
	buyback []buybackEntry

	// cmdTicks records which input seq executed on which tick, for the last
	// rewind_max of ticks. A `fire` names the seq that was in effect when the
	// trigger was pulled (PROTOCOL.md "fire"), and this turns that name into
	// the server tick the shot was aimed on — the instant lag compensation
	// has to reconstruct. Written and read under the tick loop's own lock.
	cmdTicks [sim.HistoryTicks]cmdTick

	// Crossing to another host (travel.go, arrive.go). act is held over every
	// command; frozen drops them and keeps the body as it is while a crossing is
	// decided; moved (under srv.mu) says that another host has it.
	act        sync.Mutex
	frozen     atomic.Bool
	moved      bool
	fresh      bool             // it had no row before it joined
	arrivedAt  time.Time        // under srv.mu
	char       string           // its character's public id; set once, before it is published
	sat        *store.SafePlace // the vehicle and seat it signs in to again, nil on foot; under srv.mu
	shipPos    [3]float64       // the ship it sits in, or sat in last; under srv.mu
	shipQuat   [4]float64
	catchUp    int // waiting inputs that may be applied at once; under inMu
	catchUntil time.Time

	done chan struct{} // the body is leaving the world
	once sync.Once
}

// link is one WebSocket connection. A client has one for life, except behind
// a gateway, where the body can outlive it (stream.go).
type link struct {
	conn *websocket.Conn
	out  chan msg
	down chan struct{} // the writer stops
	once sync.Once
	last atomic.Int64 // Unix ns of the last frame that came in
	// delta: this client asked for snapshot_delta. told is the tick of the last
	// one it was sent, 0 after one that was dropped; tick loop only.
	delta bool
	told  uint32

	// Set for a gateway's stream: the character and epoch it was opened for.
	stream  bool
	room    string // how much of the place's room it may use (mesh.Room…)
	char    string
	epoch   int64
	travel  bool // the game can cross between hosts (?mesh=1)
	queue   bool // and wait in a line (?queue=1)
	pack    bool // and read a world file (?pack=1)
	war     bool // and knows of the supply war (?war=1)
	freight bool // and of the freight between the worlds (?freight=1)
	ahead   bool // opened before the character arrived

	rttMu      sync.Mutex
	rttEWMA    time.Duration
	pingSentAt time.Time
}

func newLink(conn *websocket.Conn, r *http.Request) *link {
	l := &link{conn: conn, delta: r.URL.Query().Get("delta") == "1", pack: r.URL.Query().Get("pack") == "1", war: r.URL.Query().Get("war") == "1", freight: r.URL.Query().Get("freight") == "1", out: make(chan msg, outQueue), down: make(chan struct{})}
	l.last.Store(time.Now().UnixNano())
	// Oversized frames are rejected with close code 1009 by the library
	// (PROTOCOL: max message size 64 KiB).
	conn.SetReadLimit(protocol.MaxMessageSize)
	conn.SetPongHandler(l.onPong)
	conn.SetReadDeadline(time.Now().Add(silentTimeout))
	return l
}

func (l *link) stop() { l.once.Do(func() { close(l.down) }) }

func (l *link) close() {
	l.stop()
	l.conn.Close()
}

// cmdTick is one slot of the seq-to-tick ring: the input seq that executed
// on `tick`. Slot zero of a fresh ring reads as tick 0, which no live tick
// ever is (s.tickNo pre-increments), so an unwritten slot never matches.
type cmdTick struct {
	tick uint32
	seq  uint16
}

const (
	// inputBacklog is the most inputs left waiting after a tick's pop. Each
	// one waiting is a tick (50 ms) of added input latency; past this the
	// oldest are dropped. Two absorbs ordinary jitter; a stall's burst is
	// shed instead of being played back late.
	inputBacklog = 2
	// inputQueueMax bounds the queue between ticks against a client that
	// floods inputs.
	inputQueueMax = 8
)

// pushInput queues one received input (reader goroutine).
func (c *client) pushInput(in protocol.Input) {
	c.inMu.Lock()
	c.inQ = append(c.inQ, in)
	limit := inputQueueMax
	if c.catchUp > 0 {
		limit += maxCatchUp
	}
	if n := len(c.inQ); n > limit {
		c.inQ = append(c.inQ[:0], c.inQ[n-limit:]...)
	}
	c.inMu.Unlock()
}

// popInput makes the oldest queued input the one this tick applies. With
// nothing queued the previous input holds, as before.
func (c *client) popInput() {
	c.inMu.Lock()
	defer c.inMu.Unlock()
	if len(c.inQ) == 0 {
		return
	}
	in := c.inQ[0]
	c.inQ = append(c.inQ[:0], c.inQ[1:]...)
	if n := len(c.inQ); n > inputBacklog && c.catchUp == 0 {
		c.inQ = append(c.inQ[:0], c.inQ[n-inputBacklog:]...)
	}
	c.input.Store(&in)
	c.ackSeq.Store(uint32(in.Seq))
}

// recordCmdTick notes that this tick executed the currently-held input.
// Called from step(), i.e. once per client per tick, under the tick lock.
func (c *client) recordCmdTick(tick uint32) {
	seq := uint16(c.ackSeq.Load())
	c.cmdTicks[int(tick)%sim.HistoryTicks] = cmdTick{tick: tick, seq: seq}
}

// commandTick returns the EARLIEST tick within rewind_max that executed
// `seq`, and whether it was found.
//
// Earliest, not latest: a client sending inputs slower than the tick rate
// has one seq re-applied over several ticks, and the shot was aimed on the
// first of them — the frame that first showed the client the world it
// decided to shoot at. Taking the latest would quietly shorten the rewind
// by however long the client's input gap happened to be.
func (c *client) commandTick(seq uint16) (uint32, bool) {
	var best uint32
	found := false
	for _, s := range c.cmdTicks {
		if s.tick == 0 || s.seq != seq {
			continue
		}
		if !found || s.tick < best {
			best, found = s.tick, true
		}
	}
	return best, found
}

// step advances this client's entity by one tick with its latest input,
// against the shared static colliders (docs/PROTOCOL.md "colliders") so the
// server's own movement resolves against the exact geometry it ships to
// clients.
func (c *client) step(t *terrain.Field, colliders []protocol.Collider) {
	var in sim.Input
	if w := c.input.Load(); w != nil {
		in = sim.Input{
			MoveX:      float64(w.MoveX),
			MoveY:      float64(w.MoveY),
			Look:       sim.Vec{float64(w.LookDir[0]), float64(w.LookDir[1]), float64(w.LookDir[2])},
			ActionMask: w.ActionMask,
			SprintMult: c.sprintMultWithArmor(),
			Load:       c.carry.Load,
		}
		switch {
		case c.incapacitated():
			in.Load, in.Look = sim.LoadPinned, sim.Vec{} // looking about does not turn it
		case c.vitals.Downed():
			in.Load = sim.LoadDowned // Phase 31: crawl (the client predicts it from its own flag)
		case c.drags != nil && in.Load != sim.LoadPinned:
			in.Load = sim.LoadDrag
		}
	}
	if c.vitals.Dead() {
		in.ActionMask &^= sim.ActionCrouch | sim.ActionRoll
		c.entity.State.EndMove()
	}
	if c.crawled && c.incapacitated() {
		c.entity.State.Facing = c.entity.State.Facing.Scale(-1) // from the belly to the back, its head where it was
		c.entity.PrevLook = c.entity.State.Facing
	}
	c.crawled = c.vitals.Downed() && !c.incapacitated()
	// Colliders whether or not input has arrived: a body that has not sent
	// an input yet still gets shoved out of a rover parked on it.
	in.Colliders = colliders
	c.entity.PrevLook = sim.Step(&c.entity.State, in, c.entity.PrevLook, t, sim.DT)
}

// lookDir is the last raw look direction this connection sent (normalized),
// falling back to the entity's held facing before any input has arrived.
// Used for the fire-adjacent interaction re-check (cmdWorld.Look) and for
// the snapshot's pitch_q.
func (c *client) lookDir() sim.Vec {
	look := c.entity.State.Facing
	if w := c.input.Load(); w != nil {
		l := sim.Vec{float64(w.LookDir[0]), float64(w.LookDir[1]), float64(w.LookDir[2])}
		if l.Len() > 1e-9 {
			look = terrain.Normalize(l)
		}
	}
	return look
}

// flags computes the snapshot entity row's flags byte (PROTOCOL.md "flags
// bits") from server-truth state: grounded/sprinting from movement, dead
// from health, firing when a shot resolved on this exact tick.
func (c *client) flags(tick uint32) uint8 {
	var f uint8
	if c.entity.State.Grounded {
		f |= protocol.FlagGrounded
	}
	if w := c.input.Load(); w != nil && w.ActionMask&protocol.ActionSprint != 0 && w.ActionMask&protocol.ActionAim == 0 && !c.vitals.Downed() && c.entity.State.Move == sim.MoveNone && !c.entity.State.Swims() {
		f |= protocol.FlagSprinting // aim wins over sprint (Phase 28); a downed body crawls
	}
	if c.seat == 0 && !c.vitals.Downed() && !c.vitals.Dead() {
		f |= c.entity.State.MoveFlags()
		if c.drags != nil {
			f |= protocol.FlagDragging
		}
	}
	switch {
	case c.vitals.Downed():
		f |= protocol.FlagDowned // Phase 31: health 0, not dead
		if c.incapacitated() {
			f |= protocol.FlagIncap
		}
		if c.heldBy != nil {
			f |= protocol.FlagHeld
		}
	case c.entity.Health <= 0:
		f |= protocol.FlagDead
	}
	if c.entity.FiringTick == tick {
		f |= protocol.FlagFiring
	}
	return f
}

// pitchQ computes the snapshot entity row's pitch_q (PROTOCOL.md "pitch_q"):
// the look direction's angle off the local tangent plane, quantised to
// [-127, 127]. Visual only — hit resolution never reads it.
func (c *client) pitchQ() int8 {
	return pitchQOf(terrain.Normalize(c.entity.State.Pos), c.lookDir())
}

// pitchQOf is dir's angle over the plane square to up, as pitch_q. Both unit.
func pitchQOf(up, dir sim.Vec) int8 {
	pitch := math.Asin(min(max(up.Dot(dir), -1), 1))
	return int8(math.Round(pitch / (math.Pi / 2) * 127))
}

// onPong is the WebSocket-level pong handler: it closes out this
// connection's own RTT measurement (see rttPingInterval) and folds it into
// an EWMA. Called on the connection's read goroutine per gorilla/websocket.
func (l *link) onPong(string) error {
	l.rttMu.Lock()
	defer l.rttMu.Unlock()
	if l.pingSentAt.IsZero() {
		return nil
	}
	sample := time.Since(l.pingSentAt)
	l.pingSentAt = time.Time{}
	rttSeconds.Observe(sample.Seconds())
	if l.rttEWMA == 0 {
		l.rttEWMA = sample
	} else {
		l.rttEWMA += (sample - l.rttEWMA) / rttSmoothing
	}
	return nil
}

// rewindTicks is this connection's smoothed RTT/2, expressed in ticks and
// clamped to [0, sim.HistoryTicks] (docs/PROTOCOL.md "fire": "Rewind is
// bounded by the server's measurement, not the client's claim").
// rewindTicks is how far back from `now` a shot naming input `seq` must be
// resolved, so it hits what the shooter's screen was showing.
//
// Walk one shot along a single timeline. The client fires at t, displaying
// remote entities at t - interp_delay, because every client renders that far
// behind the simulation clock (GDD "Lag compensation"). The shot reaches the
// server one one-way trip later, at t + L, which is `now`. So the instant to
// reconstruct is interp_delay + L behind `now`:
//
//	rewind_ticks = staleness(seq) + L + interp_ticks
//
// `staleness` is normally zero — a client sends the input and the shot
// together, so the named seq is the one just executed. It is non-zero when
// the client pulled the trigger against an OLDER input than the server has
// since run, and then it is exactly the extra distance into the past that
// the shooter's screen was showing. That is what `seq` buys over RTT alone
// (PROTOCOL.md "fire": seq, "with the server's own RTT measurement, tells
// the server how far to rewind" — both terms, not either one).
//
// The rule this replaces was L alone, with neither the render offset nor
// the staleness. It landed on the target's PRESENT position rather than the
// past the client fired at: 0/8 hits on a moving NPC where aiming at the
// live position scored 8/8 (docs/QA-STATUS.md, C14).
//
// A client cannot buy rewind by naming an old seq. commandTick only matches
// ticks the SERVER chose to run that seq on, and the total is clamped to
// rewind_max — so the most a lie achieves is the clamp, which is the bound
// PROTOCOL.md promises ("bounded by the server's measurement, not the
// client's claim").
func (c *client) rewindTicks(now uint32, seq uint16) int {
	staleness := 0
	if at, ok := c.commandTick(seq); ok && at <= now {
		staleness = int(now - at)
	}
	return clampRewind(staleness + c.oneWayTicks() + sim.InterpTicks)
}

// oneWayTicks is L: half the smoothed round trip, in whole ticks. Half,
// because what is being undone is the single trip the shot made from the
// client to here.
func (c *client) oneWayTicks() int {
	l := c.link.Load()
	if l == nil {
		return 0
	}
	l.rttMu.Lock()
	rtt := l.rttEWMA
	l.rttMu.Unlock()
	sec := rtt.Seconds() / 2
	if sec < 0 {
		sec = 0
	}
	return int(math.Round(sec * sim.TickHz))
}

// clampRewind holds a rewind inside [0, rewind_max]. rewind_max is the
// history ring's length, so a value past it names a tick the ring has
// already overwritten.
func clampRewind(ticks int) int {
	if ticks < 0 {
		return 0
	}
	if ticks > sim.HistoryTicks {
		return sim.HistoryTicks
	}
	return ticks
}

// reader is the connection's inbound loop: it dispatches protocol messages
// and enforces the 10 s silence rule via the read deadline.
func (c *client) reader(l *link) {
	quit := false // the player left; false: the connection was lost
	var acting *client
	acted := func() {
		if acting != nil {
			acting.act.Unlock()
			acting = nil
		}
	}
	defer func() {
		acted()
		if l.stream && !c.outlive(l, quit) {
			return // another connection has the body
		}
		c.teardown()
		// Only the reader owns the room. Flush before another login can
		// acquire this seat, including after an abrupt socket close.
		if r := c.training; r != nil && r.poseDirty {
			if !r.save(c, r.state) {
				log.Printf("station: could not persist final position")
			}
		}
		if c.taken != nil && c.ident == nil { // the join ended between the two
			c.srv.releaseUnsaved(c.seatToken, c.taken.Character)
			c.srv.meshForget(c.seatToken, nil)
		}
		c.freeLogin()
	}()
	frames := rate.Frames(time.Now())
	for {
		acted()
		_, data, err := l.conn.ReadMessage()
		if err != nil {
			var ce *websocket.CloseError
			quit = errors.As(err, &ce) && ce.Code != websocket.CloseAbnormalClosure
			return
		}
		if !frames.Allow(time.Now()) {
			c.closeCode(websocket.CloseProtocolError)
			return
		}
		l.last.Store(time.Now().UnixNano())
		l.conn.SetReadDeadline(time.Now().Add(silentTimeout))
		if l.ahead { // the arrival gave c its character under this lock
			c.srv.mu.Lock()
			l.ahead = false
			c.srv.mu.Unlock()
		}
		typ, payload, err := protocol.DecodeFrame(data)
		if err != nil {
			c.closeCode(websocket.CloseProtocolError)
			return
		}
		if c.training != nil {
			idle := c.srv.stationTimeout
			if idle == 0 {
				idle = trainingIdle
			}
			now := c.srv.stationNow()
			if now.Sub(c.training.active) >= idle {
				c.refuse()
				return
			}
			if typ != protocol.MsgPing {
				if typ != protocol.MsgStation || !c.training.handle(c, payload, now) {
					c.fail()
					return
				}
				continue
			}
		}
		if typ != protocol.MsgPing && typ != protocol.MsgInput && !c.srv.awaitLive(c) {
			return
		}
		switch typ {
		case protocol.MsgFire, protocol.MsgCmd, protocol.MsgBoard, protocol.MsgDisembark:
			c.stir()
			acting = c
			c.act.Lock()
			if c.frozen.Load() {
				continue // the gateway drops them too, once it knows
			}
		}
		switch typ {
		case protocol.MsgStation:
			// A second click or movement can already be in flight at boarding.
			if !c.deployed {
				c.fail()
				return
			}
		case protocol.MsgHello:
			h, err := protocol.DecodeHello(payload)
			if err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			if c.srv.pack != nil && !l.pack { // a game from before the world files: it would fall through the ground
				c.refuse()
				return
			}
			ctx, span := tracer.Start(context.Background(), "join")
			c.session = trace.ContextWithSpanContext(context.Background(), span.SpanContext())
			if l.stream {
				body, ok := c.srv.attach(ctx, c, l, &h)
				if !ok {
					span.End()
					return
				}
				if body != nil {
					c = body
					span.End()
					continue
				}
			}
			c.srv.join(ctx, c, h)
			span.SetAttributes(attribute.Int("player.id", int(c.id)), attribute.Bool("player.has_token", h.Token != ""))
			span.End()
		case protocol.MsgInput:
			if c.entity == nil {
				c.closeCode(websocket.CloseProtocolError) // input before hello
				return
			}
			in, err := protocol.DecodeInput(payload)
			if err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			c.noteInput(in)
			c.pushInput(in)
		case protocol.MsgFire:
			if c.entity == nil {
				c.closeCode(websocket.CloseProtocolError) // fire before hello
				return
			}
			f, err := protocol.ParseFire(payload)
			if err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			c.srv.fire(c, f)
		case protocol.MsgCmd:
			if c.entity == nil {
				c.closeCode(websocket.CloseProtocolError) // cmd before hello
				return
			}
			req, err := protocol.ParseCmd(payload)
			if err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			_, span := tracer.Start(c.session, "cmd")
			res := c.srv.doCmd(c, req)
			countCmd(req.Opcode, res.Status)
			span.SetAttributes(attribute.Int("player.id", int(c.id)), attribute.Int("cmd.opcode", int(req.Opcode)), attribute.Int("cmd.status", int(res.Status)))
			span.End()
			c.send(msg{data: protocol.EncodeCmdResult(res)})
		case protocol.MsgBoard:
			if c.entity == nil {
				c.closeCode(websocket.CloseProtocolError) // board before hello
				return
			}
			b, err := protocol.DecodeBoard(payload)
			if err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			if !c.rate.Allow(time.Now()) { // a seat is told to everybody
				c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{EntityID: b.VehicleID, Seat: b.Seat, Result: protocol.SeatInvalid})})
				continue
			}
			c.srv.board(c, b)
		case protocol.MsgDisembark:
			if c.entity == nil {
				c.closeCode(websocket.CloseProtocolError) // disembark before hello
				return
			}
			if err := protocol.DecodeDisembark(payload); err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			if !c.rate.Allow(time.Now()) {
				c.send(msg{data: protocol.EncodeSeatResult(protocol.SeatResult{EntityID: c.entity.ID, Result: protocol.SeatInvalid})})
				continue
			}
			c.srv.disembark(c)
		case protocol.MsgPing:
			p, err := protocol.DecodePing(payload)
			if err != nil {
				c.closeCode(websocket.CloseProtocolError)
				return
			}
			c.send(msg{data: protocol.EncodePong(protocol.Pong{TSMs: p.TSMs})})
		default:
			c.closeCode(websocket.CloseProtocolError) // wrong direction or unknown
			return
		}
	}
}

// finish ends a body and frees its login.
func (c *client) finish() {
	c.teardown()
	c.freeLogin()
}

// freeLogin gives up c's own seat, never the holder's.
func (c *client) freeLogin() {
	if c.seatToken != "" {
		c.srv.mu.Lock()
		if c.srv.seats[c.seatToken] == c {
			delete(c.srv.seats, c.seatToken)
		}
		c.srv.mu.Unlock()
	}
}

// writer drains the outbound queue in order, and periodically sends a
// WebSocket-level ping control frame to measure this connection's RTT (see
// onPong).
func (c *client) writer(l *link) {
	pinger := time.NewTicker(rttPingInterval)
	defer pinger.Stop()
	for {
		select {
		case m := <-l.out:
			frames := m.replay
			if frames == nil {
				frames = [][]byte{m.data}
			}
			var err error
			for _, f := range frames {
				l.conn.SetWriteDeadline(time.Now().Add(writeTimeout))
				if err = l.conn.WriteMessage(websocket.BinaryMessage, f); err != nil {
					break
				}
			}
			if m.pooled {
				c.srv.snapPool.Put(m.data)
			}
			if err != nil {
				c.unlink(l)
				return
			}
		case <-pinger.C:
			l.rttMu.Lock()
			l.pingSentAt = time.Now()
			l.rttMu.Unlock()
			l.conn.SetWriteDeadline(time.Now().Add(writeTimeout))
			_ = l.conn.WriteControl(websocket.PingMessage, nil, time.Now().Add(writeTimeout))
		case <-l.down:
			// Drain and recycle any queued pooled buffers, then exit.
			for {
				select {
				case m := <-l.out:
					if m.pooled {
						c.srv.snapPool.Put(m.data)
					}
				default:
					return
				}
			}
		}
	}
}

// send enqueues a frame, and NEVER blocks the caller.
//
// It used to block while the writer was alive and the queue full, on the
// theory that the writer makes progress or dies. The theory missed the
// poison client: a connection that stops draining fills its queue AND its
// TCP window, the writer stalls inside its writeTimeout, and every
// broadcast under s.mu then blocks on this one client — the tick loop
// stalls behind the same mutex and the whole server wedges (first seen as
// CI's TestEquippedEventBroadcastAndReplay dying of heartbeat timeouts;
// Phase 10's per-second broadcasts made the old window easy to tip).
//
// A client whose queue overflows while its writer lives cannot drain and
// is dead by definition: tear it down instead of holding the lock hostage.
// Asynchronously, because teardown takes s.mu via leave() and the caller
// may already hold it.
func (c *client) send(m msg) {
	l := c.link.Load()
	if l == nil {
		return // whoever takes the body over is told everything
	}
	select {
	case l.out <- m:
	case <-l.down:
	default:
		go c.unlink(l)
	}
}

// unlink ends connection l, which cannot be written to any more. Without a
// gateway the body goes with it; else its reader sees to the rest.
func (c *client) unlink(l *link) {
	if l.stream {
		l.close()
		return
	}
	c.teardown()
}

// closeCode closes the WebSocket with an application close code.
func (c *client) closeCode(code int) { c.closeReason(code, "") }

func (c *client) closeReason(code int, text string) {
	if l := c.link.Load(); l != nil {
		_ = l.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(code, text), time.Now().Add(time.Second))
	}
}

// teardown is the idempotent connection death: stop the writer, remove the
// entity from the world (broadcasting despawn, closing the identity), and
// close the socket.
func (c *client) teardown() {
	c.once.Do(func() {
		c.srv.mu.Lock() // against an attach
		close(c.done)
		l := c.link.Load()
		c.srv.mu.Unlock()
		if l != nil {
			l.stop()
		}
		c.srv.leave(c)
		if l != nil {
			l.conn.Close()
		}
	})
}

// refuse closes 1008 (policy violation) and tears down: a hello whose
// token owns no character on a strict server (Phase 16).
func (c *client) refuse() {
	logins.WithLabelValues("refused").Inc()
	c.closeCode(websocket.ClosePolicyViolation)
	c.teardown()
}

// refuseSeated closes 4001 and tears down: a hello for a token another
// connection already holds (#216). The reason text is for logs and HUDs.
func (c *client) refuseSeated() {
	logins.WithLabelValues("seated").Inc()
	c.closeReason(protocol.CloseAlreadyPlaying, "already playing")
	c.teardown()
}

// fail tears the connection down after a protocol violation.
func (c *client) fail() {
	c.closeCode(websocket.CloseProtocolError)
	c.teardown()
}
