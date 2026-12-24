// A crossing between two hosts of the mesh, as the host a ship enters sees it
// (docs/SERVER-MESH.md "A crossing"). travel.go is the other side.
//
// It keeps room for a ship that is coming, commits the crossing in the
// database when the ship is handed over, and from that moment the characters
// are its own: they carry on from the snapshot, on the stream the gateway has
// opened ahead, or without one until the gateway finds them.
package server

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"slices"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// expectFor is how long room is kept after it was last asked for: a little
// longer than the reservation in the database (10 s), which decides.
const expectFor = 12 * time.Second

// expected is a ship on its way here. Under s.mu.
type expected struct {
	chars   []string
	until   time.Time
	waiting map[string]*client // streams opened ahead, by character
}

// callHandler takes a signed Call of another host. do answers with why not,
// or with an error when it does not know.
func (s *Server) callHandler(secret []byte, do func(context.Context, *mesh.Call) (string, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var call mesh.Call
		body, err := io.ReadAll(io.LimitReader(r.Body, travelMaxBody))
		if err == nil {
			err = mesh.Verify(secret, string(body), s.mesh.host.UID, &call)
		}
		if err != nil {
			http.Error(w, err.Error(), http.StatusForbidden)
			return
		}
		reason, err := do(r.Context(), &call)
		if err != nil {
			log.Printf("travel: %s: %v", call.Transfer, err)
			http.Error(w, "nobody knows", http.StatusInternalServerError)
			return
		}
		_, _ = w.Write(encodeJSON(meshAnswer{reason}))
	}
}

// expect keeps room for a ship, or keeps it longer.
func (s *Server) expect(_ context.Context, call *mesh.Call) (string, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if !s.travels() || s.closing || s.mesh.noTravel || !s.mesh.live() || s.mesh.state.Load() != "ready" || len(call.Characters) == 0 {
		return refusedUnavailable, nil
	}
	x := s.mesh.expect[call.Transfer]
	if x == nil {
		n := len(s.clients) + len(call.Characters)
		for _, o := range s.mesh.expect {
			n += len(o.chars)
		}
		if n > s.mesh.capacity {
			return refusedFull, nil
		}
		x = &expected{chars: call.Characters, waiting: map[string]*client{}}
		s.mesh.expect[call.Transfer] = x
	}
	x.until = time.Now().Add(expectFor)
	return "", nil
}

// unexpect forgets a ship that turned away.
func (s *Server) unexpect(_ context.Context, call *mesh.Call) (string, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.dropExpected(call.Transfer)
	return "", nil
}

func (s *Server) dropExpected(id string) {
	if x := s.mesh.expect[id]; x != nil {
		delete(s.mesh.expect, id)
		for _, c := range x.waiting {
			if l := c.link.Load(); l != nil {
				l.close()
			}
		}
	}
}

// expireArrivals forgets ships that never came. Under s.mu.
func (s *Server) expireArrivals() {
	for id, x := range s.mesh.expect {
		if time.Now().After(x.until) {
			s.dropExpected(id)
		}
	}
}

// ahead is a stream for a character that is still on its way: it is told the
// place, and waits. False: nobody expects it.
func (s *Server) ahead(c *client, transfer, char string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	x := s.mesh.expect[transfer]
	if x == nil || !slices.Contains(x.chars, char) || x.waiting[char] != nil {
		return false
	}
	x.waiting[char] = c
	var place [][]byte
	for _, f := range [][]byte{s.terrainF, s.collidersF, s.propsF} {
		if protocol.TypeOf(f) != protocol.MsgTerrain || !s.inSpace() {
			place = append(place, protocol.EncodePlaceData(f))
		}
	}
	c.send(msg{replay: place})
	return true
}

// ---- the arrival ----------------------------------------------------------

