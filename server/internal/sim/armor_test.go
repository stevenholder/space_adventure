package sim

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Zones from hit height and the shot's closest approach to the body axis:
// a 1.8 m, 0.35 m capsule standing on the origin along +Y, shot along +Z.
func TestZoneOf(t *testing.T) {
	feet, up, dir := Vec{0, 0, 0}, Vec{0, 1, 0}, Vec{0, 0, 1}
	for _, c := range []struct {
		name  string
		point Vec
		dir   Vec
		want  Zone
	}{
		{"crown", Vec{0, 1.75, -0.3}, dir, ZoneHead},
		{"head band edge", Vec{0, 1.5, -0.3}, dir, ZoneHead},
		{"chest centre", Vec{0, 1.2, -0.35}, dir, ZoneTorso},
		{"chest, off-centre but inside", Vec{0.2, 1.2, -0.28}, dir, ZoneTorso},
		{"shoulder edge", Vec{0.3, 1.2, -0.18}, dir, ZoneArms},
		{"other edge", Vec{-0.25, 1.0, -0.24}, dir, ZoneArms},
		{"hips", Vec{0, 0.80, -0.35}, dir, ZoneLegs},
		{"shin, edge", Vec{0.3, 0.3, -0.1}, dir, ZoneLegs},
		{"edge, no direction (swing)", Vec{0.3, 1.2, -0.18}, Vec{}, ZoneTorso},
	} {
		if got := ZoneOf(c.point, feet, up, 1.8, 0.35, c.dir); got != c.want {
			t.Errorf("%s: zone %v, want %v", c.name, got, c.want)
		}
	}
	// The same edge from a shooter on the other side is still an arm.
	if z := ZoneOf(Vec{0.3, 1.2, 0.18}, feet, up, 1.8, 0.35, Vec{0, 0, -1}); z != ZoneArms {
		t.Errorf("reverse edge: %v", z)
	}
}

// The penetration formula, both branches, exactly as ROADMAP Phase 30 has it.
func TestPenFactorBranches(t *testing.T) {
	g := Guard{Class: 4, Resist: map[string]float64{"kinetic": 0.4}}
	if m, stopped := PenFactor(4, "kinetic", g); stopped || math.Abs(m-(1-0.4*0.25)) > 1e-12 {
		t.Fatalf("pen = class: %v %v, want penetrated × 0.9", m, stopped)
	}
	if m, stopped := PenFactor(6, "kinetic", g); stopped || math.Abs(m-0.9) > 1e-12 {
		t.Fatalf("pen > class: %v %v", m, stopped)
	}
	if m, stopped := PenFactor(2, "kinetic", g); !stopped || math.Abs(m-0.6*0.36) > 1e-12 {
		t.Fatalf("pen 2 < class 4: %v %v, want stopped × 0.6 × 0.6²", m, stopped)
	}
	// C227: the same shot does more through class-below-pen armor than class-above.
	low := Resolve(Strike{Damage: 25, Type: "energy", Pen: 3}, ZoneTorso, &Protection{ZoneTorso: {Class: 2}})
	high := Resolve(Strike{Damage: 25, Type: "energy", Pen: 3}, ZoneTorso, &Protection{ZoneTorso: {Class: 5}})
	if low.Stopped || !high.Stopped || low.Damage <= high.Damage || low.Damage != 25 || high.Damage != 9 {
		t.Fatalf("C227: class 2 → %+v, class 5 → %+v", low, high)
	}
	// Minimum 1.
	if s := Resolve(Strike{Damage: 2, Type: "kinetic", Pen: 1}, ZoneTorso, &Protection{ZoneTorso: {Class: 6, Resist: map[string]float64{"kinetic": 0.8}}}); s.Damage != 1 {
		t.Fatalf("minimum: %d", s.Damage)
	}
}

// C228: resist is per damage type — a thermal suit takes less from fire.
func TestResistByType(t *testing.T) {
	reg := realReg(t)
	eq := map[string]store.Stack{"chest": {Item: "armor.suit.raider", Qty: 1}}
	p := ProtectionOf(reg, eq)
	fire := Resolve(Strike{Damage: 40, Type: "thermal", Pen: 2}, ZoneTorso, &p)
	kin := Resolve(Strike{Damage: 40, Type: "kinetic", Pen: 2}, ZoneTorso, &p)
	if fire.Damage >= kin.Damage {
		t.Fatalf("raider suit: fire %d, kinetic %d — thermal must cost less", fire.Damage, kin.Damage)
	}
}

