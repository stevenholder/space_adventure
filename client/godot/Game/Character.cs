// Bags (B) and the character sheet (C).
//
// Both panels, the shop, and the HUD all want the same three facts — credits,
// what you are carrying, what you are holding — so they are kept HERE, once,
// and everything reads them from this object. The alternative is each panel
// parsing its own copy out of whatever cmd_result it happened to see, which is
// how two views of the same thing start disagreeing.
//
// The state is refreshed by the `inventory` cmd, which returns all of it in
// one reply. The equipped weapon is the exception: it arrives on the
// `equipped` event instead, because the server broadcasts that on every change
// and replays it at join, so it is already correct without asking.

using System;
using SpaceAdventure.Net;
using Newtonsoft.Json;

namespace SpaceAdventure.Game
{
    /// <summary>Phase 30: one zone of the `gear` event — the best piece covering it, as worn.</summary>
    public sealed class GearZone
    {
        [JsonProperty("class")] public double Class;
        [JsonProperty("resist")] public System.Collections.Generic.Dictionary<string, double> Resist;
        [JsonProperty("item")] public string Item = "";
        [JsonProperty("uid")] public long Uid;
        [JsonProperty("slot")] public string Slot = "";
    }

    /// <summary>
    /// Phase 30 `gear` event (PROTOCOL 0x0014): what you carry against your
    /// capacity, the load state the movement sim reads, the heaviest worn
    /// weight class's sprint multiplier, and the protection per body zone.
    /// The server computes all of it; the client only shows it and predicts
    /// with load and sprint.
    /// </summary>
    public sealed class GearState
    {
        [JsonProperty("kg")] public double Kg;
        [JsonProperty("cap")] public double Cap = 40;
        [JsonProperty("load")] public int Load;
        [JsonProperty("sprint")] public double Sprint = 1;
        [JsonProperty("heaviest")] public string Heaviest = "";
        [JsonProperty("zones")] public System.Collections.Generic.Dictionary<string, GearZone> Zones =
            new System.Collections.Generic.Dictionary<string, GearZone>();

        /// <summary>Fails soft: an unreadable body is null.</summary>
        public static GearState Parse(string json)
        {
            try { return JsonConvert.DeserializeObject<GearState>(string.IsNullOrEmpty(json) ? "{}" : json); }
            catch (JsonException) { return null; }
        }

        public GearZone Zone(string z) => Zones != null && Zones.TryGetValue(z, out GearZone g) && g != null ? g : new GearZone();
    }

    /// <summary>Credits, inventory and equipment: one copy, read by everything.</summary>
    public sealed class Character
    {
        /// <summary>Phase 30: the last `gear` event; a fresh body until one arrives.</summary>
        public GearState Gear { get; private set; } = new GearState();

        /// <summary>Phase 30: takes a `gear` event — the carry/zone state, and the bag and worn map it carries.</summary>
        public void OnGear(string json)
        {
            GearState g = GearState.Parse(json);
            if (g == null) return;
            Gear = g;
            OnWallet(json);
        }

        /// <summary>items.json inv_slots.</summary>
        public const int InventorySlots = 20;

        public int Credits { get; private set; } = -1;
        public ItemStack[] Inventory { get; private set; }

        /// <summary>
        /// Every worn slot, slot → DISPLAY id (Phase 11.7; Phase 29: `item.skin`
        /// when skinned, Defs.DisplayId) — what renders and what defs look up.
        /// The instance itself is <see cref="EquippedInst"/>.
        /// </summary>
        public readonly System.Collections.Generic.Dictionary<string, string> Equipped =
            new System.Collections.Generic.Dictionary<string, string>();

        /// <summary>Phase 29: every worn slot, slot → the instance (or {item, qty 1} for a stackable mod). The server's map, verbatim.</summary>
        public readonly System.Collections.Generic.Dictionary<string, ItemStack> EquippedInst =
            new System.Collections.Generic.Dictionary<string, ItemStack>();