// prepare is the handed over ship: check it, commit it, carry on with it.
func (s *Server) prepare(ctx context.Context, call *mesh.Call) (string, error) {
	snap, err := s.readSnapshot(call.Version, call.Snapshot)
	if err != nil {
		log.Printf("travel: %s refused: %v", call.Transfer, err)
		return refusedUnavailable, nil
	}
	s.mu.Lock()
	x := s.mesh.expect[call.Transfer]
	ok := !s.closing && x != nil && len(x.chars) == len(snap.Crew)
	if ok {
		for _, w := range snap.Crew {
			ok = ok && slices.Contains(x.chars, w.CharacterID)
		}
		x.until = time.Now().Add(expectFor)
	}
	s.mu.Unlock()
	if !ok {
		return refusedUnavailable, nil // F20
	}
	reason, err := s.commit(ctx, call, snap)
	if err != nil {
		// The database may have done it. Whoever reads the row first decides,
		// and if it is ours the ship has to appear.
		s.mesh.crossing.Add(1)
		go func() {
			defer s.mesh.crossing.Done()
			for s.meshAgain() {
				ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
				_, err := s.commit(ctx, call, snap)
				cancel()
				if err == nil {
					return
				}
			}
		}()
	}
	return reason, err
}

// commit moves the ship's crew here in the database, and then in the world.
func (s *Server) commit(ctx context.Context, call *mesh.Call, snap *shipSnapshot) (string, error) {
	arrivals := make([]mesh.Arrival, len(snap.Crew))
	for i := range snap.Crew {
		w := &snap.Crew[i]
		arrivals[i] = mesh.Arrival{CharacterID: w.CharacterID, Row: &w.Row, Storage: w.Storage}
	}
	chars, err := s.mesh.host.Commit(ctx, call.Transfer, mesh.Snapshot{Version: call.Version, Tick: call.Tick, JSON: string(call.Snapshot)}, arrivals)
	for _, final := range []error{mesh.ErrTransfer, mesh.ErrNotOwner, mesh.ErrPlaceLost, mesh.ErrLeaseLost, mesh.ErrSnapshot, mesh.ErrIDTaken} {
		if errors.Is(err, final) {
			log.Printf("travel: %s refused: %v", call.Transfer, err)
			return refusedUnavailable, nil
		}
	}
	if err != nil {
		return "", err
	}
	got := make([]*mesh.Taken, 0, len(chars))
	for _, ch := range chars {
		i := slices.IndexFunc(snap.Crew, func(w traveller) bool { return w.CharacterID == ch.ID })
		if i < 0 {
			continue
		}
		w := &snap.Crew[i]
		row := w.Row.Clone()
		row.Token = ch.Token()
		row.Planet = s.mesh.place.ID
		t := &mesh.Taken{Character: ch, Row: &row}
		for _, st := range w.Storage {
			st.Owner = ch.Token()
			if st.ID == "bank" {
				st.ID = bankKey(ch.Token())
			} else {
				st.ID = cargoKey(ch.Token(), st.Item)
			}
			t.Storage = append(t.Storage, st)
		}
		got = append(got, t)
	}
	s.activate(call.Transfer, snap, got)
	return "", nil
}

// readSnapshot checks what another host sent before anything is done with it.
func (s *Server) readSnapshot(version int, raw []byte) (*shipSnapshot, error) {
	if version != mesh.SnapshotVersion {
		return nil, mesh.ErrSnapshot
	}
	var snap shipSnapshot
	if err := json.Unmarshal(raw, &snap); err != nil {
		return nil, err
	}
	if len(snap.Crew) == 0 {
		return nil, errors.New("nobody aboard")
	}
	uids := map[int64]bool{}
	check := func(stacks store.Stacks) error {
		for _, st := range stacks {
			if _, ok := s.reg.Items[st.Item]; !ok {
				return fmt.Errorf("unknown item %q", st.Item)
			}
			if st.UID != 0 && uids[st.UID] {
				return fmt.Errorf("item %d is there twice", st.UID)
			}
			uids[st.UID] = true
		}
		return nil
	}
	seats := map[uint16]bool{}
	for _, w := range snap.Crew {
		if w.Seat < 1 || int(w.Seat) > len(s.reg.Vehicles[sim.ShipItemID].Seats) || seats[w.Seat] {
			return nil, fmt.Errorf("seat %d", w.Seat)
		}
		seats[w.Seat] = true
		if err := check(w.Row.Inventory); err != nil {
			return nil, err
		}
		for _, st := range w.Storage {
			if err := check(st.Stacks); err != nil {
				return nil, err
			}
		}
	}
	if snap.Owner != "" && !slices.ContainsFunc(snap.Crew, func(w traveller) bool { return w.CharacterID == snap.Owner }) {
		return nil, errors.New("its owner is not aboard")
	}
	return &snap, nil
}