// C226: a helmet changes head hits and nothing else.
func TestHelmetHeadOnly(t *testing.T) {
	reg := realReg(t)
	bare := ProtectionOf(reg, nil)
	helm := ProtectionOf(reg, map[string]store.Stack{"head": {Item: "armor.helmet.bulwark", Qty: 1}})
	st := Strike{Damage: 50, Type: "energy", Pen: 3}
	for _, z := range BodyZones {
		b, h := Resolve(st, z, &bare).Damage, Resolve(st, z, &helm).Damage
		if z == ZoneHead && h >= b {
			t.Fatalf("head: %d with a helmet, %d bare", h, b)
		}
		if z != ZoneHead && h != b {
			t.Fatalf("%v: %d with a helmet, %d bare — a helmet guards the head only", z, h, b)
		}
	}
}

// Slots cover their zones; the best piece on a zone wins; quality scales.
func TestProtectionOfSlots(t *testing.T) {
	reg := realReg(t)
	p := ProtectionOf(reg, map[string]store.Stack{
		"chest": {Item: "armor.suit.scout", Qty: 1},
		"hands": {Item: "armor.gloves.bulwark", Qty: 1},
		"feet":  {Item: "armor.boots.scout", Qty: 1},
	})
	if p[ZoneTorso].Class != 2 || p[ZoneArms].Class != 4 || p[ZoneLegs].Class != 2 || p[ZoneHead].Armored() {
		t.Fatalf("zones: head %v torso %v arms %v legs %v", p[ZoneHead].Class, p[ZoneTorso].Class, p[ZoneArms].Class, p[ZoneLegs].Class)
	}
	if p[ZoneArms].Slot != "hands" {
		t.Fatalf("arms guard from %q, want the gloves", p[ZoneArms].Slot)
	}
}

// Wear: absorbed × 0.1, at least 1; below half durability class and resist
// fall linearly to half at 0.
func TestDurabilityWearAndDegrade(t *testing.T) {
	g := Guard{Class: 4, Resist: map[string]float64{"kinetic": 0.5}, UID: 9, Slot: "chest"}
	s := Resolve(Strike{Damage: 30, Type: "kinetic", Pen: 4}, ZoneTorso, &Protection{ZoneTorso: g})
	// penetrated: 30 × (1 − 0.125) = 26.25 → 26; absorbed 3.75 → wear 0.375 → 1 (minimum)
	if s.Damage != 26 || len(s.Wear) != 1 || s.Wear[0] != (Wear{UID: 9, Slot: "chest", Amount: 1}) {
		t.Fatalf("struck %+v", s)
	}
	s = Resolve(Strike{Damage: 100, Type: "kinetic", Pen: 1}, ZoneTorso, &Protection{ZoneTorso: g})
	// stopped: 100 × 0.5 × 0.6³ = 10.8 → 11; absorbed 89.2 → wear 9
	if s.Damage != 11 || s.Wear[0].Amount != 9 {
		t.Fatalf("stopped %+v", s)
	}
	for _, c := range []struct {
		dur, max int
		want     float64
	}{{100, 100, 1}, {50, 100, 1}, {25, 100, 0.75}, {0, 100, 0.5}} {
		if got := WearFactor(c.dur, c.max); math.Abs(got-c.want) > 1e-12 {
			t.Errorf("WearFactor(%d/%d) = %v, want %v", c.dur, c.max, got, c.want)
		}
	}
	a := defs.Armor{Class: 4, Resist: map[string]float64{"kinetic": 0.4}}
	full := PieceGuard(a, store.Stack{Item: "x", UID: 1, Quality: 50, Dur: 100, DurMax: 100})
	broke := PieceGuard(a, store.Stack{Item: "x", UID: 1, Quality: 50, Dur: 0, DurMax: 100})
	if full.Class != 4 || broke.Class != 2 || math.Abs(broke.Resist["kinetic"]-0.2) > 1e-12 {
		t.Fatalf("degrade: full %v, broken %v %v", full.Class, broke.Class, broke.Resist)
	}
	// Weapons: spread and recoil grow below 25 %, to 1.5 × at 0.
	if WeaponWearMult(30, 100) != 1 || WeaponWearMult(0, 100) != 1.5 || math.Abs(WeaponWearMult(12, 100)-1.26) > 1e-9 {
		t.Fatalf("weapon wear mult: %v %v %v", WeaponWearMult(30, 100), WeaponWearMult(0, 100), WeaponWearMult(12, 100))
	}
}

