package server

// Phase 31 over the real wire: the PvP gate by zone security at both ends,
// downed / bleed / revive / execute / give up, the bag (C234/C235), the
// bank across a death and a restart (C236), NPC downing with one kill
// credit, and the aggressor flag the guards read.

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// contestedSpot is open ground 60+ m from the spawn, outside every safe
// zone and 60 m clear of every zone (no camp NPCs), with a facing.
func contestedSpot(t *testing.T, s *Server) (pos, f sim.Vec) {
	t.Helper()
	s.mu.Lock()
	defer s.mu.Unlock()
	spawn := sim.SpawnState(s.terrain).Pos
	up := terrain.Normalize(spawn)
	ref, right := yawBasis(up)
	for ring := 60.0; ring < 140; ring += 5 {
		for k := 0; k < 24; k++ {
			a := float64(k) * math.Pi / 12
			pos = ground(s, spawn.Add(ref.Scale(ring*math.Cos(a))).Add(right.Scale(ring*math.Sin(a))))
			if s.safeAt([3]float64(pos)) || !s.terrain.Walkable(terrain.Normalize(pos)) {
				continue
			}
			clear := true
			for _, z := range s.reg.Zones {
				d := terrain.Normalize(pos).Dot(terrain.Normalize(terrain.Vec(z.OriginDir)))
				if math.Acos(math.Min(1, d))*s.reg.Planet.Radius < 60 {
					clear = false
				}
			}
			if !clear {
				continue
			}
			u := terrain.Normalize(pos)
			f = terrain.Normalize(ref.Sub(u.Scale(ref.Dot(u))))
			return pos, f
		}
	}
	t.Fatal("no contested spot")
	return
}

// beside is a body 1.2 m to the right of pos.
func beside(s *Server, pos, f sim.Vec, m float64) sim.Vec {
	right := terrain.Cross(f, terrain.Normalize(pos))
	return ground(s, pos.Add(right.Scale(m)))
}

func downedOf(t *testing.T, ev protocol.Event) (left, max uint16, actor uint32, ch uint8) {
	t.Helper()
	if len(ev.Data) != 11 {
		t.Fatalf("downed event %d bytes, want 11", len(ev.Data))
	}
	d := ev.Data
	return binary.LittleEndian.Uint16(d[0:2]), binary.LittleEndian.Uint16(d[2:4]), binary.LittleEndian.Uint32(d[4:8]), d[8]
}

// channelEnd waits for c's channel_end and returns its reason.
func channelEnd(t *testing.T, c *pClient) string {
	t.Helper()
	ev := c.event(t, protocol.EventChannelEnd)
	var b struct {
		Reason string `json:"reason"`
	}
	_ = json.Unmarshal(ev.Data, &b)
	return b.Reason
}

func vitalsOf(s *Server, c *client) sim.Vitals {
	s.mu.Lock()
	defer s.mu.Unlock()
	return c.vitals
}

