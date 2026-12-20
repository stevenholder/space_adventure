// Phase 32: the client's weapon fold (client/shared/Core/WeaponFold.cs)
// against the Go one (server/internal/sim/attach.go FoldWeapon).
//
//   --fold <cases.json> [--items <items.json>]
//       cases.json: a JSON array of
//         {"item","quality","dur","dur_max","uid","mods":[{"item","quality","slot"}],"ammo"}
//       items.json defaults to server/data/items.json found walking up from
//       the working directory (then from this binary). Prints one JSON line
//       per case: damage, magazine, reload_time, ammo_item, pen,
//       falloff_start, falloff_end, spread_base, spread_max, spread_per_shot,
//       spread_ads, spread_hip, recoil_v, recoil_h, sound_radius, ads_time,
//       zoom (numbers in round-trip "R" form), no_flash, laser (true/false).
//       A case whose item has no weapon table prints {"error":"no_weapon"}.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Game;
using SpaceAdventure.Net;

internal static partial class Program
{
    private sealed class ItemsFile
    {
        [JsonProperty("items")] public List<ItemDef> Items { get; set; } = new List<ItemDef>();
    }

    /// <summary>server/data/items.json as the defs payload carries it: a map by id, weapon defaults applied.</summary>
    internal static Defs LoadItems(string path)
    {
        path ??= FindItems();
        if (path == null || !File.Exists(path)) throw new FileNotFoundException("items.json not found (pass --items <path>)", path ?? "server/data/items.json");
        ItemsFile f = JsonConvert.DeserializeObject<ItemsFile>(File.ReadAllText(path));
        var map = new Dictionary<string, ItemDef>();
        foreach (ItemDef it in f?.Items ?? new List<ItemDef>())
        {
            if (string.IsNullOrEmpty(it?.Id)) continue;
            WeaponFold.ApplyDefaults(it.Weapon);
            map[it.Id] = it;
        }
        return new Defs { Items = map };
    }

    private static string FindItems()
    {
        foreach (string start in new[] { Directory.GetCurrentDirectory(), AppContext.BaseDirectory })
            for (DirectoryInfo d = new DirectoryInfo(start); d != null; d = d.Parent)
            {
                string p = Path.Combine(d.FullName, "server", "data", "items.json");
                if (File.Exists(p)) return p;
            }
        return null;
    }

    private static int FoldCli(string casesPath, string itemsPath)
    {
        Defs defs = LoadItems(itemsPath);
        JArray cases = JArray.Parse(File.ReadAllText(casesPath));
        var sb = new StringBuilder();
        foreach (JToken c in cases)
        {
            var mods = new List<FittedMod>();
            if (c["mods"] is JArray ms)
                foreach (JToken m in ms)
                    mods.Add(new FittedMod((string)m["item"] ?? "", (int?)m["quality"] ?? 0, (string)m["slot"] ?? ""));
            WeaponDef w = WeaponFold.Fold(defs, (string)c["item"] ?? "", (int?)c["quality"] ?? 0, (int?)c["dur"] ?? 0,
                (int?)c["dur_max"] ?? 0, (long?)c["uid"] ?? 0, mods, (string)c["ammo"] ?? "");
            sb.Append(w == null ? "{\"error\":\"no_weapon\"}" : FoldJson(w)).Append('\n');
        }
        Console.Out.Write(sb.ToString());
        return 0;
    }

    internal static string FoldJson(WeaponDef w)
    {
        var sb = new StringBuilder("{");
        void N(string k, double v) => sb.Append('"').Append(k).Append("\":").Append(v.ToString("R", CultureInfo.InvariantCulture)).Append(',');
        N("damage", w.Damage);
        N("magazine", w.Magazine);
        N("reload_time", w.ReloadTime);
        sb.Append("\"ammo_item\":").Append(JsonConvert.ToString(w.AmmoItem ?? "")).Append(',');
        N("pen", w.Pen);
        N("falloff_start", w.FalloffStart);
        N("falloff_end", w.FalloffEnd);
        N("spread_base", w.SpreadBase);
        N("spread_max", w.SpreadMax);
        N("spread_per_shot", w.SpreadPerShot);
        N("spread_ads", w.SpreadAds);
        N("spread_hip", w.SpreadHip);
        N("recoil_v", w.RecoilV);
        N("recoil_h", w.RecoilH);
        N("sound_radius", w.SoundRadius);
        N("ads_time", w.AdsTime);
        N("zoom", w.Zoom);
        sb.Append("\"no_flash\":").Append(w.NoFlash ? "true" : "false").Append(',');
        sb.Append("\"laser\":").Append(w.Laser ? "true" : "false").Append('}');
        return sb.ToString();
    }

