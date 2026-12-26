// Package defs parses the embedded server/data content once at startup into
// an indexed registry, and builds the `defs` message payload the client
// receives (docs/PROTOCOL.md, "defs — the data the client needs").
package defs

import (
	"cmp"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"slices"
	"sort"
	"strings"

	"space-adventure/server/data"
	"space-adventure/server/internal/freight"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/terrain"
)

// MaxPayload is the wire cap on the `defs` message body — one message,
// 256 KiB including the frame type, matching protocol.MaxServerMessageSize.
const MaxPayload = 256 * 1024

// Weapon is a weapon's rule table (docs/GDD.md, "Weapons").
type Weapon struct {
	Damage        int     `json:"damage"`
	FireInterval  float64 `json:"fire_interval"`
	Magazine      int     `json:"magazine"`
	ReloadTime    float64 `json:"reload_time"`
	AmmoItem      string  `json:"ammo_item"`
	MaxRange      float64 `json:"max_range"`
	FalloffStart  float64 `json:"falloff_start"`
	FalloffEnd    float64 `json:"falloff_end"`
	FalloffMin    float64 `json:"falloff_min"`
	SpreadBase    float64 `json:"spread_base"`
	SpreadMax     float64 `json:"spread_max"`
	SpreadPerShot float64 `json:"spread_per_shot"`
	SpreadDecay   float64 `json:"spread_decay"`
	// Phase 28 (GDD "Weapons"): the spread_* four above are the HIP cone;
	// aiming down sights multiplies the cone by SpreadAds. A headshot
	// multiplies damage by HeadshotMult. Absent keys load as
	// DefaultSpreadAds / DefaultHeadshotMult (applyWeaponDefaults).
	SpreadAds    float64 `json:"spread_ads"`
	HeadshotMult float64 `json:"headshot_mult"`
	// Recoil is the CLIENT's to apply and control; the server only carries
	// these to the client in defs. recoil_v: deg of muzzle climb per shot;
	// recoil_h: max random deg left/right per shot; recoil_first: multiplier
	// on a burst's first shot; recoil_recover: deg/s the view settles back
	// once firing stops; recoil_ads: multiplier while aiming.
	RecoilV       float64 `json:"recoil_v,omitempty"`
	RecoilH       float64 `json:"recoil_h,omitempty"`
	RecoilFirst   float64 `json:"recoil_first,omitempty"`
	RecoilRecover float64 `json:"recoil_recover,omitempty"`
	RecoilAds     float64 `json:"recoil_ads,omitempty"`
	// Class picks the client's hold clips ("" long gun, "pistol"); the
	// server only carries it to the client in defs.
	Class string `json:"class,omitempty"`
	// Phase 30 (GDD "Armor and damage"): the damage type the round deals
	// and its penetration against armor class. ponytail: pen lives on the
	// weapon while there is one ammo item; Phase 32 ammo types override it
	// (the hook is sim.StrikeOf).
	DamageType string  `json:"damage_type"`
	Pen        float64 `json:"pen"`
	// Phase 32 (GDD "Weapon customization", attach.go): Family is what an
	// attachment's `fits` names; SoundRadius how far NPCs hear a shot;
	// AdsTime the client's aim-down-sights transition; SpreadHip the hip
	// cone's multiplier (1 bare; a laser lowers it). Zoom, NoFlash and
	// Laser are only ever set by attachments (sim.WeaponWith's fold).
	Family      string  `json:"family,omitempty"`
	SoundRadius float64 `json:"sound_radius,omitempty"`
	AdsTime     float64 `json:"ads_time,omitempty"`
	SpreadHip   float64 `json:"spread_hip,omitempty"`
	Zoom        float64 `json:"zoom,omitempty"`
	NoFlash     bool    `json:"no_flash,omitempty"`
	Laser       bool    `json:"laser,omitempty"`
}

// Phase 28 defaults for weapon keys an items.json row leaves out.
const (
	DefaultSpreadAds    = 0.25
	DefaultHeadshotMult = 2.0
)

// applyWeaponDefaults fills the Phase 28 keys a weapon row omits, so the
// server and the client (which reads the same table out of defs) agree.
func applyWeaponDefaults(w *Weapon) {
	if w.SpreadAds <= 0 {
		w.SpreadAds = DefaultSpreadAds
	}
	if w.HeadshotMult <= 0 {
		w.HeadshotMult = DefaultHeadshotMult
	}
	applyPhase32Defaults(w)
}

// Melee is a hand weapon's swing (slot `melee`, GDD "Melee"). Every body
// whose capsule comes within Range of the wielder's chest and lies inside
// Arc degrees of the facing takes Damage; Arc 360 hits all around. Interval
// is the swing cadence, server-enforced like fire_interval. Hands picks the
// hold (1 or 2) and is the client's only reason to read it.
type Melee struct {
	Damage   int     `json:"damage"`
	Interval float64 `json:"interval"`
	Range    float64 `json:"range"`
	Arc      float64 `json:"arc"`
	Hands    int     `json:"hands"`
	// Phase 30: melee is kinetic unless a row says otherwise.
	DamageType string  `json:"damage_type,omitempty"`
	Pen        float64 `json:"pen"`
}

// Item is one row of the item table (server/data/items.json).
type Item struct {
	WeaponBase string  `json:"weapon_base,omitempty"` // field variants inherit combat rules from an earlier item
	ID         string  `json:"id"`
	Name       string  `json:"name"`
	Kind       string  `json:"kind"`
	Slot       string  `json:"slot,omitempty"`
	Asset      string  `json:"asset,omitempty"`
	Rarity     string  `json:"rarity,omitempty"` // Phase 8: common…legendary; absent reads as common
	StackMax   int     `json:"stack_max"`
	Weapon     *Weapon `json:"weapon,omitempty"`
	Melee      *Melee  `json:"melee,omitempty"`
	// Phase 11.7: the character panel reads these. desc is the tooltip
	// line; armor cuts incoming damage (sim.Mitigate, GDD "Equipment").
	Desc  string `json:"desc,omitempty"`
	Armor *Armor `json:"armor,omitempty"`
	// Phase 12: Value is what shop_sell pays before sell_rate; 0/absent is
	// unsellable. Supersedes names a lesser tool this one stands in for
	// (a node asking for tool.drill accepts tool.drill.mk2).
	Value      int64  `json:"value,omitempty"`
	Supersedes string `json:"supersedes,omitempty"`
	// Phase 22: a worn tool's channel multiplier on the nodes it works
	// (the crude drill's 1.5); 0 reads as 1.
	GatherMult float64 `json:"gather_mult,omitempty"`
	// Phase 13 (GDD "use", "Weapon mods"): what `use` does with the item,
	// and the deltas a worn mod adds to the primary's weapon table.
	Consumable *Consumable `json:"consumable,omitempty"`
	Ability    *Ability    `json:"ability,omitempty"`
	Mod        *Mod        `json:"mod,omitempty"`
	// Phase 23 (GDD "Placeable stations"): a `structure` item is placed in
	// the world. Station is the craft station it serves (bench|forge; empty
	// for a chest); Verb is the interact prompt's word ("Use", "Open").
	Station string `json:"station,omitempty"`
	Verb    string `json:"verb,omitempty"`
	// Phase 24 (GDD "Buildings and the dock"): Site makes a structure a
	// building site — built in place from its bill, then it becomes another
	// structure. Demolish: picking it up is a 3 s demolish that returns
	// nothing (a site or a dock is not carried back).
	Site     *Site `json:"site,omitempty"`
	Demolish bool  `json:"demolish,omitempty"`
	// Phase 29 (GDD "Item instances"): a unique item is never stacked —
	// each one is an instance with its own uid, quality, durability, maker
	// and skin (store.Stack with a UID). DurMax is a new instance's
	// durability (0 reads as DefaultDurMax). Skins are looks the same item
	// can wear; an instance names one by id.
	Unique bool   `json:"unique,omitempty"`
	DurMax int    `json:"dur_max,omitempty"`
	Skins  []Skin `json:"skins,omitempty"`
	// Phase 30 (GDD "Weight and carrying"): kg per unit, every item. Carry
	// is what a worn pack adds to capacity; Cargo a vehicle's hold in kg.
	// Repair is what a bench repair costs at full wear (scaled by the wear).
	Weight float64 `json:"weight"`
	Carry  float64 `json:"carry,omitempty"`
	// LootExtra is what a WORN accessory adds to the wearer's extra-roll
	// chance on a kill (charm.rabbit: +0.05), on top of Scavenging.
	LootExtra float64  `json:"loot_extra,omitempty"`
	Cargo     float64  `json:"cargo,omitempty"`
	Repair    *ItemQty `json:"repair,omitempty"`
	// Loop polish 2 (GDD "Repair"): RepairBasic is the starter's patch --
	// scrap, the commonest material -- used instead of Repair for vendor
	// starter gear (Vendor: some shop stocks it) and any instance of
	// Crude/Standard quality (<= 40). Derived at load.
	RepairBasic *ItemQty `json:"repair_basic,omitempty"`
	Vendor      bool     `json:"vendor,omitempty"`
	// Phase 33 (GDD "The production chain"): Tier places a material in the
	// tree (raw|refined|part|component); a tiered item is graded — its
	// stacks carry a grade 1–5 and split by it. Machine makes a structure a
	// production machine: its queue runs the recipes Machine serves.
	Tier    string   `json:"tier,omitempty"`
	Machine *Machine `json:"machine,omitempty"`
	// Phase 32 (attach.go): a weapon's attachment slots; an attachment's
	// slot, fitting families and effects; an ammo type's modifiers.
	Slots  []string `json:"slots,omitempty"`
	Attach *Attach  `json:"attach,omitempty"`
	Ammo   *AmmoDef `json:"ammo,omitempty"`
}