// C232: no PvP in a safe zone, at either end; PvP where both stand in
// contested space.
func TestPvPGateBothEnds(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	spawn := sim.SpawnState(s.terrain).Pos
	cpos, f := contestedSpot(t, s)

	if !s.safeAt([3]float64(spawn)) || s.safeAt([3]float64(cpos)) {
		t.Fatalf("spawn safe %v, wilderness safe %v", s.safeAt([3]float64(spawn)), s.safeAt([3]float64(cpos)))
	}
	camp := s.reg.Zones["camp"].OriginDir
	if s.safeAt([3]float64(ground(s, sim.Vec(camp)))) || !s.safeAt([3]float64(ground(s, sim.Vec(s.reg.Zones["relay"].OriginDir)))) {
		t.Fatal("camp should be contested, relay safe")
	}
	cases := []struct {
		name   string
		a, b   sim.Vec
		hurts  bool
		bodies int
	}{
		{"both contested", cpos, beside(s, cpos, f, 3), true, 1},
		{"shooter safe", ground(s, spawn.Add(f.Scale(5))), cpos, false, 0},
		{"victim safe", cpos, ground(s, spawn.Add(f.Scale(5))), false, 0},
		{"both safe", ground(s, spawn.Add(f.Scale(5))), beside(s, ground(s, spawn.Add(f.Scale(5))), f, 3), false, 0},
	}
	for _, c := range cases {
		standAt(s, ca, c.a, f, sim.Vec{})
		standAt(s, cb, c.b, f, sim.Vec{})
		s.mu.Lock()
		cb.vitals = sim.Vitals{Health: sim.PlayerMaxHealth}
		n := len(s.pvpBodies(ca))
		ok := s.pvpOK(ca, cb)
		s.mu.Unlock()
		if ok != c.hurts || n != c.bodies {
			t.Errorf("%s: pvpOK %v (want %v), bodies %d (want %d)", c.name, ok, c.hurts, n, c.bodies)
		}
	}

	// A real shot, both contested: the rifle's hit lands on Ana (pre-armor
	// 20 at 3 m, she wears nothing). From the spawn it does nothing.
	rifle, _ := sim.NewInstance(s.reg, "weapon.pulse", "", "", sim.BaseQuality)
	give(ca, rifle)
	ca.ident.Mutate(func(p *store.Player) { p.Equipped = map[string]store.Stack{"primary": rifle} })
	shoot := func(apos, bpos sim.Vec) int {
		look := terrain.Normalize(bpos.Add(terrain.Normalize(bpos).Scale(1.0)).Sub(apos.Add(terrain.Normalize(apos).Scale(eyeHeightMeters))))
		standAt(s, ca, apos, f, look)
		standAt(s, cb, bpos, f, sim.Vec{})
		s.mu.Lock()
		cb.vitals = sim.Vitals{Health: sim.PlayerMaxHealth}
		cb.entity.Health = sim.PlayerMaxHealth
		ca.entity.LastFireTick = 0
		s.mu.Unlock()
		time.Sleep(250 * time.Millisecond) // history at the new poses
		s.fire(ca, protocol.Fire{Seq: 1, Dir: [3]float32{float32(look[0]), float32(look[1]), float32(look[2])}})
		return vitalsOf(s, cb).Health
	}
	bpos := beside(s, cpos, f, 3)
	rookie := shoot(cpos, bpos)
	if h := rookie; h >= sim.PlayerMaxHealth {
		t.Fatalf("contested shot: Ana at %d, want hurt", h)
	}
	ca.ident.Mutate(func(p *store.Player) {
		p.Skills.XP = map[string]int64{"marksmanship": skills.PointsForLevel(99), "rifles": skills.PointsForLevel(99)}
	})
	s.refreshSkillMults(ca)
	if veteran := shoot(cpos, bpos); veteran != rookie {
		t.Fatalf("same PvP rifle shot left %d health at level 1 and %d at 99", rookie, veteran)
	}
	field, err := sim.NewInstance(s.reg, "weapon.pulse.field", "", "Gunsmith", sim.BaseQuality)
	if err != nil {
		t.Fatal(err)
	}
	give(ca, field)
	ca.ident.Mutate(func(p *store.Player) { p.Equipped[slotPrimary] = field })
	if hp := shoot(cpos, bpos); hp != rookie {
		t.Fatalf("field rifle PvP health %d, standard %d", hp, rookie)
	}
	s.mu.Lock()
	xp := ca.xpPending["rifles"]
	s.mu.Unlock()
	if xp != 0 || ca.ident.Snapshot().Skills.XP["rifles"] != skills.PointsForLevel(99) {
		t.Fatal("PvP trained rifle proficiency")
	}
	safeA := ground(s, spawn.Add(f.Scale(5)))
	if h := shoot(safeA, beside(s, safeA, f, 3)); h != sim.PlayerMaxHealth {
		t.Fatalf("safe shot: Ana at %d, want untouched", h)
	}
	s.mu.Lock()
	aggr := s.aggressor(ca)
	s.mu.Unlock()
	if !aggr {
		t.Fatal("the shooter who hurt a player is no aggressor")
	}
}

