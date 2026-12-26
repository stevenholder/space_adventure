package server

import (
	"container/heap"
	"math"
	"math/rand"
	"slices"
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// What a player on foot can reach from the square of each home capital and get back
// from: its 16 nodes, its forge and the shop, and its herds (#760). With the game's own
// step against everything that is solid there; the log has how far each is.
func TestHomeNodesWalked(t *testing.T) {
	for _, id := range []string{"tidemark", "cinderbank", "ilex"} {
		t.Run(id, func(t *testing.T) {
			s, err := NewPlanet(id)
			if err != nil {
				t.Fatal(err)
			}
			defer s.CloseAll()
			capital := terrain.Normalize(sim.Vec(s.reg.Zones["capital"].OriginDir))
			type goal struct {
				name string
				at   sim.Vec
				near float64
			}
			var goals []goal
			nodes := 0
			for _, e := range s.world.Ents {
				switch {
				case s.reg.Nodes[e.Def].ID != "":
					nodes++
					goals = append(goals, goal{e.Def, sim.Vec(e.Pos), 2})
				case e.Def == "npc.forge" || e.Def == "npc.quartermaster":
					goals = append(goals, goal{e.Def, sim.Vec(e.Pos), 2.5})
				}
			}
			for _, h := range s.reg.Herds {
				up := terrain.Normalize(sim.Vec(h.OriginDir))
				goals = append(goals, goal{h.ID, up.Scale(s.terrain.SampleRadius(up)), 8})
			}
			if nodes != 16 {
				t.Errorf("%d nodes, want 16", nodes)
			}
			east, up, north := terrain.Tangent(capital)
			frame := frontier.Frame{Up: up, East: east, North: north, R: s.terrain.SampleRadius(capital)}
			slices.SortFunc(goals, func(a, b goal) int {
				if c := strings.Compare(a.name, b.name); c != 0 {
					return c
				}
				ae, an := frame.Local(terrain.Normalize(a.at))
				be, bn := frame.Local(terrain.Normalize(b.at))
				return int(math.Copysign(1, math.Atan2(ae, an)-math.Atan2(be, bn)))
			})
			// One walker, so that what it found for one goal serves the next.
			w := &placeWalker{s: s, solids: sim.NewSolids(s.solid), frame: frame, reach: 330, cell: 2, cells: map[[3]int]*stand{}}
			first := w.add(sim.SpawnState(s.terrain).Pos, nil)
			for _, g := range goals {
				e, n := frame.Local(terrain.Normalize(g.at))
				there := w.seek(first, g.at, g.near)
				if there == nil {
					t.Errorf("%s (%.0f, %.0f) is not reached, after %d cells", g.name, e, n, len(w.order))
					continue
				}
				back := w.seek(there[len(there)-1], first.pos, 1)
				if back == nil {
					t.Errorf("%s (%.0f, %.0f): no way back", g.name, e, n)
					continue
				}
				// and in one go, as one walks it
				end, stuck := w.travel(first.pos, there[1:])
				if stuck == nil {
					_, stuck = w.travel(end, back[1:])
				}
				if stuck != nil {
					x, y := frame.Local(terrain.Normalize(stuck.pos))
					t.Errorf("%s (%.0f, %.0f): one is stuck at (%.1f, %.1f)", g.name, e, n, x, y)
				}
				out, home := length(there), length(back)
				t.Logf("%-17s (%4.0f, %4.0f)  %3.0f m off, %3.0f m there, %3.0f m back, %2.0f s at a sprint", g.name, e, n,
					math.Hypot(e, n), out, home, out/sim.SprintSpeed)
			}
			t.Logf("%d cells of 2 m", len(w.order))
		})
	}
}

func length(way []*stand) (m float64) {
	for i := 1; i < len(way); i++ {
		m += way[i].pos.Sub(way[i-1].pos).Len()
	}
	return m
}

// seek is the way from c to within near of at: a flood that goes first where it looks
// good. It ends at a stand; the first one is c.
func (w *placeWalker) seek(c *stand, at sim.Vec, near float64) []*stand {
	left := func(c *stand) float64 { return c.pos.Sub(at).Len() }
	const eager = 3 // straight for it: a somewhat longer way, for a tenth of the cells
	gone, via := map[*stand]float64{c: 0}, map[*stand]*stand{}
	open, shut := &frontOf{{c, 0}}, map[*stand]bool{}
	for open.Len() > 0 {
		c := heap.Pop(open).(seekStand).c
		if shut[c] {
			continue
		}
		shut[c] = true
		if left(c) <= near {
			way := []*stand{c}
			for via[c] != nil {
				c = via[c]
				way = append(way, c)
			}
			slices.Reverse(way)
			return way
		}
		if c.to == nil {
			w.look(c)
		}
		for _, n := range c.to {
			far := gone[c] + n.pos.Sub(c.pos).Len()
			if was, been := gone[n]; !been || far < was-1e-9 {
				gone[n], via[n] = far, c
				heap.Push(open, seekStand{n, far + eager*left(n)})
			}
		}
	}
	return nil
}

type seekStand struct {
	c   *stand
	far float64
}

type frontOf []seekStand

func (f frontOf) Len() int           { return len(f) }
func (f frontOf) Less(i, j int) bool { return f[i].far < f[j].far }
func (f frontOf) Swap(i, j int)      { f[i], f[j] = f[j], f[i] }
func (f *frontOf) Push(x any)        { *f = append(*f, x.(seekStand)) }
func (f *frontOf) Pop() any {
	old := *f
	x := old[len(old)-1]
	*f = old[:len(old)-1]
	return x
}

// Six scrap is what sixty cells take: how many animals that is on each home, by the
// drops as they are rolled, and that a herd has as many (#760).
func TestHomeScrapFromHerds(t *testing.T) {
	for _, id := range []string{"tidemark", "cinderbank", "ilex"} {
		reg, err := defs.LoadPlanet(id)
		if err != nil {
			t.Fatal(err)
		}
		if len(reg.Herds) == 0 {
			t.Errorf("%s has no herds", id)
		}
		for _, h := range reg.Herds {
			mob := reg.NPCs[h.Def]
			worst, sum := 0, 0
			const runs = 1000
			for seed := range int64(runs) {
				rng, kills := rand.New(rand.NewSource(seed)), 0
				for scrap := 0; scrap < 6 && kills < 100; kills++ {
					for _, it := range sim.RollLoot(reg, mob.Loot, rng) {
						if it.Item == "mat.scrap" {
							scrap += it.Qty
						}
					}
				}
				worst, sum = max(worst, kills), sum+kills
			}
			if worst > h.Count {
				t.Errorf("%s: six scrap may take %d kills, the herd has %d", h.ID, worst, h.Count)
			}
			t.Logf("%s: %d %s (%d hp, %d a hit), six scrap in %.2f kills, at worst %d of %d runs (seeds 0-%d)",
				h.ID, h.Count, mob.Name, mob.MaxHealth, mob.AttackDamage, float64(sum)/runs, worst, runs, runs-1)
		}
	}
}
