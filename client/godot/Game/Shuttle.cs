// The scheduled shuttles as they are seen and ridden (docs/SHUTTLE.md): its crew,
// ramp, gear, freight, engines and sounds, the boards that say when it comes,
// and the words in its seats. The timetable is the server's; what it says is in
// client/shared/Core/Ferry.cs.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    /// <summary>Every Label3D in this group shows when a shuttle leaves or comes: that of the line in its metadata, without any the one to the station.</summary>
    internal const string FerryBoards = "ferry_status";
    internal const string FerryLine = "line";
    internal const string FerryEnd = "end"; // which end of its line a board is at; without it, by where it hangs
    private readonly Dictionary<string, FerryNote> _ferries = new();

    private FerryNote FerryOf(string line) => _ferries.TryGetValue(line, out FerryNote n) ? n : new FerryNote();
    private FerryNote FerryOf(EntityView v) => _ferries.Values.FirstOrDefault(n => n.Vehicle == v.Label) ?? new FerryNote();
    private string FerryHint(uint id) => _views.TryGet(id, out EntityView v) ? FerryOf(v).Hint(Binds.Name(Binds.Of("interact")), ServerNow) : "";

    private double ServerNow => _timeline.RenderSeconds;

    private void OnFerry(string json)
    {
        FerryNote note = FerryNote.Parse(json);
        _ferries[note.Line] = note;
        GD.Print($"ferry {note.Line}: {note.State} at {note.Tick}, {note.Cases} case(s)");
    }

    private bool IsFerry(uint id) => id != 0 && _views.TryGet(id, out EntityView v) && v.PublicKind == "ferry";

    /// <summary>Per frame, after the ships have their places and before those who sit in them.</summary>
    private void FerryFrame(float dt)
    {
        double now = ServerNow;
        foreach (Node n in GetTree().GetNodesInGroup(FerryBoards))
        {
            if (n is not Label3D board) continue;
            string line = FerryOf(board.HasMeta(FerryLine) ? (string)board.GetMeta(FerryLine) : FerryNote.Station)
                .Board(now, board.HasMeta(FerryEnd) ? (int)board.GetMeta(FerryEnd) : HavenPort.Near(Frame.Site(board)) ? 0 : 1);
            if (board.Text != line) board.Text = line;
        }
        foreach (EntityView v in _views.All)
            if (v.PublicKind == "ferry" && v.Model != null && v.Root != null)
                ShuttleBody.Of(v, _views, _sfx).Tend(dt, _seatVehicle == v.Id, new FlightFeed
                {
                    Note = FerryOf(v), Now = now, Ground = _here?.Space == true ? null : _terrain,
                    Passengers = _views.All.Count(b => b.ParentId == v.Id),
                });
    }

    /// <summary>
    /// -rigFerry &lt;dir&gt;: rides the shuttle up, with a picture at each stage. It
    /// waits for one with time to walk to it, so up to 4 min by the clock. Quits 0
    /// when it stood on the station's deck. -rigLine &lt;id&gt; rides that line to its base instead.
    /// </summary>
    private async System.Threading.Tasks.Task RigFerry(string dir)
    {
        if (Flag("-rigLarge")) { GetWindow().Borderless = true; GetWindow().Size = new Vector2I(1920, 1080); }
        async System.Threading.Tasks.Task<bool> Until(System.Func<bool> done, double seconds)
        {
            for (double end = Clock.Now + seconds; Clock.Now < end && !done();) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            return done();
        }
        async System.Threading.Tasks.Task Shot(string name, double after = .4)
        {
            await Until(() => false, after);
            GetViewport().GetTexture().GetImage().SavePng($"{dir}/{name}.png");
            GD.Print($"ferry: shot {name}  '{_interact.Notice}{_interact.Prompt}'");
        }
        string line = Arg("-rigLine") ?? FerryNote.Station;
        bool local = line != FerryNote.Station;
        FerryNote Note() => FerryOf(line);
        int end = 0;
        EntityView ship = null;
        Vector3 Part(float x, float y, float z) => ship.Root.GlobalTransform * new Vector3(x, y, z);
        bool Here() => (ship = _views.All.FirstOrDefault(v => v.PublicKind == "ferry" && v.Label == Note().Vehicle && v.Model != null)) != null;
        bool Standing() => Here() && Note().State == FerryNote.Boarding && Note().End == end && ship.Speed < .1f;
        async System.Threading.Tasks.Task Look(Vector3 at) { _fps.FaceToward(Eye, at); await Until(() => false, .1); }
        void Quit(string fail) { GD.Print(fail == null ? "ferry: PASS" : $"ferry: FAIL {fail}"); GetTree().Quit(fail == null ? 0 : 1); }

        if (!await Until(() => _worldBuilt && _gotSnapshot && _startup == null && Eye.Length() > 1, 180)) { Quit("no world"); return; }
        // The lines of the other planets: from a port laid out like any other, to a station of the same host.
        SecurityDef port = _character.Defs.Security.Find(s => PlaceNames.Line(_drawn?.Id, s.Zone) == line && line.Length > 0 && _drawn?.Id != "haven");
        double r = _terrain.Datum;
        Deck.Tangent(port == null ? new Vec3(0, 1, 0) : new Vec3(port.Dir[0], port.Dir[1], port.Dir[2]), out Vec3 east, out Vec3 up, out Vec3 north);
        Vector3 Ground(double x, double z) => Frame.Draw((east * x + up * System.Math.Sqrt(r * r - x * x - z * z) + north * z).Normalized() * r);
        foreach (var (x, z) in port != null ? new[] { (0, 8), (-20, 24), (-29, 36) } : local ? new[] { (0, 8), (5, 18), (8, 21), (6, 28), (6, 61) } : new[] { (0, 8), (5, 18), (8, 21), (8, 28) })
        {
            await ApproachTo(Ground(x, z), 2f);
            GD.Print($"ferry: walked to {Viewer.Pos.X:0.0}, {Viewer.Pos.Z:0.0}");
        }
        await Look((port != null ? Ground(-34, 60) : local ? Ground(20, 68) : Ground(17, 44)) + Vector3.Up * 6);
        await Shot("01-waiting");
        if (!await Until(() => Note().State == FerryNote.Away && Note().End == 0 && Note().Left(ServerNow) < 12, 260)) { Quit("it does not come"); return; }
        for (double left = 10; left > 0; left -= 3)
        {
            await Until(() => Note().State != FerryNote.Away || Note().Left(ServerNow) < left, 12);
            if (Here()) await Look(Part(0, 3, 0));
            await Shot($"02-coming-{left}", 0);
        }
        if (!await Until(Standing, 30)) { Quit("it does not land"); return; }
        await Look(Part(0, 2.5f, 0));
        await Shot("03-landed", 3);
        await ApproachTo(Part(0, 1.6f, -16), 2f);
        await Look(Part(0, 2.4f, 0));
        await Shot("04-ramp");
        await ApproachTo(Part(0, 3f, -4.5f), 1f);
        await Look(Part(0, 2.4f, 5));
        await Shot("05-cabin");
        await ApproachTo(Part(0, 3f, 2.2f), .8f);
        await Look(Part(.85f, 2.4f, 4.6f));
        await Shot("05-pilot");
        await Look(Part(-.85f, 2.4f, 4.6f));
        await Shot("05-copilot");
        await ApproachTo(Part(0, 3f, -4.5f), 1f);
        await Look(Part(1.45f, 2.1f, -3.4f));
        await Shot("06-seat");
        if (_interact.Target == ship.Id) EnterVehicle(ship);
        if (!await Until(() => _seat > 2, 3)) { Quit("no seat"); return; }
        await Look(Part(-1.5f, 2.6f, -1));
        await Shot("07-seated", 1);
        await Look(Part(0, 2.7f, 6));
        await Shot("08-ahead");
        await Until(() => Note().State == FerryNote.Away, 70);
        await Shot("09-off", 6);
        await Shot("10-climb", 10);
        if (local)
        {
            end = 1;
            await Look(Part(3, 2.4f, 5));
            await Shot("11-cruise", 12);
            await Until(() => Note().Left(ServerNow) < 12, 60);
            await Shot("12-coming-down");
            if (!await Until(Standing, 30)) { Quit("it does not land at the base"); return; }
            await Until(() => false, 3);
            _net.Send(Encode.Disembark());
            if (!await Until(() => _seat == 0, 3)) { Quit("does not get out"); return; }
            await ApproachTo(Part(0, 3f, -5.5f), 1f);
            await Look(Part(0, 2.6f, -30));
            await Shot("13-down-the-ramp");
            await ApproachTo(Part(0, 1.6f, -14.5f), 1.5f);
            await Look(Part(0, 3f, -40));
            await Shot("14-the-base");
            if (port != null)
            {
                await ApproachTo(Part(-9, 1.6f, -14), 1.5f);
                await Look(Part(0, 2.6f, -2));
                await Shot("15-at-the-station");
                await Until(() => Note().State == FerryNote.Away, 80);
                await Shot("16-leaving", 5);
                Quit(OnDeck ? null : "not on the deck");
                return;
            }
            await Look(Part(0, 2.6f, 0));
            await Shot("15-at-the-base");
            await Until(() => Note().State == FerryNote.Away, 80);
            await Shot("16-leaving", 7);
            Quit(null);
            return;
        }
        if (!await Until(() => _here?.Space == true, 40)) { Quit("not in space"); return; }
        if (!await Until(Here, 5) || _seat < 3) { Quit("lost the seat"); return; }
        await Look(Part(0, 2.7f, 6));
        await Shot("11-space", 1);
        await Until(() => Note().Left(ServerNow) < 9, 60);
        await Shot("12-entering");
        if (!await Until(Standing, 30)) { Quit("it does not land there"); return; }
        await Until(() => false, 3);
        _net.Send(Encode.Disembark());
        if (!await Until(() => _seat == 0, 3)) { Quit("does not get out"); return; }
        await Look(Part(0, 1.8f, -14));
        await Shot("13-out");
        await ApproachTo(Part(0, 1.6f, -9.5f), 1f);
        await ApproachTo(Part(0, 1.6f, -13.5f), 1f);
        await Look(new Vector3(0, 0, -1) + Eye + Vector3.Up * .25f);
        await Shot("14-arrivals");
        await ApproachTo(Part(-9, 1.6f, -14), 1.5f);
        await Look(Part(0, 2.6f, -2));
        await Shot("15-at-the-station");
        bool deck = OnDeck;
        await Until(() => Note().State == FerryNote.Away, 70);
        foreach (int t in new[] { 1, 5, 7, 10 }) // seconds after it lifted off
        {
            await Until(() => Note().Leg * 2 - Note().Left(ServerNow) > 60 + t, 12);
            if (Here()) await Look(Part(0, 3, 0));
            await Shot($"16-leaving-{t}", 0);
        }
        Quit(deck ? null : "not on the deck");
    }
}

