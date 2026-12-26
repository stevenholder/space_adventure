package server

import (
	"slices"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// fullEvery is how often a client gets everything again without having missed
// anything: 5 s. It is never needed. If it ever were, nobody would look at a
// body that is not there for longer than that.
const fullEvery = 5 * 20

// snapshots is what a tick tells the clients, made once for all of them: the
// whole world in full rows for those who did not ask for less, and the packed
// rows, all of them and only the changed ones. Under s.mu.
type snapshots struct {
	rows  []protocol.Entity // scratch of snapshotRows
	plain []byte            // a snapshot frame; ack_seq is patched for each client

	at          map[uint32]int // where an entity is in rows
	full, delta []byte         // the shared parts of a snapshot_delta frame

	tick       uint32 // of the packed rows, 0: there are none
	was, now   map[uint32]protocol.PackedEntity
	gone, list []byte // scratch

	// On a planet where players are told of what is near (sight.go), each gets
	// a frame of their own, put together from the same rows.
	far     []bool // by row: only for those who see it; empty: everybody gets everything
	fullAt  []span // by row, in full
	changed []change
	goneIDs int
	plainAt []span // by row, in plain
}

type span struct{ from, to int }

type change struct {
	row int
	at  span // in list
}

// snapshotRows is everything there is this tick: players, the world, and ships
// across the border. Under s.mu.
func (s *Server) snapshotRows() []protocol.Entity {
	rows, far := s.snaps.rows[:0], s.snaps.far[:0]
	for _, c := range s.list {
		q := c.entity.State.OrientationQuat()
		if c.seat != 0 {
			// A seated body's quat is the vehicle's (GDD composition rule);
			// pos/vel were composed after the world stepped.
			if ent, _ := s.vehicleByID(c.seatVehicle); ent != nil {
				q = sim.Quat(ent.Quat)
			}
		}
		rows = append(rows, protocol.Entity{
			ID:       c.entity.ID,
			Pos:      v3f32(c.entity.State.Pos),
			Quat:     v4f32([4]float64(q)),
			Vel:      v3f32(c.entity.State.Vel),
			ParentID: c.seatVehicle,
			Seat:     c.seat,
			Health:   healthU16(c.entity.Health),
			Flags:    c.flags(s.tickNo),
			PitchQ:   c.pitchQ(),
		})
	}
	for _, e := range s.worldEnts {
		rows = append(rows, protocol.Entity{
			ID:     e.ID,
			Pos:    v3f32(e.Pos),
			Quat:   v4f32(e.Quat),
			Vel:    v3f32(e.Vel),
			Health: healthU16(e.Health),
			Flags:  e.Flags,
			PitchQ: e.PitchQ,

			ParentID: e.In,
			Seat:     e.Seat,
		})
	}
	s.snaps.rows = s.appendGhosts(rows)
	if s.pack != nil {
		for range s.list {
			far = append(far, false)
		}
		for _, e := range s.worldEnts {
			far = append(far, s.far(e))
		}
		for len(far) < len(s.snaps.rows) {
			far = append(far, false)
		}
	}
	s.snaps.far = far
	return s.snaps.rows
}

// encode makes the frames of a tick that somebody in list wants.
func (n *snapshots) encode(rows []protocol.Entity, tick uint32, list []*client) {
	n.rows = rows
	plain, packed := false, false
	for _, c := range list {
		if l := c.link.Load(); l != nil {
			plain, packed = plain || !l.delta, packed || l.delta
		}
	}
	if plain {
		n.plain = protocol.AppendSnapshotHeader(n.plain[:0], tick, 0, uint16(len(rows)))
		n.plainAt = n.plainAt[:0]
		for _, e := range rows {
			from := len(n.plain)
			n.plain = protocol.AppendEntity(n.plain, e)
			n.plainAt = append(n.plainAt, span{from, len(n.plain)})
		}
	}
	if !packed {
		n.tick = 0
		return
	}
	if n.at == nil {
		n.at, n.was, n.now = map[uint32]int{}, map[uint32]protocol.PackedEntity{}, map[uint32]protocol.PackedEntity{}
	}
	clear(n.at)
	n.was, n.now = n.now, n.was
	clear(n.now)
	if n.tick != tick-1 {
		clear(n.was) // nobody has it
	}
	n.tick = tick
	n.full = append(n.full[:0], 0, 0, 0, 0) // none gone, count
	n.list = n.list[:0]
	n.fullAt, n.changed = n.fullAt[:0], n.changed[:0]
	for i, e := range rows {
		if _, twice := n.at[e.ID]; twice {
			n.fullAt = append(n.fullAt, span{})
			continue
		}
		n.at[e.ID] = i
		p := protocol.Pack(e)
		n.now[e.ID] = p
		from := len(n.full)
		n.full = protocol.AppendPacked(n.full, e.ID, p, protocol.PackedEntity{})
		n.fullAt = append(n.fullAt, span{from, len(n.full)})
		if was, ok := n.was[e.ID]; !ok || was != p {
			from := len(n.list)
			n.list = protocol.AppendPacked(n.list, e.ID, p, was)
			n.changed = append(n.changed, change{i, span{from, len(n.list)}})
		}
	}
	n.full[2], n.full[3] = byte(len(n.at)), byte(len(n.at)>>8)
	n.gone = n.gone[:0]
	gone := 0
	for id := range n.was {
		if _, here := n.now[id]; !here {
			n.gone = protocol.AppendID(n.gone, id)
			gone++
		}
	}
	n.delta = append(n.delta[:0], byte(gone), byte(gone>>8))
	n.delta = append(n.delta, n.gone...)
	n.goneIDs = gone
	n.delta = append(n.delta, byte(len(n.changed)), byte(len(n.changed)>>8))
	n.delta = append(n.delta, n.list...)
}

// own puts the shared part of a frame together for c, who is not told of
// everything: b with its rows after it. Under s.mu.
func (n *snapshots) own(b []byte, c *client, full bool) []byte {
	seen := func(row int) bool { return !n.far[row] || c.sees[n.rows[row].ID] }
	if full {
		b = append(b, 0, 0, 0, 0)
		count, count16 := 0, len(b)-2
		for i, at := range n.fullAt {
			if at.to > at.from && seen(i) {
				b = append(b, n.full[at.from:at.to]...)
				count++
			}
		}
		b[count16], b[count16+1] = byte(count), byte(count>>8)
		return b
	}
	gone := n.goneIDs + len(c.vanished)
	b = append(b, byte(gone), byte(gone>>8))
	b = append(b, n.gone...)
	for _, id := range c.vanished {
		b = protocol.AppendID(b, id)
	}
	b = append(b, 0, 0)
	count, count16 := 0, len(b)-2
	for _, id := range c.appeared {
		if i, ok := n.at[id]; ok {
			b = append(b, n.full[n.fullAt[i].from:n.fullAt[i].to]...)
			count++
		}
	}
	for _, ch := range n.changed {
		if seen(ch.row) && !slices.Contains(c.appeared, n.rows[ch.row].ID) {
			b = append(b, n.list[ch.at.from:ch.at.to]...)
			count++
		}
	}
	b[count16], b[count16+1] = byte(count), byte(count>>8)
	return b
}

// ownPlain is the same for one who gets full rows.
func (n *snapshots) ownPlain(b []byte, c *client) []byte {
	b = append(b, n.plain[:10]...) // the header
	count := 0
	for i, at := range n.plainAt {
		if !n.far[i] || c.sees[n.rows[i].ID] {
			b = append(b, n.plain[at.from:at.to]...)
			count++
		}
	}
	b[8], b[9] = byte(count), byte(count>>8)
	return b
}

// sendSnapshot enqueues this tick for one client. A full queue drops it: the
// next one makes up for it, being full state or, for a client that is told
// only the changes, a full one again.
func (c *client) sendSnapshot(n *snapshots, tick uint32) {
	defer func() { c.appeared, c.vanished = c.appeared[:0], c.vanished[:0] }()
	l := c.link.Load()
	if l == nil {
		return
	}
	ack := uint16(c.ackSeq.Load())
	b := c.srv.snapPool.Get().([]byte)[:0]
	if l.delta {
		var own [2]protocol.Entity
		k := 0
		for _, id := range [2]uint32{c.entity.ID, c.seatVehicle} {
			if i, ok := n.at[id]; ok && id != 0 {
				own[k] = n.rows[i]
				k++
			}
		}
		kind, shared := protocol.SnapshotDelta, n.delta
		if l.told != tick-1 || l.told == 0 || (tick+c.entity.ID)%fullEvery == 0 {
			kind, shared = protocol.SnapshotFull, n.full
		}
		b = protocol.AppendDeltaHeader(b, tick, ack, kind, own[:k])
		if len(n.far) > 0 {
			b = n.own(b, c, kind == protocol.SnapshotFull)
		} else {
			b = append(b, shared...)
		}
	} else {
		if len(n.far) > 0 {
			b = n.ownPlain(b, c)
		} else {
			b = append(b, n.plain...)
		}
		b[6], b[7] = byte(ack), byte(ack>>8)
	}
	select {
	case l.out <- msg{data: b, pooled: true}:
		l.told = tick
	default:
		l.told = 0
		snapshotsDropped.Inc()
		c.srv.snapPool.Put(b)
	}
}