        /// <summary>The weapon in hand: the primary slot, the one slot the rig and HUD care about.</summary>
        public string Primary
        {
            get => Equipped.TryGetValue("primary", out string p) ? p : "";
            set { if (string.IsNullOrEmpty(value)) Equipped.Remove("primary"); else Equipped["primary"] = value; DropStaleInst("primary"); }
        }

        /// <summary>The hand weapon (slot melee), or "".</summary>
        public string Melee => Worn("melee");

        /// <summary>Tab's choice: the melee weapon in hand rather than the gun.</summary>
        public bool WieldMelee { get; set; }

        /// <summary>
        /// What is in the hand: the melee weapon when asked for (or no gun is
        /// worn), else the gun. The server's heldItem, mirrored.
        /// </summary>
        public string Held =>
            WieldMelee && Melee != "" ? Melee : Primary != "" ? Primary : Melee;

        /// <summary>The `wield` cmd: which weapon goes in the hand.</summary>
        public static byte[] WieldCmd(ushort seq, bool melee) =>
            Encode.Cmd(seq, Op.Wield, melee ? "{\"slot\":\"melee\"}" : "{\"slot\":\"primary\"}");

        /// <summary>
        /// Our own `equipped` event: what the server says we hold. A melee
        /// item means the melee hand; anything else is the gun (and is the
        /// join replay's only word on it before the inventory arrives).
        /// </summary>
        public void OnHeld(string item)
        {
            if (!string.IsNullOrEmpty(item) && Defs.Item(item)?.Melee != null)
            {
                Equipped["melee"] = item;
                DropStaleInst("melee");
                WieldMelee = true;
                return;
            }
            WieldMelee = false;
            if (!string.IsNullOrEmpty(item)) Primary = item;
        }

        /// <summary>An event changed a slot's display id: the instance there is no longer known until the next worn map.</summary>
        private void DropStaleInst(string slot)
        {
            if (EquippedInst.TryGetValue(slot, out ItemStack st) && (!Equipped.TryGetValue(slot, out string shown) || st.Display != shown))
                EquippedInst.Remove(slot);
        }

        /// <summary>Phase 21: our own `skin` / `suit` palette ids, from the `worn` frames ("" = as baked).</summary>
        public string Skin { get; set; } = "";
        public string Hair { get; set; } = "";
        public string Suit { get; set; } = "";
        /// <summary>The body in play and its name (the select's row; a guest or rig keeps the defaults). The sheet's doll wears this.</summary>
        public string Body { get; set; } = "char.player";
        public string Name { get; set; } = "";

        /// <summary>The item worn in a slot, or "".</summary>
        public string Worn(string slot) => Equipped.TryGetValue(slot, out string p) ? p : "";

        /// <summary>Which slot holds this item (base or display id), or "".</summary>
        public string SlotHolding(string item)
        {
            foreach (var kv in EquippedInst) if (kv.Value.item == item) return kv.Key;
            foreach (var kv in Equipped) if (kv.Value == item) return kv.Key;
            return "";
        }

        /// <summary>
        /// Phase 29: which slot wears this bag slot, or "". An instance by uid
        /// (two identical rifles: only the worn one answers); a stack by id.
        /// </summary>
        public string SlotHolding(ItemStack st)
        {
            if (st == null) return "";
            if (!st.IsInstance) return SlotHolding(st.item);
            foreach (var kv in EquippedInst) if (kv.Value.uid == st.uid) return kv.Key;
            return "";
        }

        /// <summary>The first carried instance of item (base or display id) not worn, else the first worn one; null for a stackable or none.</summary>
        public ItemStack Unworn(string item)
        {
            ItemStack worn = null;
            if (Inventory != null)
                foreach (var st in Inventory)
                {
                    if (!st.IsInstance || (st.item != item && st.Display != item)) continue;
                    if (SlotHolding(st) == "") return st;
                    worn ??= st;
                }
            return worn;
        }

