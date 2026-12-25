// Ships on the other side of a border (docs/SERVER-MESH.md "Distance and
// borders"). Every tick a mesh host tells the host beyond a border which ships
// it has near it. That one shows them as ghosts: ordinary entities to every
// client, solid to other ships, and nothing else. They are in no list that can
// be shot at, boarded or saved.
//
// Nobody watching may notice a crossing, so a ship keeps the id it is known
// by on each side: the host it enters takes over the ghost's id, and the one
// it leaves keeps its own for the ghost that takes its place.
//
// ponytail: everything about a ship goes along in every frame, as JSON. A
// binary row once a border is crowded enough to show in a measurement.
package server

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"maps"
	"math"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

const (
	neighbourRange = 600.0 // metres from the border, on either side
	neighbourMax   = 256   // ships taken from one host
	ghostStay      = 1.0   // seconds a ghost flies on without news
	ghostGear      = time.Second
)

// neighbourFrame is what a host has near a border at one of its ticks.
// Positions are already the receiver's.
type neighbourFrame struct {
	Host  string          `json:"host"`
	Place string          `json:"place"`
	Tick  uint32          `json:"tick"`
	Ships []neighbourShip `json:"ships"`
}

// neighbourShip is one of them. Yours is the id the receiver knew it by when
// it was there, 0 if it never was.
type neighbourShip struct {
	ID     uint32           `json:"id"`
	Yours  uint32           `json:"yours,omitempty"`
	Pos    sim.Vec          `json:"pos"`
	Vel    sim.Vec          `json:"vel"`
	Quat   [4]float64       `json:"quat"`
	Health int              `json:"health"`
	Flags  uint8            `json:"flags"`
	Data   string           `json:"data"` // of its spawn row
	Riders []neighbourRider `json:"riders,omitempty"`

	was twin // Yours, if that host has the place
}

type neighbourRider struct {
	ID     uint32            `json:"id"`
	Yours  uint32            `json:"yours,omitempty"`
	Seat   uint16            `json:"seat"`
	Health int               `json:"health"`
	Flags  uint8             `json:"flags"`
	Data   string            `json:"data"`
	Char   string            `json:"char,omitempty"` // the character's public id
	Held   string            `json:"held,omitempty"`
	Worn   map[string]string `json:"worn,omitempty"` // looks and armor, by slot

	c   *client // whose gear the feed adds
	was twin
}

// ghost is a ship of another host as this one shows it. Under s.mu.
type ghost struct {
	id     uint32
	host   string
	theirs uint32 // its id there; 0 until the host it went to has said so
	ship   neighbourShip
	at     float64 // when it was where ship says, in this host's seconds
	heard  float64
	pos    sim.Vec // now
	riders []ghostRider
}

type ghostRider struct {
	id uint32
	neighbourRider
}

// neighbour is what was heard from one host. Under s.mu.
type neighbour struct {
	frame *neighbourFrame // not yet looked at
	tick  uint32
	clock float64 // this host's seconds minus its own
	set   bool
}

// twin is what something here was called at the host it came from.
type twin struct {
	host string
	id   uint32
}

// ---- telling --------------------------------------------------------------

// startNeighbours opens a feed to every place beyond a border of this one.
func (s *Server) startNeighbours(ctx context.Context, m *meshState) {
	if m.here == nil {
		return
	}
	for i := range s.reg.System {
		if p := &s.reg.System[i]; p.Space() != m.here.Space() && p.Closed == "" {
			ch := make(chan *neighbourFrame, 1)
			m.feeds[p] = ch
			m.wg.Go(func() { s.feedNeighbour(ctx, m, p, ch) })
		}
	}
}

// tellNeighbours hands this tick's ships near a border to the feeds. Under
// s.mu, after the world stepped.
func (s *Server) tellNeighbours(tick uint32) {
	near := map[*defs.Place][]neighbourShip{}
	for _, e := range s.worldEnts {
		v, ok := e.Data.(*sim.ShipState)
		if !ok || v.Rail || e.Flags&protocol.FlagGrounded != 0 { // one that stands is in a station, out of sight
			continue
		}
		to, gap, _, _ := s.border(sim.Vec(e.Pos), sim.Vec(e.Vel))
		if to != nil && math.Abs(gap) <= neighbourRange {
			near[to] = append(near[to], s.neighbourShip(e, v, to))
		}
	}
	for to, ch := range s.mesh.feeds {
		ships := near[to]
		if len(ships) == 0 && !s.mesh.told[to] {
			continue
		}
		s.mesh.told[to] = len(ships) > 0 // the last one says that they are gone
		f := &neighbourFrame{Host: s.mesh.host.UID, Place: s.mesh.here.ID, Tick: tick, Ships: ships}
		select {
		case <-ch: // the feed is behind: only the newest counts
		default:
		}
		ch <- f
	}
}

