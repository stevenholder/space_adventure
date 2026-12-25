// The playtest driver (2026-12-20): one client session walks a scripted
// loop the way a player's hands would -- face, walk, E, hold F, press a
// panel's button -- and saves a 1920x1080 frame at every `shot`. Nothing is
// faked: every count on screen is the server's. Rig.cs hands over to this
// after the settle when -playtest <script> is given (with -uiShot <any>).
//
//   -playtest <file>      the script, one command a line, # comments
//   -playtestDir <dir>    where shots go (default /tmp/sa-play/frames)
//   -playtestSync <dir>   where `signal` / `await` files meet (default /tmp/sa-play/sync)
//
// Scripts used for the stage 3 playthrough (2026-12-20) are in test/playtest/.
//
// Commands (args are space separated):
//   shot <name>                 save <dir>/<name>.png and a `pt: state` line
//   state                       log credits, carry, bag, worn, health, notice
//   wait <s>                    let time pass
//   waitchannel [max]           wait for a channel or collect a bench order and reopen its panel
//   face <who> / goto <who> <m> aim at / walk to the nearest <who>:
//                               npc.<id> | node:<substr> | struct:<substr> | mine:<substr>
//                               | vehicle | player | bag | hostile | linkin | linkout
//                               (append @far for the farthest match)
//   standoff <who> <m>          small steps in or out until the feet are m (±0.12) from the target's
//   route <json>                walk a solved route (test/out/route-*.json)
//   walk <s> / back <s>         hold W (sprint) / S that long
//   turn <deg> / pitch <deg>    turn right / look up from where you stand
//   e                           one press of E (OnInteract on the cone's pick)
//   gather <n> [node-substr]    E on the nearest such node n times, each to its end
//   holdf <s>                   hold F on the cone's pick that long
//   buy <item> [n] [x10]        with the shop open: the BUY (or ×10) button n times
//   sell <item> <qty>           with the shop open: sell that many
//   equip <item>                put it on (its own slot)
//   panel <name>                Boot.OpenUiPanel (bags, sheet, craft, map, journal, ...)
//   close                       close every panel
//   craft <recipe> <qty>        CRAFT on the open station (or the hands' tab when none is open)
//   tree <recipe>               the recipe tree on that recipe
//   place <item>                place it 2 m ahead
//   put <item> <qty> / take <item> <qty>   with a chest / bank / bag / hold open
//   takeall                     with a chest / bag open: every stack
//   mopen                       open my nearest machine
//   min <item>                  machine open: move every bag stack of it into the input
//   mqueue <recipe> <qty>       machine open: queue
//   mlink <in|out>              machine open: link my nearest chest
//   mtake                       machine open: take every output stack
//   fire <s> [who]              hold the trigger on the healthiest <who> (default hostile)
//   giveup                      downed: hold G until the server answers
//   revive / execute            hold F / G on the downed body in the cone
//   lock [auto]                 turn the lock of our vehicle, or (auto) switch whether it locks itself
//   awaitalarm                  until somebody breaks into a vehicle of ours or our party's
//   board / drive <who> <m> / leave   take the drive seat, drive at <who>, get out
//   hold                        open the nearest vehicle's cargo hold (hold F)
//   open [who]                  tap F on a chest / bag (default my nearest chest)
//   fight <s> <who> [m]         a player's fight: aim, fire, reload, walk round cover
//   drop <item> <qty>           Ctrl-click a bag stack out (lands 2 m ahead)
//   loot [m]                    interact and take all from every drop within m
//   lootdrag <index>            drag a container stack into an empty backpack slot
//   lootstack <index>           take one zero-based row from the open container
//   lootall                     take the remaining contents
//   track <mission>             toggle tracking for an active mission
//   note <text>                 a log line (the storyboard caption source)
//   quit                        end the session

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private bool _rigHoldG;   // the playtest's G (give up, execute)
        private float _rigSteer;  // the playtest's `drive`: A/D while seated
        private double _ptStart;
        private string _ptDir = "/tmp/sa-play/frames";

        private FirstStepsView _firstSteps;
        private FirstStepsMemory _firstMemory;
        private DangerBanner _danger;

        /// <summary>The loop state FIRST STEPS reads (UI/FirstSteps), from what we own and what the server showed.</summary>
        private LoopState FirstStepsState()
        {
            var defs = _character.Defs;
            string me = _views.LabelOf(_net.EntityId);
            _firstMemory ??= new FirstStepsMemory();
            _firstMemory.For(me);
            var s = new LoopState
            {
                Count = id =>
                {
                    int n = _character.Count(id);
                    foreach (var kv in _character.Equipped) if (kv.Value == id) n++;
                    return n;
                },
                Xp = id => _skills.XP.TryGetValue(id, out long x) ? x : 0,
                Credits = _character.Credits,
                InParty = _partyState.InParty,
            };
            s.Guide = DrillGuide.Plan(defs.Recipes, _character.Count,
                _character.Equipped.TryGetValue("tool", out var toolId) && DrillGuide.Worn(toolId));
            s.MissionDone = id => _firstMemory.Note("done:" + id, _missionLog.State.TryGetValue(id, out var ms) && ms.done > 0);
            foreach (ItemStack st in _character.Inventory)
            {
                ItemDef d = defs.Item(st.item);
                if (d == null) continue;
                if (d.Kind is "weapon" or "melee") s.Weapon = true;
                if (MachineRules.IsMachine(defs, st.item)) s.Machine = true;
                if (st.item == "structure.bench") s.OwnsBench = true;
                if (st.item == "structure.chest") s.OwnsChest = true;
                if (st.item.StartsWith("att.")) s.OwnsAttachment = true;
                if (st.mods != null && st.mods.Count > 0) s.Fitted = s.OwnsAttachment = true;
                if (st.IsInstance && d.Repair != null && FirstStepsRules.WasRepaired(d.DurMax, st.quality, st.dur_max)) s.Repaired = true;
            }
            s.CraftedArmor = FirstStepsRules.MadeArmor(_character.Inventory, _character.EquippedInst.Values, defs.Item, me);
            foreach (var kv in _character.Equipped)
                if (defs.Item(kv.Value ?? "")?.Armor != null) s.WearsArmor = true;
            foreach (EntityView v in _views.All)
            {
                if (v.Type != EntityType.Structure || !_interact.IsMine(v)) continue;
                if (MachineRules.IsMachine(defs, v.Def)) s.Machine = true;
                if (v.Def == "structure.bench") s.OwnsBench = true;
                if (v.Def == "structure.chest") s.OwnsChest = true;
            }
            // One-shot milestones seen in the server's replies, remembered per character.
            bool chestOpen = _chestView.Open && _chestView.Stacks != null && _chestView.Stacks.Count > 0;
            bool onVehicle = chestOpen && _views.TryGet(_chestView.Chest, out EntityView cv) && (cv.Type == EntityType.Vehicle || cv.Type == EntityType.Ship);
            bool onMyChest = chestOpen && _views.TryGet(_chestView.Chest, out EntityView mv) && mv.Def == "structure.chest" && _interact.IsMine(mv);
            s.HoldLoaded = _firstMemory.Note("hold", onVehicle);
            s.ChestFilled = _firstMemory.Note("chest", onMyChest && s.HoldLoaded);
            s.Linked = _firstMemory.Note("linked", _machineView.Open && _machineView.State != null && _machineView.State.link_in != 0 && _machineView.State.link_out != 0);
            s.Banked = _firstMemory.Note("bank", chestOpen && _chestView.Title == "Bank");
            s.Fitted = _firstMemory.Note("fitted", s.Fitted);
            s.Repaired = _firstMemory.Note("repaired", s.Repaired);
            return s;
        }

        private string _wreckProgress = "";

        /// <summary>The FIRST STEPS card and the danger banner: built with the HUD, fed each frame.</summary>
        private void FirstStepsFrame()
        {
            _wreckProgress = "";
            if (_hudView == null || _character?.Defs == null) return;
            _firstSteps ??= new FirstStepsView(_ui.Root);
            _danger ??= new DangerBanner(_ui.Root);
            if (_character.Inventory == null || !_skills.Loaded) { _firstSteps.Set(new List<FirstStepsRules.Stage>(), true, ""); return; }
            var state = FirstStepsState();
            if (!ModalOpen && !_map.Open && !_selfDowned && _character.Inventory != null &&
                _views.TryGet(_interact.Target, out var salvage) && salvage.Label == "node.wreck")
            {
                bool drill = state.Count("tool.drill.crude") + state.Count("tool.drill") + state.Count("tool.drill.mk2") > 0;
                _wreckProgress = UI.SalvageFeedback.Progress(state.Count("mat.scrap"), state.Count("mat.parts"), drill,
                    state.MissionDone("mission.first_scrap") || state.Credits >= 150 || state.WearsArmor);
            }
            var stages = FirstStepsRules.Compute(state, k => Binds.Name(Binds.Of(k)));
            bool hide = _orbitalDeployed || _character.Defs.Planet?.Id == "haven" || ModalOpen || _map.Open || _selfDowned || _hud.Dead || _seat != 0 || Flag("-uiNoFirstSteps");
            _firstSteps.Set(stages, hide, Binds.Name(Binds.Of("journal")));
            var p = _seat == 0 ? _predictor.State.Pos : Viewer.Pos;
            _danger.Set(DangerRules.At(_character.Defs, p.X, p.Y, p.Z), ModalOpen || _map.Open, Clock.Now);
        }

        /// <summary>Where two drivers' signal/await files meet (-playtestSync, default /tmp/sa-play/sync).</summary>
        private string PtSync => Arg("-playtestSync") ?? "/tmp/sa-play/sync";

        private static float F(string s) => float.Parse(s, CultureInfo.InvariantCulture);

        private async Task RunPlaytest(string script)
        {
            _ptDir = Arg("-playtestDir") ?? _ptDir;
            System.IO.Directory.CreateDirectory(_ptDir);
            _ptStart = Clock.Now;
            string[] lines = System.IO.File.ReadAllLines(script);
            for (int i = 0; i < lines.Length; i++)
            {
                string line = lines[i].Trim();
                if (line == "" || line.StartsWith("#")) continue;
                GD.Print($"pt: [{Clock.Now - _ptStart:0.0}s] > {line}");
                try { if (!await PtStep(line)) break; }
                catch (Exception e)
                {
                    GD.Print($"pt: step failed: {e.Message}");
                    if (Flag("-traceRoute")) { GetTree().Quit(1); return; }
                }
            }
            GD.Print($"pt: done at {Clock.Now - _ptStart:0.0}s");
            GetTree().Quit(0);
        }

        private string PtState()
        {
            var bag = new List<string>();
            foreach (ItemStack st in _character.Inventory ?? Array.Empty<ItemStack>())
                bag.Add($"{st.item}{(st.grade > 1 ? "@G" + st.grade : "")}x{st.qty}{(st.quality > 0 ? " q" + st.quality : "")}{(st.dur_max > 0 ? $" d{st.dur}/{st.dur_max}" : "")}");
            var worn = new List<string>();
            foreach (var kv in _character.Equipped) if (!string.IsNullOrEmpty(kv.Value)) worn.Add($"{kv.Key}={kv.Value}");
            return $"cr={_character.Credits} kg={_character.Gear.Kg:0.0}/{_character.Gear.Cap:0.0} load={_character.Gear.Load} hp={_hud.Health} downed={_selfDowned} dead={_hud.Dead} " +
                   $"notice='{_interact.Notice}' prompt='{_interact.Prompt}' bag=[{string.Join(", ", bag)}] worn=[{string.Join(", ", worn)}] " +
                   $"taken='{(_takenLines.Count > 0 && _takenSince >= 0 ? _takenLines.Peek() : "")}' steps='{_firstSteps?.Shown}' danger='{_danger?.Text}'";
        }

        private EntityView PtFind(string who)
        {
            bool Is(EntityView v)
            {
                if (v.Id == _net.EntityId) return false;
                if (who.StartsWith("node:")) return v.Type == EntityType.Node && v.Label.Contains(who[5..]) && v.Health > 0;
                if (who.StartsWith("struct:")) return v.Type == EntityType.Structure && (v.Def ?? "").Contains(who[7..]);
                if (who.StartsWith("mine:")) return v.Type == EntityType.Structure && (v.Def ?? "").Contains(who[5..]) && _interact.IsMine(v);
                if (who == "linkout" || who == "linkin")   // the chest the last opened machine is linked to on that side
                    return _machineView.State is MachineState ms && v.Id == (who == "linkout" ? ms.link_out : ms.link_in);
                if (who == "bag") return v.Type == EntityType.Structure && v.Def == "bag.body";
                if (who == "drop") return v.Type == EntityType.Loot;
                if (who == "vehicle") return v.Type == EntityType.Vehicle;
                if (who.StartsWith("vehicle:")) return v.Type == EntityType.Vehicle && v.Id.ToString() == who[8..];
                if (who == "farvehicle") return v.Type == EntityType.Vehicle && v.Id != (Nearest(x => x.Type == EntityType.Vehicle)?.Id ?? 0);
                if (who.StartsWith("own:")) return _owned.Of(v.Id)?.Def.Contains(who[4..]) == true; // our own ship or rover
                if (who.StartsWith("of:")) return v.IsVehicle && v.Owner == who[3..];               // somebody's, by name
                if (who == "player") return v.Type == EntityType.Player;
                return Match(v, who, KindOf(who)) && !v.Dead;
            }
            // "<who>@far": the farthest match instead (two chests of mine: the one across the base).
            if (who.EndsWith("@far"))
            {
                who = who[..^4];
                EntityView far = null;
                float fd = -1;
                foreach (EntityView v in _views.All)
                    if (v.Root != null && Is(v) && v.Root.GlobalPosition.DistanceTo(Eye) is float d && d > fd) { fd = d; far = v; }
                return far;
            }
            return Nearest(Is);
        }

        private static float AimHeight(EntityView v) => v.Type switch
        {
            EntityType.Npc when v.Label is "npc.forge" or "npc.workbench" => 0.9f,   // a station's aim point (cmd.go)
            EntityType.Npc => 1.6f,
            EntityType.Loot => 0.3f,
            EntityType.Player => 0.4f,
            EntityType.Node => 0.4f,
            EntityType.Vehicle => 0.8f,
            _ => 0.6f,
        };

        private void PtFace(EntityView v)
        {
            Vector3 p = v.Root.GlobalPosition;
            _fps.FaceToward(Eye, p + p.Normalized() * AimHeight(v));
        }

        private async Task PtWaitChannel(double max)
        {
            await Wait(0.4);
            for (double t = Clock.Now + max; Clock.Now < t && (_channelEnd > 0 || _craftRecipe != ""); ) await Wait(0.2);
            await Wait(0.3);
        }

        private async Task<bool> PtStep(string line)
        {
            string[] a = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            string rest = line.Length > a[0].Length ? line[(a[0].Length + 1)..] : "";
            switch (a[0])
            {
                case "readytool":
                    _viewModel.StartGather(0, true);
                    _viewModel.PlaytestToolReady = true;
                    _viewModel.PrepareReviewGrip();
                    _viewModel.ShowReviewGrip = _assets.Has("review.rivet");
                    _hudView.ReviewMiningBar = _viewModel.ShowReviewGrip;
                    break;
                case "copperfilm":
                {
                    var ore = Nearest(x => x.Type == EntityType.Node && x.Label == "node.ore.copper");
                    if (ore?.Model == null || ore.Health != 1 || !_assets.Has("review.rivet"))
                        throw new InvalidOperationException("Expected one remaining copper yield");
                    var frames = new List<(string Name, Image Picture, double Time)>();
                    var start = Clock.Now;
                    bool sent = false;
                    try
                    {
                        while (Clock.Now - start < 7 && frames.Count < 300)
                        {
                            if (!sent && Clock.Now - start > .75) { OnInteract(); sent = true; }
                            foreach (bool updated in new[] { false, true })
                            {
                                _viewModel.ShowReviewGrip = updated;
                                bool revised = updated || _viewModel.ComparingRig;
                                _hudView.ReviewMiningBar = revised;
                                if (GodotObject.IsInstanceValid(_workFx)) _workFx.Visible = revised;
                                if (ore.SpentOre != null)
                                {
                                    ore.Model.Visible = !revised || !ore.Depleted;
                                    ore.SpentOre.Visible = revised && ore.Depleted;
                                }
                                for (int k = 0; k < 2; k++)
                                    await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
                                var img = GetViewport().GetTexture().GetImage();
                                img.Resize(960,540,Image.Interpolation.Bilinear);
                                frames.Add(((updated ? "after" : "before") + (frames.Count/2),img,Clock.Now-start));
                            }
                        }
                        foreach (var (name,img,t) in frames)
                        {
                            img.SavePng(System.IO.Path.Combine(_ptDir,name+".png"));
                            GD.Print(FormattableString.Invariant($"copper-frame {name} {t:F4}"));
                        }
                    }
                    finally
                    {
                        foreach (var f in frames) f.Picture.Dispose();
                        _viewModel.ShowReviewGrip = true;
                        _hudView.ReviewMiningBar = true;
                        if (GodotObject.IsInstanceValid(_workFx)) _workFx.Visible = true;
                        ore.Model.Visible = ore.SpentOre == null || !ore.Depleted;
                        if (ore.SpentOre != null) ore.SpentOre.Visible = ore.Depleted;
                    }
                    break;
                }
                case "coppercheck":
                {
                    var ore = Nearest(x => x.Type == EntityType.Node && x.Label == "node.ore.copper");
                    int expected = int.Parse(a[1]);
                    if (ore?.Model == null || ore.Health != expected || ore.Depleted != (expected == 0))
                        throw new InvalidOperationException($"Expected {expected} copper yields, got {ore?.Health}");
                    GD.Print($"pt: copper {ore.Id} yields={ore.Health} depleted={ore.Depleted} {PtState()}");
                    break;
                }
                case "copperviews":
                {
                    var ore = Nearest(x => x.Type == EntityType.Node && x.Label == "node.ore.copper");
                    if (ore?.Model == null || Eye.DistanceTo(ore.Root.GlobalPosition) > 8)
                        throw new InvalidOperationException("No nearby copper node");
                    var variants = new List<Node3D> { ore.Model };
                    bool paired = _assets.Has("review.rivet");
                    var spent = new List<Node3D>();
                    if (ore.SpentOre != null) ore.SpentOre.Visible = false;
                    try
                    {
                        for (int i = 0; i < 3; i++)
                            _assets.Attach("review.copper." + i, ore.Root, model =>
                            {
                                model.Visible = false;
                                foreach (var g in AssetRegistry.Descendants<GeometryInstance3D>(model))
                                    g.Transparency = ore.Depleted ? .45f : 0f;
                                variants.Add(model);
                            });
                        if (variants.Count != 4) throw new InvalidOperationException("Missing copper variants");
                        if (paired && ore.Depleted)
                            for (int i = 0; i < 3; i++)
                                _assets.Attach("review.spent." + i, ore.Root, m =>
                                {
                                    m.Visible = false;
                                    m.Scale = Vector3.One / .6f;
                                    spent.Add(m);
                                });
                        if (paired && ore.Depleted && spent.Count != 3) throw new InvalidOperationException("Missing depleted variants");
                        for (int i = paired ? 1 : 0; i < variants.Count; i++)
                        {
                            for (int j = 0; j < variants.Count; j++) variants[j].Visible = j == i;
                            if (!paired) { await PtStep("shot " + "ABCD"[i] + "_" + a[1]); continue; }
                            bool sparks = GodotObject.IsInstanceValid(_workFx);
                            _viewModel.ShowReviewGrip = false;
                            _hudView.ReviewMiningBar = false;
                            if (sparks) _workFx.Visible = false;
                            await PtStep("shot old" + i + "_" + a[1]);
                            _viewModel.ShowReviewGrip = true;
                            _hudView.ReviewMiningBar = true;
                            if (ore.Depleted)
                            {
                                variants[i].Visible = false;
                                spent[i-1].Visible = true;
                            }
                            if (GodotObject.IsInstanceValid(_workFx))
                            {
                                _workFx.AimAt(variants[i], Eye);
                                _workFx.Visible = true;
                            }
                            await PtStep("shot new" + i + "_" + a[1]);
                            if (ore.Depleted) spent[i-1].Visible = false;
                        }
                    }
                    finally
                    {
                        ore.Model.Visible = ore.SpentOre == null || !ore.Depleted;
                        if (ore.SpentOre != null) ore.SpentOre.Visible = ore.Depleted;
                        _viewModel.ShowReviewGrip = paired;
                        _hudView.ReviewMiningBar = paired;
                        if (GodotObject.IsInstanceValid(_workFx)) _workFx.Visible = true;
                        foreach (var m in spent) m.QueueFree();
                        for (int i = 1; i < variants.Count; i++) variants[i].QueueFree();
                    }
                    break;
                }
                case "shot":
                {
                    await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
                    await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
                    string path = System.IO.Path.Combine(_ptDir, a[1] + ".png");
                    Image img = GetViewport().GetTexture().GetImage();
                    GD.Print($"pt: shot {System.IO.Path.GetFileName(path)} {img.SavePng(path)} t={Clock.Now - _ptStart:0.0}s {PtState()}");
                    break;
                }
                case "loaded": // until the loading screen is gone, then an optional window size
                    for (double t = Clock.Now + 60; _startup != null && Clock.Now < t;) await Wait(0.2);
                    if (a.Length > 2) { GetWindow().Size = new Vector2I(int.Parse(a[1]), int.Parse(a[2])); await Wait(1); }
                    GD.Print($"pt: loaded: {_startup == null}, window {GetWindow().Size}");
                    break;
                case "scale": // the 3D picture's share of the window: little of it to walk fast on a slow machine, 1 for a shot
                    GetViewport().Scaling3DScale = F(a[1]);
                    await Wait(0.5);
                    GD.Print($"pt: scale {a[1]}, {Engine.GetFramesPerSecond()} fps");
                    break;
                case "state": GD.Print($"pt: state {PtState()}"); break;
                case "note": GD.Print($"pt: note {rest}"); break;
                case "wait": await Wait(F(a[1])); break;
                case "waitchannel":
                {
                    double max = a.Length > 1 ? F(a[1]) : 60;
                    await PtWaitChannel(max);
                    // Production scripts chain batches at the same table. Use real interactions.
                    string station = _views.TryGet(_interact.Target, out var machine) ? machine.Bench?.Station : null;
                    if (_views.OrderAt(station) != null)
                    {
                        for (double end = Clock.Now + max; Clock.Now < end && _views.OrderAt(station)?.Ready == false;) await Wait(0.2);
                        if (_views.OrderAt(station)?.Ready == true)
                        {
                            await Wait(0.15);
                            OnInteract();
                            await Wait(0.8);
                            if (_views.OrderAt(station) == null) { OnInteract(); await Wait(0.8); }
                        }
                    }
                    break;
                }
                case "face":
                case "goto":
                {
                    bool trace = a[0] == "goto" && Flag("-traceRoute");
                    EntityView v = null;
                    if (trace && a[1] == "node:wreck")
                    {
                        var local = Nearest(x => x.Type == EntityType.Node && x.Label.Contains("wreck"));
                        if (local != null)
                        {
                            GD.Print($"pt: nearest wreck id={local.Id} left={local.Health} distance={Eye.DistanceTo(local.Root.GlobalPosition):F1}m");
                            if (Flag("-waitLocalWreck") && Eye.DistanceTo(local.Root.GlobalPosition) < 40)
                            {
                                double deadline = Clock.Now + 130;
                                while (local.Health <= 0 && Clock.Now < deadline) await Wait(0.5);
                                if (local.Health <= 0)
                                {
                                    await PtStep("shot wreck_wait_timeout");
                                    throw new TimeoutException("nearest wreck did not replenish");
                                }
                                v = local;
                            }
                        }
                    }
                    for (double t = Clock.Now + 6; v == null && Clock.Now < t;) { v = PtFind(a[1]); if (v == null) await Wait(0.25); }
                    if (v == null)
                    {
                        if (trace) { await PtStep("shot missing_target"); throw new TimeoutException($"no live {a[1]} after 6s"); }
                        GD.Print($"pt: no {a[1]} in view"); break;
                    }
                    Vector3 goal = v.Root.GlobalPosition;
                    if (a[0] == "goto")
                    {
                        float want = a.Length > 2 ? F(a[2]) : 2.6f;
                        if (trace)
                        {
                            var last = Eye;
                            double sample = Clock.Now;
                            bool captured = false;
                            GD.Print($"pt: goto id={v.Id} goal={goal} left={v.Health} eye={Eye} distance={Eye.DistanceTo(goal):F1}m");
                            await ApproachTo(goal, want, async () =>
                            {
                                if (Clock.Now - sample < 5) return;
                                float moved = Eye.DistanceTo(last);
                                GD.Print($"pt: route t={Clock.Now - _ptStart:F1} id={v.Id} left={v.Health} eye={Eye} moved={moved:F1}m distance={Eye.DistanceTo(goal):F1}m");
                                if (!captured && moved < 1) { captured = true; await PtStep("shot route_stall"); }
                                sample = Clock.Now;
                                last = Eye;
                            });
                            if (Eye.DistanceTo(goal) > want + 0.8f)
                            {
                                await PtStep("shot route_timeout");
                                throw new TimeoutException($"goto {a[1]} outside reach after approach");
                            }
                        }
                        else await ApproachTo(goal, want);
                        await Wait(0.7);
                        // The sprint slides on past the stop: step back out to the reach a hand would use.
                        for (int k = 0; k < 20 && Eye.DistanceTo(v.Root.GlobalPosition) < want - 0.3f; k++)
                        {
                            PtFace(v);
                            _rigBack = true; await Wait(0.06); _rigBack = false; await Wait(0.2);
                        }
                    }
                    PtFace(v);
                    await Wait(0.3);
                    GD.Print($"pt: at {a[1]} {v.Id} ({v.Label}/{v.Def}) {Eye.DistanceTo(goal):0.0} m, prompt '{_interact.Prompt}'");
                    break;
                }
                case "closeto":
                {
                    // Short steps until our feet are within `d` of the target's (a downed body, a bag).
                    EntityView v = PtFind(a[1]);
                    float want = a.Length > 2 ? F(a[2]) : 1.5f;
                    float Feet() => v?.Root == null ? -1f : Frame.ToGodot(_predictor.State.Pos).DistanceTo(v.Root.GlobalPosition);
                    for (double end = Clock.Now + 15; v != null && Feet() > want && Clock.Now < end;)
                    {
                        PtFace(v);
                        _rigWalk = true; await Wait(0.1); _rigWalk = false; await Wait(0.3);
                    }
                    if (v != null) PtFace(v);
                    await Wait(0.3);
                    GD.Print($"pt: closeto {a[1]} feet {Feet():0.00} m, prompt '{_interact.Prompt}'");
                    break;
                }
                case "standoff":
                {
                    // standoff <who> <m>: tiny steps in or out until our feet are within ±0.12 m of m from the target's.
                    EntityView v = PtFind(a[1]);
                    float want = F(a[2]);
                    float Feet() => v?.Root == null ? -1f : Frame.ToGodot(_predictor.State.Pos).DistanceTo(v.Root.GlobalPosition);
                    for (double end = Clock.Now + 12; v != null && Math.Abs(Feet() - want) > 0.12f && Clock.Now < end;)
                    {
                        PtFace(v);
                        if (Feet() > want) _rigWalk = true; else _rigBack = true;
                        await Wait(0.04);
                        _rigWalk = false; _rigBack = false;
                        await Wait(0.35);
                    }
                    if (v != null) PtFace(v);
                    await Wait(0.3);
                    GD.Print($"pt: standoff {a[1]} feet {Feet():0.00} m, prompt '{_interact.Prompt}'");
                    break;
                }
                case "route":
                {
                    _rigWalk = true;
                    foreach (float[] wp in ParseWaypoints(System.IO.File.ReadAllText(a[1])))
                    {
                        var goal = new Vector3(wp[0], wp[1], wp[2]);
                        double legEnd = Clock.Now + 22, lastMove = Clock.Now;
                        Vector3 lastEye = Eye;
                        while (Clock.Now < legEnd && (goal - Eye).Length() >= 6f && !_selfDowned)
                        {
                            if ((Eye - lastEye).Length() > 0.3f) { lastEye = Eye; lastMove = Clock.Now; }
                            _rigJump = Clock.Now - lastMove > 0.7;
                            _fps.FaceToward(Eye, goal);
                            await Wait(0.2);
                        }
                    }
                    _rigWalk = false; _rigJump = false;
                    await Wait(0.6);
                    break;
                }
                case "grovewalk": await PtGroveWalk(a); break;
                case "walk": _rigWalk = true; await Wait(F(a[1])); _rigWalk = false; await Wait(0.5); break;
                case "back": _rigBack = true; await Wait(F(a[1])); _rigBack = false; await Wait(0.3); break;
                case "turn":
                case "pitch":
                {
                    float deg = Mathf.DegToRad(F(a[1]));
                    Vector3 up = Frame.Up(Eye), fwd = CameraForward.Slide(up).Normalized();
                    Vector3 look = a[0] == "turn" ? fwd.Rotated(up, -deg) * 10f : fwd * (10f * Mathf.Cos(deg)) + up * (10f * Mathf.Sin(deg));
                    _fps.FaceToward(Eye, Eye + look);
                    await Wait(0.2);
                    break;
                }
                case "e": OnInteract(); await Wait(1.0); break;
                case "gather":
                {
                    int n = int.Parse(a[1]);
                    string what = a.Length > 2 ? "node:" + a[2] : "node:";
                    int got = 0;
                    for (int k = 0; k < n; k++)
                    {
                        // The nearest such node within 60 m, live or not: a player waits out a
                        // respawn at the node in front of them rather than run to the next zone.
                        string sub = what[5..];
                        // A live one within 60 m first (a player walks to the next rock); else wait at the nearest.
                        EntityView v = Nearest(x => x.Type == EntityType.Node && x.Label.Contains(sub) && x.Health > 0 && x.Root.GlobalPosition.DistanceTo(Eye) < 60f)
                            ?? Nearest(x => x.Type == EntityType.Node && x.Label.Contains(sub) && x.Root.GlobalPosition.DistanceTo(Eye) < 60f);
                        if (v == null) { GD.Print($"pt: gather: no {what} within 60 m"); break; }
                        if (v.Health <= 0)
                        {
                            double w0 = Clock.Now;
                            if (Eye.DistanceTo(v.Root.GlobalPosition) <= 3.2f) PtFace(v);
                            while (v.Health <= 0 && Clock.Now - w0 < 200) await Wait(0.5);
                            GD.Print($"pt: gather: waited {Clock.Now - w0:0} s for {v.Label} to respawn");
                        }
                        if (Eye.DistanceTo(v.Root.GlobalPosition) > 3.2f) { await ApproachTo(v.Root.GlobalPosition, 2.4f); await Wait(0.6); }
                        PtFace(v);
                        await Wait(0.3);
                        OnInteract();
                        await PtWaitChannel(30);
                        if (_interact.Notice.StartsWith("+")) got++;
                        else { GD.Print($"pt: gather #{k + 1}: '{_interact.Notice}'"); if (_interact.Notice != "depleted") await Wait(1.0); }
                    }
                    GD.Print($"pt: gathered {got}/{n}; {PtState()}");
                    break;
                }
                case "holdf":
                {
                    _rigHoldF = true;
                    if (_seat != 0) PressInSeat();
                    else if (_interact.Target != 0) { _holdTarget = _interact.Target; _holdStart = Clock.Now; }
                    await Wait(F(a[1]));
                    _rigHoldF = false;
                    await Wait(0.5);
                    break;
                }
                case "buy":
                {
                    int n = a.Length > 2 ? int.Parse(a[2]) : 1;
                    int per = a.Length > 3 && a[3] == "x10" ? 10 : 1;   // "x10": the row's ×10 button
                    for (int k = 0; k < n; k++) { _net.Send(_interact.BuyCmd(NextCmdSeq(), a[1], 0, "", per)); await Wait(0.35); }
                    await Wait(0.5);
                    GD.Print($"pt: bought {a[1]} x{n}: notice '{_interact.Notice}' {PtState()}");
                    break;
                }
                case "sell":
                    _net.Send(_interact.SellCmd(NextCmdSeq(), a[1], int.Parse(a[2])));
                    await Wait(1.0);
                    GD.Print($"pt: sold {a[1]} x{a[2]}: {PtState()}");
                    break;
                case "equip":
                {
                    string slot = _character.Defs.SlotOf(a[1]);
                    ItemStack st = Array.Find(_character.Inventory ?? Array.Empty<ItemStack>(), s => s.item == a[1]);
                    if (st != null && !string.IsNullOrEmpty(slot)) _net.Send(_character.EquipCmd(NextCmdSeq(), slot, st));
                    await Wait(0.8);
                    break;
                }
                case "panel": OpenUiPanel(a[1]); await Wait(1.0); break;
                case "mapstop": _map.PressStop(rest); await Wait(.3); break;
                case "close": CloseAllPanels(); await Wait(0.4); break;
                case "craft":
                {
                    int q = a.Length > 2 ? int.Parse(a[2]) : 1;
                    bool ok; string why;
                    RecipeDef rd = _character.Defs.Recipes?.Find(x => x.Id == a[1]);
                    if (!_benchView.Open && rd != null && CraftRules.StationOf(rd) != "hand") { GD.Print($"pt: craft {a[1]}: the {CraftRules.StationOf(rd)} panel is not open"); break; }
                    if (_benchView.Open) { _benchView.List.SetQty(a[1], q); _benchView.Rebuild(); ok = _benchView.Press(a[1], out why); }
                    else
                    {
                        if (!_bagsView.Open) OpenPanel(_bagsView, _sheetView);
                        _bagsView.ShowCraft(true);
                        await Wait(0.5);
                        _bagsView.Craft.SetQty(a[1], q);
                        ok = _bagsView.Press(a[1], out why);
                    }
                    GD.Print($"pt: craft {a[1]} x{q}: {(ok ? "pressed" : "NOT pressed: " + why)}");
                    break;
                }
                case "tree":
                {
                    RecipeDef r = _character.Defs.Recipes?.Find(x => x.Id == a[1]);
                    if (r != null) _treeView.ShowFor(r);
                    await Wait(0.5);
                    break;
                }
                case "place":
                {
                    _lastPlaced = 0;
                    _net.Send(StructureRules.PlaceCmd(NextCmdSeq(), a[1]));
                    for (double t = Clock.Now + 4; _lastPlaced == 0 && Clock.Now < t && !_interact.Notice.Contains("no ") ;) await Wait(0.2);
                    GD.Print($"pt: place {a[1]}: structure {_lastPlaced} notice '{_interact.Notice}'");
                    await Wait(0.5);
                    break;
                }
                case "put":
                case "take":
                {
                    bool put = a[0] == "put";
                    int q = int.Parse(a[2]);
                    if (_machineView.Open && !_chestView.Open)
                    {
                        ItemStack st = Array.Find(_character.Inventory ?? Array.Empty<ItemStack>(), s => s.item == a[1]);
                        if (st != null) _machineView.Move(put, new ItemStack { item = st.item, qty = Math.Min(q, st.qty), grade = st.grade }, "in");
                    }
                    else
                    {
                        // A put moves what the bag holds (a drag of the whole stack), never more.
                        if (put) q = Math.Min(q, _character.Count(a[1]));
                        if (q > 0) _chestView.Move(put, a[1], q);
                    }
                    await Wait(0.8);
                    GD.Print($"pt: {a[0]} {a[1]} x{q}: chest '{_chestView.Status}' {PtState()}");
                    break;
                }
                case "takeall":
                {
                    foreach (ItemStack st in (_chestView.Stacks ?? new List<ItemStack>()).ToArray()) { _chestView.Move(false, st); await Wait(0.4); }
                    await Wait(0.6);
                    GD.Print($"pt: takeall: chest now {_chestView.Stacks?.Count ?? -1} stacks, status '{_chestView.Status}' {PtState()}");
                    break;
                }
                case "mopen":
                {
                    EntityView m = Nearest(v => v.Type == EntityType.Structure && MachineRules.IsMachine(_character.Defs, v.Def) && _interact.IsMine(v));
                    if (m == null) { GD.Print("pt: no machine of mine"); break; }
                    if (Eye.DistanceTo(m.Root.GlobalPosition) > 3.0f) { await ApproachTo(m.Root.GlobalPosition, 2.4f); await Wait(0.5); }
                    PtFace(m);
                    OpenMachine(m);
                    for (double t = Clock.Now + 4; _machineView.State == null && Clock.Now < t;) await Wait(0.2);
                    await Wait(0.5);
                    break;
                }
                case "min":
                {
                    foreach (ItemStack st in GradeRules.BagShown(_character))
                        if (st.item == a[1]) { _machineView.Move(true, st, "in"); await Wait(0.4); }
                    await Wait(0.6);
                    break;
                }
                case "mqueue":
                    _machineView.Qty = int.Parse(a[2]);
                    _machineView.Queue(a[1], int.Parse(a[2]));
                    await Wait(1.0);
                    GD.Print($"pt: mqueue {a[1]} x{a[2]}: jobs={_machineView.State?.jobs.Count ?? -1} status '{_machineView.Status}'");
                    break;
                case "mlink":
                {
                    uint chest = NearestLinkTarget(a.Length > 2 && a[2] == "vehicle");
                    _machineView.LinkNearest(a[1], a.Length > 2 && a[2] == "vehicle");   // the LINK NEAREST button
                    await Wait(1.0);
                    GD.Print($"pt: mlink {a[1]} -> {chest}: in={_machineView.State?.link_in} out={_machineView.State?.link_out} status '{_machineView.Status}'");
                    break;
                }
                case "mtake":
                {
                    foreach (ItemStack st in (_machineView.State?.Out ?? new List<ItemStack>()).ToArray()) { _machineView.Move(false, st, "out"); await Wait(0.4); }
                    await Wait(0.6);
                    GD.Print($"pt: mtake: {PtState()} status '{_machineView.Status}'");
                    break;
                }
                case "firemark":
                {
                    // Fire at `who` until the first armored marker (STOPPED / PEN), then grab the frame.
                    string who = a.Length > 3 ? a[3] : "hostile";
                    string mark = "";
                    _combatFeed.OnMarker = (head, armored, stopped) => { if (armored && mark == "") mark = stopped ? "STOPPED" : "PEN"; };
                    _net.Send(Character.ReloadCmd(NextCmdSeq()));
                    await Wait(0.6);
                    _rigFire = true;
                    for (double stopAt = Clock.Now + F(a[1]); Clock.Now < stopAt && mark == "" && !_selfDowned;)
                    {
                        EntityView tgt = PtFind(who);
                        if (tgt != null) _fps.FaceToward(Eye, tgt.Root.GlobalPosition + tgt.Root.GlobalPosition.Normalized() * 1.3f);
                        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    }
                    _rigFire = false;
                    _combatFeed.OnMarker = null;
                    await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
                    string mp = System.IO.Path.Combine(_ptDir, a[2] + ".png");
                    GD.Print($"pt: firemark '{mark}' shot {mp} {GetViewport().GetTexture().GetImage().SavePng(mp)} {PtState()}");
                    break;
                }
                case "fire":
                {
                    string who = a.Length > 2 ? a[2] : "hostile";
                    _net.Send(Character.ReloadCmd(NextCmdSeq()));
                    await Wait(0.6);
                    double stopAt = Clock.Now + F(a[1]);
                    _rigFire = true;
                    while (Clock.Now < stopAt && !_selfDowned && !_hud.Dead)
                    {
                        EntityView tgt = PtFind(who);
                        if (who == "player" && tgt != null && _downedIds.Contains(tgt.Id)) break; // down: stop shooting
                        if (tgt != null) _fps.FaceToward(Eye, tgt.Root.GlobalPosition + tgt.Root.GlobalPosition.Normalized() * (tgt.Type == EntityType.Player ? 1.2f : 1.3f));
                        await Wait(0.1);
                    }
                    _rigFire = false;
                    await Wait(0.3);
                    EntityView ft = PtFind(who);
                    GD.Print($"pt: fired at {who}: target {(ft == null ? "none" : $"{ft.Label} hp {ft.Health}/{ft.MaxHealth} downed={_downedIds.Contains(ft.Id)} dead={ft.Dead}")}; {PtState()}");
                    break;
                }
                case "fight":
                {
                    // fight <max s> <who> [range]: a player's fight -- aim at the nearest live <who> within range
                    // (centre of its body), hold the trigger, R when the magazine runs dry, until none is left
                    // in range, we go down, or time runs out. Logs kills, health, seconds.
                    string who = a.Length > 2 ? a[2] : "hostile";
                    float range = a.Length > 3 ? F(a[3]) : 40f;
                    double t0 = Clock.Now, stopAt = t0 + F(a[1]);
                    int minHp = _hud.Health, kills = 0;
                    var seen = new HashSet<uint>();
                    EntityView Live() => Nearest(v => v.Type == EntityType.Npc && Match(v, who, EntityType.Npc) && !v.Dead
                        && v.Root != null && v.Root.GlobalPosition.DistanceTo(Eye) < range);
                    while (Clock.Now < stopAt && !_selfDowned && !_hud.Dead)
                    {
                        EntityView tgt = Live();
                        if (tgt == null) break;
                        seen.Add(tgt.Id);
                        float h = (float)(_character.Defs.Npc(tgt.Label)?.EyeHeight ?? 1.4) * 0.75f;
                        Vector3 p = tgt.Root.GlobalPosition, aim = p + p.Normalized() * h;
                        _fps.FaceToward(Eye, aim);
                        // A player does not empty a magazine into a ridge: behind cover, walk at it.
                        bool hidden = Sfx.Occluded(Eye, aim, _colliders, _terrain);
                        _rigFire = !hidden;
                        _rigWalk = hidden || Eye.DistanceTo(aim) > 30f;
                        if (_character.Magazine == 0)
                        {
                            if (_character.Reserve == 0) { GD.Print("pt: fight: out of cells"); break; }
                            _net.Send(Character.ReloadCmd(NextCmdSeq())); await Wait(0.3);
                        }
                        minHp = Math.Min(minHp, _hud.Health);
                        await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                    }
                    _rigFire = false; _rigWalk = false;
                    foreach (uint id in seen) if (!_views.TryGet(id, out EntityView sv) || sv.Dead) kills++;
                    await Wait(0.5);
                    GD.Print($"pt: fight {who}: {kills}/{seen.Count} down in {Clock.Now - t0:0.0} s, lowest hp {minHp}, downed={_selfDowned} dead={_hud.Dead}; {PtState()}");
                    break;
                }
                case "drop":
                {
                    // drop <item> <qty>: Ctrl-click in the bag (lands 2 m ahead as a walk-over drop).
                    ItemStack st = Array.Find(_character.Inventory ?? Array.Empty<ItemStack>(), x => x.item == a[1]);
                    if (st != null) _net.Send(Character.DropCmd(NextCmdSeq(), st, Math.Min(int.Parse(a[2]), st.qty)));
                    await Wait(1.0);
                    GD.Print($"pt: drop {a[1]} x{a[2]}: {PtState()}");
                    break;
                }
                case "lootdrag":
                {
                    int index = int.Parse(a[1]);
                    ItemSlot from = null, to = null;
                    foreach (var cell in AssetRegistry.Descendants<ItemSlot>(_ui.Root))
                    {
                        if (!cell.IsVisibleInTree()) continue;
                        if (cell.LootSource == _lootView && !cell.Static && index-- == 0) from = cell;
                        if (cell.LootDestination == _lootView && cell.Item == "") to = cell;
                    }
                    if (from == null || to == null) { GD.Print("pt: missing loot drag endpoints"); break; }
                    var start = from.GetGlobalRect().GetCenter();
                    var end = to.GetGlobalRect().GetCenter();
                    void Mouse(InputEvent evt) => GetViewport().PushInput(evt,true);
                    Mouse(new InputEventMouseMotion { Position = start, GlobalPosition = start });
                    Mouse(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = start, GlobalPosition = start, ButtonMask = MouseButtonMask.Left });
                    for (int i = 1; i <= 10; i++)
                    {
                        var pos = start.Lerp(end,i / 10f);
                        Mouse(new InputEventMouseMotion { Position = pos, GlobalPosition = pos, Relative = (end-start)/10, ButtonMask = MouseButtonMask.Left });
                        await Wait(.025);
                    }
                    Mouse(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Position = end, GlobalPosition = end });
                    await Wait(.6);
                    GD.Print($"pt: lootdrag {PtState()}");
                    break;
                }
                case "lootstack": _lootView.TakeStack(int.Parse(a[1])); await Wait(.6); break;
                case "track": _missionLog.ToggleTracking(a[1]); if (_journalView.Open) _journalView.Rebuild(); await Wait(.25); break;
                case "lootall": _lootView.TakeAll(); await Wait(.6); break;
                case "loot":
                {
                    // loot [m]: every drop within m (default 40): walk to it and interact.
                    float r = a.Length > 1 ? F(a[1]) : 40f;
                    int n = 0;
                    for (int k = 0; k < 12; k++)
                    {
                        EntityView d = Nearest(v => v.Type == EntityType.Loot && v.Root != null && v.Root.GlobalPosition.DistanceTo(Eye) < r);
                        if (d == null) break;
                        await ApproachTo(d.Root.GlobalPosition, 2.2f);
                        await Wait(0.6);
                        if (_views.TryGet(d.Id, out _)) { PtFace(d); await Wait(0.3); OnInteract(); await Wait(0.8); _lootView.TakeAll(); await Wait(.5); }
                        n++;
                    }
                    GD.Print($"pt: loot: interacted with {n} drops; {PtState()}");
                    break;
                }
                case "board":
                {
                    // board: E on the nearest vehicle (drive seat), wait for the seat.
                    EntityView veh = Nearest(v => v.Type == EntityType.Vehicle);
                    if (veh == null) { GD.Print("pt: board: no vehicle"); break; }
                    _net.Send(Encode.Board(veh.Id, 1));
                    for (double t = Clock.Now + 4; _seat == 0 && Clock.Now < t;) await Wait(0.2);
                    GD.Print($"pt: board {veh.Id}: seat {_seat}");
                    break;
                }
                case "drive":
                {
                    // drive <who> <stop m>: seated, throttle on, steer by the heading of travel toward <who>.
                    EntityView goal = PtFind(a[1]);
                    float stop = a.Length > 2 ? F(a[2]) : 8f;
                    if (goal == null || _seat == 0 || !_views.TryGet(_seatVehicle, out EntityView car)) { GD.Print($"pt: drive: no goal/seat ({a[1]})"); break; }
                    double t0 = Clock.Now;
                    Vector3 last = car.Root.GlobalPosition;
                    _rigWalk = true;
                    while (Clock.Now - t0 < 120 && car.Root.GlobalPosition.DistanceTo(goal.Root.GlobalPosition) > stop)
                    {
                        await Wait(0.25);
                        Vector3 pos = car.Root.GlobalPosition, up = pos.Normalized();
                        Vector3 vel = (pos - last).Slide(up); last = pos;
                        Vector3 to = (goal.Root.GlobalPosition - pos).Slide(up);
                        if (vel.Length() < 0.05f) { _rigSteer = 0; continue; }
                        float side = vel.Normalized().Cross(to.Normalized()).Dot(up);
                        float ahead = vel.Normalized().Dot(to.Normalized());
                        _rigSteer = ahead < 0.2f ? (side > 0 ? -1 : 1) : Math.Abs(side) < 0.08f ? 0 : side > 0 ? -1 : 1;
                    }
                    _rigWalk = false; _rigSteer = 0;
                    await Wait(1.5);
                    GD.Print($"pt: drove to {a[1]}: {car.Root.GlobalPosition.DistanceTo(goal.Root.GlobalPosition):0.0} m in {Clock.Now - t0:0.0} s");
                    break;
                }
                case "leave":
                    _net.Send(Encode.Disembark());
                    for (double t = Clock.Now + 4; _seat != 0 && Clock.Now < t;) await Wait(0.2);
                    await Wait(0.5);
                    GD.Print($"pt: leave: seat {_seat}");
                    break;
                case "hold":
                {
                    // hold: open the cargo hold of the nearest vehicle (what holding F does).
                    EntityView hv = Nearest(v => v.Type == EntityType.Vehicle || v.Type == EntityType.Ship);
                    if (hv == null) { GD.Print("pt: hold: no vehicle"); break; }
                    if (Eye.DistanceTo(hv.Root.GlobalPosition) > 3.5f) { await ApproachTo(hv.Root.GlobalPosition, 3.0f); await Wait(0.5); }   // walk back to it first
                    PtFace(hv);
                    _chestView.OpenOn(hv.Id, CargoOf(hv));
                    _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                    _net.Send(StructureRules.PeekCmd(NextCmdSeq(), hv.Id));
                    await Wait(1.0);
                    GD.Print($"pt: hold {hv.Id} ({hv.Owner}) prompt '{_interact.Prompt}' status '{_chestView.Status}' stacks {_chestView.Stacks?.Count ?? -1}");
                    break;
                }
                case "open":
                {
                    // open [who]: a tap of F on a chest / bag (default my nearest chest): the panel opens on it.
                    EntityView c = PtFind(a.Length > 1 ? a[1] : "mine:structure.chest");
                    if (c == null) { GD.Print($"pt: open: none ({(a.Length > 1 ? a[1] : "chest")})"); break; }
                    PtFace(c);
                    await Wait(0.4);    // the server checks the look it last heard (a 20° cone at chest height)
                    OpenStructure(c);   // what the F tap does: a dropped bag opens as one, a chest as a chest
                    _net.Send(StructureRules.PeekCmd(NextCmdSeq(), c.Id));
                    await Wait(1.0);
                    GD.Print($"pt: open {c.Id} ({c.Def}) status '{_chestView.Status}' stacks {_chestView.Stacks?.Count ?? -1}");
                    break;
                }
                case "giveup":
                    _rigHoldG = true;
                    for (double t = Clock.Now + (a.Length > 1 ? F(a[1]) : 4); Clock.Now < t && _selfDowned;) await Wait(0.1);
                    _rigHoldG = false;
                    await Wait(0.5);
                    break;
                case "revive":
                case "execute":
                {
                    if (a[0] == "revive") { _rigInteract = true; _rigHoldF = true; }
                    else
                    {
                        uint t0 = _interact.Target;
                        if (t0 != 0 && _downedIds.Contains(t0)) { _rvTarget = t0; _rvKind = "execute"; _rvHoldStart = Clock.Now; }
                        _rigHoldG = true;
                    }
                    await Wait(a.Length > 1 ? F(a[1]) : 5);
                    _rigHoldF = false; _rigHoldG = false;
                    await Wait(0.5);
                    break;
                }
                case "signal":
                    System.IO.Directory.CreateDirectory(PtSync);
                    System.IO.File.WriteAllText(System.IO.Path.Combine(PtSync, a[1]), $"{Clock.Now}");
                    break;
                case "await":
                {
                    string f = System.IO.Path.Combine(PtSync, a[1]);
                    double w0 = Clock.Now, max = a.Length > 2 ? F(a[2]) : 300;
                    while (!System.IO.File.Exists(f) && Clock.Now - w0 < max) await Wait(0.25);
                    GD.Print($"pt: await {a[1]}: {(System.IO.File.Exists(f) ? "ok" : "TIMEOUT")} after {Clock.Now - w0:0.0} s");
                    break;
                }
                case "awaitdown":
                {
                    double w0 = Clock.Now, max = a.Length > 1 ? F(a[1]) : 120;
                    while (!_selfDowned && !_hud.Dead && Clock.Now - w0 < max) await Wait(0.2);
                    GD.Print($"pt: awaitdown: downed={_selfDowned} dead={_hud.Dead} after {Clock.Now - w0:0.0} s");
                    break;
                }
                case "awaitup":
                {
                    double w0 = Clock.Now, max = a.Length > 1 ? F(a[1]) : 120;
                    while ((_selfDowned || _hud.Dead) && Clock.Now - w0 < max) await Wait(0.2);
                    GD.Print($"pt: awaitup: downed={_selfDowned} dead={_hud.Dead} hp={_hud.Health} after {Clock.Now - w0:0.0} s");
                    break;
                }
                case "awaittargetdown":
                {
                    double w0 = Clock.Now, max = a.Length > 1 ? F(a[1]) : 60;
                    EntityView p = PtFind("player");
                    while (p != null && !_downedIds.Contains(p.Id) && Clock.Now - w0 < max) await Wait(0.2);
                    GD.Print($"pt: awaittargetdown: {(p != null && _downedIds.Contains(p.Id) ? "down" : "not down")} after {Clock.Now - w0:0.0} s");
                    break;
                }
                case "journalkey":
                {
                    OpenJournal();
                    await Wait(1.2);
                    GD.Print($"pt: journal: {_missionLog.Offers.Count} entries");
                    break;
                }
                case "repairtab": _benchView.RepairTab = true; _benchView.Rebuild(); await Wait(0.8); break;
                case "repair":
                {
                    bool ok = _benchView.PressRepair(out string why);
                    await Wait(1.2);
                    GD.Print($"pt: repair: {(ok ? "pressed" : why)} status '{_benchView.Status}' {PtState()}");
                    break;
                }
                case "awaitalarm": // until one of ours, or our party's, is being broken into
                    for (double t = Clock.Now + 60; !_alarms.Marks(Clock.Now).Any(m => m.State == VehicleAlarm.On) && Clock.Now < t;) await Wait(0.1);
                    break;
                case "lock": // lock [auto]: the key L at ours, tapped or held
                    TurnLock(a.Length > 1);
                    await Wait(0.6);
                    GD.Print($"pt: lock: '{_interact.Notice}' {string.Join(", ", _owned.All.Select(v => $"{v.Def} locked {v.Locked} auto {v.Auto}"))}");
                    break;
                case "vehicles":
                    foreach (var (name, where) in OwnRows(Frame.ToGodot(Viewer.Pos))) GD.Print($"pt: ours: {name}: {where}");
                    foreach (EntityView v in _views.All)
                        if (v.IsVehicle && v.Root != null) GD.Print($"pt: vehicle {v.Id} '{v.Label}' of '{v.Owner}' {v.PublicKind} at {Eye.DistanceTo(v.Root.GlobalPosition):0.0} m");
                    break;
                case "maccept":
                case "mturnin":
                {
                    // The board panel's ACCEPT / TURN IN buttons (UI/MissionPanels.cs), same bodies.
                    uint nb = NearestBoard();
                    EntityView board = nb != 0 && _views.TryGet(nb, out EntityView bv) ? bv : PtFind("npc.dispatcher");
                    _net.Send(a[0] == "maccept"
                        ? Encode.Cmd(NextCmdSeq(), Op.MissionAccept, $"{{\"id\":\"{a[1]}\"}}")
                        : Encode.Cmd(NextCmdSeq(), Op.MissionTurnin, $"{{\"npc\":{board?.Id ?? 0},\"id\":\"{a[1]}\"}}"));
                    if (a[0] == "maccept") _missionLog.OnAcceptSent(a[1]);
                    await Wait(1.2);
                    GD.Print($"pt: {a[0]} {a[1]}: notice '{_interact.Notice}' {PtState()}");
                    break;
                }
                case "leavesafe":
                {
                    // Walk on along the current facing until the security tag flips, then a few metres more.
                    _rigWalk = true;
                    for (double t = Clock.Now + 60; SafeAt(_predictor.State.Pos) && Clock.Now < t;) await Wait(0.2);
                    await Wait(a.Length > 1 ? F(a[1]) : 1.5);
                    _rigWalk = false;
                    await Wait(0.5);
                    GD.Print($"pt: leavesafe: safe={SafeAt(_predictor.State.Pos)} {PtState()}");
                    break;
                }
                case "quit": return false;
                default: GD.Print($"pt: unknown command {a[0]}"); break;
            }
            return true;
        }

        // ---- selftest ---------------------------------------------------------

        /// <summary>Every refusal code the server sends reads as words: none raw, none blank, none JSON.</summary>
        private static void PlaytestChecks(Action<string, bool> Check)
        {
            Check("salvage: confirmed counts, converted parts and a separate mission",
                SalvageFeedback.Progress(0, 0, false, false).Contains("0/10")
                && SalvageFeedback.Progress(6, 1, false, false).Contains("6/7")
                && SalvageFeedback.Progress(4, 2, false, false).Contains("ready")
                && SalvageFeedback.Progress(10, 0, false, false).Contains("ready")
                && SalvageFeedback.Progress(0, 0, true, false).StartsWith("First Scrap")
                && SalvageFeedback.Progress(0, 0, true, true) == "");
            Check("salvage: explain failures without guessing pending inventory",
                SalvageFeedback.Recovery("moved", "").Contains("stand still")
                && SalvageFeedback.Recovery("depleted", "").Contains("wait")
                && SalvageFeedback.Recovery("no_space", "").Contains("store")
                && SalvageFeedback.Recovery("out_of_range", "").Contains("closer")
                && SalvageFeedback.Recovery("cancel", "").Contains("retry")
                && SalvageFeedback.Recovery("other", "unchanged") == "unchanged");
            string[] codes =
            {
                "no_tool", "wrong_station", "locked", "depleted", "busy", "no_space", "out_of_range", "missing_materials",
                "missing_inputs", "unsellable", "equipped", "not_owned", "insufficient_credits", "cooldown", "unusable",
                "no_effect", "no_buyback", "no_stock", "dead", "downed", "safe_zone", "daily_limit", "no_room", "too_many",
                "not_yours", "no_account", "not_empty", "not_found", "not_wanted", "full", "not_repairable", "too_heavy", "pinned",
                "queue_full", "output_full", "no_job", "no_target", "bad_qty", "unknown_item", "unknown_recipe", "wrong_slot",
                "try_again", "not_downed", "self", "claimed", "no_bounty", "not_enough", "not_a_board", "not_a_fetch", "not_active",
                "already_active", "not_shareable", "no_party", "party_full", "already_member", "inviter_gone", "no_invite",
                "not_gathering", "wrong_target",
                "no_slot", "wrong_class", "occupied", "empty", "bag_full", "wrong_ammo", "no_ammo",
            };
            var raw = new List<string>();
            foreach (string c in codes)
            {
                string t = Refusals.Text(c);
                if (t == "" || t.Contains('_') || t == c.Replace('_', ' ') || t.Contains('{')) raw.Add(c);
            }
            Check($"refusals: every server code has words ({codes.Length} codes{(raw.Count > 0 ? "; raw: " + string.Join(",", raw) : "")})", raw.Count == 0);
            Check("refusals: the body's code is read, junk is \"refused\"", Refusals.CodeOf("{\"reason\":\"daily_limit\"}") == "daily_limit"
                && Reason("{\"reason\":\"downed\"}").StartsWith("you are down") && Reason("not json") == "refused");
            Check("refusals: the machine panel falls back to the table, never the code",
                MachineRules.Explain("output_full", false) == Refusals.Text("output_full") && MachineRules.Explain("missing_materials", false) == "you are missing materials");

            // Playtest 2026-12-20: a kill job's payout rode only the event; the wallet stayed stale and the notice could expire unseen.
            {
                var ml = new MissionLog();
                ml.Offers.Add(new MissionRow { id = "mission.cull", type = "kill", name = "Pest control", reward = 200 });
                ml.State["mission.cull"] = new MissionStateRow { active = true, count = 3 };
                ml.OnComplete("{\"id\":\"mission.cull\",\"credits\":200}");
                ml.OnComplete("{\"id\":\"mission.bounty.x\",\"credits\":50}");
                bool stale = ml.TakeWalletStale() && !ml.TakeWalletStale();
                string first = ml.PayoutBanner(100f);          // shown at 100
                string still = ml.PayoutBanner(104f);
                string second = ml.PayoutBanner(105.5f);       // first expired: second starts now
                string secondLater = ml.PayoutBanner(110f);    // 4.5 s into the second
                string gone = ml.PayoutBanner(111f);
                Check("mission payout: completion asks for the wallet once; the notice names the job and the reward; two queue, neither dropped",
                    stale && first != null && first.Contains("PEST CONTROL") && first.Contains("+200 CR") && first.Contains("+1 more")
                    && still == first && second == "MISSION COMPLETE  ·  +50 CR" && secondLater == second && gone == null
                    && ml.State["mission.cull"].done == 1 && !ml.State["mission.cull"].active);
                var killRow = new MissionRow { id = "k", type = "kill", text = "cull 4", reward = 200 };
                var fetchRow = new MissionRow { id = "f", type = "fetch", reward = 30 };
                Check("journal board: a kill job says it pays on the spot and, once paid, that it was; a fetch says neither; the hand-in refusal says why",
                    JournalView.BoardSub(killRow, new MissionStateRow { done = 1 }).Contains("no hand-in") && JournalView.BoardSub(killRow, new MissionStateRow { done = 1 }).Contains("done, paid")
                    && JournalView.BoardSub(killRow, null) == "cull 4  ·  200 cr  ·  paid on the spot, no hand-in"
                    && JournalView.BoardSub(fetchRow, new MissionStateRow()) == "30 cr"
                    && Refusals.Text("not_a_fetch").Contains("pay the moment"));
                Check("character sheet: the server's name for us, then the chosen row, never the host name",
                    CharacterView.SheetName("Nova", "") == "Nova" && CharacterView.SheetName("", "Kade") == "Kade"
                    && CharacterView.SheetName("", "") == "you" && CharacterView.SheetName(null, null) != System.Environment.MachineName);
            }

            // FIRST STEPS (staged): a fresh character is on stage 1 line 1; a drill and mining XP is line 4;
            // a later line ticks the earlier ones inside a stage; stage 3 waits for a loaded hold AND a filled chest.
            Func<string, string> key = _ => "F";
            var planRecipes = new List<RecipeDef>
            {
                new() { Id = "recipe.mat.parts", Inputs = new() { new() { Item = "mat.scrap", Qty = 3 } }, Output = new() { Qty = 1 } },
                new() { Id = "recipe.tool.drill.crude", Inputs = new() { new() { Item = "mat.scrap", Qty = 4 }, new() { Item = "mat.parts", Qty = 2 } } }
            };
            DrillGuide? Plan(int scrap, int parts = 0, int tools = 0) => DrillGuide.Plan(planRecipes,
                id => id == "mat.scrap" ? scrap : id == "mat.parts" ? parts : id == "tool.drill.crude" ? tools : 0, false);
            Check("drill plan: missing scrap, parts progress and live costs",
                Plan(9)?.Scrap == 1 && Plan(10) is { Ready: true, Parts: 2 } &&
                Plan(7, 1) is { Ready: true, Parts: 1 } && Plan(4, 2) is { Ready: true, Parts: 0 });
            string Workshop(int scrap, int parts = 0, int tools = 0, bool job = false) =>
                Haven.WorkshopHint(Plan(scrap, parts, tools), scrap, job, "K", "L", true);
            Check("Haven: First Scrap takes priority until turn-in",
                Workshop(9, job: true).Contains("9 / 10") && Workshop(10, job: true).Contains("[L] Turn in 10") &&
                Workshop(0).Contains("10 more") && Workshop(9).Contains("1 more"));
            Check("Haven: drill route follows parts, inventory and remapped controls",
                Workshop(10).Contains("[K] Backpack") && Workshop(10).Contains("Sorted Parts ×2") &&
                Workshop(7, 1).Contains("Sorted Parts ×1") && Workshop(4, 2).Contains("Craft Crude Drill") &&
                Workshop(0, 0, 1).Contains("Equip") &&
                Haven.WorkshopHint(new DrillGuide(0,0,4,true,true), 0, false, "K", "L", true) == "");
            int AfterHandMining(int scrap) => FirstStepsRules.Current(FirstStepsRules.Compute(
                new LoopState { Guide = Plan(scrap), Xp = id => id == "mining" ? 5 : 0 }, _ => "K")[0].Steps);
            Check("drill plan: hand mining cannot skip scrap or crafting",
                AfterHandMining(9) == 0 && AfterHandMining(10) == 1);
            var pendingTool = FirstStepsRules.Compute(new LoopState { Guide = Plan(0, 0, 1) }, _ => "K")[0];
            Check("drill plan: owned is not equipped and uses the remapped bag key",
                FirstStepsRules.Current(pendingTool.Steps) == 1 && pendingTool.Steps[1].Text.Contains("(K, BAG)"));
            var fresh = FirstStepsRules.Compute(new LoopState(), key);
            var drilled = FirstStepsRules.Compute(new LoopState { Count = i => i == "tool.drill.crude" ? 1 : 0, Xp = x => x == "mining" ? 5 : 0 }, key);
            var kitted = FirstStepsRules.Compute(new LoopState { WearsArmor = true }, key);
            var fought = FirstStepsRules.Compute(new LoopState { WearsArmor = true, Weapon = true, MissionDone = m => m == "mission.cull.wild" }, key);
            var base1 = FirstStepsRules.Compute(new LoopState { WearsArmor = true, Repaired = true, OwnsChest = true, HoldLoaded = true }, key);
            var vet = FirstStepsRules.Compute(new LoopState { WearsArmor = true, Repaired = true, CraftedArmor = true, Banked = true, Fitted = true, InParty = true, MissionDone = m => m == "mission.cull" }, key);
            Check("first steps: stages 1-4; fresh = 1.1, drilled = 1.4, kit = stage 2, fought = repair, chest+hold = smelter wait, veteran done",
                fresh.Count == 4 && FirstStepsRules.CurrentStage(fresh) == 0 && FirstStepsRules.Current(fresh[0].Steps) == 0
                && FirstStepsRules.Current(drilled[0].Steps) == 3 && FirstStepsRules.CurrentStage(kitted) == 1
                && FirstStepsRules.Current(fought[1].Steps) == 3
                && FirstStepsRules.CurrentStage(base1) == 2 && FirstStepsRules.Current(base1[2].Steps) == 2
                && FirstStepsRules.CurrentStage(vet) == -1);
            Check("first steps: an attachment owned points at the gunsmith; repaired = max under the quality's max",
                FirstStepsRules.Compute(new LoopState { OwnsAttachment = true }, k => k == "gunsmith" ? "N" : "F")[3].Steps[1].Text.Contains("gunsmith (N)")
                && FirstStepsRules.WasRepaired(100, 50, 97) && !FirstStepsRules.WasRepaired(100, 50, 100) && !FirstStepsRules.WasRepaired(100, 17, 90));
            FirstStepsNormalPathCheck(Check, Plan);
            // Stage 3's last line: a piece I made counts in the bag and worn; bought or someone else's does not.
            {
                Func<string, ItemDef> armorDef = id => id.StartsWith("armor.") ? new ItemDef { Armor = new ArmorDef() } : new ItemDef();
                var mine = new ItemStack { item = "armor.boots.scout", uid = 7, maker = "Nova" };
                var bought = new ItemStack { item = "armor.boots.scout", uid = 8, maker = "" };
                var theirs = new ItemStack { item = "armor.boots.scout", uid = 9, maker = "Rival" };
                var gun = new ItemStack { item = "weapon.sidearm", uid = 10, maker = "Nova" };
                Check("first steps: crafted armor counts in the bag and when worn, not bought, not another maker's, not a gun",
                    FirstStepsRules.MadeArmor(new[] { mine }, new ItemStack[0], armorDef, "Nova")
                    && FirstStepsRules.MadeArmor(new ItemStack[0], new[] { mine }, armorDef, "Nova")
                    && !FirstStepsRules.MadeArmor(new[] { bought, gun }, new[] { theirs }, armorDef, "Nova"));
            }
            // A heavy output warns before CRAFT: the bench (25 kg) on a 49 kg bag pins a 40 kg carrier.
            var wdefs = Defs.Parse("{\"items\":{\"structure.bench\":{\"name\":\"Workbench\",\"weight\":25},\"comp.frame\":{\"name\":\"Frame\",\"weight\":1.4},\"mat.rod\":{\"name\":\"Rod\",\"weight\":0.3}}}");
            var benchR = new RecipeDef { Id = "b", Output = new ItemQtyDef { Item = "structure.bench", Qty = 1 }, Inputs = new List<ItemQtyDef> { new ItemQtyDef { Item = "comp.frame", Qty = 1 } } };
            var rodR = new RecipeDef { Id = "r", Output = new ItemQtyDef { Item = "mat.rod", Qty = 2 } };
            Check("craft: a heavy output that would pin says PINNED, one that overloads says so, a light or fitting one says nothing",
                CraftRules.WeightNote(wdefs, benchR, 1, 49, 40.3).Contains("PINNED") && CraftRules.WeightNote(wdefs, benchR, 1, 30, 40.3).Contains("overloaded")
                && CraftRules.WeightNote(wdefs, benchR, 1, 5, 40.3) == "" && CraftRules.WeightNote(wdefs, rodR, 10, 30, 40.3) == "" && CraftRules.WeightNote(wdefs, rodR, 1, 59, 40.3) == "");
            Check("shop: ×10 on a stackable row the wallet and today's cap cover; none on a pistol, a short wallet or a cap under 10",
                Interaction.BulkQty(300, 2, 100, 0, 0) == 10 && Interaction.BulkQty(1, 200, 5000, 0, 0) == 0
                && Interaction.BulkQty(300, 2, 15, 0, 0) == 0 && Interaction.BulkQty(50, 10, 1000, 20, 5) == 0
                && Interaction.BulkQty(50, 10, 1000, 20, 12) == 10);
            // Repair (loop polish 2): vendor gear and Crude/Standard patch with scrap, Fine crafted keeps the plate.
            var vend = new ItemDef { Repair = new ItemQtyDef { Item = "mat.plate.steel", Qty = 2 }, RepairBasic = new ItemQtyDef { Item = "mat.scrap", Qty = 4 }, Vendor = true };
            var made = new ItemDef { Repair = vend.Repair, RepairBasic = vend.RepairBasic };
            Check("repair: vendor gear and quality <= 40 take scrap; a quality-60 crafted piece takes its plate",
                UI.BenchView.RepairCost(vend, new ItemStack { uid = 1, quality = 50, dur = 50, dur_max = 100 }) == ("mat.scrap", 2)
                && UI.BenchView.RepairCost(made, new ItemStack { uid = 1, quality = 17, dur = 45, dur_max = 90 }).Item == "mat.scrap"
                && UI.BenchView.RepairCost(made, new ItemStack { uid = 1, quality = 60, dur = 50, dur_max = 100 }) == ("mat.plate.steel", 1)
                && UI.BenchView.RepairLine("Scrap", 2, 0, true).Contains("you have 0") && UI.BenchView.RepairLine("Scrap", 2, 0, true).Contains("wreck"));
            Check("danger banner: inside the camp's radius its warning, far away nothing",
                DangerRules.Pick(new[] { ("CAMP!", 75.0, 30.0), ("OUT", 60.0, 200.0) }) == "CAMP!" && DangerRules.Pick(new[] { ("CAMP!", 75.0, 80.0) }) == "");

            // A depleted node's prompt counts down from when it was seen to go; seen already gone = an upper bound.
            Check("respawn text: m:ss, seconds, any moment, and the unknown start",
                Interaction.RespawnText(120, 100, 130) == "back in 1:30" && Interaction.RespawnText(120, 100, 200) == "back in 20 s"
                && Interaction.RespawnText(120, 100, 400) == "back any moment" && Interaction.RespawnText(120, -1, 400) == "back within 2 min");

            // CRAFT tab: makeable first, then allowed, then locked, order kept inside a band.
            var rs = new List<RecipeDef> { new RecipeDef { Id = "lock" }, new RecipeDef { Id = "a1" }, new RecipeDef { Id = "make" }, new RecipeDef { Id = "a2" } };
            var ranked = CraftRules.Ranked(rs, r => r.Id == "make", r => r.Id != "lock");
            Check("downed: revive offered only inside the server's 2 m reach",
                DownedLine("Rival", 2.8f, "bare hands, 4 s", true, "F", "G") == "Rival  ·  down  ·  step closer to revive"
                && DownedLine("Rival", 1.5f, "bare hands, 4 s", true, "F", "G") == "hold F  ·  revive Rival (bare hands, 4 s)  ·  hold G  ·  execute");
            var fetch = new MissionRow { type = "fetch", item = "mat.scrap", count = 10 };
            Check("journal: a fetch bar shows what is carried (capped), a kill the server's count",
                UI.JournalView.Progress(fetch, 0, _ => 13) == 10 && UI.JournalView.Progress(fetch, 0, _ => 4) == 4
                && UI.JournalView.Progress(new MissionRow { type = "kill", count = 5 }, 2, _ => 9) == 2);
            Check("craft: ranked makeable, allowed (order kept), locked", string.Join(",", ranked.ConvertAll(r => r.Id)) == "make,a1,a2,lock");

            // Bodies: a remote body whose standing axis is within 0.6 m of the camera is not drawn;
            // touching bodies (0.7 m), a reviver's eye over a lying body and a head-height pass stay drawn.
            Vector3 up = Vector3.Up;
            Check("bodies: a body within 0.6 m of the camera hides; touching (0.7 m) stays drawn",
                EntityViews.TooNearCamera(new Vector3(0.4f, 1.6f, 0), Vector3.Zero, up)
                && EntityViews.TooNearCamera(new Vector3(0.1f, 2.1f, 0), Vector3.Zero, up)
                && !EntityViews.TooNearCamera(new Vector3(0.7f, 1.6f, 0), Vector3.Zero, up)
                && !EntityViews.TooNearCamera(new Vector3(0.3f, 2.5f, 0), Vector3.Zero, up));

            // The machine panel names a link in words, never by entity id.
            Check("machine: a link reads \"your chest  ·  4 m\", never an id",
                MachineRules.LinkName("Chest", "", 4.2f) == "your chest  ·  4 m" && MachineRules.LinkName("Chest", "Ana", -1) == "Ana's chest"
                && MachineRules.LinkName("rover hold", "", 5f) == "your rover hold  ·  5 m");

            // Your own dropped bag reads "your", someone else's names them; the countdown runs at the server's time scale.
            var bagDefs = Defs.Parse("{\"items\":{\"bag.body\":{\"name\":\"Dropped Bag\",\"kind\":\"structure\",\"verb\":\"Loot\"}},\"constants\":{\"time_scale\":0.1}}");
            Check("bag: your own bag's prompt reads \"loot your dropped bag\", another's names them",
                Interaction.StructurePrompt("F", bagDefs, "bag.body", "Nova", false, 0, yours: true) == "F  ·  loot your dropped bag"
                && Interaction.StructurePrompt("F", bagDefs, "bag.body", "Rival", false) == "F  ·  loot dropped bag (Rival's)");
            Check("respawn text: runs at defs constants.time_scale (absent = 1)",
                bagDefs.TimeScale == 0.1 && Defs.Parse("{}").TimeScale == 1.0
                && Interaction.RespawnText(120, 100, 105, bagDefs.TimeScale) == "back in 7 s"
                && Interaction.RespawnText(120, -1, 400, bagDefs.TimeScale) == "back within 12 s");

            // The display font (Staatliches) draws every glyph the UI's own strings use.
            Font font = Styles.Display;
            if (font == null && FileAccess.FileExists("res://fonts/Staatliches-Regular.ttf"))
            {
                // A checkout not yet imported: the same TTF, read raw.
                var ttf = new FontFile();
                if (ttf.LoadDynamicFont(ProjectSettings.GlobalizePath("res://fonts/Staatliches-Regular.ttf")) == Error.Ok) font = ttf;
            }
            var ui = new List<string> { "·—…×−°–»«›‹^√%:/()+'\"", UI.Hotbar.Label(UI.Hotbar.Row), MachineRules.LinkName("Chest", "Ana", 4),
                Interaction.RespawnText(120, 100, 130), DownedLine("Rival", 1.5f, "bare hands, 4 s", true, "F", "G"), MachineRules.StalledText("output_full") };
            foreach (string c in codes) ui.Add(Refusals.Text(c));
            var missing = new SortedSet<char>();
            if (font != null)
                foreach (string s in ui)
                    foreach (char ch in s.ToUpperInvariant() + s)
                        if (ch > ' ' && !font.HasChar(ch)) missing.Add(ch);
            Check($"font: the display font has every glyph the UI strings use{(font == null ? " (font not loaded)" : missing.Count > 0 ? "; missing: " + string.Join(" ", missing) : "")}",
                font != null && missing.Count == 0);
        }

        /// <summary>
        /// #157: the intended FIRST STEPS path, one real milestone at a time. After each, the card
        /// must stand on exactly the next line, with nothing after it ticked. Every milestone is
        /// reached in order, so this holds whatever is decided about shortcuts (docs/QA-STATUS.md #157).
        /// </summary>
        private static void FirstStepsNormalPathCheck(Action<string, bool> Check, Func<int, int, int, DrillGuide?> plan)
        {
            var bag = new Dictionary<string, int>();
            var xp = new Dictionary<string, long>();
            var missions = new HashSet<string>();
            int Has(string id) => bag.TryGetValue(id, out int n) ? n : 0;
            var s = new LoopState
            {
                Count = Has,
                Xp = id => xp.TryGetValue(id, out long x) ? x : 0,
                MissionDone = missions.Contains,
            };
            bool drillWorn = false;
            Func<string, ItemDef> def = id => id.StartsWith("armor.") ? new ItemDef { Armor = new ArmorDef() } : new ItemDef();
            var made = new ItemStack { item = "armor.gloves.scout", uid = 7, maker = "Nova" };

            // After the milestone: the stage and line (1-based, as the card prints them) the player should read; 0.0 = path done.
            var path = new (string What, System.Action Do, int Stage, int Line)[]
            {
                ("spawned", () => { }, 1, 1),
                ("9 scrap", () => bag["mat.scrap"] = 9, 1, 1),
                ("10 scrap", () => bag["mat.scrap"] = 10, 1, 2),
                ("drill crafted, not worn", () => { bag["mat.scrap"] = 0; bag["tool.drill.crude"] = 1; }, 1, 2),
                ("drill worn", () => drillWorn = true, 1, 3),
                ("ore drilled", () => xp["mining"] = 5, 1, 4),
                ("First Scrap paid", () => { missions.Add("mission.first_scrap"); s.Credits = 180; }, 1, 5),
                ("Scout Gloves bought and worn", () => { s.Credits = 60; s.WearsArmor = true; }, 2, 1),
                ("steel smelted", () => { bag["mat.steel"] = 1; xp["smithing"] = 19; }, 2, 2),
                ("pulser owned", () => s.Weapon = true, 2, 3),
                ("Pest control paid", () => missions.Add("mission.cull.wild"), 2, 4),
                ("worn gear repaired", () => s.Repaired = FirstStepsRules.WasRepaired(100, 50, 97), 3, 1),
                ("workbench placed", () => s.OwnsBench = true, 3, 2),
                ("chest placed", () => s.OwnsChest = true, 3, 3),
                ("rover hold loaded, not yet unloaded", () => s.HoldLoaded = true, 3, 3),
                ("unloaded into own chest", () => s.ChestFilled = true, 3, 4),
                ("smelter placed", () => s.Machine = true, 3, 5),
                ("chests linked in and out", () => s.Linked = true, 3, 6),
                ("armor crafted", () => s.CraftedArmor = FirstStepsRules.MadeArmor(new[] { made }, Array.Empty<ItemStack>(), def, "Nova"), 4, 1),
                ("banked", () => s.Banked = true, 4, 2),
                ("attachment crafted, not fitted", () => s.OwnsAttachment = true, 4, 2),
                ("attachment fitted", () => s.Fitted = true, 4, 3),
                ("in a party", () => s.InParty = true, 4, 4),
                ("Thin the herd paid", () => missions.Add("mission.cull"), 0, 0),
            };
            string wrong = "";
            foreach (var (what, act, stage, line) in path)
            {
                act();
                // What Boot's DrillGuide.Plan(..., equipped) hands the card: a worn drill leaves nothing to make.
                s.Guide = plan(Has("mat.scrap"), Has("mat.parts"), Has("tool.drill.crude")) is DrillGuide g ? g with { Equipped = drillWorn } : null;
                var stages = FirstStepsRules.Compute(s, _ => "F");
                int si = FirstStepsRules.CurrentStage(stages);
                int li = si < 0 ? -1 : FirstStepsRules.Current(stages[si].Steps);
                bool ahead = si >= 0 && (stages[si].Steps.FindLastIndex(x => x.Done) > li
                    || stages.FindLastIndex(x => x.Steps.Exists(y => y.Done)) > si);
                if (si + 1 != stage || li + 1 != line || ahead)
                {
                    wrong = $"; after \"{what}\": at {si + 1}.{li + 1}{(ahead ? " with a later line ticked" : "")}, want {stage}.{line}";
                    break;
                }
            }
            Check($"first steps: the normal path, stages 1-4, one milestone at a time ({path.Length} states){wrong}", wrong == "");
        }
    }
}