// C229 (unit): wear lands on the bag and the doll; repair pays the material,
// restores to full and lowers the max by 3 %.
func TestWearAndRepair(t *testing.T) {
	reg := realReg(t)
	suit, _ := NewInstance(reg, "armor.suit.bulwark", "", "", BaseQuality)
	p := &store.Player{Inventory: []store.Stack{suit}, Equipped: map[string]store.Stack{}}
	if err := EquipUID(p, "chest", "", suit.UID, reg); err != nil {
		t.Fatal(err)
	}
	if _, _, err := Repair(p, suit.UID, reg); err == nil || err.Error() != ReasonFull {
		t.Fatalf("repairing a full item: %v", err)
	}
	WearUID(p, suit.UID, 40)
	if p.Equipped["chest"].Dur != suit.DurMax-40 || p.Inventory[0].Dur != suit.DurMax-40 {
		t.Fatalf("wear: worn %d, bag %d", p.Equipped["chest"].Dur, p.Inventory[0].Dur)
	}
	cost := RepairCost(reg.Items["armor.suit.bulwark"], p.Inventory[0])
	if cost.Item != reg.Items["armor.suit.bulwark"].Repair.Item || cost.Qty < 1 {
		t.Fatalf("cost %+v", cost)
	}
	if _, _, err := Repair(p, suit.UID, reg); err == nil || err.Error() != "missing_inputs" {
		t.Fatalf("repair with no material: %v", err)
	}
	if err := AddItem(p, cost.Item, cost.Qty, reg); err != nil {
		t.Fatal(err)
	}
	st, _, err := Repair(p, suit.UID, reg)
	wantMax := suit.DurMax - int(math.Round(float64(suit.DurMax)*RepairMaxLoss))
	if err != nil || st.Dur != wantMax || st.DurMax != wantMax || p.Equipped["chest"].DurMax != wantMax || CountItem(p, cost.Item) != 0 {
		t.Fatalf("repaired %+v (err %v), want dur = dur_max = %d, material spent", st, err, wantMax)
	}
	// Death: every worn instance loses 10 % of its max.
	DeathWearAll(p)
	if d := p.Equipped["chest"].Dur; d != wantMax-int(math.Ceil(float64(wantMax)*DeathWear)) {
		t.Fatalf("after death dur %d", d)
	}
}

// C230 (unit): an NPC's worn armor and a creature's natural armor apply
// through the same code.
func TestNPCProtection(t *testing.T) {
	reg := realReg(t)
	st := Strike{Damage: 25, Type: "energy", Pen: 3}
	grunt := NPCProtection(reg, reg.NPCs["npc.grunt"])
	if got := Resolve(st, ZoneTorso, &grunt).Damage; got >= 25 {
		t.Fatalf("raider-armoured grunt took %d of 25", got)
	}
	none := NPCProtection(reg, defs.NPC{})
	if got := Resolve(st, ZoneTorso, &none).Damage; got != 25 {
		t.Fatalf("an unarmoured body took %d of 25", got)
	}
	drone := NPCProtection(reg, reg.NPCs["mob.mech.eye_drone"])
	if !drone[ZoneHead].Armored() || drone[ZoneLegs].Class != 3 {
		t.Fatalf("mech natural armor: %+v", drone)
	}
	if got := Resolve(Strike{Damage: 25, Type: "energy", Pen: 2}, ZoneTorso, &drone).Damage; got >= 25 {
		t.Fatalf("drone took %d of a pen-2 round", got)
	}
}

// A blast spreads over the four zones, each through its own armor.
func TestBlastSpreads(t *testing.T) {
	p := Protection{ZoneTorso: {Class: 6, Resist: map[string]float64{"explosive": 0.8}, UID: 1, Slot: "chest"}}
	s := Resolve(Strike{Damage: 100, Type: "explosive", Pen: 4}, ZoneSpread, &p)
	// head 10 + arms 20 + legs 25 land whole; the torso's 45 × 0.2 × 0.36 = 3.24
	if s.Damage != 58 || !s.Stopped || len(s.Wear) != 1 {
		t.Fatalf("blast %+v", s)
	}
	if f := HitFlags(false, s); f&protocol.HitFlagStopped == 0 || f&protocol.HitZoneMask>>protocol.HitZoneShift != uint8(ZoneSpread) {
		t.Fatalf("flags %08b", f)
	}
}

