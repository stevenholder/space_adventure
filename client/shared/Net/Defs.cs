// The `defs` message, parsed.
//
// The server owns the item, entity and NPC tables (server/data/items.json,
// server/data/npcs.json) and ships the client-visible slice of them once, on
// join, as a JSON blob. Its shape is server/internal/defs/defs.go `payload`:
//
//     { "items":    { "<item id>":   { name, kind, slot, asset, ... } },
//       "entities": { "<type name>": { type, asset, max_health, hitbox } },
//       "npcs":     { "<npc id>":    { name, asset, verb, radius?, height?, eye_height? } },
//       "constants": { interact_dist, interact_cone } }
//
// Every one of those is a JSON MAP, which is exactly what Unity's JsonUtility
// cannot represent -- it has no dictionary support at all. That is why this
// used to be read by scanning the raw blob for a quoted key and walking
// braces to the matching close: a narrow reader over three fields, living in
// Interact.cs. It worked, and it could only ever answer the questions it had
// been cut for.
//
// The `asset` field is what forced the issue. It is the id of the model in
// art/manifest.json -- "char.player", "npc.grunt", "weapon.pulse" -- and it
// has been crossing the wire since Phase 2 with nothing on this end reading
// it, because reading a fourth field meant another bespoke scan. Parsing the
// blob properly once is smaller than scanning it four ways.
//
// Newtonsoft is the parser because Unity ships it as a first-party package
// (com.unity.nuget.newtonsoft-json) and it is on NuGet for the headless
// build, so the same source compiles under both. It references no engine
// type, which is what lets this file live in `Net` at all -- CONVENTIONS.md
// rule 2: Net may not see UnityEngine.

using System;
using System.Collections.Generic;
using Newtonsoft.Json;

