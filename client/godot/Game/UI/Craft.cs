// Phase 22 (GDD "The refinery"): the recipe list every station draws — the
// relay's bench, the scrapyard forge, and the hands (the backpack's CRAFT
// tab). The RULES are static and engine-free so -selftest can hold them
// without a server; CraftList is the dumb view that both panels embed.
//
// The server re-checks everything (level, inputs, station, range); this copy
// only decides what is greyed and why. A row greyed wrongly costs a refusal
// round trip, never a grant.

using System;
using System.Collections.Generic;
using System.Text;
using Godot;
using SpaceAdventure.Net;
using Action = System.Action;

namespace SpaceAdventure.Game.UI
{
    /// <summary>The station filter, the greying verdict, the bar text.</summary>
    public static class CraftRules
    {
        /// <summary>Makeable first, then skill-allowed, then locked; the data order kept inside each band.</summary>
        public static List<RecipeDef> Ranked(List<RecipeDef> rows, Func<RecipeDef, bool> makeable, Func<RecipeDef, bool> allowed)
        {
            var bands = new List<RecipeDef>[] { new List<RecipeDef>(), new List<RecipeDef>(), new List<RecipeDef>() };
            foreach (RecipeDef r in rows) bands[makeable(r) ? 0 : allowed(r) ? 1 : 2].Add(r);
            bands[0].AddRange(bands[1]);
            bands[0].AddRange(bands[2]);
            return bands[0];
        }

        public const int MaxQty = 10;

        /// <summary>A recipe's station; an older server sends none, which is Phase 12's bench.</summary>
        public static string StationOf(RecipeDef r) => string.IsNullOrEmpty(r?.Station) ? "bench" : r.Station;

        /// <summary>A recipe's skill; an older server sends none, which is Phase 12's Engineering.</summary>
        public static string SkillOf(RecipeDef r) => string.IsNullOrEmpty(r?.Skill) ? "engineering" : r.Skill;

        /// <summary>
        /// What station an NPC archetype is: its `kind` when defs carry it,
        /// else the two world stations by id. "" for anyone who is not one.
        /// </summary>
        public static string StationOfNpc(Defs defs, string archetype)
        {
            string kind = defs?.Npcs != null && archetype != null && defs.Npcs.TryGetValue(archetype, out NpcDef d) ? d?.Kind ?? "" : "";
            if (kind == "bench" || kind == "forge") return kind;
            return archetype switch
            {
                "npc.workbench" => "bench",
                "npc.forge" => "forge",
                _ => "",
            };
        }

        /// <summary>
        /// Phase 23: what station a placed structure is -- its item def's
        /// `station` ("bench"/"forge"; Phase 24 "dock"); "" for a chest, a
        /// site or anything else.
        /// </summary>
        public static string StationOfStructure(Defs defs, string itemId)
        {
            string st = defs?.Item(itemId ?? "")?.Station ?? "";
            return st == "bench" || st == "forge" || st == "dock" ? st : "";
        }

        /// <summary>The recipes made at `station`, in file order.</summary>
        public static List<RecipeDef> For(IEnumerable<RecipeDef> recipes, string station)
        {
            var list = new List<RecipeDef>();
            if (recipes == null) return list;
            foreach (RecipeDef r in recipes)
                if (r != null && StationOf(r) == station) list.Add(r);
            return list;
        }

        /// <summary>One input row: what the bag holds against what `qty` units need.</summary>
        public struct Need
        {
            public string Item;
            public int Have;
            public int Want;
            public bool Short => Have < Want;
        }

        /// <summary>Whether a row is live, why not, and its counts.</summary>
        public sealed class Verdict
        {
            public bool Ok;
            /// <summary>"" when Ok; else "NEEDS SMITHING 3" or "MISSING MATERIALS".</summary>
            public string Reason = "";
            public readonly List<Need> Inputs = new List<Need>();
        }