func (s *Server) neighbourShip(e *sim.Ent, v *sim.ShipState, to *defs.Place) neighbourShip {
	out := neighbourShip{ID: e.ID, was: s.mesh.twins[e.ID], Pos: sim.Vec(e.Pos).Add(shift(s.mesh.here, to)), Vel: sim.Vec(e.Vel),
		Quat: e.Quat, Health: e.Health, Flags: e.Flags, Data: string(spawnData(e))}
	for seat, who := range v.Seats {
		c := s.clients[who]
		if who == 0 || c == nil {
			continue
		}
		r := neighbourRider{ID: who, was: s.mesh.twins[who], Seat: uint16(seat), Health: c.entity.Health, Flags: c.flags(s.tickNo),
			Data: string(playerSpawnData(c.entity)), Worn: map[string]string{}, c: c}
		if c.ident != nil && c.ident.mesh != nil {
			r.Char = c.ident.mesh.char.ID
		}
		for slot, look := range map[string]string{slotHair: c.entity.Hair, slotSkin: c.entity.Skin, slotSuit: c.entity.Suit} {
			if look != "" {
				r.Worn[slot] = look
			}
		}
		out.Riders = append(out.Riders, r)
	}
	return out
}

// feedNeighbour sends frames to whichever host has the place to, one after
// the other.
func (s *Server) feedNeighbour(ctx context.Context, m *meshState, to *defs.Place, frames <-chan *neighbourFrame) {
	type gear struct {
		held string
		worn map[string]string
		at   time.Time
	}
	known := map[*client]gear{}
	var there *mesh.Transfer
	silent := false
	for {
		var f *neighbourFrame
		select {
		case <-ctx.Done():
			return
		case f = <-frames:
		}
		// What they wear is read here: it needs a lock that comes before s.mu.
		now := time.Now()
		for i := range f.Ships {
			for j := range f.Ships[i].Riders {
				r := &f.Ships[i].Riders[j]
				g, ok := known[r.c]
				if !ok || now.Sub(g.at) > ghostGear {
					eq := r.c.ident.Snapshot().Equipped
					g = gear{lookOf(heldItem(eq, r.c.wieldMelee.Load())), wornOf(eq), now}
					known[r.c] = g
				}
				r.Held = g.held
				for slot, item := range g.worn {
					if item != "" {
						r.Worn[slot] = item
					}
				}
			}
		}
		maps.DeleteFunc(known, func(_ *client, g gear) bool { return now.Sub(g.at) > 5*ghostGear })

		one, cancel := context.WithTimeout(ctx, travelTimeout)
		err := error(nil)
		if there == nil {
			var r mesh.Route
			if r, err = m.db.HostOf(one, mesh.Place{ID: to.ID}); err == nil {
				there = &mesh.Transfer{ToHost: r.HostUID, ToAddr: r.Addr}
			}
		}
		if err == nil {
			f.nameFor(there.ToHost)
			_, err = s.callHost(one, there, mesh.NeighboursPath, func(c *mesh.Call) { c.Snapshot = encodeJSON(f) })
		}
		cancel()
		if err == nil {
			silent = false
			continue
		}
		if ctx.Err() != nil {
			return
		}
		if !silent {
			silent = true
			log.Printf("travel: %s does not see our ships: %v", to.ID, err)
		}
		there = nil // perhaps another host has it by now
		select {
		case <-ctx.Done():
			return
		case <-time.After(time.Second):
		}
	}
}

// nameFor fills in what host called its ships and people, once theirs.
func (f *neighbourFrame) nameFor(host string) {
	yours := func(was twin) uint32 {
		if was.host == host {
			return was.id
		}
		return 0
	}
	for i := range f.Ships {
		f.Ships[i].Yours = yours(f.Ships[i].was)
		for j := range f.Ships[i].Riders {
			f.Ships[i].Riders[j].Yours = yours(f.Ships[i].Riders[j].was)
		}
	}
}

// ---- hearing --------------------------------------------------------------