// activate puts a committed ship and its crew into the world, once: a repeat
// finds them there.
func (s *Server) activate(transfer string, snap *shipSnapshot, got []*mesh.Taken) {
	ctx := context.Background()
	s.mu.Lock()
	if s.closing || len(got) == 0 || s.mesh.idents[got[0].Token()] != nil {
		s.mu.Unlock()
		return
	}
	owner, name := got[0].Token(), got[0].Row.Name // unless its owner was deleted on the way
	for _, t := range got {
		if t.ID == snap.Owner {
			owner, name = t.Token(), t.Row.Name
		}
	}
	known, knownCrew := s.takeGhost(snap.Host, snap.OldID)
	ship := s.addShip(known, owner, name, snap.Pos, snap.Vel, snap.Quat, snap.Health)
	v := ship.Data.(*sim.ShipState)
	v.Omega = snap.Omega
	s.syncWorldEnts()

	ids := s.ghostNames(snap.Host, true)
	for there, here := range snap.Names {
		if s.isHere(here) {
			ids[there] = here
		}
	}
	ids[snap.OldID] = ship.ID
	s.mesh.twins[ship.ID] = twin{snap.Host, snap.OldID}
	waiting := map[string]*client{}
	if x := s.mesh.expect[transfer]; x != nil {
		waiting = x.waiting
		delete(s.mesh.expect, transfer)
	}
	var crew []*client
	var came []*rowCopy
	now := time.Now()
	for _, t := range got {
		w := &snap.Crew[slices.IndexFunc(snap.Crew, func(w traveller) bool { return w.CharacterID == t.ID })]
		c := waiting[t.ID]
		if c == nil || ended(c) {
			c = &client{srv: s, done: make(chan struct{}), session: ctx}
		}
		if c.id = knownCrew[w.OldID]; c.id == 0 {
			s.nextID++
			c.id = s.nextID
		}
		ids[w.OldID] = c.id
		s.mesh.twins[c.id] = twin{snap.Host, w.OldID}
		c.taken, c.seatToken, c.arrivedAt = t, t.Token(), now
		for _, st := range t.Storage {
			if _, err := s.loadRowLocked(st); err != nil {
				log.Printf("travel: storage of character %s: %v", t.ID, err)
			}
		}
		st := sim.SpawnState(s.terrain)
		st.Pos, st.Vel, st.Grounded = sim.ComposeSeat(sim.VehicleDef(ship), sim.Vec(ship.Pos), sim.Quat(ship.Quat), w.Seat), snap.Vel, false
		c.entity = &entity{ID: c.id, Name: SanitizeName(t.Row.Name, c.id), Body: t.Row.Body, Hair: t.Row.Hair, Skin: t.Row.Skin, Suit: t.Row.Suit,
			State: st, PrevLook: st.Facing, Health: w.Vitals.Health, EquippedWeapon: w.InHand, Magazine: w.Magazine,
			ReloadUntil: s.tickNo + w.ReloadTicks}
		if t.Row.AccountID == "" { // a guest has no looks
			c.entity.Body, c.entity.Hair, c.entity.Skin, c.entity.Suit = "", "", "", ""
		}
		c.vitals = w.Vitals
		c.aggressorUntil = s.tickNo + w.Aggressor
		c.wieldMelee.Store(w.WieldMelee)
		c.cooldowns = map[string]time.Time{}
		for item, ms := range w.CooldownMs {
			c.cooldowns[item] = now.Add(time.Duration(ms) * time.Millisecond)
		}
		c.rate, c.chatRate = newCmdRate(now), newChatRate(now)
		c.airborneAt = float64(s.tickNo) / sim.TickHz
		c.ident = newIdentity(ctx, s.store, s.reg, t.Token(), t.Row.Name, [3]float64(snap.Pos), t.Row)
		s.meshAttach(c, c.ident)
		c.ident.mesh.arrived = true
		came = append(came, c.ident.copyRow()) // nobody else has it yet
		v.Seats[w.Seat] = c.id
		c.seatVehicle, c.seat = ship.ID, w.Seat
		c.shipPos, c.shipQuat = ship.Pos, ship.Quat
		c.inMu.Lock()
		c.ackSeq.Store(uint32(w.Ack))
		c.input.Store(w.Input)
		c.inQ = append(c.inQ[:0], w.Inputs...)
		c.inMu.Unlock()
		c.catchUpFor(travelFreeze)
		if s.seats == nil {
			s.seats = map[string]*client{}
		}
		if s.seated == nil {
			s.seated = map[*client]struct{}{}
		}
		s.seats[c.seatToken] = c
		s.seated[c] = struct{}{}
		crew = append(crew, c)
	}
	for _, c := range crew {
		c.ident.mesh.crew = came // before anybody can save one of them
		c.ident.start()
		arrive := protocol.EncodeTransfer(protocol.Transfer{ID: transfer, Phase: protocol.PhaseArrive, Place: s.mesh.place.ID,
			Offset: (*[3]float64)(&snap.Offset), IDs: ids})
		c.send(msg{replay: append(append([][]byte{arrive}, s.worldFrames(c)...), lookFrames(c.entity)...)})
		s.publish(c)
	}
	for _, c := range crew {
		if c.link.Load() == nil {
			// Nobody has asked for them yet: the same ten seconds as after a
			// lost connection.
			c.hand = make(chan struct{})
			go func(hand chan struct{}) {
				if c.linger(hand) {
					c.finish()
				}
			}(c.hand)
		}
	}
	s.mu.Unlock()
	crossings.WithLabelValues("arrived").Inc()

	for _, c := range crew {
		s.settleIn(c)
	}
	// The first save ends the crossing: from here a crash restores this. One
	// for all, or a crash between two would leave a part of the crew behind;
	// meshFlush sees to that if one of them is saved before this.
	rows := make([]*rowCopy, len(crew))
	for i, c := range crew {
		rows[i] = c.ident.copyRow() // before structWriteMu, as a command does
	}
	s.structWriteMu.Lock()
	for _, row := range rows {
		s.mesh.unsaved.add(row, nil, nil)
	}
	s.meshFlush(nil)
	s.structWriteMu.Unlock()
}

