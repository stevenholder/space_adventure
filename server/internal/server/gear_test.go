package server

// Phase 30 over the real wire: the `gear` event, wear paid by the sweep,
// the repair cmd at a placed bench, NPC armor, and the vehicle cargo hold
// (C229-C231 server halves).

import (
	"encoding/json"
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

type gearBody struct {
	Kg        float64                `json:"kg"`
	Cap       float64                `json:"cap"`
	Load      uint8                  `json:"load"`
	Sprint    float64                `json:"sprint"`
	Zones     map[string]gearZone    `json:"zones"`
	Equipped  map[string]store.Stack `json:"equipped"`
	Inventory []store.Stack          `json:"inventory"`
}

// lastGear drains c's buffered and incoming events for a `gear` matching ok.
func lastGear(t *testing.T, c *pClient, ok func(gearBody) bool) gearBody {
	t.Helper()
	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		ev := c.event(t, protocol.EventGear)
		var g gearBody
		if err := json.Unmarshal(ev.Data, &g); err != nil {
			t.Fatalf("gear: %v (%s)", err, ev.Data)
		}
		if ok(g) {
			return g
		}
	}
	t.Fatal("no matching gear event")
	return gearBody{}
}

// Wearing armor reaches the owner as per-zone protection; a hit on it
// costs durability (paid by the sweep, sent in the next `gear`); dying
// takes 10 % of max off everything worn.
func TestGearEventAndWear(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	suit, err := sim.NewInstance(s.reg, "armor.suit.bulwark", "", "", sim.BaseQuality)
	if err != nil {
		t.Fatal(err)
	}
	give(ca, suit)
	a.cmdOK(t, 1, protocol.OpEquip, fmt.Sprintf(`{"slot":"chest","uid":%d}`, suit.UID))
	g := lastGear(t, a, func(g gearBody) bool { return g.Zones["torso"].Class > 0 })
	if g.Zones["torso"].Class != 5 || g.Zones["arms"].Class != 5 || g.Zones["head"].Class != 0 || g.Zones["torso"].UID != suit.UID {
		t.Fatalf("zones %+v", g.Zones)
	}
	if g.Sprint != 0.88 || g.Kg != 12 {
		t.Fatalf("heavy suit: sprint %v kg %v", g.Sprint, g.Kg)
	}

	s.mu.Lock()
	s.damagePlayer(ca.entity.ID, sim.Strike{Damage: 60, Type: "kinetic", Pen: 2}, sim.ZoneTorso, 0)
	health := ca.vitals.Health
	s.mu.Unlock()
	// stopped: 60 × (1 − 0.45) × 0.6³ = 7.1 → 7; absorbed 52.9 → wear 5
	if health != 93 {
		t.Fatalf("health %d after a stopped 60, want 93", health)
	}
	g = lastGear(t, a, func(g gearBody) bool { return g.Equipped["chest"].Dur < suit.DurMax })
	if g.Equipped["chest"].Dur != suit.DurMax-5 {
		t.Fatalf("dur %d, want %d", g.Equipped["chest"].Dur, suit.DurMax-5)
	}

	s.mu.Lock()
	s.damagePlayer(ca.entity.ID, sim.Strike{Damage: 500, Type: "explosive", Pen: 6}, sim.ZoneSpread, 0)
	s.mu.Unlock()
	// blast wear: torso 225 × 0.0875 absorbed → 2, arms 100 × 0.0875 → 1
	// (the suit covers both); then the death's 10 % of max
	want := suit.DurMax - 5 - 3 - 10
	g = lastGear(t, a, func(g gearBody) bool { return g.Equipped["chest"].Dur < suit.DurMax-5 })
	if got := g.Equipped["chest"].Dur; got != want {
		t.Fatalf("after a killing blast dur %d, want about %d", got, want)
	}
}

