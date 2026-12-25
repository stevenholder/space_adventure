// Phase 23: placeable stations. StructureRules is the engine-free part (cmd
// bodies, result parsing) the -selftest pins; ChestView is the chest panel —
// the bag grid beside the chest grid, a whole stack moving across on a drag
// or a right-click. DUMB like the other panels: it hands finished cmd bytes
// to Send; Boot feeds it the chest stacks from each chest_put/chest_take
// result and closes it when you walk away.

using System;
using System.Collections.Generic;
using Godot;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>Phase 23's wire bodies and result shapes, kept out of the views.</summary>
    public static class StructureRules
    {
        /// <summary>A chest holds 20 stacks (GDD "Chest").</summary>
        public const int ChestSlots = 20;

        /// <summary>Hold F this long on your own structure and it is a pick-up, not a use.</summary>
        public const double HoldSeconds = 0.35;

        public static string PlaceBody(string item) => JsonConvert.SerializeObject(new { item = item ?? "" });

        public static byte[] PlaceCmd(ushort seq, string item)
        {
            LastPlaceItem = item ?? "";
            return Encode.Cmd(seq, Op.Place, PlaceBody(item));
        }

        /// <summary>Phase 24: the item the last place cmd named, so its refusal can be worded for a site.</summary>
        public static string LastPlaceItem = "";

        /// <summary>`chest_put` / `chest_take`: {"structure","item","qty"}.</summary>
        public static string MoveBody(uint structure, string item, int qty) =>
            JsonConvert.SerializeObject(new { structure, item = item ?? "", qty });

        /// <summary>A whole stack, bag -> chest (put) or chest -> bag (take).</summary>
        public static byte[] MoveCmd(ushort seq, bool put, uint structure, string item, int qty) =>
            Encode.Cmd(seq, put ? Op.ChestPut : Op.ChestTake, MoveBody(structure, item, qty));

        /// <summary>Phase 29: one instance across, by uid: {"structure","uid"}.</summary>
        public static string MoveBody(uint structure, long uid) => JsonConvert.SerializeObject(new { structure, uid });

        /// <summary>A bag or chest slot across: an instance by uid, a stack whole (Phase 33: that stack's grade).</summary>
        public static byte[] MoveCmd(ushort seq, bool put, uint structure, ItemStack st) => MoveCmd(seq, put, structure, st, "");

        /// <summary>
        /// Phase 33: the same onto a machine's buffer — side "in" / "out"
        /// ("" = a chest, or the op's default buffer).
        /// </summary>
        public static byte[] MoveCmd(ushort seq, bool put, uint structure, ItemStack st, string side)
        {
            ushort op = put ? Op.ChestPut : Op.ChestTake;
            if (st.IsInstance)
                return Encode.Cmd(seq, op, string.IsNullOrEmpty(side) ? MoveBody(structure, st.uid)
                    : JsonConvert.SerializeObject(new { structure, uid = st.uid, side }));
            if (st.grade <= 0 && string.IsNullOrEmpty(side)) return MoveCmd(seq, put, structure, st.item, st.qty);
            return Encode.Cmd(seq, op, GradeRules.MoveBody(structure, st.item, st.qty, st.grade, side));
        }

        /// <summary>
        /// Opening the panel asks for the contents. The contract has no list
        /// op; this is a `chest_take` of nothing (qty 0), which the server
        /// answers with both inventories. INTEGRATION: confirm with server.
        /// </summary>
        public static byte[] PeekCmd(ushort seq, uint structure) =>
            Encode.Cmd(seq, Op.ChestTake, MoveBody(structure, "", 0));

        public static string PickUpBody(uint structure) => JsonConvert.SerializeObject(new { structure });

        public static byte[] PickUpCmd(ushort seq, uint structure) => Encode.Cmd(seq, Op.PickUp, PickUpBody(structure));

        /// <summary>The `chest` array of a chest_put/chest_take body; null when absent or unreadable.</summary>
        public static List<ItemStack> ParseChest(string body)
        {
            try
            {
                var o = JObject.Parse(string.IsNullOrEmpty(body) ? "{}" : body);
                if (o["chest"] is not JArray a) return null;
                var list = new List<ItemStack>();
                foreach (JToken t in a)
                {
                    // Phase 29: an instance keeps its uid / quality / maker / skin.
                    ItemStack st = t.ToObject<ItemStack>();
                    if (st != null && !string.IsNullOrEmpty(st.item) && st.qty > 0) list.Add(st);
                }
                return list;
            }
            catch (JsonException) { }
            catch (FormatException) { }
            catch (InvalidCastException) { }
            catch (ArgumentException) { }
            return null;
        }

        /// <summary>The pick-up channel's length from its reply ({"seconds"}); 1.5 when absent.</summary>
        public static double PickUpSeconds(string body)
        {
            try { return (double?)JObject.Parse(string.IsNullOrEmpty(body) ? "{}" : body)["seconds"] ?? 1.5; }
            catch (JsonException) { }
            catch (FormatException) { }
            catch (InvalidCastException) { }
            catch (ArgumentException) { }
            return 1.5;
        }

        /// <summary>pick_up_end: {structure, ok, inventory} or {structure, ok:false, reason}. Fails soft.</summary>
        public static (uint Structure, bool Ok, string Reason) ParsePickUpEnd(string json)
        {
            try
            {
                var o = JObject.Parse(string.IsNullOrEmpty(json) ? "{}" : json);
                return ((uint?)o["structure"] ?? 0, (bool?)o["ok"] ?? false, (string)o["reason"] ?? "");
            }
            catch (JsonException) { }
            catch (FormatException) { }
            catch (InvalidCastException) { }
            catch (ArgumentException) { }
            catch (OverflowException) { }
            return (0, false, "");
        }
    }

    /// <summary>The chest: BAG grid left, CHEST grid right; drag or right-click moves a stack across.</summary>
    public sealed class ChestView : ModalView
    {
        /// <summary>The chest's entity id; Boot sets it before Show.</summary>
        public uint Chest;
        /// <summary>Its contents as the last result said; null until one arrives.</summary>
        public List<ItemStack> Stacks;
        /// <summary>A refusal or notice line from Boot.</summary>
        public string Status = "";
        /// <summary>Phase 30: a vehicle's cargo hold in kg (0 = a chest). The same panel, titled CARGO, counted in kg.</summary>
        public double HoldCap;
        /// <summary>Phase 31: a dropped bag (take only: chest_put is refused) or the bank (60 slots); the title replaces CHEST.</summary>
        public bool TakeOnly;
        public int Slots = StructureRules.ChestSlots;
        public string Title = "";

        private readonly Character _character;
        private readonly Icons _icons;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        public ChestView(Control root, Character character, Icons icons, Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Chest", 2 * (5 * (ItemSlot.Cell + 6)) + 48, 0.18f, 0.5f)
        {
            _character = character;
            _icons = icons;
            _nextSeq = nextSeq;
            _send = send;
        }

        /// <summary>Opens on a chest: clears the old contents and asks for these.</summary>
        public void OpenOn(uint chest, double holdCap = 0, string title = null, int slots = 0, bool takeOnly = false)
        {
            Chest = chest;
            HoldCap = holdCap;
            Title = title ?? "";
            Slots = slots > 0 ? slots : StructureRules.ChestSlots;
            TakeOnly = takeOnly;
            SetTitle(Title != "" ? Title : holdCap > 0 ? "Cargo" : "Chest");
            Stacks = null;
            Status = "";
            Show(true);
            OpenLocker?.Invoke();
            if (chest != 0) _send(StructureRules.PeekCmd(_nextSeq(), chest)); // 0: a rig's local panel, nothing to ask
        }

        /// <summary>A result's chest array; redraws when open.</summary>
        public void OnChest(List<ItemStack> stacks)
        {
            if (stacks == null) return;
            Stacks = stacks;
            if (Open) Rebuild();
        }

        /// <summary>Sends one whole stack across; true when a cmd went out.</summary>
        public bool Move(bool put, string item, int qty)
        {
            if (put && TakeOnly) return false;
            if (Chest == 0 || string.IsNullOrEmpty(item) || qty <= 0) return false;
            _send(StructureRules.MoveCmd(_nextSeq(), put, Chest, item, qty));
            return true;
        }

        /// <summary>Phase 29: sends that very slot across — an instance by uid.</summary>
        public bool Move(bool put, ItemStack st)
        {
            if (st == null) return false;
            if (Chest == 0 || (put && TakeOnly) || string.IsNullOrEmpty(st.item) || st.qty <= 0) return false;
            _send(StructureRules.MoveCmd(_nextSeq(), put, Chest, st));
            return true;
        }

        public System.Action OpenLocker;
        private bool _inLocker;
        public override bool Open => _inLocker || base.Open;

        public override void Show(bool on)
        {
            if (OpenLocker == null) { base.Show(on); return; }
            _inLocker = on;
        }

        public override void Rebuild()
        {
            if (!_inLocker) base.Rebuild();
        }

        public string Capacity => Stacks == null ? "…" : HoldCap > 0 ? $"{KgOf(Stacks):0.#} / {HoldCap:0} kg"
            : TakeOnly ? $"{Stacks.Count} left" : $"{Stacks.Count} / {Slots}";

        protected override void Fill(VBoxContainer body)
        {
            var cols = Styles.Row(24);
            cols.AddChild(Column("BAG", $"{_character.UsedSlots} / {Character.InventorySlots}  ·  {_character.Gear.Kg:0.#} / {_character.Gear.Cap:0.#} kg", "bag", BagStacks(), Character.InventorySlots));
            // Phase 31: a bag shows what it holds (no cap of its own); the bank is 60 slots, ten across.
            // ponytail: the bag and bank are the chest panel with a title, not panels of their own.
            int slots = TakeOnly ? Math.Max(Stacks?.Count ?? 0, 5) : Slots;
            cols.AddChild(Column(Title != "" ? Title.ToUpperInvariant() : HoldCap > 0 ? "CARGO" : "CHEST", Stacks == null ? "…"
                : HoldCap > 0 ? $"{KgOf(Stacks):0.#} / {HoldCap:0} kg" : TakeOnly ? $"{Stacks.Count} left" : $"{Stacks.Count} / {Slots}", "chest",
                Stacks ?? new List<ItemStack>(), slots, Slots > StructureRules.ChestSlots ? 10 : 5));
            body.AddChild(cols);
            body.AddChild(Styles.Gap(4));
            if (!string.IsNullOrEmpty(Status)) Line(body, Status, Styles.Amber, 12);
            Line(body, TakeOnly ? "right-click or drag takes a stack  ·  nothing goes back in  ·  F or walking away closes"
                : "drag or right-click moves a whole stack or one item  ·  F or walking away closes", Styles.Dust, 11);
        }

        /// <summary>Phase 30: what stacks weigh (item weight × qty), as the server's sim.StacksKg.</summary>
        private double KgOf(List<ItemStack> stacks)
        {
            double kg = 0;
            foreach (ItemStack st in stacks) kg += (_character.Defs.Item(st.item)?.Weight ?? 0) * Math.Max(st.qty, 1);
            return kg;
        }

        /// <summary>The bag as the backpack shows it: the worn copy is on the doll, not here.</summary>
        private List<ItemStack> BagStacks() => GradeRules.BagShown(_character); // Phase 33: keeps grades

        private Control Column(string title, string count, string pool, List<ItemStack> stacks, int slots, int across = 5)
        {
            var col = Styles.Column(4);
            var head = Styles.Row(8);
            head.AddChild(Styles.Grow(Styles.Display_(title, 14, Styles.Cream)));
            head.AddChild(Styles.Display_(count, 12, Styles.Dust));
            col.AddChild(head);
            var grid = new GridContainer { Columns = across };
            grid.AddThemeConstantOverride("h_separation", 6);
            grid.AddThemeConstantOverride("v_separation", 6);
            bool put = pool == "bag"; // a bag stack goes INTO the chest
            for (int i = 0; i < slots; i++)
            {
                var cell = new ItemSlot { Defs = _character.Defs, Icons = _icons, Pool = pool };
                ItemStack st = i < stacks.Count ? stacks[i] : null;
                if (st != null) cell.Set(st);
                cell.OnAlt = () => Move(put, st); // Move refuses a put into a bag (TakeOnly)
                // A drop lands on the OTHER grid: dropped on the chest = put.
                // The cell's item is a display id; the stack's own (base) id goes on the wire.
                cell.OnDropStack = (dropped, n, uid, grade, _) => Move(!put, uid != 0
                    ? new ItemStack { item = dropped, qty = 1, uid = uid }
                    : new ItemStack { item = _character.Defs.BaseId(dropped), qty = n, grade = grade });
                grid.AddChild(cell);
            }
            col.AddChild(grid);
            return col;
        }
    }
}
