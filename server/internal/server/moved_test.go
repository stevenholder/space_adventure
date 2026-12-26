package server

import (
	"context"
	"testing"
	"time"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// What was saved on the Contested Frontier of 2,500 m is not lost in the ground of
// the one of 5,000 m (docs/FRONTIER.md): ships are in the hangar with what is in them,
// chests stand on dry ground with theirs, and a second start changes nothing more.
func TestTheSmallFrontiersThings(t *testing.T) {
	singleHostOnly(t, "a mesh host reads the same rows by another way")
	ctx := context.Background()
	st := openTestStore(t)
	kade, _ := putRows(t, st)
	p, err := st.GetPlayer(ctx, kade)
	if err != nil {
		t.Fatal(err)
	}
	new5, err := NewPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	dirs := []terrain.Vec{{0, 1, 0}, {.3, .9, .2}, {-.7, .1, .7}, {.866, -.5, 0}, {.1, -.2, -.9}}
	for i, d := range dirs {
		d = terrain.Normalize(d)
		if err := st.PutStructure(ctx, &store.Structure{ID: "s_" + string(rune('a'+i)), Owner: kade, OwnerName: "Kade", Item: "structure.chest",
			Pos: [3]float64(d.Scale(2512)), Planet: "conflict", PlacedMs: 1, Stacks: store.Stacks{{Item: "mat.scrap", Qty: 3 + i}}}); err != nil {
			t.Fatal(err)
		}
	}
	d := terrain.Normalize(dirs[1])
	kept := d.Scale(new5.terrain.SampleRadius(d) + 1)
	for id, at := range map[string]terrain.Vec{"v_ground": d.Scale(2511), "v_pad": {0, 3501, 0}, "v_new": kept} {
		v := store.Vehicle{ID: id, Def: "ship.v1", Owner: p.CharacterID, OwnerName: "Kade", Planet: "conflict", State: store.VehicleWorld,
			Pos: [3]float64(at), Quat: [4]float64{0, 0, 0, 1}, Health: 100, Rev: 1, MadeMs: 1, UsedMs: time.Now().UnixMilli(), Stacks: store.Stacks{{Item: "mat.scrap", Qty: 7}}}
		if err := store.MakeVehicle(ctx, st.DB, &v); err != nil {
			t.Fatal(err)
		}
	}
	look := func(s *Server) map[string]sim.Vec {
		s.mu.Lock()
		defer s.mu.Unlock()
		at := map[string]sim.Vec{}
		for _, e := range s.world.Ents {
			if x := structureOf(e); x != nil {
				dir := terrain.Normalize(e.Pos)
				if h := sim.Vec(e.Pos).Len() - s.terrain.SampleRadius(dir); h < -.01 || h > .01 || s.terrain.WaterDepth(dir) > 0 || len(x.Stacks) != 1 {
					t.Errorf("chest %s is %.2f m over the ground, in %.1f m of water, with %v", x.Key, h, s.terrain.WaterDepth(dir), x.Stacks)
				}
				at[x.Key] = e.Pos
			}
		}
		for _, id := range []string{"v_ground", "v_pad", "v_new"} {
			v := s.vehicles[id]
			if v == nil || len(v.Stacks) != 1 || v.Stacks[0].Qty != 7 || (v.State == store.VehicleTowed) == (id == "v_new") {
				t.Errorf("%s: %+v", id, v)
			}
		}
		return at
	}
	if err := new5.SetStore(st); err != nil {
		t.Fatal(err)
	}
	first := look(new5)
	if len(first) != len(dirs) {
		t.Fatalf("%d chests, want %d", len(first), len(dirs))
	}
	new5.tick() // what moved is saved
	eventually(t, "the ships' rows", func() bool {
		rows, err := store.ReadVehicles(ctx, st.DB, `state = 'towed'`)
		return err == nil && len(rows) == 2
	})
	again, err := NewPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	if err := again.SetStore(st); err != nil {
		t.Fatal(err)
	}
	for id, pos := range look(again) {
		if pos.Sub(first[id]).Len() > .01 {
			t.Errorf("%s moved again", id)
		}
	}
}
