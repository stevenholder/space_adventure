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
	"space-adventure/server/internal/defs"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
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
func (s *Server) callHandler(secret []byte, do func(context.Context, *mesh.Call) (meshAnswer, error)) http.HandlerFunc {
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
		answer, err := do(r.Context(), &call)
		if err != nil {
			log.Printf("travel: %s: %v", call.Transfer, err)
			http.Error(w, "nobody knows", http.StatusInternalServerError)
			return
		}
		_, _ = w.Write(encodeJSON(answer))
	}
}

// expect keeps room for a ship, or keeps it longer.
func (s *Server) expect(_ context.Context, call *mesh.Call) (meshAnswer, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if !s.travels() || s.closing || s.mesh.noTravel || !s.mesh.live() || s.mesh.state.Load() != "ready" || len(call.Characters) == 0 {
		return meshAnswer{Reason: refusedUnavailable}, nil
	}
	x := s.mesh.expect[call.Transfer]
	if x == nil {
		// Any ship may leave a planet, or two full places would block each other.
		if a := s.inLine(call.Ship, len(call.Characters), s.inSpace()); a.Reason != "" {
			return a, nil
		}
		x = &expected{chars: call.Characters, waiting: map[string]*client{}}
		s.mesh.expect[call.Transfer] = x
	}
	x.until = time.Now().Add(expectFor)
	return meshAnswer{}, nil
}

// hasRoom is whether n more may come into this host's place, whole: into its
// reserve too (docs/PLAYER-LIMITS.md "The limits"). Under s.mu.
func (s *Server) hasRoom(n int, whole bool) bool {
	n += len(s.clients)
	for _, x := range s.mesh.expect {
		n += len(x.chars)
	}
	for _, c := range s.seats {
		if c.coming {
			n++
		}
	}
	room := s.mesh.limits.Now().Place(s.mesh.place.ID)
	if !whole {
		room.Cap -= room.Reserve
	}
	return n <= room.Cap
}