// StartItem is one line of what a new character starts with (items.json
// start_items, or SA_START). Grade (Phase 33) is a graded line's grade.
type StartItem struct {
	Item  string `json:"item"`
	Qty   int    `json:"qty"`
	Grade int    `json:"grade,omitempty"`
}

// Graded reports whether stacks of the item carry a grade (Phase 33).
func (it Item) Graded() bool { return it.Tier != "" }

// Machine is what a production machine serves (Phase 33): a recipe whose
// station is in Serves and, when the lists are set, whose tier is in Tiers
// and whose skill is in Skills. A smelter serves the forge's refined
// metal, an assembler the bench's components and finals.
type Machine struct {
	Serves []string `json:"serves"`
	Tiers  []string `json:"tiers,omitempty"`
	Skills []string `json:"skills,omitempty"`
}

// ServesRecipe reports whether a machine runs r.
func (m *Machine) ServesRecipe(r Recipe) bool {
	if m == nil {
		return false
	}
	in := func(list []string, v string) bool {
		if len(list) == 0 {
			return true
		}
		for _, x := range list {
			if x == v {
				return true
			}
		}
		return false
	}
	return len(m.Serves) > 0 && in(m.Serves, r.Station) && in(m.Tiers, r.Tier) && in(m.Skills, r.Skill)
}

// DefaultDurMax is a unique item's durability when its def names none.
const DefaultDurMax = 100

// MaxDur is a new instance's durability.
func (it Item) MaxDur() int {
	if it.DurMax > 0 {
		return it.DurMax
	}
	return DefaultDurMax
}

// Skin is one look of an item (Phase 29): another asset, a display name,
// and the rarity and value the skinned instance sells and is crafted at.
// The id is local to the item; `<item>.<skin>` was the old item id.
type Skin struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	Asset  string `json:"asset"`
	Rarity string `json:"rarity,omitempty"`
	Value  int64  `json:"value,omitempty"`
	Desc   string `json:"desc,omitempty"`
}

// SkinOf is item's skin id, or nil.
func (it Item) SkinOf(id string) *Skin {
	for i := range it.Skins {
		if it.Skins[i].ID == id {
			return &it.Skins[i]
		}
	}
	return nil
}

// Site is a building site's rule (Phase 24): Becomes is the structure item
// it turns into on the last delivered unit; Footprint the pad's width in
// metres (clearance radius Footprint/2 when placed); SlopeMax the steepest
// ground it sits on, in degrees; Bill what must be delivered.
type Site struct {
	Becomes   string    `json:"becomes"`
	Footprint float64   `json:"footprint"`
	SlopeMax  float64   `json:"slope_max"`
	Bill      []ItemQty `json:"bill"`
}

// Consumable is a one-shot: one unit leaves the bag, Heal lands, the item
// id cools for Cooldown seconds.
type Consumable struct {
	Heal     int     `json:"heal,omitempty"`
	Cooldown float64 `json:"cooldown"`
	Throw    *Throw  `json:"throw,omitempty"`
	// Revive (Phase 31): carried by a reviver, it makes the revive channel
	// Seconds long and stands the body up at Health %; Moving: the channel
	// survives the reviver moving. One is used up per finished revive.
	Revive *Revive `json:"revive,omitempty"`
}

// Revive is a consumable's revive numbers (Consumable.Revive).
type Revive struct {
	Seconds float64 `json:"seconds"`
	Health  int     `json:"health"`
	Moving  bool    `json:"moving,omitempty"`
}

// Throw makes a consumable a thrown charge (GDD "Throwables"): it leaves
// the hand at Speed m/s along the look, falls under gravity, and bursts on
// the first thing it touches, dealing Damage at the centre falling off
// linearly to half at Radius.
type Throw struct {
	Damage int     `json:"damage"`
	Radius float64 `json:"radius"`
	Speed  float64 `json:"speed"`
	// Phase 30: frag explosive, fire thermal, acid corrosive.
	DamageType string  `json:"damage_type"`
	Pen        float64 `json:"pen"`
}

// Ability is what worn gear does on `use`. ID names the effect the server
// implements ("scan"); Range is the effect's reach where it has one.
type Ability struct {
	ID       string  `json:"id"`
	Range    float64 `json:"range,omitempty"`
	Cooldown float64 `json:"cooldown"`
}

// Mod is a set of additive deltas onto a Weapon table. Every field is
// optional; zero adds nothing.
type Mod struct {
	Damage       int     `json:"damage,omitempty"`
	Magazine     int     `json:"magazine,omitempty"`
	MaxRange     float64 `json:"max_range,omitempty"`
	FalloffStart float64 `json:"falloff_start,omitempty"`
	FalloffEnd   float64 `json:"falloff_end,omitempty"`
}

// Node is one resource node def (server/data/nodes.json, Phase 12, GDD
// "Nodes"). A placement's health pool is Yields; Channel and Respawn are
// seconds; Loot is rolled once per yield; XP lands in Skill per yield.
type Node struct {
	ID      string  `json:"id"`
	Name    string  `json:"name"`
	Asset   string  `json:"asset"`
	Skill   string  `json:"skill"`
	Level   int     `json:"level"`
	Tool    string  `json:"tool"`
	Channel float64 `json:"channel"`
	Yields  int     `json:"yields"`
	Respawn float64 `json:"respawn"`
	Loot    string  `json:"loot"`
	XP      int64   `json:"xp"`
}

// Recipe is one generated recipe (server/data/recipes.json, GDD "The
// refinery", Phase 22): one unit takes Inputs and Seconds of channel at
// Station (hand|bench|forge) and lands Output; Level gates and XP lands in
// Skill.
type Recipe struct {
	Specialist string    `json:"specialist,omitempty"`
	Rank       int       `json:"rank,omitempty"`
	ID         string    `json:"id"`
	Name       string    `json:"name"`
	Level      int       `json:"level"`
	Skill      string    `json:"skill"`
	Station    string    `json:"station"`
	Seconds    float64   `json:"seconds"`
	Inputs     []ItemQty `json:"inputs"`
	Output     ItemQty   `json:"output"`
	XP         int64     `json:"xp"`
	// Tier (Phase 33) is the output's tier, "final" for anything untiered.
	Tier string `json:"tier,omitempty"`
}

// ItemQty is an item id and a count.
type ItemQty struct {
	Item string `json:"item,omitempty"`
	Qty  int    `json:"qty"`
	// Vehicle, instead of Item, is what a dock's recipe makes: a row of
	// vehicles.json (docs/VEHICLES.md "Getting one").
	Vehicle string `json:"vehicle,omitempty"`
	// Skin (Phase 29) is the look a unique output or stock row comes in;
	// "" is the item's own.
	Skin string `json:"skin,omitempty"`
	// Grade (Phase 33) is a graded stack's grade (0 reads as 1).
	Grade int `json:"grade,omitempty"`
}

// SellRate is the fraction of an item's Value a shop pays (GDD
// "shop_sell"). Shipped in defs.constants so the SELL column can show it.
const SellRate = 0.5

// Armor is a wearable's protection (Phase 30, GDD "Armor and damage"):
// the body zones it covers (absent: its slot's, sim.SlotZones), its class
// 1-6 against a hit's pen, its resist per damage type (0-0.8), and its
// weight class (light | medium | heavy: the sprint penalty). Class and
// resist scale by the instance's quality and fall with its durability.
type Armor struct {
	Zones  []string           `json:"zones,omitempty"`
	Class  float64            `json:"class"`
	Resist map[string]float64 `json:"resist,omitempty"`
	Weight string             `json:"weight_class,omitempty"`
}

// Damage types (Phase 30). Every weapon, melee row, throw and NPC attack
// names one; resist maps are keyed by them.
var DamageTypes = []string{"kinetic", "energy", "explosive", "thermal", "corrosive"}

// DamageTypeOK reports whether t is one of DamageTypes.
func DamageTypeOK(t string) bool {
	for _, d := range DamageTypes {
		if d == t {
			return true
		}
	}
	return false
}

// Natural is a creature family's natural armor (natural.json, Phase 30):
// every archetype whose id starts with Prefix gets Class and Resist on all
// zones. ponytail: its own file because mobs.json is generated from the
// art library; it moves into mobs.mjs's role table when that is next cut.
type Natural struct {
	Prefix string             `json:"prefix"`
	Class  float64            `json:"class"`
	Resist map[string]float64 `json:"resist"`
}

// EntityDef is one entity type's render/health/hitbox def
// (server/data/items.json, "entity_defs").
type EntityDef struct {
	Type       string  `json:"type"`
	Asset      string  `json:"asset"`
	MaxHealth  int     `json:"max_health"`
	Hitbox     Hitbox  `json:"hitbox"`
	Damageable bool    `json:"damageable"`
	Respawn    float64 `json:"respawn,omitempty"`
	// Headshots (Phase 28): a hitscan hit in the top HeadZone of this
	// body's hitbox pays the weapon's headshot_mult. For NPCs the archetype's
	// own `headshots` decides (one "npc" row serves every archetype).
	Headshots bool `json:"headshots,omitempty"`
}