        /// <summary>
        /// The verdict for `qty` units: the level comes first (a locked row
        /// says what unlocks it), then the inputs, counted against the bag
        /// for all `qty` — the server takes each unit's inputs as it starts,
        /// and a run that cannot finish is a run the player did not ask for.
        /// </summary>
        public static Verdict Check(RecipeDef r, int qty, Func<string, int> held, Func<string, int> level, Func<string, string> skillName)
        {
            var v = new Verdict();
            qty = Math.Clamp(qty, 1, MaxQty);
            bool missing = false;
            if (r?.Inputs != null)
                foreach (ItemQtyDef input in r.Inputs)
                {
                    var n = new Need { Item = input.Item, Have = held(input.Item), Want = input.Qty * qty };
                    missing |= n.Short;
                    v.Inputs.Add(n);
                }
            string skill = SkillOf(r);
            if (level(skill) < (r?.Level ?? 0)) v.Reason = "NEEDS " + SkillLabel(skillName(skill), r.Level);
            else if (missing) v.Reason = "MISSING MATERIALS";
            v.Ok = v.Reason == "";
            return v;
        }

        /// <summary>"SMITHING 3".</summary>
        public static string SkillLabel(string name, int level) => $"{(name ?? "").ToUpperInvariant()} {level}";

        /// <summary>The channel bar while units run: "MAKING STEEL PLATE 2/4".</summary>
        public static string BarText(string itemName, int n, int m) => $"MAKING {(itemName ?? "").ToUpperInvariant()} {n}/{m}";

        /// <summary>A unit's base time as the row shows it: "6 s", "1.5 s".</summary>
        public static string Seconds(double s) => s > 0 ? s.ToString("0.#", System.Globalization.CultureInfo.InvariantCulture) + " s" : "";

        /// <summary>The input line: "2/4 Iron Ingot · 0/2 Parts" (have/need).</summary>
        /// <summary>
        /// Stage 3 playthrough: a hand-crafted Workbench (25 kg) at the relay
        /// left a new player PINNED 110 m from home. A row whose output would
        /// take the bag past capacity says so before CRAFT: overloaded, or
        /// pinned (over 1.5 × capacity, server sim.OverloadAt) with the hint
        /// to make it where it will stand. "" when the output is light or fits.
        /// </summary>
        public static string WeightNote(Defs defs, RecipeDef r, int qty, double kgNow, double cap)
        {
            if (defs == null || r?.Output == null || cap <= 0) return "";
            double outKg = (defs.Item(r.Output.Item)?.Weight ?? 0) * Math.Max(1, r.Output.Qty) * Math.Max(1, qty);
            if (outKg < 5) return "";
            double inKg = 0;
            foreach (ItemQtyDef i in r.Inputs ?? new List<ItemQtyDef>()) inKg += (defs.Item(i.Item)?.Weight ?? 0) * i.Qty * Math.Max(1, qty);
            double after = kgNow - inKg + outKg;
            if (after > cap * 1.5) return $"{outKg:0} kg: you would be PINNED ({after:0}/{cap * 1.5:0} kg)  ·  make it where you will place it";
            if (after > cap) return $"{outKg:0} kg: you would be overloaded ({after:0}/{cap:0} kg)";
            return "";
        }

        public static string InputLine(Defs defs, Verdict v)
        {
            var sb = new StringBuilder();
            foreach (Need n in v.Inputs)
            {
                if (sb.Length > 0) sb.Append("  ·  ");
                sb.Append(n.Have).Append('/').Append(n.Want).Append(' ').Append(defs != null ? defs.ItemName(n.Item) : n.Item);
            }
            return sb.ToString();
        }

        /// <summary>A skill's display name from defs, else its id.</summary>
        public static string SkillName(Defs defs, string id)
        {
            if (defs?.Skills != null)
                foreach (SkillDef s in defs.Skills)
                    if (s.Id == id && !string.IsNullOrEmpty(s.Name)) return s.Name;
            return id ?? "";
        }

        /// <summary>
        /// The `craft` cmd body; npc 0 is the hands. Phase 33: pick "high"
        /// spends the highest grades first (a better output grade and
        /// quality); "low" is the server's default and is left off the wire.
        /// </summary>
        public static string CmdBody(uint npc, string recipe, int qty, string pick = "low") =>
            $"{{\"npc\":{npc},\"recipe\":\"{recipe}\",\"qty\":{Math.Clamp(qty, 1, MaxQty)}" +
            (pick == "high" ? ",\"pick\":\"high\"" : "") + "}";

