package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

func TestHavenFootTraffic(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	if len(s.residents) != 6 {
		t.Fatalf("got %d residents", len(s.residents))
	}
	stops := make([]int, len(s.residents))
	for tick := 0; tick < ticksOf(60); tick++ {
		s.tick()
		for i, r := range s.residents {
			if r.pause > 0 && r.direction == 1 && r.next == (stops[i]+1)%len(r.stops) {
				stops[i]++
			}
			if r.direction != 1 {
				t.Fatalf("%s obstructed approaching stop %d at %.2f", r.ent.Def, r.next, r.ent.Pos)
			}
		}
	}
	for i, r := range s.residents {
		if stops[i] < len(r.stops) {
			t.Errorf("%s visited %d of %d stops", r.ent.Def, stops[i], len(r.stops))
		}
	}
}

func TestHavenActivities(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	seen := map[string]int{}
	trips, conversations := 0, 0
	movingGoods, talking := false, false
	for tick := 0; tick < ticksOf(180); tick++ {
		s.tick()
		partners := 0
		for _, r := range s.residents {
			f := r.ent.Flags & protocol.ResidentMask
			if r.direction != 1 {
				t.Fatalf("%s blocked at tick %d near %.2f", r.ent.Def, tick, r.ent.Pos)
			}
			if f == protocol.ResidentActive {
				seen[r.job.Action]++
			}
			if f == protocol.ResidentCarrying {
				if r.job.Action != "" {
					t.Fatal("carrying during an unrelated task")
				}
				if r.ent.Def == "npc.haven.porter" {
					movingGoods = true
				}
				if r.ent.Def == "npc.haven.trader" {
					seen["purchases"]++
				}
			}
			if f == protocol.ResidentExchange {
				switch r.job.Action {
				case "deliver":
					if movingGoods {
						trips++
						movingGoods = false
					}
				case "meet":
					partners++
				default:
					t.Fatalf("unexpected exchange %s", r.job.Action)
				}
			}
		}
		if partners != 0 && partners != 2 {
			t.Fatalf("unpaired conversation at %d", tick)
		}
		if partners == 2 && !talking {
			conversations++
		}
		talking = partners == 2
	}
	for _, a := range []string{"load", "shop", "purchases", "forge", "service"} {
		if seen[a] == 0 {
			t.Errorf("missing activity %s", a)
		}
	}
	t.Logf("%d deliveries and %d conversations", trips, conversations)
	if trips < 2 || conversations < 2 {
		t.Fatal("residents did not repeat activities")
	}
}

func TestHavenResidentRetracesBlockedLeg(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	r := &s.residents[0]
	start := r.ent.Pos
	for i := 0; i < ticksOf(1); i++ {
		s.stepResidents()
	}
	// A player stops in the porter's path. The porter should turn back
	// without snapping to the other side or keeping the walk animation.
	blocker := sim.Vec(r.ent.Pos).Add(terrain.Normalize(sim.Vec(r.ent.Vel)).Scale(1.2))
	s.solid = append(s.solid, sim.BodyCollider(blocker, sim.BodyRadius))
	for i := 0; i < ticksOf(4); i++ {
		s.stepResidents()
		if r.direction < 0 {
			break
		}
	}
	if r.direction != -1 || r.stops[r.next] != start {
		t.Fatal("porter did not retrace blocked leg")
	}
	s.stepResidents()
	if r.ent.Vel != ([3]float64{}) {
		t.Fatal("moving during pause")
	}
	for i := 0; i < ticksOf(3); i++ {
		s.stepResidents()
		if vecDist(r.ent.Pos, start) < .16 {
			return
		}
	}
	t.Fatal("porter failed to return to previous stop")
}

func TestHavenPortFootprints(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	// Include the parked rover, which is absent from the static geometry.
	solids := s.solid
	for _, e := range s.worldEnts {
		if e.Kind == sim.EntityKind(protocol.EntityTypeVehicle) {
			solids = append(solids, sim.RoverCollider(sim.Vec(e.Pos), sim.Quat(e.Quat)))
		}
	}
	if math.Abs(s.pad.Pos[0]) > .01 || math.Abs(s.pad.Pos[2]-13.4) > .15 {
		t.Fatalf("pad off the north approach: %v", s.pad.Pos)
	}
	blocked := func(x, z float64) bool {
		d := terrain.Normalize(sim.Vec{x, 150, z})
		p := d.Scale(s.terrain.SampleRadius(d) + sim.BodySphereH)
		for _, col := range solids {
			if sim.ColliderWithin(p, sim.BodyRadius, col) {
				return true
			}
		}
		return false
	}
	for name, p := range map[string][2]float64{
		"arch": {3.45, 0}, "cart": {5.4, 9.2}, "watch": {14, 17}, "wall": {18, 9},
		"freight": {-9, 14}, "market counter": {-5.32, 3.16}, "kiln": {8.18, 5.4},
		"bank": {-6, -2.7}, "forge": {6.5, 6.9}, "bench": {4.6, 5.35},
	} {
		if !blocked(p[0], p[1]) {
			t.Errorf("%s has no collision", name)
		}
	}
	for _, offset := range []float64{-.55, 0, .55} {
		for z := -18.; z <= 24; z += .25 {
			if blocked(offset, z) {
				t.Fatalf("arrival lane blocked at %v,%v", offset, z)
			}
		}
		for x := -22.; x <= 22; x += .25 {
			if math.Abs(x) > 15 && blocked(x, offset) {
				t.Fatalf("side exit blocked at %v,%v", x, offset)
			}
		}
	}
	for r := 22.; r <= 86; r += .25 {
		if blocked(0, 150*math.Tan(r/150)) {
			t.Fatalf("north causeway blocked at %.2f m", r)
		}
	}
	// Follow the painted branch from each side gate to the settlement
	// arch. The shader measures surface arc length, not tangent distance.
	for _, side := range []float64{-1, 1} {
		for i := 0; i <= 288; i++ {
			r := 16 + float64(i)/4
			x, z := r*math.Sqrt(3)/2, -r/2
			if r <= 22 {
				x, z = r, 0
			} else if r < 40 {
				u := (r - 22) / 18
				x, z = 22+(20*math.Sqrt(3)-22)*u, -20*u
			}
			rad := math.Hypot(x, z)
			k := 150 * math.Tan(rad/150) / rad
			if blocked(side*x*k, z*k) {
				t.Fatalf("settlement path blocked at arc (%0.2f, %0.2f)", side*x, z)
			}
		}
	}
}