// Hitbox is an entity's upright capsule.
type Hitbox struct {
	Radius float64 `json:"radius"`
	Height float64 `json:"height"`
}

// Mission is one template from server/data/haven/missions.json (Phase 10,
// docs/GDD.md "Missions and parties"). Types: kill, scout, fetch, bounty.
type Mission struct {
	ID            string `json:"id"`
	Type          string `json:"type"`
	Name          string `json:"name"`
	Text          string `json:"text"`
	Archetype     string `json:"archetype,omitempty"`
	Count         int    `json:"count,omitempty"`
	Item          string `json:"item,omitempty"`
	Poi           string `json:"poi,omitempty"`
	Reward        int64  `json:"reward"`
	Board         bool   `json:"board,omitempty"`
	Starter       bool   `json:"starter,omitempty"`
	ClaimMinutes  int    `json:"claim_minutes,omitempty"`
	RepostMinutes int    `json:"repost_minutes,omitempty"`
	// CooldownMinutes is how long after a completion the same player may not
	// take it again (0: at once). Bounties have RepostMinutes.
	CooldownMinutes int `json:"cooldown_minutes,omitempty"`
}

// Skill is one roster row (server/data/skills.json, Phase 11).
type Skill struct {
	Specialization *Specialization `json:"specialization,omitempty"`
	ID             string          `json:"id"`
	Name           string          `json:"name"`
	Reserved       bool            `json:"reserved,omitempty"`
	Efficacy       struct {
		Kind     string  `json:"kind"`
		PerLevel float64 `json:"per_level"`
	} `json:"efficacy,omitempty"`
}

// Synergy is one declared cross-skill bonus.
type Synergy struct {
	Source   string  `json:"source"`
	Target   string  `json:"target"`
	What     string  `json:"what"`
	PerLevel float64 `json:"per_level"`
	Where    string  `json:"where,omitempty"` // "" = everywhere, "poi" = inside a discovered POI
}

// SkillAwards is the verb → XP table.
type SkillAwards struct {
	DamageXPPerPoint int64 `json:"damage_xp_per_point"`
	KillXP           int64 `json:"kill_xp"`
	KillXPWarlord    int64 `json:"kill_xp_warlord"`
	SprintXPPer10m   int64 `json:"sprint_xp_per_10m"`
	DriveXPPer10m    int64 `json:"drive_xp_per_10m"`
	FlyXPPer10m      int64 `json:"fly_xp_per_10m"`
	LandingXP        int64 `json:"landing_xp"`
	PickupXPPerItem  int64 `json:"pickup_xp_per_item"`
	CommerceXPPer5cr int64 `json:"commerce_xp_per_5cr"`
	DiscoveryXP      int64 `json:"discovery_xp"`
	ScoutMissionXP   int64 `json:"scout_mission_xp"`
}

// UnlockRequirement gates a purchase behind a skill level.
type UnlockRequirement struct {
	Item  string `json:"item"`
	Skill string `json:"skill"`
	Level int    `json:"level"`
}

// StockRow is one line of a shop's stock: an item, the look it sells in
// (Phase 29; "" = the item's own) and its price.
type StockRow struct {
	Item  string `json:"item"`
	Skin  string `json:"skin,omitempty"`
	Price int64  `json:"price"`
	// Daily (Phase 33) caps how many units one character may buy per UTC
	// day (0 = no cap): the vendor's basic materials.
	Daily int `json:"daily,omitempty"`
}

// KindRecruiter is an NPC one joins and leaves its faction at.
const KindRecruiter = "recruiter"

// NPC is one NPC archetype (server/data/npcs.json).
type NPC struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Asset string `json:"asset"`
	Kind  string `json:"kind"`
	Verb  string `json:"verb"`
	// Armor drawn on the body (item ids by worn slot), replayed to a joiner
	// as `worn` events right after the NPC's spawn. Cosmetic only.
	Worn map[string]string `json:"worn"`
	// Weapon in hand (item id), replayed as an `equipped` event after the
	// spawn. Cosmetic: NPC combat does not read it.
	Primary string `json:"primary"`
	// Melee is a hand weapon (item id with a `melee` table). An archetype
	// with one fights with ITS numbers inside its reach; one that also
	// shoots (projectile_speed) swaps to it when a target closes in.
	Melee string `json:"melee,omitempty"`
	// MeleeDamage is what this archetype's swing deals when it also shoots
	// (its attack_damage is the round's); 0 = the weapon's own damage.
	MeleeDamage int        `json:"melee_damage,omitempty"`
	Stock       []StockRow `json:"stock"`

	// MeleeInterval (loop polish 2) is that swing's cadence in seconds; 0
	// keeps the weapon's own (a Shiv's 0.4 s is a player's flurry: a
	// gunner closing in with it out-damaged a grunt's axe two to one).
	MeleeInterval float64 `json:"melee_interval,omitempty"`
	// The combat archetype's tunables (docs/GDD.md, "NPC archetypes" table).
	// All zero for non-combat (shop) NPCs, which carry none of these keys in
	// npcs.json — a zero MoveSpeed is how the AI runner tells the two apart.
	MaxHealth       int     `json:"max_health"`
	MoveSpeed       float64 `json:"move_speed"`
	AggroRadius     float64 `json:"aggro_radius"`
	LeashRadius     float64 `json:"leash_radius"`
	AttackRange     float64 `json:"attack_range"`
	AttackDamage    int     `json:"attack_damage"`
	AttackInterval  float64 `json:"attack_interval"`
	AttackWindup    float64 `json:"attack_windup"`
	ProjectileSpeed float64 `json:"projectile_speed"`
	TurnRate        float64 `json:"turn_rate"`
	// Loot is the table id rolled when this archetype dies (loot.json).
	Loot string `json:"loot"`
	// Body size in metres: hitbox capsule radius and height, and the eye the
	// AI sees and shoots from. Zero means the standing-person defaults; read
	// them through Radius/Height/EyeHeight, never directly.
	RadiusM    float64 `json:"radius,omitempty"`
	HeightM    float64 `json:"height,omitempty"`
	EyeHeightM float64 `json:"eye_height,omitempty"`
	// Headshots (Phase 28): a humanoid body with a head worth aiming at.
	// Creatures leave it false (mobs.json never carries it).
	Headshots bool `json:"headshots,omitempty"`
	// Phase 30: the attack's damage type and pen. Absent: the held weapon's
	// (primary for a shooter, melee for a brawler), else kinetic pen 2.
	DamageType string  `json:"damage_type,omitempty"`
	Pen        float64 `json:"pen,omitempty"`
	// Natural is filled at load from natural.json (never in npcs.json).
	Natural *Natural `json:"-"`
	// Guard (Phase 31): the brain only targets players flagged aggressor.
	Guard bool `json:"guard,omitempty"`
}

// The standing-person body every archetype without its own size gets: the
// items.json "npc" hitbox (0.35 x 1.8), sim.BodyRadius and
// terrain.EyeHeightMeters.
const (
	DefaultNPCRadius    = 0.35
	DefaultNPCHeight    = 1.8
	DefaultNPCEyeHeight = 1.7
)

// Radius is the archetype's hitbox and body-sphere radius.
func (n NPC) Radius() float64 { return orDefault(n.RadiusM, DefaultNPCRadius) }

// Height is the archetype's hitbox capsule height.
func (n NPC) Height() float64 { return orDefault(n.HeightM, DefaultNPCHeight) }

// EyeHeight is where the archetype sees and shoots from, and where a player
// aims to interact with it.
func (n NPC) EyeHeight() float64 { return orDefault(n.EyeHeightM, DefaultNPCEyeHeight) }

func orDefault(v, def float64) float64 {
	if v > 0 {
		return v
	}
	return def
}

// ZoneCollider is one static collider authored in a zone's local tangent
// frame (docs/GDD.md, "Static colliders" -> "Authoring frame").
type ZoneCollider struct {
	Kind string     `json:"kind"` // "box" | "sphere"
	Pos  [3]float64 `json:"pos"`
	Half [3]float64 `json:"half"`
	Yaw  float64    `json:"yaw"`
}

// ZoneEntity is one entity placement authored in a zone's local tangent
// frame.
type ZoneEntity struct {
	Type string     `json:"type"` // "npc" | "target" | "node" (Phase 12)
	Def  string     `json:"def"`
	Pos  [3]float64 `json:"pos"`
	Yaw  float64    `json:"yaw"`
	// Grade (Phase 33) is a node's yield grade 1–5; 0 = the zone's default
	// (1 in a safe zone, 3 in a contested one).
	Grade int           `json:"grade,omitempty"`
	Route [][3]float64  `json:"route,omitempty"` // resident stops after Pos, in zone coordinates
	Jobs  []ResidentJob `json:"jobs,omitempty"`
}

// ResidentJob references a zero-based route stop. Face is a point in the
// same frame as the route until ComposeZone projects both onto the planet.
type ResidentJob struct {
	Stop   int        `json:"stop"`
	Action string     `json:"action"`
	Face   [3]float64 `json:"face"`
	// When is what it takes to do it, in a place of the supply war: "raw" or "supply" in its store, or "work" while
	// the place works (war.War.Works); at a home's launch yard "lift", while the lift stands there. Until then they stand
	// there. "" is always.
	When string `json:"when,omitempty"`
}