public sealed partial class EntityViews
{
    /// <summary>
    /// Somebody who belongs to a vehicle and is on no wire: sits in `seat` for good.
    /// A step a frame, and nobody else in the next 0.2 s: a person takes 30 to 60 ms
    /// to make, and their file, if it is the first of them, over a second to read.
    /// </summary>
    internal IEnumerable<bool> Crew(EntityView vehicle, VehicleDef.SeatDef seat, string body, string role, System.Action<Node3D> seated)
    {
        foreach (string model in new[] { body, "hair." + HavenLook.For(role)?.Hair })
            foreach (bool step in _assets.PrepareModel(model)) yield return step;
        yield return false; // nor in the frame that made the vehicle
        var root = new Node3D { Name = role, Transform = InSeat(seat) };
        vehicle.Root.AddChild(root);
        _assets.Attach(body, root, model =>
        {
            var view = new EntityView { Type = EntityType.Npc, Label = role, Root = root, Model = model, Look = HavenLook.For(role) };
            view.Look.Prepare(view, _assets);
            view.Motion = null; // it walks nowhere
            view.Anim = CharacterAnim.For(model);
            view.Anim?.Sit("sit_drive");
            Dress(view);
            seated(model);
        });
        for (double next = Clock.Now + GentlyEvery; Clock.Now < next;) yield return false;
    }
}