        /// <summary>
        /// Phase 33: a station's display name — the hands, the three world
        /// stations, or the machine item whose station it is ("Assembler").
        /// </summary>
        public static string StationName(Defs defs, string station)
        {
            switch (station ?? "")
            {
                case "hand": return "by hand";
                case "bench": return "Workbench";
                case "forge": return "Forge";
                case "dock": return "Dock";
                case "": return "";
            }
            if (defs?.Items != null)
                foreach (ItemDef it in defs.Items.Values)
                    if (it?.Machine != null && it.Station == station && !string.IsNullOrEmpty(it.Name)) return it.Name;
            return station;
        }

        /// <summary>Phase 33: is this station a production machine's own (assembler, smelter...)?</summary>
        public static bool IsMachineStation(Defs defs, string station)
        {
            if (defs?.Items == null || string.IsNullOrEmpty(station)) return false;
            foreach (ItemDef it in defs.Items.Values)
                if (it?.Machine != null && it.Station == station) return true;
            return false;
        }

        /// <summary>Phase 33: the machines that run r (their names), in id order.</summary>
        public static List<string> MachinesFor(Defs defs, RecipeDef r)
        {
            var names = new List<string>();
            if (defs?.Items == null || r == null) return names;
            var ids = new List<string>(defs.Items.Keys);
            ids.Sort(StringComparer.Ordinal);
            foreach (string id in ids)
            {
                ItemDef it = defs.Items[id];
                if (it?.Machine != null && it.Machine.ServesRecipe(r)) names.Add(string.IsNullOrEmpty(it.Name) ? id : it.Name);
            }
            return names;
        }

        /// <summary>Phase 33: "made at Assembler" (a recipe this host cannot make; the machines that also run it after).</summary>
        public static string MadeAt(Defs defs, RecipeDef r)
        {
            string st = StationOf(r);
            var also = MachinesFor(defs, r);
            also.Remove(StationName(defs, st));
            string where = st == "hand" ? "by hand" : "made at " + StationName(defs, st);
            return also.Count == 0 ? where : $"{where} · or {string.Join(", ", also)}";
        }

        /// <summary>Phase 33: a recipe's tier ("final" when untiered or from an older server).</summary>
        public static string TierOf(RecipeDef r) => string.IsNullOrEmpty(r?.Tier) ? "final" : r.Tier;
    }

    /// <summary>
    /// Phase 33: a recipe's whole tree, down to the raws. Every node is an
    /// item with what this many runs need of it, what the bag can put toward
    /// it (each unit counted once across the tree: two branches both wanting
    /// Steel share the bag's Steel), its tier and the station that makes it.
    /// Only a shortfall is expanded further: two Steel held means the Iron
    /// Ingots under it are not needed.
    /// </summary>
    public static class RecipeTree
    {
        public const int MaxDepth = 10;

        public sealed class Node
        {
            public string Item = "";
            public string Name = "";
            /// <summary>Units this tree needs.</summary>
            public int Need;
            /// <summary>Units the bag puts toward them (≤ Need).</summary>
            public int Have;
            /// <summary>raw | refined | part | component | final.</summary>
            public string Tier = "";
            /// <summary>The recipe that makes it; null for a raw (gathered, bought).</summary>
            public RecipeDef Recipe;
            public string Station = "";
            public int Depth;
            public readonly List<Node> Inputs = new List<Node>();
            public bool Raw => Recipe == null;
            public bool Short => Have < Need;
        }

        /// <summary>The first base-look recipe whose output is item, or null.</summary>
        public static RecipeDef RecipeFor(Defs defs, string item)
        {
            if (defs?.Recipes == null || string.IsNullOrEmpty(item)) return null;
            foreach (RecipeDef r in defs.Recipes)
                if (r?.Output != null && r.Output.Item == item && string.IsNullOrEmpty(r.Output.Skin)) return r;
            return null;
        }

