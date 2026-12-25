package server

import (
	"encoding/json"
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Phase 32 ops 0x0022 mod and 0x0023 ammo through handleCmd, on the
// shipped registry.
func gunsmithWorld(t *testing.T) (cmdWorld, store.Stack, store.Stack, *uint32) {
	t.Helper()
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	gun, _ := sim.NewInstance(reg, "weapon.pulse", "", "", 50)
	att, _ := sim.NewInstance(reg, "att.mag.ext", "", "", 50)
	p := &store.Player{Inventory: []store.Stack{gun, att, {Item: "ammo.cell", Qty: 100}, {Item: "ammo.cell.ap", Qty: 5}},
		Equipped: map[string]store.Stack{"primary": gun}}
	tick := uint32(1000)
	w := cmdWorld{Player: p, Reg: reg, Ent: &entity{EquippedWeapon: fmt.Sprintf("weapon.pulse#%d", gun.UID), Magazine: 12, Paid: 12, PaidItem: "ammo.cell"},
		Tick: func() uint32 { return tick }}
	return w, gun, att, &tick
}

func gsCmd(t *testing.T, w cmdWorld, op uint16, body string) (protocol.CmdResult, map[string]json.RawMessage) {
	t.Helper()
	res := handleCmd(newCmdRate(time.Now()), time.Now(), protocol.Cmd{Seq: 1, Opcode: op, Data: []byte(body)}, w)
	out := map[string]json.RawMessage{}
	_ = json.Unmarshal(res.Data, &out)
	return res, out
}

func TestModOpFitStripAndStats(t *testing.T) {
	w, gun, att, _ := gunsmithWorld(t)
	res, out := gsCmd(t, w, protocol.OpMod, fmt.Sprintf(`{"weapon":%d,"slot":"magazine","attach":%d}`, gun.UID, att.UID))
	if res.Status != protocol.StatusOK {
		t.Fatalf("fit: %d %s", res.Status, res.Data)
	}
	var stats defs.Weapon
	_ = json.Unmarshal(out["stats"], &stats)
	if stats.Magazine != 45 || stats.ReloadTime != 2.5 {
		t.Errorf("stats after ext mag: %+v", stats)
	}
	if got := w.Player.Equipped["primary"].Fitted(); len(got) != 1 || got[0].UID != att.UID {
		t.Errorf("worn copy %+v", got)
	}
	if look := lookOf(w.Player.Equipped["primary"]); look != "weapon.pulse\x01att.mag.ext" {
		t.Errorf("equipped look %q", look)
	}
	for body, want := range map[string]string{
		fmt.Sprintf(`{"weapon":%d,"slot":"magazine","attach":%d}`, gun.UID, att.UID): sim.ReasonNotYours, // no longer loose
		fmt.Sprintf(`{"weapon":%d,"slot":"optic","strip":true}`, gun.UID):            sim.ReasonEmptySlot,
	} {
		if res, out := gsCmd(t, w, protocol.OpMod, body); res.Status != protocol.StatusRefused || string(out["reason"]) != `"`+want+`"` {
			t.Errorf("%s: %d %s, want %s", body, res.Status, res.Data, want)
		}
	}
	for _, body := range []string{`{}`, fmt.Sprintf(`{"weapon":%d,"slot":"magazine"}`, gun.UID),
		fmt.Sprintf(`{"weapon":%d,"slot":"magazine","attach":%d,"strip":true}`, gun.UID, att.UID)} {
		if res, _ := gsCmd(t, w, protocol.OpMod, body); res.Status != protocol.StatusMalformed {
			t.Errorf("%s: status %d, want malformed", body, res.Status)
		}
	}
	busy := w
	busy.Busy = func() bool { return true }
	if res, out := gsCmd(t, busy, protocol.OpMod, fmt.Sprintf(`{"weapon":%d,"slot":"magazine","strip":true}`, gun.UID)); string(out["reason"]) != `"busy"` {
		t.Errorf("mid-channel: %d %s", res.Status, res.Data)
	}
	res, _ = gsCmd(t, w, protocol.OpMod, fmt.Sprintf(`{"weapon":%d,"slot":"magazine","strip":true}`, gun.UID))
	if res.Status != protocol.StatusOK || len(w.Player.Equipped["primary"].Fitted()) != 0 {
		t.Fatalf("strip: %d %s", res.Status, res.Data)
	}
	if _, ok := sim.FindUID(w.Player, att.UID); !ok {
		t.Errorf("stripped mag not back in the bag")
	}
}

// Switching ammo unloads the magazine into the bag; the reload loads the
// chosen type, reports the effective reload_time and holds fire for it;
// none of the type left refuses no_ammo rather than loading another.
func TestAmmoOpAndReloadChannel(t *testing.T) {
	w, gun, _, tick := gunsmithWorld(t)
	res, out := gsCmd(t, w, protocol.OpAmmo, fmt.Sprintf(`{"weapon":%d,"type":"ammo.cell.ap"}`, gun.UID))
	if res.Status != protocol.StatusOK {
		t.Fatalf("ammo: %d %s", res.Status, res.Data)
	}
	var stats defs.Weapon
	_ = json.Unmarshal(out["stats"], &stats)
	if stats.AmmoItem != "ammo.cell.ap" || stats.Pen != 5 || stats.Damage != 20 {
		t.Errorf("stats %+v", stats)
	}
	if w.Ent.Magazine != 0 || sim.CountItem(w.Player, "ammo.cell") != 112 {
		t.Errorf("magazine %d, cells %d: want 0 and 100+12 back", w.Ent.Magazine, sim.CountItem(w.Player, "ammo.cell"))
	}
	res, out = gsCmd(t, w, protocol.OpReload, `{}`)
	if res.Status != protocol.StatusOK || string(out["ammo"]) != `"ammo.cell.ap"` || string(out["reload_time"]) != "2" || w.Ent.Magazine != 5 {
		t.Fatalf("reload: %d %s (mag %d)", res.Status, res.Data, w.Ent.Magazine)
	}
	if w.Ent.ReloadUntil != *tick+40 {
		t.Errorf("reload ends at %d, want %d", w.Ent.ReloadUntil, *tick+40)
	}
	w.Ent.Magazine = 0
	if res, out := gsCmd(t, w, protocol.OpReload, `{}`); string(out["reason"]) != `"no_ammo"` {
		t.Errorf("no AP left: %d %s (cells %d stay in the bag)", res.Status, res.Data, sim.CountItem(w.Player, "ammo.cell"))
	}
	if res, out := gsCmd(t, w, protocol.OpAmmo, fmt.Sprintf(`{"weapon":%d,"type":"mat.scrap"}`, gun.UID)); string(out["reason"]) != `"wrong_ammo"` {
		t.Errorf("scrap: %d %s", res.Status, res.Data)
	}
}

// The rounds a gun has when it is taken in hand never come into the bag, and
// those of one gun are not another's: no order of ops makes rounds.
func TestUnloadMakesNoRounds(t *testing.T) {
	w, gun, _, _ := gunsmithWorld(t)
	count := func(item string) int { return sim.CountItem(w.Player, item) }
	ammo := func(kind string) {
		t.Helper()
		if res, _ := gsCmd(t, w, protocol.OpAmmo, fmt.Sprintf(`{"weapon":%d,"type":%q}`, gun.UID, kind)); res.Status != protocol.StatusOK {
			t.Fatalf("ammo %s: %d %s", kind, res.Status, res.Data)
		}
	}
	w.Ent.Magazine, w.Ent.Paid = 30, 0 // as fireLocked leaves a gun it finds new in the hand
	ammo("ammo.cell.ap")
	if n := count("ammo.cell"); n != 100 || w.Ent.Magazine != 0 {
		t.Fatalf("a gun taken in hand gave %d rounds", n-100)
	}
	ammo("ammo.cell")
	w.Ent.Magazine, w.Ent.Paid = 20, 0
	gsCmd(t, w, protocol.OpReload, `{}`) // 10 of them
	ammo("ammo.cell.ap")
	if n := count("ammo.cell"); n != 100 {
		t.Fatalf("%d cells after a reload and an unload, want the 100 there were", n)
	}
	gsCmd(t, w, protocol.OpReload, `{}`) // the 5 AP
	w.Ent.PaidItem = "ammo.dart"         // as if another gun had loaded them
	ammo("ammo.cell")
	if n := count("ammo.cell.ap"); n != 0 {
		t.Fatalf("another gun's rounds came back as %d AP", n)
	}
}

// A shot within an NPC's hearing widens its aggro radius to the shooter
// for heardSeconds; a suppressed one (a quarter the radius) from the same
// spot is not heard; a passive animal never turns.
func TestNPCHearsShots(t *testing.T) {
	mk := func(aggro float64, x float64) *npcAI {
		return &npcAI{ent: &sim.Ent{Pos: [3]float64{x, 150, 0}, Health: 100}, arch: defs.NPC{AggroRadius: aggro}}
	}
	grunt, deer := mk(12, 30), mk(0, 30)
	s := &Server{npcAI: []*npcAI{grunt, deer}}
	shooter := [3]float64{0, 150, 0}
	s.hearShotLocked(shooter, 45*0.25, 100) // suppressed rifle: 11.25 m
	if grunt.aggroRadius(101) != 12 {
		t.Errorf("suppressed shot at 30 m heard: radius %v", grunt.aggroRadius(101))
	}
	s.hearShotLocked(shooter, 45, 100)
	if r := grunt.aggroRadius(101); r != 32 {
		t.Errorf("heard radius %v, want 30 + 2", r)
	}
	if r := grunt.aggroRadius(100 + 100); r != 12 {
		t.Errorf("still listening after 5 s: %v", r)
	}
	if deer.aggroRadius(101) != 0 {
		t.Errorf("a passive animal turned on a noise")
	}
}
