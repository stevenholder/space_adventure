package server

import (
	"fmt"
	"math"
	"slices"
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
	if len(s.residents) != 42 { // Port 14, Breakwater 7, Kiln 9, Canopy 6, Reedmarket 6.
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
		if r.deckRadius > 0 {
			if !r.ent.Asleep || stops[i] != 0 {
				t.Fatal("offscreen boardwalk worker remained active")
			}
			continue // exercised with a nearby observer in TestReedmarketShift
		}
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
		"arch": {3.45, 0}, "cart": {5.4, 9.2}, "wall": {18, 9},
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

// The landing field of docs/SHUTTLE.md "Where", in the port's tangent frame.
func TestHavenLandingField(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	at := func(x, z, h float64) sim.Vec {
		d := terrain.Normalize(sim.Vec{x, terrain.HavenRadius, z})
		return d.Scale(s.terrain.SampleRadius(d) + h)
	}
	walk := func(t *testing.T, solid []protocol.Collider, stops ...[2]float64) {
		t.Helper()
		p := sim.SpawnState(s.terrain)
		p.Pos = at(stops[0][0], stops[0][1], 0)
		look := p.Facing
		for _, stop := range stops[1:] {
			goal := at(stop[0], stop[1], 0)
			for i := 0; goal.Sub(p.Pos).Len() > .4; i++ {
				if i == 20*sim.TickHz {
					t.Fatalf("blocked on the way to %v at %.1f, %.1f", stop, p.Pos[0], p.Pos[2])
				}
				look = sim.Step(&p, sim.Input{MoveY: 1, Look: goal.Sub(p.Pos), Colliders: solid}, look, s.terrain, sim.DT)
			}
		}
	}
	ramp := [2]float64{17, 32.2}
	t.Run("gate to ramp", func(t *testing.T) {
		walk(t, s.solid, [2]float64{0, 8}, [2]float64{0, 23.5}, ramp)
		walk(t, s.solid, [2]float64{0, 13.4}, [2]float64{5, 18}, [2]float64{8, 20}, [2]float64{8, 24}, ramp)
	})
	// Pad 02, for the lines to the bases: middle (20, 68), nose east.
	ramp2 := [2]float64{8.2, 68}
	t.Run("gate to pad 02", func(t *testing.T) {
		walk(t, s.solid, [2]float64{0, 13.4}, [2]float64{5, 18}, [2]float64{8, 20}, [2]float64{8, 24}, [2]float64{7, 29}, [2]float64{7, 66}, ramp2, [2]float64{0, 74}, [2]float64{0, 90})
		walk(t, s.solid, ramp, [2]float64{8, 29}, [2]float64{7, 34}, ramp2)
	})
	bays := [][2]float64{{-13.5, 36}, {-13.5, 42}, {-13.5, 48}, {-23.7, 36}, {-23.7, 42}, {-23.7, 48}}
	t.Run("gate to bays", func(t *testing.T) {
		for _, bay := range bays {
			walk(t, s.solid, [2]float64{0, 13.4}, [2]float64{-5, 18}, [2]float64{-8, 20}, [2]float64{-8, 28}, [2]float64{-10, 30}, [2]float64{-18.6, 30}, [2]float64{-18.6, bay[1]}, bay)
		}
	})
	t.Run("full row", func(t *testing.T) {
		// Four ships on their berths, clear of the gates and the cart lane.
		solid := s.solid
		var taken []sim.Vec
		def := s.reg.Vehicles[sim.ShipID]
		for i, z := range []float64{35, 45, 55, 65} {
			pos, quat := sim.SpawnShip(s.terrain, taken)
			if pos.Sub(at(0, z, 0)).Len() > .1 {
				t.Fatalf("ship %d stands at %.1f, not on the berth painted at z %v", i+1, pos, z)
			}
			taken = append(taken, pos)
			solid = sim.AppendVehicleColliders(solid[:len(solid):len(solid)], def, pos, quat)
		}
		walk(t, solid, [2]float64{0, 13.4}, [2]float64{5, 18}, [2]float64{8, 20}, [2]float64{8, 24}, ramp)
		walk(t, solid, [2]float64{0, 13.4}, [2]float64{-5, 18}, [2]float64{-8, 20}, [2]float64{-8, 28}, [2]float64{-10, 30}, [2]float64{-18.6, 30}, bays[1])
		walk(t, solid, [2]float64{0, 13.4}, [2]float64{5, 18}, [2]float64{8, 20}, [2]float64{8, 24}, [2]float64{7, 29}, [2]float64{7, 66}, ramp2)
		walk(t, solid, [2]float64{0, 13.4}, [2]float64{0, 28}, [2]float64{-6, 30}) // the middle gate
		// The cart lane, before the first berth.
		walk(t, solid, [2]float64{-18.6, 30}, [2]float64{0, 30}, [2]float64{15, 30}, ramp)
		// On to Breakwater, on either side.
		for _, x := range []float64{-6, 6} {
			walk(t, solid, [2]float64{math.Copysign(8, x), 20}, [2]float64{math.Copysign(8, x), 25}, [2]float64{x, 28}, [2]float64{x, 71}, [2]float64{0, 75}, [2]float64{0, 95})
		}
	})
	// The four roads as HavenCoast.LaneDistance draws them: north and south on
	// x 0, east and west on z 0 up to the forks.
	roads := map[string][][2]float64{
		"north": {{0, 60}, {0, 76}, {0, 80}, {0, 110}},
		"east":  {{12, 0}, {16, 0}, {22, 0}, {34.6, -20}},
		"west":  {{-12, 0}, {-16, 0}, {-34, 0}, {-52, -30}},
		"south": {{0, -10}, {0, -12}, {0, -16}, {0, -24}},
	}
	t.Run("roads", func(t *testing.T) {
		for name, road := range roads {
			t.Run(name, func(t *testing.T) {
				walk(t, s.solid, road...)
				back := slices.Clone(road)
				slices.Reverse(back)
				walk(t, s.solid, back...)
			})
		}
	})
	t.Run("closed wall", func(t *testing.T) {
		corners := [][2]float64{{-18, -14}, {18, -14}, {18, 22}, {34, 22}, {34, 78}, {-34, 78}, {-34, 22}, {-18, 22}}
		inside := func(x, z float64) bool {
			return math.Abs(x) < 18 && z > -14 && z <= 22 || math.Abs(x) < 34 && z > 22 && z < 78
		}
		gates := [][2]float64{{0, -14}, {18, 0}, {0, 78}, {-18, 0}}
		tries := 0
		var solid []protocol.Collider
		for _, col := range s.solid {
			c := sim.Vec{float64(col.Center[0]), float64(col.Center[1]), float64(col.Center[2])}
			if c.Sub(at(0, 32, 0)).Len() < 75 && c.Len() < terrain.HavenRadius+6 {
				solid = append(solid, col)
			}
		}
		for i, a := range corners {
			b := corners[(i+1)%len(corners)]
			length := math.Hypot(b[0]-a[0], b[1]-a[1])
			ux, uz := (b[0]-a[0])/length, (b[1]-a[1])/length
			// The corners go round with the inside on the left: out is (uz, -ux).
			for d := .1; d < length; d += .35 {
				x, z := a[0]+ux*d, a[1]+uz*d
				if slices.ContainsFunc(gates, func(g [2]float64) bool { return math.Hypot(g[0]-x, g[1]-z) < 1.5 }) {
					continue
				}
				for _, lean := range []float64{-.7, 0, .7} { // straight, and slantwise into the joints
					p := sim.SpawnState(s.terrain)
					p.Pos = at(x-uz*1.6, z+ux*1.6, 0)
					if !inside(p.Pos[0], p.Pos[2]) {
						continue // round the corner already
					}
					look := p.Facing
					dir := sim.Vec{uz + lean*ux, 0, -ux + lean*uz}
					tries++
					for n := 0; n < 2*sim.TickHz; n++ {
						look = sim.Step(&p, sim.Input{MoveY: 1, ActionMask: sim.ActionJump, Look: dir, Colliders: solid}, look, s.terrain, sim.DT)
						k := terrain.HavenRadius / p.Pos[1]
						px, pz := p.Pos[0]*k, p.Pos[2]*k
						if slices.ContainsFunc(gates, func(g [2]float64) bool { return math.Hypot(g[0]-px, g[1]-pz) < 1.5 }) {
							break // slid along the wall into a gate, which is open
						}
						if !inside(px, pz) {
							t.Fatalf("through the wall at %.1f, %.1f to %.1f, %.1f, %.1f m up", x, z, px, pz, p.Pos.Len()-terrain.HavenRadius)
						}
					}
				}
			}
		}
		if tries < 1500 {
			t.Fatalf("only %d tries", tries)
		}
	})
	t.Run("clear ground", func(t *testing.T) {
		var near []protocol.Collider
		for _, col := range s.solid {
			c := sim.Vec{float64(col.Center[0]), float64(col.Center[1]), float64(col.Center[2])}
			if c.Sub(at(0, 47, 0)).Len() < 45 && c[2] > 20.5 {
				near = append(near, col)
			}
		}
		free := func(what string, x, z, r float64) {
			// From above the paint to above the shuttle and any ship.
			for h := r + .15; h < 8; h += .6 {
				for _, col := range near {
					if sim.ColliderWithin(at(x, z, h), r, col) {
						t.Fatalf("%s: something solid at %.1f, %.1f, %.1f m up", what, x, z, h)
					}
				}
			}
		}
		for r := 0.; r <= 13.25; r += .53 {
			n := math.Ceil(1 + 5*math.Pi*r)
			for i := 0.; i < n; i++ {
				sn, cs := math.Sincos(2 * math.Pi * i / n)
				free("shuttle pad", 17+r*sn, 44+r*cs, .25)
			}
		}
		// Five metres beside a hull 1.4 m to a side, and nothing over it. The
		// gate and the port wall, which berth 1 stands against, are south of z 23.4.
		for x := -6.15; x <= 6.2; x += .4 {
			for z := 23.75; z <= 72; z += .4 {
				if x < -2.3 && z < 27.1 {
					continue // the kiosk, in sight of the gate and 3.5 m from berth 1
				}
				free("ship row", x, z, .25)
			}
		}
		free("ramp foot", 17, 30.5, 1)
		for x := 5.5; x <= 30; x += .5 {
			for z := 61.5; z <= 74.5; z += .5 {
				free("pad 02", x, z, .25)
			}
		}
		for i, bay := range bays {
			for x := -2.6; x <= 2.6; x += .4 {
				for z := -2.2; z <= 2.2; z += .4 {
					free(fmt.Sprintf("bay %d", i+1), bay[0]+x, bay[1]+z, .25)
				}
			}
		}
	})
	t.Run("crew", func(t *testing.T) {
		for tick := 0; tick < ticksOf(90); tick++ {
			s.tick()
			for _, r := range s.residents {
				if r.ent.Def != "npc.haven.marshal" && r.ent.Def != "npc.haven.stevedore" {
					continue
				}
				p := sim.Vec(r.ent.Pos)
				if d := p.Sub(at(17, 44, 0)).Len(); d < 13.5 || math.Abs(p[0]) < 8 {
					t.Fatalf("%s walks where ships stand: %.1f", r.ent.Def, p)
				}
			}
		}
	})
}