        /// <summary>
        /// The bag as the panels draw it: every slot not on the body. A worn
        /// instance is on the doll; a stack shows one less per slot wearing it.
        /// </summary>
        public System.Collections.Generic.List<ItemStack> BagShown()
        {
            var shown = new System.Collections.Generic.List<ItemStack>();
            if (Inventory == null) return shown;
            foreach (var st in Inventory)
            {
                if (st.IsInstance) { if (SlotHolding(st) == "") shown.Add(st); continue; }
                int qty = st.qty;
                foreach (var kv in EquippedInst) if (!kv.Value.IsInstance && kv.Value.item == st.item) qty--;
                if (qty > 0) shown.Add(new ItemStack { item = st.item, qty = qty, skin = st.skin });
            }
            return shown;
        }

        /// <summary>The `defs` blob, for names and slots.</summary>
        public Defs Defs { get; set; } = Defs.Empty;

        public ushort Health { get; set; }

        public int UsedSlots => Inventory?.Length ?? 0;

        /// <summary>How many of an item (base id) the bag holds (Phase 13: hotbar counts); an instance counts 1.</summary>
        public int Count(string item)
        {
            int n = 0;
            if (Inventory != null) foreach (var st in Inventory) if (st.item == item) n += st.IsInstance ? 1 : st.qty;
            return n;
        }

        /// <summary>Phase 13: the `use` cmd for a consumable or a worn ability.</summary>
        public static byte[] UseCmd(ushort seq, string item) => Encode.Cmd(seq, Op.Use, $"{{\"item\":\"{item}\"}}");

        /// <summary>Rounds in the magazine, and carried ammunition.</summary>
        public int Magazine { get; private set; } = -1;
        public int Reserve { get; private set; } = -1;

        /// <summary>Sends a reload. The server moves carried ammo into the magazine.</summary>
        public static byte[] ReloadCmd(ushort seq) => Encode.Cmd(seq, Op.Reload, "{}");

        /// <summary>Takes the magazine and reserve out of a reload result.</summary>
        public void OnReload(string body)
        {
            var a = JsonConvert.DeserializeObject<AmmoResult>(body);
            if (a == null) return;
            Magazine = a.magazine;
            Reserve = a.reserve;
            LastReloadTime = a.reload_time;
        }

        /// <summary>
        /// One round left the magazine. Driven by our own `shot_fired`, not by
        /// the trigger: the server drops shots for cadence, an empty magazine
        /// or no weapon, and counting trigger pulls would drift below the real
        /// count every time it did.
        /// </summary>
        public void OnShotFired()
        {
            if (Magazine > 0) Magazine--;
        }

        /// <summary>Asks the server for credits and inventory.</summary>
        public static byte[] RefreshCmd(ushort seq) => Encode.Cmd(seq, Op.Inventory, "{}");

        /// <summary>The item an equip was last requested for, pending its result.</summary>

        /// <summary>
        /// Builds an equip cmd. A unique item (base or display id) goes as
        /// its first unworn instance's uid; "" is the unequip.
        /// </summary>
        public byte[] EquipCmd(ushort seq, string slot, string item)
        {
            ItemStack inst = string.IsNullOrEmpty(item) ? null : Unworn(item);
            if (inst != null) return EquipCmd(seq, slot, inst);
            return Encode.Cmd(seq, Op.Equip, $"{{\"slot\":\"{slot}\",\"item\":\"{Defs.BaseId(item)}\"}}");
        }

        /// <summary>Phase 29: equip that very bag slot — an instance by uid.</summary>
        public byte[] EquipCmd(ushort seq, string slot, ItemStack st)
        {
            if (st == null || !st.IsInstance) return EquipCmd(seq, slot, st?.item ?? "");
            return Encode.Cmd(seq, Op.Equip, $"{{\"slot\":\"{slot}\",\"uid\":{st.uid}}}");
        }

        /// <summary>Phase 29: drop a bag slot 2 m ahead as loot — an instance by uid, a stack by item and qty.</summary>
        public static byte[] DropCmd(ushort seq, ItemStack st, int qty)
        {
            if (st.IsInstance) return Encode.Cmd(seq, Op.Drop, $"{{\"uid\":{st.uid}}}");
            return Encode.Cmd(seq, Op.Drop, $"{{\"item\":\"{st.item}\",\"qty\":{qty}}}");
        }