// addShip puts owner's ship into the world, in flight, under a new id if id is
// 0. Under s.mu; call syncWorldEnts after it.
func (s *Server) addShip(id uint32, owner, name string, pos, vel sim.Vec, quat [4]float64, health int) *sim.Ent {
	if s.ownerNames == nil {
		s.ownerNames = map[string]string{}
	}
	s.ownerNames[owner] = name
	v := sim.NewShipState(s.reg.Vehicles[sim.ShipItemID], owner)
	v.OwnerName, v.Grounded = name, false
	v.Space = pos.Len() >= s.terrain.Datum()-terrain.PlanetRadius+sim.SpaceRadius
	if id == 0 {
		id = s.nextWorldID()
	}
	e := &sim.Ent{ID: id, Kind: sim.EntityKind(protocol.EntityTypeShip), Pos: [3]float64(pos), Vel: [3]float64(vel),
		Quat: quat, Health: health, Def: v.Def.ID, Data: v}
	if v.Space {
		e.Flags = protocol.FlagSpace
	}
	s.world.Add(e)
	return e
}

// boardInSpace seats a joining character in its ship, in flight: there is
// nothing else to be on. The ship is the one it left a moment ago, or stands
// where it was last saved. Under s.mu, before the character is published.
func (s *Server) boardInSpace(c *client) {
	owner := c.ownerKey()
	ship := s.shipOf(owner)
	if ship == nil {
		pos, quat := s.openSpace(), [4]float64{0, 0, 0, 1}
		if safe := s.savedHere(c); safe != nil && !safe.Foot {
			pos, quat = sim.Vec(safe.Pos), safe.Quat
		}
		ship = s.addShip(0, owner, c.entity.Name, pos, sim.Vec{}, quat, s.reg.Vehicles[sim.ShipItemID].Health)
	}
	s.syncWorldEnts()
	ship.Data.(*sim.ShipState).Seats[1] = c.id
	c.seatVehicle, c.seat = ship.ID, 1
	c.shipPos, c.shipQuat = ship.Pos, ship.Quat
	c.entity.State.Pos = sim.ComposeSeat(sim.VehicleDef(ship), sim.Vec(ship.Pos), sim.Quat(ship.Quat), 1)
	c.entity.State.Grounded = false
}