// C229 server half: a repair at a placed bench pays the material, restores
// the item and lowers its max; a chest is no bench.
func TestRepairAtBench(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	pos, f := flatSpot(t, s)
	target := placeTarget(s, pos, f)
	standAt(s, ca, pos, f, sim.Vec{})
	suit, _ := sim.NewInstance(s.reg, "armor.suit.scout", "", "", sim.BaseQuality)
	suit.Dur = suit.DurMax / 4
	// Loop polish 2: vendor starter gear (the Scout suit) patches with scrap.
	mat := sim.RepairMaterial(s.reg.Items["armor.suit.scout"], suit)
	if mat.Item != "mat.scrap" {
		t.Fatalf("the vendor Scout suit repairs with %s, want scrap", mat.Item)
	}
	give(ca, store.Stack{Item: "structure.bench", Qty: 1}, suit, store.Stack{Item: mat.Item, Qty: 20})
	bench := placedID(t, a.cmdOK(t, 1, protocol.OpPlace, `{"item":"structure.bench"}`))
	standAt(s, ca, pos, f, aimLook(pos, target))

	if r := a.cmd(t, 2, protocol.OpRepair, fmt.Sprintf(`{"uid":%d,"station":999999}`, suit.UID)); r.Status != protocol.StatusNotFound {
		t.Fatalf("unknown station: %d", r.Status)
	}
	r := a.cmdOK(t, 3, protocol.OpRepair, fmt.Sprintf(`{"uid":%d,"station":%d}`, suit.UID, bench))
	var out struct {
		Item store.Stack `json:"item"`
		Cost store.Stack `json:"cost"`
	}
	if err := json.Unmarshal(r.Data, &out); err != nil {
		t.Fatal(err)
	}
	wantMax := suit.DurMax - 3 // 3 % of 100
	if out.Item.Dur != wantMax || out.Item.DurMax != wantMax || out.Cost.Item != mat.Item || out.Cost.Qty < 1 {
		t.Fatalf("repaired %+v cost %+v", out.Item, out.Cost)
	}
	if count(ca, mat.Item) != 20-out.Cost.Qty {
		t.Fatalf("material left %d", count(ca, mat.Item))
	}
	if why := refusal(t, a.cmd(t, 4, protocol.OpRepair, fmt.Sprintf(`{"uid":%d,"station":%d}`, suit.UID, bench))); why != "full" {
		t.Fatalf("second repair: %s", why)
	}
}

// C230 server half: the same shot does less to an armoured grunt than to an
// unarmoured range target, and the hit says so in its flags.
func TestArmoredNPCTakesLess(t *testing.T) {
	s, url := newTestServer(t)
	_, id := joinClient(t, url, "shooter")
	c := published(s, id)
	s.mu.Lock()
	defer s.mu.Unlock()
	var grunt, dummy *sim.Ent
	for _, e := range s.world.Ents {
		switch {
		case e.Kind == sim.EntityKind(protocol.EntityTypeNPC) && e.Def == "npc.grunt" && grunt == nil:
			grunt = e
		case e.Kind == sim.EntityKind(protocol.EntityTypeTarget) && dummy == nil:
			dummy = e
		}
	}
	if grunt == nil || dummy == nil {
		t.Fatal("no grunt or target in the world")
	}
	st := sim.Strike{Damage: 20, Type: "energy", Pen: 2}
	g0, d0 := grunt.Health, dummy.Health
	s.hitEntLocked(c, "marksmanship", grunt.ID, sim.Vec(grunt.Pos), st, sim.ZoneTorso)
	s.hitEntLocked(c, "marksmanship", dummy.ID, sim.Vec(dummy.Pos), st, sim.ZoneTorso)
	if lost, took := g0-grunt.Health, d0-dummy.Health; lost >= took || took != 20 {
		t.Fatalf("grunt lost %d, target %d of a 20", lost, took)
	}
}

