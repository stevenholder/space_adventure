// Armor that matters (Phase 30, docs/GDD.md "Armor and damage"): damage
// types, body zones, armor class against penetration, resist per type,
// durability wear and repair, and the weight a body carries. One code path
// for players and NPCs: a body's Protection is built from what it wears (or
// a creature's natural armor) and every hit goes through Resolve.
package sim

import (
	"math"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Zone is a body zone a hit lands in.
type Zone uint8

const (
	ZoneNone   Zone = iota // not resolved (a legacy hit): no armor applies
	ZoneHead               // the top HeadZone of the hitbox, as headshots
	ZoneTorso              // the middle band, near the body axis; melee lands here
	ZoneArms               // the middle band, out at the silhouette's edge
	ZoneLegs               // below LegsTop of the height
	ZoneSpread             // a blast: shared over all four (SpreadShare)
)

var zoneNames = [...]string{"", "head", "torso", "arms", "legs", "spread"}

func (z Zone) String() string {
	if int(z) < len(zoneNames) {
		return zoneNames[z]
	}
	return ""
}

// BodyZones are the four zones armor covers, in paper-doll order.
var BodyZones = []Zone{ZoneHead, ZoneTorso, ZoneArms, ZoneLegs}

// ZoneByName is the zone a data name means; ZoneNone for anything else.
func ZoneByName(s string) Zone {
	for i, n := range zoneNames[1:5] {
		if n == s {
			return Zone(i + 1)
		}
	}
	return ZoneNone
}

// SlotZones is which zones a worn slot covers when its def names none
// (ROADMAP Phase 30): head → head; chest → torso + arms; hands → arms;
// legs, feet → legs.
var SlotZones = map[string][]Zone{
	"head":  {ZoneHead},
	"chest": {ZoneTorso, ZoneArms},
	"hands": {ZoneArms},
	"legs":  {ZoneLegs},
	"feet":  {ZoneLegs},
}

// SpreadShare is how a blast's damage divides over the zones before each
// part meets that zone's armor: roughly each zone's share of the body.
var SpreadShare = map[Zone]float64{ZoneHead: 0.10, ZoneTorso: 0.45, ZoneArms: 0.20, ZoneLegs: 0.25}

const (
	// LegsTop is the fraction of the hitbox height below which a hit is
	// in the legs (0.81 m on a 1.8 m body: the hips).
	LegsTop = 0.45
	// ArmsLateral is the fraction of the hitbox radius beyond which a hit
	// in the middle band is an arm: the shot's closest approach to the
	// body's axis. ponytail: from the shooter's line, not the victim's
	// facing (the history keeps no facing) — the silhouette's edges are
	// the arms whichever way the body is turned.
	ArmsLateral = 0.6
)

// ZoneOf resolves the zone of a hit at point on a capsule of height and
// radius standing on feet along up (the victim's own frame), struck along
// dir. dir zero (a swing, a burst) never reads as an arm.
func ZoneOf(point, feet, up Vec, height, radius float64, dir Vec) Zone {
	h := point.Sub(feet).Dot(up)
	switch {
	case h >= height-HeadZone:
		return ZoneHead
	case h < LegsTop*height:
		return ZoneLegs
	}
	n := terrain.Cross(dir, up)
	if l := n.Len(); l > 1e-9 && math.Abs(point.Sub(feet).Dot(n.Scale(1/l))) > ArmsLateral*radius {
		return ZoneArms
	}
	return ZoneTorso
}

// Guard is one zone's protection: the best piece covering it, as that
// instance has it (quality and durability applied). UID 0 is natural or NPC
// armor, which never wears.
type Guard struct {
	Class  float64
	Resist map[string]float64
	UID    int64
	Item   string
	Slot   string
}

// Armored reports whether the guard does anything at all.
func (g Guard) Armored() bool { return g.Class > 0 || len(g.Resist) > 0 }

// Protection is a body's guard per zone, indexed by Zone (ZoneNone and
// ZoneSpread unused).
type Protection [ZoneLegs + 1]Guard

// MaxResist caps any resist after quality: no armor is immunity.
const MaxResist = 0.8

// WearFactor is how much of its class and resist a piece keeps at dur of
// durMax: all of it down to half durability, then linearly down to half at
// 0 (ROADMAP Phase 30). A piece with no durability recorded keeps all.
func WearFactor(dur, durMax int) float64 {
	if durMax <= 0 {
		return 1
	}
	f := float64(max(dur, 0)) / float64(durMax)
	if f >= 0.5 {
		return 1
	}
	return 0.5 + f
}

// PieceGuard is armor def a as instance st has it.
func PieceGuard(a defs.Armor, st store.Stack) Guard {
	k := QualityMult(st.Quality)
	if st.UID != 0 {
		k *= WearFactor(st.Dur, st.DurMax)
	}
	g := Guard{Class: a.Class * k, UID: st.UID, Item: st.Item}
	if len(a.Resist) > 0 {
		g.Resist = make(map[string]float64, len(a.Resist))
		for t, r := range a.Resist {
			g.Resist[t] = math.Min(MaxResist, r*k)
		}
	}
	return g
}

// better reports whether g protects more than h: higher class, then more
// total resist.
func better(g, h Guard) bool {
	if g.Class != h.Class {
		return g.Class > h.Class
	}
	var sg, sh float64
	for _, r := range g.Resist {
		sg += r
	}
	for _, r := range h.Resist {
		sh += r
	}
	return sg > sh
}

// zonesOf is the zones armor def it covers worn in slot.
func zonesOf(it defs.Item, slot string) []Zone {
	if len(it.Armor.Zones) == 0 {
		return SlotZones[slot]
	}
	out := make([]Zone, 0, len(it.Armor.Zones))
	for _, z := range it.Armor.Zones {
		out = append(out, ZoneByName(z))
	}
	return out
}

// ProtectionOf is the protection of a body wearing equipped: per zone, the
// best piece covering it.
func ProtectionOf(reg *defs.Registry, equipped map[string]store.Stack) Protection {
	var p Protection
	if reg == nil {
		return p
	}
	for slot, st := range equipped {
		it, ok := reg.Items[st.Item]
		if !ok || it.Armor == nil {
			continue
		}
		g := PieceGuard(*it.Armor, st)
		g.Slot = slot
		for _, z := range zonesOf(it, slot) {
			if z >= ZoneHead && z <= ZoneLegs && better(g, p[z]) {
				p[z] = g
			}
		}
	}
	return p
}

// NPCProtection is an archetype's protection: its worn armor at vendor
// quality and full durability (ponytail: NPC armor never wears — it dies
// with the NPC), and its family's natural armor on every zone it beats.
func NPCProtection(reg *defs.Registry, n defs.NPC) Protection {
	eq := make(map[string]store.Stack, len(n.Worn))
	for slot, item := range n.Worn {
		eq[slot] = store.Stack{Item: item, Qty: 1}
	}
	p := ProtectionOf(reg, eq)
	if nat := n.Natural; nat != nil {
		g := Guard{Class: nat.Class, Resist: nat.Resist}
		for _, z := range BodyZones {
			if better(g, p[z]) {
				p[z] = g
			}
		}
	}
	return p
}

// Strike is what a hit brings to armor: damage after range falloff and the
// headshot multiplier, its type and its penetration.
type Strike struct {
	Damage int
	Type   string
	Pen    float64
}

// Wear is durability one hit costs one worn instance.
type Wear struct {
	UID    int64
	Slot   string
	Amount int
}

// Struck is a strike after armor.
type Struck struct {
	Damage  int
	Zone    Zone
	Armored bool // a guard met it (worn or natural)
	Stopped bool // pen < class: armor stopped it (for a blast, the torso part)
	Wear    []Wear
}

// PenFactor is the armor formula for one zone (ROADMAP Phase 30): pen ≥
// class penetrates and resist counts a quarter; pen < class is stopped,
// resist counts in full and every class over pen takes another 40 % off.
func PenFactor(pen float64, typ string, g Guard) (mult float64, stopped bool) {
	r := g.Resist[typ]
	if pen >= g.Class {
		return 1 - r*0.25, false
	}
	return (1 - r) * math.Pow(0.6, g.Class-pen), true
}

// ArmorWearPer is the fraction of the damage a piece absorbs that comes off
// its durability; at least 1 per hit it takes.
const ArmorWearPer = 0.1

// Resolve puts strike s through protection p at zone z. Damage is rounded
// and never below 1 for a strike that did any. ZoneNone applies no armor.
func Resolve(s Strike, z Zone, p *Protection) Struck {
	out := Struck{Damage: s.Damage, Zone: z}
	if s.Damage <= 0 || p == nil || z == ZoneNone {
		return out
	}
	parts := map[Zone]float64{z: 1}
	if z == ZoneSpread {
		parts = SpreadShare
	}
	var total float64
	// Iterate BodyZones, never the map: wear order must be deterministic.
	for _, bz := range BodyZones {
		share, ok := parts[bz]
		if !ok {
			continue
		}
		in := float64(s.Damage) * share
		g := p[bz]
		if !g.Armored() {
			total += in
			continue
		}
		out.Armored = true
		mult, stopped := PenFactor(s.Pen, s.Type, g)
		if bz == z || bz == ZoneTorso {
			out.Stopped = stopped
		}
		landed := in * mult
		total += landed
		if g.UID != 0 {
			out.Wear = append(out.Wear, Wear{UID: g.UID, Slot: g.Slot,
				Amount: max(1, int(math.Round((in-landed)*ArmorWearPer)))})
		}
	}
	out.Damage = max(1, int(math.Round(total)))
	return out
}

// HitFlags is the `hit` event's flags byte for a strike (PROTOCOL.md
// "event payloads"): headshot, armored, stopped, and the zone in bits 4-6.
func HitFlags(head bool, s Struck) uint8 {
	f := uint8(s.Zone) << protocol.HitZoneShift & protocol.HitZoneMask
	if head {
		f |= protocol.HitFlagHeadshot
	}
	if s.Armored {
		f |= protocol.HitFlagArmored
	}
	if s.Armored && s.Stopped {
		f |= protocol.HitFlagStopped
	}
	return f
}

// DisplayClass is a protection's one-number summary for the UI: the mean
// class over the four zones. Nothing reads it for damage.
func DisplayClass(p Protection) float64 {
	var s float64
	for _, z := range BodyZones {
		s += p[z].Class
	}
	return s / float64(len(BodyZones))
}

// --- weapons -------------------------------------------------------------

const (
	// ShotsPerWear and SwingsPerWear are how many shots / swings take one
	// point of a weapon's durability.
	ShotsPerWear  = 50
	SwingsPerWear = 10
	// WeaponWornAt is the durability fraction below which spread and recoil
	// grow, linearly up to WeaponWornMax × at 0.
	WeaponWornAt  = 0.25
	WeaponWornMax = 1.5
	// DeathWear is the fraction of max durability every equipped instance
	// loses on death.
	DeathWear = 0.10
)

// WeaponWearMult is the spread and recoil multiplier of a weapon instance
// at dur of durMax: 1 down to WeaponWornAt, then up to WeaponWornMax at 0.
func WeaponWearMult(dur, durMax int) float64 {
	if durMax <= 0 {
		return 1
	}
	f := float64(max(dur, 0)) / float64(durMax)
	if f >= WeaponWornAt {
		return 1
	}
	return 1 + (WeaponWornMax-1)*(WeaponWornAt-f)/WeaponWornAt
}

// WearUID takes amount off instance uid's durability, in the bag and on the
// doll, floored at 0. False when p carries no such instance.
func WearUID(p *store.Player, uid int64, amount int) bool {
	i := indexUID(p.Inventory, uid)
	if i < 0 || amount <= 0 {
		return false
	}
	p.Inventory[i].Dur = max(0, p.Inventory[i].Dur-amount)
	PruneEquipped(p) // refreshes the worn copy from the bag
	return true
}

// Use is shots or swings owed to a weapon instance's wear (UseUID): N uses
// at Per uses a durability point.
type Use struct {
	UID    int64
	N, Per int
}

// UseUID adds n uses to instance uid's Uses and pays one durability point
// for every per of them, keeping the remainder on the instance (loop
// defaults, 2026-12-20: the count lives on the gun, not the connection).
// False when p carries no such instance.
func UseUID(p *store.Player, uid int64, n, per int) bool {
	i := indexUID(p.Inventory, uid)
	if i < 0 || n <= 0 || per <= 0 {
		return false
	}
	u := p.Inventory[i].Uses + n
	p.Inventory[i].Uses = u % per
	p.Inventory[i].Dur = max(0, p.Inventory[i].Dur-u/per)
	PruneEquipped(p) // refreshes the worn copy from the bag
	return true
}

// DeathWearAll is the death hit on equipped gear: each worn instance loses
// DeathWear of its max (at least 1).
func DeathWearAll(p *store.Player) {
	for _, st := range p.Equipped {
		if st.UID != 0 {
			WearUID(p, st.UID, max(1, int(math.Ceil(float64(st.DurMax)*DeathWear))))
		}
	}
}

// --- repair --------------------------------------------------------------

// RepairMaxLoss is how much of its max durability a repair costs an item.
const RepairMaxLoss = 0.03

// RepairCost is what repairing st costs: the def's repair material, scaled
// by the wear (rounded up, at least 1). Zero qty when nothing to repair.
func RepairCost(def defs.Item, st store.Stack) defs.ItemQty {
	mat := RepairMaterial(def, st)
	if mat == nil || st.UID == 0 || st.DurMax <= 0 || st.Dur >= st.DurMax {
		return defs.ItemQty{}
	}
	worn := float64(st.DurMax-st.Dur) / float64(st.DurMax)
	return defs.ItemQty{Item: mat.Item, Qty: max(1, int(math.Ceil(float64(mat.Qty)*worn)))}
}

// BasicRepairMaxQuality is the top of the Standard band: an instance at or
// under it repairs with the starter's patch (loop polish 2).
const BasicRepairMaxQuality = 40

// RepairMaterial is what repairing st costs at full wear: the starter's
// patch (scrap) for vendor starter gear and Crude/Standard instances, the
// def's own repair material otherwise. Nil when it cannot be repaired.
func RepairMaterial(def defs.Item, st store.Stack) *defs.ItemQty {
	if def.Repair == nil {
		return nil
	}
	if def.RepairBasic != nil && (def.Vendor || (st.Quality > 0 && st.Quality <= BasicRepairMaxQuality)) {
		return def.RepairBasic
	}
	return def.Repair
}

// Reasons a repair refuses.
const (
	ReasonNotRepairable = "not_repairable"
	ReasonFull          = "full"
)

// Repair repairs instance uid in p's bag: it pays RepairCost, lowers
// dur_max by RepairMaxLoss (at least 1) and restores dur to the new max.
// All or nothing.
func Repair(p *store.Player, uid int64, reg *defs.Registry) (store.Stack, defs.ItemQty, error) {
	i := indexUID(p.Inventory, uid)
	if i < 0 {
		return store.Stack{}, defs.ItemQty{}, refuse(ReasonNotOwned)
	}
	st := p.Inventory[i]
	def := reg.Items[st.Item]
	if def.Repair == nil {
		return st, defs.ItemQty{}, refuse(ReasonNotRepairable)
	}
	cost := RepairCost(def, st)
	if cost.Qty == 0 {
		return st, cost, refuse(ReasonFull)
	}
	if CountItem(p, cost.Item) < cost.Qty {
		return st, cost, refuse("missing_inputs")
	}
	if err := TakeItem(p, cost.Item, cost.Qty); err != nil {
		return st, cost, err
	}
	i = indexUID(p.Inventory, uid) // TakeItem may have closed a gap
	st = p.Inventory[i]
	loss := RepairMaxLoss
	if sk := reg.Specialty("weapon", st.Item); sk != nil {
		loss = float64(sk.Specialization.At(skills.LevelForXP(p.Skills.XP[sk.ID])).Percent) / 100
	}
	st.DurMax = max(1, st.DurMax-max(1, int(math.Round(float64(st.DurMax)*loss))))
	st.Dur = st.DurMax
	p.Inventory[i] = st
	PruneEquipped(p)
	return st, cost, nil
}

// --- weight --------------------------------------------------------------

const (
	// CarryBase is everyone's capacity; CarryPerAthletics adds per level.
	CarryBase         = 40.0
	CarryPerAthletics = 0.3
	// OverloadAt is the multiple of capacity past which a body cannot move.
	OverloadAt = 1.5
)

// Load states (Input.Load, the `gear` event's "load").
const (
	LoadFree   uint8 = 0
	LoadOver   uint8 = 1 // over capacity: no sprint, speed × OverMult
	LoadPinned uint8 = 2 // over OverloadAt × capacity: no movement
	// LoadDowned (Phase 31) is not a weight state: the server feeds it to
	// the step while the body is downed (crawl at CrawlSpeed, no sprint,
	// jump or aim), and the client predicts it from its own downed flag.
	LoadDowned uint8 = 3
	// LoadDrag: it drags somebody (DragSpeed, no sprint, jump, aim or move).
	// LoadHeld: it is dragged, and Input.Tow is its velocity; only the server
	// steps one (docs/MOVES.md "Incapacitated, grab and drag").
	LoadDrag uint8 = 4
	LoadHeld uint8 = 5
)

// SprintPenalty is the sprint-speed cut of the heaviest worn weight class.
var SprintPenalty = map[string]float64{"light": 0, "medium": 0.05, "heavy": 0.12}

// Carry is a body's weight state.
type Carry struct {
	Kg       float64
	Capacity float64
	Load     uint8
	// ArmorSprint is the sprint multiplier the heaviest worn weight class
	// leaves (1, 0.95, 0.88).
	ArmorSprint float64
	Heaviest    string
}

// CarryOf weighs p's bag (worn gear is in the bag, so counted once) against
// 40 + 0.3 × athletics level + every worn pack's carry.
func CarryOf(reg *defs.Registry, p *store.Player, athletics int) Carry {
	base := CarryBase
	if reg != nil && reg.CarryBase > 0 {
		base = reg.CarryBase
	}
	c := Carry{Capacity: base + CarryPerAthletics*float64(athletics), ArmorSprint: 1}
	if reg == nil || p == nil {
		return c
	}
	for _, st := range p.Inventory {
		c.Kg += StackKg(reg, st) // Phase 32: a weapon weighs its attachments too
	}
	worst := -1.0
	for _, st := range p.Equipped {
		it := reg.Items[st.Item]
		c.Capacity += it.Carry
		if it.Armor != nil {
			if pen := SprintPenalty[it.Armor.Weight]; pen > worst {
				worst, c.Heaviest = pen, it.Armor.Weight
			}
		}
	}
	if worst > 0 {
		c.ArmorSprint = 1 - worst
	}
	c.Kg = math.Round(c.Kg*100) / 100
	c.Load = LoadOf(c.Kg, c.Capacity)
	return c
}

// LoadOf is the load state of kg against capacity.
func LoadOf(kg, capacity float64) uint8 {
	switch {
	case kg > capacity*OverloadAt:
		return LoadPinned
	case kg > capacity:
		return LoadOver
	}
	return LoadFree
}

// ReasonPinned (loop defaults, 2026-12-20) refuses a gather whose next unit
// would take the carrier past OverloadAt × capacity: gathering may make a
// body OVERLOADED (no sprint) but never PINNED (cannot move).
const ReasonPinned = "pinned"

// PinnedRoom is how many kg c may still take on before it is pinned
// (never negative).
func (c Carry) PinnedRoom() float64 {
	return max(0, c.Capacity*OverloadAt-c.Kg)
}

// FitUnpinned trims items, in order, to the whole units that keep c at or
// under the pinned line; a weightless item is never trimmed. It returns
// the trimmed list (zero-qty entries dropped) and whether anything was cut.
func FitUnpinned(reg *defs.Registry, c Carry, items []defs.ItemQty) ([]defs.ItemQty, bool) {
	room := c.PinnedRoom() + 1e-9
	out := make([]defs.ItemQty, 0, len(items))
	cut := false
	for _, it := range items {
		w := reg.Items[it.Item].Weight
		if w > 0 {
			if fit := int(room / w); fit < it.Qty {
				it.Qty, cut = fit, true
			}
			room -= w * float64(it.Qty)
		}
		if it.Qty > 0 {
			out = append(out, it)
		}
	}
	return out, cut
}

// StacksKg is the weight of a chest's or a cargo hold's stacks.
func StacksKg(reg *defs.Registry, stacks []store.Stack) float64 {
	var kg float64
	for _, st := range stacks {
		kg += StackKg(reg, st)
	}
	return kg
}
