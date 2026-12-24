package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// Walk both reserved approaches with ordinary movement and port collision.
// The route uses the actual entities as destinations, without HUD markers.
func TestHavenArrivalWalk(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	var vex, wreck *sim.Ent
	for _, e := range s.worldEnts {
		switch e.Def {
		case "npc.quartermaster":
			vex = e
		case "node.wreck":
			if wreck == nil || math.Abs(e.Pos[2]) < math.Abs(wreck.Pos[2]) {
				wreck = e
			}
		}
	}
	if vex == nil || wreck == nil {
		t.Fatal("missing Vex or salvage")
	}
	s.seats = map[string]*client{"one": {}, "two": {}}
	for _, id := range []string{"one", "two"} {
		if !s.reserveLanding(s.seats[id]) {
			t.Fatalf("no landing for %s", id)
		}
	}
	for _, id := range []string{"one", "two"} {
		p := *s.seats[id].landing
		look := p.Facing
		walk := func(label string, target sim.Vec, reach float64) {
			t.Helper()
			for i := 0; i < 15*sim.TickHz; i++ {
				d := target.Sub(p.Pos)
				if d.Len() <= reach {
					return
				}
				look = sim.Step(&p, sim.Input{MoveY: 1, Look: d, Colliders: s.solid}, look, s.terrain, sim.DT)
			}
			t.Fatalf("pilot %s blocked toward %s at %v, target %v", id, label, p.Pos, target)
		}
		walk("Vex", vex.Pos, 2.3)
		// Pass between the market and the west foot of the central arch.
		walk("market corner", sim.Vec{-3.5, s.reg.Planet.Radius, 1.75}, .25)
		walk("west road", sim.Vec{-6, s.reg.Planet.Radius, 0}, .4)
		walk("west gate", sim.Vec{-18, s.reg.Planet.Radius, 0}, 1.5)
		walk("salvage", wreck.Pos, 2.3)
	}
}

func TestHavenFootTraffic(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	if len(s.residents) != 29 { // Port 10, Breakwater 6, Kiln 8, Canopy 5.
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

func TestHavenCraneShift(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	for i := 0; i < ticksOf(601); i++ {
		s.tick()
		phase := int(s.tickNo % uint32(ticksOf(600)))
		operator, mechanic := false, false
		for _, r := range s.residents {
			if r.ent.Flags&protocol.ResidentMask != protocol.ResidentActive {
				continue
			}
			switch r.job.Action {
			case "operate":
				operator = true
			case "repair":
				mechanic = true
			}
		}
		if ((phase >= ticksOf(3) && phase < ticksOf(40)) || (phase >= ticksOf(288) && phase < ticksOf(325))) && !operator {
			t.Fatalf("crane moving without operator at tick %d", s.tickNo)
		}
		if mechanic && (phase < ticksOf(40) || phase >= ticksOf(288)) {
			t.Fatalf("mechanic working on suspended hull at tick %d", s.tickNo)
		}
		if phase < ticksOf(240) && phase%ticksOf(60) >= ticksOf(46) && phase%ticksOf(60) < ticksOf(55) && !mechanic {
			t.Fatalf("missing repair at tick %d", s.tickNo)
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
	for _, a := range []string{"load", "shop", "purchases", "forge", "service", "operate", "repair"} {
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
	var r *resident
	for i := range s.residents {
		if s.residents[i].ent.Def == "npc.haven.porter" && s.residents[i].ent.Pos[1] > 1490 {
			r = &s.residents[i]
			break
		}
	}
	if r == nil {
		t.Fatal("missing port freight worker")
	}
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
			solids = append(solids, sim.VehicleCollider(sim.VehicleDef(e), sim.Vec(e.Pos), sim.Quat(e.Quat)))
		}
	}
	if math.Abs(s.pad.Pos[0]) > .01 || math.Abs(s.pad.Pos[2]-13.4) > .15 {
		t.Fatalf("pad off the north approach: %v", s.pad.Pos)
	}
	blocked := func(x, z float64) bool {
		d := terrain.Normalize(sim.Vec{x, terrain.HavenRadius, z})
		p := d.Scale(s.terrain.SampleRadius(d) + sim.BodySphereH)
		for _, col := range solids {
			if sim.ColliderWithin(p, sim.BodyRadius, col) {
				return true
			}
		}
		return false
	}
	for name, p := range map[string][2]float64{
		"hopper": {-31, 5.85}, "hull": {-24, -7.5}, "lockups": {-24, 9}, "yard fence": {-23, 10.5},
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
		if blocked(0, terrain.HavenRadius*math.Tan(r/terrain.HavenRadius)) {
			t.Fatalf("north causeway blocked at %.2f m", r)
		}
	}
	// Follow the painted branch from each side gate to the settlement
	// arch. The shader measures surface arc length, not tangent distance.
	for _, side := range []float64{-1, 1} {
		fork, end := 22., 40.
		if side < 0 {
			fork, end = 34, 60 // through the gantry before branching to Canopy
		}
		for i := 0; i <= 288; i++ {
			r := 16 + float64(i)/4
			x, z := r*math.Sqrt(3)/2, -r/2
			if r <= fork {
				x, z = r, 0
			} else if r < end {
				u := (r - fork) / (end - fork)
				x, z = fork+(end*math.Sqrt(3)/2-fork)*u, -end*u/2
			}
			rad := math.Hypot(x, z)
			k := terrain.HavenRadius * math.Tan(rad/terrain.HavenRadius) / rad
			if blocked(side*x*k, z*k) {
				t.Fatalf("settlement path blocked at arc (%0.2f, %0.2f)", side*x, z)
			}
		}
	}
}
