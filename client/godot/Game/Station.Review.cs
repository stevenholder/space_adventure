using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    // Keep the route invisible to the player during a blind walk.
    public bool LogWalk;
    private static readonly string[] BayNames = { "Arrivals", "Salvage", "Fabrication", "Range", "Shuttle" };
    [System.Flags]
    private enum WalkStop { Tray = 1, Bench = 2, Line = 4, Skip = 8 }
    private WalkStop stops;
    private int lastBay;
    private readonly System.Collections.Generic.HashSet<int> visited = new();
    private double elapsed, benchTime, movingTime;
    private Vector3 lastWalkPosition;
    private bool finished;

    private void ResetWalkLog()
    {
        lastBay = -1;
        visited.Clear();
        stops = 0;
        elapsed = benchTime = movingTime = 0;
        lastWalkPosition = walker.Position;
        finished = false;
        RecordWalk(0);
    }

    private void Note(string message) =>
        GD.Print(System.FormattableString.Invariant($"Station walk {elapsed:F2}s  {message}"));

    // A snapshot on reconnect describes saved state, not a new accomplishment.
    private void RecordTrainingStep(string previous, bool reset, bool resumed)
    {
        if (reset)
        {
            ResetWalkLog();
            string mode = replay ? "replay" : resumed || previous != null || step != "salvage" ? "resume" : "start";
            Note($"Training {mode}, step={step}, markers={!HideMarkers}, scripted={SessionCheck}");
            return;
        }
        if (previous == step) return;
        switch (step)
        {
            case "bench" when previous == "salvage": Note("Parts recovered"); break;
            case "equip": Note("Pistol crafted"); break;
            case "range": Note("Pistol equipped"); break;
            case "qualified": Note("Qualified"); break;
        }
    }

    private void RecordWalk(double delta)
    {
        if (finished) return;
        elapsed += delta;
        if (!lastWalkPosition.IsEqualApprox(walker.Position)) movingTime += delta;
        lastWalkPosition = walker.Position;
        int bay = Bay(walker.Position);
        if (bay != lastBay)
        {
            Note(BayNames[bay] + (visited.Add(bay) ? "" : " (revisit)"));
            lastBay = bay;
        }
        if (NearMotor && !stops.HasFlag(WalkStop.Tray)) { stops |= WalkStop.Tray; Note("Salvage tray"); }
        if (NearBench && !stops.HasFlag(WalkStop.Bench))
        {
            stops |= WalkStop.Bench;
            benchTime = elapsed;
            Note("Fabrication bench");
        }
        if (AtLine && !stops.HasFlag(WalkStop.Line))
        {
            stops |= WalkStop.Line;
            Note(!stops.HasFlag(WalkStop.Bench) ? "Firing line" : System.FormattableString.Invariant($"Firing line, {elapsed - benchTime:F2}s from bench"));
        }
        if (bypass && !stops.HasFlag(WalkStop.Skip)) { stops |= WalkStop.Skip; Note("Skip confirmed"); }
        if (Link == null ? AtAirlock : AtDock)
        {
            Note(System.FormattableString.Invariant($"Airlock reached, {movingTime:F2}s moving"));
            finished = true;
        }
    }

    // Run the actual collision capsule to each interaction point at walking speed.
    private static readonly Vector3[] Route = {
        new(8,0,6), new(20,0,6), new(32,0,6), new(32,0,.5f),
        new(36,0,.5f), new(36,0,18), new(42,0,18)
    };
    private int leg;
    private float rangeSeconds, walkSeconds, gateSeconds;
    private bool direct;

    private void Review(float dt)
    {
        if (leg == 0 && walker.Position.Z == 18 && !walker.TestMove(walker.GlobalTransform,Vector3.Right * 16))
        {
            Fail("skip door open without confirmation");
            return;
        }
        if (direct && leg == 6 && gateTravel < 1)
        {
            gateSeconds += dt;
            if (skip.CollisionLayer == 0 || gateSeconds > 1) Fail("skip door opened early or stalled");
            return;
        }
        // For the bypass, approach the closed door on foot before confirming.
        Vector3 target = direct && leg == 5 ? new Vector3(18,0,18) : Route[leg];
        Vector3 diff = target-walker.Position;
        if (diff.Length() > .001f)
        {
            walkSeconds += dt;
            if (!direct && (leg == 2 || leg == 3)) rangeSeconds += dt;
            Walk(diff.LimitLength(Speed*dt));
            if (walker.Position.DistanceTo(target) >= diff.Length()) Fail($"blocked on leg {leg}");
            return;
        }
        if (leg == 0 && (!NearMotor || walker.TestMove(walker.GlobalTransform, Vector3.Forward*.68f) ||
                         !walker.TestMove(walker.GlobalTransform, Vector3.Forward*2)))
        {
            Fail("salvage tray clearance or barrier");
            return;
        }
        if (leg == 1 && (!NearBench || walker.TestMove(walker.GlobalTransform, Vector3.Forward*.79f) ||
                         !walker.TestMove(walker.GlobalTransform, Vector3.Forward*2)))
        {
            Fail("fabrication bench clearance or barrier");
            return;
        }
        if (leg == 3 && (!AtLine || walker.TestMove(walker.GlobalTransform, Vector3.Forward*1.3f) ||
                         !walker.TestMove(walker.GlobalTransform, Vector3.Forward*2) || rangeSeconds >= 60))
        {
            Fail("range barrier or timing");
            return;
        }
        if (!direct && leg == 3) step = "qualified";
        if (leg == 6 && (!AtDock || walker.TestMove(walker.GlobalTransform, Vector3.Right*.65f) ||
                         !walker.TestMove(walker.GlobalTransform, Vector3.Right*1.1f)))
        {
            Fail("shuttle transfer clearance or pressure hatch");
            return;
        }
        if (direct && leg == 5)
        {
            if (!CanSkip || !walker.TestMove(walker.GlobalTransform,Vector3.Right * 4))
            {
                Fail("skip prompt unreachable or door already open");
                return;
            }
            GateKey(Key.Enter);
            GateKey(UI.Binds.Of("interact"));
            GateKey(Key.Escape);
            GateKey(Key.Enter);
            if (bypass || confirm || skip.CollisionLayer == 0)
            {
                Fail("skip without confirmation or after cancel");
                return;
            }
            GateKey(UI.Binds.Of("interact"));
            GateKey(Key.Enter);
            if (!bypass || skip.CollisionLayer == 0)
            {
                Fail("skip confirmation or premature unlock");
                return;
            }
            step = "skipped";
        }
        if (++leg < Route.Length) return;
        var expected = direct ? WalkStop.Skip : WalkStop.Tray | WalkStop.Bench | WalkStop.Line;
        if (LogWalk && (!finished || stops != expected || visited.Count != (direct ? 2 : BayNames.Length)))
        {
            Fail($"incomplete walk log: stops={stops}, bays={visited.Count}");
            return;
        }
        if (!direct)
        {
            GD.Print($"Station bench to range: {rangeSeconds:F2} s at {Speed} m/s");
            GD.Print($"Station training walk to dock: {walkSeconds:F2} s excluding tasks");
            ResetWalk();
            step = "salvage";
            walkSeconds = 0;
            direct = true;
            leg = 5;
            return;
        }
        GD.Print($"Station bypass walk to dock: {walkSeconds:F2} s plus {gateSeconds:F2} s waiting for door");
        step = null; // Scene review starts before the first server snapshot.
        if (gateTravel != 1 || gatePads[0].Text != "✓")
        {
            Fail("gate did not finish opening");
            return;
        }
        ResetWalk();
        if (gateTravel != 0 || gatePads[0].Text != UseKey || skip.CollisionLayer == 0)
        {
            Fail("gate reset");
            return;
        }
        if (!ReviewScenes()) { Fail("scene skip, resume or approach camera"); return; }
        GD.Print("STATION PASS: training, firing barrier, gate cancel, confirmation, direct dock route, reset, scene skip and return");
        GetTree().Quit();
        SetPhysicsProcess(false);
    }

    private bool ReviewScenes()
    {
        void Snapshot(string current, bool reset)
        {
            var body = System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(new {
                Step = current, Busy = "", Reloaded = false, Loaded = 0, Reserve = 0, Hits = 0,
                Replay = false, Reset = reset, X = 36, Z = 18
            });
            byte[] packet = new byte[body.Length + 2];
            body.CopyTo(packet,2);
            Receive(packet);
        }
        bool Dismiss(string expected, SceneCue scene)
        {
            var before = walker.GlobalTransform;
            if (cue != scene || !caption.Visible || !SceneKey(Key.Space)) return false;
            return !caption.Visible && eye.Current && step == expected &&
                walker.GlobalTransform == before && !confirm && !bypass;
        }
        Snapshot("salvage",true);
        if (!Dismiss("salvage",SceneCue.Arrival)) return false;
        UpdateGuidance(false);
        if (!guidance.Visible || CurrentGoal().Stage != 1) return false;
        OnlineKey(UI.Binds.Of("journal"));
        if (!expanded || step != "salvage") return false;
        OnlineKey(UI.Binds.Of("journal"));
        if (expanded) return false;
        ShowCue(SceneCue.Arrival);
        AdvanceCue(9);
        UpdateGuidance(false);
        if (caption.Visible || !guidance.Visible || CurrentGoal().Stage != 1) return false;
        walker.Position = new(8,0,18);
        if (Waypoint(1) != Doors[0]) return false;
        walker.Position = Route[1];
        if (Waypoint(3) != Doors[2]) return false;
        Snapshot("salvage",true);
        if (cue != SceneCue.None) return false;
        Snapshot("bench",true);
        if (CurrentGoal().Stage != 2) return false;
        Snapshot("equip",true);
        if (CurrentGoal().Stage != 3) return false;
        Snapshot("range",true);
        if (CurrentGoal().Stage != 4) return false;
        Snapshot("qualified",false);
        if (!Dismiss("qualified",SceneCue.Certified)) return false;
        Snapshot("qualified",true);
        // A qualified player can look up parts again, without another craft.
        var dock = walker.Position;
        recipe = new() { Name = "Pocket Pulser", Seconds = 8, Inputs = { new() { Item = "comp.grip", Qty = 1 } } };
        OnlineKey(UI.Binds.Of("interact"));
        if (workshop != null) return false;
        walker.Position = Route[1];
        OnlineKey(UI.Binds.Of("interact"));
        if (workshop == null || locker != null || craftButton != null) return false;
        CloseWorkshop();
        if (step != "qualified" || !CurrentGoal().Complete) return false;
        recipe = null;
        walker.Position = dock;
        if (cue != SceneCue.None || !DockHint.Contains("Preview") || !SceneKey(Key.P)) return false;
        AdvanceCue(4);
        UpdateGuidance(false);
        if (guidance.Visible) return false;
        if (!chart.Visible || !feed.Current || !Dismiss("qualified",SceneCue.Approach)) return false;
        Snapshot("skipped",true);
        if (!guidance.Visible || CurrentGoal().Complete || !bypass || cue != SceneCue.None || !SceneKey(Key.P)) return false;
        AdvanceCue(8);
        return step == "skipped" && bypass && eye.Current && !chart.Visible && !caption.Visible;
    }

    private void Fail(string why)
    {
        GD.PushError($"Station review failed at {walker.Position}: {why}");
        SetPhysicsProcess(false);
        GetTree().Quit(1);
    }

    private static readonly (string Name, float X, float Z, float Yaw, float Pitch)[] Shots = {
        ("01-arrivals",8,18,38,0), ("02-salvage",8,11,0,4),
        ("03-fabrication",16,8.45f,-59,6), ("04-range",32,.5f,0,0),
        ("05-dock",36,8,180,0), ("06-observation",8,17,125,0),
        ("07-departures",34,15,139,0), ("08-airlock",34,18,-90,0),
        ("09-skip",15,18,-90,5), ("10-seat",3.2f,16.7f,86,-21),
        ("11-threshold",6.5f,15.6f,-21,-18),
        ("12-workcell",4.3f,9.3f,-32,0), ("13-tools",4.2f,6.5f,88,-6),
        ("14-sort",8,6.2f,35,-3), ("15-exit",9,6.6f,-94,0),
        ("16-printer",19,8.5f,-12,6), ("17-recipe",20.6f,6.04f,-4,5),
        ("18-stores",20,6,180,0), ("19-range",21.8f,6.5f,-81,0),
        ("20-approach",32,5.1f,0,5), ("21-line",29.1f,2.8f,-26,3),
        ("22-supply",35.1f,5.6f,-95,8), ("23-shuttle",34.8f,4,187,0),
        ("24-boarding",33,16,-107,4), ("25-departures",28,18,6,3),
        ("26-transfer",39.75f,18,-90,5), ("27-world",30,18,158,1),
        ("28-ship",37.8f,21.3f,-119,7), ("29-arrival",36,13.4f,-168,1),
        ("30-reverse",24,18,90,5), ("31-reader",17.32f,19.3f,-76,0),
        ("32-open",15,18,-90,5), ("33-welcome",8,18,80,0),
        ("34-certified",32,.5f,0,0), ("35-orbit",36,18,-90,0), ("36-relay",36,18,-90,0), ("37-pad",36,18,-90,0), ("38-kit",36,18,-90,0),
        ("39-departure",36,18,-90,0), ("40-descent",36,18,-90,0), ("41-landing",36,18,-90,0)
    };
    private int frame;
    private int warmup = 18; // Let the one-shot reflection probe finish before the first capture.
    public override void _Process(double delta)
    {
        if (Capture == null || Check) return;
        if (warmup-- > 0) return;
        var shot = Shots[frame / 6];
        if (shot.Name == "32-open" && gateTravel == 0) SetGateTravel(1);
        walker.Position = new(shot.X,0,shot.Z);
        walker.RotationDegrees = new(0,shot.Yaw,0);
        eye.RotationDegrees = new(shot.Pitch,0,0);
        if (frame % 6 == 0)
        {
            if (shot.Name == "33-welcome")
            {
                ShowCue(SceneCue.Arrival);
                step = "salvage";
                UpdateGuidance(false);
            }
            if (shot.Name == "34-certified")
            {
                step = "qualified";
                ShowCue(SceneCue.Certified);
                UpdateGuidance(false);
            }
            if (shot.Name == "35-orbit")
            {
                ShowCue(SceneCue.Approach);
                UpdateGuidance(false);
                prompt.Text = "";
            }
            if (shot.Name == "36-relay") AdvanceCue(5);
            if (shot.Name == "37-pad") AdvanceCue(2.95);
            if (shot.Name == "39-departure") { BeginDescent(); AdvanceFlight(.4,18); }
            if (shot.Name == "40-descent") AdvanceFlight(.85,56);
            if (shot.Name == "41-landing") AdvanceFlight(1,97);
            if (shot.Name == "38-kit")
            {
                ShowCue(SceneCue.None);
                starterCells = 24;
                OnlineKey(UI.Binds.Of("interact"));
                UpdateGuidance(false);
            }
        }
        if (++frame % 6 != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        if (image == null || image.SavePng(System.IO.Path.Combine(Capture,shot.Name+".png")) != Error.Ok)
        {
            Fail("capture requires a rendered window and writable destination folder");
            SetProcess(false);
            return;
        }
        if (frame == Shots.Length * 6) { SetProcess(false); GetTree().Quit(); }
    }
}