/// <summary>What moves on the shuttle's model. A child of its entity's root, for as long as that is there.</summary>
internal sealed partial class ShuttleBody : Node3D
{
    private const string Id = "shuttle-body";
    private readonly List<ShaderMaterial> _flames = new();
    private readonly List<OmniLight3D> _lamps = new();
    private readonly List<Node3D> _cases = new();
    private AnimationPlayer _clips;
    private FlightDeck _deck;
    private string _maker = "";
    private Sfx _sfx;
    private Node _hum;
    private readonly List<(Node3D Node, Basis Level)> _nacelles = new();
    private float _ramp = -1, _gear = -1, _level = -1, _power;
    private double _aloft = 99;
    private bool _wasOpen, _wasFlying, _seen;
    private IEnumerator<bool> _boarding; // the crew, until both sit

    internal static ShuttleBody Of(EntityView v, EntityViews views, Sfx sfx)
    {
        if (v.Root.GetNodeOrNull<ShuttleBody>(Id) is ShuttleBody old) return old;
        var body = new ShuttleBody { Name = Id, _sfx = sfx };
        v.Root.AddChild(body);
        body.Dress(v, views);
        return body;
    }

    /// <summary>The sound of this maker's engines, or the default shuttle's: `ship.shuttle.rivet` has `shuttle.engine.rivet`.</summary>
    private string Own(string sound) => _maker != "" && _sfx.Has(sound + _maker) ? sound + _maker : sound;

