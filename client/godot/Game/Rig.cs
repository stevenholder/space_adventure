// The screenshot rig: the -ui* flags that stage a picture for the C60/C61
// galleries in test/out/ui/. Everything on screen is the server's real word;
// the rig only pushes the buttons a hand would, then saves the frame.
//
// A partial of Boot so it can drive the same fields the frame loop reads;
// split out so Boot.cs stays the game and this stays QA. Coroutines became
// async methods: Godot resumes an awaited continuation on the main thread,
// so a `await Wait(s)` is a `yield return new WaitForSeconds(s)`.
//
//   -uiShot <path>          save a PNG once the scene settles (after -uiShotAfter s, default 8)
//   -uiPanel <name>         open bags|sheet|map|account|journal|party|skills|debug|menu|settings|controls first
//   -uiMenuChars            with -uiPanel menu: show the CHARACTERS button without a session
//   -uiLeave                with -uiPanel menu: press CHARACTERS (leave the world for the select)
//   -uiMenuCheck            with -uiPanel menu: exercise both submenus using isolated preferences
//   -uiRebind <id>=<Key>    with -uiPanel controls: rebind that action by a real key event, report, undo
//   -uiRoute <json>         walk a solved route (test/out/route-*.json) before anything else
//   -uiDemo                 stage two wounded grunts and the combat feed near spawn
//   -uiHeadshot             with -uiDemo: the hit marker is a headshot's (Phase 28)
//   -uiFace <kind>          aim at the nearest target|npc|hostile|player|wounded|rover|rock|mast
//   -uiPitch <deg> [-uiYaw <deg>]  look down/up and turn, from where the rig stands
//   -uiBuy <item>           E at the faced shopkeeper, buy it, equip it (a REAL weapon)
//   -uiFireNow <secs>       re-apply -uiPitch/-uiYaw, then hold the trigger that long
//   -uiFireHold             with -uiFireNow: keep holding it through the shot (the bloomed crosshair, Phase 28)
//   -uiClaim                claim the priority bounty like the journal button, report the log
//   -uiDeathDemo            show the death screen (local flag only) for a shot
//   -uiGatherDemo [tool.*]  a local iron node + wreck ahead and the channel bar (Phase 12); a tool: at work in the hands
//   -uiHotbarDemo           medkit on 1 (cooling), scanner on Q, from a faked bag (Phase 13)
//   -uiShift                hold the hotbar's Shift row for the shot
//   -uiDollDrag <px>        with -uiPanel sheet: drag across the doll to turn it
//   -uiTip <title>          with -uiPanel sheet: hover that stat/skill to raise its tooltip
//   -uiHotbarDragDemo       with -uiPanel backpack: drag the first bag cell onto slot 4, report
//   -uiSellDemo             with the shop open: sell the first -uiBuy item, report the buyback count
//   -uiBuyback              show the shop's BUYBACK tab
//   -uiRetreat <secs>       with the shop open, walk backwards that long; report whether it closed
//   -uiApproach <m>         then walk toward it until within that many metres
//   -uiReface <kind>        re-pick a target on arrival
//   -uiFire <secs>          reload and hold the trigger on it
//   -uiQuest                accept the starter mission at the board, wait for a party invite
//   -uiLamp                 swing the sun onto whatever the camera ends up looking at
//   -uiBoard [-uiSeat n]    after any -uiBuy/-uiWield: walk to the nearest rover and take seat n (default 1, the driver's)
//   -rigArmed               show the rig without a purchase
//   -rigBody <asset>        the local body for a shot (char.ubc, char.player.f, ...)
//   -uiAim                  hold aim-down-sights for the shot
//   -uiWalk                 walk forward through the shot
//   -uiCrouch <s>           0: crouch all the time; else in the last second of every s
//                           (with -uiWalk it slides). -uiRoll <s>: roll that often while it moves
//   -uiStrafe               step right through the shot
//   -uiTurn <px>            turn right <px> mouse pixels a frame through the shot (arm sway)
//   -uiFlinch <secs>        nearest body flinches; shot that far in
//   -uiDie <secs>           nearest body plays its death; shot that far in
//   -uiFaceHeight <m>       with -uiFace: aim that far above the target's feet
//   -uiReload <secs>        start the reload motion and shoot that far into it
//   -uiLowered              lower the rifle as if a wall were in the way
//   -uiWield melee          after -uiBuy: put the melee weapon in hand (Tab)
//   -rigEquip <item> -rigStrip -rigFit [all|ids] -rigAmmo <type> -uiGunsmith [slot] -uiFitSheet <prefix>
//                           Phase 32 (Boot.Phase32.cs): equip a carried gun, strip / fit attachments with
//                           real mod cmds, load an ammo type, open the gunsmith with a pick, a hip+ADS sheet
//   -uiSwing <secs>         swing what is in hand; shoot that far into it
//   -uiFpSheet              with -uiShot: every first-person pose of the hold (code poses, reload / swing curves frozen), one PNG each
//   -uiFpSheetOnly <prefix>[,<prefix>] with -uiFpSheet: only the poses named so (fp_reload, fp_attack, fp_attack_spin; a comma list: fp_idle,fp_ads)
//   -uiSwap <item>          with -uiMotion: no routine, only a swap to that weapon
//   -uiMotion <csv>         with -uiShot: no shot; a per-frame record of the first-person hands and weapon (tools/fp_motion.py)
//   -uiFpOrbit <yaw>[,<pitch>[,<dist>]]  the shot (or -uiFpSheet) from a camera circling the weapon's grip, first-person
//                           layer only: yaw 0 behind / 90 right / 180 front / 270 left, pitch -90 below; dist default 0.6 m;
//                           a 4th value 1 circles the weapon's `fore` (the support hand) instead
//   -uiUse <item>           use / throw it (-uiUseWait <secs>, default 0.6)
//   -uiChat                 three fake chat lines and the input line open (Phase 20)
//   -uiCraft <recipe> [-uiCraftQty n] [-uiCraftWait s]  Phase 22: a hand recipe opens the backpack's
//                           CRAFT tab; a bench/forge recipe walks to the nearest station of that kind
//                           and opens it; presses CRAFT, waits s (default 1.5) so the shot shows the bar
//   -uiPanel craft          the backpack on its CRAFT tab
//   -uiPlace <item> [-uiPickUp]  Phase 23: place a structure item from the bag (the server's
//                           SA_START must give it, e.g. structure.bench=1), face it, report the
//                           prompt; -uiPickUp then holds F on it so the shot carries the bar
//   -uiChest                Phase 23: place a structure.chest (SA_START), open it, move the
//                           first three bag stacks in, shoot the panel
//   -uiSite                 Phase 24: place site.dock (SA_START), deliver every bag stack its bill
//                           wants (a partial bill: ~43 %), close the panel, back off, face the
//                           ghost; reports prompt, pct and the label over it
//   -uiDeliver              Phase 24: the same, but the shot is the deliver panel after the
//                           right-clicks (bag left, bill right, title DOCK SITE · 43 %)
//   -uiDockRover            Phase 24: place site.dock, deliver the whole bill (SA_START carries
//                           it), wait for the swap to structure.dock, open the dock, craft
//                           recipe.vehicle.rover, wait <= 35 s for the rover, face it and the dock

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private async Task CheckMenuPages()
        {
            void Click(string title)
            {
                foreach (var button in AssetRegistry.Descendants<Button>(this))
                    if (button.IsVisibleInTree() && button.Text == title)
                    {
                        button.EmitSignal(BaseButton.SignalName.Pressed);
                        return;
                    }
                throw new InvalidOperationException($"Missing button {title}");
            }
            async Task Tap(Key key)
            {
                foreach (bool down in new[] { true, false })
                    Godot.Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = key, Keycode = key, Pressed = down });
                await Wait(.2);
            }
            Click("Settings");
            await Wait(.3);
            var values = new Queue<double>(new[] { .85, 1.25, .45, .7 });
            foreach (var slider in AssetRegistry.Descendants<HSlider>(this))
                if (slider.IsVisibleInTree()) slider.Value = values.Dequeue();
            Click("Compact");
            await Wait(.2);
            Click("Left");
            await Wait(.2);
            await Tap(Key.Escape);
            var saved = new UI.Settings();
            saved.Load();
            if (!_gameMenu.Open || !Mathf.IsEqualApprox(saved.UiScale,.85f)) throw new InvalidOperationException("Settings persistence or back navigation failed");
            if (!saved.Compact || !saved.ObjectiveLeft || !Mathf.IsEqualApprox(saved.TextScale,1.25f) ||
                !Mathf.IsEqualApprox(saved.EdgeInset,.45f) || !Mathf.IsEqualApprox(saved.HudLift,.7f))
                throw new InvalidOperationException("HUD preferences did not persist");
            Click("Settings");
            await Wait(.2);
            Click("Reset interface & HUD");
            await Tap(Key.Escape);
            saved.Load();
            if (saved.Compact || saved.ObjectiveLeft || saved.TextScale!=1 || saved.UiScale!=1 ||
                saved.EdgeInset!=0 || saved.HudLift!=0) throw new InvalidOperationException("HUD reset did not persist");
            Click("Settings");
            Click("Combat & motion");
            await Wait(.25);
            void Choose(string label,int value)
            {
                foreach (var list in AssetRegistry.Descendants<OptionButton>(this))
                    if (list.IsVisibleInTree() && list.TooltipText==label)
                    {
                        list.EmitSignal(OptionButton.SignalName.ItemSelected,value);
                        return;
                    }
                throw new InvalidOperationException($"Missing selector {label}");
            }
            Choose("Style",2);
            Choose("Color",1);
            Choose("Team colors",1);
            foreach (var slider in AssetRegistry.Descendants<HSlider>(this))
                if (slider.IsVisibleInTree()) slider.Value=1.4;
            foreach (string label in new[]{"Reduced motion","Damage numbers","War updates"})
                foreach (var button in AssetRegistry.Descendants<Button>(this))
                    if (button.IsVisibleInTree() && button.TooltipText==label)
                    {
                        button.EmitSignal(BaseButton.SignalName.Pressed);
                        break;
                    }
            await Wait(.5);
            saved.Load();
            var prefs=saved.Combat;
            if (!prefs.ReducedMotion || prefs.Numbers || prefs.News || !prefs.Markers || !prefs.Incoming ||
                prefs.Palette!=1 || prefs.Shape!=2 || prefs.ColorIndex!=1 || !Mathf.IsEqualApprox(prefs.Size,1.4f))
                throw new InvalidOperationException("Combat preferences did not persist");
            Click("Reset combat & motion");
            saved.Load();
            if (saved.Combat.ReducedMotion || !saved.Combat.News || !saved.Combat.Numbers || saved.Combat.Size!=1 ||
                saved.Combat.Palette!=0 || saved.Combat.Shape!=0 || saved.Combat.ColorIndex!=0)
                throw new InvalidOperationException("Combat reset did not persist");
            await Tap(Key.Escape);
            Click("Controls");
            await Wait(.3);
            Click("Quick slots");
            // T is free in flight. Swapping Q with Interact would collide with ship roll.
            Click("T");
            await Tap(Key.Escape);
            if (_controlsView.Listening != null || !_controlsView.Open) throw new InvalidOperationException("Cancel failed");
            Click("T");
            await Tap(Key.F);
            UI.Binds.Reset();
            UI.Binds.Load();
            if (UI.Binds.Of("hotbar8") != Key.F || UI.Binds.Of("interact") != Key.T) throw new InvalidOperationException("Binding swap failed");
            Click("Reset all bindings");
            Click("[ Esc ]   Back");
            await Tap(Key.Escape);
            if (ModalOpen || UI.Binds.Of("interact") != Key.F) throw new InvalidOperationException("Reset or resume failed");
            if (UI.Settings.ConfigPath.StartsWith("user://menu-test-")) DirAccess.RemoveAbsolute(ProjectSettings.GlobalizePath(UI.Settings.ConfigPath));
            GD.Print("MENU CHECK PASS: interface, HUD and combat saved and reset, cancel, key swap, reload, reset, back, resume");
        }

        private bool _rigWalk;
        private bool _rigJump;
        private bool _rigFire;
        private bool _rigLamp;
        private bool _rigAutoParty; // accept any party invite
        private bool _rigBack;      // step backwards
        private static double Seconds(string arg) => double.TryParse(Arg(arg), NumberStyles.Float, CultureInfo.InvariantCulture, out double s) ? s : -1;
        private double _rigCrouch = Seconds("-uiCrouch"), _rigRoll = Seconds("-uiRoll"), _rigRollAt;
        private bool _rigStrafe;    // -uiStrafe: hold D through the shot
        private bool _rigArmed;
        private string _rigHold;    // -rigHold <item>: hold this item for the shot
        private double _swingSeen;  // -uiMotion: when the last blade swing started
        private bool _rigAim;       // -uiAim: hold the aim (right mouse) for the shot
        private bool _rigLowered;   // -uiLowered: pretend a wall is in the way
        private bool _rigInteract; // one frame of E
        private bool _rigDeathDemo; // -uiDeathDemo holds the dead flag against the snapshots
        private bool _rigShift;     // -uiShift holds the hotbar's shift row for a shot
        private float _detourSign = 1f;

        /// <summary>
        /// Phase 24's rig: -uiSite / -uiDeliver / -uiDockRover on a site
        /// placed by the -uiPlace path. Every count is the server's: the
        /// rig only right-clicks what the bag holds.
        /// </summary>
        private async Task RigSite(EntityView sv)
        {
            uint id = sv.Id;
            Vector3 at = sv.Root.GlobalPosition;
            Vector3 up = at.Normalized();
            GD.Print($"ui: site {id} def={sv.Def} pct={sv.SitePct} prompt \"{_interact.Prompt}\"");
            if (UI.DeliverRules.IsSite(sv.Def)) await RigDeliver(id);

            if (Flag("-uiDeliver")) return;   // the shot is the panel
            if (Flag("-uiSite"))
            {
                _deliverView.Show(false);
                await BackOffAndFace(at + up * 0.8f, 2.0);
                _views.TryGet(id, out var now);
                string label = "";
                foreach (var (lid, text) in _hudView.SiteLabels()) if (lid == id) label = text;
                GD.Print($"ui: site ghost: pct {(now != null ? now.SitePct : -1)}, solid parts {(now != null ? now.GhostDrawn : -1)}, label \"{label}\", prompt \"{_interact.Prompt}\"");
                return;
            }
            await RigDockRover(id, at, up);
        }

        /// <summary>Opens the site's panel and right-clicks every bag stack its bill wants.</summary>
        private async Task RigDeliver(uint id)
        {
            if (!_views.TryGet(id, out var sv)) return;
            OpenStructure(sv);
            for (double waited = 0; _deliverView.Remaining == null && waited < 4; waited += 0.25) await Wait(0.25);
            var bag = new List<string>();
            if (_character.Inventory != null) foreach (var st in _character.Inventory) bag.Add($"{st.item}={st.qty}");
            GD.Print($"ui: deliver peek: pct {_deliverView.Pct}, remaining {RemainingText()}, bag {string.Join(",", bag)}, status \"{_deliverView.Status}\"");
            int sent = _deliverView.DeliverAllWanted();
            await Wait(1.5);
            _views.TryGet(id, out var now);
            GD.Print($"ui: deliver: {sent} right-clicks, result pct {_deliverView.Pct}, row pct {(now != null ? now.SitePct.ToString() : "gone")}, remaining {RemainingText()}, status \"{_deliverView.Status}\"");
        }

        /// <summary>-uiDockRover after the deliveries: the swap, the dock's panel, the rover craft, the shot.</summary>
        private async Task RigDockRover(uint id, Vector3 at, Vector3 up)
        {
            // -uiDockRover: the last unit swaps the site for the dock (despawn + spawn, same id).
            EntityView dock = null;
            for (double waited = 0; dock == null && waited < 8; waited += 0.25)
            {
                if (_views.TryGet(id, out var d) && d.Def == "structure.dock" && d.Root != null) dock = d;
                else await Wait(0.25);
            }
            GD.Print($"ui: dock swap: {(dock == null ? "no dock (" + (_views.TryGet(id, out var still) ? still.Def + " " + still.SitePct + " %" : "gone") + ")" : $"structure {dock.Id} def={dock.Def} owner={dock.Label}")}");
            if (dock == null) return;
            await Wait(1.5);   // skill_xp batches once a second: the rover recipe needs Construction 10
            var before = new HashSet<uint>();
            foreach (EntityView v in _views.All) if (v.Type == EntityType.Vehicle) before.Add(v.Id);
            _fps.FaceToward(Eye, at + up * 0.6f);
            await Wait(0.3);
            GD.Print($"ui: dock prompt \"{_interact.Prompt}\"");
            OpenStructure(dock);
            await Wait(1.0);
            _benchView.List.SetQty("recipe.vehicle.rover", 1);
            _benchView.Rebuild();
            bool ok = _benchView.Press("recipe.vehicle.rover", out string why);
            GD.Print($"ui: dock craft recipe.vehicle.rover: {(ok ? "pressed" : "not pressed: " + why)}, title {UI.BenchView.TitleOf(_benchView.Station)}");
            if (!ok) return;
            EntityView rover = null;
            for (double waited = 0; rover == null && waited < 35; waited += 0.5)
            {
                foreach (EntityView v in _views.All)
                    if (v.Type == EntityType.Vehicle && !before.Contains(v.Id) && v.Root != null && v.Root.GlobalPosition.DistanceTo(at) <= 8f) rover = v;
                if (rover == null) await Wait(0.5);
            }
            GD.Print($"ui: dock rover: " +
                (rover == null ? "no new vehicle within 8 m" : $"vehicle {rover.Id} at {rover.Root.GlobalPosition.DistanceTo(at):F1} m from the dock") +
                $", status \"{_benchView.Status}\"");
            if (_benchView.Open) _benchView.Show(false);
            if (rover == null) return;
            // Stand off to the side of the pad's front, past the rover, so
            // the shot holds the dock and the rover it made side by side.
            Vector3 rp = rover.Root.GlobalPosition;
            Vector3 out_ = (rp - at).Slide(up).Normalized();
            Vector3 side = up.Cross(out_).Normalized();
            Vector3 stand = rp + out_ * 6f + side * 5f;
            await ApproachTo(stand, 2.2f);   // eye to ground point: 1.7 m is the floor
            await Wait(0.8);
            Vector3 mid = (at + rp) * 0.5f;
            _fps.FaceToward(Eye, mid + up * 0.6f);
            await Wait(0.6);
            GD.Print($"ui: dock shot from {Eye.DistanceTo(at):F1} m to the dock, {Eye.DistanceTo(rp):F1} m to the rover");
        }

        private string RemainingText()
        {
            if (_deliverView.Remaining == null) return "?";
            var parts = new List<string>();
            foreach (var st in _deliverView.Remaining) parts.Add($"{st.item}={st.qty}");
            return string.Join(",", parts);
        }

        /// <summary>Walk backwards for `seconds`, settle, and look at `point` (the whole building in frame).</summary>
        private async Task BackOffAndFace(Vector3 point, double seconds)
        {
            _fps.FaceToward(Eye, point);
            await Wait(0.2);
            _rigBack = true;
            await Wait(seconds);
            _rigBack = false;
            await Wait(0.8);
            _fps.FaceToward(Eye, point);
            await Wait(0.6);
        }

        private async Task Wait(double seconds) =>
            await ToSignal(GetTree().CreateTimer(seconds), SceneTreeTimer.SignalName.Timeout);

        /// <summary>The rig's overrides on this frame's input.</summary>
        private void RigInput(ref LocalInput li)
        {
            if (_rigWalk)
            {
                li.MoveY = 1;
                li.ActionMask |= Net.Action.Sprint;
                if (_rigJump) li.ActionMask |= Net.Action.Jump;
            }
            if (_rigCrouch >= 0 && (_rigCrouch == 0 || Clock.Now % _rigCrouch > _rigCrouch - 1)) li.ActionMask |= Net.Action.Crouch;
            if (!_rigWalk && !_rigStrafe) _rigRollAt = Clock.Now + _rigRoll;
            else if (_rigRoll > 0 && Clock.Now >= _rigRollAt) { li.RollPressed = true; _rigRollAt = Clock.Now + _rigRoll; }
            if (_rigFire) li.FirePressed = true;
            if (_rigInteract) { li.InteractPressed = true; _rigInteract = false; }
            if (_rigBack) li.MoveY = -1;
            if (_rigStrafe) li.MoveX = 1;   // -uiStrafe: step right, a walk not a sprint
            if (_rigSteer != 0) li.MoveX = _rigSteer;   // the playtest's `drive` (Boot.Playtest.cs)
        }

        /// <summary>
        /// Pulls the waypoint triples out of a route JSON by hand — the
        /// shape is `{"waypoints":[[x,y,z],...]}` and this is rig-only.
        /// </summary>
        private static List<float[]> ParseWaypoints(string json)
        {
            var result = new List<float[]>();
            int at = json.IndexOf("\"waypoints\"", StringComparison.Ordinal);
            if (at < 0) return result;
            int i = json.IndexOf('[', at) + 1;
            while (i < json.Length)
            {
                int open = json.IndexOf('[', i);
                int close = open < 0 ? -1 : json.IndexOf(']', open);
                if (open < 0 || close < 0) break;
                int outerClose = json.IndexOf(']', i);
                if (outerClose < open) break;
                string[] parts = json.Substring(open + 1, close - open - 1).Split(',');
                if (parts.Length == 3)
                {
                    result.Add(new[]
                    {
                        float.Parse(parts[0], CultureInfo.InvariantCulture),
                        float.Parse(parts[1], CultureInfo.InvariantCulture),
                        float.Parse(parts[2], CultureInfo.InvariantCulture),
                    });
                }
                i = close + 1;
            }
            return result;
        }

        private Vector3 Eye => _camera.GlobalPosition;
        private Vector3 CameraForward => -_camera.GlobalBasis.Z;

        private static bool Match(EntityView v, string arg, ushort type) => arg switch
        {
            "wounded" => v.ShowHealthBar,
            "hostile" => v.Type == EntityType.Npc && v.Label != "npc.quartermaster",
            _ when arg.StartsWith("npc.") || arg.StartsWith("mob.") => v.Type == EntityType.Npc && v.Label == arg,   // one archetype by id
            _ => v.Type == type,
        };

        private static ushort KindOf(string arg) =>
            arg == "npc" || arg == "hostile" || arg.StartsWith("npc.") || arg.StartsWith("mob.") ? EntityType.Npc
            : arg == "player" ? EntityType.Player
            : arg == "rover" ? EntityType.Vehicle
            : EntityType.Target;

        /// <summary>
        /// -uiApproach: walks toward `goal` until within `closeTo` metres
        /// (the horizon is ~71 m, so anything worth photographing has to be
        /// closed to arm's reach first). Sidesteps and jumps when wedged.
        /// </summary>
        private async Task ApproachTo(Vector3 goal, float closeTo, System.Func<Task> observe = null)
        {
            double deadline = Clock.Now + 150;
            _rigWalk = true;
            Vector3 lastEye = Eye;
            double lastMoveAt = Clock.Now;
            double detourUntil = 0;
            while (Clock.Now < deadline)
            {
                if (observe != null) await observe();
                Vector3 eyeNow = Eye;
                Vector3 to = goal - eyeNow;
                if (to.Length() <= closeTo) break;
                // Wedged? Sidestep: aim 40 degrees off a moment,
                // alternating sides around obstacles.
                if ((eyeNow - lastEye).Length() > 0.3f) { lastEye = eyeNow; lastMoveAt = Clock.Now; }
                else if (Clock.Now - lastMoveAt > 0.8 && Clock.Now > detourUntil)
                {
                    detourUntil = Clock.Now + 3;
                    lastMoveAt = Clock.Now;
                    _detourSign = -_detourSign;
                }
                // Jump at whatever we are wedged on — a scarp
                // under max_slope yields to it.
                _rigJump = Clock.Now - lastMoveAt > 0.6 || Clock.Now < detourUntil;
                Vector3 aimPoint = goal;
                if (Clock.Now < detourUntil)
                    aimPoint = eyeNow + to.Rotated(Frame.Up(eyeNow), -Mathf.DegToRad(_detourSign * 40f));
                _fps.FaceToward(eyeNow, aimPoint);
                await Wait(0.2);
            }
            _rigWalk = false;
            _rigJump = false;
            GD.Print($"ui: approached to {(goal - Eye).Length():F0} m");
        }

        /// <summary>Saves the review screenshot once the scene settles, after any staging.</summary>
        private async Task SaveUiShot(string path)
        {
            try
            {
                await StageAndShoot(path);
            }
            catch (Exception e)
            {
                GD.PushError($"uiShot failed: {e}");
                if (_quitAfter >= 0) GetTree().Quit(1);
            }
        }

        private async Task StageAndShoot(string path)
        {
            double wait = 8.0;
            string w = Arg("-uiShotAfter");
            if (w != null) wait = double.Parse(w, CultureInfo.InvariantCulture);
            // The settle counts from the world, not from the loading screen (#361).
            for (double until = Clock.Now + 180; Arg("-playtest") == null && _startup != null; await Wait(0.2))
                if (Clock.Now > until) throw new TimeoutException("still loading after 180 s");
            await Wait(wait);
            // -playtest <script>: the scripted loop (Boot.Playtest.cs) instead of one staged shot.
            if (Arg("-playtest") is string playtest) { await RunPlaytest(playtest); return; }
            _rigLamp = Flag("-uiLamp");

            // -uiRoute <path>: walk a solved route before facing anything —
            // straight lines on this planet wedge on scarps. Same walker as
            // -uiApproach: sprint, jump when stuck.
            string route = Arg("-uiRoute");
            if (route != null)
            {
                List<float[]> waypoints = ParseWaypoints(System.IO.File.ReadAllText(route));
                GD.Print($"ui: route has {waypoints.Count} waypoints");
                _rigWalk = true;
                foreach (float[] wp in waypoints)
                {
                    var goal = new Vector3(wp[0], wp[1], wp[2]); // sim frame is the world frame
                    double legEnd = Clock.Now + 22;
                    Vector3 lastEye = Eye;
                    double lastMove = Clock.Now;
                    while (Clock.Now < legEnd)
                    {
                        if ((goal - Eye).Length() < 6f) break;
                        if ((Eye - lastEye).Length() > 0.3f) { lastEye = Eye; lastMove = Clock.Now; }
                        _rigJump = Clock.Now - lastMove > 0.7;
                        _fps.FaceToward(Eye, goal);
                        await Wait(0.2);
                    }
                }
                _rigWalk = false;
                _rigJump = false;
                GD.Print("ui: route walked");
            }

            // -uiDemo: two local grunt bodies on the terrain ahead (same
            // Create path as a live spawn) and the same CombatFeed calls the
            // live hit event drives, so the LOOK is photographable on demand.
            if (Flag("-uiDemo"))
            {
                Vector3 eyeD = Eye;
                Vector3 upD = eyeD.Normalized();
                Vector3 fwdD = CameraForward.Slide(upD).Normalized();

                EntityView PlaceGrunt(uint id, float dist, float sideDeg, ushort health)
                {
                    // Positive sideDeg is to the RIGHT, as it read in the Unity rig.
                    Vector3 dir = fwdD.Rotated(upD, -Mathf.DegToRad(sideDeg));
                    Vector3 sd = (eyeD + dir * dist).Normalized();
                    float r = (float)_terrain.SampleRadius(Frame.ToSim(sd));
                    var v = _views.SpawnLocalDemo(id, EntityType.Npc, "npc.grunt", Frame.ToSim(sd * r), Frame.ToSim(-dir));
                    v.MaxHealth = 60;
                    v.Health = health;
                    return v;
                }

                EntityView g1 = PlaceGrunt(0x000F0001, 9f, -8f, 38);
                EntityView g2 = PlaceGrunt(0x000F0002, 13f, 14f, 12);
                await Wait(0.4);
                _fps.FaceToward(Eye, (g1.Root.GlobalPosition + g2.Root.GlobalPosition) * 0.5f + upD * 1.2f);
                await Wait(0.15);

                Vector3 up1 = g1.Root.GlobalPosition.Normalized();
                Vector3 up2 = g2.Root.GlobalPosition.Normalized();
                _combatFeed.Damage(g2.Root.GlobalPosition + up2 * 1.5f, 47, true);
                _combatFeed.Incoming(2.6);
                await Wait(0.25);
                _combatFeed.Damage(g1.Root.GlobalPosition + up1 * 1.55f, 20, false);
                // -uiHeadshot: the marker (and its sound) as a headshot of yours raises it (Phase 28).
                bool head = Flag("-uiHeadshot");
                _combatFeed.HitMarker(false, head);
                if (head) _sfx.Headshot();
                await Wait(0.12);
            }

            // -uiFace target|npc|hostile|player|wounded: aim the camera at
            // the nearest such entity, so a combat shot has something in frame.
            // -uiPitch <deg> [-uiYaw <deg>]: look down (negative) or up, and
            // turn, from wherever the rig stands -- a mouse move on demand.
            string pitchArg = Arg("-uiPitch");
            if (pitchArg != null)
            {
                float pitch = Mathf.DegToRad(float.Parse(pitchArg, CultureInfo.InvariantCulture));
                float yaw = Mathf.DegToRad(float.Parse(Arg("-uiYaw") ?? "0", CultureInfo.InvariantCulture));
                Vector3 eyeP = Eye, upP = eyeP.Normalized();
                Vector3 fwdP = CameraForward.Slide(upP).Normalized().Rotated(upP, -yaw);
                _fps.FaceToward(eyeP, eyeP + fwdP * (10f * Mathf.Cos(pitch)) + upP * (10f * Mathf.Sin(pitch)));
                await Wait(0.1);
            }

            string wantArg = Arg("-uiFace");
            if (wantArg == "mast")
            {
                // Masts are props, not entities: aim at the nearest POI mast.
                Vector3? mast = null; float mastD = float.MaxValue;
                foreach (var m in _structures.Masts)
                {
                    float d = m.pos.DistanceSquaredTo(Eye);
                    if (d < mastD) { mastD = d; mast = m.pos; }
                }
                if (mast.HasValue)
                {
                    _fps.FaceToward(Eye, mast.Value);
                    GD.Print($"ui: facing mast at {Mathf.Sqrt(mastD):F0} m");
                    string appMast = Arg("-uiApproach");
                    if (appMast != null && float.TryParse(appMast, NumberStyles.Float, CultureInfo.InvariantCulture, out float closeToMast))
                    {
                        await ApproachTo(mast.Value, closeToMast);
                        _fps.FaceToward(Eye, mast.Value);
                    }
                }
                else GD.Print("ui: no masts to face");
            }
            else if (wantArg == "rock")
            {
                // Rocks are not entities: aim at the nearest scatter placement.
                Vector3? rock = _rocks.Nearest(Eye);
                if (rock.HasValue)
                {
                    _fps.FaceToward(Eye, rock.Value);
                    GD.Print($"ui: facing rock at {Eye.DistanceTo(rock.Value):F0} m");
                    string appRock = Arg("-uiApproach");
                    if (appRock != null && float.TryParse(appRock, NumberStyles.Float, CultureInfo.InvariantCulture, out float closeToRock))
                    {
                        await ApproachTo(rock.Value, closeToRock);
                        _fps.FaceToward(Eye, rock.Value);
                    }
                }
                else GD.Print("ui: no rocks to face");
            }
            else if (wantArg != null)
            {
                ushort want = KindOf(wantArg);
                EntityView best = null;
                float bestD = float.MaxValue;
                // "wounded" can flicker out (a kill respawns the target at
                // full health), so poll for one instead of sampling once.
                for (double waited = 0; best == null && waited < 12; waited += 0.25)
                {
                    foreach (EntityView v in _views.All)
                    {
                        if (v.Root == null || v.Id == _net.EntityId) continue;
                        if (!Match(v, wantArg, want)) continue;
                        float d = (v.Root.GlobalPosition - Eye).LengthSquared();
                        if (d < bestD) { bestD = d; best = v; }
                    }
                    if (best == null) await Wait(0.25);
                }
                if (best != null)
                {
                    // A FIXED copy of the goal: a kill-and-respawn cycle can
                    // move or recycle the live Root mid-walk.
                    Vector3 goal = best.Root.GlobalPosition;
                    // -uiFaceHeight <m>: aim that far above the target's feet.
                    if (Arg("-uiFaceHeight") is string fh)
                        _fps.FaceToward(Eye, goal + goal.Normalized() * float.Parse(fh, CultureInfo.InvariantCulture));
                    else
                    _fps.FaceToward(Eye, goal);
                    GD.Print($"ui: facing {wantArg} {best.Id} at {Mathf.Sqrt(bestD):F0} m");

                    // -uiApproach <m>: walk toward the faced spot until within
                    // that many metres (the horizon is ~71 m, so anything worth
                    // photographing has to be closed to arm's reach first).
                    string app = Arg("-uiApproach");
                    if (app != null && float.TryParse(app, NumberStyles.Float, CultureInfo.InvariantCulture, out float closeTo))
                    {
                        await ApproachTo(goal, closeTo);

                        // Re-pick at arrival: the thing wounded NOW may be a
                        // different entity — and -uiReface <kind> can retarget.
                        string refaceArg = Arg("-uiReface") ?? wantArg;
                        ushort refaceWant = KindOf(refaceArg);
                        EntityView again = null;
                        float againScore = float.MaxValue;
                        for (double waited = 0; again == null && waited < 12; waited += 0.25)
                        {
                            foreach (EntityView v in _views.All)
                            {
                                if (v.Root == null || v.Id == _net.EntityId) continue;
                                if (!Match(v, refaceArg, refaceWant)) continue;
                                // Hostiles rank by REMAINING HEALTH: a full
                                // grunt keeps popping for the camera.
                                float d = refaceArg == "hostile" ? -v.Health : (v.Root.GlobalPosition - Eye).LengthSquared();
                                if (d < againScore) { againScore = d; again = v; }
                            }
                            if (again == null) await Wait(0.25);
                        }
                        if (again != null && again.Root != null)
                        {
                            _fps.FaceToward(Eye, again.Root.GlobalPosition);
                            GD.Print($"ui: refaced {again.Id} health {again.Health}");

                            // -uiFire <secs>: reload, then hold the trigger,
                            // retargeting the healthiest living hostile.
                            string fire = Arg("-uiFire");
                            if (fire != null && float.TryParse(fire, NumberStyles.Float, CultureInfo.InvariantCulture, out float fireSecs))
                            {
                                _net.Send(Character.ReloadCmd(NextCmdSeq()));
                                await Wait(0.6);
                                _rigFire = true;
                                double stopAt = Clock.Now + fireSecs;
                                while (Clock.Now < stopAt)
                                {
                                    EntityView tgt = null;
                                    foreach (EntityView v in _views.All)
                                    {
                                        if (v.Root == null || v.Id == _net.EntityId) continue;
                                        if (!Match(v, refaceArg, refaceWant)) continue;
                                        if (tgt == null || v.Health > tgt.Health) tgt = v;
                                    }
                                    if (tgt != null)
                                        _fps.FaceToward(Eye, tgt.Root.GlobalPosition + Frame.Up(Eye) * 0.9f);
                                    await Wait(0.1);
                                }
                            }
                        }
                    }
                }
                if (!_rigFire) await Wait(1.5); // let a popup land
            }

            // -uiQuest: accept the starter mission at the board the approach
            // just reached, ask for the offer list, and auto-accept the party
            // invite a wire helper sends.
            if (Flag("-uiQuest"))
            {
                _rigAutoParty = true;

                // The approach overshoots into the NPC's face, where the
                // server's cone test rightly refuses — back off to 2.2 m.
                uint board = 0;
                for (double w2 = 0; w2 < 6; w2 += 0.15)
                {
                    board = NearestBoard();
                    if (board == 0 || !_views.TryGet(board, out var bv) || bv.Root == null) break;
                    Vector3 bp = bv.Root.GlobalPosition;
                    Vector3 bup = bp.Normalized();
                    _fps.FaceToward(Eye, bp + bup * 1.5f);
                    float d = (bp + bup * 1.7f - Eye).Length();
                    if (d >= 2.0f && d <= 2.8f) break;
                    _rigBack = d < 2.0f;
                    _rigWalk = d > 2.8f;
                    await Wait(0.15);
                    _rigBack = false;
                    _rigWalk = false;
                }
                _rigBack = false;
                _rigWalk = false;

                if (board != 0)
                {
                    for (int tries = 0; tries < 4; tries++)
                    {
                        _net.Send(Encode.Cmd(NextCmdSeq(), Op.MissionList, $"{{\"npc\":{board}}}"));
                        _net.Send(Encode.Cmd(NextCmdSeq(), Op.MissionAccept, "{\"id\":\"mission.cull\"}"));
                        await Wait(0.8);
                        if (_missionLog.State.TryGetValue("mission.cull", out var st) && st.active) break;
                    }
                }
                for (double w3 = 0; w3 < 20 && !_partyState.InParty; w3 += 0.5) await Wait(0.5);
                _journalView.Show(true);
                await Wait(0.5);
            }

            // -uiBuy <item>: E at whatever -uiFace npc lined up (the shop opens
            // off the live interaction), buy it, equip it in `primary`. The
            // real purchase, not -rigArmed's visual one, so the server will
            // resolve a fire.
            string buy = Arg("-uiBuy");
            if (buy != null)
            {
                // The interaction cone is measured against the NPC's EYE
                // (Interact.Update), not its feet, so face that.
                EntityView shop = null; float shopD = float.MaxValue;
                foreach (EntityView v in _views.All)
                {
                    if (v.Root == null || v.Type != EntityType.Npc || v.Dead) continue;
                    float d = (v.Root.GlobalPosition - Eye).LengthSquared();
                    if (d < shopD) { shopD = d; shop = v; }
                }
                if (shop != null)
                {
                    Vector3 feet = shop.Root.GlobalPosition;
                    _fps.FaceToward(Eye, feet + feet.Normalized() * 1.7f);
                    await Wait(0.2);
                }
                _rigInteract = true;
                await Wait(1.0);
                // A comma list buys and wears several: -uiBuy weapon.pulse,armor.suit.scout
                foreach (string one in buy.Split(','))
                {
                    _net.Send(_interact.BuyCmd(NextCmdSeq(), one, 0));
                    await Wait(0.5);
                    string slot = _character.Defs.SlotOf(one);
                    if (slot == "accessory") slot = string.IsNullOrEmpty(_character.Worn("accessory1")) ? "accessory1" : "accessory2";
                    if (!string.IsNullOrEmpty(slot)) _net.Send(_character.EquipCmd(NextCmdSeq(), slot, one));
                    await Wait(0.5);
                }
                GD.Print($"ui: bought {buy}: worn={string.Join(",", _character.Equipped.Values)}");
            }

            // -uiWield melee: Tab, as a key press would (melee in hand).
            if (Arg("-uiWield") == "melee")
            {
                _character.WieldMelee = true;
                _net.Send(Character.WieldCmd(NextCmdSeq(), true));
                await Wait(0.8);
                GD.Print($"ui: wield melee: held={_character.Held}");
            }
            await Phase32Rig(); // Boot.Phase32.cs: -rigEquip -rigStrip -rigFit -rigAmmo -uiGunsmith -uiFitSheet

            // -uiBoard: walk to the nearest rover and take the driver's seat,
            // for a shot of the seated camera and HUD. After the shop, so a
            // bought helmet rides along (the seated self is dressed off the wire).
            if (Flag("-uiBoard"))
            {
                EntityView rover = null; float roverD = float.MaxValue;
                foreach (EntityView v in _views.All)
                {
                    if (v.Root == null || v.Type != EntityType.Vehicle) continue;
                    float d = (v.Root.GlobalPosition - Eye).LengthSquared();
                    if (d < roverD) { roverD = d; rover = v; }
                }
                if (rover != null)
                {
                    await ApproachTo(rover.Root.GlobalPosition, 3f);
                    ushort seat = ushort.TryParse(Arg("-uiSeat"), out ushort sn) ? sn : (ushort)1;
                    _net.Send(Encode.Board(rover.Id, seat));
                    for (double sw = 0; _seat == 0 && sw < 5; sw += 0.1) await Wait(0.1);
                    GD.Print(_seat != 0 ? $"ui: seated in rover {rover.Id} seat {_seat}" : "ui: board refused");
                    // Look out over the bonnet: the view root's +Z is the
                    // facing (Entities.Place); the model inside it is flipped.
                    _fps.FaceToward(Eye, rover.Root.GlobalTransform * new Vector3(0, 1.2f, 8f));
                    await Wait(1.0);
                }
                else GD.Print("ui: no rover to board");
            }

            // -uiClaim: claim the priority bounty the way the journal's button
            // does, then report the log -- the accept result is what moves it.
            if (Flag("-uiClaim"))
            {
                for (double waited = 0; _missionLog.PriorityMission == null && waited < 10; waited += 0.25) await Wait(0.25);
                string pid = _missionLog.PriorityMission;
                if (pid == null) GD.Print("ui: no priority offer to claim");
                else
                {
                    _missionLog.OnAcceptSent(pid);
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.MissionAccept, $"{{\"id\":\"{pid}\"}}"));
                    await Wait(1.5);
                    bool active = _missionLog.State.TryGetValue(pid, out var st) && st.active;
                    GD.Print($"ui: claimed {pid}: active={active} priority={_missionLog.PriorityMission ?? "none"} note={_missionLog.ClaimNote ?? "none"}");
                }
            }

            // -uiFireNow <secs>: turn by -uiPitch/-uiYaw again (after any
            // facing above), then hold the trigger that long.
            string fireNow = Arg("-uiFireNow");
            if (fireNow != null && float.TryParse(fireNow, NumberStyles.Float, CultureInfo.InvariantCulture, out float holdSecs))
            {
                if (pitchArg != null)
                {
                    float pitch = Mathf.DegToRad(float.Parse(pitchArg, CultureInfo.InvariantCulture));
                    float yaw = Mathf.DegToRad(float.Parse(Arg("-uiYaw") ?? "0", CultureInfo.InvariantCulture));
                    Vector3 eyeF = Eye, upF = eyeF.Normalized();
                    Vector3 fwdF = CameraForward.Slide(upF).Normalized().Rotated(upF, -yaw);
                    _fps.FaceToward(eyeF, eyeF + fwdF * (10f * Mathf.Cos(pitch)) + upF * (10f * Mathf.Sin(pitch)));
                    await Wait(0.2);
                }
                _rigFire = true;
                await Wait(holdSecs);
                _rigFire = Flag("-uiFireHold");
            }

            // -uiKitDemo [a,b,...]: kit pieces 7 m ahead through the props path
            // (AssetRegistry.Attach), so the wall render can be photographed
            // at spawn instead of after a 250 m walk. A comma list picks the
            // pieces, -uiKitGap m apart left to right (6), -uiKitDist m ahead
            // (7); the default is the Phase 9 pair.
            if (Flag("-uiKitDemo"))
            {
                Vector3 eyeK = Eye, upK = eyeK.Normalized();
                Vector3 fwdK = CameraForward.Slide(upK).Normalized();
                Vector3 rightK = fwdK.Cross(upK).Normalized();
                string[] kitIds = (Arg("-uiKitDemo") ?? "struct.wall4.scrap,struct.tower.colony").Split(',');
                var kitDemo = new List<(string, float)>();
                float kitGap = float.Parse(Arg("-uiKitGap") ?? "6", System.Globalization.CultureInfo.InvariantCulture);
                for (int k = 0; k < kitIds.Length; k++) kitDemo.Add((kitIds[k], (k - (kitIds.Length - 1) / 2f) * kitGap));
                foreach (var (asset, off) in kitDemo)
                {
                    float kitDist = float.Parse(Arg("-uiKitDist") ?? "7", System.Globalization.CultureInfo.InvariantCulture);
                Vector3 ground = (eyeK + fwdK * kitDist + rightK * off).Normalized();
                    ground *= (float)_terrain.SampleRadius(Frame.ToSim(ground));
                    var holder = new Node3D { Name = "kitdemo", Transform = new Transform3D(Frame.OrientationBasis(Frame.ToSim(ground), Frame.ToSim(-fwdK)), ground) };
                    AddChild(holder);
                    _assets.Attach(asset, holder, null);
                }
                await Wait(0.3);
            }

            // -uiGatherDemo: a local iron node 3 m ahead (never in a snapshot)
            // and the channel bar half full, so C127's node model, prompt
            // and bar can be photographed at spawn without a drill.
            if (Flag("-uiGatherDemo"))
            {
                Vector3 eyeG = Eye, upG = eyeG.Normalized();
                Vector3 fwdG = CameraForward.Slide(upG).Normalized();
                Vector3 groundG = (eyeG + fwdG * 3f).Normalized();
                groundG *= (float)_terrain.SampleRadius(Frame.ToSim(groundG));
                var full = _views.SpawnLocalDemo(910001, EntityType.Node, "node.ore.iron", Frame.ToSim(groundG), Frame.ToSim(-fwdG));
                full.Health = full.MaxHealth = 5; // a local view starts at 0 = depleted
                Vector3 depletedG = (eyeG + fwdG * 4f + fwdG.Cross(upG).Normalized() * 2.2f).Normalized();
                depletedG *= (float)_terrain.SampleRadius(Frame.ToSim(depletedG));
                var dep = _views.SpawnLocalDemo(910002, EntityType.Node, "node.wreck", Frame.ToSim(depletedG), Frame.ToSim(-fwdG));
                dep.Root.Scale = Vector3.One * 0.6f;
                _channelStart = Clock.Now - 1.6;
                _channelEnd = Clock.Now + 1.4;
                _channelLabel = "drilling";
                // -uiGatherDemo <tool.drill...>: that drill at work in the hands.
                if (Arg("-uiGatherDemo") is string demoTool && demoTool.StartsWith("tool.")) { _viewModel.Hold(""); _gatherHands = true; _viewModel.StartGather(60f, demoTool); await Wait(1.5); }
                await Wait(0.3);
            }


            // -uiSellDemo: with the shop open (after -uiBuy a,b — the first
            // is unworn once the second is), sell the first the way a bag
            // right-click does, wait for the reply; -uiBuyback then shows the
            // shop's BUYBACK tab for the shot.
            if (Flag("-uiSellDemo") && _shopView.Open)
            {
                string first = (Arg("-uiBuy") ?? "").Split(',')[0];
                _net.Send(_interact.SellCmd(NextCmdSeq(), first, 1));
                await Wait(1.0);
                GD.Print($"ui: sold {first}: buyback={_interact.Buyback?.Length ?? 0} entries");
            }
            if (Flag("-uiBuyback") && _shopView.Open) { _shopView.ShowBuyback(true); await Wait(0.3); }

            // -uiRetreat <secs>: with the shop open, walk backwards that long
            // and report whether the counter closed behind you (ui_close_dist).
            if (Arg("-uiRetreat") is string retreat)
            {
                double secs = double.Parse(retreat, CultureInfo.InvariantCulture);
                bool before = _interact.ShopOpen;
                uint counter = _interact.ShopNpc; // cleared by the close; keep it for the distance
                float DistTo() => _views.TryGet(counter, out var qv) && qv.Root != null ? Frame.ToGodot(_predictor.State.Pos).DistanceTo(qv.Root.GlobalPosition) : -1f;
                float d0 = DistTo();
                _rigBack = true;
                await Wait(secs);
                _rigBack = false;
                await Wait(0.3);
                GD.Print($"ui: retreat {secs:0.#} s: shop open {before} -> {_interact.ShopOpen}, {d0:0.0} -> {DistTo():0.0} m from the counter");
            }

            // -uiShopScrollDemo: with the shop open (after -uiBuy), scroll the
            // stock to the bottom, buy a cell the way the button does, wait for
            // the reply's rebuild, and report where the list is.
            if (Flag("-uiShopScrollDemo") && _shopView.Open)
            {
                _shopView.ScrollTo(9999);
                await Wait(0.3);
                int before = _shopView.ScrollOffset;
                _net.Send(_interact.BuyCmd(NextCmdSeq(), "ammo.cell", 0));
                _shopView.Rebuild();
                await Wait(1.0);
                GD.Print($"ui: shop scroll {before} -> {_shopView.ScrollOffset}");
            }

            // -uiChat: three fake lines in the log and the input line open,
            // for the Phase 20 shot. Local only; nothing is sent.
            if (Flag("-uiChat"))
            {
                _chat.Push("Kade", "over here", Clock.Now - 1.0);
                _chat.Push("Tam", "on my way", Clock.Now - 0.5);
                _chat.Push("Vex", "watch the ridge", Clock.Now);
                _chat.Open = true;
                _chatView.SetOpen(true);
                await Wait(0.3);
                GD.Print($"ui: chat lines={_chat.Lines.Count} open={_chat.Open}");
            }

            // -uiDeathDemo: the death screen without dying -- local flag only,
            // the way -uiDemo stages grunts. Nothing is sent.
            if (Flag("-uiDeathDemo"))
            {
                _rigDeathDemo = true;
                _hud.Dead = true;
                _hud.DeadSince = Clock.Now - 1.6;
                await Wait(0.2);
            }

            // -uiCraft <recipe>: the Phase 22 shots. The hands need nothing in
            // range; a station recipe walks to the nearest NPC of its kind
            // (like -uiFace npc -uiApproach 2) and opens that panel. Then
            // CRAFT is pressed the way the button does it, and the rig waits
            // into the channel so the shot carries the bar.
            if (Arg("-uiCraft") is string craftId)
            {
                RecipeDef cr = null;
                for (double waited = 0; cr == null && waited < 10; waited += 0.25)
                {
                    cr = _character.Defs.Recipes?.Find(x => x.Id == craftId);
                    if (cr == null) await Wait(0.25);
                }
                int cq = int.TryParse(Arg("-uiCraftQty"), out int q) ? Math.Clamp(q, 1, UI.CraftRules.MaxQty) : 1;
                string station = cr == null ? "" : UI.CraftRules.StationOf(cr);
                bool ok = false;
                string why = cr == null ? "unknown recipe (not in defs)" : "";
                _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
                if (station == "hand")
                {
                    _bagsView.ShowCraft(true);
                    OpenPanel(_bagsView, _sheetView);
                    await Wait(1.0); // the bag and the sheet arrive
                    _bagsView.Craft.SetQty(craftId, cq);
                    ok = _bagsView.Press(craftId, out why);
                }
                else if (station != "")
                {
                    EntityView at = null;
                    float atD = float.MaxValue;
                    for (double waited = 0; at == null && waited < 12; waited += 0.25)
                    {
                        foreach (EntityView v in _views.All)
                        {
                            if (v.Root == null || v.Type != EntityType.Npc) continue;
                            if (UI.CraftRules.StationOfNpc(_character.Defs, v.Label) != station) continue;
                            float d = (v.Root.GlobalPosition - Eye).LengthSquared();
                            if (d < atD) { atD = d; at = v; }
                        }
                        if (at == null) await Wait(0.25);
                    }
                    if (at == null) why = $"no {station} in view";
                    else
                    {
                        GD.Print($"ui: craft station {station} {at.Id} at {Mathf.Sqrt(atD):F0} m");
                        Vector3 goal = at.Root.GlobalPosition;
                        // 2.6 m, not 2: a station's aim point is 0.9 m up, and from a
                        // 1.7 m eye at 2 m that is 22 degrees down -- outside the
                        // 20 degree interaction cone (cmd.go inRangeAt). 2.6 m is 17.
                        await ApproachTo(goal, 2.6f);
                        // The sprint slides on after the loop breaks; face the
                        // station once the body has settled, and again right
                        // before pressing, or the look is at where it WAS.
                        await Wait(0.7);
                        _fps.FaceToward(Eye, goal + goal.Normalized() * 0.9f);
                        OpenStation(at.Id, station);
                        await Wait(1.0);
                        _benchView.List.SetQty(craftId, cq);
                        _benchView.Rebuild();
                        Vector3 aimPt = goal + goal.Normalized() * 0.9f;
                        _fps.FaceToward(Eye, aimPt);
                        await Wait(0.2);
                        GD.Print($"ui: craft geometry: eye-feet {(goal - Eye).Length():F2} m, eye-aim {(aimPt - Eye).Length():F2} m, look·aim {CameraForward.Dot((aimPt - Eye).Normalized()):F3}");
                        ok = _benchView.Press(craftId, out why);
                    }
                }
                GD.Print($"ui: craft {craftId} x{cq} at {(station == "" ? "?" : station)}: {(ok ? "pressed" : "not pressed: " + why)}");
                await Wait(double.Parse(Arg("-uiCraftWait") ?? "1.5", CultureInfo.InvariantCulture));
                GD.Print($"ui: craft bar \"{(_channelEnd > 0 ? _channelLabel : "")}\" status \"{_benchView.Status}\"");
            }

            // -uiPlace <item> / -uiChest: the Phase 23 shots. The bag must hold
            // the item (a bare server's SA_START), since the rig gives nothing
            // the server did not. Place goes 2 m ahead; the rig then looks at
            // it the way a player would and reads the prompt back.
            bool rigSite = Flag("-uiSite") || Flag("-uiDeliver") || Flag("-uiDockRover");
            string placeId = Arg("-uiPlace") ?? (Flag("-uiChest") ? "structure.chest" : rigSite ? "site.dock" : null);
            if (placeId != null)
            {
                _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                for (double waited = 0; _character.Count(placeId) == 0 && waited < 6; waited += 0.25) await Wait(0.25);
                if (_character.Count(placeId) == 0 && !rigSite)
                    GD.Print($"ui: place {placeId}: not in the bag (start the server with SA_START=...,{placeId}=1)");
                else
                {
                    EntityView sv = null;
                    string refused = "";
                    // A site wants 6 m of flat, clear ground, which the camp
                    // spawn is not: on no_room the rig walks on (-uiYaw picks
                    // the way) and tries again, like a player looking for a spot.
                    // A site rig with no site.dock in the bag: mine is already placed (a staged db).
                    if (_character.Count(placeId) == 0) refused = UI.DeliverRules.Explain("too_many", true);
                    else for (int attempt = 0; attempt < (rigSite ? 10 : 1); attempt++)
                    {
                        if (attempt > 0)
                        {
                            GD.Print($"ui: place {placeId}: {refused}, walking on (attempt {attempt + 1})");
                            _rigWalk = true;
                            await Wait(1.2);
                            _rigWalk = false;
                            await Wait(1.0);
                            _interact.Notice = "";
                        }
                        _lastPlaced = 0;
                        _net.Send(UI.StructureRules.PlaceCmd(NextCmdSeq(), placeId));
                        // A refusal shows for 2 s, shorter than this wait: catch it as it lands.
                        refused = "";
                        for (double waited = 0; sv == null && refused == "" && waited < 6; waited += 0.25)
                        {
                            if (_lastPlaced != 0) _views.TryGet(_lastPlaced, out sv);
                            if (_lastPlaced == 0 && _interact.Notice != "") refused = _interact.Notice;
                            if (sv?.Root == null) { sv = null; await Wait(0.25); }
                        }
                        if (sv != null || refused != "no flat ground here") break;
                    }
                    GD.Print($"ui: place {placeId}: {(sv == null ? "no structure (" + refused + ")" : $"structure {sv.Id} def={sv.Def} owner={sv.Label}")}");
                    if (sv == null && rigSite && refused == UI.DeliverRules.Explain("too_many", true))
                    {
                        // One site-or-dock per character: a staged db already
                        // has mine (a half-built site restored by a restart).
                        // Walk to it and carry on from there.
                        string me = _views.LabelOf(_net.EntityId);
                        foreach (EntityView v in _views.All)
                            if (v.Type == EntityType.Structure && v.Label == me && v.Root != null
                                && (UI.DeliverRules.IsSite(v.Def) || v.Def == "structure.dock")) sv = v;
                        if (sv != null)
                        {
                            GD.Print($"ui: place {placeId}: using my existing {sv.Def} {sv.Id} ({sv.SitePct} %)");
                            await ApproachTo(sv.Root.GlobalPosition, 2.2f);
                            await Wait(0.7);
                        }
                    }
                    if (sv != null)
                    {
                        Vector3 at = sv.Root.GlobalPosition;
                        Vector3 aimPt = at + at.Normalized() * 0.6f;
                        _fps.FaceToward(Eye, aimPt);
                        await Wait(0.4);
                        GD.Print($"ui: structure prompt \"{_interact.Prompt}\" mine={_interact.IsMine(sv)}");
                        if (Flag("-uiChest") && sv.Def == "structure.chest")
                        {
                            _chestView.OpenOn(sv.Id);
                            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                            await Wait(1.0);
                            int moved = 0;
                            if (_character.Inventory != null)
                                foreach (var st in (ItemStack[])_character.Inventory.Clone())
                                {
                                    if (moved >= 3) break;
                                    if (!string.IsNullOrEmpty(_character.SlotHolding(st.item))) continue;
                                    if (_chestView.Move(true, st.item, st.qty)) moved++;
                                    await Wait(0.3);
                                }
                            await Wait(1.0);
                            GD.Print($"ui: chest {sv.Id}: moved {moved}, chest holds {(_chestView.Stacks == null ? "?" : _chestView.Stacks.Count.ToString())} stacks, status \"{_chestView.Status}\"");
                        }
                        else if (rigSite && (UI.DeliverRules.IsSite(sv.Def) || sv.Def == "structure.dock")) await RigSite(sv);
                        else if (Flag("-uiPickUp"))
                        {
                            _holdTarget = sv.Id;
                            _holdStart = Clock.Now;
                            _rigHoldF = true;
                            await Wait(0.9);
                            GD.Print($"ui: pick-up bar \"{(_channelEnd > 0 ? _channelLabel : "")}\"");
                        }
                    }
                }
            }

            // -uiPanel: open that panel LAST, so the gallery can capture the
            // modals without simulated key presses -- and after any -uiBuy,
            // since a modal blocks the E that opens the shop. Shop is
            // excluded: it only opens off a live NPC interaction.
            string panel = Arg("-uiPanel");
            if (panel != null)
            {
                foreach (string one in panel.Split(',')) // a comma list opens several
                    if (one == "grab") await GrabNearest(); // Boot.Drag.cs
                    else OpenUiPanel(one);
                await Wait(1.0); // refresh round trip
                if (Flag("-uiMenuCheck")) await CheckMenuPages();
                // -uiLeave: press the menu's CHARACTERS (the world torn down, the
                // select up on the saved session -- or its empty-session error).
                if (Flag("-uiLeave"))
                {
                    var back = FindChild("ReturnToCharacters",true,false) as Button;
                    if (back == null || !back.IsVisibleInTree()) GD.PushError("Character select action missing from menu");
                    else back.EmitSignal(BaseButton.SignalName.Pressed);
                    await Wait(1.5);
                    GD.Print($"ui: left for the select: selectUp={_selectUp} net={_net.State}");
                }
                // -uiRebind <id>=<Key>: with -uiPanel controls, click that bind and press
                // the key through Godot's input path (the _Input capture), report, undo.
                string rebind = Arg("-uiRebind");
                if (rebind != null)
                {
                    string[] kv = rebind.Split('=');
                    Key want = Enum.Parse<Key>(kv[1], true);
                    Key was = UI.Binds.Of(kv[0]);
                    _controlsView.Listen(kv[0]);
                    await Wait(0.2);
                    Godot.Input.ParseInputEvent(new InputEventKey { PhysicalKeycode = want, Keycode = want, Pressed = true });
                    await Wait(0.5);
                    GD.Print($"ui: rebind {kv[0]} -> {UI.Binds.Of(kv[0])} listening={_controlsView.Listening ?? "none"} (wanted {want})");
                    UI.Binds.Set(kv[0], was);
                    UI.Binds.Save();
                    if (UI.Settings.ConfigPath.StartsWith("user://menu-test-")) DirAccess.RemoveAbsolute(ProjectSettings.GlobalizePath(UI.Settings.ConfigPath));
                }

                // -uiDragDemo: grab the open panel by its header and drag it
                // 300 px right, 120 px down through Godot's own input path,
                // then report where it landed and what was saved.
                if (Flag("-uiDragDemo"))
                {
                    UI.ModalView target = panel.Split(',')[0] switch { "backpack" or "bags" => _bagsView, "journal" => _journalView, "skills" => _skillsView, "party" => _partyView, _ => _sheetView };
                    Vector2 from = target.HeaderCentre, to = from + new Vector2(300, 120);
                    Vector2 before = target.Position;
                    Godot.Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = from, GlobalPosition = from });
                    await Wait(0.1);
                    for (int i = 1; i <= 6; i++)
                    {
                        Vector2 at = from.Lerp(to, i / 6f);
                        Godot.Input.WarpMouse(at);
                        Godot.Input.ParseInputEvent(new InputEventMouseMotion { Position = at, GlobalPosition = at });
                        await Wait(0.05);
                    }
                    Godot.Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = to, GlobalPosition = to });
                    await Wait(0.2);
                    var cf = new ConfigFile(); cf.Load("user://sa.cfg");
                    GD.Print($"ui: dragged {panel} {before} -> {target.Position}, saved={cf.HasSection("panels")}");
                }

                // -uiDollDrag <px>: with the character panel open, drag across
                // the doll that far right (negative: left) to turn it.
                string dollDrag = Arg("-uiDollDrag");
                if (dollDrag != null && _sheetView.Open)
                {
                    Vector2 from = _sheetView.DollCentre, to = from + new Vector2(float.Parse(dollDrag, System.Globalization.CultureInfo.InvariantCulture), 0);
                    Godot.Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = true, Position = from, GlobalPosition = from, ButtonMask = MouseButtonMask.Left });
                    Vector2 last = from;
                    for (int i = 1; i <= 6; i++)
                    {
                        Vector2 at = from.Lerp(to, i / 6f);
                        Godot.Input.ParseInputEvent(new InputEventMouseMotion { Position = at, GlobalPosition = at, Relative = at - last, ButtonMask = MouseButtonMask.Left });
                        last = at;
                        await Wait(0.05);
                    }
                    Godot.Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = to, GlobalPosition = to });
                    await Wait(0.2);
                    GD.Print($"ui: doll dragged {dollDrag} px");
                }

                // -uiTip <title>: hover the sheet's stat or skill whose tooltip
                // title starts with that ("damage", "marksmanship") long enough
                // for Godot to raise the tooltip.
                string tipAt = Arg("-uiTip");
                if (tipAt != null && _sheetView.Open)
                {
                    Vector2? at = _sheetView.TipCentre(tipAt);
                    if (at is Vector2 p)
                    {
                        Godot.Input.WarpMouse(p);
                        Godot.Input.ParseInputEvent(new InputEventMouseMotion { Position = p, GlobalPosition = p });
                        await Wait(1.2);
                    }
                    GD.Print($"ui: tip {tipAt} at {at}");
                }
            }

            // -uiHotbarDemo: a medkit on 1 (two in a faked bag), the scanner on
            // Q worn in GADGET, a cooldown sweep running on 1, nothing sent.
            if (Flag("-uiHotbarDemo"))
            {
                await Wait(1.0); // after the join's and the panel's inventory replies, which would overwrite the faked bag
                _character.OnWallet("{\"credits\":448,\"inventory\":[{\"item\":\"consumable.medkit\",\"qty\":2},{\"item\":\"gadget.scanner\",\"qty\":1},{\"item\":\"weapon.pulse\",\"qty\":1},{\"item\":\"mod.mag\",\"qty\":1},{\"item\":\"ammo.cell\",\"qty\":90}],\"equipped\":{\"gadget\":\"gadget.scanner\",\"primary\":\"weapon.pulse\",\"mod\":\"mod.mag\"}}");
                // The scan's compass half, locally: every real node in view pinged for 20 s.
                foreach (EntityView v in _views.All)
                    if (v.Type == EntityType.Node && v.Root != null)
                        _scanPings.Add((v.Label.Contains("copper") ? "COPPER" : v.Label.Contains("wreck") ? "WRECK" : "IRON", v.Root.GlobalPosition, Clock.Now + 20));
                _hotbar.Refs[0] = new UI.HotbarRef { Kind = "item", Id = "consumable.medkit" };
                _hotbar.Refs[5] = new UI.HotbarRef { Kind = "ability", Id = "gadget.scanner" };
                _hotbar.Refs[12] = new UI.HotbarRef { Kind = "item", Id = "consumable.medkit" };
                _hotbarView.SetCooldown("consumable.medkit", 8, Clock.Now - 3);
                if (_sheetView.Open) _sheetView.Rebuild();
                if (_bagsView.Open) _bagsView.Rebuild();
                await Wait(0.2);

                // -uiHotbarDragDemo (with -uiPanel backpack): drag the first bag
                // cell (the medkit) onto the 4 slot through Godot's own drag and
                // drop, then report the slot and what was saved.
                if (Flag("-uiHotbarDragDemo") && _bagsView.Open)
                {
                    Vector2 from = _bagsView.FirstCellCentre, to = _hotbarView.CellCentre(3);
                    Godot.Input.WarpMouse(from);
                    // Godot's drag-and-drop starts on the viewport's own drag
                    // threshold, which parsed events never trip; ForceDrag is
                    // the engine's programmatic start, with the cell's own payload.
                    Control cell = _bagsView.FirstCell;
                    cell.ForceDrag(cell._GetDragData(Vector2.Zero), new Label { Text = "medkit" });
                    await Wait(0.1);
                    for (int i = 1; i <= 8; i++)
                    {
                        Vector2 at = from.Lerp(to, i / 8f);
                        Godot.Input.WarpMouse(at);
                        Godot.Input.ParseInputEvent(new InputEventMouseMotion { Position = at, GlobalPosition = at, ButtonMask = MouseButtonMask.Left });
                        await Wait(0.05);
                    }
                    Godot.Input.ParseInputEvent(new InputEventMouseButton { ButtonIndex = MouseButton.Left, Pressed = false, Position = to, GlobalPosition = to });
                    await Wait(0.3);
                    var cf = new ConfigFile(); cf.Load("user://sa.cfg");
                    GD.Print($"ui: hotbar drag {from} -> {to}: slot4={_hotbar.Refs[3]} saved={cf.GetValue("hotbar", "slot3", "").AsString()}");
                }
            }
            _rigShift = Flag("-uiShift");
            // -uiFlinch <secs> / -uiDie <secs>: the nearest other body plays its hit
            // flinch or its death, and the shot lands that far into it.
            foreach (var (flag, act) in new (string, Action<CharacterAnim>)[] { ("-uiFlinch", a => a.Hit(Clock.Now)), ("-uiDie", a => { }) })
            {
                string arg = Arg(flag);
                if (arg == null) continue;
                EntityView near = null; float nd = float.MaxValue;
                foreach (EntityView v in _views.All)
                {
                    if (v.Root == null || v.Id == _net.EntityId || v.Anim == null) continue;
                    float d = v.Root.GlobalPosition.DistanceTo(Eye);
                    if (d < nd) { nd = d; near = v; }
                }
                if (near != null)
                {
                    act(near.Anim);
                    if (flag == "-uiDie") near.RigDead = true;
                    GD.Print($"ui: {flag} on {near.Id} at {nd:F1} m");
                    await Wait(double.Parse(arg, CultureInfo.InvariantCulture));
                }
            }
            // -uiWalk: hold W through the shot (gait / aimed-while-moving checks).
            if (Flag("-uiWalk")) { _rigWalk = true; await Wait(1.0); }
            // -uiStrafe: hold D. -uiTurn <px>: turn right that many mouse pixels
            // a frame through the shot (playtest 2026-10-06: the left hand left
            // the gun on a mouse turn -- the sway lags the arms, the converge did not).
            if (Flag("-uiStrafe")) { _rigStrafe = true; await Wait(1.0); }
            if (Arg("-uiTurn") is string turnPx && float.TryParse(turnPx, NumberStyles.Float, CultureInfo.InvariantCulture, out float px))
            { _fps.RigLook = new Vector2(px, 0f); await Wait(1.0); }

            // -uiSwing <secs>: swing what is in hand (a real `fire`), shoot that
            // far into the swing. -uiUse <item> uses/throws it and waits 0.6 s.
            string swingArg = Arg("-uiSwing");
            if (swingArg != null)
            {
                var lk = Frame.ToSim(CameraForward);
                _net.Send(Encode.Fire(_seq, (float)lk.X, (float)lk.Y, (float)lk.Z));
                _viewModel.Swing(_character.Defs.SwingClip(_character.Held), Swung?.Interval ?? 0.6);
                await Wait(double.Parse(swingArg, CultureInfo.InvariantCulture));
            }
            string useArg = Arg("-uiUse");
            if (useArg != null)
            {
                _net.Send(Character.UseCmd(NextCmdSeq(), useArg));
                await Wait(double.Parse(Arg("-uiUseWait") ?? "0.6", CultureInfo.InvariantCulture));
            }

            // -uiReload <secs>: start the reload motion, shoot that far into it.
            string reloadArg = Arg("-uiReload");
            if (reloadArg != null)
            {
                _viewModel.Reload(2.0);
                await Wait(double.Parse(reloadArg, CultureInfo.InvariantCulture));
            }

            if (_rigLamp && _sun != null)
            {
                _sun.LookAtFromPosition(Vector3.Zero, CameraForward, Frame.Up(Eye));
            }
            // -uiMotion <csv>: instead of a shot, a fixed first-person routine
            // (idle, walk, sprint, aim, fire, reload) sampled EVERY frame:
            // how far each hand is off its socket on the weapon and where the
            // sight and bore are in camera space. tools/fp_motion.py turns it
            // into the numbers a still cannot show (gaps, jerk). Phase 27.
            // Phase 28 adds the view's own pitch and yaw (deg from the
            // routine's start, the LAST two columns) and, after the reload,
            // an aimed walk (`aimwalk`, the aim bit's 0.5x walk), an aimed
            // 10-shot `burst` and the 1 s `recover` after it.
            if (Arg("-uiMotion") is string motionCsv)
            {
                var csv = new System.Text.StringBuilder("t,phase," + ViewModel.MotionHeader + ",vpitch,vyaw," + ViewModel.MotionTailHeader + "\n");
                double t0 = Clock.Now, p0 = _fps.PitchDeg, y0 = _fps.YawTurnedDeg;
                async Task Run(string phase, double secs, Func<bool> done = null)
                {
                    double until = Clock.Now + secs;
                    while (Clock.Now < until && (done == null || !done()))
                    {
                        // Sampled when the frame has been drawn: what the player saw.
                        await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
                        csv.Append(FormattableString.Invariant(
                            $"{Clock.Now - t0:F4},{phase},{_viewModel.MotionSample()},{_fps.PitchDeg - p0:F4},{_fps.YawTurnedDeg - y0:F4},{_viewModel.MotionTail()}\n"));
                    }
                }
                await Run("idle", 1.5);
                // -uiSwap <item>: only a swap to that weapon.
                if (Arg("-uiSwap") is string other)
                {
                    Clock.StepFrames(1 / 60.0);   // by the frame, however slow the machine
                    _rigHeld = other; await Run("swap", 1.0);
                    System.IO.File.WriteAllText(motionCsv, csv.ToString());
                    GetTree().Quit();
                    return;
                }
                _rigStrafe = true; await Run("walk", 2.0); _rigStrafe = false;
                await Run("stop", 0.6);
                _rigWalk = true; await Run("sprint", 2.0); _rigWalk = false;
                await Run("stop2", 0.6);
                // Task 4: a blade's routine -- three swings back to back (the
                // trigger held: each one at the weapon's interval), a still,
                // then one straight out of a sprint. Empty hands stop here.
                if (Swung is MeleeDef melee)
                {
                    int sw0 = _viewModel.Swings;
                    _viewModel.SwingStarted = () => _swingSeen = Clock.Now;
                    string name = _character.Defs.SwingClip(_character.Held) == "attack_spin" ? "spin" : "swing";
                    _rigFire = true; await Run(name, 6.0, () => _viewModel.Swings - sw0 >= 3); _rigFire = false;
                    await Run(name + "end", melee.Interval + 0.1);
                    await Run("settle", 0.6);
                    _rigWalk = true; await Run("sprint2", 1.5);
                    sw0 = _viewModel.Swings;
                    // One swing (the trigger let go as it starts), sampled through to its end.
                    _rigFire = true;
                    await Run("sprintswing", 2.0, () => { if (_viewModel.Swings > sw0) _rigFire = false; return _viewModel.Swings > sw0 && Clock.Now > _swingSeen + melee.Interval + 0.1; });
                    _rigFire = false; _rigWalk = false;
                    await Run("stop3", 0.8);
                    GD.Print($"uiMotion: {_viewModel.Swings} swings");
                }
                if (Swung != null || !_viewModel.Armed)
                {
                    System.IO.File.WriteAllText(motionCsv, csv.ToString());
                    GD.Print($"uiMotion: {motionCsv}");
                    return;
                }
                _rigAim = true; await Run("aim", 1.0); _rigAim = false;
                await Run("unaim", 0.6);
                _rigFire = true; await Run("fire", 1.0); _rigFire = false;
                await Run("settle", 0.5);
                _viewModel.Reload(2.0); await Run("reload", 2.3);
                // The aim bit: walk aimed and report the predicted speed (the server's agrees or reconciles).
                _rigAim = true; await Run("aimin", 0.5);
                _rigStrafe = true; await Run("aimwalk", 1.5);
                GD.Print(FormattableString.Invariant($"uiMotion: aimwalk speed {HorizontalSpeed(_predictor.State):F2} m/s (aimed walk 0.5 x {Rules.WalkSpeed})"));
                _rigStrafe = false; await Run("aimstop", 0.8);
                // Aimed, the trigger held for ten shots, then a second still.
                int shots0 = _localShots;
                _rigFire = true; await Run("burst", 10.0, () => _localShots - shots0 >= 10); _rigFire = false;
                GD.Print($"uiMotion: burst {_localShots - shots0} shots");
                await Run("recover", 1.0);
                _rigAim = false; await Run("unaim2", 0.6);
                System.IO.File.WriteAllText(motionCsv, csv.ToString());
                GD.Print($"uiMotion: {motionCsv}");
                return;
            }
            // -uiFpSheet: instead of one shot, every first-person pose of what
            // is in hand (task 4: the code poses and the reload / swing curves
            // frozen at fractions; ViewModel.FpSheet), <path minus .png>
            // -<name>-<percent>.png each, with its `fp:` line. tools/fp_sheet.sh
            // runs it over every body and hold. -uiFpSheetOnly <prefix>[,<prefix>...]:
            // only the poses whose name starts so (fp_reload, fp_attack_spin, ...).
            if (Flag("-uiFpSheet"))
            {
                string only = Arg("-uiFpSheetOnly");
                if (Arg("-rigHold") is string item && _character.Held != item) throw new InvalidOperationException($"{item} is not in hand");
                foreach (var (clip, at) in _viewModel.FpSheet())
                {
                    // A comma list picks several sets (framing pass: "fp_idle,fp_ads").
                    if (only != null && !Array.Exists(only.Split(','), o => clip.StartsWith(o) && !(o == "fp_attack" && clip.StartsWith("fp_attack_spin")))) continue;
                    _rigAim = clip.StartsWith("fp_ads");
                    _rigLowered = clip.StartsWith("fp_lower");
                    _viewModel.FpPose(clip, at);
                    await Wait(0.5);   // the aim and the lowering ease in
                    string frame = $"{path[..^4]}-{clip}-{at * 100:00}.png";
                    await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
                    GetViewport().GetTexture().GetImage().SavePng(frame);
                    GD.Print($"fp: {clip}@{at * 100:00} {_viewModel.FpAudit()}");
                }
                return;
            }
            if (Flag("-uiDemo") && Flag("-uiHeadshot")) _combatFeed.HitMarker(false, true);   // the 0.18 s marker, in the shot
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            Image img = GetViewport().GetTexture().GetImage();
            Error err = img.SavePng(path);
            GD.Print($"uiShot: {path} {img.GetWidth()}x{img.GetHeight()} {err}");
            GD.Print($"fp: {_viewModel.FpAudit()}");
        }
    }
}