// admit gives c, who logs in, a place in the world, or closes it. Whoever
// stands there already never gets here, nor who comes from private training.
func (s *Server) admit(c *client) bool {
	if s.mesh == nil {
		return true
	}
	l := c.link.Load()
	s.mu.Lock()
	recent := l != nil && l.room == mesh.RoomRecent
	// Ships that wait go first: whoever is aboard is playing already. What only
	// the reserve has room for is not what they wait for, but in space.
	first := len(s.mesh.line) == 0 || recent && !s.inSpace()
	ok := l != nil && (l.room == mesh.RoomAlways || first && s.hasRoom(1, recent))
	if !ok {
		logins.WithLabelValues("no_room").Inc()
	}
	c.coming = ok // counted until it is one of s.clients
	s.mu.Unlock()
	switch {
	case ok:
		return true
	case l != nil && l.stream:
		c.closeCode(mesh.CloseNoRoom)
	default:
		c.closeCode(websocket.CloseTryAgainLater)
	}
	c.teardown()
	return false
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
	s.forgetBerths(time.Now())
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
	frames := [][]byte{s.terrainF, s.collidersF, s.propsF}
	if s.pack != nil {
		frames = [][]byte{s.pack.frame, s.terrainF}
	}
	for _, f := range frames {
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
	ship := &snap.Vehicle
	if snap.Loaner {
		ship = nil
	}
	chars, err := s.mesh.host.Commit(ctx, call.Transfer, mesh.Snapshot{Version: call.Version, Tick: call.Tick, JSON: string(call.Snapshot), Vehicle: ship}, arrivals)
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
			st.ID = bankKey(ch.Token())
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
	def := s.reg.Vehicles[snap.Vehicle.Def]
	if def == nil || def.Moves != defs.MovesAir || snap.Vehicle.ID == "" {
		return nil, fmt.Errorf("no such ship as %q", snap.Vehicle.Def)
	}
	if err := check(snap.Vehicle.Stacks); err != nil {
		return nil, err
	}
	seats := map[uint16]bool{}
	for _, w := range snap.Crew {
		if w.Seat < 1 || int(w.Seat) > len(def.Seats) || seats[w.Seat] {
			return nil, fmt.Errorf("seat %d", w.Seat)
		}
		seats[w.Seat] = true
		if err := check(w.Row.Inventory); err != nil {
			return nil, err
		}
		for _, st := range w.Storage {
			if st.ID != "bank" {
				return nil, fmt.Errorf("storage %q", st.ID)
			}
			if err := check(st.Stacks); err != nil {
				return nil, err
			}
		}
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
	known, knownCrew := s.takeGhost(snap.Host, snap.OldID)
	rec := s.arriveIn(snap)
	ship := s.stand(rec, known, snap.Pos, sim.Quat(snap.Quat))
	ship.Vel, ship.Health = [3]float64(snap.Vel), snap.Health
	v := ship.Data.(*sim.ShipState)
	v.Omega = snap.Omega
	if v.Grounded, v.Space, ship.Flags = false, s.isSpace(snap.Pos), 0; v.Space {
		ship.Flags = protocol.FlagSpace
	}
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
			State: st, PrevLook: st.Facing, Health: w.Vitals.Health, EquippedWeapon: w.InHand, Magazine: w.Magazine, Paid: w.Paid, PaidItem: w.PaidItem,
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
		c.char = t.ID
		c.ident = newIdentity(ctx, s.store, s.reg, t.Token(), t.Row.Name, [3]float64(snap.Pos), t.Row)
		s.meshAttach(c, c.ident)
		c.loadAllegiance()
		s.nowBuilds(c)
		c.ident.mesh.arrived = true
		if !rec.temp {
			c.ident.mesh.ship = rec.ID
		}
		came = append(came, c.ident.copyRow()) // nobody else has it yet
		v.Seats[w.Seat] = c.id
		c.seatVehicle, c.seat = ship.ID, w.Seat
		c.sat = s.seatedIn(c, rec)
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
	rec.crew = came
	for _, c := range crew {
		c.ident.mesh.crew = came // before anybody can save one of them
		c.ident.start()
		arrive := protocol.EncodeTransfer(protocol.Transfer{ID: transfer, Phase: protocol.PhaseArrive, Place: s.mesh.place.ID,
			Offset: (*[3]float64)(&snap.Offset), Turn: (*[4]float64)(snap.Turn), Spin: (*[3]float64)(snap.Spin), IDs: ids})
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

// arriveIn is the record of a ship that comes in. One that is here already is
// from a crossing the database forgot (recoverLate): it is as it came, once more.
// Under s.mu.
func (s *Server) arriveIn(snap *shipSnapshot) *vehicle {
	if old := s.vehicles[snap.Vehicle.ID]; old != nil {
		if old.ent != nil {
			s.world.Remove(old.ent.ID)
		}
		snap.Vehicle.Rev = max(snap.Vehicle.Rev, old.Rev)
	}
	s.mesh.arriving = slices.DeleteFunc(s.mesh.arriving, func(r store.Vehicle) bool { return r.ID == snap.Vehicle.ID })
	v := s.addVehicle(&vehicle{Vehicle: snap.Vehicle, stored: !snap.Loaner, public: snap.Loaner, temp: snap.Loaner})
	if err := s.normalizeHold(v); err != nil {
		log.Printf("travel: the hold of %s: %v", v.ID, err)
	}
	return v
}

// openSpace is a point clear of the first open planet's border, over its port,
// and of every ship. Under s.mu.
func (s *Server) openSpace() sim.Vec {
	p := s.firstPlanet()
	over := sim.NewCrossing(p, s.mesh.here, s.unix()).Pos(sim.Vec{0, p.Leave + 200, 0})
	for n := 0; ; n++ { // side by side, further and further out
		at := over.Add(sim.Vec{float64(n%5-2) * 40, 0, float64(n/5) * 40})
		if !slices.ContainsFunc(s.worldEnts, func(e *sim.Ent) bool { return sim.Vec(e.Pos).Sub(at).Len() < 30 }) {
			return at
		}
	}
}

// firstPlanet is Haven: the first planet anybody may enter.
func (s *Server) firstPlanet() *defs.Place {
	i := slices.IndexFunc(s.reg.System, func(p defs.Place) bool { return !p.Space() && p.Closed == "" })
	return &s.reg.System[i]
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
	// The ones whose whole crew was deleted meanwhile are where they came in.
	s.mu.Lock()
	rest := s.mesh.arriving
	s.mesh.arriving = nil
	for _, r := range rest {
		if bad := s.loadVehicle(r); bad != nil && err == nil {
			err = bad
		} else if v := s.vehicles[r.ID]; v != nil {
			s.vehicleChanged(v)
		}
	}
	s.mu.Unlock()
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
