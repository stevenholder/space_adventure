using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using System.Buffers.Binary;
using System.Text.Json;
using Input = Godot.Input;

namespace SpaceAdventure.Game;

// The public world stays outside this viewport, even if a previous character
// visited the planet. The connection keeps its normal ping and reconnect loop.
public partial class Boot
{
    private Station privateStation;
    private bool StationMenuOpen => _gameMenu.Open || _controlsView.Open || _settingsView.Open;
    private SubViewportContainer stationScreen;

    private void StationFrame(byte[] frame)
    {
        if (privateStation?.Descending == true) CloseStation();
        if (privateStation == null)
        {
            CloseAllPanels();
            _ui.Root.Visible = false;
            stationScreen = new SubViewportContainer { Stretch = true };
            AddChild(stationScreen);
            stationScreen.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            var view = new SubViewport { OwnWorld3D = true, AudioListenerEnable3D = true };
            stationScreen.AddChild(view);
            privateStation = new Station {
                PlayerSettings = _settings,
                Sound = _sfx, Volume = StepVolume,
                MenuOpen = () => StationMenuOpen,
                ToggleMenu = ToggleGameMenu,
                Link = _net, MouseSensitivity = _settings.MouseSensitivity,
                LogWalk = Flag("-stationLog"),
                HideMarkers = Flag("-stationNoMarkers"),
                WorkshopIcons = _icons, WorkshopAssets = _assets, Pilot = _character,
                MakeArms = (camera, parent) => {
                    camera.AddChild(new OmniLight3D {
                        Position = new(-.10f, .30f, .05f), LightEnergy = 2.5f,
                        OmniRange = 3f, LightCullMask = VmLayer, ShadowEnabled = false
                    });
                    var arms = new ViewModel(camera, _material, VmLayer, parent, _assets);
                    arms.SetBody(SelfBody);
                    // The training station sends no `worn` rows: the arms take the row's own colours.
                    arms.Wear("skin", _character.Skin);
                    arms.Wear("suit", _character.Suit);
                    arms.BodyVisible = false;
                    return arms;
                },
                WorkshopShots = Arg("-stationWorkshopShots"),
                WalkCheck = Flag("-stationWalkCheck"),
                CheckControls = Flag("-stationControlsCheck") && DisplayServer.GetName() == "headless",
                SkipCheck = Flag("-stationSkipCheck") && Flag("-stationBoardCheck") && new System.Uri(_serverUrl).IsLoopback,
                BoardCheck = Flag("-stationBoardCheck") && new System.Uri(_serverUrl).IsLoopback,
                SessionCheck = (Flag("-stationSessionCheck") || Flag("-stationBoardCheck")) && new System.Uri(_serverUrl).IsLoopback
            };
            view.AddChild(privateStation);
        }
        privateStation.Receive(frame);
    }

    private void CloseStation()
    {
        if (privateStation == null) return;
        _landingWork?.Dispose();
        _landingWork = null;
        if (StationMenuOpen) CloseAllPanels();
        stationScreen.QueueFree();
        privateStation = null;
        stationScreen = null;
        _ui.Root.Visible = true;
    }
}

public partial class Station
{
    public NetClient Link;
    public bool SessionCheck, BoardCheck, WalkCheck, SkipCheck;
    private bool boardConfirm, boarding;
    private int starterCells;
    private string boardNotice;
    private double boardWait;
    private string step, busy;
    private double nextAction;
    public string WorkshopShots;
    private double reviewTime;
    private bool reviewedBag, reviewedOutfit, reviewedRecipe;

    // Exercise the live controls after containers have had time to lay out.
    private void CheckClick(Control control, MouseButton button)
    {
        if (control == null) return;
        GD.Print($"Station control: {step} {button}");
        if (WorkshopShots != null && DisplayServer.GetName() != "headless")
        {
            using var image = GetViewport().GetTexture().GetImage();
            image.SavePng(System.IO.Path.Combine(WorkshopShots, (step == "bench" && SuggestedRecipe != recipe ? SuggestedRecipe.Id : step) + ".png"));
        }
        Vector2 point = control.GetGlobalRect().GetCenter();
        var root = GetTree().Root;
        root.PushInput(new InputEventMouseMotion { Position = point, GlobalPosition = point }, true);
        foreach (bool down in new[] { true, false })
            root.PushInput(new InputEventMouseButton {
                Position = point, GlobalPosition = point, ButtonIndex = button, Pressed = down
            }, true);
    }

