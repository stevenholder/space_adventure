package server

import (
	"fmt"
	"math"
	"math/rand"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// crowd is the frontier with n more people on it, in groups of forty.
func crowd(t testing.TB, n int) *Server {
	s, err := NewPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.CloseAll)
	rng := rand.New(rand.NewSource(3))
	const def = "npc.guard"
	arch, ok := s.reg.NPCs[def]
	if !ok {
		t.Fatal("no " + def)
	}
	var at sim.Vec
	for i := range n {
		if i%40 == 0 {
			at = terrain.Normalize(sim.Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()})
			if i == 0 {
				at = sim.Vec{0, 0, 1}
			}
		}
		d := terrain.Normalize(at.Add(sim.Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()}.Scale(.01)))
		pos, q := [3]float64(d.Scale(s.terrain.SampleRadius(d))), quatFromForward([3]float64{0, 1, 0}, d)
		e := &sim.Ent{ID: s.nextWorldID(), Kind: sim.EntityKind(protocol.EntityTypeNPC), Pos: pos, Quat: q, Health: arch.MaxHealth, Def: def,
			Data: sim.CombatStateFor(def, arch, pos, q)}
		s.world.Add(e)
		s.npcAI = append(s.npcAI, newNPCAI(e, arch))
	}
	return s
}

// goRound puts player k of all somewhere on its way round the planet at tick i.
func goRound(s *Server, c *client, k, i int) {
	a := float64(k)*.7 + float64(i)*.006 // 30 m a tick
	d := terrain.Normalize(sim.Vec{math.Sin(a), .2 * math.Sin(float64(k)), math.Cos(a)})
	c.entity.State.Pos = d.Scale(s.terrain.SampleRadius(d))
	c.entity.State.Vel = sim.Vec{}
}

// A player on the frontier is told of who is near, with a spawn before the
// first row and a despawn after the last, whichever snapshot they get.
func TestSight(t *testing.T) {
	s := crowd(t, 2000)
	ts := httptest.NewServer(http.HandlerFunc(s.HandleWS))
	defer ts.Close()
	type player struct {
		ws    *wsClient
		id    uint32
		table protocol.SnapshotTable
		knows map[uint32]uint16
		most  int
		came  int
	}
	var all []*player
	for i, q := range []string{"?pack=1", "?pack=1&delta=1"} {
		p := &player{ws: dialWS(t, "ws"+strings.TrimPrefix(ts.URL, "http")+q), knows: map[uint32]uint16{}}
		p.ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Name: fmt.Sprint("P", i)}))
		ack, err := protocol.DecodeHelloAck(p.ws.nextOf(t, protocol.MsgHelloAck))
		if err != nil {
			t.Fatal(err)
		}
		p.id = ack.EntityID
		all = append(all, p)
	}
	where := map[uint32][3]float64{}
	for i := range 400 {
		s.mu.Lock()
		for _, p := range all {
			if c := s.clients[p.id]; c != nil {
				goRound(s, c, 0, i)
			}
		}
		s.mu.Unlock()
		s.tick()
		s.mu.Lock()
		clear(where)
		asleep := 0
		for _, e := range s.worldEnts {
			if s.far(e) {
				where[e.ID] = e.Pos
			}
			if e.Asleep {
				asleep++
			}
		}
		var me [3]float64
		if c := s.clients[all[0].id]; c != nil {
			me = c.entity.State.Pos
		}
		tick := s.tickNo
		s.mu.Unlock()
		if i > 20 && asleep < 1000 {
			t.Fatalf("only %d are asleep", asleep)
		}
		var rows [2]map[uint32]protocol.Entity
		for k, p := range all {
			var snap protocol.Snapshot
			for snap.Tick < tick {
				typ, b := p.ws.next(t)
				switch typ {
				case protocol.MsgSpawn:
					e, err := protocol.DecodeSpawn(b)
					if _, twice := p.knows[e.EntityID]; err != nil || twice {
						t.Fatalf("player %d, tick %d: spawn of %d: known %v, %v", k, tick, e.EntityID, twice, err)
					}
					p.knows[e.EntityID] = e.EntityType
					p.came++
				case protocol.MsgDespawn:
					e, err := protocol.DecodeDespawn(b)
					if _, known := p.knows[e.EntityID]; err != nil || !known {
						t.Fatalf("player %d, tick %d: despawn of %d: known %v, %v", k, tick, e.EntityID, known, err)
					}
					delete(p.knows, e.EntityID)
				case protocol.MsgSnapshot:
					var err error
					if snap, err = protocol.DecodeSnapshot(b); err != nil {
						t.Fatal(err)
					}
				case protocol.MsgSnapshotDelta:
					got, ok, err := p.table.Apply(b)
					if err != nil || !ok {
						t.Fatalf("tick %d: snapshot_delta %v %v", tick, ok, err)
					}
					snap = got
				}
			}
			rows[k] = map[uint32]protocol.Entity{}
			for _, e := range snap.Entities {
				rows[k][e.ID] = e
				if _, known := p.knows[e.ID]; !known {
					t.Fatalf("player %d, tick %d: a row of %d, whom nobody announced", k, tick, e.ID)
				}
				if at, is := where[e.ID]; is && distSq(at, me) > (sightOut+2*sightStep)*(sightOut+2*sightStep) {
					t.Fatalf("player %d, tick %d: told of %d, %.0f m away", k, tick, e.ID, math.Sqrt(distSq(at, me)))
				}
			}
			if len(rows[k]) != len(p.knows) {
				t.Fatalf("player %d, tick %d: %d rows, knows %d", k, tick, len(rows[k]), len(p.knows))
			}
			p.most = max(p.most, len(rows[k]))
		}
		for id, a := range rows[0] {
			if b, both := rows[1][id]; both && (a.Health != b.Health || a.Flags != b.Flags || math.Abs(float64(a.Pos[0]-b.Pos[0])) > .002) {
				t.Fatalf("tick %d: %+v and %+v", tick, a, b)
			}
		}
	}
	for k, p := range all {
		t.Logf("player %d: at most %d at once, %d in all, of %d", k, p.most, p.came, len(where))
		if p.most > 700 || p.came < 200 {
			t.Fatal("that is not who is near")
		}
	}
}

// What the finished planet costs: 40 players going round among 3500 people.
func BenchmarkCrowd(b *testing.B) {
	s := crowd(b, 3500)
	ts := httptest.NewServer(http.HandlerFunc(s.HandleWS))
	defer ts.Close()
	for k := range 40 {
		h := http.Header{"X-Forwarded-For": {fmt.Sprintf("10.0.0.%d", k+1)}}
		conn, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(ts.URL, "http")+"?pack=1&delta=1", h)
		if err != nil {
			b.Fatal(err)
		}
		defer conn.Close()
		if err := conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Name: fmt.Sprint("B", k)})); err != nil {
			b.Fatal(err)
		}
		if _, _, err := conn.ReadMessage(); err != nil {
			b.Fatal(err)
		}
		go func() {
			for {
				if _, _, err := conn.NextReader(); err != nil {
					return
				}
			}
		}()
	}
	var cs []*client
	for len(cs) < 40 {
		s.mu.Lock()
		cs = cs[:0]
		for _, c := range s.clients {
			cs = append(cs, c)
		}
		s.mu.Unlock()
	}
	i := 0
	for b.Loop() {
		s.mu.Lock()
		for k, c := range cs {
			goRound(s, c, k, i)
		}
		s.mu.Unlock()
		i++
		s.tick()
	}
}