// C233: health 0 is downed (flag, bleed bar, crawl), the cmd gate holds,
// a bare revive stands the body up at 25 %, moving breaks it, a medkit
// makes it 2 s / 60 % and is used up; bleeding out kills.
func TestDownedReviveAndBleed(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	bpos := beside(s, pos, f, 1.2)
	standAt(s, cb, bpos, f, sim.Vec{})
	give(cb, store.Stack{Item: "consumable.medkit", Qty: 1})

	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 120, Type: "kinetic", Pen: 1}, sim.ZoneTorso, ca.entity.ID, false, false)
	v := cb.vitals
	flags := cb.flags(s.tickNo)
	s.mu.Unlock()
	if !v.Downed() || v.BleedTicks != 960 || flags&protocol.FlagDowned == 0 || flags&protocol.FlagDead != 0 {
		t.Fatalf("120 on 100: downed %v bleed %d flags %#x, want downed, 48 s (960), downed flag only", v.Downed(), v.BleedTicks, flags)
	}
	if left, max, _, _ := downedOf(t, b.event(t, protocol.EventDowned)); left != 960 || max != 960 {
		t.Fatalf("downed event %d/%d", left, max)
	}
	// The gate: no items while downed.
	if r := refusal(t, b.cmd(t, 1, protocol.OpUse, `{"item":"consumable.medkit"}`)); r != "downed" {
		t.Fatalf("use while downed: %s", r)
	}
	// Crawl: a sprinting input crawls at 0.8 m/s.
	s.mu.Lock()
	cb.input.Store(&protocol.Input{MoveY: 1, ActionMask: protocol.ActionSprint | protocol.ActionJump,
		LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	time.Sleep(1500 * time.Millisecond)
	s.mu.Lock()
	speed := cb.entity.State.Vel.Len()
	moved := cb.entity.State.Pos.Sub(bpos).Len()
	cb.input.Store(&protocol.Input{LookDir: [3]float32{float32(f[0]), float32(f[1]), float32(f[2])}})
	s.mu.Unlock()
	if speed > sim.CrawlSpeed+0.01 || speed < 0.6 || moved > 1.4 {
		t.Fatalf("downed sprint: speed %.3f moved %.2f, want a crawl at <= 0.8", speed, moved)
	}
	standAt(s, cb, bpos, f, sim.Vec{})

	// A bare revive (Kade carries nothing): 4 s; moving breaks it.
	r := a.cmdOK(t, 1, protocol.OpRevive, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	var rv struct {
		Seconds float64 `json:"seconds"`
		Pct     int     `json:"health_pct"`
	}
	_ = json.Unmarshal(r.Data, &rv)
	if rv.Seconds != 4 || rv.Pct != 25 {
		t.Fatalf("bare revive %+v", rv)
	}
	standAt(s, ca, ground(s, pos.Sub(f.Scale(1))), f, sim.Vec{})
	if why := channelEnd(t, a); why != "moved" {
		t.Fatalf("moved revive ended %q", why)
	}
	standAt(s, ca, pos, f, sim.Vec{})
	a.cmdOK(t, 2, protocol.OpRevive, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	if why := channelEnd(t, a); why != "done" {
		t.Fatalf("revive ended %q", why)
	}
	if v := vitalsOf(s, cb); v.Downed() || v.Health != 25 {
		t.Fatalf("after a bare revive: downed %v health %d, want up at 25", v.Downed(), v.Health)
	}

	// Down again; a medkit revive: 2 s, 60 %, the medkit used up.
	give(ca, store.Stack{Item: "consumable.medkit", Qty: 2})
	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 25, Type: "kinetic", Pen: 1}, sim.ZoneTorso, ca.entity.ID, false, false)
	s.mu.Unlock()
	r = a.cmdOK(t, 3, protocol.OpRevive, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	_ = json.Unmarshal(r.Data, &rv)
	if rv.Seconds != 2 || rv.Pct != 60 {
		t.Fatalf("medkit revive %+v", rv)
	}
	if why := channelEnd(t, a); why != "done" {
		t.Fatalf("medkit revive ended %q", why)
	}
	time.Sleep(100 * time.Millisecond)
	if v := vitalsOf(s, cb); v.Health != 60 {
		t.Fatalf("medkit revive: health %d, want 60", v.Health)
	}
	if n := sim.CountItem(ptr(ca.ident.Snapshot()), "consumable.medkit"); n != 1 {
		t.Fatalf("medkits left %d, want 1", n)
	}

	// Bleed out: down, then 2 ticks of bleed left.
	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 60, Type: "kinetic", Pen: 1}, sim.ZoneTorso, 0, false, false)
	cb.vitals.BleedTicks = 2
	s.mu.Unlock()
	time.Sleep(300 * time.Millisecond)
	if v := vitalsOf(s, cb); !v.Dead() || v.Downed() {
		t.Fatalf("bled out: dead %v downed %v", v.Dead(), v.Downed())
	}
}

// The medkit put down during the channel: nobody stands up.
func TestReviveNeedsItsItem(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	standAt(s, cb, beside(s, pos, f, 1.2), f, sim.Vec{})
	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 120, Type: "kinetic", Pen: 1}, sim.ZoneTorso, ca.entity.ID, false, false)
	s.mu.Unlock()
	give(ca, store.Stack{Item: "consumable.medkit", Qty: 1})
	a.cmdOK(t, 1, protocol.OpRevive, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	a.cmdOK(t, 2, protocol.OpDrop, `{"item":"consumable.medkit","qty":1}`)
	if why := channelEnd(t, a); why != "no_item" {
		t.Fatalf("revive without its medkit ended %q", why)
	}
	if v := vitalsOf(s, cb); !v.Downed() {
		t.Fatal("a medkit that was put down revived")
	}
	give(ca, store.Stack{Item: "consumable.medkit", Qty: 1})
	a.cmdOK(t, 3, protocol.OpRevive, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	if why := channelEnd(t, a); why != "done" {
		t.Fatalf("revive ended %q", why)
	}
	if v := vitalsOf(s, cb); v.Downed() {
		t.Fatal("the medkit did not revive")
	}
}

func ptr(p store.Player) *store.Player { return &p }

// bagNear is the bag.body structure within 3 m of pos (0 none).
func bagNear(s *Server, pos sim.Vec) (uint32, []store.Stack) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, e := range s.world.Ents {
		if st := structureOf(e); st != nil && st.Bag && sim.Vec(e.Pos).Sub(pos).Len() < 3 {
			return e.ID, append([]store.Stack{}, st.Stacks...)
		}
	}
	return 0, nil
}