namespace SpaceAdventure.Net
{
    /// <summary>One row of the item table, as the client sees it.</summary>
    public sealed class ItemDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("kind")] public string Kind { get; set; } = "";
        [JsonProperty("slot")] public string Slot { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";

        /// <summary>Phase 8: absent reads as "" and renders common (C64).</summary>
        [JsonProperty("rarity")] public string Rarity { get; set; } = "";

        // Phase 11.7: what the character panel and tooltips read.
        [JsonProperty("desc")] public string Desc { get; set; } = "";
        [JsonProperty("armor")] public ArmorDef Armor { get; set; }
        [JsonProperty("weapon")] public WeaponDef Weapon { get; set; }
        /// <summary>A hand weapon (slot melee): swung, not fired.</summary>
        [JsonProperty("melee")] public MeleeDef Melee { get; set; }
        [JsonProperty("stack_max")] public int StackMax { get; set; } = 1;

        // Phase 12: what a shop pays before sell_rate (0 = unsellable), and
        // the lesser tool this one stands in for.
        [JsonProperty("value")] public long Value { get; set; }
        [JsonProperty("supersedes")] public string Supersedes { get; set; } = "";
        /// <summary>Phase 22: a tool's gather channel multiplier (the crude drill ×1.5); 0 = absent.</summary>
        [JsonProperty("gather_mult")] public double GatherMult { get; set; }

        // Phase 13: what `use` does with it, and a mod's deltas.
        [JsonProperty("consumable")] public ConsumableDef Consumable { get; set; }
        [JsonProperty("ability")] public AbilityDef Ability { get; set; }
        [JsonProperty("mod")] public ModDef Mod { get; set; }

        // Phase 23: a structure item's station kind ("bench"/"forge"; "" for a
        // chest) and the interact verb its placed entity shows ("Use"/"Open").
        [JsonProperty("station")] public string Station { get; set; } = "";
        [JsonProperty("verb")] public string Verb { get; set; } = "";

        // Phase 24: a building site's bill and what it becomes; a structure
        // the owner demolishes (hold F: 3 s, nothing back) instead of picking up.
        [JsonProperty("site")] public SiteDef Site { get; set; }
        [JsonProperty("demolish")] public bool Demolish { get; set; }

        // Phase 30: kg per unit; a pack's added capacity; a vehicle's hold in
        // kg; what a bench repair costs at full wear.
        [JsonProperty("weight")] public double Weight { get; set; }
        [JsonProperty("carry")] public double Carry { get; set; }
        /// <summary>A worn accessory's addition to the kill extra-roll chance (charm.rabbit 0.05).</summary>
        [JsonProperty("loot_extra")] public double LootExtra { get; set; }
        [JsonProperty("cargo")] public double Cargo { get; set; }
        [JsonProperty("repair")] public ItemQtyDef Repair { get; set; }
        /// <summary>Loop polish 2: the starter's patch (scrap) for vendor gear (Vendor) and Crude/Standard instances.</summary>
        [JsonProperty("repair_basic")] public ItemQtyDef RepairBasic { get; set; }
        [JsonProperty("vendor")] public bool Vendor { get; set; }

        // Phase 33 (GDD "The production chain"): where a material sits in the
        // tree (raw|refined|part|component; "" = a final or untiered item —
        // a tiered item's stacks carry a grade 1-5), and what a production
        // machine structure serves.
        [JsonProperty("tier")] public string Tier { get; set; } = "";
        [JsonProperty("machine")] public MachineDef Machine { get; set; }

        // Phase 32 (GDD "Weapon customization"): a weapon's attachment slots
        // (optic, muzzle, underbarrel, magazine), an attachment's rule, an
        // ammo type's modifiers.
        [JsonProperty("slots")] public List<string> Slots { get; set; } = new List<string>();
        [JsonProperty("attach")] public AttachDef Attach { get; set; }
        [JsonProperty("ammo")] public AmmoTypeDef Ammo { get; set; }
        /// <summary>Phase 33: stacks of this item carry a grade (server Item.Graded).</summary>
        public bool Graded => !string.IsNullOrEmpty(Tier);

        /// <summary>Phase 13: something `use` accepts — a consumable or worn gear with an ability.</summary>
        public bool Usable => Consumable != null || Ability != null;

        // Phase 29: a unique def is carried as instances (one bag slot each,
        // uid / quality / dur / maker / skin); its looks are the skins.
        [JsonProperty("unique")] public bool Unique { get; set; }
        /// <summary>A fresh instance's durability; absent = 100.</summary>
        [JsonProperty("dur_max")] public int DurMax { get; set; } = 100;
        [JsonProperty("skins")] public List<SkinDef> Skins { get; set; } = new List<SkinDef>();
        /// <summary>A skinned clone's base item id; null on a real def.</summary>
        [JsonIgnore] public string BaseId { get; internal set; }

        /// <summary>This def in a skin's looks: same tables, the skin's id/name/asset/rarity/value/desc.</summary>
        internal ItemDef WithSkin(SkinDef skin)
        {
            var c = (ItemDef)MemberwiseClone();
            if (!string.IsNullOrEmpty(skin.Name)) c.Name = skin.Name;
            if (!string.IsNullOrEmpty(skin.Asset)) c.Asset = skin.Asset;
            if (!string.IsNullOrEmpty(skin.Rarity)) c.Rarity = skin.Rarity;
            if (skin.Value > 0) c.Value = skin.Value;
            if (!string.IsNullOrEmpty(skin.Desc)) c.Desc = skin.Desc;
            c.Skins = new List<SkinDef>();
            return c;
        }
    }

    /// <summary>
    /// Phase 33: a production machine's reach (server defs.Machine): a recipe
    /// whose station is in Serves and, when the lists are set, whose tier is
    /// in Tiers and whose skill is in Skills.
    /// </summary>
    public sealed class MachineDef
    {
        [JsonProperty("serves")] public List<string> Serves { get; set; } = new List<string>();
        [JsonProperty("tiers")] public List<string> Tiers { get; set; } = new List<string>();
        [JsonProperty("skills")] public List<string> Skills { get; set; } = new List<string>();

        /// <summary>Mirrors server Machine.ServesRecipe (an empty list allows all; no serves = nothing).</summary>
        public bool ServesRecipe(RecipeDef r)
        {
            if (r == null || Serves == null || Serves.Count == 0) return false;
            static bool In(List<string> list, string v) => list == null || list.Count == 0 || list.Contains(v ?? "");
            string tier = string.IsNullOrEmpty(r.Tier) ? "final" : r.Tier;
            return In(Serves, r.Station) && In(Tiers, tier) && In(Skills, r.Skill);
        }
    }

    /// <summary>Phase 32: an attachment's slot, the weapon families it fits, its effects (multipliers; zoom absolute; no_flash/laser 1 = on).</summary>
    public sealed class AttachDef
    {
        [JsonProperty("slot")] public string Slot { get; set; } = "";
        [JsonProperty("fits")] public List<string> Fits { get; set; } = new List<string>();
        [JsonProperty("effects")] public Dictionary<string, double> Effects { get; set; } = new Dictionary<string, double>();
    }

    /// <summary>Phase 32: an ammo type stands in for `base`; damage multiplies, pen adds (floored at 0).</summary>
    public sealed class AmmoTypeDef
    {
        [JsonProperty("base")] public string Base { get; set; } = "";
        [JsonProperty("damage")] public double Damage { get; set; } = 1;
        [JsonProperty("pen")] public double Pen { get; set; }
    }

    /// <summary>Phase 29: one look of a unique item (weapon.pulse's "dune").</summary>
    public sealed class SkinDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";
        [JsonProperty("rarity")] public string Rarity { get; set; } = "";
        [JsonProperty("value")] public long Value { get; set; }
        [JsonProperty("desc")] public string Desc { get; set; } = "";
    }

    /// <summary>Phase 29: the planet this world is (one today).</summary>
    public sealed class PlanetDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("radius")] public double Radius { get; set; }
        [JsonProperty("seed")] public long Seed { get; set; }
    }

    /// <summary>A planet's day (docs/SOLAR-SYSTEM.md): a turn in Length seconds about Pole, by the right hand.</summary>
    public sealed class DayDef
    {
        [JsonProperty("length")] public double Length { get; set; }
        [JsonProperty("pole")] public double[] Pole { get; set; } = new double[3];
    }

    /// <summary>A place of the server mesh (docs/SERVER-MESH.md "Places"): a planet, or open space, which has no radius.</summary>
    public sealed class PlaceDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("origin")] public double[] Origin { get; set; } = new double[3];
        [JsonProperty("radius")] public double Radius { get; set; }
        /// <summary>Metres from the centre at which a ship leaves for space, and enters from it.</summary>
        [JsonProperty("leave")] public double Leave { get; set; }
        [JsonProperty("enter")] public double Enter { get; set; }
        /// <summary>Why no ship enters it: Yet or Hot; null for a place that is open.</summary>
        [JsonProperty("closed")] public string Closed { get; set; }
        public const string Yet = "closed", Hot = "hot";
        public bool Space => Radius == 0;
        /// <summary>How it turns; null: it stands still, as open space always does.</summary>
        [JsonProperty("day")] public DayDef Day { get; set; }

        /// <summary>The rotation from its axes to the system's, at t in the servers' Unix seconds (server defs/day.go).</summary>
        public Sim.Quat Turn(double t) => Turn(Day, t);

        public static Sim.Quat Turn(DayDef day, double t)
        {
            if (day == null) return Sim.Quat.Identity;
            double n = t / day.Length, half = Math.PI * (n - Math.Floor(n)), sin = Math.Sin(half);
            return new Sim.Quat(day.Pole[0] * sin, day.Pole[1] * sin, day.Pole[2] * sin, Math.Cos(half));
        }

        /// <summary>Open space's: how all the worlds together go round their sun. Only the stars show it.</summary>
        [JsonProperty("year")] public DayDef Year { get; set; }

        /// <summary>Where its middle is in the system.</summary>
        [JsonIgnore] public Sim.Vec3 Middle => new Sim.Vec3(Origin[0], Origin[1], Origin[2]);

        /// <summary>Where a point of it is in the system at t.</summary>
        public Sim.Vec3 InSystem(Sim.Vec3 at, double t) => Middle + Sim.Quat.Rotate(Turn(t), at);

        [JsonProperty("stations")] public StationDef[] Stations { get; set; } = Array.Empty<StationDef>();

        /// <summary>Where no ship cruises, as here sees it; null outside open space (server sim/cruise.go).</summary>
        public static Sim.CruiseZone[] CruiseZones(List<PlaceDef> places, PlaceDef here)
        {
            if (places == null || here == null || !here.Space) return null;
            var zones = new List<Sim.CruiseZone>();
            foreach (PlaceDef p in places)
                if (!p.Space)
                    zones.Add(new Sim.CruiseZone(new Sim.Vec3(p.Origin[0] - here.Origin[0], p.Origin[1] - here.Origin[1], p.Origin[2] - here.Origin[2]),
                        p.Enter + Sim.CruiseRules.Clear));
            foreach (StationDef s in here.Stations) zones.Add(new Sim.CruiseZone(new Sim.Vec3(s.Pos[0], s.Pos[1], s.Pos[2]), Sim.CruiseRules.Station));
            return zones.ToArray();
        }
    }

    /// <summary>An orbital station (server/internal/defs/system.go Station): metres, relative to the middle of its floor.</summary>
    public sealed class StationDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        /// <summary>compact, league or assembly; empty for one that is nobody's.</summary>
        [JsonProperty("faction")] public string Faction { get; set; } = "";
        [JsonProperty("pos")] public double[] Pos { get; set; } = new double[3];
        [JsonProperty("half")] public double[] Half { get; set; } = new double[2];
        [JsonProperty("height")] public double Height { get; set; }
        [JsonProperty("arrive")] public double[] Arrive { get; set; } = new double[2];
        [JsonProperty("pads")] public double[][] Pads { get; set; } = Array.Empty<double[]>();
        /// <summary>Boxes: middle, half size.</summary>
        [JsonProperty("solids")] public double[][] Solids { get; set; } = Array.Empty<double[]>();
        /// <summary>More deck beside the hangar's: middle x and z, half size x and z.</summary>
        [JsonProperty("floors")] public double[][] Floors { get; set; } = Array.Empty<double[]>();
        /// <summary>Models that stand in it, in its frame; what is solid of them comes with the colliders.</summary>
        [JsonProperty("pieces")] public StationPiece[] Pieces { get; set; } = Array.Empty<StationPiece>();
        /// <summary>The hull's own model; empty: the faction's station. With a piece `links` the hangar has two ways out at the rear.</summary>
        [JsonProperty("model")] public string Model { get; set; } = "";
        /// <summary>Boards with the shuttle's times: x, y, z, the yaw they look towards, how wide they are.</summary>
        [JsonProperty("boards")] public double[][] Boards { get; set; } = Array.Empty<double[]>();
        /// <summary>Lamps of the pieces: x, y, z, how far it reaches, how bright it is.</summary>
        [JsonProperty("lights")] public double[][] Lights { get; set; } = Array.Empty<double[]>();
        [JsonIgnore] public Sim.Deck Deck => new(new Sim.Vec3(Pos[0], Pos[1], Pos[2]), Half[0], Half[1], Height, Floors);
    }

    /// <summary>x, y, z in the station's frame, at rest; the yaw turns it from +Z towards +X.</summary>
    public sealed class StationPiece
    {
        /// <summary>Which of them it is: HavenStation.Part finds what is drawn of it.</summary>
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";
        [JsonProperty("at")] public double[] At { get; set; } = new double[3];
        [JsonProperty("yaw")] public double Yaw { get; set; }
    }

    /// <summary>Where vehicles are put away and brought out by a lift (server/internal/defs/ports.go Port).</summary>
    public sealed class PortDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("place")] public string Place { get; set; } = "";
        /// <summary>Whose frame the spots are in: a zone's (empty: the middle one), or for a station the deck of the one with our id.</summary>
        [JsonProperty("zone")] public string Zone { get; set; } = "";
        [JsonProperty("station")] public bool Station { get; set; }
        [JsonProperty("pads")] public PortSpot[] Pads { get; set; } = Array.Empty<PortSpot>();
        [JsonProperty("kiosks")] public PortSpot[] Kiosks { get; set; } = Array.Empty<PortSpot>();
        /// <summary>Half the opening of a lift, and how far a port's ground goes from a kiosk.</summary>
        public const double LiftHalfX = 4.2, LiftHalfZ = 4.7, Reach = 60;
    }

    /// <summary>x and z on the floor; the yaw turns the nose of a ship, or the front of a kiosk, from +Z towards +X.</summary>
    public sealed class PortSpot
    {
        /// <summary>A pad's number, as painted on it.</summary>
        [JsonProperty("no")] public int No { get; set; }
        [JsonProperty("at")] public double[] At { get; set; } = new double[2];
        [JsonProperty("height")] public double Height { get; set; }
        [JsonProperty("yaw")] public double Yaw { get; set; }
    }

    public sealed class ConsumableDef
    {
        [JsonProperty("heal")] public int Heal { get; set; }
        [JsonProperty("cooldown")] public double Cooldown { get; set; }
        /// <summary>A thrown charge: `use` throws it along the look.</summary>
        [JsonProperty("throw")] public ThrowDef Throw { get; set; }
        /// <summary>Phase 31: used on a downed body (revive cmd); null = not a reviver.</summary>
        [JsonProperty("revive")] public ReviveDef Revive { get; set; }
    }

    /// <summary>Phase 31: a revive item's channel seconds, the health fraction it gets up at, and whether moving breaks it.</summary>
    public sealed class ReviveDef
    {
        [JsonProperty("seconds")] public double Seconds { get; set; }
        [JsonProperty("health")] public double Health { get; set; }
        [JsonProperty("moving")] public bool Moving { get; set; }
    }

    /// <summary>
    /// Phase 31: one `security` row. A point is SAFE when its arc distance
    /// (planet radius × the angle between unit vectors) to a `safe` row's
    /// dir is within its radius; everywhere else is contested.
    /// </summary>
    public sealed class SecurityDef
    {
        [JsonProperty("zone")] public string Zone { get; set; } = "";
        [JsonProperty("security")] public string Security { get; set; } = "";
        [JsonProperty("dir")] public double[] Dir { get; set; }
        [JsonProperty("radius")] public double Radius { get; set; }
        /// <summary>Loop polish 2: a hostile zone's warning, read within DangerRadius m of arc.</summary>
        [JsonProperty("danger")] public string Danger { get; set; } = "";
        [JsonProperty("danger_radius")] public double DangerRadius { get; set; }
    }

    public sealed class ThrowDef
    {
        [JsonProperty("damage")] public int Damage { get; set; }
        [JsonProperty("radius")] public double Radius { get; set; }
        [JsonProperty("speed")] public double Speed { get; set; }
        [JsonProperty("damage_type")] public string DamageType { get; set; } = "";
        [JsonProperty("pen")] public double Pen { get; set; }
    }

    /// <summary>A hand weapon's swing (server sim.InArc): everything within `range` and `arc` degrees of the facing; 360 = all round.</summary>
    public sealed class MeleeDef
    {
        [JsonProperty("damage")] public int Damage { get; set; }
        [JsonProperty("interval")] public double Interval { get; set; }
        [JsonProperty("range")] public double Range { get; set; }
        [JsonProperty("arc")] public double Arc { get; set; }
        [JsonProperty("hands")] public int Hands { get; set; } = 1;
        [JsonProperty("damage_type")] public string DamageType { get; set; } = "kinetic";
        [JsonProperty("pen")] public double Pen { get; set; }
    }

    public sealed class AbilityDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("range")] public double Range { get; set; }
        [JsonProperty("cooldown")] public double Cooldown { get; set; }
    }

    /// <summary>Additive deltas onto the primary's weapon table (server sim.ApplyMod).</summary>
    public sealed class ModDef
    {
        [JsonProperty("damage")] public int Damage { get; set; }
        [JsonProperty("magazine")] public int Magazine { get; set; }
        [JsonProperty("max_range")] public double MaxRange { get; set; }
        [JsonProperty("falloff_start")] public double FalloffStart { get; set; }
        [JsonProperty("falloff_end")] public double FalloffEnd { get; set; }
    }

    /// <summary>One resource node def (server/data/nodes.json, Phase 12).</summary>
    public sealed class NodeDef
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";
        [JsonProperty("skill")] public string Skill { get; set; } = "";
        [JsonProperty("level")] public int Level { get; set; }
        [JsonProperty("tool")] public string Tool { get; set; } = "";
        [JsonProperty("channel")] public double Channel { get; set; }
        [JsonProperty("yields")] public int Yields { get; set; }
        /// <summary>Seconds from depleted to full again (the depleted prompt's countdown).</summary>
        [JsonProperty("respawn")] public double Respawn { get; set; }
        /// <summary>XP in `skill` per completed channel.</summary>
        [JsonProperty("xp")] public long XP { get; set; }
    }

    /// <summary>Phase 24: a site's def — the structure it becomes, its footprint, and the bill.</summary>
    public sealed class SiteDef
    {
        [JsonProperty("becomes")] public string Becomes { get; set; } = "";
        [JsonProperty("footprint")] public double Footprint { get; set; }
        [JsonProperty("slope_max")] public double SlopeMax { get; set; }
        [JsonProperty("bill")] public List<ItemQtyDef> Bill { get; set; } = new List<ItemQtyDef>();
    }

    /// <summary>An item and a count, as recipes name them.</summary>
    public sealed class ItemQtyDef
    {
        [JsonProperty("item")] public string Item { get; set; } = "";
        /// <summary>A recipe that makes a vehicle, which is no item: its id in <see cref="Defs.Vehicles"/>. Item is the same id then, for what is drawn.</summary>
        [JsonProperty("vehicle")] public string Vehicle { get; set; } = "";
        [JsonProperty("qty")] public int Qty { get; set; }
        /// <summary>Phase 29: a recipe output's skin ("" = the base look).</summary>
        [JsonProperty("skin")] public string Skin { get; set; } = "";
    }

    /// <summary>One recipe (server/data/recipes.json, generated since Phase 22).</summary>
    public sealed class RecipeDef
    {
        [JsonProperty("specialist")] public string Specialist { get; set; } = "";
        [JsonProperty("rank")] public int Rank { get; set; }
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("level")] public int Level { get; set; }
        // Phase 22: where it is made (hand|bench|forge), the skill that gates
        // it and takes its XP, and one unit's base channel. An older server
        // sends none of them; that reads as a Phase 12 bench recipe.
        [JsonProperty("skill")] public string Skill { get; set; } = "";
        [JsonProperty("station")] public string Station { get; set; } = "";
        [JsonProperty("seconds")] public double Seconds { get; set; }
        [JsonProperty("inputs")] public List<ItemQtyDef> Inputs { get; set; } = new List<ItemQtyDef>();
        [JsonProperty("output")] public ItemQtyDef Output { get; set; } = new ItemQtyDef();
        [JsonProperty("xp")] public long XP { get; set; }
        /// <summary>Phase 33: the output's tier (refined|part|component|final); "" from an older server.</summary>
        [JsonProperty("tier")] public string Tier { get; set; } = "";
    }

    /// <summary>The GDD constants the client mirrors for display.</summary>
    public sealed class ConstantsDef
    {
        [JsonProperty("sell_rate")] public double SellRate { get; set; }
        /// <summary>The server's SA_TIME_SCALE (channels, machine jobs, node respawns run at x this); absent/0 = 1 (prod).</summary>
        [JsonProperty("time_scale")] public double TimeScale { get; set; }
    }

    /// <summary>Phase 30 armor piece (server sim/armor.go): zones it covers (absent: its slot's), class 1-6, resist per damage type, weight class.</summary>
    public sealed class ArmorDef
    {
        [JsonProperty("zones")] public List<string> Zones { get; set; }
        [JsonProperty("class")] public double Class { get; set; }
        [JsonProperty("resist")] public Dictionary<string, double> Resist { get; set; }
        [JsonProperty("weight_class")] public string WeightClass { get; set; } = "";
    }

    public sealed class WeaponDef
    {
        [JsonProperty("damage")] public int Damage { get; set; }
        [JsonProperty("fire_interval")] public double FireInterval { get; set; }
        [JsonProperty("magazine")] public int Magazine { get; set; }
        [JsonProperty("max_range")] public double MaxRange { get; set; }
        [JsonProperty("ammo_item")] public string AmmoItem { get; set; } = "";
        /// <summary>Phase 30: the round's damage type and armor penetration.</summary>
        [JsonProperty("damage_type")] public string DamageType { get; set; } = "";
        [JsonProperty("pen")] public double Pen { get; set; }
        /// <summary>Full damage to falloff_start m, linear down to ×falloff_min at falloff_end (sim/combat.go). Read for the sheet's tooltips.</summary>
        [JsonProperty("falloff_start")] public double FalloffStart { get; set; }
        [JsonProperty("falloff_end")] public double FalloffEnd { get; set; }
        [JsonProperty("falloff_min")] public double FalloffMin { get; set; }
        /// <summary>Seconds a reload takes (server-authoritative; the client only times the arms to it).</summary>
        [JsonProperty("reload_time")] public double ReloadTime { get; set; }
        /// <summary>Hold family: "" long gun, "pistol". Picks the body's clip set.</summary>
        [JsonProperty("class")] public string Class { get; set; } = "";

        // Phase 28 gunplay (GDD "Weapons"). The cone and headshot rules are the
        // server's; the client reads them only to draw an honest crosshair.
        /// <summary>Hip cone half-angle at rest, deg.</summary>
        [JsonProperty("spread_base")] public double SpreadBase { get; set; }
        /// <summary>Hip cone ceiling, deg.</summary>
        [JsonProperty("spread_max")] public double SpreadMax { get; set; }
        /// <summary>Bloom added per shot, deg.</summary>
        [JsonProperty("spread_per_shot")] public double SpreadPerShot { get; set; }
        /// <summary>Bloom recovery, deg/s, once 1.25 × fire_interval has passed since the last shot.</summary>
        [JsonProperty("spread_decay")] public double SpreadDecay { get; set; }
        /// <summary>Cone multiplier while aiming down sights.</summary>
        [JsonProperty("spread_ads")] public double SpreadAds { get; set; } = 0.25;
        /// <summary>Damage multiplier on a headshot.</summary>
        [JsonProperty("headshot_mult")] public double HeadshotMult { get; set; } = 2.0;
        // Recoil is the client's: the server only passes these through.
        /// <summary>Muzzle climb per shot, deg.</summary>
        [JsonProperty("recoil_v")] public double RecoilV { get; set; }
        /// <summary>Max random left/right kick per shot, deg.</summary>
        [JsonProperty("recoil_h")] public double RecoilH { get; set; }
        /// <summary>Multiplier on the first shot of a burst.</summary>
        [JsonProperty("recoil_first")] public double RecoilFirst { get; set; } = 1.0;
        /// <summary>How fast the view settles back after firing stops, deg/s.</summary>
        [JsonProperty("recoil_recover")] public double RecoilRecover { get; set; }
        /// <summary>Recoil multiplier while aiming down sights.</summary>
        [JsonProperty("recoil_ads")] public double RecoilAds { get; set; } = 1.0;

        // Phase 32 (GDD "Weapon customization"): what attachments' `fits`
        // name, how far NPCs hear a shot (m), the aim-down-sights transition
        // (s), the hip cone's multiplier; zoom / no_flash / laser only ever
        // come from attachments (client/shared/Core/WeaponFold.cs). Defaults
        // as server defs.applyPhase32Defaults.
        [JsonProperty("family")] public string Family { get; set; } = "";
        [JsonProperty("sound_radius")] public double SoundRadius { get; set; } = 45.0;
        [JsonProperty("ads_time")] public double AdsTime { get; set; } = 0.25;
        [JsonProperty("spread_hip")] public double SpreadHip { get; set; } = 1.0;
        [JsonProperty("zoom")] public double Zoom { get; set; }
        [JsonProperty("no_flash")] public bool NoFlash { get; set; }
        [JsonProperty("laser")] public bool Laser { get; set; }

        /// <summary>A copy to fold into (the def's own table is shared).</summary>
        public WeaponDef Clone() => (WeaponDef)MemberwiseClone();
    }

    /// <summary>One entity type's render and hitbox def.</summary>
    public sealed class EntityDef
    {
        [JsonProperty("type")] public string Type { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";
        [JsonProperty("max_health")] public int MaxHealth { get; set; }
    }

    /// <summary>An NPC archetype's display name, model, interaction verb and body size.</summary>
    public sealed class NpcDef
    {
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";
        [JsonProperty("verb")] public string Verb { get; set; } = "";

        // Phase 24: a building site's bill and what it becomes; a structure
        // the owner demolishes (hold F: 3 s, nothing back) instead of picking up.
        [JsonProperty("site")] public SiteDef Site { get; set; }
        [JsonProperty("demolish")] public bool Demolish { get; set; }
        /// <summary>The archetype's kind when the server ships it ("bench", "forge"); "" otherwise.</summary>
        [JsonProperty("kind")] public string Kind { get; set; } = "";
        // Body size in metres; the server omits a default, which leaves a
        // standing person's (defs.go DefaultNPC*).
        [JsonProperty("radius")] public float Radius { get; set; } = 0.35f;
        [JsonProperty("height")] public float Height { get; set; } = 1.8f;
        [JsonProperty("eye_height")] public float EyeHeight { get; set; } = 1.7f;

        /// <summary>What an archetype the client was never told about gets.</summary>
        public static readonly NpcDef Default = new NpcDef();
    }

    /// <summary>
    /// The whole `defs` payload. Every lookup fails soft: an id the server
    /// never sent gives back the id itself (for a name) or an empty string
    /// (for a slot or an asset), never an exception and never a throw on a
    /// null table. A client that has not yet received `defs` is the normal
    /// state for the first few frames, not an error.
    /// </summary>
    /// <summary>One skill roster row (server/data/skills.json, Phase 11).</summary>
    public sealed class SpecializationDef
    {
        [JsonProperty("activity")] public string Activity { get; set; } = "";
        [JsonProperty("items")] public List<string> Items { get; set; } = new();
        [JsonProperty("ranks")] public List<Rank> Ranks { get; set; } = new();
        public sealed class Rank
        {
            [JsonProperty("level")] public int Level { get; set; }
            [JsonProperty("name")] public string Name { get; set; } = "";
            [JsonProperty("percent")] public int Percent { get; set; }
        }
        public Rank At(int level) => Ranks.FindLast(r => level >= r.Level);
    }

    public sealed class SkillDef
    {
        [JsonProperty("specialization")] public SpecializationDef Specialization { get; set; }
        public sealed class EfficacyDef
        {
            [JsonProperty("kind")] public string Kind { get; set; } = "";
            [JsonProperty("per_level")] public double PerLevel { get; set; }
        }
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("reserved")] public bool Reserved { get; set; }
        [JsonProperty("efficacy")] public EfficacyDef Efficacy { get; set; }
    }

    /// <summary>One declared cross-skill bonus (the panel draws these).</summary>
    public sealed class SynergyDef
    {
        [JsonProperty("source")] public string Source { get; set; } = "";
        [JsonProperty("target")] public string Target { get; set; } = "";
        [JsonProperty("what")] public string What { get; set; } = "";
        [JsonProperty("per_level")] public double PerLevel { get; set; }
        [JsonProperty("where")] public string Where { get; set; } = "";
    }

    public sealed class Defs
    {
        /// <summary>Server defs.BasicRepairItem: the starter's repair patch (loop polish 2).</summary>
        public const string BasicRepairItem = "mat.scrap";
        [JsonProperty("items")] public Dictionary<string, ItemDef> Items { get; set; }
        /// <summary>Phase 11.7: the ordered equipment slot set; empty means primary only.</summary>
        [JsonProperty("equip_slots")] public List<string> EquipSlots { get; set; } = new List<string>();
        [JsonProperty("inv_slots")] public int InvSlots { get; set; }
        [JsonProperty("skills")] public List<SkillDef> Skills { get; set; }
        [JsonProperty("synergies")] public List<SynergyDef> Synergies { get; set; }
        [JsonProperty("entities")] public Dictionary<string, EntityDef> Entities { get; set; }
        /// <summary>vehicles.json; null from an older server.</summary>
        [JsonProperty("vehicles")] public List<VehicleDef> Vehicles { get; set; }
        [JsonProperty("npcs")] public Dictionary<string, NpcDef> Npcs { get; set; }
        // Phase 12: nodes and recipes in file order, and the constants.
        [JsonProperty("nodes")] public List<NodeDef> Nodes { get; set; } = new List<NodeDef>();
        [JsonProperty("recipes")] public List<RecipeDef> Recipes { get; set; } = new List<RecipeDef>();
        [JsonProperty("constants")] public ConstantsDef Constants { get; set; } = new ConstantsDef();
        /// <summary>Phase 29: the planet; null from an older server.</summary>
        [JsonProperty("planet")] public PlanetDef Planet { get; set; }
        /// <summary>The server mesh's places; null from a world that is alone.</summary>
        [JsonProperty("system")] public List<PlaceDef> Places { get; set; }
        /// <summary>Those of every place (docs/HANGARS.md).</summary>
        [JsonProperty("ports")] public List<PortDef> Ports { get; set; } = new();
        /// <summary>Phase 31: safe and contested zones; empty from an older server (all contested).</summary>
        [JsonProperty("security")] public List<SecurityDef> Security { get; set; } = new List<SecurityDef>();

        /// <summary>
        /// Phase 31: is this sim-frame point in safe space? Arc distance to
        /// each `safe` row's dir ≤ its radius. planetRadius ≤ 0 takes the
        /// defs planet's, else the point's own distance from the centre.
        /// </summary>
        public bool IsSafe(double x, double y, double z, double planetRadius = 0)
        {
            double len = Math.Sqrt(x * x + y * y + z * z);
            if (Security == null || len < 1e-9) return false;
            double r = planetRadius > 0 ? planetRadius : Planet != null && Planet.Radius > 0 ? Planet.Radius : len;
            foreach (SecurityDef s in Security)
            {
                if (s?.Dir == null || s.Dir.Length < 3 || s.Security != "safe") continue;
                double dl = Math.Sqrt(s.Dir[0] * s.Dir[0] + s.Dir[1] * s.Dir[1] + s.Dir[2] * s.Dir[2]);
                if (dl < 1e-9) continue;
                double cos = (x * s.Dir[0] + y * s.Dir[1] + z * s.Dir[2]) / (len * dl);
                double arc = r * Math.Acos(Math.Max(-1.0, Math.Min(1.0, cos)));
                if (arc <= s.Radius) return true;
            }
            return false;
        }

        /// <summary>
        /// Phase 29: the id an item renders and is looked up by — the item,
        /// or `item.skin` when skinned. Those are exactly the pre-Phase-29
        /// skinned item ids, whose art (manifest, icons) still exists, so
        /// every lookup by id (<see cref="Item"/>, names, assets) shows the
        /// skin without knowing skins exist.
        /// </summary>
        public static string DisplayId(string item, string skin) =>
            string.IsNullOrEmpty(skin) ? item ?? "" : $"{item}.{skin}";

        /// <summary>
        /// Phase 29: the quality tier, five even bands of 1–100. 0 (a stack,
        /// no quality) reads "".
        /// </summary>
        public static string QualityTier(int quality) => quality <= 0 ? "" : quality switch
        {
            <= 20 => "Crude",
            <= 40 => "Standard",
            <= 60 => "Fine",
            <= 80 => "Superior",
            _ => "Masterwork",
        };

        /// <summary>The base item id of a display id ("weapon.pulse.dune" → "weapon.pulse"); itself when not a skin.</summary>
        public string BaseId(string id) => TryItem(id, out ItemDef it) && it.BaseId != null ? it.BaseId : id ?? "";

        private readonly Dictionary<string, ItemDef> _skinned = new Dictionary<string, ItemDef>();

        /// <summary>
        /// The payload exactly as it arrived.
        ///
        /// Kept because the tables above are a LOSSY read of it: they take the
        /// handful of fields this client uses and drop the rest. Anything that
        /// needs the bytes -- the C41 codec-parity harness compares them
        /// against Go's -- has to have them, and re-serialising the parsed
        /// object would compare this client's idea of the payload with itself.
        /// </summary>
        public string Raw { get; private set; } = "";

        /// <summary>An empty table, so callers never hold a null.</summary>
        public static readonly Defs Empty = new Defs();

        /// <summary>
        /// Parses the payload, failing SOFT.
        ///
        /// Every lookup on this class already declines to throw -- an unknown
        /// id gives back the id, or an empty string. The parse itself did not,
        /// and it is called straight from the message loop: one payload whose
        /// shape this client does not expect (`items` as an array rather than
        /// a map, say) took the whole connection down with a Newtonsoft
        /// exception. A client that cannot read `defs` should show items by
        /// their ids, not disconnect.
        /// </summary>
        public static Defs Parse(string json)
        {
            if (string.IsNullOrEmpty(json)) return Empty;

            Defs defs;
            try
            {
                defs = JsonConvert.DeserializeObject<Defs>(json);
            }
            catch (JsonException)
            {
                defs = null;
            }

            defs ??= new Defs();
            defs.Raw = json;
            foreach (RecipeDef r in defs.Recipes ?? new List<RecipeDef>())
                if (!string.IsNullOrEmpty(r?.Output?.Vehicle)) r.Output.Item = r.Output.Vehicle;
            return defs;
        }

        /// <summary>Display name for an item or a vehicle, falling back to its id.</summary>
        public string ItemName(string id) =>
            TryItem(id, out ItemDef it) && !string.IsNullOrEmpty(it.Name) ? it.Name : Vehicle(id)?.Name ?? id;

        /// <summary>The equipment slot an item declares, or "" if it declares none.</summary>
        public string SlotOf(string id) => TryItem(id, out ItemDef it) ? it.Slot ?? "" : "";

        /// <summary>Phase 8: the item's rarity tier, "" (=common) when unknown.</summary>
        public string ItemRarity(string id) => TryItem(id, out ItemDef it) ? it.Rarity ?? "" : "";

        /// <summary>True when the item declares an equipment slot at all.</summary>
        public bool IsEquippable(string id) => !string.IsNullOrEmpty(SlotOf(id));

        /// <summary>The item def, or null.</summary>
        public ItemDef Item(string id) => TryItem(id, out ItemDef it) ? it : null;

        /// <summary>Phase 12: a node def by id, or null.</summary>
        public NodeDef Node(string id)
        {
            if (Nodes == null || string.IsNullOrEmpty(id)) return null;
            foreach (NodeDef n in Nodes) if (n.Id == id) return n;
            return null;
        }

        /// <summary>Phase 12: a node's model id, or "" (boxes).</summary>
        public string NodeAsset(string id) => Node(id)?.Asset ?? "";

        /// <summary>The server's time scale (constants.time_scale), 1 when absent.</summary>
        public double TimeScale => Constants != null && Constants.TimeScale > 0 ? Constants.TimeScale : 1.0;

        /// <summary>
        /// Phase 12: what one unit of an item sells for at the shop, before
        /// the synergy the server applies; 0 = unsellable.
        /// </summary>
        public long SellPrice(string id)
        {
            ItemDef it = Item(id);
            if (it == null || it.Value <= 0) return 0;
            double rate = Constants?.SellRate ?? 0;
            return (long)System.Math.Floor(it.Value * rate);
        }

        /// <summary>Phase 12: whether the worn tool is `want` or supersedes it.</summary>
        public bool ToolSatisfies(string worn, string want)
        {
            for (int i = 0; !string.IsNullOrEmpty(worn) && i < 8; i++)
            {
                if (worn == want) return true;
                worn = Item(worn)?.Supersedes ?? "";
            }
            return false;
        }

        /// <summary>
        /// Mirrors the server's SlotAccepts: exact match, except an
        /// "accessory" item fits any accessoryN slot.
        /// </summary>
        public static bool SlotAccepts(string itemSlot, string slot) =>
            itemSlot == slot || (itemSlot == "accessory" && slot.StartsWith("accessory"));

        /// <summary>The art/manifest.json model id for an item, or "".</summary>
        public string ItemAsset(string id) => TryItem(id, out ItemDef it) ? it.Asset ?? "" : Vehicle(id)?.Asset ?? "";

        /// <summary>Clip-name suffix for the item's hold family: "", "_pistol", "_melee" or "_melee2h".</summary>
        public string HoldSuffix(string id)
        {
            if (!TryItem(id, out ItemDef it)) return "";
            if (it.Melee != null) return it.Melee.Hands >= 2 ? "_melee2h" : "_melee";
            return !string.IsNullOrEmpty(it.Weapon?.Class) ? "_" + it.Weapon.Class : "";
        }

        /// <summary>The swing clip for a melee item: a full-circle weapon spins.</summary>
        public string SwingClip(string id) =>
            TryItem(id, out ItemDef it) && it.Melee != null && it.Melee.Arc >= 360 ? "attack_spin" : "attack";

        /// <summary>
        /// The model id for an entity type name ("player", "npc", "target").
        /// </summary>
        public string EntityAsset(string type) =>
            Entities != null && type != null && Entities.TryGetValue(type, out EntityDef d)
                ? d.Asset ?? "" : "";

        /// <summary>A vehicle's row by the id its spawn names, null when there is none.</summary>
        public VehicleDef Vehicle(string id) => Vehicles?.Find(v => v.Id == id);

        /// <summary>
        /// The model id for an NPC archetype ("npc.grunt"). Distinct from
        /// <see cref="EntityAsset"/> because one entity def serves every NPC
        /// on the wire — the archetype is the only thing that tells a
        /// shopkeeper from a grunt.
        /// </summary>
        public string NpcAsset(string archetype) =>
            Npcs != null && archetype != null && Npcs.TryGetValue(archetype, out NpcDef d)
                ? d.Asset ?? "" : "";

        /// <summary>An NPC archetype's def, or <see cref="NpcDef.Default"/> (a standing person).</summary>
        public NpcDef Npc(string archetype) =>
            Npcs != null && archetype != null && Npcs.TryGetValue(archetype, out NpcDef d) && d != null
                ? d : NpcDef.Default;

        /// <summary>Display name for an NPC archetype, or "".</summary>
        public string NpcName(string archetype) =>
            Npcs != null && archetype != null && Npcs.TryGetValue(archetype, out NpcDef d)
                ? d.Name ?? "" : "";

        private bool TryItem(string id, out ItemDef item)
        {
            item = null;
            if (Items == null || id == null) return false;
            if (Items.TryGetValue(id, out item)) return true;
            // Phase 29: a display id "item.skin" is the base def in that skin's looks.
            if (_skinned.TryGetValue(id, out item)) return item != null;
            int dot = id.LastIndexOf('.');
            if (dot > 0 && Items.TryGetValue(id.Substring(0, dot), out ItemDef baseDef) && baseDef?.Skins != null)
            {
                string skin = id.Substring(dot + 1);
                SkinDef s = baseDef.Skins.Find(x => x.Id == skin);
                if (s != null)
                {
                    item = baseDef.WithSkin(s);
                    item.Id = id;
                    item.BaseId = id.Substring(0, dot);
                }
            }
            _skinned[id] = item;
            return item != null;
        }
    }
}