        /// <summary>The tree for `qty` runs of root; held counts the bag (any grade).</summary>
        public static Node Build(Defs defs, RecipeDef root, int qty, Func<string, int> held)
        {
            var budget = new Dictionary<string, int>();
            int Take(string item, int want)
            {
                if (!budget.TryGetValue(item, out int left)) left = Math.Max(0, held?.Invoke(item) ?? 0);
                int got = Math.Min(left, want);
                budget[item] = left - got;
                return got;
            }
            qty = Math.Max(1, qty);
            string outItem = Defs.DisplayId(root?.Output?.Item ?? "", root?.Output?.Skin);
            var n = new Node
            {
                Item = outItem,
                Name = root?.Name ?? defs?.ItemName(outItem) ?? outItem,
                Need = qty * Math.Max(1, root?.Output?.Qty ?? 1),
                Recipe = root,
                Tier = CraftRules.TierOf(root),
                Station = CraftRules.StationOf(root),
            };
            n.Have = Math.Min(n.Need, Math.Max(0, held?.Invoke(outItem) ?? 0));
            var path = new HashSet<string> { root?.Output?.Item ?? "" };
            Expand(defs, n, qty, Take, path);
            return n;
        }

        private static void Expand(Defs defs, Node n, int runs, Func<string, int, int> take, HashSet<string> path)
        {
            if (n.Recipe?.Inputs == null || runs <= 0 || n.Depth >= MaxDepth) return;
            foreach (ItemQtyDef input in n.Recipe.Inputs)
            {
                if (input == null || string.IsNullOrEmpty(input.Item)) continue;
                RecipeDef r = path.Contains(input.Item) ? null : RecipeFor(defs, input.Item);
                ItemDef def = defs?.Item(input.Item);
                var c = new Node
                {
                    Item = input.Item,
                    Name = defs?.ItemName(input.Item) ?? input.Item,
                    Need = input.Qty * runs,
                    Recipe = r,
                    Depth = n.Depth + 1,
                    Tier = !string.IsNullOrEmpty(def?.Tier) ? def.Tier : r != null ? CraftRules.TierOf(r) : "raw",
                    Station = r != null ? CraftRules.StationOf(r) : "",
                };
                c.Have = take(input.Item, c.Need);
                n.Inputs.Add(c);
                int shortfall = c.Need - c.Have;
                if (r == null || shortfall <= 0) continue;
                int sub = (shortfall + Math.Max(1, r.Output?.Qty ?? 1) - 1) / Math.Max(1, r.Output?.Qty ?? 1);
                path.Add(input.Item);
                Expand(defs, c, sub, take, path);
                path.Remove(input.Item);
            }
        }

        /// <summary>Every node, depth first (the root first).</summary>
        public static List<Node> Flatten(Node root)
        {
            var list = new List<Node>();
            void Walk(Node n) { if (n == null) return; list.Add(n); foreach (Node c in n.Inputs) Walk(c); }
            Walk(root);
            return list;
        }

        /// <summary>The leaves (nodes with no inputs drawn): what the tree bottoms out in.</summary>
        public static List<Node> Leaves(Node root) => Flatten(root).FindAll(n => n.Inputs.Count == 0 && n != root);

        /// <summary>"Barrel (component, Workbench)", "Iron Ore (raw)".</summary>
        public static string Label(Defs defs, Node n) =>
            n.Raw ? $"{n.Name} (raw)" : $"{n.Name} ({n.Tier}, {CraftRules.StationName(defs, n.Station)})";

        /// <summary>
        /// The first thing in the way, top down: "missing: Barrel (component,
        /// Workbench) ← Cooled Tube (part, Forge) ← Steel (refined, Forge) ←
        /// Iron Ore (raw) + Carbon (raw)". "" when the bag covers the tree.
        /// </summary>
        public static string MissingPath(Defs defs, Node root)
        {
            // One step per level: the first short input that expands, plus
            // its short raw siblings ("Iron Ingot (refined, Forge) + Carbon (raw)").
            var parts = new List<string>();
            Node n = root;
            while (n != null)
            {
                List<Node> missing = n.Inputs.FindAll(c => c.Short);
                Node next = missing.Find(c => !c.Raw && c.Inputs.Count > 0);
                List<Node> step = missing.FindAll(c => c == next || c.Raw || c.Inputs.Count == 0);
                if (step.Count > 0) parts.Add(string.Join(" + ", step.ConvertAll(c => Label(defs, c))));
                n = next;
            }
            return parts.Count == 0 ? "" : "missing: " + string.Join(" « ", parts);
        }
    }