    private void Dress(EntityView v, EntityViews views)
    {
        const string plain = "ship.shuttle";
        _maker = v.Label.StartsWith(plain + ".") ? v.Label[plain.Length..] : "";
        _clips = AssetRegistry.Descendants<AnimationPlayer>(v.Model).FirstOrDefault();
        if (_clips != null) _clips.Active = false; // Pose
        for (int i = 0; AssetRegistry.FindNode(v.Model, $"case.{i}") is Node3D c; i++) _cases.Add(c);
        for (int i = 0; AssetRegistry.FindNode(v.Model, $"engine.{i}") is Node3D at; i++)
        {
            ShaderMaterial paint = HavenCoast.Paint(EngineGlow.Glow);
            _flames.Add(paint);
            at.AddChild(new MeshInstance3D
            {
                Mesh = new QuadMesh { Size = new(1.9f, 1.9f) }, MaterialOverride = paint,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, CustomAabb = new Aabb(-Vector3.One * 40, Vector3.One * 80),
            });
            var lamp = new OmniLight3D { LightColor = new Color("8fdcff"), OmniRange = 9, LightEnergy = 0, ShadowEnabled = false };
            at.AddChild(lamp);
            _lamps.Add(lamp);
        }
        foreach (string side in new[] { "nacelle.l", "nacelle.r" })
            if (AssetRegistry.FindNode(v.Model, side) is Node3D n) _nacelles.Add((n, n.Basis));
        // The cabin's own light is baked; these only light who is in it.
        foreach (var at in new Vector3[] { new(0, 3.5f, -5.4f), new(0, 3.5f, -1.4f), new(0, 3.6f, 4.3f) })
        {
            var lamp = new OmniLight3D { Position = at, OmniRange = 4.6f, LightColor = new Color("ffcf94"), LightEnergy = .35f, ShadowEnabled = false,
                DistanceFadeEnabled = true, DistanceFadeBegin = 60, DistanceFadeLength = 30 };
            AddChild(lamp);
        }
        if (views.Defs.Vehicle(v.Label) is not { Crew: >= 2 } def) return;
            _deck = new FlightDeck(v.Root, v.Model, def);
            _boarding = views.Crew(v, def.Seats[0], "char.player", "npc.haven.pilot", body => _deck.Sit(0, body))
                .Concat(views.Crew(v, def.Seats[1], "char.player.f", "npc.haven.copilot", body => _deck.Sit(1, body))).GetEnumerator();
    }