    // Loopback-only two-client smoke check. Walk the real capsule and submit
    // ordinary actions. There are no test grants or special server commands.
    private Vector3 CheckSalvageRoute()
    {
        int next = 0;
        while (next < Shelf && (salvaged & (1<<next)) != 0) next++;
        float x = ModulePoints[next].X;
        var at = walker.Position;
        if (Mathf.Abs(x-at.X) > .01f)
            return at.Z < 5.99f ? new(at.X,0,6) : new(x,0,6);
        return new(x,0,next == 0 ? 6 : 3);
    }

    private void CheckSession(double delta)
    {
        for (int lane=0; lane<targetOutlines.Length; lane++)
        {
            bool needed = step=="range" && (hits & (1<<lane)) == 0;
            if (targetOutlines[lane].IsVisibleInTree() != needed)
            {
                Fail($"lane {lane+1} highlight disagrees with server hits {hits}");
                return;
            }
        }
        if (SkipCheck) { CheckSkipRoute(delta); return; }
        if (CheckControls && TestControls(delta)) return;
        if (WorkshopShots != null && DisplayServer.GetName() != "headless" && step == "salvage" && reviewTime < 9)
        {
            reviewTime += delta;
            if (reviewTime >= 4 && reviewTime-delta < 4) OnlineKey(Binds.Of("journal"));
            if (reviewTime >= 7 && reviewTime-delta < 7) OnlineKey(Binds.Of("journal"));
            if ((reviewTime >= 1 && reviewTime-delta < 1) || (reviewTime >= 5 && reviewTime-delta < 5) || reviewTime >= 9)
            {
                using var image = GetViewport().GetTexture().GetImage();
                image.SavePng(System.IO.Path.Combine(WorkshopShots, reviewTime < 5 ? "arrival.png" : reviewTime < 9 ? "steps.png" : "objective.png"));
            }
            return;
        }
        if (WorkshopShots != null && DisplayServer.GetName() != "headless" &&
            (step == "bench" && !reviewedBag || step == "range" && !reviewedOutfit))
        {
            if (locker == null)
            {
                OnlineKey(Binds.Of("bags"));
                if (step == "range") locker?.Show(true);
                reviewTime = 0;
            }
            else if ((reviewTime += delta) >= 1)
            {
                using var image = GetViewport().GetTexture().GetImage();
                image.SavePng(System.IO.Path.Combine(WorkshopShots, step == "bench" ? "parts.png" : "outfit.png"));
                if (step == "bench") reviewedBag = true;
                else reviewedOutfit = true;
                CloseWorkshop();
            }
            return;
        }
        if (step == "range" && NearBench && !reviewedRecipe && recipe != null)
        {
            OnlineKey(Binds.Of("interact"));
            if (workshop == null || locker != null || craftButton != null)
            {
                Fail("expected a read-only recipe after equipping");
                return;
            }
            CloseWorkshop();
            reviewedRecipe = true;
        }
        if (step == "qualified" && hits == 7 && loaded + reserve == 0)
        {
            if (BoardCheck && !AtDock)
            {
                // Rejoining after qualification now leaves us at the firing line.
                var waypoint = walker.Position.X < 35.99f ? Route[4] : Route[5];
                Walk((waypoint - walker.Position).LimitLength(Speed * (float)delta));
                nextAction = .4;
                return;
            }
            if (BoardCheck && AtDock)
            {
                if ((nextAction -= delta) > 0) return;
                if (!boarding) { OnlineKey(Binds.Of("interact")); OnlineKey(Key.Enter); }
                return;
            }
            GD.Print("PRIVATE STATION PASS: salvage, craft, equip, reload, three targets and qualification");
            SetPhysicsProcess(false);
            GetTree().Quit();
            return;
        }
        Vector3 target = step switch {
            "salvage" => CheckSalvageRoute(),
            "bench" when walker.Position.Z < 5.99f => new Vector3(walker.Position.X,0,6),
            "range" => walker.Position.X < 31.99f ? Route[2] : Route[3],
            _ => Route[1]
        };
        var diff = target - walker.Position;
        if (diff.Length() > .01f)
        {
            Walk(diff.LimitLength(Speed * (float)delta));
            nextAction = .42;
            return;
        }
        nextAction -= delta;
        if (nextAction <= 0 && busy == "")
        {
            if (step == "salvage" && !WalkCheck)
            {
                walker.Rotation = Vector3.Zero;
                if (ModuleIndex == Shelf && WorkshopShots != null && DisplayServer.GetName() != "headless")
                {
                    using var image = GetViewport().GetTexture().GetImage();
                    image.SavePng(System.IO.Path.Combine(WorkshopShots, "shelf.png"));
                }
            }
            if (WalkCheck && step == "salvage")
            {
                GD.Print("STATION WALK: quit at motor before gathering");
                GetTree().Quit();
                return;
            }
            if (step == "bench" && recipe != null)
            {
                walker.Rotation = Vector3.Zero;
                if (workshop == null) OnlineKey(Binds.Of("interact"));
                else CheckClick(craftButton, MouseButton.Left);
            }
            else if (step == "equip" && recipe != null)
            {
                if (workshop == null) OnlineKey(Binds.Of("bags"));
                else if (WorkshopShots != null && DisplayServer.GetName() != "headless")
                    CheckClick(locker.EquipButton, MouseButton.Left);
                else CheckClick(locker.PistolSlot, MouseButton.Right);
            }
            else if (step != "range" || loaded + reserve == 0) OnlineKey(Binds.Of("interact"));
            else if (loaded == 0) OnlineKey(Binds.Of("reload"));
            else
            {
                if (hits == 1 && WorkshopShots != null && DisplayServer.GetName() != "headless")
                {
                    using var image = GetViewport().GetTexture().GetImage();
                    image.SavePng(System.IO.Path.Combine(WorkshopShots, "range.png"));
                }
                int lane = (hits & 1) == 0 ? 0 : (hits & 2) == 0 ? 1 : 2;
                eye.LookAt(new Vector3(28.25f + lane * 3.75f, 2, -14.68f));
                if (!checkedSights)
                {
                    if (!checkAim) { checkAim = true; nextAction = .32; return; }
                    if (guidance.ReticleOpacity > .01f) { Fail("aimed reticle still visible"); return; }
                    if (WorkshopShots != null && DisplayServer.GetName() != "headless")
                    {
                        using var image = GetViewport().GetTexture().GetImage();
                        image.SavePng(System.IO.Path.Combine(WorkshopShots, "aimed.png"));
                    }
                    checkedSights = true;
                    checkAim = false;
                    nextAction = .32;
                    return;
                }
                if (hits == 0 && guidance.ReticleOpacity < .99f) { Fail("hip reticle not restored"); return; }
                if (hits == 0) GD.Print("SIGHTS PASS: ADS hidden and hip reticle restored");
                FireAtRange();
            }
            nextAction = .6;
        }
    }
    private bool replay;
    private int loaded, reserve, hits;
    private double sendAfter;
    private Vector3 lastSent, lastLook;

