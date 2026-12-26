package server

import (
	"fmt"
	"math"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/ai"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// onFrontier is the frontier as it is shipped, with n guests who listen. Nothing
// ticks it but the test.
func onFrontier(t *testing.T, n int) (*Server, []*client) {
	t.Helper()
	s, err := NewPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.CloseAll)
	ts := httptest.NewServer(http.HandlerFunc(s.HandleWS))
	t.Cleanup(ts.Close)
	var all []*client
	for i := range n {
		ws := dialFrom(t, "ws"+strings.TrimPrefix(ts.URL, "http")+"?pack=1&delta=1", fmt.Sprintf("10.0.0.%d", i+1))
		ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Name: fmt.Sprint("P", i)}))
		ack, err := protocol.DecodeHelloAck(ws.nextOf(t, protocol.MsgHelloAck))
		if err != nil {
			t.Fatal(err)
		}
		ws.conn.SetReadDeadline(time.Time{})
		ws.conn.SetWriteDeadline(time.Time{})
		go func() { // who is silent for ten seconds is dropped
			idle := protocol.EncodeInput(protocol.Input{LookDir: [3]float32{0, 0, 1}})
			for said := time.Now(); ; {
				if _, _, err := ws.conn.NextReader(); err != nil {
					return
				}
				if time.Since(said) > time.Second {
					said = time.Now()
					_ = ws.conn.WriteMessage(websocket.BinaryMessage, idle)
				}
			}
		}()
		eventually(t, "in the world", func() bool {
			s.mu.Lock()
			defer s.mu.Unlock()
			c := s.clients[ack.EntityID]
			if c != nil {
				all = append(all, c)
			}
			return c != nil
		})
	}
	return s, all
}