    /// <summary>
    /// The list both panels embed: a QTY stepper over recipe cards, each
    /// with the output, the skill and level, the seconds, the inputs as
    /// have/need, and CRAFT or the reason it is greyed.
    /// </summary>
    public sealed class CraftList
    {
        private readonly Character _character;
        private readonly SkillSheet _skills;
        private readonly Icons _icons;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        /// <summary>Units per CRAFT, 1–10, kept across rebuilds.</summary>
        public int Qty = 1;
        /// <summary>Phase 33: which grades a craft spends, "low" (default) or "high".</summary>
        public string Pick = "low";
        /// <summary>Phase 33: the hands' tab lists every recipe (made at… for the rest), not just the hands'.</summary>
        public bool ShowAll;
        /// <summary>Phase 33: TREE on a row (the host opens the tree panel on it).</summary>
        public Action<RecipeDef> OnTree;

        /// <summary>Called after CRAFT sends (the panel rebuilds or closes).</summary>
        public Action<RecipeDef, int> Crafted;

        public CraftList(Character character, SkillSheet skills, Icons icons, Func<ushort> nextSeq, Action<byte[]> send)
        {
            _character = character;
            _skills = skills;
            _icons = icons;
            _nextSeq = nextSeq;
            _send = send;
        }

        /// <summary>How many of an item the bag holds, across stacks.</summary>
        public int Held(string item)
        {
            int n = 0;
            ItemStack[] inv = _character.Inventory;
            if (inv == null) return 0;
            foreach (ItemStack s in inv)
                if (s != null && s.item == item) n += s.qty;
            return n;
        }

        public CraftRules.Verdict Verdict(RecipeDef r) =>
            CraftRules.Check(r, Qty, Held, _skills.Level, id => CraftRules.SkillName(_character.Defs, id));

        /// <summary>Sends `craft` for a recipe by id when its row is live; false (with nothing sent) otherwise. The rig's press.</summary>
        public bool Press(uint npc, string recipeId, out string why)
        {
            why = "";
            RecipeDef r = _character.Defs.Recipes?.Find(x => x.Id == recipeId);
            if (r == null) { why = "unknown recipe"; return false; }
            CraftRules.Verdict v = Verdict(r);
            if (!v.Ok) { why = v.Reason; return false; }
            _send(Encode.Cmd(_nextSeq(), Op.Craft, CraftRules.CmdBody(npc, r.Id, Qty, Pick)));
            Crafted?.Invoke(r, Qty);
            return true;
        }

        /// <summary>Draws the stepper and the `station`'s rows into body; `rebuild` redraws the host panel.</summary>
        public void Fill(VBoxContainer body, string station, uint npc, Action rebuild)
        {
            Defs defs = _character.Defs;
            var head = Styles.Row(6);
            head.AddChild(Styles.Grow(Styles.Display_(station == "hand" ? "by hand  ·  nothing in range needed" : $"{station} recipes", 12, Styles.Dust)));
            head.AddChild(Styles.Display_("QTY", 12, Styles.Dust));
            head.AddChild(Styles.Button("−", false, () => { Qty = Math.Max(1, Qty - 1); rebuild(); }));
            var qtyLabel = Styles.Display_(Qty.ToString(), 14, Styles.Amber);
            qtyLabel.CustomMinimumSize = new Vector2(22, 0);
            qtyLabel.HorizontalAlignment = HorizontalAlignment.Center;
            head.AddChild(qtyLabel);
            head.AddChild(Styles.Button("+", false, () => { Qty = Math.Min(CraftRules.MaxQty, Qty + 1); rebuild(); }));
            body.AddChild(head);
            // Phase 33: the grade pick, and (the hands' tab) every recipe in the tree.
            var opts = Styles.Row(6);
            if (station == "hand")
            {
                opts.AddChild(Styles.Button("HAND", !ShowAll, () => { ShowAll = false; rebuild(); }));
                opts.AddChild(Styles.Button("ALL", ShowAll, () => { ShowAll = true; rebuild(); }));
            }
            opts.AddChild(Styles.Grow(new Control()));
            opts.AddChild(Styles.Display_("GRADES", 12, Styles.Dust));
            opts.AddChild(Styles.Button("LOW", Pick != "high", () => { Pick = "low"; rebuild(); }));
            opts.AddChild(Styles.Button("HIGH", Pick == "high", () => { Pick = "high"; rebuild(); }));
            body.AddChild(opts);
            body.AddChild(Styles.Gap(4));

            List<RecipeDef> rows = ShowAll && station == "hand" ? new List<RecipeDef>(defs.Recipes ?? new List<RecipeDef>()) : CraftRules.For(defs.Recipes, station);
            var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 400), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            var list = Styles.Column(4);
            list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            scroll.AddChild(list);
            // Playtest 2026-12-20: a new player's one craftable recipe (the
            // crude drill) sat below grenades they could not make. What you
            // can make now comes first, then what your skill allows, then the
            // rest; data order within each.
            rows = CraftRules.Ranked(rows, r => Verdict(r).Ok && CraftRules.StationOf(r) == station, r => _skills.Level(CraftRules.SkillOf(r)) >= r.Level);
            if (rows.Count == 0)
                list.AddChild(Styles.Display_(station == "hand" ? "nothing to make by hand" : "nothing to make here", 12, Styles.Dust));
            foreach (RecipeDef r in rows)
                list.AddChild(RecipeCard(r, station, () => Press(npc, r.Id, out _), out _));
            body.AddChild(scroll);
        }

