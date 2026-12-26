// Phase 33 (GDD "Machines"): the production machine panel. A smelter,
// fabricator, assembler or chem plant is a placed structure with an input
// buffer, an output buffer and a queue of up to 20 jobs that run unattended
// on the server (a 1 s step). This panel is DUMB like the others: it draws
// the last machine view the server sent (op 0x0021 `machine`, or the
// `machine` a chest_put / chest_take on it carries), hands finished cmd
// bytes to Send, and animates the running unit's bar locally between the
// 1 s polls Boot.Phase33 sends while it is open.
//
// MachineRules is the engine-free half -selftest pins: the bodies, the view
// parse, the bar's fraction.

using System;
using System.Collections.Generic;
using Godot;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>One queued job as the panel shows it.</summary>
    public sealed class MachineJob
    {
        public string recipe = "";
        public int qty;
        public int done;
        public string maker = "";
        public int level;
        public string pick = "";
    }

    /// <summary>The server's machine view (machines.go machineView).</summary>
    public sealed class MachineState
    {
        public uint structure;
        public string item = "";
        public List<MachineJob> jobs = new List<MachineJob>();
        [JsonProperty("in")] public List<ItemStack> In = new List<ItemStack>();
        [JsonProperty("out")] public List<ItemStack> Out = new List<ItemStack>();
        public long elapsed_ms;
        public long unit_ms;
        public string stalled = "";
        public uint link_in;
        public uint link_out;
        public Dictionary<string, long> paid;

        /// <summary>What changes the drawing (everything but the running unit's clock and the XP paid).</summary>
        [JsonIgnore]
        public string Shape => JsonConvert.SerializeObject(new { item, jobs, In, Out, unit_ms, stalled, link_in, link_out, running = unit_ms > 0 });
    }

    public static class MachineRules
    {
        public const int QueueMax = 20;
        public const int QtyMax = 100;
        public const int Slots = 20;
        /// <summary>How far a linked chest or parked hold may stand from the machine (machines.go machineLinkReach).</summary>
        public const float LinkReach = 6f;
        /// <summary>Seconds between the open panel's peeks.</summary>
        public const double PollSeconds = 1.0;

        public static string PeekBody(uint structure) => JsonConvert.SerializeObject(new { structure, action = "peek" });

        /// <summary>queue: pick "low" is the server's default and stays off the wire.</summary>
        public static string QueueBody(uint structure, string recipe, int qty, string pick)
        {
            var o = new Dictionary<string, object> { ["structure"] = structure, ["action"] = "queue", ["recipe"] = recipe ?? "", ["qty"] = Math.Clamp(qty, 1, QtyMax) };
            if (pick == "high") o["pick"] = "high";
            return JsonConvert.SerializeObject(o);
        }

        public static string CancelBody(uint structure, int index) => JsonConvert.SerializeObject(new { structure, action = "cancel", index });

        /// <summary>link: target 0 unlinks that side.</summary>
        public static string LinkBody(uint structure, string side, uint target) => JsonConvert.SerializeObject(new { structure, action = "link", side, target });

        public static byte[] Cmd(ushort seq, string body) => Encode.Cmd(seq, Op.Machine, body);

        /// <summary>A machine op reply (the view itself) or a chest_put/take reply's `machine`; null when neither.</summary>
        public static MachineState Parse(string body)
        {
            try
            {
                JObject o = JObject.Parse(string.IsNullOrEmpty(body) ? "{}" : body);
                JToken v = o["machine"] is JObject m ? m : o;
                if (v["structure"] == null || v["jobs"] == null) return null;
                MachineState s = v.ToObject<MachineState>();
                if (s == null) return null;
                s.jobs ??= new List<MachineJob>();
                s.In = (s.In ?? new List<ItemStack>()).FindAll(x => x != null && !string.IsNullOrEmpty(x.item) && x.qty > 0);
                s.Out = (s.Out ?? new List<ItemStack>()).FindAll(x => x != null && !string.IsNullOrEmpty(x.item) && x.qty > 0);
                s.stalled ??= "";
                return s;
            }
            catch (JsonException) { }
            catch (FormatException) { }
            catch (InvalidCastException) { }
            catch (ArgumentException) { }
            catch (OverflowException) { }
            return null;
        }

        /// <summary>
        /// The running unit's bar: the server's elapsed plus the seconds since
        /// that view landed, over the unit's length, 0..1. Idle (unit 0) is 0;
        /// a stalled machine does not advance.
        /// </summary>
        public static double Fraction(long elapsedMs, long unitMs, double sinceSeconds, bool stalled = false)
        {
            if (unitMs <= 0) return 0;
            double ms = elapsedMs + (stalled ? 0 : Math.Max(0, sinceSeconds) * 1000.0);
            return Math.Clamp(ms / unitMs, 0, 1);
        }

        /// <summary>The recipes a machine item runs, in file order.</summary>
        public static List<RecipeDef> Served(Defs defs, string machineItem)
        {
            var list = new List<RecipeDef>();
            MachineDef m = defs?.Item(machineItem ?? "")?.Machine;
            if (m == null || defs.Recipes == null) return list;
            foreach (RecipeDef r in defs.Recipes) if (m.ServesRecipe(r)) list.Add(r);
            return list;
        }

        /// <summary>Is this placed structure item a production machine?</summary>
        public static bool IsMachine(Defs defs, string item) => defs?.Item(item ?? "")?.Machine != null;

        public static string StalledText(string why) => why switch
        {
            "missing_materials" => "STALLED  ·  missing materials: fill the input or link a chest",
            "output_full" => "STALLED  ·  output full: take the output or link a chest",
            "" or null => "",
            _ => "STALLED  ·  " + why.Replace('_', ' '),
        };

        /// <summary>
        /// A link's name in the panel: "your chest  ·  4 m" (metres from the
        /// machine; &lt; 0 = unknown, left off), "Ana's chest". Never the entity
        /// id (playtest 2026-12-20: "CHEST #1048656").
        /// </summary>
        public static string LinkName(string thing, string owner, float metres)
        {
            string who = string.IsNullOrEmpty(owner) ? "your" : owner + "'s";
            string name = $"{who} {(string.IsNullOrEmpty(thing) ? "container" : thing.ToLowerInvariant())}";
            return metres >= 0 ? $"{name}  ·  {metres:0} m" : name;
        }

        /// <summary>The refusals the machine cmd can give, in words.</summary>
        public static string Explain(string code, bool linking) => code switch
        {
            "wrong_station" => linking ? "only a chest you placed or your own vehicle can be linked" : "this machine does not make that",
            "locked" => "your skill is too low for that recipe",
            "bad_qty" => "between 1 and 100 units",
            "queue_full" => $"the queue is full ({QueueMax} jobs)",
            "no_job" => "that job is gone",
            "no_target" => "nothing to link there",
            "out_of_range" => linking ? $"it must stand within {LinkReach:0} m of the machine" : "too far away",
            "not_yours" => linking ? "that is not yours to link" : "this machine is not yours",
            "unknown_recipe" => "no such recipe",
            "no_space" => "no room for that",
            _ => Refusals.Text(code),
        };

        /// <summary>The XP toast for `paid`: "+40 engineering XP  ·  +12 smithing XP".</summary>
        public static string PaidText(Defs defs, Dictionary<string, long> paid)
        {
            if (paid == null || paid.Count == 0) return "";
            var parts = new List<string>();
            var keys = new List<string>(paid.Keys);
            keys.Sort(StringComparer.Ordinal);
            foreach (string k in keys) if (paid[k] > 0) parts.Add($"+{paid[k]} {CraftRules.SkillName(defs, k).ToLowerInvariant()} XP");
            return parts.Count == 0 ? "" : string.Join("  ·  ", parts) + "  (machine)";
        }
    }

    /// <summary>The machine panel: queue and the running unit, the bag beside the two buffers, the recipe picker, the links.</summary>
    public sealed class MachineView : ModalView
    {
        /// <summary>The machine's entity id; set by OpenOn.</summary>
        public uint Machine { get; private set; }
        public string Item { get; private set; } = "";
        /// <summary>The last view the server sent; null until one arrives.</summary>
        public MachineState State { get; private set; }
        /// <summary>When that view landed (Clock.Now).</summary>
        public double StateAt;
        /// <summary>A refusal or notice line from Boot.</summary>
        public string Status = "";
        /// <summary>Units per QUEUE, 1–100; the grade pick.</summary>
        public int Qty = 1;
        public string Pick = "low";
        /// <summary>A link cmd is out (its refusal is worded for a link).</summary>
        public bool Linking;

        /// <summary>Boot: the nearest chest of mine (vehicle false) or vehicle of mine (true) within reach, 0 for none.</summary>
        public Func<bool, uint> FindLinkTarget;
        /// <summary>Boot: why FindLinkTarget(vehicle) found none, in words (null: the generic line).</summary>
        public Func<bool, string> WhyNoLinkTarget;
        /// <summary>Boot: what an entity id is, for the link lines ("Chest", "Rover").</summary>
        public Func<uint, string> Describe;
        /// <summary>TREE on a picker row.</summary>
        public Action<RecipeDef> OnTree;

        private readonly Character _character;
        private readonly SkillSheet _skills;
        private readonly Icons _icons;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;
        private readonly Func<double> _now;

        private ColorRect _barFill;
        private Label _barText;
        private string _shape = "";
        private int _pickScroll;

        public MachineView(Control root, Character character, SkillSheet skills, Icons icons, Func<ushort> nextSeq, Action<byte[]> send, Func<double> now)
            : base(root, "Machine", 1440, 0.04f, 0.5f, category:"W O R K S H O P    /    AUTOMATION")
        {
            _character = character;
            _skills = skills;
            _icons = icons;
            _nextSeq = nextSeq;
            _send = send;
            _now = now;
        }

        /// <summary>Opens on a machine: clears the old view and asks for this one.</summary>
        public void OpenOn(uint machine, string item)
        {
            Machine = machine;
            Item = item ?? "";
            State = null;
            Status = "";
            Linking = false;
            _shape = "";
            SetTitle(_character.Defs.ItemName(Item));
            Show(true);
            if (machine != 0) Peek();
        }

        public void Peek() { if (Machine != 0) _send(MachineRules.Cmd(_nextSeq(), MachineRules.PeekBody(Machine))); }

        /// <summary>A view from the server; redraws only when something but the unit's clock changed.</summary>
        public void OnState(MachineState s)
        {
            if (s == null || (Machine != 0 && s.structure != Machine)) return;
            State = s;
            StateAt = _now();
            string shape = s.Shape;
            if (Open && shape != _shape) Rebuild();
            else Tick();
        }

        /// <summary>Per frame while open: the running unit's bar, animated between polls.</summary>
        public void Tick()
        {
            if (_barFill == null || !GodotObject.IsInstanceValid(_barFill) || State == null) return;
            double f = Fraction;
            Styles.SetFill(_barFill, (float)f);
            if (_barText != null && GodotObject.IsInstanceValid(_barText)) _barText.Text = BarText(f);
        }

        /// <summary>The bar's fraction now.</summary>
        public double Fraction => State == null ? 0 : MachineRules.Fraction(State.elapsed_ms, State.unit_ms, _now() - StateAt, State.stalled != "");

        private string BarText(double f)
        {
            if (State == null || State.jobs.Count == 0) return "IDLE";
            MachineJob j = State.jobs[0];
            string name = RecipeName(j.recipe).ToUpperInvariant();
            if (State.unit_ms <= 0) return $"{name}  {j.done}/{j.qty}  ·  waiting";
            double secs = State.unit_ms / 1000.0;
            return FormattableString.Invariant($"{name}  {j.done}/{j.qty}  ·  {f * secs:0.0} / {secs:0.0} s");
        }

        private string RecipeName(string id) => _character.Defs.Recipes?.Find(r => r.Id == id)?.Name ?? id ?? "";

        // ---- the sends --------------------------------------------------------

        public bool Queue(string recipe, int qty)
        {
            if (Machine == 0 || string.IsNullOrEmpty(recipe)) return false;
            Linking = false;
            _send(MachineRules.Cmd(_nextSeq(), MachineRules.QueueBody(Machine, recipe, qty, Pick)));
            return true;
        }

        public void Cancel(int index)
        {
            Linking = false;
            _send(MachineRules.Cmd(_nextSeq(), MachineRules.CancelBody(Machine, index)));
        }

        public bool Link(string side, uint target)
        {
            if (Machine == 0) return false;
            Linking = true;
            _send(MachineRules.Cmd(_nextSeq(), MachineRules.LinkBody(Machine, side, target)));
            return true;
        }

        /// <summary>Bag → input (side in), or a buffer → bag (side in / out). One stack, by its grade.</summary>
        public bool Move(bool put, ItemStack st, string side)
        {
            if (Machine == 0 || st == null || string.IsNullOrEmpty(st.item) || st.qty <= 0) return false;
            if (put && side == "out") return false;
            Linking = false;
            _send(StructureRules.MoveCmd(_nextSeq(), put, Machine, st, side));
            return true;
        }

        // ---- the drawing --------------------------------------------------------

        protected override void Fill(VBoxContainer body)
        {
            Defs defs = _character.Defs;
            SetTitle(defs.ItemName(Item));
            _shape = State?.Shape ?? "";
            if (State == null) { Line(body, "…", Styles.Dust); return; }

            // The running unit.
            var top = Styles.Row(10);
            string stall = MachineRules.StalledText(State.stalled);
            string tag = stall != "" ? stall : State.jobs.Count == 0 ? "IDLE  ·  queue a recipe below" : "RUNNING";
            var tagLab = FrontierPanel.Label(tag, 19, stall != "" ? Styles.Danger : State.jobs.Count == 0 ? Styles.Dust : Styles.Good);
            top.AddChild(tagLab);
            top.AddChild(Styles.Grow(new Control()));
            top.AddChild(FrontierPanel.Label($"queue {State.jobs.Count} / {MachineRules.QueueMax}", 17, Styles.Dust));
            body.AddChild(top);
            var (bar, fill) = Styles.Bar(new Color(stall != "" ? "853c38" : "14617f"), 30);
            bar.CustomMinimumSize = new Vector2(0, 30);
            _barFill = fill;
            _barText = FrontierPanel.Label("", 17, Styles.Cream);
            _barText.HorizontalAlignment = HorizontalAlignment.Center;
            _barText.VerticalAlignment = VerticalAlignment.Center;
            _barText.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            _barText.MouseFilter = Control.MouseFilterEnum.Ignore;
            bar.AddChild(_barText);
            body.AddChild(bar);
            Tick();
            body.AddChild(Styles.Gap(6));

            // Bag, input, output.
            var grids = Styles.Row(22);
            grids.Alignment = BoxContainer.AlignmentMode.Center;
            grids.AddChild(Grid("BAG", $"{_character.UsedSlots} / {Character.InventorySlots}", "bag", GradeRules.BagShown(_character), Character.InventorySlots, "in,out",
                "right-click: into the input", (st) => Move(true, st, "in"),
                (item, n, uid, grade, from) => Move(false, Dropped(item, n, uid, grade), from == "out" ? "out" : "in")));
            grids.AddChild(Grid("INPUT", $"{State.In.Count} / {MachineRules.Slots}", "in", State.In, MachineRules.Slots, "bag",
                "right-click: back to the bag", (st) => Move(false, st, "in"),
                (item, n, uid, grade, from) => Move(true, Dropped(item, n, uid, grade), "in")));
            grids.AddChild(Grid("OUTPUT", $"{State.Out.Count} / {MachineRules.Slots}", "out", State.Out, MachineRules.Slots, "-",
                "right-click: take to the bag", (st) => Move(false, st, "out"), null));
            body.AddChild(grids);
            body.AddChild(Styles.Gap(4));
            body.AddChild(LinkRow("in", State.link_in));
            body.AddChild(LinkRow("out", State.link_out));
            body.AddChild(Styles.Gap(6));

            // Queue and picker.
            var lower = Styles.Row(16);
            var jobs = WorkshopUI.Card(lower,12);
            jobs.GetParent<Control>().SizeFlagsHorizontal = Control.SizeFlags.Fill;
            jobs.AddChild(QueueColumn());
            WorkshopUI.Card(lower,12).AddChild(PickerColumn(defs));
            body.AddChild(lower);
            body.AddChild(Styles.Gap(4));
            if (!string.IsNullOrEmpty(Status)) WorkshopUI.Text(body,Status,WorkshopUI.Gold);
            WorkshopUI.Text(body,"Right-click to move stacks. Counts show input storage / job cost before linked supplies. Jobs continue while away. Reopen to receive XP.",WorkshopUI.Soft,17,true);
        }

        private ItemStack Dropped(string item, int n, long uid, int grade) => uid != 0
            ? new ItemStack { item = item, qty = 1, uid = uid }
            : new ItemStack { item = _character.Defs.BaseId(item), qty = n, grade = grade };

        private Control Grid(string title, string count, string pool, List<ItemStack> stacks, int slots, string accepts, string hint,
            Action<ItemStack> alt, Action<string, int, long, int, string> drop)
        {
            var col = Styles.Column(4);
            var head = Styles.Row(8);
            head.AddChild(Styles.Grow(FrontierPanel.Label(title, 19, Styles.Cream)));
            head.AddChild(FrontierPanel.Label(count, 17, Styles.Dust));
            col.AddChild(head);
            var grid = new GridContainer { Columns = 5 };
            grid.AddThemeConstantOverride("h_separation", 6);
            grid.AddThemeConstantOverride("v_separation", 6);
            for (int i = 0; i < slots; i++)
            {
                var cell = new ItemSlot { Defs = _character.Defs, Icons = _icons, Pool = pool, Accepts = accepts, Hint = hint,
                    CellSize=68,Locker=true };
                ItemStack st = i < stacks.Count ? stacks[i] : null;
                if (st != null) cell.Set(st);
                cell.OnAlt = () => alt(st);
                cell.OnDropStack = drop;
                grid.AddChild(cell);
            }
            col.AddChild(grid);
            return col;
        }

        private Control LinkRow(string side, uint linked)
        {
            var row = Styles.Row(8);
            var lab = FrontierPanel.Label(side == "in" ? "INPUT FROM" : "OUTPUT TO", 17, Styles.Dust);
            lab.CustomMinimumSize = new Vector2(130, 0);
            row.AddChild(lab);
            string what = linked == 0 ? "nothing linked" : Describe?.Invoke(linked) ?? "a container";
            row.AddChild(Styles.Grow(FrontierPanel.Label(what, 17, linked == 0 ? Styles.Dust : Styles.Good)));
            row.AddChild(FrontierPanel.Button("LINK NEAREST CHEST", false, () => LinkNearest(side, false)));
            row.AddChild(FrontierPanel.Button("LINK MY VEHICLE", false, () => LinkNearest(side, true)));
            var un = FrontierPanel.Button("UNLINK", true, () => Link(side, 0));
            un.Disabled = linked == 0;
            row.AddChild(un);
            return row;
        }

        /// <summary>LINK NEAREST CHEST / LINK MY VEHICLE (the playtest driver presses it too).</summary>
        public void LinkNearest(string side, bool vehicle)
        {
            uint t = FindLinkTarget?.Invoke(vehicle) ?? 0;
            if (t == 0)
            {
                // #156: say why (a shared rover in reach, ours too far) rather than send a doomed link.
                Status = WhyNoLinkTarget?.Invoke(vehicle) ?? (vehicle ? $"no vehicle of yours within {MachineRules.LinkReach:0} m" : $"no chest of yours within {MachineRules.LinkReach:0} m");
                Rebuild();
                return;
            }
            Link(side, t);
        }

        private Control QueueColumn()
        {
            var col = Styles.Column(4);
            col.CustomMinimumSize = new Vector2(484, 0);
            col.AddChild(FrontierPanel.Label("QUEUE", 19, Styles.Cream));
            var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(484, 250), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            var list = Styles.Column(3);
            list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            scroll.AddChild(list);
            if (State.jobs.Count == 0) list.AddChild(FrontierPanel.Label("Choose a recipe to start a job.", 17, Styles.Dust));
            for (int i = 0; i < State.jobs.Count; i++)
            {
                MachineJob j = State.jobs[i];
                int index = i;
                var row = Styles.Row(8);
                row.AddChild(FrontierPanel.Label($"{i + 1}.", 17, i == 0 ? Styles.Amber : Styles.Dust));
                var name = FrontierPanel.Label(RecipeName(j.recipe), 17, i == 0 ? Styles.Cream : new Color(Styles.Cream, 0.85f));
                name.ClipText = true;
                row.AddChild(Styles.Grow(name));
                row.AddChild(FrontierPanel.Label($"{j.done}/{j.qty}", 17, Styles.Amber));
                row.AddChild(FrontierPanel.Label($"{j.maker} {j.level}" + (j.pick == "high" ? "  ·  high" : ""), 16, Styles.Dust));
                row.AddChild(FrontierPanel.Button("Cancel", false, () => Cancel(index)));
                list.AddChild(row);
            }
            col.AddChild(scroll);
            return col;
        }

        private Control PickerColumn(Defs defs)
        {
            var col = Styles.Column(4);
            col.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            var head = Styles.Row(6);
            head.AddChild(Styles.Grow(FrontierPanel.Label("MAKE HERE", 19, Styles.Cream)));
            head.AddChild(FrontierPanel.Label("QTY", 17, Styles.Dust));
            head.AddChild(FrontierPanel.Button("−", false, () => { Qty = Math.Max(1, Qty - (Qty > 10 ? 10 : 1)); Rebuild(); }));
            var q = FrontierPanel.Label(Qty.ToString(), 19, Styles.Amber);
            q.CustomMinimumSize = new Vector2(30, 0);
            q.HorizontalAlignment = HorizontalAlignment.Center;
            head.AddChild(q);
            head.AddChild(FrontierPanel.Button("+", false, () => { Qty = Math.Min(MachineRules.QtyMax, Qty + (Qty >= 10 ? 10 : 1)); Rebuild(); }));
            head.AddChild(FrontierPanel.Label("GRADES", 17, Styles.Dust));
            head.AddChild(FrontierPanel.Button("LOW", Pick != "high", () => { Pick = "low"; Rebuild(); }));
            head.AddChild(FrontierPanel.Button("HIGH", Pick == "high", () => { Pick = "high"; Rebuild(); }));
            col.AddChild(head);
            var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 222), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            VScrollBar vb = scroll.GetVScrollBar();
            int want = _pickScroll;
            bool restored = want == 0;
            vb.Changed += () => { if (!restored && vb.MaxValue > vb.Page) { restored = true; scroll.ScrollVertical = want; } };
            vb.ValueChanged += v => { if (restored) _pickScroll = (int)v; };
            var list = Styles.Column(3);
            list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            scroll.AddChild(list);
            List<RecipeDef> served = MachineRules.Served(defs, Item);
            if (served.Count == 0) list.AddChild(FrontierPanel.Label("this machine makes nothing", 17, Styles.Dust));
            foreach (RecipeDef r in served)
            {
                string id = r.Id;
                bool locked = _skills != null && !CraftRules.Qualified(r,_skills.Level);
                var row = Styles.Row(8);
                row.AddChild(new ItemSlot { Defs=defs,Icons=_icons,Static=true,Locker=true,CellSize=50,
                    Item=Proficiency.Product(r),Qty=Qty*r.Output.Qty });
                var text = Styles.Column(3);
                WorkshopUI.Text(text,$"{r.Name}   /   {CraftRules.Seconds(r.Seconds*Qty)} base",WorkshopUI.Paper,18,true);
                bool enough = r.Inputs.TrueForAll(i=>GradeRules.Held(State.In,i.Item)>=i.Qty*Qty);
                WorkshopUI.Text(text,InputsText(defs,r),enough ? WorkshopUI.Good : WorkshopUI.Short,17,true);
                row.AddChild(Styles.Grow(text));
                row.AddChild(FrontierPanel.Label(CraftRules.Requirements(defs,r), 16, locked ? Styles.Danger : Styles.Amber));
                if (OnTree != null) row.AddChild(FrontierPanel.Button("Tree", false, () => OnTree(r)));
                var qb = FrontierPanel.Button("Queue", true, () => Queue(id, Qty));
                qb.Disabled = locked || State.jobs.Count >= MachineRules.QueueMax;
                row.AddChild(qb);
                list.AddChild(row);
            }
            col.AddChild(scroll);
            return col;
        }

        private string InputsText(Defs defs, RecipeDef r)
        {
            var parts = new List<string>();
            if (r.Inputs != null) foreach (ItemQtyDef i in r.Inputs) parts.Add($"{defs.ItemName(i.Item)} {GradeRules.Held(State.In,i.Item)}/{i.Qty*Qty}");
            return string.Join(", ", parts);
        }
    }
}