// C234: an execute drops the bag; worn gear, the magazine and credits
// stay; anyone loots it whole; nothing goes in; empty, it is gone.
// C235: a death in a safe zone drops nothing.
func TestExecuteDropsBag(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	bpos := beside(s, pos, f, 1.2)
	standAt(s, cb, bpos, f, sim.Vec{})

	worn, _ := sim.NewInstance(s.reg, "weapon.pulse", "", "", sim.BaseQuality)
	spare, _ := sim.NewInstance(s.reg, "weapon.pulse", "Kade", "dune", 77)
	give(cb, worn, spare, store.Stack{Item: "ammo.cell", Qty: 90}, store.Stack{Item: "mat.ore.iron", Qty: 7})
	cb.ident.Mutate(func(p *store.Player) { p.Equipped = map[string]store.Stack{"primary": worn}; p.Credits = 444 })
	s.mu.Lock()
	cb.entity.Magazine = 17
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 100, Type: "kinetic", Pen: 1}, sim.ZoneTorso, ca.entity.ID, false, false)
	s.mu.Unlock()

	// Not from the spawn: an execute needs both in contested space.
	standAt(s, ca, ground(s, sim.SpawnState(s.terrain).Pos), f, sim.Vec{})
	if r := refusal(t, a.cmd(t, 1, protocol.OpExecute, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))); r != "out_of_range" && r != "safe_zone" {
		t.Fatalf("execute from afar: %s", r)
	}
	standAt(s, ca, pos, f, sim.Vec{})
	r := a.cmdOK(t, 2, protocol.OpExecute, fmt.Sprintf(`{"target":%d}`, cb.entity.ID))
	if !json.Valid(r.Data) {
		t.Fatal(string(r.Data))
	}
	if why := channelEnd(t, a); why != "done" {
		t.Fatalf("execute ended %q", why)
	}
	if v := vitalsOf(s, cb); !v.Dead() {
		t.Fatal("executed body is not dead")
	}
	var bag uint32
	var stacks []store.Stack
	for i := 0; i < 40 && bag == 0; i++ {
		time.Sleep(50 * time.Millisecond)
		bag, stacks = bagNear(s, bpos)
	}
	if bag == 0 || len(stacks) != 3 || stacks[0] != spare || stacks[1].Item != "ammo.cell" || stacks[1].Qty != 90 || stacks[2].Qty != 7 {
		t.Fatalf("bag %d %+v, want the spare rifle whole, ammo 90, ore 7", bag, stacks)
	}
	left := cb.ident.Snapshot()
	s.mu.Lock()
	mag := cb.entity.Magazine
	s.mu.Unlock()
	if len(left.Inventory) != 1 || left.Inventory[0].UID != worn.UID || left.Equipped["primary"].UID != worn.UID || left.Credits != 444 || mag != 17 {
		t.Fatalf("kept %+v worn %+v credits %d mag %d", left.Inventory, left.Equipped, left.Credits, mag)
	}

	// Anyone loots it: Kade (no party with Ana). Put is refused.
	look := aimLook(pos, ground(s, bpos))
	standAt(s, ca, pos, f, look)
	give(ca, store.Stack{Item: "mat.parts", Qty: 1})
	if why := refusal(t, a.cmd(t, 3, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":"mat.parts","qty":1}`, bag))); why != "wrong_station" {
		t.Fatalf("put into a bag: %s", why)
	}
	got := chestOf(t, a.cmdOK(t, 4, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"uid":%d}`, bag, spare.UID)))
	var have store.Stack
	for _, st := range got.Inventory {
		if st.UID == spare.UID {
			have = st
		}
	}
	if have != spare {
		t.Fatalf("looted %+v, want %+v whole", have, spare)
	}
	a.cmdOK(t, 5, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"ammo.cell","qty":90}`, bag))
	a.cmdOK(t, 6, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":7}`, bag))
	if id, _ := bagNear(s, bpos); id != 0 {
		t.Fatal("an emptied bag is still in the world")
	}
	_ = b

	// C235: Ana respawns; downed and given up inside the spawn: no bag.
	time.Sleep(time.Duration(sim.RespawnDelaySecs*1000+300) * time.Millisecond)
	spos := ground(s, sim.SpawnState(s.terrain).Pos.Add(f.Scale(6)))
	standAt(s, cb, spos, f, sim.Vec{})
	give(cb, store.Stack{Item: "mat.ore.iron", Qty: 5})
	s.mu.Lock()
	cb.vitals.InvulnTicks = 0
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 100, Type: "kinetic", Pen: 1}, sim.ZoneTorso, 0, false, false)
	s.mu.Unlock()
	b.cmdOK(t, 7, protocol.OpGiveUp, `{}`)
	time.Sleep(300 * time.Millisecond)
	if id, _ := bagNear(s, spos); id != 0 {
		t.Fatal("a bag dropped in the safe zone")
	}
	if n := sim.CountItem(ptr(cb.ident.Snapshot()), "mat.ore.iron"); n != 5 || !vitalsOf(s, cb).Dead() {
		t.Fatalf("safe death: ore %d dead %v, want 5 kept and dead", n, vitalsOf(s, cb).Dead())
	}
}

