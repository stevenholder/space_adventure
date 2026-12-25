package server

import (
	"context"
	"encoding/json"
	"reflect"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// A database from the 150 m planet starts Haven (#357): a character comes over
// with what it carries and its bank, and what stood on the old planet stays in
// the database, out of the world and untouched.
func TestHavenOnAHomeDatabase(t *testing.T) {
	singleHostOnly(t, "a mesh host seats only the characters of its place")
	ctx := context.Background()
	st := openTestStore(t)
	kade, _ := putRows(t, st)
	p, err := st.GetPlayer(ctx, kade)
	if err != nil {
		t.Fatal(err)
	}
	p.Planet, p.Pos, p.Credits = "home", [3]float64{0, 151, 0}, 77
	p.Inventory = store.Stacks{{Item: "mat.scrap", Qty: 12}}
	p.Missions = map[string]*store.MissionState{"mission.gunners": {Active: true, Count: 1}} // Haven has no such job
	if err := st.PutPlayer(ctx, p); err != nil {
		t.Fatal(err)
	}
	for _, r := range []store.Structure{
		{ID: "s_1_old", Owner: kade, OwnerName: "Kade", Item: "structure.chest", Pos: [3]float64{0, 151, 9}, Planet: "home", PlacedMs: 1, Stacks: store.Stacks{{Item: "mat.scrap", Qty: 3}}},
		{ID: bankKey(kade), Owner: kade, Item: "npc.banker", Planet: "home", PlacedMs: 2, Stacks: store.Stacks{{Item: "mat.scrap", Qty: 40}}},
	} {
		if err := st.PutStructure(ctx, &r); err != nil {
			t.Fatal(err)
		}
	}
	ship := store.Vehicle{ID: store.NewVehicleID(), Def: "ship.v1", Owner: p.CharacterID, OwnerName: "Kade", Planet: "home",
		State: store.VehicleWorld, Pos: [3]float64{9, 151, 0}, Quat: [4]float64{0, 0, 0, 1}, Health: 100, Rev: 1, MadeMs: 1, UsedMs: 1}
	if err := store.MakeVehicle(ctx, st.DB, &ship); err != nil {
		t.Fatal(err)
	}
	old := func() (sts []store.Structure, vs []store.Vehicle) {
		t.Helper()
		sts, err := store.ReadStructures(ctx, st.DB, `planet = 'home' AND id NOT LIKE 'bank:%'`)
		if err != nil {
			t.Fatal(err)
		}
		if vs, err = store.ReadVehicles(ctx, st.DB, `planet = 'home'`); err != nil {
			t.Fatal(err)
		}
		return sts, vs
	}
	wantSts, wantVs := old()

	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	s, url := serveStrictWorld(t, s, st, false)
	a, c := joinToken(t, s, url, kade)
	s.mu.Lock()
	for _, e := range s.world.Ents {
		if structureOf(e) != nil {
			t.Errorf("%s of the old planet stands on Haven", e.Def)
		}
	}
	if len(s.vehicles) != 1 { // the public rover
		t.Errorf("%d vehicles on Haven, want the public rover only", len(s.vehicles))
	}
	if h := s.banks[bankKey(kade)]; h == nil || len(h.Stacks) != 1 || h.Stacks[0].Qty != 40 {
		t.Errorf("the bank did not come along: %+v", h)
	}
	if d := terrain.Vec(c.entity.State.Pos).Len(); d < terrain.HavenRadius-30 {
		t.Errorf("it stands %.0f m from the centre, inside Haven", d)
	}
	s.mu.Unlock()
	if inv, _ := invOf(t, a.cmdOK(t, 1, protocol.OpInventory, `{}`)); len(inv) != 2 || inv[0].Qty != 12 || inv[1].Item != sim.StandardUndersuit {
		t.Errorf("bag %+v, want the 12 scrap and the issued undersuit", inv)
	}
	var list struct{ State map[string]store.MissionState }
	if err := json.Unmarshal(a.cmdOK(t, 2, protocol.OpMissionList, `{}`).Data, &list); err != nil {
		t.Errorf("the journal: %v", err)
	}
	a.ws.conn.Close()
	row := waitPlayerRow(t, st, kade, func(p *store.Player) bool { return p.Planet == "haven" })
	if row.Credits != 77 {
		t.Errorf("%d credits, want 77", row.Credits)
	}
	if sts, vs := old(); !reflect.DeepEqual(sts, wantSts) || !reflect.DeepEqual(vs, wantVs) || len(sts) != 1 || len(vs) != 1 {
		t.Errorf("the rows left behind changed:\n%+v %+v\nwant\n%+v %+v", sts, vs, wantSts, wantVs)
	}
}