// Weight thresholds: capacity 40 + 0.3 × Athletics + packs; over it sprint
// stops, over 1.5 × nothing moves. C231 (unit).
func TestCarryThresholds(t *testing.T) {
	reg := realReg(t)
	p := &store.Player{Equipped: map[string]store.Stack{}}
	c := CarryOf(reg, p, 10)
	if c.Capacity != 43 || c.Load != LoadFree || c.ArmorSprint != 1 {
		t.Fatalf("empty: %+v", c)
	}
	if err := AddItem(p, "mat.ore.iron", 45, reg); err != nil {
		t.Fatal(err)
	}
	if c = CarryOf(reg, p, 10); c.Kg != 45 || c.Load != LoadOver {
		t.Fatalf("45 kg of 43: %+v", c)
	}
	pack, _ := NewInstance(reg, "pack.scout", "", "", BaseQuality)
	p.Inventory = append(p.Inventory, pack)
	if err := EquipUID(p, "back", "", pack.UID, reg); err != nil {
		t.Fatal(err)
	}
	if c = CarryOf(reg, p, 10); c.Capacity != 43+reg.Items["pack.scout"].Carry || c.Load != LoadFree {
		t.Fatalf("with a pack: %+v", c)
	}
	if LoadOf(64.6, 43) != LoadPinned || LoadOf(64.4, 43) != LoadOver || LoadOf(43, 43) != LoadFree {
		t.Fatal("LoadOf thresholds")
	}
	suit, _ := NewInstance(reg, "armor.suit.bulwark", "", "", BaseQuality)
	p.Inventory = append(p.Inventory, suit)
	_ = EquipUID(p, "chest", "", suit.UID, reg)
	if c = CarryOf(reg, p, 10); c.Heaviest != "heavy" || math.Abs(c.ArmorSprint-0.88) > 1e-12 {
		t.Fatalf("heavy suit sprint: %+v", c)
	}
}

// The movement rule both sims share: over capacity no sprint and × 0.75;
// pinned, nothing moves.
func TestLoadMovement(t *testing.T) {
	f := flatField(terrain.HavenRadius)
	speed := func(load uint8, mask uint16) float64 {
		st := SpawnState(f)
		var look Vec = st.Facing
		for i := 0; i < 120; i++ {
			look = Step(&st, Input{MoveY: 1, Look: st.Facing, ActionMask: mask, Load: load}, look, f, DT)
		}
		up := st.Pos.Scale(1 / st.Pos.Len())
		return st.Vel.Sub(up.Scale(st.Vel.Dot(up))).Len()
	}
	if v := speed(LoadFree, ActionSprint); math.Abs(v-SprintSpeed) > 0.05 {
		t.Fatalf("free sprint %v", v)
	}
	if v := speed(LoadOver, ActionSprint); math.Abs(v-WalkSpeed*OverMult) > 0.05 {
		t.Fatalf("over capacity, sprint held: %v, want %v", v, WalkSpeed*OverMult)
	}
	if v := speed(LoadPinned, ActionSprint|ActionJump); v > 0.01 {
		t.Fatalf("pinned moved at %v", v)
	}
}

// Loop defaults (2026-12-20): UseUID keeps the shots toward the next wear
// point on the instance and pays one durability point per `per` of them.
func TestUseUIDCountsOnTheInstance(t *testing.T) {
	gun := store.Stack{Item: "weapon.pulse", Qty: 1, UID: 5, Dur: 100, DurMax: 100}
	p := &store.Player{Inventory: []store.Stack{gun}, Equipped: map[string]store.Stack{"primary": gun}}
	if !UseUID(p, 5, 49, ShotsPerWear) || p.Inventory[0].Dur != 100 || p.Inventory[0].Uses != 49 {
		t.Fatalf("49 shots: %+v", p.Inventory[0])
	}
	UseUID(p, 5, 1, ShotsPerWear)
	if p.Inventory[0].Dur != 99 || p.Inventory[0].Uses != 0 || p.Equipped["primary"].Dur != 99 {
		t.Fatalf("the 50th shot: %+v worn %+v", p.Inventory[0], p.Equipped["primary"])
	}
	UseUID(p, 5, 120, ShotsPerWear)
	if p.Inventory[0].Dur != 97 || p.Inventory[0].Uses != 20 || p.Equipped["primary"].Uses != 20 {
		t.Fatalf("120 more: %+v", p.Inventory[0])
	}
	if UseUID(p, 6, 1, ShotsPerWear) {
		t.Fatal("an absent uid was used")
	}
}