// openSpace is a point well clear of the first open planet's border.
func (s *Server) openSpace() sim.Vec {
	for i := range s.reg.System {
		if p := &s.reg.System[i]; !p.Space() && p.Closed == "" {
			return shift(p, s.mesh.here).Add(sim.Vec{0, p.Leave + 200, 0})
		}
	}
	return sim.Vec{}
}

// RecoverArrivals brings back everybody whose crossing committed to a host of
// this place that died before its first save (SERVER-MESH "If the new owner
// dies"). Call it after SetStore, before serving.
func (s *Server) RecoverArrivals(ctx context.Context) error {
	if !s.travels() {
		return nil
	}
	found, err := s.mesh.host.Recover(ctx, s.mesh.place)
	for _, r := range found {
		snap, bad := s.readSnapshot(r.Snapshot.Version, []byte(r.Snapshot.JSON))
		if bad != nil {
			return fmt.Errorf("recovering %s: %w", r.TransferID, bad)
		}
		log.Printf("travel: %s: %d character(s) arrive again", r.TransferID, len(r.Characters))
		s.activate(r.TransferID, snap, r.Characters)
	}
	return err
}

// recoverLate is RecoverArrivals for one character while the host runs: a
// standby that lacked the last commits became the database, and it has them
// back in an arrival this host finished long ago, and dropped since. No lock
// held.
func (s *Server) recoverLate(token string) {
	s.mesh.late.Lock()
	defer s.mesh.late.Unlock()
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	r, err := s.mesh.host.RecoverLate(ctx, s.mesh.place, token)
	if err != nil {
		if !errors.Is(err, mesh.ErrHeld) && !errors.Is(err, mesh.ErrTransfer) {
			log.Printf("travel: a late arrival: %v", err)
		}
		return // the next login tries again
	}
	snap, err := s.readSnapshot(r.Snapshot.Version, []byte(r.Snapshot.JSON))
	if err != nil {
		log.Printf("travel: recovering %s: %v", r.TransferID, err)
		return
	}
	// The ship they were dropped from may still be here.
	s.mu.Lock()
	for _, c := range r.Characters {
		if ship := s.shipOf(c.Token()); ship != nil && ship.Data.(*sim.ShipState).Empty() {
			s.world.Remove(ship.ID)
		}
	}
	s.mu.Unlock()
	log.Printf("travel: %s: %d character(s) arrive again, late", r.TransferID, len(r.Characters))
	s.activate(r.TransferID, snap, r.Characters)
}

// waitAhead makes l a stream opened ahead of an arrival: it is quiet until
// then, and only pings tell that it lives.
func waitAhead(l *link) {
	l.conn.SetPongHandler(func(data string) error {
		l.conn.SetReadDeadline(time.Now().Add(silentTimeout))
		return l.onPong(data)
	})
}
