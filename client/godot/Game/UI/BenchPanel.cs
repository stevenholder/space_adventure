// The station panel (Phase 12's workbench, Phase 22's forge): the recipes
// made at this station's kind, through the shared CraftList. DUMB like the
// other panels: it reads Character and SkillSheet, and hands finished
// `craft` cmd bytes to Send. Boot owns the station's entity id, its kind and
// the refusal line, and sets them before Show.

using System;
using Godot;

namespace SpaceAdventure.Game.UI
{
    /// <summary>A station: its recipe cards with skill, level, seconds, have/need, QTY and CRAFT.</summary>
    public sealed class BenchView : ModalView
    {
        /// <summary>The station NPC's entity id; Boot sets it before Show.</summary>
        public uint Bench;
        /// <summary>"bench", "forge" or (Phase 24) "dock": which recipes this station makes.</summary>
        public string Station = "bench";
        /// <summary>A refusal or notice line from Boot; shown at the bottom when non-empty.</summary>
        public string Status = "";

        public readonly CraftList List;
        /// <summary>Phase 30: the REPAIR tab (benches only) instead of the recipes.</summary>
        public bool RepairTab;
        private readonly SkillSheet _skills;
        private readonly Character _character;
        private readonly Icons _icons;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        public BenchView(Control root, Character character, SkillSheet skills, Icons icons,
            Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Workbench", 890, 0.10f, category: "W O R K S H O P    /    PRODUCTION")
        {
            _skills = skills;
            _character = character;
            _icons = icons;
            _nextSeq = nextSeq;
            _send = send;
            List = new CraftList(character, skills, icons, nextSeq, send);
            // Phase 12 kept the panel open on CRAFT; so does this — the bar
            // runs under it and the counts redraw as units land.
            List.Crafted = (r, qty) => { Status = Queues ? "" : "working…"; Rebuild(); };
        }

        /// <summary>#475: what this pilot has in a station kind's table; Boot sets it.</summary>
        internal Func<string, BenchOrder> Table;
        /// <summary>Benches and forges work through a queue and keep what they made; a dock builds while you stand there.</summary>
        private bool Queues => Station is "bench" or "forge";
        /// <summary>Everything finished, into the bag; the queue keeps running.</summary>
        public void TakeAll() => _send(Net.Encode.Cmd(_nextSeq(), Net.Op.Craft, $"{{\"npc\":{Bench},\"collect\":true}}"));

        /// <summary>The rig's press: CRAFT on a recipe's row.</summary>
        public bool Press(string recipe, out string why) => List.Press(Bench, recipe, out why);

        /// <summary>The panel's title for a station kind.</summary>
        public static string TitleOf(string station) => station switch
        {
            "forge" => "Forge",
            "dock" => "Dock",
            _ => "Workbench",
        };

        /// <summary>`repair` (PROTOCOL 0x001D): {"uid","station"}.</summary>
        public static byte[] RepairCmd(ushort seq, long uid, uint station) =>
            Net.Encode.Cmd(seq, Net.Op.Repair, Newtonsoft.Json.JsonConvert.SerializeObject(new { uid, station }));

        /// <summary>What a repair of st costs (server sim.RepairCost): its repair material × the wear, rounded up.</summary>
        public static (string Item, int Qty) RepairCost(Net.ItemDef def, ItemStack st)
        {
            Net.ItemQtyDef mat = RepairMaterial(def, st);
            if (mat == null || st == null || !st.IsInstance || st.dur_max <= 0 || st.dur >= st.dur_max) return ("", 0);
            double worn = (double)(st.dur_max - st.dur) / st.dur_max;
            return (mat.Item, Math.Max(1, (int)Math.Ceiling(mat.Qty * worn)));
        }

        /// <summary>
        /// Server sim.RepairMaterial (loop polish 2): vendor starter gear and
        /// Crude/Standard instances (quality ≤ 40) patch with scrap; the rest
        /// with the item's own material (steel plate for most metal).
        /// </summary>
        public static Net.ItemQtyDef RepairMaterial(Net.ItemDef def, ItemStack st)
        {
            if (def?.Repair == null) return null;
            if (def.RepairBasic != null && (def.Vendor || (st != null && st.quality > 0 && st.quality <= 40))) return def.RepairBasic;
            return def.Repair;
        }

        /// <summary>The rig's press: REPAIR on the first damaged item; false with why when there is none.</summary>
        public bool PressRepair(out string why)
        {
            foreach (ItemStack st in _character.Inventory ?? Array.Empty<ItemStack>())
                if (RepairCost(_character.Defs.Item(st.item), st).Qty > 0) { _send(RepairCmd(_nextSeq(), st.uid, Bench)); why = ""; return true; }
            why = "nothing to repair";
            return false;
        }

        /// <summary>The repair row's cost line: what it needs, what you have, and where scrap comes from when short.</summary>
        public static string RepairLine(string matName, int qty, int have, bool scrap) =>
            $"needs {qty} {matName}  ·  you have {have}" + (have >= qty ? "" : scrap ? "  ·  pull scrap off any wreck (F)" : "  ·  make it at a forge");

        private void FillRepair(VBoxContainer body)
        {
            Line(body, "Repair permanently lowers maximum durability by 3% (minimum 1 point). Weapon training reduces this loss.", Styles.Dust, 12);
            body.AddChild(Styles.Gap(4));
            var scroll = new ScrollContainer { CustomMinimumSize = new(0, 424), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            var repairs = Styles.Column(10);
            scroll.AddChild(Styles.Grow(repairs));
            body.AddChild(scroll);
            int shown = 0;
            foreach (ItemStack st in _character.Inventory ?? Array.Empty<ItemStack>())
            {
                Net.ItemDef def = _character.Defs.Item(st.item);
                if (!st.IsInstance || def?.Repair == null) continue;
                var (mat, qty) = RepairCost(def, st);
                var cell = new ItemSlot { Defs = _character.Defs, Icons = _icons, Static = true, Locker = true, CellSize = 58 };
                cell.Set(st);
                string worn = _character.SlotHolding(st) is string slot && slot != "" ? "  ·  worn" : "";
                int have = _character.Count(mat);
                string cost = qty > 0 ? RepairLine(_character.Defs.ItemName(mat), qty, have, mat == Net.Defs.BasicRepairItem) : "In full repair";
                var branch = Proficiency.Branch(_character.Defs,"weapon",st.item);
                int percent = branch?.Specialization.At(_skills.Level(branch.Id)).Percent ?? 3;
                int loss = Math.Max(1,(int)Math.Round(st.dur_max * (percent / 100.0),MidpointRounding.AwayFromZero));
                string preview = qty > 0 ? $" → {Math.Max(1,st.dur_max-loss)} max" : "";
                long uid = st.uid;
                var btn = FrontierPanel.Button("Repair", qty > 0 && have >= qty, () => _send(RepairCmd(_nextSeq(), uid, Bench)));
                btn.Disabled = qty == 0 || have < qty;
                repairs.AddChild(FrontierPanel.Card(have < qty ? Styles.Danger : Styles.Shield, cell,
                    _character.Defs.ItemName(st.Display) + worn, $"Durability {st.dur} / {st.dur_max}{preview}   •   {cost}", btn));
                shown++;
            }
            if (shown == 0) Line(repairs, "Nothing you carry can be repaired.", Styles.Dust);
        }

        // Private sessions expose a single recipe through the same workbench.
        // The public repair and batch controls require a world entity.
        internal Net.RecipeDef Focus;
        internal System.Collections.Generic.List<Net.RecipeDef> FocusChoices;
        internal Action<Net.RecipeDef> SelectFocus;
        internal bool Review;
        internal Action CloseFocus, CraftFocus;
        internal Button FocusButton;

        // A saved desktop panel position can put Craft outside the private
        // viewport. Center this one-recipe panel on every visit.
        internal void ShowFocus()
        {
            Box.Visible = true;
            DockRight();
            Rebuild();
        }

        private void FillFocus(VBoxContainer body)
        {
            FocusButton = List.Browser(body, FocusChoices ?? new() { Focus }, Focus,
                part => SelectFocus?.Invoke(part), Station, Review ? null : CraftFocus, Rebuild, true);
            Line(body,Status,Styles.Dust,15);
            body.AddChild(FrontierPanel.Button("Close   [Esc]",false,CloseFocus));
        }

        protected override void Fill(VBoxContainer body)
        {
            SetTitle(List.Starter ? (Station == "forge" ? "Kiln   /   Basic refining" : "Field Workbench   /   Level 1") : TitleOf(Station));
            if (Focus != null) { FillFocus(body); return; }
            if (Station == "bench")
            {
                var tabs = Styles.Row(8);
                var make = FrontierPanel.Button("Fabricate", !RepairTab, () => { RepairTab = false; Rebuild(); });
                var repair = FrontierPanel.Button("Repair", RepairTab, () => { RepairTab = true; Rebuild(); });

                tabs.AddChild(make);
                tabs.AddChild(repair);
                body.AddChild(tabs);
                body.AddChild(Styles.Gap(4));
            }
            bool strip = Queues && Bench != 0 && Table != null && !(Station == "bench" && RepairTab);
            if (strip) body.AddChild(new QueueStrip { Capacity = Proficiency.WorkshopLimit(_skills.Level("construction")), Table = () => Table(Station), Defs = _character.Defs, Icons = _icons, Take = TakeAll,
                Changed = () => { if (Status == "") return; Status = ""; Rebuild(); } }); // "the queue is full" is over once it moves
            List.Short = strip;
            if (Station == "bench" && RepairTab) FillRepair(body);
            else List.Fill(body, Station, Bench, Rebuild);
            if (!string.IsNullOrEmpty(Status))
                Line(body, Status, Styles.Dust);
            body.AddChild(Styles.Gap(4));
            Line(body, Station == "forge"
                ? "Orders run one after the other, also while you are away   ·   Take them at any forge"
                : Station == "bench" && !RepairTab
                ? "Orders run one after the other, also while you are away   ·   Take them at any workbench"
                : "F closes  ·  moving or a hit stops the work  ·  materials spill on death", Styles.Dust, 11);
        }
    }
    /// <summary>
    /// #475: the table's queue over its recipes. The running
    /// order first with its clock, then what is stored in the table and the
    /// button that empties it.
    /// </summary>
    internal sealed partial class QueueStrip : HBoxContainer
    {
        private const int Cell = 54, StoredShown = 5;
        public int Capacity = 5;
        public Func<BenchOrder> Table;
        public Net.Defs Defs;
        public Icons Icons;
        public Action Take, Changed;
        private BenchOrder _shown, _running;
        private int _stored = -1;
        private ColorRect _fill;
        private Label _clock;

        public override void _Ready()
        {
            AddThemeConstantOverride("separation", 16);
            Draw();
        }

        public override void _Process(double delta)
        {
            var table = Table();
            if (table != _shown || (table?.Stored ?? 0) != _stored) { Draw(); Changed?.Invoke(); }
            if (_running == null) return;
            Styles.SetFill(_fill, _running.Progress);
            string left = Time(_running.Left);
            if (_clock.Text != left) _clock.Text = left;
        }

        internal static string Time(double left)
        {
            int s = (int)Math.Ceiling(left);
            return $"{s / 60}:{s % 60:00}";
        }

        private ItemSlot Slot(string recipe, int units)
        {
            var made = Defs.Recipes?.Find(r => r.Id == recipe)?.Output;
            return new ItemSlot { Defs = Defs, Icons = Icons, Static = true, Locker = true, CellSize = Cell,
                Item = made == null ? "" : Net.Defs.DisplayId(made.Item, made.Skin), Qty = (made?.Qty ?? 0) * units };
        }

        private new void Draw()
        {
            foreach (Node child in GetChildren()) { RemoveChild(child); child.QueueFree(); }
            _shown = Table();
            _running = null;
            var all = _shown?.All() ?? new();
            var ready = all.FindAll(o => o.Ready);
            var work = all.FindAll(o => !o.Ready);
            _stored = ready.Count;
            int limit = Math.Max(_shown?.Limit ?? Capacity, work.Count);

            var queue = Styles.Column(5);
            AddChild(queue);
            queue.AddChild(FrontierPanel.Heading($"Queue   /   {work.Count} of {limit}"));
            var cells = Styles.Row(6);
            queue.AddChild(cells);
            for (int i = 0; i < Math.Min(5, limit); i++)
            {
                var col = Styles.Column(3);
                cells.AddChild(col);
                var order = i < work.Count ? work[i] : null;
                col.AddChild(order == null ? new ItemSlot { Defs = Defs, Icons = Icons, Static = true, Locker = true, CellSize = Cell } : Slot(order.Recipe, order.Units));
                var (bar, fill) = Styles.Bar(Styles.Amber, 7);
                Styles.SetFill(fill, 0);
                col.AddChild(bar);
                var note = FrontierPanel.Label(order == null ? " " : i == 0 ? Time(order.Left) : "next", 13, i == 0 ? Styles.Amber : Styles.Dust);
                if (order != null && i > 0) note.Text = $"+{Time(order.Duration)}";
                note.HorizontalAlignment = HorizontalAlignment.Center;
                col.AddChild(note);
                if (order != null && i == 0) (_running, _fill, _clock) = (order, fill, note);
            }

            if (work.Count > 5) queue.AddChild(FrontierPanel.Label($"+{work.Count - 5} more in queue", 15, Styles.Dust));
            var store = Styles.Column(5);
            AddChild(Styles.Grow(store));
            store.AddChild(FrontierPanel.Heading("Stored in the table"));
            var row = Styles.Row(6);
            store.AddChild(row);
            // The same thing made twice is one stack here.
            var kinds = new System.Collections.Generic.List<(string Recipe, int Units)>();
            foreach (var o in ready)
            {
                int at = kinds.FindIndex(k => k.Recipe == o.Recipe);
                if (at < 0) kinds.Add((o.Recipe, o.Units));
                else kinds[at] = (o.Recipe, kinds[at].Units + o.Units);
            }
            int fits = kinds.Count > StoredShown ? StoredShown - 1 : kinds.Count;
            for (int i = 0; i < fits; i++) row.AddChild(Slot(kinds[i].Recipe, kinds[i].Units));
            if (kinds.Count > fits) row.AddChild(FrontierPanel.Label($"+{kinds.Count - fits}", 16, Styles.Cream));
            if (kinds.Count == 0) row.AddChild(FrontierPanel.Label("Finished items wait here", 15, Styles.Dust));
            row.AddChild(Styles.Grow(new Control { CustomMinimumSize = new(0, Cell) }));
            var take = FrontierPanel.Button("Take all", ready.Count > 0, () => Take());
            take.Disabled = ready.Count == 0;
            take.CustomMinimumSize = new(104, 44);
            take.SizeFlagsVertical = SizeFlags.ShrinkCenter;
            row.AddChild(take);
        }
    }
}