// ZoneProp is one piece of visual dressing authored in a zone's local tangent
// frame: a model id from art/manifest.json, where it stands and which way it
// faces.
//
// Scale is optional and defaults to 1 — the models are imported at their real
// size, so a barrel that needs scaling is usually a barrel imported wrong.
type ZoneProp struct {
	Asset string     `json:"asset"`
	Pos   [3]float64 `json:"pos"`
	Yaw   float64    `json:"yaw"`
	Scale float64    `json:"scale,omitempty"`
}

// Zone is a zone file parsed as authored — raw local-frame coordinates.
// Composing it to world space is a separate later brief (W2-4); this
// package does not transform it.
type Zone struct {
	ID             string         `json:"id"`
	OriginDir      [3]float64     `json:"origin_dir"`
	FlattenRadius  float64        `json:"flatten_radius"`
	FlattenFalloff float64        `json:"flatten_falloff"`
	Colliders      []ZoneCollider `json:"colliders"`
	Entities       []ZoneEntity   `json:"entities"`
	Props          []ZoneProp     `json:"props"`
	// Layout (Phase 9): kit placements on the 4 m module grid, expanded at
	// load into DERIVED colliders and props (layout.go) — one source for
	// what you see and what you hit.
	Layout *ZoneLayout `json:"layout,omitempty"`
	// Yards are the parts of it that stand on a plane of their own (yard.go).
	Yards []Yard `json:"yards,omitempty"`
	// Planet (Phase 29) is the planet the zone stands on; "" reads as the
	// registry's default at load.
	Planet string `json:"planet,omitempty"`
	// Security (Phase 31): "safe" (no PvP, no bag drop, guards) or
	// "contested" (the default). A safe zone covers SafeRadius metres of
	// arc around its origin; everything outside every safe zone, the
	// wilderness included, is contested.
	Security   string  `json:"security,omitempty"`
	Small      bool    `json:"-"` // a hamlet, a cave: one of the hundreds between the towns
	SafeRadius float64 `json:"safe_radius,omitempty"`
	// Danger (loop polish 2) is the warning a player reads on coming
	// within DangerRadius metres of arc of a hostile zone's origin (the
	// HUD banner and the map): the camp says plainly it is not a starter's
	// fight.
	Danger       string  `json:"danger,omitempty"`
	DangerRadius float64 `json:"danger_radius,omitempty"`

	// Of a site file (site.go): heights count from here, a distance from the
	// planet's middle, and not from the ground; and its kit pieces.
	Level  *float64 `json:"-"`
	Even   bool     `json:"-"` // a height is over the zone's middle, not over the ground there
	Pieces []Piece  `json:"-"`
	Place  string   `json:"-"` // what world.json calls it, of a site
}

// SecurityZone is one zone's row in the defs `security` list (Phase 31).
type SecurityZone struct {
	Zone     string     `json:"zone"`
	Security string     `json:"security"`
	Dir      [3]float64 `json:"dir"`
	Radius   float64    `json:"radius"`
	// Loop polish 2: the zone's warning and its reach (Zone.Danger).
	Danger       string  `json:"danger,omitempty"`
	DangerRadius float64 `json:"danger_radius,omitempty"`
}

// auditSecurity: a zone is safe (with a positive radius) or contested, and
// a revive item names positive seconds and a health % in 1-100.
func auditSecurity(reg *Registry) error {
	for id, z := range reg.Zones {
		switch z.Security {
		case "", "contested":
		case "safe":
			if z.SafeRadius <= 0 {
				return fmt.Errorf("defs: zone %s: a safe zone needs a positive safe_radius", id)
			}
		default:
			return fmt.Errorf("defs: zone %s: security %q is not safe or contested", id, z.Security)
		}
	}
	for _, it := range reg.Items {
		if c := it.Consumable; c != nil && c.Revive != nil && (c.Revive.Seconds <= 0 || c.Revive.Health < 1 || c.Revive.Health > 100) {
			return fmt.Errorf("defs: item %s: revive needs positive seconds and health 1-100", it.ID)
		}
	}
	return nil
}

