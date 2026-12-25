// The scheduled shuttle as it is seen and ridden (docs/SHUTTLE.md): its crew,
// ramp, gear, freight, engines and sounds, the boards that say when it comes,
// and the words in its seats. The timetable is the server's; what it says is in
// client/shared/Core/Ferry.cs.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    /// <summary>Every Label3D in this group shows when it leaves or comes.</summary>
    internal const string FerryBoards = "ferry_status";
    private FerryNote _ferry = new();

    private double ServerNow => _timeline.RenderSeconds;

    private void OnFerry(string json)
    {
        _ferry = FerryNote.Parse(json);
        GD.Print($"ferry: {_ferry.State} at {_ferry.Tick}, {_ferry.Cases} case(s)");
    }

    private bool IsFerry(uint id) => id != 0 && _views.TryGet(id, out EntityView v) && v.PublicKind == "ferry";

    /// <summary>Per frame, after the ships have their places and before those who sit in them.</summary>
    private void FerryFrame(float dt)
    {
        double now = ServerNow;
        string line = _ferry.Board(now);
        foreach (Node n in GetTree().GetNodesInGroup(FerryBoards))
            if (n is Label3D board && board.Text != line) board.Text = line;
        foreach (EntityView v in _views.All)
            if (v.PublicKind == "ferry" && v.Model != null && v.Root != null)
                ShuttleBody.Of(v, _views, _sfx).Tend(dt, _ferry, now, HeightOf(v.Root), _seatVehicle == v.Id);
    }

    private float HeightOf(Node3D root)
    {
        Vec3 at = Frame.Where(root.GlobalPosition);
        return (float)(at.Length - _terrain.At(at).SampleRadius(at.Normalized()));
    }

    /// <summary>
    /// -rigFerry &lt;dir&gt;: rides the shuttle up, with a picture at each stage. It
    /// waits for one with time to walk to it, so up to 4 min by the clock. Quits 0
    /// when it stood on the station's deck.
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
        EntityView ship = null;
        Vector3 Part(float x, float y, float z) => ship.Root.GlobalTransform * new Vector3(x, y, z);
        bool Here() => (ship = _views.All.FirstOrDefault(v => v.PublicKind == "ferry" && v.Model != null)) != null;
        bool Standing() => Here() && _ferry.State == FerryNote.Boarding && ship.Speed < .1f;
        async System.Threading.Tasks.Task Look(Vector3 at) { _fps.FaceToward(Eye, at); await Until(() => false, .1); }
        void Quit(string fail) { GD.Print(fail == null ? "ferry: PASS" : $"ferry: FAIL {fail}"); GetTree().Quit(fail == null ? 0 : 1); }

        if (!await Until(() => _worldBuilt && _gotSnapshot, 60)) { Quit("no world"); return; }
        double r = _terrain.Datum;
        Vector3 Ground(double x, double z) => Frame.Draw(new Vec3(x, System.Math.Sqrt(r * r - x * x - z * z), z).Normalized() * r);
        foreach (var (x, z) in new[] { (0, 8), (0, 24), (8, 30) })
        {
            await ApproachTo(Ground(x, z), 2.5f);
            GD.Print($"ferry: walked to {Viewer.Pos.X:0.0}, {Viewer.Pos.Z:0.0}");
        }
        await Look(Ground(17, 44) + Vector3.Up * 6);
        await Shot("01-waiting");
        if (!await Until(() => _ferry.State == FerryNote.Away && _ferry.Left(ServerNow) < 7, 240)) { Quit("it does not come"); return; }
        await Look(Ground(17, 44) + Vector3.Up * 14);
        await Shot("02-coming");
        if (!await Until(Standing, 30)) { Quit("it does not land"); return; }
        await Look(Part(0, 2.5f, 0));
        await Shot("03-landed", 3);
        await ApproachTo(Part(0, 1.6f, -16), 2f);
        await Look(Part(0, 2.4f, 0));
        await Shot("04-ramp");
        await ApproachTo(Part(0, 3f, -4.5f), 1f);
        await Look(Part(0, 2.4f, 5));
        await Shot("05-cabin");
        await Look(Part(1.45f, 2.1f, -3.4f));
        await Shot("06-seat");
        if (_interact.Target == ship.Id) EnterVehicle(ship);
        if (!await Until(() => _seat > 2, 3)) { Quit("no seat"); return; }
        await Look(Part(-1.5f, 2.6f, -1));
        await Shot("07-seated", 1);
        await Look(Part(0, 2.7f, 6));
        await Shot("08-ahead");
        await Until(() => _ferry.State == FerryNote.Away, 70);
        await Shot("09-off", 6);
        await Shot("10-climb", 10);
        if (!await Until(() => _here?.Space == true, 40)) { Quit("not in space"); return; }
        if (!await Until(Here, 5) || _seat < 3) { Quit("lost the seat"); return; }
        await Look(Part(0, 2.7f, 6));
        await Shot("11-space", 1);
        await Until(() => _ferry.Left(ServerNow) < 9, 60);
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
        Quit(OnDeck ? null : "not on the deck");
    }
}