    public void Receive(byte[] frame)
    {
        using var doc = JsonDocument.Parse(new System.ReadOnlyMemory<byte>(frame, 2, frame.Length - 2));
        var state = doc.RootElement;
        string next = state.GetProperty("Step").GetString();
        if (step != next) GD.Print($"Private station checkpoint: {next}");
        string previous = step;
        int oldReserve = reserve, oldHits = hits;
        string oldBusy = busy;
        step = next;
        busy = state.GetProperty("Busy").GetString();
        loaded = state.GetProperty("Loaded").GetInt32();
        reserve = state.GetProperty("Reserve").GetInt32();
        hits = state.GetProperty("Hits").GetInt32();
        UpdateTargetOutlines();
        replay = state.GetProperty("Replay").GetBoolean();
        starterCells = state.TryGetProperty("StarterCells", out var kit) ? kit.GetInt32() : 0;
        if (boarding && state.TryGetProperty("Notice",out var message) && message.GetString() is { Length: > 0 } notice)
        {
            boardNotice = notice;
            boarding = false;
            Sound?.Play("ui.error");
        }
        bool resumed = state.TryGetProperty("Pose", out var pose);
        bool reset = state.GetProperty("Reset").GetBoolean();
        if (reset)
        {
            lastSent = walker.Position = new(state.GetProperty("X").GetSingle(), 0, state.GetProperty("Z").GetSingle());
            walker.RotationDegrees = new(0, step switch {
                "salvage" => 80, "skipped" or "qualified" => -90, _ => 0 }, 0);
            eye.Rotation = Vector3.Zero;
            if (resumed)
            {
                var aim = pose.GetProperty("Aim");
                var look = new Vector3(aim[0].GetSingle(), aim[1].GetSingle(), aim[2].GetSingle());
                if (look.LengthSquared() > .99f)
                {
                    walker.Rotation = new(0, Mathf.Atan2(-look.X, -look.Z), 0);
                    eye.Rotation = new(Mathf.Asin(Mathf.Clamp(look.Y, -1, 1)), 0, 0);
                }
                if (step == "skipped") SetGateTravel(1);
            }
            lastLook = -eye.GlobalBasis.Z;
            ResetController();
            if (SessionCheck) GD.Print($"Station start: {walker.Position} restored={resumed}");
            confirm = boardConfirm = boarding = false;
            boardNotice = null;
        }
        if (LogWalk && Link != null) RecordTrainingStep(previous, reset, resumed);
        if (previous != step || (cue == SceneCue.Approach && !AtDock))
        {
            ShowCue(step switch {
                "salvage" when previous == null && !resumed => SceneCue.Arrival,
                "qualified" when previous == "range" => SceneCue.Certified,
                _ => SceneCue.None
            });
        }
        ReadWorkshop(state, previous);
        if (recipe != null && pistol == null && MakeArms != null)
        {
            pistol = MakeArms(eye, this);
            pistol.Hold("");
        }
        SyncWork(state, oldBusy);
        HearState(previous, oldBusy ?? "", oldReserve, oldHits, reset);
        if (step == "range" && recipe != null)
        {
            if (pistol != null && (previous != step || reset))
            {
                string item = recipe.Output.Item;
                rangeFx = null;
                pistol.Hold(trainee.Defs.ItemAsset(item), trainee.Defs.HoldSuffix(item));
                if (previous == "equip") pistol.Inspect();
            }
            if (busy == "reload" && oldBusy != busy)
                pistol.Reload(trainee.Defs.Item(recipe.Output.Item).Weapon.ReloadTime);
        }
        bypass = step == "skipped";
        UpdateGuidance(false);
    }