// bankAt finds the spawn's bank terminal and stands c in front of it.
func bankAt(t *testing.T, s *Server, c *client) uint32 {
	t.Helper()
	spawn := sim.SpawnState(s.terrain).Pos
	s.mu.Lock()
	var id uint32
	var at sim.Vec
	for _, e := range s.world.Ents {
		if s.isBank(e) && sim.Vec(e.Pos).Sub(spawn).Len() < 20 {
			id, at = e.ID, sim.Vec(e.Pos)
		}
	}
	s.mu.Unlock()
	if id == 0 {
		t.Fatal("no bank at the spawn")
	}
	up := terrain.Normalize(at)
	ref, _ := yawBasis(up)
	pos := ground(s, at.Add(ref.Scale(1.5)))
	f := terrain.Normalize(at.Sub(pos))
	standAt(s, c, pos, f, aimLook(pos, at))
	return id
}

// The bank opens from anywhere within 3 m, looking level at the terminal:
// no chest-height aim cone (playtest 2026-12-20: refused at 2 m).
func TestBankReachNotCone(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	bank := bankAt(t, s, ca)
	s.mu.Lock()
	at := sim.Vec(s.world.Ents[bank].Pos)
	s.mu.Unlock()
	ref, _ := yawBasis(terrain.Normalize(at))
	pos := ground(s, at.Add(ref.Scale(2.4)))
	f := terrain.Normalize(at.Sub(pos))
	standAt(s, ca, pos, f, sim.Vec{}) // look = facing, level: the 0.6 m aim point is ~22° below
	a.cmdOK(t, 1, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"","qty":0}`, bank))
	far := ground(s, at.Add(ref.Scale(4)))
	standAt(s, ca, far, terrain.Normalize(at.Sub(far)), aimLook(far, at))
	r := a.cmd(t, 2, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"","qty":0}`, bank))
	if r.Status == protocol.StatusOK {
		t.Fatal("the bank opened from 4 m")
	}
}

