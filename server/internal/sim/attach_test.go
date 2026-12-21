package sim

import (
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"slices"
	"sort"
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

// Phase 32 (GDD "Weapon customization", ROADMAP C243–C245).

func kit(t *testing.T, reg *defs.Registry, gun string, q int, atts ...string) (*store.Player, store.Stack) {
	t.Helper()
	p := &store.Player{Equipped: map[string]store.Stack{}}
	g, err := NewInstance(reg, gun, "", "", BaseQuality)
	if err != nil {
		t.Fatal(err)
	}
	p.Inventory = append(p.Inventory, g)
	for _, a := range atts {
		inst, err := NewInstance(reg, a, "", "", q)
		if err != nil {
			t.Fatal(err)
		}
		p.Inventory = append(p.Inventory, inst)
		g, err = FitAttachment(p, reg, g.UID, reg.Items[a].Attach.Slot, inst.UID)
		if err != nil {
			t.Fatalf("fit %s on %s: %v", a, gun, err)
		}
	}
	return p, g
}

// weaponFields is the effective table as a key → value map (its JSON).
func weaponFields(t *testing.T, w defs.Weapon) map[string]any {
	t.Helper()
	b, _ := json.Marshal(w)
	m := map[string]any{}
	_ = json.Unmarshal(b, &m)
	return m
}

// C243: each attachment changes exactly the stats it claims, and nothing
// else, on every gun it fits.
func TestAttachmentChangesOnlyWhatItClaims(t *testing.T) {
	reg := realReg(t)
	claims := map[string][]string{
		"spread_ads": {"spread_ads"}, "ads_time": {"ads_time"}, "spread_hip": {"spread_hip"},
		"bloom": {"spread_per_shot"}, "recoil_v": {"recoil_v"}, "recoil_h": {"recoil_h"},
		"sound": {"sound_radius"}, "reload": {"reload_time"}, "magazine": {"magazine"},
		"falloff": {"falloff_start", "falloff_end"}, "zoom": {"zoom"}, "no_flash": {"no_flash"}, "laser": {"laser"},
	}
	n := 0
	for id, it := range reg.Items {
		if it.Attach == nil {
			continue
		}
		for gid, g := range reg.Items {
			if g.Weapon == nil || !slices.Contains(it.Attach.Fits, g.Weapon.Family) {
				continue
			}
			_, bare := kit(t, reg, gid, 50)
			_, fitted := kit(t, reg, gid, 50, id)
			b, _ := FoldWeapon(reg, bare)
			f, _ := FoldWeapon(reg, fitted)
			want := map[string]bool{}
			for k := range it.Attach.Effects {
				for _, key := range claims[k] {
					want[key] = true
				}
			}
			bm, fm := weaponFields(t, b), weaponFields(t, f)
			keys := map[string]bool{}
			for k := range bm {
				keys[k] = true
			}
			for k := range fm {
				keys[k] = true
			}
			for k := range keys {
				changed := !reflect.DeepEqual(bm[k], fm[k])
				if changed != want[k] {
					t.Errorf("%s on %s: %s %v -> %v (claimed %v)", id, gid, k, bm[k], fm[k], want[k])
				}
			}
			n++
		}
	}
	if n < 28 { // 8 attachments × the families each fits
		t.Fatalf("only %d attachment × gun pairs checked", n)
	}
}

// Spot numbers on the rifle at quality 50 (the def exactly) — the GDD table.
func TestAttachmentNumbersOnTheRifle(t *testing.T) {
	reg := realReg(t)
	fold := func(atts ...string) defs.Weapon {
		_, g := kit(t, reg, "weapon.pulse", 50, atts...)
		w, _ := FoldWeapon(reg, g)
		return w
	}
	bare := fold()
	near := func(a, b float64) bool { return math.Abs(a-b) < 1e-9 }
	if w := fold("att.mag.ext"); w.Magazine != 45 || !near(w.ReloadTime, 2.5) {
		t.Errorf("ext mag: magazine %d reload %v, want 45 / 2.5", w.Magazine, w.ReloadTime)
	}
	if w := fold("att.mag.quick"); w.Magazine != 27 || !near(w.ReloadTime, 1.4) {
		t.Errorf("quick mag: magazine %d reload %v, want 27 / 1.4", w.Magazine, w.ReloadTime)
	}
	if w := fold("att.muzzle.suppressor"); !near(w.SoundRadius, bare.SoundRadius*0.25) || !w.NoFlash || !near(w.FalloffStart, 32) {
		t.Errorf("suppressor: sound %v flash %v falloff %v", w.SoundRadius, w.NoFlash, w.FalloffStart)
	}
	if w := fold("att.optic.scope4"); w.Zoom != 4 || !near(w.SpreadAds, bare.SpreadAds*0.6) {
		t.Errorf("scope: zoom %v ads %v", w.Zoom, w.SpreadAds)
	}
	all := fold("att.optic.reflex", "att.muzzle.comp", "att.under.grip", "att.mag.ext")
	if !near(all.RecoilV, bare.RecoilV*0.65*0.8) || !near(all.RecoilH, bare.RecoilH*1.3*0.8) {
		t.Errorf("comp + grip recoil: v %v h %v", all.RecoilV, all.RecoilH)
	}
	if bare.Damage != all.Damage || bare.FireInterval != all.FireInterval || bare.Pen != all.Pen {
		t.Errorf("attachments touched damage/fire interval/pen: %+v", all)
	}
}

// Quality scales a gain up and a cost down, monotone.
func TestAttachmentQualityScaling(t *testing.T) {
	reg := realReg(t)
	at := func(q int) defs.Weapon {
		_, g := kit(t, reg, "weapon.pulse", q, "att.mag.ext")
		w, _ := FoldWeapon(reg, g)
		return w
	}
	lo, mid, hi := at(1), at(50), at(100)
	if !(lo.Magazine <= mid.Magazine && mid.Magazine < hi.Magazine) {
		t.Errorf("magazine gain not rising with quality: %d %d %d", lo.Magazine, mid.Magazine, hi.Magazine)
	}
	if !(lo.ReloadTime > mid.ReloadTime && mid.ReloadTime > hi.ReloadTime) {
		t.Errorf("reload cost not falling with quality: %v %v %v", lo.ReloadTime, mid.ReloadTime, hi.ReloadTime)
	}
	if hi.Magazine != 47 { // 30 × (1 + 0.5 × 1.15) = 47.25
		t.Errorf("q100 ext mag = %d, want 47", hi.Magazine)
	}
	if got := EffectMult("zoom", 4, 100); got != 4 {
		t.Errorf("zoom scaled: %v", got)
	}
}

func refusalOf(err error) string {
	if re, ok := err.(RefusalError); ok {
		return re.Reason
	}
	if err == nil {
		return ""
	}
	return err.Error()
}

func TestFitStripRefusals(t *testing.T) {
	reg := realReg(t)
	add := func(p *store.Player, item string) store.Stack {
		st, err := NewInstance(reg, item, "", "", 50)
		if err != nil {
			t.Fatal(err)
		}
		p.Inventory = append(p.Inventory, st)
		return st
	}
	p := &store.Player{Equipped: map[string]store.Stack{}}
	pistol, rifle, dmr := add(p, "weapon.sidearm"), add(p, "weapon.pulse"), add(p, "weapon.dmr")
	grip, scope, reflex := add(p, "att.under.grip"), add(p, "att.optic.scope4"), add(p, "att.optic.reflex")
	sup1, sup2 := add(p, "att.muzzle.suppressor"), add(p, "att.muzzle.suppressor")
	cases := []struct {
		name         string
		weapon, att  int64
		slot, reason string
	}{
		{"pistol has no underbarrel", pistol.UID, grip.UID, "underbarrel", ReasonNoSlot},
		{"grip in the optic slot", rifle.UID, grip.UID, "optic", ReasonNoSlot},
		{"scope on a pistol", pistol.UID, scope.UID, "optic", ReasonWrongClass},
		{"reflex on the dmr", dmr.UID, reflex.UID, "optic", ReasonWrongClass},
		{"not carried", rifle.UID, 999999, "muzzle", ReasonNotYours},
		{"a gun as the attachment", rifle.UID, pistol.UID, "muzzle", ReasonNotYours},
		{"fits", rifle.UID, sup1.UID, "muzzle", ""},
		{"occupied", rifle.UID, sup2.UID, "muzzle", ReasonOccupied},
	}
	for _, c := range cases {
		before := slices.Clone(p.Inventory)
		_, err := FitAttachment(p, reg, c.weapon, c.slot, c.att)
		if got := refusalOf(err); got != c.reason {
			t.Errorf("%s: %q, want %q", c.name, got, c.reason)
		}
		if c.reason != "" && !reflect.DeepEqual(before, p.Inventory) {
			t.Errorf("%s: a refusal changed the bag", c.name)
		}
	}
	if _, ok := FindUID(p, sup1.UID); ok {
		t.Errorf("a fitted suppressor is still loose in the bag")
	}
	if _, err := StripAttachment(p, reg, rifle.UID, "optic"); refusalOf(err) != ReasonEmptySlot {
		t.Errorf("strip of an empty slot: %v", err)
	}
	// Full bag: the strip has nowhere to put the suppressor.
	for len(p.Inventory) < reg.InvSlots {
		add(p, "att.mag.quick")
	}
	before := slices.Clone(p.Inventory)
	if _, err := StripAttachment(p, reg, rifle.UID, "muzzle"); refusalOf(err) != ReasonBagFull {
		t.Errorf("strip into a full bag: %v", err)
	}
	if !reflect.DeepEqual(before, p.Inventory) {
		t.Errorf("a refused strip changed the bag")
	}
	p.Inventory = p.Inventory[:len(p.Inventory)-1]
	g, err := StripAttachment(p, reg, rifle.UID, "muzzle")
	if err != nil || len(g.Fitted()) != 0 {
		t.Fatalf("strip: %v %+v", err, g)
	}
	back, ok := FindUID(p, sup1.UID)
	if !ok || back.Slot != "" || back.Quality != sup1.Quality || back.Dur != sup1.Dur {
		t.Errorf("stripped suppressor came back as %+v, want %+v", back, sup1)
	}
}

// A worn gun's copy on the doll follows a fit; the gun weighs its mods.
func TestFitOnAWornGunAndWeight(t *testing.T) {
	reg := realReg(t)
	p, g := kit(t, reg, "weapon.pulse", 50)
	p.Equipped["primary"] = g
	att, _ := NewInstance(reg, "att.optic.scope4", "", "", 50)
	p.Inventory = append(p.Inventory, att)
	kgBefore := CarryOf(reg, p, 1).Kg
	g, err := FitAttachment(p, reg, g.UID, "optic", att.UID)
	if err != nil {
		t.Fatal(err)
	}
	if w, _ := WeaponWith(reg, p); w.Zoom != 4 {
		t.Errorf("worn gun does not see its fitted scope: %+v", w)
	}
	if kg := CarryOf(reg, p, 1).Kg; math.Abs(kg-kgBefore) > 1e-9 {
		t.Errorf("fitting moved weight: %v -> %v (the scope went from bag to gun)", kgBefore, kg)
	}
	if got := StackKg(reg, g); math.Abs(got-(3.5+0.5)) > 1e-9 {
		t.Errorf("rifle + scope weighs %v, want 4.0", got)
	}
}

// C245: each ammo type's damage and pen against armor classes 0–6, as the
// GDD table says (Resolve's own formula, torso, no resist).
func TestAmmoTypesAgainstArmorClasses(t *testing.T) {
	reg := realReg(t)
	want := map[string]struct {
		dmg int
		pen float64
	}{"ammo.cell": {25, 3}, "ammo.cell.ap": {20, 5}, "ammo.cell.hp": {31, 1}}
	got := map[string][]int{}
	for ammo, w := range want {
		p, g := kit(t, reg, "weapon.pulse", 50)
		g, _, err := SetAmmo(p, reg, g.UID, ammo)
		if err != nil {
			t.Fatal(err)
		}
		f, _ := FoldWeapon(reg, g)
		if f.Damage != w.dmg || f.Pen != w.pen || f.AmmoItem != ammo {
			t.Errorf("%s: damage %d pen %v ammo %s, want %d / %v", ammo, f.Damage, f.Pen, f.AmmoItem, w.dmg, w.pen)
		}
		for class := 0; class <= 6; class++ {
			var prot Protection
			if class > 0 {
				prot[ZoneTorso] = Guard{Class: float64(class)}
			}
			s := Resolve(Strike{Damage: f.Damage, Type: f.DamageType, Pen: f.Pen}, ZoneTorso, &prot)
			got[ammo] = append(got[ammo], s.Damage)
		}
	}
	// pen ≥ class: full; else × 0.6^(class − pen).
	table := map[string][]int{
		"ammo.cell":    {25, 25, 25, 25, 15, 9, 5},
		"ammo.cell.ap": {20, 20, 20, 20, 20, 20, 12},
		"ammo.cell.hp": {31, 31, 19, 11, 7, 4, 2},
	}
	for ammo, row := range table {
		if !reflect.DeepEqual(got[ammo], row) {
			t.Errorf("%s vs class 0-6 = %v, want %v", ammo, got[ammo], row)
		}
	}
	// Back to standard is the Phase 29 instance again.
	p, g := kit(t, reg, "weapon.pulse", 50)
	orig := g
	g, _, _ = SetAmmo(p, reg, g.UID, "ammo.cell.ap")
	g, was, _ := SetAmmo(p, reg, g.UID, "ammo.cell")
	if g != orig || was != "ammo.cell.ap" {
		t.Errorf("set back to standard: %+v (was %s), want %+v", g, was, orig)
	}
	if _, _, err := SetAmmo(p, reg, g.UID, "mat.scrap"); refusalOf(err) != ReasonWrongAmmo {
		t.Errorf("scrap as ammo: %v", err)
	}
}

// Death (Phase 31 rules): the worn kitted gun stays with its mods, a
// kitted gun in the bag drops whole, mods inside.
func TestDeathKeepsWornModsDropsBagMods(t *testing.T) {
	reg := realReg(t)
	p, worn := kit(t, reg, "weapon.pulse", 50, "att.optic.reflex", "att.mag.ext")
	q, spare := kit(t, reg, "weapon.smg", 70, "att.muzzle.suppressor")
	p.Inventory = append(p.Inventory, q.Inventory...)
	p.Equipped["primary"] = worn
	bag := StripBag(p)
	if len(p.Inventory) != 1 || !reflect.DeepEqual(p.Inventory[0], worn) {
		t.Errorf("kept %+v, want the worn kitted rifle", p.Inventory)
	}
	if len(bag) != 1 || !reflect.DeepEqual(bag[0], spare) || len(bag[0].Fitted()) != 1 {
		t.Errorf("dropped %+v, want the kitted smg", bag)
	}
}

// Instance JSON round trip: mods nest whole, ammo rides, and a bare
// weapon reads back equal to a minted one (mods [] → nil).
func TestModsJSONRoundTrip(t *testing.T) {
	reg := realReg(t)
	_, g := kit(t, reg, "weapon.pulse", 80, "att.optic.scope4", "att.under.laser")
	g.Ammo = "ammo.cell.hp"
	raw, err := store.EncodeStacks([]store.Stack{g})
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(raw), `"slot":"optic"`) || !strings.Contains(string(raw), `"ammo":"ammo.cell.hp"`) {
		t.Errorf("encoded: %s", raw)
	}
	back, err := store.DecodeStacks(raw)
	if err != nil || !reflect.DeepEqual(back[0], g) {
		t.Errorf("round trip: %+v, want %+v (%v)", back, g, err)
	}
	_, bare := kit(t, reg, "weapon.pulse", 50)
	raw, _ = store.EncodeStacks([]store.Stack{bare})
	if !strings.Contains(string(raw), `"mods":[]`) {
		t.Errorf("bare instance lost mods []: %s", raw)
	}
	back, _ = store.DecodeStacks(raw)
	if back[0] != bare {
		t.Errorf("bare round trip: %+v != %+v", back[0], bare)
	}
}