    // Phase 32: the fold against hand numbers (server/data/items.json:
    // pulse 25 dmg / 30 rounds / 2.0 s, sidearm 12 rounds).
    private static void FoldChecks()
    {
        Defs d;
        try { d = LoadItems(null); }
        catch (Exception e) { Check("fold: items.json loads", false, e.Message); return; }
        static bool Near(double a, double b) => Math.Abs(a - b) < 1e-12;
        var none = new List<FittedMod>();
        WeaponDef bare = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, none, "");
        Check("fold: bare pulse at quality 50 is its def", bare != null && bare.Damage == 25 && bare.Magazine == 30 && Near(bare.ReloadTime, 2.0)
            && Near(bare.SpreadHip, 1) && Near(bare.AdsTime, 0.25) && bare.Zoom == 0 && !bare.NoFlash && !bare.Laser && bare.Family == "rifle", bare == null ? "null" : FoldJson(bare));
        WeaponDef q100 = WeaponFold.Fold(d, "weapon.pulse", 100, 100, 100, 1, none, "");
        Check("fold: quality 100 damage is round(25 × 1.15) = 29", q100.Damage == 29, $"{q100.Damage}");
        WeaponDef ext = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, new List<FittedMod> { new FittedMod("att.mag.ext", 50, "magazine") }, "");
        Check("fold: ext mag q50 = 45 rounds, 2.5 s", ext.Magazine == 45 && Near(ext.ReloadTime, 2.5), $"{ext.Magazine} {ext.ReloadTime}");
        WeaponDef ext100 = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, new List<FittedMod> { new FittedMod("att.mag.ext", 100, "magazine") }, "");
        Check("fold: ext mag q100: gain ×(1 + 0.5·1.15) = 47 rounds, cost 2 × (1 + 0.25/1.15) s",
            ext100.Magazine == 47 && Near(ext100.ReloadTime, 2.0 * (1 + 0.25 / 1.15)), $"{ext100.Magazine} {ext100.ReloadTime}");
        WeaponDef kit = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, new List<FittedMod>
        {
            new FittedMod("att.optic.scope4", 50, "optic"), new FittedMod("att.muzzle.suppressor", 50, "muzzle"),
            new FittedMod("att.under.laser", 50, "underbarrel"),
        }, "ammo.cell.ap");
        Check("fold: scope zoom 4 absolute, suppressor quarter sound + no flash, laser, AP 20 dmg pen +2",
            kit.Zoom == 4 && kit.NoFlash && kit.Laser && Near(kit.SoundRadius, 45 * 0.25) && kit.Damage == 20 && Near(kit.Pen, bare.Pen + 2)
            && Near(kit.SpreadHip, 1.2 * 0.7) && Near(kit.AdsTime, 0.25 * 1.4) && Near(kit.FalloffStart, bare.FalloffStart * 0.8) && kit.AmmoItem == "ammo.cell.ap", FoldJson(kit));
        WeaponDef hp = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, none, "ammo.cell.hp");
        Check("fold: hollow pen floors at 0", hp.Pen >= 0 && hp.Damage == (int)WeaponFold.Round(25 * 1.25), FoldJson(hp));
        WeaponDef worn = WeaponFold.Fold(d, "weapon.pulse", 50, 0, 100, 1, none, "");
        Check("fold: a worn-out instance sprays ×1.5", Near(worn.SpreadBase, bare.SpreadBase * 1.5) && Near(worn.RecoilV, bare.RecoilV * 1.5));
        WeaponDef stack = WeaponFold.Fold(d, "weapon.pulse", 0, 0, 100, 0, none, "");
        Check("fold: no uid, no wear; quality 0 reads 50", Near(stack.SpreadBase, bare.SpreadBase) && stack.Damage == 25);
        WeaponDef quick = WeaponFold.Fold(d, "weapon.sidearm", 50, 100, 100, 1, new List<FittedMod> { new FittedMod("att.mag.quick", 50, "magazine") }, "");
        Check("fold: quick mag on the sidearm: round(12 × 0.9) = 11, reload × 0.7", quick.Magazine == 11 && Near(quick.ReloadTime, 1.4 * 0.7), $"{quick.Magazine} {quick.ReloadTime}");
        Check("fold: Round is Go's (half away from zero)", WeaponFold.Round(2.5) == 3 && WeaponFold.Round(-2.5) == -3 && WeaponFold.Round(0.49999999999999994) == 0);
        Check("fold: an unfitting ammo type is ignored", WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, none, "ammo.cell.nope").AmmoItem == "ammo.cell");
        Check("fold: reflex fits the pistol, not the dmr; grip not the pistol",
            WeaponFold.Fits(d, "weapon.sidearm", "optic", "att.optic.reflex") && !WeaponFold.Fits(d, "weapon.dmr", "optic", "att.optic.reflex")
            && !WeaponFold.Fits(d, "weapon.sidearm", "underbarrel", "att.under.grip") && WeaponFold.Fits(d, "weapon.dmr", "optic", "att.optic.scope4"));
        string item = WeaponFold.SplitFitted("weapon.pulse\0dune\u0001att.optic.reflex,att.mag.ext", out string[] ids);
        Check("fold: the equipped tail splits off before the skin", item == "weapon.pulse\0dune" && ids.Length == 2 && ids[0] == "att.optic.reflex" && ids[1] == "att.mag.ext");
        WeaponFold.SplitFitted("weapon.pulse", out string[] none2);
        Check("fold: no tail, no fitted ids", none2.Length == 0);
        var hip = new WeaponDef { SpreadHip = 0.7 };
        Check("cone: hip stance × spread_hip, aimed ignores it",
            Math.Abs(ConeOfFire.Stance(hip, false, false, false) - 0.7) < 1e-12 && Math.Abs(ConeOfFire.Stance(hip, true, false, false) - 0.25) < 1e-12);
    }
}