// C231 server half: an over-capacity bag blocks sprint (the load reaches the
// step) and a rover's hold takes the load off you, up to its cargo kg, and
// keeps it across a restart.
func TestCargoHold(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, ana)
	rover, _ := sim.NewInstance(s.reg, "vehicle.rover", "", "", sim.BaseQuality)
	give(ca, rover, store.Stack{Item: "mat.ore.iron", Qty: 50})
	s.syncOwnedVehicles(ca)
	s.refreshGear(ca)
	s.mu.Lock()
	load := ca.carry.Load
	var veh *sim.Ent
	for _, e := range s.world.Ents {
		if o, ok := ownedVehicle(e); ok && o == kade {
			veh = e
		}
	}
	s.mu.Unlock()
	if load != sim.LoadOver {
		t.Fatalf("50 kg of ore: load %d, want over", load)
	}
	if veh == nil {
		t.Fatal("no owned rover")
	}
	vp := sim.Vec(veh.Pos)
	up := terrain.Normalize(vp)
	side := terrain.Normalize(terrain.Cross(up, sim.Vec{0, 0, 1}))
	stand := ground(s, vp.Add(side.Scale(4)))
	standAt(s, ca, stand, side.Scale(-1), sim.Vec{})

	// Sprinting over capacity is a walk at 0.75.
	s.mu.Lock()
	ca.input.Store(&protocol.Input{MoveY: 1, LookDir: [3]float32{float32(-side[0]), float32(-side[1]), float32(-side[2])}, ActionMask: protocol.ActionSprint})
	for i := 0; i < 60; i++ {
		ca.step(s.terrain, nil)
	}
	v := ca.entity.State.Vel.Len()
	s.mu.Unlock()
	standAt(s, ca, stand, side.Scale(-1), sim.Vec{})
	if v > sim.WalkSpeed*sim.OverMult+0.1 {
		t.Fatalf("over capacity sprint ran at %.2f m/s", v)
	}

	body := func(qty int) string {
		return fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":%d}`, veh.ID, qty)
	}
	got := chestOf(t, a.cmdOK(t, 1, protocol.OpChestPut, body(50)))
	if len(got.Chest) != 1 || got.Chest[0].Qty != 50 || count(ca, "mat.ore.iron") != 0 {
		t.Fatalf("hold %+v", got)
	}
	s.refreshGear(ca)
	s.mu.Lock()
	load = ca.carry.Load
	s.mu.Unlock()
	if load != sim.LoadFree {
		t.Fatalf("after the put load %d", load)
	}
	// Fill it toward its 400 kg: 50 ore + 5 benches (125) + 5 forges (200)
	// = 375; two chests (30) would pass it, one fits.
	put := func(seq uint16, item string, qty int) protocol.CmdResult {
		give(ca, rover, store.Stack{Item: item, Qty: qty})
		return a.cmd(t, seq, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":%q,"qty":%d}`, veh.ID, item, qty))
	}
	for i, it := range []string{"structure.bench", "structure.forge"} {
		if r := put(uint16(10+i), it, 5); r.Status != protocol.StatusOK {
			t.Fatalf("put %s: %d %s", it, r.Status, r.Data)
		}
	}
	if why := refusal(t, put(20, "structure.chest", 2)); why != reasonTooHeavy {
		t.Fatalf("over the hold: %s", why)
	}
	if r := put(21, "structure.chest", 1); r.Status != protocol.StatusOK {
		t.Fatalf("the last chest: %d %s", r.Status, r.Data)
	}
	// Not hers.
	standAt(s, cb, stand, side.Scale(-1), sim.Vec{})
	if why := refusal(t, b.cmd(t, 1, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"","qty":0}`, veh.ID))); why != "not_yours" {
		t.Fatalf("stranger: %s", why)
	}
	// Not picked up like a chest.
	if why := refusal(t, a.cmd(t, 31, protocol.OpPickUp, fmt.Sprintf(`{"structure":%d}`, veh.ID))); why != "wrong_station" {
		t.Fatalf("pick up a rover: %s", why)
	}

	// The hold survives a restart.
	rows := waitRows(t, st, func(r []store.Structure) bool { return len(r) == 1 && sim.StacksKg(s.reg, r[0].Stacks) == 390 })
	s2, url2 := newStrictWorld(t, st, false)
	if meshTests() {
		joinToken(t, s2, url2, kade) // there the hold comes with its owner
	}
	s2.mu.Lock()
	h := s2.cargo[cargoKey(kade, "vehicle.rover")]
	s2.mu.Unlock()
	if h == nil || sim.StacksKg(s2.reg, h.Stacks) != 390 {
		t.Fatalf("after restart: %+v (rows %d)", h, len(rows))
	}
}
