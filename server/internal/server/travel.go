// A crossing between two hosts of the mesh, as the host a ship leaves sees it
// (docs/SERVER-MESH.md "A crossing"). arrive.go is the other side.
//
// Flying is the command. The tick watches every ship near a border: it
// reserves a place on the other side while the ship approaches, freezes the
// ship at the border, and hands it over. A ship that may not cross stops at a
// wall a little past the border and stays in full control.
//
// ponytail: one pilot, alone in their own ship. A crew is refused; the
// snapshot and the database already take one.
package server

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"strings"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const (
	travelAhead   = 10.0            // seconds from the border at which a place is reserved
	travelGiveUp  = 15.0            // and at which it is given back
	travelWall    = 100.0           // metres past the border where a ship that cannot cross stops
	travelRetry   = 5 * time.Second // between two askings, and between two crossings of a ship
	travelExtend  = 4 * time.Second // how often a reservation (10 s) is renewed
	travelFreeze  = 2 * time.Second // the source aborts after this
	travelLinger  = 5 * time.Second // how long the old stream stays open for the gateway to leave it
	travelTimeout = 3 * time.Second // asking the other host
	travelMaxBody = 4 << 20
)

// Why a ship did not cross, on the wire.
const (
	refusedFull        = "full"
	refusedUnavailable = "unavailable"
)

type tripState int

const (
	tripAsking tripState = iota
	tripReserved
	tripFrozen
	tripRefused
)

// trip is one ship on its way out of this host's place. Under s.mu.
type trip struct {
	state    tripState
	ship     uint32
	c        *client // who flies it
	to       *defs.Place
	tr       *mesh.Transfer
	extended time.Time
	asked    time.Time // when it was refused
	told     string    // the last reason the pilot was given
}

// travels is whether ships cross borders here: a mesh host, in a place the
// system knows, that can talk to the others.
func (s *Server) travels() bool { return s.mesh != nil && s.mesh.here != nil }

// inSpace is whether this host's place has no ground.
func (s *Server) inSpace() bool { return s.travels() && s.mesh.here.Space() }

// border is what lies ahead of a ship: the place beyond, metres left to the
// line (negative past it), the speed toward it, and the direction that is.
func (s *Server) border(pos, vel sim.Vec) (to *defs.Place, gap, speed float64, ahead sim.Vec) {
	here := s.mesh.here
	if !here.Space() {
		r := pos.Len()
		if r == 0 {
			return nil, 0, 0, ahead
		}
		ahead = pos.Scale(1 / r)
		for i := range s.reg.System {
			if s.reg.System[i].Space() {
				to = &s.reg.System[i]
			}
		}
		return to, here.Leave - r, vel.Dot(ahead), ahead
	}
	for i := range s.reg.System {
		p := &s.reg.System[i]
		if p.Space() {
			continue
		}
		rel := pos.Sub(shift(p, here))
		if r := rel.Len(); r > 0 && (to == nil || r-p.Enter < gap) {
			to, gap, ahead = p, r-p.Enter, rel.Scale(-1/r)
		}
	}
	return to, gap, vel.Dot(ahead), ahead
}

// shift is what turns a position local to from into one local to to.
func shift(from, to *defs.Place) sim.Vec { return sim.Vec(from.Origin).Sub(sim.Vec(to.Origin)) }

// stepTravel looks at every ship after the world stepped. Under s.mu.
func (s *Server) stepTravel() {
	if !s.travels() {
		return
	}
	s.expireArrivals()
	for _, e := range s.worldEnts {
		v, ok := e.Data.(*sim.ShipState)
		if !ok || v.Held {
			continue
		}
		to, gap, speed, ahead := s.border(sim.Vec(e.Pos), sim.Vec(e.Vel))
		if to == nil {
			continue
		}
		t := s.mesh.trips[e.ID]
		s.travel(e, v, t, to, gap, speed)
		if v.Held {
			continue
		}
		if over := -gap - travelWall; over > 0 { // the wall: it slides along
			e.Pos = [3]float64(sim.Vec(e.Pos).Sub(ahead.Scale(over)))
			if speed > 0 {
				e.Vel = [3]float64(sim.Vec(e.Vel).Sub(ahead.Scale(speed)))
			}
		}
	}
	for id, t := range s.mesh.trips {
		if t.state != tripFrozen && s.world.Ents[id] == nil {
			s.cancelTrip(t)
		}
	}
}

