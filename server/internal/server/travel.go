// A crossing between two hosts of the mesh, as the host a ship leaves sees it
// (docs/SERVER-MESH.md "A crossing"). arrive.go is the other side.
//
// Flying is the command. The tick watches every ship near a border: it
// reserves a place on the other side while the ship approaches, freezes the
// ship at the border, and hands it over. Everyone aboard goes together or
// nobody does. A ship that may not cross stops at a
// wall a little past the border and stays in full control.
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
	"slices"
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
	refusedDowned      = "downed"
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
	row      string    // the vehicle's id in the database, "" for a loaner
	crew     []*client // everyone aboard, who flies it first
	to       *defs.Place
	tr       *mesh.Transfer
	extended time.Time
	asked    time.Time // when it was refused
	told     string    // the last reason the pilot was given
	waits    bool      // it stands in the line of the place beyond (berths.go)
	called   time.Time // when its turn came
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

// shift is from the middle of to to that of from. A planet turns about its own
// (sim.Crossing): this is where it is, seen from open space.
func shift(from, to *defs.Place) sim.Vec { return sim.Vec(from.Origin).Sub(sim.Vec(to.Origin)) }

// stepTravel looks at every ship after the world stepped. Under s.mu.
func (s *Server) stepTravel() {
	if !s.travels() {
		return
	}
	s.expireArrivals()
	for _, e := range s.worldEnts {
		v, ok := e.Data.(*sim.ShipState)
		if !ok || v.Held || v.Rail { // the shuttle: ferry.go
			continue
		}
		to, gap, speed, ahead := s.border(sim.Vec(e.Pos), sim.Vec(e.Vel))
		if to == nil {
			continue
		}
		t := s.mesh.trips[e.ID]
		// A cruising ship is slow again before it is near a border: as far as a
		// crossing goes it flies no faster than that.
		s.travel(e, v, t, to, gap, min(speed, sim.FlightVmaxBoost))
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
	if t != nil && (pilot != t.crew[0] || pilot.link.Load() == nil || t.to != to || !t.stays(v, gap) && gap > 0 && gap > speed*travelGiveUp) {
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
		t = &trip{ship: e.ID, crew: []*client{pilot}, to: to}
		s.mesh.trips[e.ID] = t
		s.ask(t, v)
	case t.state == tripRefused:
		if time.Since(t.asked) >= travelRetry {
			s.ask(t, v)
		}
	case t.state == tripReserved && !s.unchanged(t, v):
		s.cancelTrip(t) // somebody came aboard, got out or went down: it is asked again
	case t.state == tripReserved && gap <= 0:
		s.freeze(t, v)
	case t.state == tripReserved && time.Since(t.extended) >= travelExtend:
		t.extended = time.Now()
		go s.extend(t)
	}
}

// freeze stops a reserved ship at the border and hands it over. Under s.mu.
func (s *Server) freeze(t *trip, v *sim.ShipState) {
	t.state = tripFrozen
	v.Held = true
	for _, c := range t.crew {
		c.frozen.Store(true)
	}
	t.tell(protocol.Transfer{ID: t.tr.ID, Phase: protocol.PhaseHold})
	s.mesh.crossing.Add(1)
	go s.cross(t, time.Now())
}

// canTravel is whether c's game asked to cross, through a gateway.
func (c *client) canTravel() bool {
	l := c.link.Load()
	return l != nil && l.travel && c.ident != nil && c.ident.mesh != nil
}

// tell sends a phase to everyone aboard.
func (t *trip) tell(p protocol.Transfer) {
	f := protocol.EncodeTransfer(p)
	for _, c := range t.crew {
		c.send(msg{data: f})
	}
}

// aboard is everyone in v, the pilot first, and why they may not cross
// together, "" if they may. A passenger whose connection was lost goes along,
// and is found on the other side. Under s.mu.
func (s *Server) aboard(v *sim.ShipState) (crew []*client, reason string) {
	for _, who := range v.Seats {
		if who == 0 {
			continue
		}
		c := s.clients[who]
		if c == nil || c.ident == nil || c.ident.mesh == nil {
			reason = refusedUnavailable
			continue
		}
		crew = append(crew, c)
		if l := c.link.Load(); l != nil && !l.travel {
			reason = refusedUnavailable
		}
		if reason == "" && (c.vitals.Downed() || c.vitals.Dead()) {
			reason = refusedDowned
		}
	}
	return crew, reason
}

// unchanged is whether the same people are aboard as when t was reserved, and
// may still go. Under s.mu.
func (s *Server) unchanged(t *trip, v *sim.ShipState) bool {
	crew, reason := s.aboard(v)
	return reason == "" && slices.Equal(crew, t.crew)
}

// ask starts a trip, or tries a refused one again. Under s.mu.
func (s *Server) ask(t *trip, v *sim.ShipState) {
	crew, reason := s.aboard(v)
	if t.to.Closed != "" {
		reason = t.to.Closed // whoever is aboard
	} else if s.mesh.secret == nil || s.mesh.noTravel || s.closing {
		reason = refusedUnavailable
	}
	if !slices.Equal(crew, t.crew) {
		t.crew, t.told = crew, ""
	}
	if reason != "" {
		s.refuse(t, reason)
		return
	}
	t.state, t.row = tripAsking, ""
	if ship := s.vehicleOf(s.world.Ents[t.ship]); ship != nil && !ship.temp {
		t.row = ship.ID
	}
	s.mesh.crossing.Add(1)
	go s.reserve(t)
}

// refuse tells everyone aboard why, once for each reason. Under s.mu.
func (s *Server) refuse(t *trip, reason string) {
	t.state, t.asked = tripRefused, time.Now()
	if t.told != reason {
		t.told = reason
		id := ""
		if t.tr != nil {
			id = t.tr.ID
		}
		t.tell(protocol.Transfer{ID: id, Phase: protocol.PhaseRefused, Place: t.to.ID, Reason: reason})
		crossings.WithLabelValues("refused_" + reason).Inc()
	}
	t.tr = nil
}

// reserve opens the transfer and asks the other host for room.
func (s *Server) reserve(t *trip) {
	defer s.mesh.crossing.Done()
	ctx, cancel := context.WithTimeout(context.Background(), travelTimeout)
	defer cancel()
	chars := make([]*mesh.Character, len(t.crew)) // it changes only when this has ended
	for i, c := range t.crew {
		chars[i] = c.ident.mesh.char
	}
	tr, err := s.mesh.host.Reserve(ctx, s.mesh.place, mesh.Place{ID: t.to.ID}, t.row, chars)
	var a meshAnswer
	if err == nil {
		a, err = s.callHost(ctx, tr, mesh.ReservePath, s.whoComes(t, tr))
		if err != nil || a.Reason != "" {
			s.abort(tr)
		}
	}
	if err != nil {
		log.Printf("travel: no place in %s: %v", t.to.ID, err)
		a.Reason = refusedUnavailable
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.mesh.trips[t.ship] != t { // gone meanwhile
		if a.Reason == "" {
			go s.giveBack(tr)
		}
		return
	}
	if a.Reason != "" {
		s.refuse(t, a.Reason)
		t.answered(a)
		return
	}
	t.answered(a)
	t.state, t.tr, t.extended, t.told = tripReserved, tr, time.Now(), ""
	t.tell(protocol.Transfer{ID: tr.ID, Phase: protocol.PhaseApproach, Place: t.to.ID})
}

// whoComes names everyone of a transfer in a call, and their ship.
func (s *Server) whoComes(t *trip, tr *mesh.Transfer) func(*mesh.Call) {
	return func(c *mesh.Call) {
		for _, m := range tr.Members {
			c.Characters = append(c.Characters, m.CharacterID)
		}
		c.Ship = fmt.Sprintf("%s/%d", s.mesh.host.UID, t.ship)
	}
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
	var a meshAnswer
	if err == nil {
		a, err = s.callHost(ctx, tr, mesh.ReservePath, s.whoComes(t, tr))
	}
	if err == nil && a.Reason == "" {
		return
	}
	if a.Reason == "" {
		a.Reason = refusedUnavailable
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.mesh.trips[t.ship] == t && t.state == tripReserved && t.tr == tr {
		s.refuse(t, a.Reason)
		t.answered(a)
		go s.giveBack(tr)
	}
}

// cancelTrip ends a trip that has not frozen. Under s.mu.
func (s *Server) cancelTrip(t *trip) {
	delete(s.mesh.trips, t.ship)
	if t.waits {
		t.tellLine(meshAnswer{})
	}
	if t.state == tripReserved {
		t.tell(protocol.Transfer{ID: t.tr.ID, Phase: protocol.PhaseCancel})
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

// callHost asks the transfer's destination. A reason is a definite no; an
// error means that nobody knows.
func (s *Server) callHost(ctx context.Context, tr *mesh.Transfer, path string, fill func(*mesh.Call)) (meshAnswer, error) {
	return callHost(ctx, s.mesh.secret, tr, path, fill)
}

func callHost(ctx context.Context, secret []byte, tr *mesh.Transfer, path string, fill func(*mesh.Call)) (a meshAnswer, err error) {
	call := mesh.NewCall(tr.ToHost, tr.ID)
	if fill != nil {
		fill(&call)
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, "http://"+tr.ToAddr+path, strings.NewReader(mesh.Sign(secret, &call)))
	if err != nil {
		return a, err
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return a, err
	}
	defer res.Body.Close()
	body, err := io.ReadAll(io.LimitReader(res.Body, 4096))
	if err != nil {
		return a, err
	}
	if res.StatusCode != http.StatusOK {
		return a, fmt.Errorf("host %s: %s: %s", tr.ToHost, res.Status, bytes.TrimSpace(body))
	}
	if err := json.Unmarshal(body, &a); err != nil {
		return a, fmt.Errorf("host %s: an unreadable answer: %w", tr.ToHost, err)
	}
	return a, nil
}

// ---- the snapshot ---------------------------------------------------------

// shipSnapshot is version 2 of what a crossing carries (SERVER-MESH "A
// crossing"). Positions are already the destination's.
type shipSnapshot struct {
	Host   string     `json:"host,omitempty"` // the one it leaves
	OldID  uint32     `json:"old_id"`
	Pos    sim.Vec    `json:"pos"`
	Vel    sim.Vec    `json:"vel"`
	Quat   [4]float64 `json:"quat"`
	Omega  sim.Vec    `json:"omega"`
	Health int        `json:"health"`
	Offset sim.Vec    `json:"offset"`
	Turn   *sim.Quat  `json:"turn,omitempty"` // with Spin: protocol.Transfer
	Spin   *sim.Vec   `json:"spin,omitempty"`
	// Vehicle is the ship's record with its hold, Rev the number its row gets.
	Vehicle store.Vehicle `json:"vehicle"`
	Loaner  bool          `json:"loaner,omitempty"` // nobody's, and without a row
	Crew    []traveller   `json:"crew"`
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
	Paid        int              `json:"paid,omitempty"`
	PaidItem    string           `json:"paid_item,omitempty"`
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

// snapshotLocked renders the frozen ship for the place beyond; rows are the
// crew's. Under s.mu.
func (s *Server) snapshotLocked(t *trip, e *sim.Ent, rows []store.Player) *shipSnapshot {
	v := e.Data.(*sim.ShipState)
	by := sim.NewCrossing(s.mesh.here, t.to, s.unix())
	pos := by.Pos(sim.Vec(e.Pos))
	out := &shipSnapshot{OldID: e.ID, Pos: pos, Vel: by.Vel(sim.Vec(e.Vel), pos), Quat: by.Quat(e.Quat), Omega: v.Omega,
		Health: e.Health, Offset: by.Offset,
		Host: s.mesh.host.UID, Names: s.ghostNames(t.tr.ToHost, false)}
	if by.Spin != (sim.Vec{}) {
		out.Turn, out.Spin = &by.Turn, &by.Spin
	}
	ship := s.vehicleOf(e)
	ship.Rev++
	out.Vehicle, out.Loaner = ship.Vehicle, ship.temp
	out.Vehicle.Pos, out.Vehicle.Quat, out.Vehicle.Stacks = [3]float64(out.Pos), out.Quat, slices.Clone(ship.Stacks)
	for i, c := range t.crew {
		out.Crew = append(out.Crew, s.travellerLocked(c, rows[i], out.Pos))
	}
	return out
}

// travellerLocked is c, about to be at pos of another place. Under s.mu.
func (s *Server) travellerLocked(c *client, row store.Player, pos sim.Vec) traveller {
	token := row.Token
	row.Token, row.Pos, row.Safe = "", [3]float64(pos), nil
	w := traveller{CharacterID: c.ident.mesh.char.ID, OldID: c.id, Seat: c.seat, Row: row, Vitals: c.vitals,
		InHand: c.entity.EquippedWeapon, Magazine: c.entity.Magazine, Paid: c.entity.Paid, PaidItem: c.entity.PaidItem, ReloadTicks: ticksLeft(c.entity.ReloadUntil, s.tickNo),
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
	return w
}

// ownStorageLocked is token's bank as it is here. Under s.mu.
func (s *Server) ownStorageLocked(token string) (out []*bankBox) {
	if b := s.banks[bankKey(token)]; b != nil {
		out = append(out, b)
	}
	return out
}

// ---- at the border --------------------------------------------------------

// cross hands a frozen ship over, or gives it back to its crew. It ends only
// when it knows which.
func (s *Server) cross(t *trip, since time.Time) {
	defer s.mesh.crossing.Done()
	for _, c := range t.crew {
		c.act.Lock() // a command that had begun is finished, and none begins
		//lint:ignore SA2001 only waiting
		c.act.Unlock()
	}
	owed := make([]pending, len(t.crew))
	s.mu.Lock()
	for i, c := range t.crew {
		owed[i] = s.takePending(c, "crossing")
		c.ident.mesh.shut = true // nothing changes its holds
	}
	s.mu.Unlock()
	for i, c := range t.crew {
		c.credit(owed[i])
	}

	for _, c := range t.crew { // on a mesh host nobody else holds two (machines.go)
		c.ident.saveMu.Lock() // no autosave until it is decided
	}
	reason, moved := s.handOver(t, since)
	for _, c := range t.crew {
		if moved {
			c.ident.discarded = true
			c.ident.mesh.lost.Store(true)
		}
		c.ident.saveMu.Unlock()
	}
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

// saveCrew writes everything this host knows of the crew and of what they sit
// in, in one write, so nothing of it is left waiting for a later one. From then
// on nothing of them is written here.
func (s *Server) saveCrew(t *trip) error {
	crew := t.crew
	// All their identities before structWriteMu: a command that began before
	// the freeze holds one and waits for the other. Nobody else holds two.
	rows := make([]*rowCopy, len(crew))
	for _, c := range crew {
		c.ident.mu.Lock()
	}
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	for i, c := range crew {
		rows[i] = c.ident.copyLocked()
		c.ident.mu.Unlock()
	}
	for i, c := range crew {
		if c.ident.discarded || c.ident.mesh.lost.Load() {
			return mesh.ErrNotOwner
		}
		var keys []string
		s.mu.Lock()
		for _, h := range s.ownStorageLocked(c.ident.token) {
			keys = append(keys, h.Key)
		}
		s.mu.Unlock()
		s.mesh.unsaved.add(rows[i], keys, nil)
	}
	s.mu.Lock()
	ship := s.vehicleOf(s.world.Ents[t.ship])
	s.mu.Unlock()
	if ship != nil {
		s.mesh.unsaved.add(nil, []string{ship.ID}, nil)
	}
	err := s.meshFlush(nil)
	s.mu.Lock()
	if ship != nil {
		ship.handed = err == nil
	}
	s.mu.Unlock()
	for _, c := range crew {
		c.ident.mesh.away.Store(err == nil)
	}
	return err
}

// handOver sends the snapshot and finds out what became of it. Under the
// whole crew's saveMu.
func (s *Server) handOver(t *trip, since time.Time) (reason string, moved bool) {
	ctx, cancel := context.WithDeadline(context.Background(), since.Add(travelFreeze))
	defer cancel()
	reason = refusedUnavailable
	err := s.saveCrew(t)
	if err == nil {
		rows := make([]store.Player, len(t.crew))
		for i, c := range t.crew {
			rows[i] = c.ident.Snapshot()
		}
		s.mu.Lock()
		e := s.world.Ents[t.ship]
		var snap *shipSnapshot
		if e != nil {
			snap = s.snapshotLocked(t, e, rows)
		}
		tick := s.tickNo
		s.mu.Unlock()
		if snap == nil {
			err = errors.New("the ship is gone")
		} else {
			var a meshAnswer
			a, err = s.callHost(ctx, t.tr, mesh.PreparePath, func(c *mesh.Call) {
				c.Version, c.Tick, c.Snapshot = mesh.SnapshotVersion, int64(tick), encodeJSON(snap)
			})
			if err == nil && a.Reason == "" {
				return "", true
			}
			if a.Reason != "" {
				reason = a.Reason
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

// departed drops the copy of a ship and its crew that are another host's.
func (s *Server) departed(t *trip) {
	s.structWriteMu.Lock()
	for _, c := range t.crew {
		c.ident.stopOnce.Do(func() { close(c.ident.stop) })
		delete(s.mesh.unsaved.rows, c.ident)
	}
	s.structWriteMu.Unlock()
	var links []*link
	var late []mesh.Grant
	s.mu.Lock()
	seen := false
	if e := s.world.Ents[t.ship]; e != nil {
		if seen = !e.Data.(*sim.ShipState).Rail; seen {
			s.leaveGhost(t, e)
		}
		if v := s.vehicleOf(e); v != nil {
			delete(s.vehicles, v.ID)
			s.tellOwner(v.Owner) // a passenger's, if the thief took them along: it is elsewhere now
		}
	}
	for _, c := range t.crew {
		c.moved = true
		if len(c.xpPending)+len(c.standOwed) > 0 { // earned here by somebody else's hand since the freeze
			late = append(late, mesh.Grant{ID: rand.Text(), CharacterID: c.ident.mesh.char.ID, JSON: string(encodeJSON(meshXP{c.xpPending, c.standOwed}))})
			c.xpPending, c.standOwed = nil, nil
		}
		s.freeSeat(c)
		s.removeFromParty(c) // from the members here
		delete(s.clients, c.id)
		delete(s.seated, c)
		if s.seats[c.seatToken] == c {
			delete(s.seats, c.seatToken)
		}
		s.history.Forget(c.id)
		if !seen {
			s.broadcast(protocol.EncodeDespawn(protocol.Despawn{EntityID: c.id}))
		}
		if l := c.link.Load(); l != nil {
			links = append(links, l)
		}
	}
	s.world.Remove(t.ship)
	delete(s.mesh.trips, t.ship)
	s.syncWorldEnts()
	s.mu.Unlock()
	for _, c := range t.crew {
		c.frozen.Store(false)
		s.meshForget(c.ident.token, c.ident)
		s.mesh.host.Forget(c.ident.mesh.char)
		s.bountyClientGone(c)
	}
	if len(late) > 0 {
		s.structWriteMu.Lock()
		s.meshWrite(nil, nil, late)
		s.structWriteMu.Unlock()
	}
	// The gateway leaves these streams when it hears of the arrival. Closed
	// sooner, it would think the host had died.
	for _, l := range links {
		time.AfterFunc(travelLinger, l.close)
	}
}

// stays gives the ship back to its crew after the abort.
func (s *Server) stays(t *trip, reason string, since time.Time) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if e := s.world.Ents[t.ship]; e != nil {
		e.Data.(*sim.ShipState).Held = false
		if v := s.vehicleOf(e); v != nil {
			v.handed = false
		}
	}
	for _, c := range t.crew {
		c.ident.mesh.away.Store(false)
		c.ident.mesh.shut = false
		c.catchUpFor(time.Since(since))
	}
	t.told = "" // the gate waits for this answer, whatever was said before
	s.refuse(t, reason)
	for _, c := range t.crew {
		c.frozen.Store(false)
	}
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