public sealed partial class EntityViews
{
    /// <summary>Somebody who belongs to a vehicle and is on no wire: sits in `seat` for good.</summary>
    internal void Crew(EntityView vehicle, VehicleDef.SeatDef seat, string body, string role)
    {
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
        });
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
    private Sfx _sfx;
    private Node _hum;
    private float _ramp = -1, _gear = -1, _power;
    private bool _wasOpen, _wasFlying, _seen;

    internal static ShuttleBody Of(EntityView v, EntityViews views, Sfx sfx)
    {
        if (v.Root.GetNodeOrNull<ShuttleBody>(Id) is ShuttleBody old) return old;
        var body = new ShuttleBody { Name = Id, _sfx = sfx };
        v.Root.AddChild(body);
        body.Dress(v, views);
        return body;
    }

    private void Dress(EntityView v, EntityViews views)
    {
        _clips = AssetRegistry.Descendants<AnimationPlayer>(v.Model).FirstOrDefault();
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
        // The cabin's own light is baked; these only light who is in it.
        foreach (var at in new Vector3[] { new(0, 3.5f, -5.4f), new(0, 3.5f, -1.4f), new(0, 3.6f, 4.3f) })
        {
            var lamp = new OmniLight3D { Position = at, OmniRange = 4.6f, LightColor = new Color("ffcf94"), LightEnergy = .35f, ShadowEnabled = false,
                DistanceFadeEnabled = true, DistanceFadeBegin = 60, DistanceFadeLength = 30 };
            AddChild(lamp);
        }
        if (views.Defs.Vehicle(v.Label) is not { Crew: >= 2 } def) return;
        views.Crew(v, def.Seats[0], "char.player", "npc.haven.pilot");
        views.Crew(v, def.Seats[1], "char.player.f", "npc.haven.copilot");
    }

    internal void Tend(float dt, FerryNote note, double now, float height, bool aboard)
    {
        bool open = note.Open(now), flying = height > .5f;
        double left = note.Left(now);
        for (int i = 0; i < _cases.Count; i++) _cases[i].Visible = i < note.Cases;
        // 0 down, 1 shut or up. Both take their time, but not on the first look.
        float ramp = open && !flying ? 0 : 1, gear = height > 14 ? 1 : 0;
        ramp = _seen ? Mathf.MoveToward(_ramp, ramp, dt / 2.6f) : ramp;
        gear = _seen ? Mathf.MoveToward(_gear, gear, dt / 2.2f) : gear;
        if (ramp != _ramp || gear != _gear) Pose(_ramp = ramp, _gear = gear);

        bool spool = note.State == FerryNote.Boarding && left < 14;
        float want = flying ? 1f : spool ? .45f : 0f;
        _power = _seen ? Mathf.MoveToward(_power, want, dt * .35f) : want;
        foreach (ShaderMaterial f in _flames) f.SetShaderParameter("light", _power);
        foreach (OmniLight3D l in _lamps) l.LightEnergy = _power * 2.2f;

        if (_power > 0 && !IsInstanceValid(_hum)) _hum = _sfx.Loop("shuttle.engine", this, new Vector3(0, 3, -4), 2f);
        if (_power <= 0 && _hum != null) { Sfx.Stop(_hum, 1.5f); _hum = null; }
        if (_seen && open != _wasOpen) _sfx.PlayAt("shuttle.hatch", ToGlobal(new Vector3(0, 1.5f, -7.6f)), aboard ? -4 : 0);
        if (_seen && flying != _wasFlying) _sfx.PlayAt(flying ? "shuttle.launch" : "shuttle.land", GlobalPosition, aboard ? -6 : 0);
        (_wasOpen, _wasFlying, _seen) = (open, flying, true);
    }

    /// <summary>Two clips of one player, each held where it is.</summary>
    private void Pose(float ramp, float gear)
    {
        if (_clips == null) return;
        foreach (var (clip, at) in new[] { ("ramp", ramp), ("gear", gear) })
        {
            if (!_clips.HasAnimation(clip)) continue;
            _clips.Play(clip);
            _clips.Seek(at * _clips.GetAnimation(clip).Length, true);
            _clips.Stop(true);
        }
    }
}