// travel moves one ship's trip along. Under s.mu.
func (s *Server) travel(e *sim.Ent, v *sim.ShipState, t *trip, to *defs.Place, gap, speed float64) {
	pilot := s.clients[v.Seats[1]]
	coming := gap <= 0 || speed > 0 && gap < speed*travelAhead
	if t != nil && (pilot != t.c || pilot.link.Load() == nil || t.to != to || gap > 0 && gap > speed*travelGiveUp) {
		if t.state == tripAsking {
			return // its answer comes first
		}
		s.cancelTrip(t)
		return
	}
	switch {
	case t == nil:
		if !coming || pilot == nil || !pilot.canTravel() || time.Since(pilot.arrivedAt) < travelRetry {
			return
		}
		t = &trip{ship: e.ID, c: pilot, to: to}
		s.mesh.trips[e.ID] = t
		s.ask(t, v)
	case t.state == tripRefused:
		if time.Since(t.asked) >= travelRetry {
			s.ask(t, v)
		}
	case t.state == tripReserved && !aloneAtHome(v, pilot):
		s.cancelTrip(t) // somebody came aboard
	case t.state == tripReserved && gap <= 0:
		t.state = tripFrozen
		v.Held = true
		pilot.frozen.Store(true)
		s.mesh.left[pilot.ident.token] = time.Now() // their other vehicles stay a moment
		pilot.send(msg{data: protocol.EncodeTransfer(protocol.Transfer{ID: t.tr.ID, Phase: protocol.PhaseHold})})
		s.mesh.crossing.Add(1)
		go s.cross(t, time.Now())
	case t.state == tripReserved && time.Since(t.extended) >= travelExtend:
		t.extended = time.Now()
		go s.extend(t)
	}
}

// canTravel is whether c's game asked to cross, through a gateway.
func (c *client) canTravel() bool {
	l := c.link.Load()
	return l != nil && l.travel && c.ident != nil && c.ident.mesh != nil
}

// aloneAtHome is whether pilot flies their own ship with nobody else aboard.
func aloneAtHome(v *sim.ShipState, pilot *client) bool {
	for i, who := range v.Seats {
		if i > 1 && who != 0 {
			return false
		}
	}
	return v.Owner == pilot.ownerKey()
}

// ask starts a trip, or tries a refused one again. Under s.mu.
func (s *Server) ask(t *trip, v *sim.ShipState) {
	if s.mesh.secret == nil || s.mesh.noTravel || s.closing || !aloneAtHome(v, t.c) {
		s.refuse(t, refusedUnavailable)
		return
	}
	t.state = tripAsking
	s.mesh.crossing.Add(1)
	go s.reserve(t)
}

// refuse tells the pilot why, once for each reason. Under s.mu.
func (s *Server) refuse(t *trip, reason string) {
	t.state, t.asked = tripRefused, time.Now()
	if t.told != reason {
		t.told = reason
		id := ""
		if t.tr != nil {
			id = t.tr.ID
		}
		t.c.send(msg{data: protocol.EncodeTransfer(protocol.Transfer{ID: id, Phase: protocol.PhaseRefused, Place: t.to.ID, Reason: reason})})
		crossings.WithLabelValues("refused_" + reason).Inc()
	}
	t.tr = nil
}

