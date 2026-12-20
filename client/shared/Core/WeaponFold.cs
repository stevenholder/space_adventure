// Phase 32 weapon customization, the client's mirror of the server's fold
// (server/internal/sim/attach.go FoldWeapon, quality.go, armor.go
// WeaponWearMult): a weapon instance — def × quality × wear × fitted
// attachments × loaded ammo — as the effective weapon table every reader
// uses. The gunsmith's would-be numbers, the crosshair's cone, the recoil
// kick, the ADS rate, the scope's zoom and the shot's sound all come from
// here, so the multiplication order is the server's to the bit: damage by
// quality, wear, then the slots in AttachSlots order and each attachment's
// effects in ordinal key order, then the ammo type. Go's math.Round rounds
// half away from zero; so does every Math.Round here.
//
// No engine: SimDump --selftest and --fold check it (the lead's node test
// compares --fold against the Go fold).

using System;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    /// <summary>One fitted attachment as the fold reads it.</summary>
    public readonly struct FittedMod
    {
        public readonly string Item;
        public readonly int Quality;
        public readonly string Slot;
        public FittedMod(string item, int quality, string slot) { Item = item ?? ""; Quality = quality; Slot = slot ?? ""; }
    }

    public static class WeaponFold
    {
        /// <summary>Attachment slots, in the order a weapon lists and folds them (server defs.AttachSlots).</summary>
        public static readonly string[] AttachSlots = { "optic", "muzzle", "underbarrel", "magazine" };

        /// <summary>Server defs.EffectLowerIsGood / EffectHigherIsGood / EffectAbsolute.</summary>
        public static readonly string[] LowerIsGood = { "spread_ads", "ads_time", "spread_hip", "bloom", "recoil_v", "recoil_h", "sound", "reload" };
        public static readonly string[] HigherIsGood = { "magazine", "falloff" };
        public static readonly string[] Absolute = { "zoom", "no_flash", "laser" };

        public const int BaseQuality = 50;
        public const double WeaponWornAt = 0.25, WeaponWornMax = 1.5;
        public const double DefaultSoundRadius = 45.0, DefaultAdsTime = 0.25, DefaultSpreadAds = 0.25, DefaultHeadshotMult = 2.0;

        /// <summary>Phase 29 sim.QualityMult: 1 + 0.15·(q−50)/50, q ≤ 0 reads 50, capped at 100.</summary>
        public static double QualityMult(int q)
        {
            if (q <= 0) return 1;
            q = Math.Min(q, 100);
            return 1 + 0.15 * (q - BaseQuality) / BaseQuality;
        }

        /// <summary>Go's math.Round: half away from zero.</summary>
        public static double Round(double x) => Math.Round(x, MidpointRounding.AwayFromZero);

        /// <summary>sim.ScaleByQuality: rounded, never below 1 for a positive stat.</summary>
        public static int ScaleByQuality(int v, int q) => v <= 0 ? v : Math.Max(1, (int)Round(v * QualityMult(q)));

        /// <summary>sim.WeaponWearMult: 1 down to 25 % durability, then linearly to ×1.5 at 0.</summary>
        public static double WearMult(int dur, int durMax)
        {
            if (durMax <= 0) return 1;
            double f = (double)Math.Max(dur, 0) / durMax;
            if (f >= WeaponWornAt) return 1;
            return 1 + (WeaponWornMax - 1) * (WeaponWornAt - f) / WeaponWornAt;
        }

        /// <summary>sim.EffectMult: a gain grows with quality, a cost shrinks; zoom and the flags are not scaled.</summary>
        public static double EffectMult(string key, double m, int q)
        {
            if (Array.IndexOf(Absolute, key) >= 0) return m;
            double qm = QualityMult(q);
            double d = m - 1;
            bool lower = Array.IndexOf(LowerIsGood, key) >= 0;
            if ((lower && d < 0) || (!lower && d > 0)) return 1 + d * qm;
            return 1 + d / qm;
        }

        /// <summary>defs.applyWeaponDefaults (Phase 28 + 32), for a table read straight from items.json.</summary>
        public static void ApplyDefaults(WeaponDef w)
        {
            if (w == null) return;
            if (w.SpreadAds <= 0) w.SpreadAds = DefaultSpreadAds;
            if (w.HeadshotMult <= 0) w.HeadshotMult = DefaultHeadshotMult;
            if (w.SoundRadius <= 0) w.SoundRadius = DefaultSoundRadius;
            if (w.AdsTime <= 0) w.AdsTime = DefaultAdsTime;
            if (w.SpreadHip <= 0) w.SpreadHip = 1;
        }

        /// <summary>sim.ApplyAttachments: slot by slot, each attachment's effects in key order. An unknown item adds nothing.</summary>
        public static void ApplyAttachments(WeaponDef w, Defs defs, IList<FittedMod> mods)
        {
            if (mods == null || defs == null) return;
            foreach (string slot in AttachSlots)
            {
                foreach (FittedMod m in mods)
                {
                    if (m.Slot != slot) continue;
                    AttachDef a = defs.Item(m.Item)?.Attach;
                    if (a?.Effects == null) continue;
                    var keys = new List<string>(a.Effects.Keys);
                    keys.Sort(string.CompareOrdinal);
                    foreach (string k in keys)
                    {
                        double v = EffectMult(k, a.Effects[k], m.Quality);
                        switch (k)
                        {
                            case "spread_ads": w.SpreadAds *= v; break;
                            case "ads_time": w.AdsTime *= v; break;
                            case "spread_hip": w.SpreadHip *= v; break;
                            case "bloom": w.SpreadPerShot *= v; break;
                            case "recoil_v": w.RecoilV *= v; break;
                            case "recoil_h": w.RecoilH *= v; break;
                            case "sound": w.SoundRadius *= v; break;
                            case "reload": w.ReloadTime *= v; break;
                            case "magazine": w.Magazine = Math.Max(1, (int)Round(w.Magazine * v)); break;
                            case "falloff": w.FalloffStart *= v; w.FalloffEnd *= v; break;
                            case "zoom": w.Zoom = v; break;
                            case "no_flash": w.NoFlash = v > 0; break;
                            case "laser": w.Laser = v > 0; break;
                        }
                    }
                }
            }
        }

        /// <summary>defs.AmmoFits: the weapon's own ammo_item, or a type whose base it is.</summary>
        public static bool AmmoFits(Defs defs, WeaponDef w, string id)
        {
            if (w == null) return false;
            if (id == w.AmmoItem) return true;
            AmmoTypeDef a = defs?.Item(id)?.Ammo;
            return a != null && a.Base == w.AmmoItem;
        }

        /// <summary>sim.ApplyAmmo: damage × (rounded, ≥ 1), pen + (≥ 0), ammo_item the type.</summary>
        public static void ApplyAmmo(WeaponDef w, Defs defs, string ammo)
        {
            if (string.IsNullOrEmpty(ammo) || ammo == w.AmmoItem || !AmmoFits(defs, w, ammo)) return;
            AmmoTypeDef a = defs.Item(ammo).Ammo;
            w.AmmoItem = ammo;
            w.Damage = Math.Max(1, (int)Round(w.Damage * a.Damage));
            w.Pen = Math.Max(0, w.Pen + a.Pen);
        }

        /// <summary>
        /// sim.FoldWeapon: the instance's effective weapon table, a fresh
        /// copy (null when the item has no weapon table). Wear applies to an
        /// instance only (uid ≠ 0), as on the server.
        /// </summary>
        public static WeaponDef Fold(Defs defs, string item, int quality, int dur, int durMax, long uid, IList<FittedMod> mods, string ammo)
        {
            WeaponDef def = defs?.Item(item)?.Weapon;
            if (def == null) return null;
            WeaponDef w = def.Clone();
            w.Damage = ScaleByQuality(w.Damage, quality);
            if (uid != 0)
            {
                double k = WearMult(dur, durMax);
                w.SpreadBase *= k;
                w.SpreadMax *= k;
                w.SpreadPerShot *= k;
                w.RecoilV *= k;
                w.RecoilH *= k;
            }
            ApplyAttachments(w, defs, mods);
            ApplyAmmo(w, defs, ammo);
            return w;
        }

        /// <summary>sim.ApplyMod (Phase 13, additive, on top of the fold): in place.</summary>
        public static WeaponDef ApplyMod(WeaponDef w, ModDef m)
        {
            if (w == null || m == null) return w;
            w.Damage += m.Damage;
            w.Magazine += m.Magazine;
            w.MaxRange += m.MaxRange;
            w.FalloffStart += m.FalloffStart;
            w.FalloffEnd += m.FalloffEnd;
            return w;
        }

        /// <summary>The weapon item's attachment slots (none for a non-weapon).</summary>
        public static IReadOnlyList<string> SlotsOf(Defs defs, string item)
        {
            ItemDef it = defs?.Item(item);
            if (it?.Weapon == null || it.Slots == null) return Array.Empty<string>();
            return it.Slots;
        }

        /// <summary>Would attachment `attach` fit weapon `weapon` in `slot` (server FitAttachment's def checks)?</summary>
        public static bool Fits(Defs defs, string weapon, string slot, string attach)
        {
            ItemDef w = defs?.Item(weapon), a = defs?.Item(attach);
            if (w?.Weapon == null || a?.Attach == null) return false;
            return w.Slots != null && w.Slots.Contains(slot) && a.Attach.Slot == slot && a.Attach.Fits != null && a.Attach.Fits.Contains(w.Weapon.Family ?? "");
        }

        /// <summary>
        /// The `equipped` event's Phase 32 tail: data = item[\0skin][\x01id,id,...].
        /// Returns the item part (still carrying any \0skin) and the fitted
        /// attachment ids in slot order (empty when none).
        /// </summary>
        public static string SplitFitted(string data, out string[] fitted)
        {
            data ??= "";
            int t = data.IndexOf('\x01');
            if (t < 0) { fitted = Array.Empty<string>(); return data; }
            fitted = data.Substring(t + 1).Split(',', StringSplitOptions.RemoveEmptyEntries);
            return data.Substring(0, t);
        }

        /// <summary>The slot an attachment item goes in ("" when not an attachment).</summary>
        public static string SlotOfAttachment(Defs defs, string attach) => defs?.Item(attach)?.Attach?.Slot ?? "";
    }
}