        /// <summary>
        /// Applies an accepted equip.
        ///
        /// The `equipped` event cannot carry this on its own: the server
        /// broadcasts on CHANGE, so equipping what you already have equipped
        /// is correctly silent — and that is exactly the case where a client
        /// that never learned the state has no other way to find out. An
        /// accepted result is the server agreeing, so it counts.
        /// </summary>
        /// <summary>An empty item clears the slot (PROTOCOL: equip).</summary>
        public byte[] UnequipCmd(ushort seq, string slot) => EquipCmd(seq, slot, "");

        /// <summary>The equip result carries the whole worn map; take it verbatim.</summary>
        public void OnEquipResult(string body)
        {
            var r = JsonConvert.DeserializeObject<WalletResult>(body ?? "");
            if (r?.equipped == null) return;
            string before = Primary;
            long beforeUid = EquippedInst.TryGetValue("primary", out ItemStack p) ? p.uid : 0;
            TakeEquipped(r.equipped);
            long afterUid = EquippedInst.TryGetValue("primary", out p) ? p.uid : 0;
            if (Primary != before || afterUid != beforeUid) Magazine = -1; // a new gun: full on its first shot
            SyncAmmo();
        }

        /// <summary>The server's worn map: instances verbatim, and their display ids for everything that renders.</summary>
        private void TakeEquipped(System.Collections.Generic.Dictionary<string, ItemStack> equipped)
        {
            Equipped.Clear();
            EquippedInst.Clear();
            foreach (var kv in equipped)
            {
                if (kv.Value == null || string.IsNullOrEmpty(kv.Value.item)) continue;
                EquippedInst[kv.Key] = kv.Value;
                Equipped[kv.Key] = kv.Value.Display;
            }
        }

        /// <summary>
        /// Takes credits and inventory out of any reply that carries them —
        /// `inventory` and `shop_buy` both do.
        /// </summary>
        public void OnWallet(string body)
        {
            var w = JsonConvert.DeserializeObject<WalletResult>(body);
            if (w == null) return;
            if (w.credits >= 0) Credits = w.credits; // a craft reply carries no credits
            if (w.inventory != null) Inventory = w.inventory;
            if (w.equipped != null) TakeEquipped(w.equipped);
            SyncAmmo();
        }

        /// <summary>
        /// The ammo box from the bag: the reserve is the carried ammo, and a
        /// magazine the server has not reported yet (join, or an equip) is
        /// full — the server hands a freshly equipped weapon a full magazine
        /// on its first shot (fireLocked), so this is the number it will use.
        /// </summary>
        public void SyncAmmo()
        {
            ItemDef weapon = Defs.Item(Primary);
            if (weapon?.Weapon == null) { Magazine = -1; Reserve = -1; return; }
            // Phase 32: the folded table (attachments' magazine, the loaded
            // ammo type); a special type starts empty (server switchMagazine).
            WeaponDef pw = PrimaryWeapon ?? weapon.Weapon;
            Reserve = Count(pw.AmmoItem);
            if (Magazine < 0) Magazine = pw.AmmoItem != weapon.Weapon.AmmoItem ? 0 : pw.Magazine;
        }

        // ---- Phase 32: the worn gun's effective numbers (WeaponFold) --------

        private string _foldKey;
        private WeaponDef _folded;

        /// <summary>An instance's fitted attachments as the fold reads them.</summary>
        public static System.Collections.Generic.List<FittedMod> ModsOf(ItemStack st)
        {
            var l = new System.Collections.Generic.List<FittedMod>();
            if (st?.mods != null) foreach (ItemStack m in st.mods) if (m != null) l.Add(new FittedMod(m.item, m.quality, m.slot));
            return l;
        }