// reserve opens the transfer and asks the other host for room.
func (s *Server) reserve(t *trip) {
	defer s.mesh.crossing.Done()
	ctx, cancel := context.WithTimeout(context.Background(), travelTimeout)
	defer cancel()
	char := t.c.ident.mesh.char
	tr, err := s.mesh.host.Reserve(ctx, s.mesh.place, mesh.Place{ID: t.to.ID}, []*mesh.Character{char})
	reason := ""
	if err == nil {
		reason, err = s.callHost(ctx, tr, mesh.ReservePath, func(c *mesh.Call) { c.Characters = []string{char.ID} })
		if err != nil || reason != "" {
			s.abort(tr)
		}
	}
	if err != nil {
		log.Printf("travel: no place in %s: %v", t.to.ID, err)
		reason = refusedUnavailable
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.mesh.trips[t.ship] != t { // gone meanwhile
		if reason == "" {
			go s.giveBack(tr)
		}
		return
	}
	if reason != "" {
		s.refuse(t, reason)
		return
	}
	t.state, t.tr, t.extended, t.told = tripReserved, tr, time.Now(), ""
	t.c.send(msg{data: protocol.EncodeTransfer(protocol.Transfer{ID: tr.ID, Phase: protocol.PhaseApproach, Place: t.to.ID})})
}

// extend keeps the reservation on both sides; one that cannot be kept is
// asked for again.
func (s *Server) extend(t *trip) {
	ctx, cancel := context.WithTimeout(context.Background(), travelTimeout)
	defer cancel()
	s.mu.Lock()
	tr := t.tr
	s.mu.Unlock()
	if tr == nil {
		return
	}
	err := s.mesh.host.Extend(ctx, tr.ID)
	reason := ""
	if err == nil {
		reason, err = s.callHost(ctx, tr, mesh.ReservePath, func(c *mesh.Call) { c.Characters = []string{tr.Members[0].CharacterID} })
	}
	if err == nil && reason == "" {
		return
	}
	if reason == "" {
		reason = refusedUnavailable
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.mesh.trips[t.ship] == t && t.state == tripReserved && t.tr == tr {
		s.refuse(t, reason)
		go s.giveBack(tr)
	}
}

// cancelTrip ends a trip that has not frozen. Under s.mu.
func (s *Server) cancelTrip(t *trip) {
	delete(s.mesh.trips, t.ship)
	if t.state == tripReserved {
		t.c.send(msg{data: protocol.EncodeTransfer(protocol.Transfer{ID: t.tr.ID, Phase: protocol.PhaseCancel})})
		go s.giveBack(t.tr)
	}
}

// giveBack frees a reservation on both sides. If it fails, it runs out.
func (s *Server) giveBack(tr *mesh.Transfer) {
	s.abort(tr)
	ctx, cancel := context.WithTimeout(context.Background(), travelTimeout)
	defer cancel()
	_, _ = s.callHost(ctx, tr, mesh.CancelPath, nil)
}

func (s *Server) abort(tr *mesh.Transfer) (committed bool, err error) {
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	return s.mesh.host.Abort(ctx, tr.ID)
}

// meshAnswer is what a host says to a call: yes, or why not.
type meshAnswer struct {
	Reason string `json:"reason"`
}

// callHost asks the transfer's destination. A reason is a definite no; an
// error means that nobody knows.
func (s *Server) callHost(ctx context.Context, tr *mesh.Transfer, path string, fill func(*mesh.Call)) (reason string, err error) {
	call := mesh.NewCall(tr.ToHost, tr.ID)
	if fill != nil {
		fill(&call)
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, "http://"+tr.ToAddr+path, strings.NewReader(mesh.Sign(s.mesh.secret, &call)))
	if err != nil {
		return "", err
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return "", err
	}
	defer res.Body.Close()
	body, err := io.ReadAll(io.LimitReader(res.Body, 4096))
	if err != nil {
		return "", err
	}
	if res.StatusCode != http.StatusOK {
		return "", fmt.Errorf("host %s: %s: %s", tr.ToHost, res.Status, bytes.TrimSpace(body))
	}
	var a meshAnswer
	if err := json.Unmarshal(body, &a); err != nil {
		return "", fmt.Errorf("host %s: an unreadable answer: %w", tr.ToHost, err)
	}
	return a.Reason, nil
}

// ---- the snapshot ---------------------------------------------------------

// shipSnapshot is version 1 of what a crossing carries (SERVER-MESH "A
// crossing"). Positions are already the destination's.
type shipSnapshot struct {
	Host   string      `json:"host,omitempty"` // the one it leaves
	OldID  uint32      `json:"old_id"`
	Pos    sim.Vec     `json:"pos"`
	Vel    sim.Vec     `json:"vel"`
	Quat   [4]float64  `json:"quat"`
	Omega  sim.Vec     `json:"omega"`
	Health int         `json:"health"`
	Offset sim.Vec     `json:"offset"`
	Crew   []traveller `json:"crew"`
	// Names is what the people aboard call the ships beyond the border: the
	// id at the host they leave, to the one at the host they enter.
	Names map[uint32]uint32 `json:"names,omitempty"`
}

// traveller is one character aboard, with what no player row holds. Times are
// what is left of them.
type traveller struct {
	CharacterID string            `json:"character_id"`
	OldID       uint32            `json:"old_id"`
	Seat        uint16            `json:"seat"`
	Row         store.Player      `json:"row"` // without the token
	Storage     []store.Structure `json:"storage"`

	Vitals      sim.Vitals       `json:"vitals"`
	InHand      string           `json:"in_hand"`
	Magazine    int              `json:"magazine"`
	ReloadTicks uint32           `json:"reload_ticks"`
	Aggressor   uint32           `json:"aggressor_ticks"`
	CooldownMs  map[string]int64 `json:"cooldown_ms,omitempty"`
	WieldMelee  bool             `json:"wield_melee"`

	Ack    uint16           `json:"ack"`
	Input  *protocol.Input  `json:"input,omitempty"`  // the one applied last
	Inputs []protocol.Input `json:"inputs,omitempty"` // received, not yet applied
}

func ticksLeft(until, now uint32) uint32 {
	if until > now {
		return until - now
	}
	return 0
}

// snapshotLocked renders the frozen ship for the place beyond. Under s.mu.
func (s *Server) snapshotLocked(t *trip, e *sim.Ent, row store.Player) *shipSnapshot {
	c, v := t.c, e.Data.(*sim.ShipState)
	off := shift(s.mesh.here, t.to)
	out := &shipSnapshot{OldID: e.ID, Pos: sim.Vec(e.Pos).Add(off), Vel: sim.Vec(e.Vel), Quat: e.Quat, Omega: v.Omega,
		Health: e.Health, Offset: off,
		Host: s.mesh.host.UID, Names: s.ghostNames(t.tr.ToHost, false)}
	token := row.Token
	row.Token, row.Pos = "", [3]float64(out.Pos)
	w := traveller{CharacterID: c.ident.mesh.char.ID, OldID: c.id, Seat: c.seat, Row: row, Vitals: c.vitals,
		InHand: c.entity.EquippedWeapon, Magazine: c.entity.Magazine, ReloadTicks: ticksLeft(c.entity.ReloadUntil, s.tickNo),
		Aggressor: ticksLeft(c.aggressorUntil, s.tickNo), WieldMelee: c.wieldMelee.Load(), CooldownMs: map[string]int64{}}
	for item, until := range c.cooldowns {
		if left := time.Until(until); left > 0 {
			w.CooldownMs[item] = left.Milliseconds()
		}
	}
	for _, h := range s.ownStorageLocked(token) {
		if id, ok := mesh.StorageKey(token, h.Key); ok {
			w.Storage = append(w.Storage, store.Structure{ID: id, Item: h.Item, Stacks: append(store.Stacks{}, h.Stacks...)})
		}
	}
	c.inMu.Lock()
	w.Ack, w.Input, w.Inputs = uint16(c.ackSeq.Load()), c.input.Load(), append(w.Inputs, c.inQ...)
	c.inMu.Unlock()
	out.Crew = []traveller{w}
	return out
}

// ownStorageLocked is token's bank and holds as they are here. Under s.mu.
func (s *Server) ownStorageLocked(token string) (out []*cargoHold) {
	if b := s.banks[bankKey(token)]; b != nil {
		out = append(out, b)
	}
	for _, h := range s.cargo {
		if h.Owner == token {
			out = append(out, h)
		}
	}
	return out
}

// ---- at the border --------------------------------------------------------

// cross hands a frozen ship over, or gives it back to its pilot. It ends only
// when it knows which.
func (s *Server) cross(t *trip, since time.Time) {
	defer s.mesh.crossing.Done()
	c := t.c
	id := c.ident
	c.act.Lock() // a command that had begun is finished, and none begins
	//lint:ignore SA2001 only waiting
	c.act.Unlock()
	s.mu.Lock()
	owed := s.takePending(c, "crossing")
	id.mesh.shut = true // nothing changes its holds
	s.mu.Unlock()
	c.credit(owed)

	id.saveMu.Lock() // no autosave until it is decided
	reason, moved := s.handOver(t, since)
	if moved {
		id.discarded = true
		id.mesh.lost.Store(true)
	}
	id.saveMu.Unlock()
	freezeSeconds.Observe(time.Since(since).Seconds())
	if s.mesh.dead.Load() {
		return // neither can be told any more; everybody is about to be disconnected
	}
	if moved {
		crossings.WithLabelValues("left").Inc()
		s.departed(t)
	} else {
		s.stays(t, reason, since)
	}
}

// handOver sends the snapshot and finds out what became of it. Under saveMu.
func (s *Server) handOver(t *trip, since time.Time) (reason string, moved bool) {
	id := t.c.ident
	ctx, cancel := context.WithDeadline(context.Background(), since.Add(travelFreeze))
	defer cancel()
	// Everything this host knows is written first, so nothing of the character
	// is left waiting for a later write.
	s.structWriteMu.Lock()
	var err error
	if id.discarded || id.mesh.lost.Load() {
		err = mesh.ErrNotOwner
	} else {
		var keys []string
		s.mu.Lock()
		for _, h := range s.ownStorageLocked(id.token) {
			keys = append(keys, h.Key)
		}
		s.mu.Unlock()
		err = s.meshWrite(id.copyRow(), keys, nil)
	}
	id.mesh.away.Store(err == nil)
	s.structWriteMu.Unlock()

	reason = refusedUnavailable
	if err == nil {
		row := id.Snapshot()
		s.mu.Lock()
		e := s.world.Ents[t.ship]
		var snap *shipSnapshot
		if e != nil {
			snap = s.snapshotLocked(t, e, row)
		}
		tick := s.tickNo
		s.mu.Unlock()
		if snap == nil {
			err = errors.New("the ship is gone")
		} else {
			var why string
			why, err = s.callHost(ctx, t.tr, mesh.PreparePath, func(c *mesh.Call) {
				c.Version, c.Tick, c.Snapshot = mesh.SnapshotVersion, int64(tick), encodeJSON(snap)
			})
			if err == nil && why == "" {
				return "", true
			}
			if why != "" {
				reason = why
			}
		}
	}
	if err != nil {
		log.Printf("travel: %s: %v", t.tr.ID, err)
	}
	// Only the row says who has them now.
	for {
		moved, err = s.abort(t.tr)
		if err == nil || errors.Is(err, mesh.ErrTransfer) {
			return reason, moved
		}
		log.Printf("travel: %s: %v", t.tr.ID, err)
		if errors.Is(err, mesh.ErrLeaseLost) || !s.meshAgain() {
			return reason, false
		}
	}
}

// departed drops the copy of a ship and its pilot that are another host's.
func (s *Server) departed(t *trip) {
	c, id := t.c, t.c.ident
	id.stopOnce.Do(func() { close(id.stop) })
	s.structWriteMu.Lock()
	delete(s.mesh.unsaved.rows, id)
	s.structWriteMu.Unlock()
	s.mu.Lock()
	c.moved = true
	late := c.xpPending // earned here by somebody else's hand since the freeze
	c.xpPending = nil
	if e := s.world.Ents[t.ship]; e != nil {
		s.leaveGhost(t, e)
	} else {
		s.broadcast(protocol.EncodeDespawn(protocol.Despawn{EntityID: c.id}))
	}
	s.freeSeat(c)
	s.world.Remove(t.ship)
	s.removeFromParty(c) // ponytail: until parties are durable (M3)
	delete(s.mesh.trips, t.ship)
	delete(s.clients, c.id)
	delete(s.seated, c)
	if s.seats[c.seatToken] == c {
		delete(s.seats, c.seatToken)
	}
	s.history.Forget(c.id)
	s.syncWorldEnts()
	l := c.link.Load()
	s.mu.Unlock()
	c.frozen.Store(false)
	s.meshForget(id.token, id)
	s.bountyClientGone(c)
	if len(late) > 0 {
		s.structWriteMu.Lock()
		s.meshWrite(nil, nil, []mesh.Grant{{ID: rand.Text(), CharacterID: id.mesh.char.ID, JSON: string(encodeJSON(meshXP{late}))}})
		s.structWriteMu.Unlock()
	}
	// The gateway leaves this stream when it hears of the arrival. Closed
	// sooner, it would think the host had died.
	if l != nil {
		time.AfterFunc(travelLinger, l.close)
	}
}

// stays gives the ship back to its pilot after the abort.
func (s *Server) stays(t *trip, reason string, since time.Time) {
	c := t.c
	c.ident.mesh.away.Store(false)
	s.mu.Lock()
	defer s.mu.Unlock()
	c.ident.mesh.shut = false
	delete(s.mesh.left, c.ident.token)
	if e := s.world.Ents[t.ship]; e != nil {
		e.Data.(*sim.ShipState).Held = false
	}
	t.told = "" // the gate waits for this answer, whatever was said before
	c.catchUpFor(time.Since(since))
	s.refuse(t, reason)
	c.frozen.Store(false)
}

// ---- inputs that waited ---------------------------------------------------

// maxCatchUp is how many waiting inputs are applied at once (SERVER-MESH "A
// crossing", 6).
const maxCatchUp = 20

// catchUpFor lets the inputs of a freeze that took d be applied as they come,
// for a second.
func (c *client) catchUpFor(d time.Duration) {
	c.inMu.Lock()
	c.catchUp = min(maxCatchUp, int(d.Seconds()*sim.TickHz)+2)
	c.catchUntil = time.Now().Add(time.Second)
	c.inMu.Unlock()
}

// nextWaiting is a waiting input to apply on top of this tick's, if any.
func (c *client) nextWaiting() bool {
	c.inMu.Lock()
	defer c.inMu.Unlock()
	if c.catchUp == 0 {
		return false
	}
	if time.Now().After(c.catchUntil) {
		c.catchUp = 0
	}
	if c.catchUp == 0 || len(c.inQ) < 2 {
		return false
	}
	c.catchUp--
	in := c.inQ[0]
	c.inQ = append(c.inQ[:0], c.inQ[1:]...)
	c.input.Store(&in)
	c.ackSeq.Store(uint32(in.Seq))
	return true
}

// awaitCrossing returns once a crossing of c is decided. No lock held.
func (c *client) awaitCrossing() {
	for c.frozen.Load() && !c.srv.mesh.dead.Load() {
		time.Sleep(10 * time.Millisecond)
	}
}
