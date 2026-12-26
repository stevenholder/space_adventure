// Phase 33 (the production chain), the client half: kept out of Boot.cs,
// which only calls in at a handful of hooks (init, the frame, the cmd_result
// switch, OpenStructure, OnInteract's F-closes, CloseAllPanels, ModalOpen,
// OpenUiPanel's default case and the selftest).
//
//   machine     F on a placed machine (its item has `machine`) opens UI/Machine:
//               queue, the running unit's bar (animated between 1 s peeks),
//               the bag beside the input and output buffers, the recipe
//               picker, the links; `paid` XP lands in its status line
//   tree        TREE on any craft row opens UI/RecipeTreeView on that recipe
//   grades      every stack grid keys and draws by item + grade (UI/Grades)
//
// Rig (-uiPanel tokens, Boot.OpenUiPanel's default case after Phase 31's):
//   p33tree        the backpack's CRAFT tab on ALL, and the tree of
//                  recipe.weapon.pulse (-uiTreeRecipe <id> picks another)
//   p33grades      the backpack, and the tooltip of the first graded item the
//                  bag holds at two grades, pinned beside it
//   p33vendor      with the shop open (-uiFace npc -uiApproach 2 -uiBuy
//                  mat.ore.iron): the stock list scrolled to its capped rows
//   p33machine     REAL: after -uiPlace structure.smelter (the rig faced it),
//                  open it, move every bag stack the first served recipe
//                  wants into the input, queue -uiMachineRecipe (default
//                  recipe.mat.ingot.iron) × -uiMachineQty (10) on HIGH, wait
//                  for a landed unit and a half-run bar, save -uiShot33 <png>