// hear takes another host's ships near our border; the tick looks at them.
func (s *Server) hear(_ context.Context, call *mesh.Call) (string, error) {
	var f neighbourFrame
	if err := json.Unmarshal(call.Snapshot, &f); err != nil {
		return "", err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if !s.travels() || s.closing {
		return refusedUnavailable, nil
	}
	from := s.reg.PlaceByID(f.Place)
	if from == nil || from.Space() == s.mesh.here.Space() || f.Host == "" || len(f.Ships) > neighbourMax {
		return "", fmt.Errorf("%d ships of %q: %w", len(f.Ships), f.Place, errors.ErrUnsupported)
	}
	n := s.mesh.heard[f.Host]
	if n == nil {
		n = &neighbour{}
		s.mesh.heard[f.Host] = n
	}
	if !n.set || f.Tick > n.tick {
		n.frame = &f
	}
	return "", nil
}

// stepNeighbours moves the ghosts on. Under s.mu, before the snapshot.
func (s *Server) stepNeighbours(tick uint32) {
	if !s.travels() {
		return
	}
	now := float64(tick) * sim.DT
	for host, n := range s.mesh.heard {
		if n.frame != nil {
			s.applyNeighbours(host, n, now)
			n.frame = nil
		} else if now-float64(n.tick)*sim.DT-n.clock > 60 {
			delete(s.mesh.heard, host) // its process has ended, or nothing flies there
		}
	}
	for _, g := range s.mesh.ghosts {
		if now-g.heard > ghostStay {
			s.dropGhost(g)
			continue
		}
		g.pos = g.ship.Pos.Add(g.ship.Vel.Scale(now - g.at))
	}
	for id := range s.mesh.twins {
		if tick%uint32(sim.TickHz) == 0 && !s.isHere(id) {
			delete(s.mesh.twins, id)
		}
	}
	s.tellNeighbours(tick)
}

// isHere is whether id is somebody or something simulated here. Under s.mu.
func (s *Server) isHere(id uint32) bool { return s.clients[id] != nil || s.world.Ents[id] != nil }

func (s *Server) applyNeighbours(host string, n *neighbour, now float64) {
	f := n.frame
	// Both hosts count 20 ticks a second, but a frame arrives now before and
	// now after one of ours. Where a ship is follows from the tick it was sent
	// in, by a clock that hardly moves, so it flies evenly.
	lag := now - float64(f.Tick)*sim.DT
	if d := lag - n.clock; !n.set || math.Abs(d) > .25 {
		n.clock = lag
	} else {
		n.clock += d * .01
	}
	n.set, n.tick = true, f.Tick

	have := map[uint32]*ghost{}
	for _, g := range s.mesh.ghosts {
		if g.host == host && g.theirs != 0 {
			have[g.theirs] = g
		}
	}
	came := map[uint32]bool{} // what crossed to here: a late frame still has it there
	for id, t := range s.mesh.twins {
		if t.host == host && s.isHere(id) {
			came[t.id] = true
		}
	}
	for _, ship := range f.Ships {
		if came[ship.ID] || ship.Yours != 0 && s.isHere(ship.Yours) {
			continue // the other way round: it has not quite left
		}
		g := have[ship.ID]
		delete(have, ship.ID)
		if g == nil {
			g = s.mesh.ghosts[ship.Yours]
		}
		fresh := g == nil
		if fresh {
			g = &ghost{id: ship.Yours}
			if g.id == 0 {
				g.id = s.nextWorldID()
			}
			s.mesh.ghosts[g.id] = g
		}
		g.host, g.theirs, g.ship = host, ship.ID, ship
		g.at, g.heard = float64(f.Tick)*sim.DT+n.clock, now
		if fresh {
			s.broadcast(shipSpawn(g))
		}
		s.seatGhosts(g, ship.Riders)
	}
	for _, g := range have {
		s.dropGhost(g) // it went away from the border, or its pilot left
	}
}

// seatGhosts makes riders the people aboard g.
func (s *Server) seatGhosts(g *ghost, riders []neighbourRider) {
	old := g.riders
	g.riders = nil
	for _, r := range riders {
		if r.Yours != 0 && s.isHere(r.Yours) {
			continue
		}
		now := ghostRider{neighbourRider: r}
		var was *ghostRider
		for i := range old {
			if old[i].ID == r.ID || r.Yours != 0 && old[i].id == r.Yours {
				was = &old[i]
			}
		}
		switch {
		case was != nil:
			now.id = was.id
			if was.Held != r.Held {
				s.broadcast(equippedFrame(now.id, r.Held))
			}
			for slot := range was.Worn {
				if r.Worn[slot] == "" {
					s.broadcast(wornFrame(now.id, slot, ""))
				}
			}
			for slot, item := range r.Worn {
				if was.Worn[slot] != item {
					s.broadcast(wornFrame(now.id, slot, item))
				}
			}
			was.id = 0
		default:
			if now.id = r.Yours; now.id == 0 {
				s.nextID++
				now.id = s.nextID
			}
			for _, frame := range now.frames() {
				s.broadcast(frame)
			}
		}
		g.riders = append(g.riders, now)
	}
	for _, r := range old {
		if r.id != 0 {
			s.broadcast(protocol.EncodeDespawn(protocol.Despawn{EntityID: r.id}))
		}
	}
}

// dropGhost tells everyone that it is gone.
func (s *Server) dropGhost(g *ghost) {
	delete(s.mesh.ghosts, g.id)
	s.seatGhosts(g, nil)
	s.broadcast(protocol.EncodeDespawn(protocol.Despawn{EntityID: g.id}))
}

func shipSpawn(g *ghost) []byte {
	return protocol.EncodeSpawn(protocol.Spawn{EntityID: g.id, EntityType: protocol.EntityTypeShip, Data: []byte(g.ship.Data)})
}

func (r *ghostRider) frames() [][]byte {
	out := [][]byte{protocol.EncodeSpawn(protocol.Spawn{EntityID: r.id, EntityType: protocol.EntityTypePlayer, Data: []byte(r.Data)})}
	for slot, item := range r.Worn {
		out = append(out, wornFrame(r.id, slot, item))
	}
	if r.Held != "" {
		out = append(out, equippedFrame(r.id, r.Held))
	}
	return out
}

// ghosts is every ghost there is, none without the mesh. Under s.mu.
func (s *Server) ghosts() map[uint32]*ghost {
	if s.mesh == nil {
		return nil
	}
	return s.mesh.ghosts
}

// ghostFrames is what a join is told of them. Under s.mu.
func (s *Server) ghostFrames() (out [][]byte) {
	for _, g := range s.ghosts() {
		out = append(out, shipSpawn(g))
		for i := range g.riders {
			out = append(out, g.riders[i].frames()...)
		}
	}
	return out
}

// appendGhosts adds their snapshot rows to b.
func (s *Server) appendGhosts(b []byte) []byte {
	for _, g := range s.ghosts() {
		row := protocol.Entity{ID: g.id, Pos: v3f32(g.pos), Quat: v4f32(g.ship.Quat), Vel: v3f32(g.ship.Vel), Health: healthU16(g.ship.Health), Flags: g.ship.Flags}
		b = protocol.AppendEntity(b, row)
		for i := range g.riders {
			r := &g.riders[i]
			row.ID, row.ParentID, row.Seat, row.Health, row.Flags = r.id, g.id, r.Seat, healthU16(r.Health), r.Flags
			row.Pos = v3f32(sim.ComposeSeat(s.reg.Vehicles[sim.ShipID], g.pos, sim.Quat(g.ship.Quat), r.Seat))
			b = protocol.AppendEntity(b, row)
		}
	}
	return b
}

// ghostRows is how many rows that is.
func (s *Server) ghostRows() (n int) {
	for _, g := range s.ghosts() {
		n += 1 + len(g.riders)
	}
	return n
}

// ---- crossings ------------------------------------------------------------

// leaveGhost puts a ghost in the place of a ship that has just crossed, with
// the same ids, so nobody watching sees it go. The host it went to moves it
// from its next frame on. Under s.mu, before the ship is removed.
func (s *Server) leaveGhost(t *trip, e *sim.Ent) {
	now := float64(s.tickNo) * sim.DT
	g := &ghost{id: e.ID, host: t.tr.ToHost, at: now, heard: now, pos: sim.Vec(e.Pos)}
	g.ship = s.neighbourShip(e, e.Data.(*sim.ShipState), s.mesh.here)
	for _, r := range g.ship.Riders {
		id := r.ID
		r.ID = 0 // not known yet, like the ship's
		g.riders = append(g.riders, ghostRider{id, r})
	}
	s.mesh.ghosts[g.id] = g
}

// takeGhost is the ids under which people here know a ship that arrives from
// host, and forgets the ghost; 0 and none if it was not seen. Under s.mu.
func (s *Server) takeGhost(host string, theirs uint32) (ship uint32, riders map[uint32]uint32) {
	riders = map[uint32]uint32{}
	for _, g := range s.mesh.ghosts {
		if g.host == host && g.theirs == theirs && theirs != 0 {
			delete(s.mesh.ghosts, g.id)
			for _, r := range g.riders {
				riders[r.ID] = r.id
			}
			return g.id, riders
		}
	}
	return 0, riders
}

// ghostNames is what this host calls the ships of host, by the names there or
// the other way round. Under s.mu.
func (s *Server) ghostNames(host string, there bool) map[uint32]uint32 {
	out := map[uint32]uint32{}
	add := func(id, theirs uint32) {
		if there {
			id, theirs = theirs, id
		}
		out[id] = theirs
	}
	for _, g := range s.mesh.ghosts {
		if g.host == host && g.theirs != 0 {
			add(g.id, g.theirs)
			for _, r := range g.riders {
				add(r.id, r.ID)
			}
		}
	}
	return out
}