// One fold: no production file outside the fold itself reads a weapon
// def's numbers (an `.Weapon` off an item def). The allowed readers are the
// fold (attach.go, mod.go), the defs package, and the NPC strike's type/pen
// (NPCs carry no instance).
func TestNoWeaponReaderBypassesFold(t *testing.T) {
	allowed := map[string]bool{
		"sim/attach.go":    true, // FoldWeapon, FitAttachment/StripAttachment/SetAmmo (slots, family, ammo_item)
		"sim/mod.go":       true,
		"server/gear.go":   true, // npcStrike: an archetype's primary, no instance
		"server/attach.go": true, // switchMagazine: the def's standard round
	}
	re := regexp.MustCompile(`[\w\]\)]\.Weapon\b`)
	var bad []string
	for _, dir := range []string{"../sim", "../server", "../ai"} {
		files, _ := filepath.Glob(filepath.Join(dir, "*.go"))
		for _, f := range files {
			if strings.HasSuffix(f, "_test.go") {
				continue
			}
			rel := filepath.Base(filepath.Dir(f)) + "/" + filepath.Base(f)
			b, err := os.ReadFile(f)
			if err != nil {
				t.Fatal(err)
			}
			for i, line := range strings.Split(string(b), "\n") {
				code := line
				if c := strings.Index(code, "//"); c >= 0 {
					code = code[:c]
				}
				code = strings.ReplaceAll(code, "defs.Weapon", "")
				if re.MatchString(code) && !allowed[rel] {
					bad = append(bad, rel+":"+itoa(i+1)+": "+strings.TrimSpace(line))
				}
			}
		}
	}
	sort.Strings(bad)
	if len(bad) > 0 {
		t.Errorf("weapon numbers read around the fold (route through sim.FoldWeapon / WeaponWith):\n%s", strings.Join(bad, "\n"))
	}
}

func itoa(n int) string { b, _ := json.Marshal(n); return string(b) }