        // Private training uses the same card and verdict with a station action
        // instead of submitting public inventory commands.
        public PanelContainer RecipeCard(RecipeDef r, string station, Action craft, out Button button)
        {
            Defs defs = _character.Defs;
            string output = Defs.DisplayId(r.Output?.Item ?? "", r.Output?.Skin); // Phase 29: a skinned output shows its skin
            int outQty = r.Output?.Qty ?? 0;
            CraftRules.Verdict v = Verdict(r);
            string skill = CraftRules.SkillOf(r);
            bool locked = _skills.Level(skill) < r.Level;

            var slot = new ItemSlot { Defs = defs, Icons = _icons, Static = true, Item = output, Qty = outQty };
            var meta = Styles.Column(0);
            var level = Styles.Display_(CraftRules.SkillLabel(CraftRules.SkillName(defs, skill), r.Level), 12, locked ? Styles.Danger : Styles.Amber);
            level.HorizontalAlignment = HorizontalAlignment.Right;
            meta.AddChild(level);
            var secs = Styles.Display_(CraftRules.Seconds(r.Seconds), 12, Styles.Dust);
            secs.HorizontalAlignment = HorizontalAlignment.Right;
            meta.AddChild(secs);
            meta.CustomMinimumSize = new Vector2(110, 0);

            // Phase 33: a recipe this host does not make says where it is made.
            bool here = CraftRules.StationOf(r) == station;
            Control act = !here
                ? Styles.Display_(CraftRules.MadeAt(defs, r).ToUpperInvariant(), 11, Styles.Shield)
                : v.Ok
                ? Styles.Button("CRAFT", false, craft)
                : Styles.Display_(v.Reason, 11, Styles.Danger);
            button = act as Button;
            if (act is Label why)
            {
                why.CustomMinimumSize = new Vector2(84, 0);
                why.AutowrapMode = TextServer.AutowrapMode.Word;
                why.HorizontalAlignment = HorizontalAlignment.Center;
            }
            Control tree = OnTree == null || r.Inputs == null || r.Inputs.Count == 0 ? null
                : Styles.Button("TREE", false, () => OnTree(r));

            Color rarity = Styles.Rarity(defs.ItemRarity(output));
            string title = outQty > 1 ? $"{r.Name}  ×{outQty}" : r.Name;
            bool live = v.Ok && here;
            string heavy = live ? CraftRules.WeightNote(defs, r, Qty, _character.Gear?.Kg ?? 0, _character.Gear?.Cap ?? 40) : "";
            PanelContainer card = Styles.Card(live ? rarity : Styles.Dust, slot, title, live ? rarity : Styles.Dust,
                CraftRules.InputLine(defs, v) + $"  ·  {CraftRules.TierOf(r)}" + (heavy != "" ? "  ·  " + heavy.ToUpperInvariant() : ""), meta, tree, act);
            if (!live) card.Modulate = new Color(1, 1, 1, 0.72f);
            return card;
        }
    }
}