// C236: the bank keeps what is in it through a death and a restart; 60
// slots, past the bag's 20.
func TestBankSurvivesDeathAndRestart(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	bank := bankAt(t, s, ca)
	rifle, _ := sim.NewInstance(s.reg, "weapon.pulse", "Kade", "", 70)
	give(ca, rifle, store.Stack{Item: "mat.ore.iron", Qty: 9})
	a.cmdOK(t, 1, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"uid":%d}`, bank, rifle.UID))
	got := chestOf(t, a.cmdOK(t, 2, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":9}`, bank)))
	if len(got.Chest) != 2 || got.Chest[0] != rifle || len(got.Inventory) != 0 {
		t.Fatalf("bank %+v bag %+v", got.Chest, got.Inventory)
	}
	// 60 slots: 25 instances fit (the bag holds 20).
	for i := 0; i < 25; i++ {
		inst, _ := sim.NewInstance(s.reg, "melee.dagger", "", "", sim.BaseQuality)
		give(ca, inst)
		time.Sleep(110 * time.Millisecond) // the cmd bucket: 10 per second
		a.cmdOK(t, uint16(10+i), protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"uid":%d}`, bank, inst.UID))
	}
	// Die in contested space: the bag (empty) drops nothing, the bank stays.
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	s.mu.Lock()
	s.hurtPlayer(ca.entity.ID, sim.Strike{Damage: 200, Type: "kinetic", Pen: 1}, sim.ZoneTorso, 0, true, false)
	dead := ca.vitals.Dead()
	s.mu.Unlock()
	if !dead {
		t.Fatal("a headshot kill should be dead at once")
	}
	time.Sleep(time.Duration(sim.RespawnDelaySecs*1000+300) * time.Millisecond)
	bank = bankAt(t, s, ca)
	peek := chestOf(t, a.cmdOK(t, 40, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"","qty":0}`, bank)))
	if len(peek.Chest) != 27 || peek.Chest[0] != rifle {
		t.Fatalf("after death the bank has %d rows, want 27 with the rifle first", len(peek.Chest))
	}

	// Restart: a second server on the same store.
	s.CloseAll()
	s2, url2 := newStrictWorld(t, st, false)
	a2, ca2 := joinToken(t, s2, url2, kade)
	bank2 := bankAt(t, s2, ca2)
	peek = chestOf(t, a2.cmdOK(t, 1, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"","qty":0}`, bank2)))
	if len(peek.Chest) != 27 || peek.Chest[0] != rifle || peek.Chest[1].Item != "mat.ore.iron" || peek.Chest[1].Qty != 9 {
		t.Fatalf("after a restart the bank has %d rows (%+v)", len(peek.Chest), peek.Chest[:2])
	}
}

// NPC soft death: a humanoid goes down (no kill yet), bleeds 8 s, and the
// kill — XP, loot, credit — lands once, at death: by a finishing hit, or
// for whoever downed it when it bleeds out. A headshot kills at once.
func TestNPCDownedSingleKill(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)

	s.mu.Lock()
	var grunts []*npcAI
	for _, n := range s.npcAI {
		if n.arch.ID == "npc.grunt" {
			grunts = append(grunts, n)
		}
	}
	if len(grunts) < 3 {
		s.mu.Unlock()
		t.Fatalf("%d grunts", len(grunts))
	}
	g := grunts[0]
	xp0 := ca.xpPending["athletics"]
	k := s.hitEntLocked(ca, "athletics", g.ent.ID, sim.Vec(g.ent.Pos), sim.Strike{Damage: 500, Type: "kinetic", Pen: 6}, sim.ZoneTorso)
	downed := g.ent.Flags&protocol.FlagDowned != 0
	xp1 := ca.xpPending["athletics"]
	s.mu.Unlock()
	if k != nil || !downed || g.ent.Health != 0 {
		t.Fatalf("a killing swing on a grunt: kill %v downed %v health %d, want downed and no kill yet", k, downed, g.ent.Health)
	}
	// Finishing damage: the kill, once.
	s.mu.Lock()
	k = s.hitEntLocked(ca, "athletics", g.ent.ID, sim.Vec(g.ent.Pos), sim.Strike{Damage: 5, Type: "kinetic", Pen: 6}, sim.ZoneTorso)
	s.mu.Unlock()
	if k == nil || k.arch != "npc.grunt" || ca.xpPending["athletics"]-xp1 < s.reg.Awards.KillXP {
		t.Fatalf("finishing hit: kill %+v", k)
	}
	time.Sleep(150 * time.Millisecond)
	s.mu.Lock()
	dead := g.ent.Flags&protocol.FlagDead != 0
	k2 := s.hitEntLocked(ca, "athletics", g.ent.ID, sim.Vec(g.ent.Pos), sim.Strike{Damage: 5, Type: "kinetic", Pen: 6}, sim.ZoneTorso)
	s.mu.Unlock()
	if !dead || k2 != nil {
		t.Fatalf("after the finish: dead %v, a second kill %v", dead, k2)
	}

	// Bleed-out pays the downer, once.
	g2 := grunts[1]
	s.mu.Lock()
	k = s.hitEntLocked(ca, "athletics", g2.ent.ID, sim.Vec(g2.ent.Pos), sim.Strike{Damage: 500, Type: "kinetic", Pen: 6}, sim.ZoneTorso)
	if k != nil || g2.downTicks != ticksOf(sim.NPCBleedSecs) {
		s.mu.Unlock()
		t.Fatalf("down: kill %v bleed %d", k, g2.downTicks)
	}
	g2.downTicks = 2
	before := ca.xpPending["athletics"]
	s.mu.Unlock()
	time.Sleep(300 * time.Millisecond)
	s.mu.Lock()
	gain := ca.xpPending["athletics"] - before
	dead = g2.ent.Flags&protocol.FlagDead != 0
	s.mu.Unlock()
	if !dead || gain != s.reg.Awards.KillXP {
		t.Fatalf("bleed-out: dead %v kill xp %d, want %d once", dead, gain, s.reg.Awards.KillXP)
	}
	_ = xp0

	// A headshot kill is instant.
	g3 := grunts[2]
	s.mu.Lock()
	k = s.npcFell(ca, "marksmanship", g3.ent.ID, true, false, 0)
	g3.ent.Health = 0
	downed = g3.ent.Flags&protocol.FlagDowned != 0
	s.mu.Unlock()
	if k == nil || downed {
		t.Fatalf("headshot: kill %v downed %v", k, downed)
	}
}

// The aggressor flag: hurting a player sets it for 60 s; the guard's brain
// only ever targets an aggressor.
func TestAggressorGuard(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	s.mu.Lock()
	var guard *npcAI
	spawn := sim.SpawnState(s.terrain).Pos
	for _, n := range s.npcAI {
		if n.arch.Guard && sim.Vec(n.ent.Pos).Sub(spawn).Len() < 40 {
			guard = n
		}
	}
	s.mu.Unlock()
	if guard == nil {
		t.Fatal("no guard at the spawn")
	}
	gpos := sim.Vec(guard.ent.Pos)
	up := terrain.Normalize(gpos)
	ref, _ := yawBasis(up)
	near := ground(s, gpos.Add(ref.Scale(8)))
	standAt(s, ca, near, terrain.Normalize(gpos.Sub(near)), sim.Vec{})
	time.Sleep(500 * time.Millisecond)
	s.mu.Lock()
	target := guard.brain.TargetID
	s.mu.Unlock()
	if target != 0 {
		t.Fatalf("the guard targets %d with no aggressor around", target)
	}
	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 10, Type: "kinetic", Pen: 1}, sim.ZoneTorso, ca.entity.ID, false, false)
	until := ca.aggressorUntil - s.tickNo
	s.mu.Unlock()
	if until != uint32(aggressorSecs*sim.TickHz) {
		t.Fatalf("aggressor for %d ticks, want %d", until, int(aggressorSecs*sim.TickHz))
	}
	var hunted bool
	for i := 0; i < 20 && !hunted; i++ {
		time.Sleep(100 * time.Millisecond)
		s.mu.Lock()
		hunted = guard.brain.TargetID == ca.entity.ID
		s.mu.Unlock()
	}
	if !hunted {
		t.Fatal("the guard ignores an aggressor 8 m away")
	}
	// A guard's round hurts the aggressor, never a bystander in its line.
	s.mu.Lock()
	hpA, hpB := ca.vitals.Health, cb.vitals.Health
	hit := sim.Strike{Damage: 10, Type: "kinetic", Pen: 1}
	s.damagePlayer(cb.entity.ID, hit, sim.ZoneTorso, guard.ent.ID)
	s.damagePlayer(ca.entity.ID, hit, sim.ZoneTorso, guard.ent.ID)
	gotA, gotB := ca.vitals.Health, cb.vitals.Health
	ca.aggressorUntil = s.tickNo
	s.mu.Unlock()
	if gotB != hpB {
		t.Fatalf("a guard round hurt a bystander: %v -> %v", hpB, gotB)
	}
	if gotA >= hpA {
		t.Fatalf("a guard round did not hurt the aggressor: %v -> %v", hpA, gotA)
	}
}

// A dead player respawns at the safe zone nearest its body (by arc): a
// death 60 % of the way from the pad to the relay comes back at the relay,
// one 40 % of the way at the pad — on a free spot, clear of the relay's
// mast and of every solid. An empty pad still spawns on spawn_dir exactly.
func TestRespawnNearestSafeZone(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	s.mu.Lock()
	if got, want := s.clearSpawn(0).Pos, sim.SpawnState(s.terrain).Pos; got.Sub(want).Len() > 1e-9 {
		s.mu.Unlock()
		t.Fatalf("empty pad spawn moved: %v, want %v", got, want)
	}
	s.mu.Unlock()
	_, c := joinToken(t, s, url, kade)
	pad := terrain.Normalize(terrain.SpawnDir)
	relay := terrain.Normalize(terrain.Vec(s.reg.Zones["relay"].OriginDir))
	arc := func(p, o sim.Vec) float64 {
		return math.Acos(math.Max(-1, math.Min(1, terrain.Normalize(p).Dot(o)))) * s.reg.Planet.Radius
	}
	for _, tc := range []struct {
		name string
		frac float64
		want sim.Vec
	}{{"nearer the relay", 0.6, relay}, {"nearer the pad", 0.4, pad}} {
		at := ground(s, pad.Scale(1-tc.frac).Add(relay.Scale(tc.frac)))
		f := terrain.Normalize(terrain.Cross(terrain.Normalize(at), terrain.Vec{1, 0, 0}))
		standAt(s, c, at, f, sim.Vec{})
		s.mu.Lock()
		sim.Kill(&c.vitals)
		c.vitals.DeadTicks = 1 // respawn on the next tick
		s.mu.Unlock()
		var pos sim.Vec
		for i := 0; i < 40; i++ {
			time.Sleep(25 * time.Millisecond)
			s.mu.Lock()
			dead, p := c.vitals.Dead(), c.entity.State.Pos
			s.mu.Unlock()
			if !dead {
				pos = p
				break
			}
		}
		if pos == (sim.Vec{}) {
			t.Fatalf("%s: never respawned", tc.name)
		}
		if d := arc(pos, tc.want); d > 10 {
			t.Fatalf("%s: respawned %.1f m from the nearest safe origin (pad %.1f, relay %.1f)", tc.name, d, arc(pos, pad), arc(pos, relay))
		}
		s.mu.Lock()
		for _, col := range s.collidersFor(c.entity.ID) {
			if sim.ColliderWithin(pos.Add(terrain.Normalize(pos)), sim.BodyRadius, col) {
				s.mu.Unlock()
				t.Fatalf("%s: respawned inside a solid at %v", tc.name, pos)
			}
		}
		s.mu.Unlock()
	}
}

// A dead body does what a downed one may, and nothing else, until it respawns.
func TestDeadTouchesNothing(t *testing.T) {
	s := &Server{}
	c := &client{}
	for op := uint16(1); op < 0x40; op++ {
		c.vitals = sim.Vitals{}
		if _, refused := s.downedRefusal(c, protocol.Cmd{Opcode: op}); refused {
			t.Errorf("op %#x refused to the living", op)
		}
		for want, v := range map[string]sim.Vitals{"dead": {DeadTicks: 5}, "downed": {BleedTicks: 5}} {
			c.vitals = v
			res, refused := s.downedRefusal(c, protocol.Cmd{Opcode: op})
			if refused == downedAllowed[op] || refused && string(res.Data) != `{"reason":"`+want+`"}` {
				t.Errorf("op %#x, %s: refused %v %s", op, want, refused, res.Data)
			}
		}
	}
	for _, op := range []uint16{protocol.OpLoot, protocol.OpCraft, protocol.OpChestPut, protocol.OpMissionTurnin} {
		if downedAllowed[op] {
			t.Errorf("op %#x is allowed", op)
		}
	}
}

// A shot at a player behind a wall ends in the wall; with the wall gone the
// same shot lands.
func TestShotStopsAtAWall(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)
	_, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	to := beside(s, pos, f, 8)
	standAt(s, ca, pos, f, sim.Vec{})
	standAt(s, cb, to, f, sim.Vec{})
	give(ca, store.Stack{Item: "weapon.pulse", Qty: 1})
	ca.ident.Mutate(func(p *store.Player) { p.Equipped[slotPrimary] = store.Stack{Item: "weapon.pulse", Qty: 1} })
	time.Sleep(time.Second) // the history a shot goes back into

	s.mu.Lock()
	eye := ca.entity.State.Pos.Add(terrain.Normalize(ca.entity.State.Pos).Scale(eyeHeightMeters))
	chest := cb.entity.State.Pos.Add(terrain.Normalize(cb.entity.State.Pos).Scale(1.1))
	aim := terrain.Normalize(chest.Sub(eye))
	mid := eye.Add(aim.Scale(4))
	open := s.colliders
	s.colliders = append(slices.Clone(open), protocol.Collider{Kind: protocol.ColliderSphere,
		Center: [3]float32{float32(mid[0]), float32(mid[1]), float32(mid[2])}, Half: [3]float32{1}})
	s.mu.Unlock()
	shoot := func(seq uint16) int {
		s.fireLocked(ca, protocol.Fire{Seq: seq, Dir: [3]float32{float32(aim[0]), float32(aim[1]), float32(aim[2])}})
		s.mu.Lock()
		defer s.mu.Unlock()
		if ca.entity.FiringTick == 0 {
			t.Fatal("no shot was fired")
		}
		return cb.vitals.Health
	}
	if got := shoot(1); got != 100 {
		t.Fatalf("shot through the wall: health %d", got)
	}
	s.mu.Lock()
	s.colliders = open
	s.mu.Unlock()
	time.Sleep(300 * time.Millisecond)
	if got := shoot(2); got == 100 {
		t.Fatal("no hit without the wall")
	}
}