// SecurityList is every zone's security, sorted by zone id: radius 0 for
// a contested zone (it covers nothing; it is listed for the HUD's name). The
// hundreds of small places of a planet are left out: contested as all open ground.
func SecurityList(reg *Registry) []SecurityZone {
	ids := make([]string, 0, len(reg.Zones))
	for id := range reg.Zones {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	out := make([]SecurityZone, 0, len(ids))
	for _, id := range ids {
		z := reg.Zones[id]
		if z.Small && z.Security != "safe" && z.Danger == "" {
			continue
		}
		row := SecurityZone{Zone: id, Security: "contested", Dir: z.OriginDir, Danger: z.Danger, DangerRadius: z.DangerRadius}
		if z.Security == "safe" {
			row.Security, row.Radius = "safe", z.SafeRadius
		}
		out = append(out, row)
	}
	return out
}

// Planet is one row of server/data/haven/planets.json (Phase 29): the terrain's
// base radius in metres and the default world seed. One planet today.
type Planet struct {
	ID     string  `json:"id"`
	Name   string  `json:"name"`
	Radius float64 `json:"radius"`
	Seed   uint64  `json:"seed"`
}

// LootEntry is one row of a loot table in server/data/loot.json: an item, how
// many, and an independent roll chance.
type LootEntry struct {
	Item   string  `json:"item"`
	Qty    int     `json:"qty"`
	Chance float64 `json:"chance"`
	Skin   string  `json:"skin,omitempty"`  // Phase 29: a unique drop's look
	Grade  int     `json:"grade,omitempty"` // Phase 33: a graded drop's grade (0 = 1)
}

type lootFile struct {
	Tables map[string][]LootEntry `json:"tables"`
}

// Registry is the indexed, parsed content of server/data, plus the built
// `defs` message payload.
type Registry struct {
	Made         func() (*frontier.World, error) // the planet of a plan (docs/FRONTIER.md); nil: its ground comes from its seed
	War          *War                            // nil: nobody fights over this world
	Freight      *freight.Rules                  // nil: the data has none
	StartCredits int64
	StartItems   []StartItem
	// StartVehicles is what SA_START gives a new character, one id a vehicle.
	StartVehicles []string
	InvSlots      int
	// EquipSlots is the ordered slot set the character panel draws and
	// Equip validates against (items.json equip_slots, Phase 11.7).
	EquipSlots []string
	Missions   map[string]Mission
	// MissionOrder is missions.json's file order: the board lists in it
	// (Phase 22 puts mission.first_scrap first).
	MissionOrder []string
	Skills       []Skill
	Synergies    []Synergy
	Awards       SkillAwards
	Unlocks      []UnlockRequirement
	Items        map[string]Item
	Entities     map[string]EntityDef
	// Vehicles is vehicles.json by id, VehicleList in file order.
	Vehicles    map[string]*Vehicle
	VehicleList []Vehicle
	NPCs        map[string]NPC
	Zones       map[string]Zone
	Loot        map[string][]LootEntry
	// Phase 14: wildlife herds (wildlife.json), file order kept.
	Herds []Herd
	// Phase 12: nodes and recipes, indexed by id; the slices keep file order
	// for the payload so every client lists them the same way.
	Nodes      map[string]Node
	Recipes    map[string]Recipe
	nodeList   []Node
	recipeList []Recipe
	// Phase 29: the planets and the one this server runs (planets.json
	// `default`). Planet is what every placed thing is stamped with and
	// where the terrain radius and default seed come from.
	Planets map[string]Planet
	Planet  Planet
	// Reskin maps an old skinned item id ("weapon.pulse.dune") to its base
	// item and skin, for migrating saves (Phase 29).
	Reskin map[string]ItemQty
	// Natural is natural.json's families, longest prefix first (Phase 30).
	Natural []Natural
	// kit is what is solid of the frontier's kit pieces, for its bridges.
	kit Kit
	// CarryBase overrides sim.CarryBase when > 0 (SA_CARRY_KG: a harness
	// that seeds a structure bill is not testing weight). Never in prod.
	CarryBase float64
	// TimeScale (Phase 33, SA_TIME_SCALE) multiplies every channel, machine
	// job and node respawn when > 0: a harness's way past long jobs. Never
	// in prod.
	TimeScale float64
	// NewUID issues item instance uids (Phase 29): the server points it at
	// its store's sequence; nil means sim's process-local counter.
	NewUID func() int64
	// System is the places of the mesh this world belongs to, none for a world
	// that stands alone.
	System []Place
	// Ferries are the lines of its scheduled shuttles.
	Ferries []Ferry
	Ports   []Port // of every place, ports.go
	Payload []byte
}

// itemsFile mirrors server/data/items.json.
type itemsFile struct {
	StartCredits int64       `json:"start_credits"`
	StartItems   []StartItem `json:"start_items"`
	InvSlots     int         `json:"inv_slots"`
	EquipSlots   []string    `json:"equip_slots"`
	Items        []Item      `json:"items"`
	EntityDefs   []EntityDef `json:"entity_defs"`
}

// npcsFile mirrors server/data/npcs.json.
type npcsFile struct {
	NPCs []NPC `json:"npcs"`
}

// Load parses the embedded server/data JSON into an indexed Registry and
// builds the `defs` message payload: the rules every world shares, and Haven's
// planet, settlements, missions and wildlife (data/haven).
func Load() (*Registry, error) { return load(data.FS) }

// load is Load over any file system, so a test can add or break a file.
func load(fsys fs.FS) (*Registry, error) {
	world, err := fs.Sub(fsys, "haven")
	if err != nil {
		return nil, err
	}
	reg, err := loadWorldWithZones(fsys, world, addSoutheast)
	if err != nil {
		return nil, err
	}
	for _, id := range []string{"relay", "compact", "league", "assembly", "camp", "outpost"} {
		if _, ok := reg.Zones[id]; !ok {
			return nil, fmt.Errorf("missing Haven zone %s", id)
		}
	}
	if len(reg.Missions) == 0 || len(reg.Herds) == 0 {
		return nil, fmt.Errorf("missing Haven missions or wildlife")
	}
	reg.Zones["relay"] = fitWatchtower(fitHavenPort(reg.Zones["relay"]))
	reg.Zones["compact"] = fitBaseField(fitWatchtower(reg.Zones["compact"]))
	reg.Zones["league"] = fitBaseField(reg.Zones["league"])
	reg.Zones["assembly"] = fitBaseField(reg.Zones["assembly"])
	return reg, nil
}

// Worlds are the planets beside Haven, each with a folder of its own in
// server/data: its zones, and what else of Haven's it replaces. All of them
// share the system, the residents' outfits and everything outside the folders.
var Worlds = []string{"tidemark", "cinderbank", "ilex", "conflict"}

// folders are the worlds whose folder has another name than their id.
var folders = map[string]string{"conflict": "frontier"}

// LoadPlanet is the world of the planet with that id.
func LoadPlanet(id string) (*Registry, error) {
	if id == "haven" {
		return Load()
	}
	if !slices.Contains(Worlds, id) {
		return nil, fmt.Errorf("defs: no world %q", id)
	}
	top, err := fs.Sub(data.FS, cmp.Or(folders[id], id))
	if err != nil {
		return nil, err
	}
	base, err := fs.Sub(data.FS, "haven")
	if err != nil {
		return nil, err
	}
	reg, err := loadWorld(data.FS, overlay{top, only{base, []string{"system.json", "residents.json"}}})
	if err != nil {
		return nil, fmt.Errorf("%s: %w", id, err)
	}
	if reg.Made != nil {
		reg.Made = frontier.Open // the same, and one for the whole program
	}
	if reg.Planet.ID != id || len(reg.Zones) == 0 {
		return nil, fmt.Errorf("defs: the world %q is %q, with %d zones", id, reg.Planet.ID, len(reg.Zones))
	}
	return reg, nil
}

// only is a file system with nothing but these files.
type only struct {
	fs.FS
	names []string
}

func (o only) Open(name string) (fs.File, error) {
	if !slices.Contains(o.names, name) {
		return nil, &fs.PathError{Op: "open", Path: name, Err: fs.ErrNotExist}
	}
	return o.FS.Open(name)
}

// MeshData is what every host of a system has to agree on: the definitions
// without what is the planet's own.
func (reg *Registry) MeshData() ([]byte, error) {
	r := *reg
	r.Planet, r.Zones = Planet{}, nil
	return buildPayload(&r)
}

// LoadWorld is Haven's planet with other things on it: dir's zones and, where it
// has them, its missions and wildlife. For tests and development (test/world).
func LoadWorld(dir fs.FS) (*Registry, error) {
	base, err := fs.Sub(data.FS, "haven")
	if err != nil {
		return nil, err
	}
	reg, err := loadWorld(data.FS, overlay{dir, base})
	if err == nil && len(reg.Zones) == 0 {
		err = errors.New("defs: a world without zones")
	}
	return reg, err
}

// overlay is top, and base for what top does not have.
type overlay struct{ top, base fs.FS }

func (o overlay) Open(name string) (fs.File, error) {
	f, err := o.top.Open(name)
	if errors.Is(err, fs.ErrNotExist) {
		return o.base.Open(name)
	}
	return f, err
}

func loadWorld(fsys, world fs.FS) (*Registry, error) {
	return loadWorldWithZones(fsys, world, nil)
}

// Add generated zones before auditing security and caching the login frame.
// Test worlds can share Haven's planet id without sharing its settlements.
func loadWorldWithZones(fsys, world fs.FS, addZones func(*Registry)) (*Registry, error) {
	raw, err := fs.ReadFile(fsys, "items.json")
	if err != nil {
		return nil, fmt.Errorf("defs: read items.json: %w", err)
	}
	var itemsF itemsFile
	if err := json.Unmarshal(raw, &itemsF); err != nil {
		return nil, fmt.Errorf("defs: parse items.json: %w", err)
	}

	raw, err = fs.ReadFile(fsys, "npcs.json")
	if err != nil {
		return nil, fmt.Errorf("defs: read npcs.json: %w", err)
	}
	var npcsF npcsFile
	if err := json.Unmarshal(raw, &npcsF); err != nil {
		return nil, fmt.Errorf("defs: parse npcs.json: %w", err)
	}
	// mobs.json is the generated creature library (art/tools/mobs.mjs), the
	// same shape as npcs.json; optional, appended after the hand-written ones.
	if raw, err := fs.ReadFile(fsys, "mobs.json"); err == nil {
		var mobsF npcsFile
		if err := json.Unmarshal(raw, &mobsF); err != nil {
			return nil, fmt.Errorf("defs: parse mobs.json: %w", err)
		}
		npcsF.NPCs = append(npcsF.NPCs, mobsF.NPCs...)
	}

	// Only worlds with civilian routes supply additional resident outfits.
	if raw, err := fs.ReadFile(world, "residents.json"); err == nil {
		var residents npcsFile
		if err := json.Unmarshal(raw, &residents); err != nil {
			return nil, fmt.Errorf("defs: residents: %w", err)
		}
		npcsF.NPCs = append(npcsF.NPCs, residents.NPCs...)
	} else if !errors.Is(err, fs.ErrNotExist) {
		return nil, err
	}

	// Loot tables live in the registry with everything else under
	// server/data. They were briefly parsed in internal/sim instead, which
	// meant two parsers over one embedded dataset — the second one drifts the
	// moment the schema moves.
	raw, err = fs.ReadFile(fsys, "loot.json")
	if err != nil {
		return nil, fmt.Errorf("defs: read loot.json: %w", err)
	}
	var lootF lootFile
	if err := json.Unmarshal(raw, &lootF); err != nil {
		return nil, fmt.Errorf("defs: parse loot.json: %w", err)
	}

	zoneFiles, err := fs.Glob(world, "zones/*.json")
	if err != nil {
		return nil, fmt.Errorf("defs: glob zones: %w", err)
	}

	reg := &Registry{
		Loot:         lootF.Tables,
		StartCredits: itemsF.StartCredits,
		StartItems:   itemsF.StartItems,
		InvSlots:     itemsF.InvSlots,
		EquipSlots:   itemsF.EquipSlots,
		Items:        make(map[string]Item, len(itemsF.Items)),
		Entities:     make(map[string]EntityDef, len(itemsF.EntityDefs)),
		NPCs:         make(map[string]NPC, len(npcsF.NPCs)),
		Zones:        make(map[string]Zone, len(zoneFiles)),
		Missions:     map[string]Mission{},
	}
	if raw, err := fs.ReadFile(fsys, "skills.json"); err == nil {
		var sf struct {
			Skills    []Skill             `json:"skills"`
			Synergies []Synergy           `json:"synergies"`
			Awards    SkillAwards         `json:"awards"`
			Unlocks   []UnlockRequirement `json:"unlock_requirements"`
		}
		if err := json.Unmarshal(raw, &sf); err != nil {
			return nil, fmt.Errorf("defs: parse skills.json: %w", err)
		}
		reg.Skills = sf.Skills
		reg.Synergies = sf.Synergies
		reg.Awards = sf.Awards
		reg.Unlocks = sf.Unlocks
	}
	if raw, err := fs.ReadFile(world, "missions.json"); err == nil {
		var mf struct {
			Missions []Mission `json:"missions"`
		}
		if err := json.Unmarshal(raw, &mf); err != nil {
			return nil, fmt.Errorf("defs: parse missions.json: %w", err)
		}
		for _, m := range mf.Missions {
			reg.Missions[m.ID] = m
			reg.MissionOrder = append(reg.MissionOrder, m.ID)
		}
	}
	if raw, err := fs.ReadFile(fsys, "nodes.json"); err == nil {
		var nf struct {
			Nodes []Node `json:"nodes"`
		}
		if err := json.Unmarshal(raw, &nf); err != nil {
			return nil, fmt.Errorf("defs: parse nodes.json: %w", err)
		}
		reg.nodeList = nf.Nodes
		reg.Nodes = make(map[string]Node, len(nf.Nodes))
		for _, n := range nf.Nodes {
			reg.Nodes[n.ID] = n
		}
	}
	if raw, err := fs.ReadFile(fsys, "recipes.json"); err == nil {
		var rf struct {
			Recipes []Recipe `json:"recipes"`
		}
		if err := json.Unmarshal(raw, &rf); err != nil {
			return nil, fmt.Errorf("defs: parse recipes.json: %w", err)
		}
		reg.recipeList = rf.Recipes
		reg.Recipes = make(map[string]Recipe, len(rf.Recipes))
		for _, r := range rf.Recipes {
			reg.Recipes[r.ID] = r
		}
	}
	for _, it := range itemsF.Items {
		if it.WeaponBase != "" {
			base := reg.Items[it.WeaponBase]
			if base.Weapon == nil || it.Weapon != nil || it.Slot != base.Slot || !it.Unique {
				return nil, fmt.Errorf("invalid weapon base for %s", it.ID)
			}
			it.Weapon, it.Slots, it.Weight, it.DurMax = base.Weapon, base.Slots, base.Weight, base.DurMax
		}
		if it.Weapon != nil {
			w := *it.Weapon
			applyWeaponDefaults(&w)
			it.Weapon = &w
		}
		if it.Melee != nil && it.Melee.DamageType == "" {
			m := *it.Melee
			m.DamageType = "kinetic" // melee = kinetic (ROADMAP Phase 30)
			it.Melee = &m
		}
		reg.Items[it.ID] = it
	}
	for _, ed := range itemsF.EntityDefs {
		reg.Entities[ed.Type] = ed
	}
	if err := loadVehicles(fsys, reg); err != nil {
		return nil, err
	}
	if raw, err := fs.ReadFile(fsys, "natural.json"); err == nil {
		var nf struct {
			Families []Natural `json:"families"`
		}
		if err := json.Unmarshal(raw, &nf); err != nil {
			return nil, fmt.Errorf("defs: parse natural.json: %w", err)
		}
		// Longest prefix first, so a family can be refined by a narrower one.
		sort.SliceStable(nf.Families, func(i, j int) bool { return len(nf.Families[i].Prefix) > len(nf.Families[j].Prefix) })
		reg.Natural = nf.Families
	}
	for _, n := range npcsF.NPCs {
		for i := range reg.Natural {
			if strings.HasPrefix(n.ID, reg.Natural[i].Prefix) {
				n.Natural = &reg.Natural[i]
				break
			}
		}
		if _, dup := reg.NPCs[n.ID]; dup {
			return nil, fmt.Errorf("defs: npc %q defined twice (npcs.json, mobs.json)", n.ID)
		}
		reg.NPCs[n.ID] = n
	}
	kit := Kit{}
	for _, zf := range zoneFiles {
		raw, err := fs.ReadFile(world, zf)
		if err != nil {
			return nil, fmt.Errorf("defs: read %s: %w", zf, err)
		}
		var z Zone
		if err := json.Unmarshal(raw, &z); err != nil {
			return nil, fmt.Errorf("defs: parse %s: %w", zf, err)
		}
		if err := ExpandLayout(&z); err != nil {
			return nil, fmt.Errorf("defs: %s: %w", zf, err)
		}
		if err := readYards(fsys, kit, &z); err != nil {
			return nil, fmt.Errorf("defs: %s: %w", zf, err)
		}
		reg.Zones[z.ID] = z
	}

	if err := loadPlanets(world, reg); err != nil {
		return nil, err
	}
	if err := loadSites(world, reg); err != nil {
		return nil, err
	}
	if _, err := fs.Stat(fsys, "freight.json"); err == nil {
		reg.Freight = new(freight.Rules)
		if err := errors.Join(readJSON(fsys, "freight.json", reg.Freight), reg.Freight.Check()); err != nil {
			return nil, err
		}
	}
	if err := loadWar(fsys, world, reg); err != nil {
		return nil, err
	}
	// npcs.json gives the stock to the quartermaster; Mira sells it, and the
	// quartermaster and the dispatcher hand out work.
	vex := reg.NPCs["npc.quartermaster"]
	reg.NPCs["npc.mira"] = NPC{ID: "npc.mira", Name: "Shopkeeper Mira", Asset: "char.player.f", Kind: "shop", Verb: "Trade with", Stock: vex.Stock}
	// Reuse the Port shop, including its per-character purchase limits.
	shop := reg.NPCs["npc.mira"]
	shop.ID, shop.Name = "npc.nera", "Market keeper Nera"
	reg.NPCs[shop.ID] = shop
	if addZones != nil {
		addZones(reg)
	}
	for _, id := range []string{"npc.quartermaster", "npc.dispatcher"} {
		board := reg.NPCs[id]
		board.Kind, board.Stock = "board", nil
		reg.NPCs[id] = board
	}
	for id, z := range reg.Zones {
		if z.Planet == "" {
			z.Planet = reg.Planet.ID
			reg.Zones[id] = z
		}
		if _, ok := reg.Planets[z.Planet]; !ok {
			return nil, fmt.Errorf("defs: zone %s: unknown planet %q", id, z.Planet)
		}
	}
	if err := auditAttach(reg); err != nil {
		return nil, err
	}
	if err := auditUnique(reg); err != nil {
		return nil, err
	}
	if err := reg.prepareSpecializations(); err != nil {
		return nil, err
	}
	if err := auditArtisan(reg); err != nil {
		return nil, err
	}
	deriveRepairs(reg)
	if err := auditArmor(reg); err != nil {
		return nil, err
	}
	if reg.Herds, err = loadHerds(world); err != nil {
		return nil, err
	}
	if err := auditHerds(reg); err != nil {
		return nil, err
	}
	if err := auditSecurity(reg); err != nil {
		return nil, err
	}

	var stationKit Kit
	if err := readJSON(fsys, "station_solids.json", &stationKit); err != nil && !errors.Is(err, fs.ErrNotExist) {
		return nil, err
	}
	if reg.System, reg.Ferries, reg.Ports, err = loadSystem(world, stationKit); err != nil {
		return nil, err
	}
	lines := map[string]bool{}
	reg.Ferries = slices.DeleteFunc(reg.Ferries, func(f Ferry) bool { return f.Planet() != reg.Planet.ID || f.nowhere(reg) })
	for i := range reg.Ferries {
		f := &reg.Ferries[i]
		if err := f.check(reg); err != nil {
			return nil, fmt.Errorf("defs: system.json: ferry %q: %w", f.ID, err)
		}
		if lines[f.ID] || lines[f.Vehicle] { // the client knows a shuttle's line by its vehicle
			return nil, fmt.Errorf("defs: system.json: ferry %q or its %s is there twice", f.ID, f.Vehicle)
		}
		lines[f.ID], lines[f.Vehicle] = true, true
	}

	payload, err := buildPayload(reg)
	if err != nil {
		return nil, err
	}
	if len(payload) >= MaxPayload {
		return nil, fmt.Errorf("defs: payload %d bytes exceeds %d byte cap", len(payload), MaxPayload)
	}
	reg.Payload = payload

	return reg, nil
}

// payloadNPC is the client-visible slice of an NPC: display name, verb and
// body size (omitted when default, so the payload stays small), not its
// stock (that arrives per-NPC via `shop_list`) or any other server-side
// bookkeeping.
type payloadNPC struct {
	Name      string  `json:"name"`
	Asset     string  `json:"asset"`
	Verb      string  `json:"verb"`
	Kind      string  `json:"kind,omitempty"` // Phase 22: the station panel filters recipes by it
	Radius    float64 `json:"radius,omitempty"`
	Height    float64 `json:"height,omitempty"`
	EyeHeight float64 `json:"eye_height,omitempty"`
}

// payloadConstants are the GDD "Interaction" constants a client needs to
// draw its own interact prompt (docs/GDD.md, "Interaction").
type payloadConstants struct {
	InteractDist float64 `json:"interact_dist"`
	InteractCone float64 `json:"interact_cone"`
	SellRate     float64 `json:"sell_rate,omitempty"` // Phase 12
	// TimeScale is SA_TIME_SCALE (absent = 1, prod): the client's depleted
	// countdown runs a node's respawn at this scale, as the server does.
	TimeScale float64 `json:"time_scale,omitempty"`
}

// payload is the JSON shape of the `defs` message body: what a client needs
// to render and predict, and nothing it is not allowed to know.
type payload struct {
	Items     map[string]Item       `json:"items"`
	Entities  map[string]EntityDef  `json:"entities"`
	NPCs      map[string]payloadNPC `json:"npcs"`
	Vehicles  []Vehicle             `json:"vehicles,omitempty"` // docs/VEHICLES.md
	Constants payloadConstants      `json:"constants"`
	// Phase 11: the skill roster and synergies ride to the client for the
	// K panel and the predictor's efficacy mirror. Additive JSON — old
	// clients ignore it.
	Skills    []Skill   `json:"skills,omitempty"`
	Synergies []Synergy `json:"synergies,omitempty"`
	// Phase 11.7: the slot set and bag size, so the panels draw from data.
	EquipSlots []string `json:"equip_slots,omitempty"`
	InvSlots   int      `json:"inv_slots,omitempty"`
	// Phase 12: nodes (prompts, models, the locked/no-tool hint) and recipes
	// (the bench panel), verbatim from their files.
	Nodes   []Node   `json:"nodes,omitempty"`
	Recipes []Recipe `json:"recipes,omitempty"`
	// Phase 29: the planet this server runs (id, name, radius, seed).
	Planet *Planet `json:"planet,omitempty"`
	// Phase 31: every zone's security (SecurityList).
	Security []SecurityZone `json:"security,omitempty"`
	// System is every place of the mesh, for drawing the others from here.
	System []Place `json:"system,omitempty"`
	// Ports are those of every place (docs/HANGARS.md).
	Ports []Port `json:"ports,omitempty"`
}

// wireSystem is the places without what a station over a planet is made of: that
// comes with the planet's own colliders. Space has none to send.
func wireSystem(places []Place) []Place {
	out := slices.Clone(places)
	for i := range out {
		if out[i].Space() {
			continue
		}
		out[i].Stations = nil
		for _, st := range places[i].Stations {
			c := *st
			c.Solids, c.Kiosks = nil, nil // the ports have those
			out[i].Stations = append(out[i].Stations, &c)
		}
	}
	return out
}

// RebuildPayload re-encodes the `defs` body after a load-time override that
// reaches the client (SetTimeScale). Call before serving.
func (reg *Registry) RebuildPayload() error {
	b, err := buildPayload(reg)
	if err != nil {
		return err
	}
	reg.Payload = b
	return nil
}

func buildPayload(reg *Registry) ([]byte, error) {
	p := payload{
		Items:      reg.Items,
		Entities:   reg.Entities,
		Vehicles:   reg.VehicleList,
		Skills:     reg.Skills,
		Synergies:  reg.Synergies,
		EquipSlots: reg.EquipSlots,
		InvSlots:   reg.InvSlots,
		Nodes:      reg.nodeList,
		Recipes:    reg.recipeList,
		Planet:     &reg.Planet,
		Security:   SecurityList(reg),
		System:     wireSystem(reg.System),
		Ports:      reg.Ports,
		NPCs:       make(map[string]payloadNPC, len(reg.NPCs)),
		Constants: payloadConstants{
			InteractDist: 3.0,
			InteractCone: 20.0,
			SellRate:     SellRate,
		},
	}
	if reg.TimeScale > 0 && reg.TimeScale != 1 {
		p.Constants.TimeScale = reg.TimeScale
	}
	for id, n := range reg.NPCs {
		p.NPCs[id] = payloadNPC{Name: n.Name, Asset: n.Asset, Verb: n.Verb, Kind: n.Kind,
			Radius: n.RadiusM, Height: n.HeightM, EyeHeight: n.EyeHeightM}
	}
	b, err := json.Marshal(p)
	if err != nil {
		return nil, fmt.Errorf("defs: marshal payload: %w", err)
	}
	return b, nil
}

// Stations are where a recipe is made (Phase 33 adds the four machines).
var stations = map[string]bool{"hand": true, "bench": true, "forge": true, "dock": true,
	"smelter": true, "fabricator": true, "assembler": true, "chemplant": true}

// KnownStation reports whether st is a station a recipe may name.
func KnownStation(st string) bool { return stations[st] }

// MaxGrade is the top material grade (Phase 33).
const MaxGrade = 5

// auditArtisan is the load-time cross-check of the Phase 12 data: a node's
// tool, loot table and skill must exist, a recipe's items must exist, and a
// zone may only place node and npc defs that exist. A typo here should kill the
// server at startup with a name, not surface as a `gather` that always
// refuses.
func auditArtisan(reg *Registry) error {
	skill := func(id string) bool {
		for _, sk := range reg.Skills {
			if sk.ID == id {
				return true
			}
		}
		return false
	}
	for _, n := range reg.Nodes {
		if _, ok := reg.Items[n.Tool]; !ok {
			return fmt.Errorf("defs: node %s: tool %q is not an item", n.ID, n.Tool)
		}
		if _, ok := reg.Loot[n.Loot]; !ok {
			return fmt.Errorf("defs: node %s: loot table %q missing", n.ID, n.Loot)
		}
		if !skill(n.Skill) {
			return fmt.Errorf("defs: node %s: skill %q unknown", n.ID, n.Skill)
		}
		if n.Yields < 1 || n.Channel <= 0 {
			return fmt.Errorf("defs: node %s: yields/channel must be positive", n.ID)
		}
	}
	for _, r := range reg.Recipes {
		// The recipe generator and skills.json are two halves; a skill id
		// that drifts must kill the server, not lock the recipe forever.
		if !skill(r.Skill) {
			return fmt.Errorf("defs: recipe %s: skill %q unknown", r.ID, r.Skill)
		}
		if !KnownStation(r.Station) {
			return fmt.Errorf("defs: recipe %s: station %q is not hand, bench, forge, dock or a machine", r.ID, r.Station)
		}
		if r.Seconds <= 0 {
			return fmt.Errorf("defs: recipe %s: seconds must be positive", r.ID)
		}
		of := append([]ItemQty{r.Output}, r.Inputs...)
		if id := r.Output.Vehicle; id != "" {
			if reg.Vehicles[id] == nil || r.Output.Item != "" || r.Output.Qty != 1 || r.Station != "dock" {
				return fmt.Errorf("defs: recipe %s: makes one vehicle of vehicles.json, at a dock", r.ID)
			}
			of = r.Inputs
		}
		for _, in := range of {
			if _, ok := reg.Items[in.Item]; !ok {
				return fmt.Errorf("defs: recipe %s: item %q unknown", r.ID, in.Item)
			}
			if in.Qty < 1 {
				return fmt.Errorf("defs: recipe %s: qty for %q must be positive", r.ID, in.Item)
			}
		}
	}
	// Phase 13: a consumable or ability must cool for a positive time, a
	// mod must change something, and both live on items of the right kind
	// and slot; the mod slot must be declared.
	for _, it := range reg.Items {
		// Phase 23: a structure stacks (a bag holds up to the cap), is drawn from its
		// asset, and serves a station the craft path knows (or none: a chest).
		if it.Kind == "structure" && (it.StackMax < 1 || it.Asset == "" || it.Verb == "" ||
			(it.Station != "" && !KnownStation(it.Station))) {
			return fmt.Errorf("defs: item %s: a structure needs a positive stack_max, an asset, a verb and a station of bench, forge, dock, a machine or none", it.ID)
		}
		// Phase 33: a machine is a structure whose station is its own kind,
		// serving known stations; a tier is one of the four.
		if m := it.Machine; m != nil {
			if it.Kind != "structure" || it.Station == "" || it.Site != nil || len(m.Serves) == 0 {
				return fmt.Errorf("defs: item %s: a machine is a site-less structure with a station and a serves list", it.ID)
			}
			for _, st := range m.Serves {
				if !KnownStation(st) {
					return fmt.Errorf("defs: item %s: machine serves unknown station %q", it.ID, st)
				}
			}
		}
		if it.Tier != "" && it.Tier != "raw" && it.Tier != "refined" && it.Tier != "part" && it.Tier != "component" {
			return fmt.Errorf("defs: item %s: tier %q is not raw, refined, part or component", it.ID, it.Tier)
		}
		if it.Tier != "" && (it.Unique || it.StackMax < 1) {
			return fmt.Errorf("defs: item %s: a tiered (graded) item is a stackable", it.ID)
		}
		// Phase 24: a site is a station-less structure with a footprint, a
		// slope, a bill of known items and a structure to become.
		if st := it.Site; st != nil {
			if it.Kind != "structure" || it.Station != "" || st.Footprint <= 0 || st.SlopeMax <= 0 || len(st.Bill) == 0 {
				return fmt.Errorf("defs: item %s: a site is a station-less structure with a positive footprint, slope_max and a bill", it.ID)
			}
			if b, ok := reg.Items[st.Becomes]; !ok || b.Kind != "structure" || b.Site != nil {
				return fmt.Errorf("defs: item %s: site becomes %q, not a finished structure", it.ID, st.Becomes)
			}
			seen := map[string]bool{}
			for _, q := range st.Bill {
				if _, ok := reg.Items[q.Item]; !ok || q.Qty < 1 || seen[q.Item] {
					return fmt.Errorf("defs: item %s: bill line %s ×%d is not a known item in a positive count, once", it.ID, q.Item, q.Qty)
				}
				seen[q.Item] = true
			}
		}
		if it.Demolish && it.Kind != "structure" {
			return fmt.Errorf("defs: item %s: only a structure is demolished", it.ID)
		}
		if it.Kind != "structure" && it.Station != "" {
			return fmt.Errorf("defs: item %s: only a structure serves a station", it.ID)
		}
		if it.Consumable != nil && (it.Consumable.Cooldown <= 0 || it.Kind != "consumable") {
			return fmt.Errorf("defs: item %s: a consumable needs kind consumable and a positive cooldown", it.ID)
		}
		if it.Melee != nil && (it.Slot != "melee" || it.Melee.Damage <= 0 || it.Melee.Interval <= 0 || it.Melee.Range <= 0 || it.Melee.Arc <= 0) {
			return fmt.Errorf("defs: item %s: a melee weapon sits in slot melee with positive damage, interval, range and arc", it.ID)
		}
		if t := consumableThrow(it); t != nil && (t.Damage <= 0 || t.Radius <= 0 || t.Speed <= 0) {
			return fmt.Errorf("defs: item %s: a throw needs positive damage, radius and speed", it.ID)
		}
		if it.Ability != nil && (it.Ability.Cooldown <= 0 || it.Ability.ID == "" || it.Slot == "") {
			return fmt.Errorf("defs: item %s: an ability needs an id, a positive cooldown and a slot to be worn in", it.ID)
		}
		if it.Mod != nil {
			m := it.Mod
			if it.Slot != "mod" || (m.Damage == 0 && m.Magazine == 0 && m.MaxRange == 0 && m.FalloffStart == 0 && m.FalloffEnd == 0) {
				return fmt.Errorf("defs: item %s: a mod sits in slot mod and changes something", it.ID)
			}
			slotOK := false
			for _, sl := range reg.EquipSlots {
				if sl == "mod" {
					slotOK = true
				}
			}
			if !slotOK {
				return fmt.Errorf("defs: item %s: equip_slots does not declare mod", it.ID)
			}
		}
	}
	for _, n := range reg.NPCs {
		if n.Melee == "" {
			continue
		}
		if it, ok := reg.Items[n.Melee]; !ok || it.Melee == nil {
			return fmt.Errorf("defs: npc %s: melee %q is not a melee weapon", n.ID, n.Melee)
		}
	}
	for zid, z := range reg.Zones {
		for _, e := range z.Entities {
			if e.Type == "node" {
				if _, ok := reg.Nodes[e.Def]; !ok {
					return fmt.Errorf("defs: zone %s places unknown node %q", zid, e.Def)
				}
			}
			if e.Type == "npc" {
				if _, ok := reg.NPCs[e.Def]; !ok {
					return fmt.Errorf("defs: zone %s places unknown npc %q", zid, e.Def)
				}
			}
		}
	}
	return nil
}

func consumableThrow(it Item) *Throw {
	if it.Consumable == nil {
		return nil
	}
	return it.Consumable.Throw
}

// loadPlanets reads planets.json into reg (Phase 29).
func loadPlanets(fsys fs.FS, reg *Registry) error {
	var pf struct {
		Default string   `json:"default"`
		Planets []Planet `json:"planets"`
	}
	raw, err := fs.ReadFile(fsys, "planets.json")
	if err != nil {
		return fmt.Errorf("defs: %w", err)
	}
	if err := json.Unmarshal(raw, &pf); err != nil {
		return fmt.Errorf("defs: parse planets.json: %w", err)
	}
	reg.Planets = make(map[string]Planet, len(pf.Planets))
	for _, p := range pf.Planets {
		if want := terrain.RadiusOf(p.ID); p.Radius != want {
			return fmt.Errorf("defs: planet %q: radius %v must be the generator's %v", p.ID, p.Radius, want)
		}
		reg.Planets[p.ID] = p
	}
	pl, ok := reg.Planets[pf.Default]
	if !ok {
		return fmt.Errorf("defs: planets.json default %q is not a planet", pf.Default)
	}
	reg.Planet = pl
	return nil
}

// auditUnique checks the Phase 29 instance data: a unique item is one per
// bag slot (stack_max 1), a skin has an id and an asset and its old item
// id is free, and every skin a recipe, stock row or loot entry names is
// one its item declares.
func auditUnique(reg *Registry) error {
	reg.Reskin = map[string]ItemQty{}
	for _, it := range reg.Items {
		if it.Unique && it.StackMax != 1 {
			return fmt.Errorf("defs: item %s: a unique item has stack_max 1", it.ID)
		}
		if len(it.Skins) > 0 && !it.Unique {
			return fmt.Errorf("defs: item %s: only a unique item has skins", it.ID)
		}
		for _, sk := range it.Skins {
			old := it.ID + "." + sk.ID
			if sk.ID == "" || sk.Asset == "" {
				return fmt.Errorf("defs: item %s: a skin needs an id and an asset", it.ID)
			}
			if _, clash := reg.Items[old]; clash {
				return fmt.Errorf("defs: item %s: skin %s collides with item %s", it.ID, sk.ID, old)
			}
			reg.Reskin[old] = ItemQty{Item: it.ID, Qty: 1, Skin: sk.ID}
		}
	}
	skinOK := func(item, skin string) bool { return skin == "" || reg.Items[item].SkinOf(skin) != nil }
	for _, r := range reg.Recipes {
		if !skinOK(r.Output.Item, r.Output.Skin) {
			return fmt.Errorf("defs: recipe %s: %s has no skin %q", r.ID, r.Output.Item, r.Output.Skin)
		}
	}
	for _, n := range reg.NPCs {
		for _, st := range n.Stock {
			if !skinOK(st.Item, st.Skin) {
				return fmt.Errorf("defs: npc %s: stock %s has no skin %q", n.ID, st.Item, st.Skin)
			}
		}
	}
	for tid, t := range reg.Loot {
		for _, e := range t {
			if !skinOK(e.Item, e.Skin) {
				return fmt.Errorf("defs: loot %s: %s has no skin %q", tid, e.Item, e.Skin)
			}
		}
	}
	return nil
}

// auditArmor is the Phase 30 load-time check: every item weighs something,
// every weapon, melee row and throw names a damage type and a positive pen,
// every armor piece has a class 1-6, resists 0-0.8 of known types, known
// zones and a known weight class, every NPC attack type is known, and a
// repair names a known material.
func auditArmor(reg *Registry) error {
	resistOK := func(r map[string]float64) bool {
		for k, v := range r {
			if !DamageTypeOK(k) || v < 0 || v > 0.8 {
				return false
			}
		}
		return true
	}
	for _, it := range reg.Items {
		if it.Weight <= 0 {
			return fmt.Errorf("defs: item %s: every item has a positive weight (kg)", it.ID)
		}
		if w := it.Weapon; w != nil && (!DamageTypeOK(w.DamageType) || w.Pen <= 0) {
			return fmt.Errorf("defs: item %s: a weapon needs a damage_type and a positive pen", it.ID)
		}
		if m := it.Melee; m != nil && (!DamageTypeOK(m.DamageType) || m.Pen <= 0) {
			return fmt.Errorf("defs: item %s: a melee weapon needs a positive pen", it.ID)
		}
		if t := consumableThrow(it); t != nil && (!DamageTypeOK(t.DamageType) || t.Pen <= 0) {
			return fmt.Errorf("defs: item %s: a throw needs a damage_type and a positive pen", it.ID)
		}
		if a := it.Armor; a != nil {
			if a.Class < 1 || a.Class > 6 || !resistOK(a.Resist) {
				return fmt.Errorf("defs: item %s: armor class is 1-6 and resists 0-0.8 of known types", it.ID)
			}
			switch a.Weight {
			case "", "light", "medium", "heavy":
			default:
				return fmt.Errorf("defs: item %s: weight_class %q is not light, medium or heavy", it.ID, a.Weight)
			}
			for _, z := range a.Zones {
				if z != "head" && z != "torso" && z != "arms" && z != "legs" {
					return fmt.Errorf("defs: item %s: zone %q is not head, torso, arms or legs", it.ID, z)
				}
			}
		}
		if r := it.Repair; r != nil {
			if _, ok := reg.Items[r.Item]; !ok || r.Qty < 1 || !it.Unique {
				return fmt.Errorf("defs: item %s: repair needs a known item, a positive qty, on a unique item", it.ID)
			}
		}
		if it.Unique && (it.Armor != nil || it.Weapon != nil || it.Melee != nil) && it.Repair == nil {
			return fmt.Errorf("defs: item %s: armor and weapons name their repair material", it.ID)
		}
	}
	for _, n := range reg.NPCs {
		if n.DamageType != "" && !DamageTypeOK(n.DamageType) {
			return fmt.Errorf("defs: npc %s: damage_type %q unknown", n.ID, n.DamageType)
		}
	}
	for _, f := range reg.Natural {
		if f.Prefix == "" || f.Class < 0 || f.Class > 6 || !resistOK(f.Resist) {
			return fmt.Errorf("defs: natural %q: a prefix, class 0-6 and resists 0-0.8", f.Prefix)
		}
	}
	return nil
}

// deriveRepairs gives every unique weapon and armor piece without its own
// `repair` a part from its tree (Phase 30: repair costs the item's
// material; Phase 33: the tree is components of parts, so the walk goes
// down to the part tier): Steel Plate when the tree holds any — the patch
// for everything metal — else the part it uses most (DFS order breaks
// ties), half the count rounded up.
// BasicRepairItem is the starter's repair material (loop polish 2):
// scrap, which a new player pulls off any wreck by hand.
const BasicRepairItem = "mat.scrap"

// deriveBasicRepairs gives every repairable item its starter patch:
// BasicRepairItem × 2 per unit of its derived repair material (a steel
// plate is ~3 raw units, scrap one), and marks what a shop stocks.
func deriveBasicRepairs(reg *Registry) {
	sold := map[string]bool{}
	for _, n := range reg.NPCs {
		for _, row := range n.Stock {
			sold[row.Item] = true
		}
	}
	if _, ok := reg.Items[BasicRepairItem]; !ok {
		return
	}
	for id, it := range reg.Items {
		if it.Repair == nil {
			continue
		}
		it.RepairBasic = &ItemQty{Item: BasicRepairItem, Qty: 2 * it.Repair.Qty}
		it.Vendor = sold[id]
		reg.Items[id] = it
	}
}

func deriveRepairs(reg *Registry) {
	byOut := map[string]Recipe{}
	for _, r := range reg.recipeList {
		if r.Output.Skin == "" && r.Output.Item != "" {
			byOut[r.Output.Item] = r
		}
	}
	for id, it := range reg.Items {
		if it.Repair != nil || !it.Unique || (it.Armor == nil && it.Weapon == nil && it.Melee == nil) {
			continue
		}
		counts := map[string]int{}
		var order []string
		var walk func(item string, n, depth int)
		walk = func(item string, n, depth int) {
			r, ok := byOut[item]
			if !ok || depth > 8 {
				return
			}
			for _, in := range r.Inputs {
				if t := reg.Items[in.Item].Tier; t == "part" || t == "refined" || t == "raw" {
					if _, seen := counts[in.Item]; !seen {
						order = append(order, in.Item)
					}
					counts[in.Item] += in.Qty * n
				} else if t == "component" {
					walk(in.Item, in.Qty*n, depth+1)
				}
			}
		}
		walk(id, 1, 0)
		var best ItemQty
		for _, item := range order {
			if counts[item] > best.Qty {
				best = ItemQty{Item: item, Qty: counts[item]}
			}
		}
		if n := counts["mat.plate.steel"]; n > 0 {
			best = ItemQty{Item: "mat.plate.steel", Qty: n}
		}
		if best.Qty > 0 {
			it.Repair = &ItemQty{Item: best.Item, Qty: (best.Qty + 1) / 2}
			reg.Items[id] = it
		}
	}
	deriveBasicRepairs(reg)
}