using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private CraftingHandbook _handbook;
        private double _nextWorkshopUpdate;
        private FrontierHud.SurfaceGoal _workshopGoal;

        private FrontierHud.SurfaceGoal? WorkshopGoal()
        {
            if (ModalOpen || _map.Open || _hud.Dead || _selfDowned || _seat != 0) return null;
            if (_handbook?.Tracking != true) return _skillsView?.Goal();
            if (Clock.Now >= _nextWorkshopUpdate)
            {
                _workshopGoal = _handbook.Goal();
                _nextWorkshopUpdate = Clock.Now + .4;
            }
            return _workshopGoal;
        }

        private EntityView WorkshopSource()
        {
            if (!_map.Open || _handbook?.Tracking != true || string.IsNullOrEmpty(_handbook.NodeId)) return null;
            EntityView best = null;
            float distance = float.PositiveInfinity;
            foreach (var v in _views.All)
            {
                if (v.Type != EntityType.Node || v.Label != _handbook.NodeId || v.Depleted || v.Root == null) continue;
                float d = v.Root.GlobalPosition.DistanceSquaredTo(_camera.GlobalPosition);
                if (d < distance) { best = v; distance = d; }
            }
            return best;
        }

        private MachineView _machineView;
        private RecipeTreeView _treeView;
        private double _machinePollAt;
        private Control _rigTip33;

        /// <summary>ModalOpen's Phase 33 half: the machine panel or the tree is up.</summary>
        private bool Phase33Open => (_machineView?.Open ?? false) || (_treeView?.Open ?? false);

        private void Phase33Init()
        {
            _handbook = new CraftingHandbook(_character, _skills, s => _views.OrderAt(s),
                (recipe, runs) => {
                    _bagsView.Craft.SelectHand(recipe.Id);
                    _bagsView.Craft.SetQty(recipe.Id,runs);
                    _locker?.Craft?.Invoke();
                }, () => _missionLog.State.TryGetValue("mission.first_scrap", out var job) && job.active);
            _handbook.Icons = _icons;
            _skillsView.OnTrack = _handbook.Untrack;
            _handbook.OnTrack = () => { _skillsView.Untrack(); _nextWorkshopUpdate = 0; };
            _treeView = new RecipeTreeView(_ui.Root, _character, _skills);
            _machineView = new MachineView(_ui.Root, _character, _skills, _icons, NextCmdSeq, b => _net.Send(b), () => Clock.Now)
            {
                FindLinkTarget = NearestLinkTarget,
                WhyNoLinkTarget = v => v ? _lastVehicleLinkWhy : null,
                Describe = DescribeEntity,
                OnTree = r => _treeView.ShowFor(r, _machineView.Qty),
            };
            if (_bagsView.Craft != null) _bagsView.Craft.OnTree = r => _treeView.ShowFor(r, _bagsView.Craft.QtyOf(r.Id));
            _benchView.List.OnTree = r => _treeView.ShowFor(r, _benchView.List.QtyOf(r.Id));
        }

        /// <summary>CloseAllPanels' Phase 33 half.</summary>
        private void Phase33Close()
        {
            if (_machineView?.Open ?? false) _machineView.Show(false);
            if (_treeView?.Open ?? false) _treeView.Show(false);
        }

        /// <summary>OnInteract: F with the machine panel (or the tree) up closes it. True = swallowed.</summary>
        private bool Phase33InteractCloses()
        {
            if (_machineView.Open) { _machineView.Show(false); if (_treeView.Open) _treeView.Show(false); return true; }
            if (_treeView.Open) { _treeView.Show(false); return true; }
            return false;
        }

        /// <summary>OpenStructure: a production machine opens its panel. True = handled.</summary>
        private bool OpenMachine(EntityView v)
        {
            if (v == null || !MachineRules.IsMachine(_character.Defs, v.Def)) return false;
            _machineView.OpenOn(v.Id, v.Def);
            _machinePollAt = Clock.Now + MachineRules.PollSeconds;
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
            return true;
        }

        /// <summary>Per frame: the bar between polls, a peek a second, the walk-away close.</summary>
        private void Phase33Frame()
        {
            if (_machineView == null || !_machineView.Open) return;
            if (_machineView.Machine != 0 && OutOfCounterRange(_machineView.Machine)) { _machineView.Show(false); return; }
            _machineView.Tick();
            if (_machineView.Machine != 0 && Clock.Now >= _machinePollAt)
            {
                _machinePollAt = Clock.Now + MachineRules.PollSeconds;
                _machineView.Peek();
            }
        }

        /// <summary>
        /// cmd_result, before Boot's own structure handling: the machine op,
        /// and a chest_put / chest_take while the machine panel is up (its
        /// buffers). True = consumed (OnStructureResult is skipped).
        /// </summary>
        private bool Phase33Result(CmdResult r)
        {
            bool inv = r.Ok && (r.Opcode == Op.Inventory || r.Opcode == Op.Craft || r.Opcode == Op.ShopBuy || r.Opcode == Op.Deliver || r.Opcode == Op.Drop);
            if (inv && _treeView.Open) _treeView.Rebuild();
            if (inv && _machineView.Open) _machineView.Rebuild();
            bool buffer = (r.Opcode == Op.ChestPut || r.Opcode == Op.ChestTake) && _machineView.Open && !_chestView.Open;
            if (r.Opcode != Op.Machine && !buffer) return false;
            if (!_machineView.Open) return true; // a late peek after the close
            if (!r.Ok)
            {
                if (r.StatusCode == Status.NotFound) { _machineView.Show(false); _interact.Notice = "it is gone"; _noticeUntil = Clock.Now + 2; return true; }
                string code = ReasonCode(r.Body);
                string why = MachineRules.Explain(code, r.Opcode == Op.Machine && _machineView.Linking);
                _machineView.Status = string.IsNullOrEmpty(code) ? Reason(r.Body) : why;
                _machineView.Linking = false;
                _machineView.Rebuild();
                return true;
            }
            MachineState s = MachineRules.Parse(r.Body);
            string paid = MachineRules.PaidText(_character.Defs, s?.paid);
            bool restatus = paid != "" && paid != _machineView.Status;
            if (paid != "") { _machineView.Status = paid; GD.Print($"machine: paid {paid}"); }
            else if (r.Opcode == Op.Machine && _machineView.Linking) _machineView.Status = "linked";
            _machineView.Linking = false;
            if (buffer)
            {
                // The bag changed too: redraw whether or not the machine did.
                if (paid == "") _machineView.Status = "";
                if (s != null) _machineView.OnState(s);
                _machineView.Rebuild();
            }
            else if (s != null) _machineView.OnState(s);
            if (restatus) _machineView.Rebuild();
            return true;
        }

        /// <summary>Why the last vehicle pick found none (VehicleLink.Pick's words).</summary>
        private string _lastVehicleLinkWhy;

        /// <summary>The link buttons: my nearest chest (vehicle false) or my own cargo vehicle (true) within reach of the machine; 0 for none.</summary>
        private uint NearestLinkTarget(bool vehicle)
        {
            if (!_views.TryGet(_machineView.Machine, out EntityView m) || m.Root == null) { _lastVehicleLinkWhy = null; return 0; }
            Vector3 at = m.Root.GlobalPosition;
            if (vehicle)
            {
                // #156: filter to the server's link rules (machines.go linkTargetLocked) BEFORE
                // ranking by distance -- a shared rover at 2 m must not shadow my hauler at 4 m.
                var cands = new List<VehicleLink.Candidate>();
                foreach (EntityView v in _views.All)
                    if (v.Root != null && v.Id != m.Id && (v.Type == EntityType.Vehicle || v.Type == EntityType.Ship))
                        cands.Add(new VehicleLink.Candidate(v.Id, v.Type, v.Label, _owned.Mine(v.Id), v.Root.GlobalPosition.DistanceTo(at)));
                uint pick = VehicleLink.Pick(_character.Defs, cands, MachineRules.LinkReach, out string why);
                _lastVehicleLinkWhy = pick == 0 ? why : null;
                return pick;
            }
            uint best = 0;
            float bestD = MachineRules.LinkReach;
            foreach (EntityView v in _views.All)
            {
                if (v.Root == null || v.Id == m.Id) continue;
                // Loop polish 2: LINK NEAREST CHEST on the second side skips the chest
                // the first side already holds -- "nearest" picked the same chest twice.
                if (_machineView.State is MachineState ls && (v.Id == ls.link_in || v.Id == ls.link_out)) continue;
                if (!(v.Type == EntityType.Structure && _interact.IsMine(v) && IsPlainChest(v.Def))) continue;
                float d = v.Root.GlobalPosition.DistanceTo(at);
                if (d <= bestD) { bestD = d; best = v.Id; }
            }
            return best;
        }

        /// <summary>A chest: a structure with no station, no site, no machine, not a dropped bag.</summary>
        private bool IsPlainChest(string def)
        {
            ItemDef it = _character.Defs.Item(def ?? "");
            return it != null && it.Kind == "structure" && string.IsNullOrEmpty(it.Station) && it.Site == null && it.Machine == null && def != "bag.body";
        }

        private string DescribeEntity(uint id)
        {
            if (!_views.TryGet(id, out EntityView v)) return "out of reach";
            float m = _views.TryGet(_machineView.Machine, out EntityView mv) && mv.Root != null && v.Root != null
                ? mv.Root.GlobalPosition.DistanceTo(v.Root.GlobalPosition) : -1f;
            if (v.Type == EntityType.Ship) return MachineRules.LinkName("ship hold", "", m);
            if (v.Type == EntityType.Vehicle) return MachineRules.LinkName("rover hold", "", m);
            return MachineRules.LinkName(_character.Defs.ItemName(v.Def), _interact.IsMine(v) ? "" : v.Label, m);
        }

        // ---- rig ------------------------------------------------------------

        private bool OpenPhase33Panel(string name)
        {
            switch (name)
            {
                case "p33tree":
                {
                    string id = Arg("-uiTreeRecipe") ?? "recipe.weapon.pulse";
                    RecipeDef r = _character.Defs.Recipes?.Find(x => x.Id == id);
                    if (_bagsView.Craft != null) _bagsView.Craft.ShowAll = true;
                    _bagsView.ShowCraft(true);
                    if (!_bagsView.Open) OpenPanel(_bagsView, _sheetView);
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
                    if (r == null) { GD.Print($"ui: p33tree: no recipe {id} in defs"); return true; }
                    _treeView.ShowFor(r);
                    RecipeTree.Node t = _treeView.Tree;
                    var leaves = RecipeTree.Leaves(t);
                    GD.Print($"ui: p33tree {id}: {RecipeTree.Flatten(t).Count} nodes, {leaves.Count} leaves ({leaves.FindAll(l => l.Raw).Count} raw, {leaves.FindAll(l => !l.Raw).Count} held so not expanded)  {RecipeTree.MissingPath(_character.Defs, t)}");
                    return true;
                }
                case "p33grades":
                {
                    if (!_bagsView.Open) OpenPanel(_bagsView, _sheetView);
                    _bagsView.ShowCraft(false);
                    // The first item the bag shows at two grades: its higher grade's tooltip.
                    var shown = GradeRules.BagShown(_character);
                    var seen = new Dictionary<string, int>();
                    ItemStack pick = null;
                    foreach (ItemStack st in shown)
                    {
                        int g = GradeRules.Of(_character.Defs, st);
                        if (g == 0) continue;
                        if (seen.TryGetValue(st.item, out int other) && other != g) { pick = st; break; }
                        seen[st.item] = g;
                    }
                    var lines = new List<string>();
                    foreach (ItemStack st in shown) if (GradeRules.Of(_character.Defs, st) > 0) lines.Add($"{st.item}@G{GradeRules.Of(_character.Defs, st)}×{st.qty}");
                    GD.Print($"ui: p33grades: graded stacks {string.Join(" ", lines)}; two-grade item {(pick == null ? "none" : pick.item)}");
                    if (pick == null) return true;
                    var cell = new ItemSlot { Defs = _character.Defs, Icons = _icons, Static = true };
                    cell.Set(pick);
                    _rigTip33?.QueueFree();
                    var frame = new PanelContainer();
                    frame.AddChild(cell._MakeCustomTooltip(" "));
                    _rigTip33 = frame;
                    _ui.Root.AddChild(frame);
                    frame.Position = new Vector2(1000, 240);
                    return true;
                }
                case "p33vendor":
                {
                    if (!_shopView.Open) { GD.Print("ui: p33vendor: no shop open (use -uiFace npc -uiApproach 2 -uiBuy <item>)"); return true; }
                    var notes = new List<string>();
                    foreach (StockEntry e in _interact.Stock ?? System.Array.Empty<StockEntry>())
                        notes.Add(e.daily > 0 ? $"{e.item}={_interact.DailyNote(e)}" : e.item);
                    GD.Print($"ui: p33vendor: {notes.Count} rows: {string.Join(", ", notes)}");
                    _ = ScrollShopLater();
                    return true;
                }
                case "p33machine":
                    _ = RigMachine(Arg("-uiShot33") ?? "/tmp/sa-p33/machine-midjob.png");
                    return true;
            }
            return false;
        }

        private async System.Threading.Tasks.Task ScrollShopLater()
        {
            await Wait(0.3);
            // The first capped row on top (the vendor's basic materials), unless -uiShopScroll <px>.
            if (Arg("-uiShopScroll") is string px && int.TryParse(px, out int n)) { _shopView.ScrollTo(n); return; }
            StockEntry[] stock = _interact.Stock ?? System.Array.Empty<StockEntry>();
            _shopView.ScrollToRow(System.Array.FindIndex(stock, e => e.daily > 0));
        }

        /// <summary>The real machine flow for the mid-job shot (see the header).</summary>
        private async System.Threading.Tasks.Task RigMachine(string path)
        {
            EntityView m = null;
            for (double t = Clock.Now + 6; m == null && Clock.Now < t;)
            {
                m = Nearest(v => v.Type == EntityType.Structure && MachineRules.IsMachine(_character.Defs, v.Def) && _interact.IsMine(v));
                if (m == null) await Wait(0.25);
            }
            if (m == null) { GD.Print("ui: p33machine: no machine of mine in view (-uiPlace structure.smelter with SA_START structure.smelter=1)"); return; }
            Vector3 at = m.Root.GlobalPosition;
            _fps.FaceToward(Eye, at + Frame.Up(at) * 0.6f);
            OpenMachine(m);
            for (double t = Clock.Now + 4; _machineView.State == null && Clock.Now < t;) await Wait(0.2);
            GD.Print($"ui: p33machine: {m.Def} {m.Id} at {Eye.DistanceTo(at):0.0} m, view={(_machineView.State != null)} status='{_machineView.Status}'");
            string rid = Arg("-uiMachineRecipe") ?? "recipe.mat.ingot.iron";
            RecipeDef r = _character.Defs.Recipes?.Find(x => x.Id == rid);
            if (r == null) { GD.Print($"ui: p33machine: no recipe {rid}"); return; }
            // Every bag stack the recipe wants, each grade its own move.
            var want = new HashSet<string>();
            foreach (ItemQtyDef i in r.Inputs) want.Add(i.Item);
            int moved = 0;
            foreach (ItemStack st in GradeRules.BagShown(_character))
            {
                if (!want.Contains(st.item)) continue;
                if (_machineView.Move(true, st, "in")) moved++;
                await Wait(0.35);
            }
            await Wait(0.6);
            _machineView.Pick = "high";
            int qty = int.TryParse(Arg("-uiMachineQty"), out int q) ? q : 10;
            _machineView.Qty = qty;
            _machineView.Queue(rid, qty);
            await Wait(0.8);
            GD.Print($"ui: p33machine: moved {moved} stacks, queued {rid} x{qty}: jobs={_machineView.State?.jobs.Count ?? -1} in={_machineView.State?.In.Count ?? -1} status='{_machineView.Status}'");
            // -uiMachineLink: place a chest (SA_START structure.chest=1) to the right, link it as the input.
            if (Flag("-uiMachineLink") && _character.Count("structure.chest") > 0)
            {
                _machineView.Show(false);
                Vector3 up = Frame.Up(Eye);
                Vector3 right = CameraForward.Slide(up).Normalized().Cross(up).Normalized();
                _fps.FaceToward(Eye, Eye + right * 5f - up * 1.5f);
                await Wait(0.4);
                _lastPlaced = 0;
                _net.Send(StructureRules.PlaceCmd(NextCmdSeq(), "structure.chest"));
                for (double t = Clock.Now + 4; _lastPlaced == 0 && Clock.Now < t;) await Wait(0.2);
                GD.Print($"ui: p33machine: chest placed {_lastPlaced} notice='{_interact.Notice}'");
                _fps.FaceToward(Eye, at + Frame.Up(at) * 0.6f);
                await Wait(0.6);
                OpenMachine(m);
                await Wait(0.8);
                uint chest = NearestLinkTarget(false);
                if (chest != 0) { _machineView.Link("in", chest); await Wait(0.8); }
                GD.Print($"ui: p33machine: link in -> {chest}: link_in={_machineView.State?.link_in} status='{_machineView.Status}'");
            }
            // A landed unit (the output shows a graded stack) and a bar about half way.
            for (double t = Clock.Now + 40; Clock.Now < t; await Wait(0.1))
            {
                MachineState s = _machineView.State;
                if (s == null || s.jobs.Count == 0) continue;
                if (s.jobs[0].done >= 1 && _machineView.Fraction is > 0.35 and < 0.75) break;
            }
            MachineState f = _machineView.State;
            await Wait(0.05);
            Image img = GetViewport().GetTexture().GetImage();
            GD.Print($"uiShot: {path} {img.GetWidth()}x{img.GetHeight()} {img.SavePng(path)} jobs={f?.jobs.Count} done={(f?.jobs.Count > 0 ? f.jobs[0].done : -1)} frac={_machineView.Fraction:0.00} out={string.Join(",", (f?.Out ?? new List<ItemStack>()).ConvertAll(x => $"{x.item}@{x.grade}x{x.qty}"))} stalled='{f?.stalled}'");
        }

        // ---- selftest ---------------------------------------------------------

        /// <summary>-selftest: grade keying, the pulse rifle's tree down to raws, the bar's fraction, the bodies.</summary>
        private static void Phase33Checks(System.Action<string, bool> Check)
        {
            // Grades.
            var defs = new Defs
            {
                Items = new Dictionary<string, ItemDef>
                {
                    ["mat.ore.iron"] = new ItemDef { Id = "mat.ore.iron", Name = "Iron Ore", Tier = "raw", StackMax = 50 },
                    ["ammo.cell"] = new ItemDef { Id = "ammo.cell", Name = "Energy Cell", StackMax = 200 },
                },
            };
            var merged = GradeRules.Merge(new[]
            {
                new ItemStack { item = "mat.ore.iron", qty = 10 },
                new ItemStack { item = "mat.ore.iron", qty = 5, grade = 3 },
                new ItemStack { item = "mat.ore.iron", qty = 2, grade = 1 },
                new ItemStack { item = "mat.ore.iron", qty = 4, grade = 3 },
            });
            Check("grade: stacks key on item + grade (G1 and G3 iron stay apart; absent = 1)", merged.Count == 2
                && merged[0].qty == 12 && merged[1].grade == 3 && merged[1].qty == 9);
            Check("grade: key treats 0 and 1 alike", GradeRules.Key(new ItemStack { item = "a" }) == GradeRules.Key(new ItemStack { item = "a", grade = 1 })
                && GradeRules.Key(new ItemStack { item = "a", grade = 2 }) != GradeRules.Key(new ItemStack { item = "a", grade = 1 }));
            Check("grade: a graded stack shows G1..G5, ungraded none", GradeRules.Of(defs, new ItemStack { item = "mat.ore.iron", qty = 1 }) == 1
                && GradeRules.Of(defs, new ItemStack { item = "mat.ore.iron", qty = 1, grade = 3 }) == 3
                && GradeRules.Of(defs, new ItemStack { item = "ammo.cell", qty = 9, grade = 2 }) == 0
                && GradeRules.Badge(3) == "G3" && GradeRules.Badge(0) == "");
            var lot = Newtonsoft.Json.JsonConvert.DeserializeObject<MarketView.Lot>(
                "{\"price\":100000,\"stack\":{\"item\":\"mat.ore.iron\",\"qty\":32,\"grade\":4}}");
            Check("market: price is per unit and grade survives",lot.Total == 3200000 && lot.stack.grade == 4);
            Check("grade: wallet JSON carries grade", Newtonsoft.Json.JsonConvert.DeserializeObject<WalletResult>(
                "{\"inventory\":[{\"item\":\"mat.ore.iron\",\"qty\":5,\"grade\":3},{\"item\":\"mat.ore.iron\",\"qty\":10}]}").inventory is ItemStack[] inv
                && inv.Length == 2 && inv[0].grade == 3 && inv[1].grade == 0);
            Check("grade: a move names the grade (and side); ungraded keeps the old bytes",
                System.Text.Encoding.UTF8.GetString(StructureRules.MoveCmd(1, true, 12, new ItemStack { item = "mat.ore.iron", qty = 5, grade = 3 }, "in")).EndsWith("{\"structure\":12,\"item\":\"mat.ore.iron\",\"qty\":5,\"grade\":3,\"side\":\"in\"}")
                && System.Text.Encoding.UTF8.GetString(StructureRules.MoveCmd(1, true, 12, new ItemStack { item = "mat.parts", qty = 4 })).EndsWith(StructureRules.MoveBody(12, "mat.parts", 4)));
            Check("grade: craft pick high on the wire, low left off",
                CraftRules.CmdBody(0, "r", 2, "high") == "{\"npc\":0,\"recipe\":\"r\",\"qty\":2,\"pick\":\"high\"}"
                && CraftRules.CmdBody(0, "r", 2) == "{\"npc\":0,\"recipe\":\"r\",\"qty\":2}");

            // The tree: the real data when the checkout has it, else a cut-down chain.
            Defs real = LoadServerDefs(out string from);
            if (from == "server/data")
            {
                var construction = Proficiency.Tree(real,"construction");
                Check("skills: first unlock and queue milestones",Proficiency.Focus(construction,1) == 2 &&
                    construction.Find(n => n.Level == 2).Recipes.Exists(r => r.Output.Item == "structure.smelter") &&
                    Proficiency.WorkshopLimit(14) == 5 && Proficiency.WorkshopLimit(15) == 6 &&
                    Proficiency.WorkshopLimit(99) == 10 && Proficiency.Focus(construction,99) == 99);
                foreach (var recipe in real.Recipes)
                    if (!Proficiency.Tree(real,recipe.Skill).Exists(m => m.Level == recipe.Level && m.Recipes.Contains(recipe)))
                        Check("skills: recipe gate " + recipe.Id,false);
                var field = real.Recipes.Find(r => r.Id == "recipe.weapon.smg.field");
                var heavy = real.Recipes.Find(r => r.Id == "recipe.ship.heavy");
                Check("manufacturing: both gates on field gun",field != null &&
                    !CraftRules.Qualified(field,id => id == "gunsmith" ? 2 : 99) &&
                    !CraftRules.Qualified(field,id => id == "engineering" ? 2 : 99) &&
                    CraftRules.Qualified(field,_ => 3));
                Check("manufacturing: bought modules need no training",heavy != null &&
                    CraftRules.Qualified(heavy,_ => 1) &&
                    new WorkshopPlan(real,"ship.heavy",heavy,1,id => id.StartsWith("comp.") || id == "mat.core" ? 10 : 0).Next == heavy);
                var testSheet = new SkillSheet { Loaded = true };
                var levels = new Defs { Skills = new List<SkillDef> {
                    new() { Id = "marksmanship", Efficacy = new() { Kind = "reload_speed", PerLevel = .001 } }
                } };
                var branch = new SkillDef { Id = "rifles", Specialization = new() {
                    Activity = "weapon", Items = new() { "weapon.pulse" }, Ranks = new() {
                        new() { Level = 1, Percent = 3, Name = "Basic upkeep" },
                        new() { Level = 3, Percent = 2, Name = "Field maintenance" }
                    }
                } };
                levels.Skills.Add(branch);
                var ranks = Proficiency.Tree(levels,branch.Id);
                Check("specializations: rank preview and focus",ranks.Count == 2 && Proficiency.Focus(ranks,1) == 3 &&
                    ranks[1].Summary.Contains("2% loss") && branch.Specialization.At(2).Percent == 3 &&
                    branch.Specialization.At(3).Percent == 2 && Proficiency.Branch(levels,"weapon","weapon.pulse") == branch &&
                    Proficiency.Branch(levels,"industry","weapon.pulse") == null);
                testSheet.XP["rifles"] = SkillCurve.PointsForLevel(99);
                Check("skills: starting reload",testSheet.ReloadFactor(levels) == 1);
                testSheet.XP["marksmanship"] = SkillCurve.PointsForLevel(99);
                Check("skills: veteran reload",System.Math.Abs(testSheet.ReloadFactor(levels)-.902) < 1e-9);
                var cells = RecipeTree.RecipeFor(real,"ammo.cell");
                var plan = new WorkshopPlan(real,"ammo.cell",cells,60,_ => 0);
                Check("handbook: 60 cells from six scrap and one each sulfur and carbon",
                    plan.Gather.Count == 3 && plan.Gather["mat.scrap"] == 6 &&
                    plan.Gather["mat.sulfur"] == 1 && plan.Gather["mat.carbon"] == 1);
                var queued = new WorkshopPlan(real,"ammo.cell",cells,60,id => id == "mat.parts" ? 2 : 0,
                    station => station == "forge" ? new BenchOrder { Recipe = "recipe.mat.powder", Units = 1 } : null);
                Check("handbook: take queued powder instead of mining again",
                    queued.Gather.Count == 0 && queued.Collect != null);
                var gun = new WorkshopPlan(real,"weapon.sidearm",RecipeTree.RecipeFor(real,"weapon.sidearm"),1,_ => 0);
                Check("handbook: three springs share two batches",gun.Steps.FindAll(s => s.recipe.Output.Item == "mat.spring").Count == 2);
                var book = new CraftingHandbook(new Character { Defs = real },new SkillSheet(),s => null,(r,n) => {},() => false);
                var page = new VBoxContainer();
                book.Fill(page);
                Check("handbook: starter page and search",page.GetChildCount() == 3);
                bool Tap(string text)
                {
                    foreach (var b in AssetRegistry.Descendants<Button>(page))
                        if (b.Text == text) { b.EmitSignal(BaseButton.SignalName.Pressed); return true; }
                    return false;
                }
                Check("handbook: pin and follow through placement",Tap("Pin to HUD") && book.Goal().Title == "Field Workbench" && book.NodeId == "node.wreck");
                book.Placed("structure.fieldbench");
                Check("handbook: the next goal is a kiln",book.Goal().Title == "Kiln");
                book.Placed("structure.kiln");
                Check("handbook: kiln leads to a batch of cells",book.Goal().Total == 30 && book.NodeId == "node.sulfur");
                Check("handbook: navigate materials and machines",Tap("Materials") && Tap("Scrap") && Tap("Stations") && Tap("Assembler"));
                var search = page.GetChild<HBoxContainer>(0).GetChild<LineEdit>(0);
                search.EmitSignal(LineEdit.SignalName.TextChanged, "pulse rifle");
                Check("handbook: search finds the rifle",Tap("Pulse Rifle"));
                Check("handbook: return from an ingredient guide with the original batch target",
                    Tap("Start") && Tap("+") && Tap("Guide") && Tap("← Back") && Tap("Pin to HUD") &&
                    book.Goal().Title == "Field Workbench" && book.Goal().Total == 2);
                Check("workshop: source distinguishes raw and manufactured ingredients",
                    WorkshopUI.Source(real,"mat.scrap").Contains("Salvage Yard") &&
                    WorkshopUI.Source(real,"mat.powder").Contains("Kiln"));
                var owner = new Character { Defs=real };
                owner.OnWallet("""{"inventory":[{"item":"mat.scrap","qty":12}]}""");
                var kit = new CraftList(owner,new SkillSheet(),null,()=>1,_=>{});
                var bench = RecipeTree.RecipeFor(real,"structure.fieldbench");
                kit.SetQty(bench.Id,2);
                Check("workshop: ready to craft two benches",WorkshopUI.Status(kit.Verdict(bench))=="Ready");
                kit.SetQty(bench.Id,3);
                Check("workshop: shortage counts units across batches",WorkshopUI.Status(kit.Verdict(bench))=="Missing 6");
                var counter = new VBoxContainer();
                kit.Fill(counter,"bench",1,()=>{});
                var find = counter.GetChild<HBoxContainer>(0).GetChild<LineEdit>(1);
                bool HasPulser()
                {
                    foreach (var button in AssetRegistry.Descendants<Button>(counter))
                        if (button.Text=="Pocket Pulser") return true;
                    return false;
                }
                find.EmitSignal(LineEdit.SignalName.TextChanged,"receiver");
                Check("workshop: search by direct component",HasPulser());
                find.EmitSignal(LineEdit.SignalName.TextChanged,"no such recipe");
                Check("workshop: empty search hides stale craft actions",!HasPulser());
                counter.Free();
                page.Free();
            }
            RecipeDef pulse = real.Recipes.Find(x => x.Id == "recipe.weapon.pulse");
            RecipeTree.Node tree = pulse == null ? null : RecipeTree.Build(real, pulse, 1, _ => 0);
            List<RecipeTree.Node> leaves = tree == null ? new List<RecipeTree.Node>() : RecipeTree.Leaves(tree);
            Check($"tree: weapon.pulse expands to raws only ({from}: {leaves.Count} leaves)", tree != null && leaves.Count > 0
                && leaves.TrueForAll(l => l.Raw && l.Tier == "raw"));
            Check("tree: every input of the rifle is a component, every node short with an empty bag", tree != null
                && tree.Inputs.Count == pulse.Inputs.Count && tree.Inputs.TrueForAll(c => c.Tier == "component")
                && RecipeTree.Flatten(tree).TrueForAll(n => n.Short));
            string path = tree == null ? "" : RecipeTree.MissingPath(real, tree);
            Check($"tree: the missing path runs component ← … ← raw (\"{path}\")", path.StartsWith("missing: ") && path.Contains("(component, ") && path.EndsWith("(raw)"));
            // Held material stops the expansion and is counted once across branches.
            var bag = new Dictionary<string, int> { ["comp.receiver"] = 1, ["comp.barrel"] = 1, ["comp.stock"] = 1, ["comp.grip"] = 1, ["comp.emitter"] = 1 };
            RecipeTree.Node full = pulse == null ? null : RecipeTree.Build(real, pulse, 1, i => bag.TryGetValue(i, out int n) ? n : 0);
            Check("tree: a bag holding every component needs nothing below them", full != null
                && full.Inputs.TrueForAll(c => !c.Short && c.Inputs.Count == 0) && RecipeTree.MissingPath(real, full) == "");
            RecipeTree.Node two = pulse == null ? null : RecipeTree.Build(real, pulse, 2, i => i == "comp.receiver" ? 1 : 0);
            Check("tree: two rifles with one receiver held: 1/2 receivers, the rest expands for one", two != null
                && two.Inputs[0].Have == 1 && two.Inputs[0].Need == 2 && two.Inputs[0].Inputs.Count > 0 && two.Inputs[0].Inputs[0].Need == 1);

            // Machines.
            Check("machine: the bar is elapsed + since over the unit", System.Math.Abs(MachineRules.Fraction(1000, 4000, 1.0) - 0.5) < 1e-9
                && MachineRules.Fraction(3900, 4000, 5) == 1 && MachineRules.Fraction(500, 0, 3) == 0
                && System.Math.Abs(MachineRules.Fraction(1000, 4000, 2.0, stalled: true) - 0.25) < 1e-9);
            MachineState s = MachineRules.Parse("{\"inventory\":[],\"chest\":[],\"machine\":{\"structure\":9,\"item\":\"structure.smelter\",\"jobs\":[{\"recipe\":\"recipe.mat.ingot.iron\",\"qty\":10,\"done\":2,\"maker\":\"Kade\",\"level\":3,\"pick\":\"high\"}]," +
                "\"in\":[{\"item\":\"mat.ore.iron\",\"qty\":6,\"grade\":3}],\"out\":[{\"item\":\"mat.ingot.iron\",\"qty\":2,\"grade\":2}],\"elapsed_ms\":1200,\"unit_ms\":3000,\"stalled\":\"\",\"link_in\":0,\"link_out\":44,\"paid\":{\"smithing\":12}}}");
            Check("machine: a chest reply's view parses (jobs, buffers with grades, link, paid)", s != null && s.structure == 9 && s.jobs.Count == 1
                && s.jobs[0].done == 2 && s.jobs[0].pick == "high" && s.In[0].grade == 3 && s.Out[0].grade == 2 && s.link_out == 44 && s.paid["smithing"] == 12);
            Check("machine: junk is null, not a throw", MachineRules.Parse("{nope") == null && MachineRules.Parse("{\"credits\":4}") == null);
            Check("machine: bodies", MachineRules.QueueBody(9, "r", 150, "high") == "{\"structure\":9,\"action\":\"queue\",\"recipe\":\"r\",\"qty\":100,\"pick\":\"high\"}"
                && MachineRules.QueueBody(9, "r", 3, "low") == "{\"structure\":9,\"action\":\"queue\",\"recipe\":\"r\",\"qty\":3}"
                && MachineRules.LinkBody(9, "in", 0) == "{\"structure\":9,\"action\":\"link\",\"side\":\"in\",\"target\":0}"
                && MachineRules.CancelBody(9, 0) == "{\"structure\":9,\"action\":\"cancel\",\"index\":0}" && Op.Machine == 0x0021);
            var smelter = real.Item("structure.smelter")?.Machine;
            RecipeDef ingot = real.Recipes.Find(x => x.Id == "recipe.mat.ingot.iron");
            Check("machine: the smelter serves iron ingots, not the rifle", smelter != null && ingot != null && smelter.ServesRecipe(ingot) && !smelter.ServesRecipe(pulse));
            Check("vendor: a capped row says what today leaves", Interaction.DailyLeftOf("{\"credits\":1,\"daily_left\":12}") == 12 && Interaction.DailyLeftOf("{\"credits\":1}") == null);
            Check("wire: a server frame may be 256 KiB (manufacturing catalog)", Wire.MaxServerMessageSize == 256 * 1024 && Wire.MaxServerMessageSize > Wire.MaxMessageSize);
            Phase33LinkChecks(Check, real);
        }

        /// <summary>
        /// #156: LINK MY VEHICLE on the real panel, the pick as Boot's
        /// NearestLinkTarget makes it (VehicleLink.Pick over the vehicles in
        /// view): which target each side's link names, and the line when none.
        /// </summary>
        private static void Phase33LinkChecks(System.Action<string, bool> Check, Defs real)
        {
            var defs = new Defs { Items = real.Items, Recipes = real.Recipes, Vehicles = new List<VehicleDef>
            {
                new VehicleDef { Id = "vehicle.rover", Cargo = 400 },
                new VehicleDef { Id = "ship.v1", Cargo = 400 },
            } };
            var root = new Control();
            var sent = new List<string>();
            ushort seq = 0;
            var view = new MachineView(root, new Character { Defs = defs }, new SkillSheet(), null, () => ++seq, b => sent.Add(System.Text.Encoding.UTF8.GetString(b)), () => 0);
            VehicleLink.Candidate[] near = null;
            string why = null;
            view.FindLinkTarget = vehicle => vehicle ? VehicleLink.Pick(defs, near, MachineRules.LinkReach, out why) : 0;
            view.WhyNoLinkTarget = vehicle => vehicle ? why : null;
            view.OpenOn(9, "structure.smelter");
            view.Show(false);
            const ushort V = EntityType.Vehicle, S = EntityType.Ship;
            (string body, string status) Press(string side, params VehicleLink.Candidate[] cs)
            {
                near = cs;
                sent.Clear();
                view.Status = "";
                view.LinkNearest(side, true);
                return (sent.Count == 1 ? sent[0] : sent.Count == 0 ? "" : "MANY", view.Status);
            }
            string Want(string side, uint target) => MachineRules.LinkBody(9, side, target);
            foreach (string side in new[] { "in", "out" })
            {
                var r = Press(side, new VehicleLink.Candidate(31, V, "vehicle.rover", false, 2), new VehicleLink.Candidate(32, V, "vehicle.rover", true, 4));
                Check($"link {side}: shared rover at 2 m, my hauler at 4 m -> links my hauler", r.body.EndsWith(Want(side, 32)));
                r = Press(side, new VehicleLink.Candidate(33, V, "vehicle.rover", false, 2), new VehicleLink.Candidate(34, S, "ship.v1", true, 4));
                Check($"link {side}: Mira's rover at 2 m, my ship at 4 m -> links my ship", r.body.EndsWith(Want(side, 34)));
                r = Press(side, new VehicleLink.Candidate(31, V, "vehicle.rover", false, 2), new VehicleLink.Candidate(33, V, "vehicle.rover", false, 3));
                Check($"link {side}: only shared / foreign vehicles -> nothing sent, says why ('{r.status}')", r.body == "" && r.status.Contains("shared or someone else's"));
                r = Press(side, new VehicleLink.Candidate(32, V, "vehicle.rover", true, 6.5f));
                Check($"link {side}: my hauler at 6.5 m (reach 6) -> nothing sent, says park it nearer ('{r.status}')", r.body == "" && r.status.Contains("park it within 6 m"));
            }
            root.Free();
        }

        /// <summary>server/data items + recipes from the checkout (the defs payload's source), else a cut-down rifle chain.</summary>
        private static Defs LoadServerDefs(out string from)
        {
            string dir = System.IO.Path.GetFullPath(System.IO.Path.Combine(ProjectSettings.GlobalizePath("res://"), "../../server/data"));
            string items = System.IO.Path.Combine(dir, "items.json"), recipes = System.IO.Path.Combine(dir, "recipes.json");
            var d = new Defs { Items = new Dictionary<string, ItemDef>() };
            if (System.IO.File.Exists(items) && System.IO.File.Exists(recipes))
            {
                try
                {
                    var io = Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(items))["items"];
                    if (io is Newtonsoft.Json.Linq.JArray ia) foreach (var t in ia) { var it = t.ToObject<ItemDef>(); d.Items[it.Id] = it; }
                    else if (io is Newtonsoft.Json.Linq.JObject iob) foreach (var kv in iob) { var it = kv.Value.ToObject<ItemDef>(); it.Id = kv.Key; d.Items[kv.Key] = it; }
                    d.Recipes = Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(recipes))["recipes"].ToObject<List<RecipeDef>>();
                    var nodes = System.IO.Path.Combine(dir,"nodes.json");
                    if (System.IO.File.Exists(nodes))
                        d.Nodes = Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(nodes))["nodes"].ToObject<List<NodeDef>>();
                    from = "server/data";
                    return d;
                }
                catch (System.Exception e) { GD.Print($"selftest: server/data unreadable ({e.Message}), using the cut-down chain"); }
            }
            from = "cut-down chain";
            void I(string id, string tier) => d.Items[id] = new ItemDef { Id = id, Name = id, Tier = tier, StackMax = 50 };
            I("mat.ore.iron", "raw"); I("mat.carbon", "raw"); I("mat.ingot.iron", "refined"); I("mat.steel", "refined");
            I("mat.plate.steel", "part"); I("comp.receiver", "component"); I("comp.barrel", "component");
            d.Items["structure.smelter"] = new ItemDef { Id = "structure.smelter", Station = "smelter", Machine = new MachineDef { Serves = { "forge", "smelter" }, Tiers = { "refined" }, Skills = { "smithing" } } };
            RecipeDef R(string id, string station, string tier, string skill, string output, params (string, int)[] ins)
            {
                var r = new RecipeDef { Id = id, Name = output, Station = station, Tier = tier, Skill = skill, Output = new ItemQtyDef { Item = output, Qty = 1 } };
                foreach (var (i, q) in ins) r.Inputs.Add(new ItemQtyDef { Item = i, Qty = q });
                return r;
            }
            d.Recipes = new List<RecipeDef>
            {
                R("recipe.mat.ingot.iron", "forge", "refined", "smithing", "mat.ingot.iron", ("mat.ore.iron", 2)),
                R("recipe.mat.steel", "forge", "refined", "smithing", "mat.steel", ("mat.ingot.iron", 1), ("mat.carbon", 1)),
                R("recipe.mat.plate.steel", "forge", "part", "smithing", "mat.plate.steel", ("mat.steel", 1)),
                R("recipe.comp.receiver", "bench", "component", "engineering", "comp.receiver", ("mat.plate.steel", 1)),
                R("recipe.comp.barrel", "bench", "component", "engineering", "comp.barrel", ("mat.steel", 1)),
                R("recipe.weapon.pulse", "assembler", "final", "engineering", "weapon.pulse", ("comp.receiver", 1), ("comp.barrel", 1)),
            };
            return d;
        }
    }
}