        /// <summary>The fitted attachment ids of an instance, in slot order (the `equipped` tail's order).</summary>
        public static string[] FittedIds(ItemStack st)
        {
            var ids = new System.Collections.Generic.List<string>();
            if (st?.mods != null)
                foreach (string slot in WeaponFold.AttachSlots)
                    foreach (ItemStack m in st.mods) if (m != null && m.slot == slot) { ids.Add(m.item); break; }
            return ids.ToArray();
        }

        /// <summary>An instance's effective weapon (server sim.FoldWeapon), or null; withMod adds the worn Phase 13 mod (sim.WeaponWith).</summary>
        public WeaponDef Fold(ItemStack st, bool withMod = false)
        {
            if (st == null) return null;
            WeaponDef w = WeaponFold.Fold(Defs, st.item, st.quality, st.dur, st.dur_max, st.uid, ModsOf(st), st.ammo);
            return withMod ? WeaponFold.ApplyMod(w, Defs.Item(Worn("mod"))?.Mod) : w;
        }

        /// <summary>The worn gun's instance (the server's worn map), or the first carried one of the primary's id.</summary>
        public ItemStack PrimaryInst =>
            EquippedInst.TryGetValue("primary", out ItemStack p) && p != null ? p : string.IsNullOrEmpty(Primary) ? null : Unworn(Primary);

        /// <summary>
        /// The primary's effective weapon table, attachments, ammo and the
        /// worn mod in (what the cone, recoil, ADS and reload read); the def's
        /// when no instance is known yet. Cached on what it folds.
        /// </summary>
        public WeaponDef PrimaryWeapon
        {
            get
            {
                ItemStack st = PrimaryInst;
                ItemDef def = Defs.Item(Primary);
                if (def?.Weapon == null) return null;
                if (st == null) return def.Weapon;
                var key = new System.Text.StringBuilder($"{st.item}|{st.quality}|{st.dur}|{st.dur_max}|{st.uid}|{st.ammo}|{Worn("mod")}");
                if (st.mods != null) foreach (ItemStack m in st.mods) key.Append($"|{m?.item}:{m?.quality}:{m?.slot}");
                string k = key.ToString();
                if (k != _foldKey || !ReferenceEquals(_foldDefs, Defs)) { _foldKey = k; _foldDefs = Defs; _folded = Fold(st, withMod: true) ?? def.Weapon; }
                return _folded;
            }
        }
        private Defs _foldDefs;

        /// <summary>The effective weapon of whatever is in the hand: the primary's fold, else the def's.</summary>
        public WeaponDef HeldWeapon => Held == Primary ? PrimaryWeapon : Defs.Item(Held)?.Weapon;

        /// <summary>Phase 32 op 0x0022: fit bag attachment `attach` into `slot` of bag weapon `weapon`.</summary>
        public static byte[] ModCmd(ushort seq, long weapon, string slot, long attach) =>
            Encode.Cmd(seq, Op.Mod, $"{{\"weapon\":{weapon},\"slot\":\"{slot}\",\"attach\":{attach}}}");

        /// <summary>Phase 32 op 0x0022: strip what is fitted in `slot` back into the bag.</summary>
        public static byte[] StripCmd(ushort seq, long weapon, string slot) =>
            Encode.Cmd(seq, Op.Mod, $"{{\"weapon\":{weapon},\"slot\":\"{slot}\",\"strip\":true}}");

        /// <summary>Phase 32 op 0x0023: the ammo type the weapon loads (next reload).</summary>
        public static byte[] AmmoCmd(ushort seq, long weapon, string type) =>
            Encode.Cmd(seq, Op.Ammo, $"{{\"weapon\":{weapon},\"type\":\"{type}\"}}");

        /// <summary>A mod / ammo reply: the bag and worn map, like an equip's; the held gun's switched ammo type empties its magazine (the server unloads it).</summary>
        public void OnModResult(string body, bool ammoSwitch)
        {
            OnWallet(body);
            if (ammoSwitch) Magazine = 0;
        }

        /// <summary>Phase 32: the reload reply's effective reload_time (0 when an older server leaves it out).</summary>
        public double LastReloadTime { get; private set; }

    }
}
