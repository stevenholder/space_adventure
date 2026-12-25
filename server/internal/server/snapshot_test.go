package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
)

// One client is told everything, one only what changed (#486): in every tick
// both have the same world, while others join, walk about and leave.
func TestSnapshotDelta(t *testing.T) {
	_, url := newTestServer(t)
	hello := func(ws *wsClient, name string) uint32 {
		ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Name: name}))
		ack, err := protocol.DecodeHelloAck(ws.nextOf(t, protocol.MsgHelloAck))
		if err != nil {
			t.Fatal(err)
		}
		return ack.EntityID
	}
	plain, delta := dialWS(t, url), dialWS(t, url+"?delta=1")
	hello(plain, "All")
	me := hello(delta, "Some")

	seen, big, small, fulls := map[uint32]protocol.Snapshot{}, 0, 0, 0
	var table protocol.SnapshotTable
	var other *wsClient
	compared, others := 0, 0
	for i := range 160 {
		switch i {
		case 20:
			other = dialWS(t, url)
			hello(other, "Guest")
		case 120:
			other.conn.Close()
		}
		if i > 20 && i < 120 {
			other.sendFrame(t, protocol.EncodeInput(protocol.Input{MoveY: 1, LookDir: [3]float32{0, 0, -1}, Seq: uint16(i)}))
		}
		delta.sendFrame(t, protocol.EncodeInput(protocol.Input{MoveX: 1, LookDir: [3]float32{1, 0, 0}, Seq: uint16(i)}))
		p := plain.nextOf(t, protocol.MsgSnapshot)
		big += len(p)
		s, err := protocol.DecodeSnapshot(p)
		if err != nil {
			t.Fatal(err)
		}
		seen[s.Tick] = s
		p = delta.nextOf(t, protocol.MsgSnapshotDelta)
		small += len(p)
		if p[6] == protocol.SnapshotFull {
			fulls++
		}
		got, ok, err := table.Apply(p)
		if err != nil || !ok {
			t.Fatalf("snapshot_delta: %v %v", ok, err)
		}
		want, both := seen[got.Tick]
		if !both {
			continue
		}
		compared++
		others = max(others, len(want.Entities))
		if len(got.Entities) != len(want.Entities) || got.Entities[0].ID != me {
			t.Fatalf("tick %d: %d rows, not %d; first %d", got.Tick, len(got.Entities), len(want.Entities), got.Entities[0].ID)
		}
		rows := map[uint32]protocol.Entity{}
		for _, e := range got.Entities {
			rows[e.ID] = e
		}
		for _, w := range want.Entities {
			g := rows[w.ID]
			if w.ID == me && g != w {
				t.Fatalf("our own row is not exact: %+v, not %+v", g, w)
			}
			for k := range 3 {
				if math.Abs(float64(g.Pos[k]-w.Pos[k])) > 0.0011 || math.Abs(float64(g.Vel[k]-w.Vel[k])) > 0.0079 {
					t.Fatalf("tick %d: %+v, not %+v", got.Tick, g, w)
				}
			}
			if g.Health != w.Health || g.Flags != w.Flags || g.PitchQ != w.PitchQ || g.Seat != w.Seat || g.ParentID != w.ParentID {
				t.Fatalf("tick %d: %+v, not %+v", got.Tick, g, w)
			}
		}
	}
	if compared < 100 || fulls < 2 || fulls > 5 {
		t.Fatalf("compared %d ticks, %d full ones", compared, fulls)
	}
	if small*3 > big {
		t.Fatalf("%d bytes instead of %d", small, big)
	}
	t.Logf("%d rows, %d bytes instead of %d", others, small, big)
}

// A client that cannot keep up gets a full snapshot after the one it lost.
func TestSnapshotDeltaDropped(t *testing.T) {
	s, _ := newTestServer(t)
	s.mu.Lock()
	defer s.mu.Unlock()
	l := &link{delta: true, out: make(chan msg, 1)}
	c := &client{srv: s, entity: &entity{}}
	c.entity.ID = 1
	c.link.Store(l)
	kind := func(tick uint32) int {
		s.snaps.encode([]protocol.Entity{{ID: 1}, {ID: 9, Health: uint16(tick)}}, tick, []*client{c})
		c.sendSnapshot(&s.snaps, tick)
		if tick == 13 {
			return -1 // left in the queue, which is full then
		}
		return int((<-l.out).data[8])
	}
	got := []int{kind(11), kind(12), kind(13)}
	s.snaps.encode([]protocol.Entity{{ID: 1}}, 14, []*client{c})
	c.sendSnapshot(&s.snaps, 14)
	<-l.out
	got = append(got, kind(15), kind(16))
	if want := []int{1, 0, -1, 1, 0}; got[0] != want[0] || got[1] != want[1] || got[3] != want[3] || got[4] != want[4] {
		t.Fatalf("kinds %v, not %v", got, want)
	}
}