// heard waits until all have read what they were sent: who does not is dropped.
func heard(t *testing.T, s *Server, all []*client) {
	t.Helper()
	for _, c := range all {
		l, late := c.link.Load(), time.Now().Add(testTimeout)
		for l != nil && len(l.out) > 0 && time.Now().Before(late) {
			time.Sleep(50 * time.Microsecond)
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.clients) != len(all) {
		t.Fatalf("%d of %d players are left", len(s.clients), len(all))
	}
}

// zoneAt is the place nearest to pos.
func zoneAt(s *Server, pos [3]float64) (id string) {
	best, up := math.Inf(1), terrain.Normalize(sim.Vec(pos))
	for k, z := range s.reg.Zones {
		if d := terrain.Normalize(sim.Vec(z.OriginDir)).Sub(up).Len(); d < best {
			best, id = d, k
		}
	}
	return id
}

// The guards of the small places know whom they fight: a guest and a member of
// their own faction walk up to them unharmed, a member of another and a guest whom
// their faction hates do not, nor does a guest who shot one. SA_ALL=1 goes to every
// post instead of one of each kind.
func TestSmallPostsChooseTheirFoes(t *testing.T) {
	s, all := onFrontier(t, 5)
	guest, hated, members := all[0], all[1], all[2:]
	guest.with("", nil)
	for i, f := range factions {
		members[i].with(f, nil)
	}
	tried := map[string]bool{}
	for _, n := range s.npcAI {
		zone, side := zoneAt(s, n.ent.Pos), sideOf(n.ent.Def)
		kind, _, small := strings.Cut(zone, "-")
		if os.Getenv("SA_ALL") != "" {
			kind = zone
		}
		if !small || side == "" || tried[side+" "+kind] {
			continue
		}
		s.mu.Lock()
		at, ok := sim.Vec{}, false
		up := terrain.Normalize(sim.Vec(n.ent.Pos))
		ref, right := yawBasis(up)
		for r := 5.0; r < 40 && !ok; r += 2 {
			for a := 0.0; a < 2*math.Pi && !ok; a += .2 {
				at = ground(s, sim.Vec(n.ent.Pos).Add(ref.Scale(r*math.Cos(a))).Add(right.Scale(r*math.Sin(a))))
				ok = true
				for _, d := range []sim.Vec{{}, ref, right, ref.Scale(-1), right.Scale(-1)} { // not only through a crack
					ok = ok && s.sees(n.ent.Pos, ground(s, at.Add(d))) && s.sees(ground(s, sim.Vec(n.ent.Pos).Add(d)), at)
				}
			}
		}
		s.mu.Unlock()
		if !ok {
			continue // the next guard may stand more in the open
		}
		tried[side+" "+kind] = true
		hated.with("", map[string]int{side: hostileBelow - 1})
		// alone has c stand there without the others until it is hurt, or for that long.
		away := ground(s, up.Scale(-1))
		alone := func(c *client, ticks int) (hurt int) {
			s.mu.Lock()
			for _, o := range s.npcAI { // all are at their posts again, and have seen nobody
				if vecDist(o.ent.Pos, n.ent.Pos) < 150 {
					o.ent.Pos, o.brain, o.ranged = o.brain.Post, ai.Brain{Post: o.brain.Post}, ai.RangedState{}
				}
			}
			s.mu.Unlock()
			for range ticks {
				s.mu.Lock()
				for _, o := range all {
					o.entity.State.Pos, o.entity.State.Vel = away, sim.Vec{}
					hurt += 100 - o.vitals.Health
					o.vitals.Health, o.vitals.InvulnTicks = 100, 0
				}
				c.entity.State.Pos = at
				s.mu.Unlock()
				if hurt > 0 {
					break
				}
				heard(t, s, all)
				s.tick()
			}
			return hurt
		}
		for i, c := range all {
			foe := side == raiders || c == hated || i > 1 && factions[i-2] != side
			if hurt := alone(c, 120); hurt > 0 != foe {
				t.Errorf("%s, a %s: player %d of %q lost %d, a foe: %t", zone, n.ent.Def, i, c.allies.Faction, hurt, foe)
			}
		}
		if side == raiders {
			continue
		}
		s.mu.Lock()
		s.hitEntLocked(guest, "athletics", n.ent.ID, sim.Vec(n.ent.Pos), sim.Strike{Damage: 5, Type: "kinetic", Pen: 6}, sim.ZoneTorso)
		s.mu.Unlock()
		if alone(guest, 120) == 0 {
			t.Errorf("%s, a %s: lets a guest shoot it", zone, n.ent.Def)
		}
		guest.foeUntil = nil
	}
	if len(tried) < 9 { // a bunker and a checkpoint each, and the raiders' bunker, cave and wreck
		t.Errorf("only %d kinds of posts: %v", len(tried), tried)
	}
	t.Logf("%d posts", len(tried))
}

// In all three capitals an aggressor is shot at wherever a new player joins, buys or
// banks: at each of the seven services stands one, for ten seconds at most. Who has
// done nothing stands there unharmed for three.
func TestCapitalGuardsActAgainstAggressors(t *testing.T) {
	s, all := onFrontier(t, 1)
	c := all[0]
	c.with("", nil)
	for zone, side := range map[string]string{"watch": "compact", "crossing": "league", "vigil": "assembly"} {
		at := map[string]sim.Vec{}
		s.mu.Lock()
		for _, e := range s.world.Ents {
			who, ok := strings.CutPrefix(e.Def, "npc.")
			if !ok || zoneAt(s, e.Pos) != zone {
				continue
			}
			switch who {
			case "quartermaster", "bank", "workbench", "forge", "dispatcher", side + ".recruiter", side + ".quartermaster":
				p := sim.Vec(e.Pos)
				at[who] = p.Add(sim.Vec(forwardOf(e.Quat)).Scale(2.2)) // before the counter
			}
		}
		s.mu.Unlock()
		if len(at) != 7 {
			t.Errorf("%s has %d of the seven services", zone, len(at))
		}
		for who, p := range at {
			for _, guilty := range []bool{false, true} {
				s.mu.Lock()
				if !s.safeAt([3]float64(p)) {
					t.Errorf("%s: %s is not in the safe zone", zone, who)
				}
				for _, o := range s.npcAI { // all are at their posts again, and have seen nobody
					if vecDist(o.ent.Pos, [3]float64(p)) < 150 {
						o.ent.Pos, o.brain, o.ranged = o.brain.Post, ai.Brain{Post: o.brain.Post}, ai.RangedState{}
					}
				}
				c.vitals.Health, c.aggressorUntil = 100, 0
				if guilty {
					s.markAggressor(c)
				}
				s.mu.Unlock()
				hurt, ticks, most := false, 0, 60
				if guilty {
					most = 200
				}
				for ; ticks < most && !hurt; ticks++ {
					s.mu.Lock()
					c.entity.State.Pos, c.entity.State.Vel, c.vitals.InvulnTicks = p, sim.Vec{}, 0
					s.mu.Unlock()
					heard(t, s, all)
					s.tick()
					s.mu.Lock()
					hurt = c.vitals.Health < 100
					s.mu.Unlock()
				}
				if hurt != guilty {
					t.Errorf("%s, at the %s: an aggressor: %t, shot at: %t", zone, who, guilty, hurt)
				} else if guilty {
					t.Logf("%s, at the %s: shot after %.1f s", zone, who, float64(ticks)/sim.TickHz)
				}
			}
		}
	}
}