    private void SendStation(string action, string recipeId = null)
    {
        if (Link.State != LinkState.Joined) return;
        Vector3 look = -eye.GlobalBasis.Z;
        byte[] body = JsonSerializer.SerializeToUtf8Bytes(new {
            Action = action, Aiming = action == "fire" && rangeAim, Recipe = recipeId, Module = action == "gather" ? ModuleIndex + 1 : 0, X = walker.Position.X, Y = walker.Position.Y, Z = walker.Position.Z,
            Aim = new[] { look.X, look.Y, look.Z }
        });
        var frame = new byte[body.Length + 2];
        BinaryPrimitives.WriteUInt16LittleEndian(frame, Msg.Station);
        body.CopyTo(frame, 2);
        Link.Send(frame);
    }

    private bool AtLine => walker.Position.Z < 2.4f && walker.Position.X > 26.5f && walker.Position.X < 37.5f;
    private bool CanSkip => AtGate && step is not ("skipped" or "qualified");

    private void OnlineKey(Key key)
    {
        if (boarding) return;
        if (key == Binds.Of("journal")) { expanded = !expanded; return; }
        if (key == Key.Escape) { confirm = boardConfirm = false; return; }
        if (key is Key.Minus or Key.Equal && Volume != null)
        {
            Volume(key == Key.Equal ? 1 : -1);
            Sound?.Play("ui.click");
            volumeShown = 2;
            return;
        }
        if (key == Binds.Of("bags") && recipe != null)
        {
            ShowWorkshop(false);
            return;
        }
        if (AtDock && !replay && starterCells > 0)
        {
            if (key == Binds.Of("interact")) { boardNotice = null; boardConfirm = true; }
            if (key == Key.Enter && boardConfirm)
            {
                boardConfirm = false;
                boarding = true;
                boardWait = 6;
                Sound?.PlayAt("shuttle.hatch", HatchAt, parent: this);
                SendStation("board");
            }
            return;
        }
        if (GateKey(key)) return;
        if (key == Binds.Of("reload") && step == "range" && AtLine) SendStation("reload");
        if (key == Key.F5) SendStation("recover");
        if (busy != "") return;
        if (key != Binds.Of("interact")) return;
        if (step == "salvage" && NearMotor) SendStation("gather");
        if (step == "crafting" && NearBench && order?.Ready == true) SendStation("collect");
        if ((step is "bench" or "salvage" && NearBench) || CanReviewRecipe)
        {
            if (recipe != null) ShowWorkshop(true);
            else SendStation("craft");
        }
        if (step == "equip" && recipe == null) SendStation("equip");
        if (step == "range" && AtLine) SendStation("refill");
    }

    private bool NearMotor => walker.Position.DistanceTo(SalvagePoint) <= 1.95f;
    private bool NearBench => walker.Position.DistanceTo(new Vector3(20,0,3.8f)) <= 3.5f;
    private static string Bind(string action) => Binds.Name(Binds.Of(action));
    private static string UseKey => Bind("interact");
    private double volumeShown;
    private void TickOnline(double delta)
    {
        volumeShown -= delta;
        if (Link.State != LinkState.Joined)
        {
            CloseWorkshop();
            return;
        }
        if (!AtDock) { boardConfirm = false; boardNotice = null; }
        if (boarding && (boardWait -= delta) <= 0) boarding = false;
        sendAfter -= delta;
        if (sendAfter <= 0)
        {
            sendAfter = .1;
            Vector3 look = -eye.GlobalBasis.Z;
            if (walker.Position != lastSent || !look.IsEqualApprox(lastLook))
            {
                lastSent = walker.Position;
                lastLook = look;
                SendStation("move");
            }
            else if (busy != "") SendStation("poll");
        }
    }
}
