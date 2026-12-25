package server

import (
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
}

// snapshotRows is everything there is this tick: players, the world, and ships
// across the border. Under s.mu.
func (s *Server) snapshotRows() []protocol.Entity {
	rows := s.snaps.rows[:0]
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
		})
	}
	s.snaps.rows = s.appendGhosts(rows)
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
		for _, e := range rows {
			n.plain = protocol.AppendEntity(n.plain, e)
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
	changed := 0
	for i, e := range rows {
		if _, twice := n.at[e.ID]; twice {
			continue
		}
		n.at[e.ID] = i
		p := protocol.Pack(e)
		n.now[e.ID] = p
		n.full = protocol.AppendPacked(n.full, e.ID, p, protocol.PackedEntity{})
		if was, ok := n.was[e.ID]; !ok || was != p {
			n.list = protocol.AppendPacked(n.list, e.ID, p, was)
			changed++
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
	n.delta = append(n.delta, byte(changed), byte(changed>>8))
	n.delta = append(n.delta, n.list...)
}

// sendSnapshot enqueues this tick for one client. A full queue drops it: the
// next one makes up for it, being full state or, for a client that is told
// only the changes, a full one again.
func (c *client) sendSnapshot(n *snapshots, tick uint32) {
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
		b = append(protocol.AppendDeltaHeader(b, tick, ack, kind, own[:k]), shared...)
	} else {
		b = append(b, n.plain...)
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