    /// <summary>`feed` says where the flight is; how far its parts have moved is added here for the instruments.</summary>
    internal void Tend(float dt, bool aboard, FlightFeed feed)
    {
        if (_boarding?.MoveNext() == false) _boarding = null;
        (FerryNote note, double now) = (feed.Note, feed.Now);
        bool open = note.Open(now), flying = note.State == FerryNote.Away;
        // One that comes into view in the air has long lifted off.
        _aloft = note.State == FerryNote.Boarding ? 0 : note.State == FerryNote.Away ? _aloft + dt : 99;
        double left = note.Left(now);
        for (int i = 0; i < _cases.Count; i++) _cases[i].Visible = i < note.Cases;
        // 0 down, 1 shut or up. Both take their time, but not on the first look.
        float ramp = open ? 0 : 1, gear = note.Upright(now, _aloft) ? 0 : 1, level = gear;
        ramp = _seen ? Mathf.MoveToward(_ramp, ramp, dt / 2.6f) : ramp;
        gear = _seen ? Mathf.MoveToward(_gear, gear, dt / 2.2f) : gear;
        level = _seen ? Mathf.MoveToward(_level, level, dt / 3.5f) : level;
        if (level != _level)
        {
            _level = level;
            foreach (var (n, flat) in _nacelles)
                n.Basis = flat * new Basis(Vector3.Right, Mathf.Pi / 2 * (1 - Mathf.SmoothStep(0, 1, level)));
        }
        if (ramp != _ramp || gear != _gear) Pose(_clips, ("ramp", _ramp = ramp), ("gear", _gear = gear));

        bool spool = note.State == FerryNote.Boarding && left < 14;
        float want = flying ? 1f : spool ? .45f : 0f;
        _power = _seen ? Mathf.MoveToward(_power, want, dt * .35f) : want;
        foreach (ShaderMaterial f in _flames) f.SetShaderParameter("light", _power);
        foreach (OmniLight3D l in _lamps) l.LightEnergy = _power * 2.2f;

        if (_power > 0 && !IsInstanceValid(_hum)) _hum = _sfx.Loop(Own("shuttle.engine"), this, new Vector3(0, 3, -4), 2f);
        if (_power <= 0 && _hum != null) { Sfx.Stop(_hum, 1.5f); _hum = null; }
        if (_seen && open != _wasOpen) _sfx.PlayAt("shuttle.hatch", ToGlobal(new Vector3(0, 1.5f, -7.6f)), aboard ? -4 : 0);
        if (_seen && flying != _wasFlying) _sfx.PlayAt(flying ? Own("shuttle.launch") : "shuttle.land", GlobalPosition, aboard ? -6 : 0);
        (_wasOpen, _wasFlying, _seen) = (open, flying, true);
        (feed.Power, feed.Upright, feed.Gear, feed.Ramp) = (_power, 1 - _level, 1 - _gear, 1 - _ramp);
        _deck?.Step(feed);
    }

    /// <summary>
    /// Two clips, each held where it is. Read by hand: one player puts back
    /// what the clip it plays does not key, so the ramp fell open as the gear moved.
    /// </summary>
    internal static void Pose(AnimationPlayer clips, params (string Clip, float At)[] poses)
    {
        if (clips == null) return;
        Node root = clips.GetNode(clips.RootNode);
        foreach (var (clip, at) in poses)
        {
            if (!clips.HasAnimation(clip)) continue;
            Animation a = clips.GetAnimation(clip);
            for (int i = 0; i < a.GetTrackCount(); i++)
            {
                if (root.GetNodeOrNull<Node3D>(a.TrackGetPath(i)) is not Node3D part) continue;
                double t = at * a.Length;
                switch (a.TrackGetType(i))
                {
                    case Animation.TrackType.Position3D: part.Position = a.PositionTrackInterpolate(i, t); break;
                    case Animation.TrackType.Rotation3D: part.Quaternion = a.RotationTrackInterpolate(i, t); break;
                }
            }
        }
    }

    /// <summary>-selftest: the ramp stays shut while the gear moves, and the gear out while the ramp does.</summary>
    internal static void Checks(System.Action<string, bool> check)
    {
        var stage = new Node3D();
        Node3D model = null;
        new AssetRegistry(new StandardMaterial3D()).Attach("ship.shuttle", stage, m => model = m);
        AnimationPlayer clips = model == null ? null : AssetRegistry.Descendants<AnimationPlayer>(model).FirstOrDefault();
        if (clips == null) { check("shuttle: its model loads with its clips", false); stage.Free(); return; }
        clips.Active = false;
        (Quaternion Ramp, Quaternion Gear) At(float ramp, float gear)
        {
            Pose(clips, ("ramp", ramp), ("gear", gear));
            return (AssetRegistry.FindNode(model, "ramp").Quaternion, AssetRegistry.FindNode(model, "gear.l").Quaternion);
        }
        var (down, gearOut) = At(0, 0);
        var (shut, gearIn) = At(1, 1);
        check("shuttle: the ramp and the gear both move", down.AngleTo(shut) > .5f && gearOut.AngleTo(gearIn) > .5f);
        bool still = true;
        for (float t = 0; t <= 1; t += .1f)
            still &= At(1, t).Ramp.AngleTo(shut) < .01f && At(t, 0).Gear.AngleTo(gearOut) < .01f;
        check("shuttle: the ramp stays shut while the gear moves, and the gear out while the ramp does", still);
        stage.Free();
    }
}
