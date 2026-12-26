// The lift that brings a ship or a rover up out of a port's floor, or puts it away (#518,
// docs/HANGARS.md). Boot.Hangar.cs puts one in each pad and moves it.
//
// Everything that moves is a function of the seconds since it began, so all who look on see the
// same, and whoever comes in the middle sees the middle. The floor over the shaft is cut only
// while it is open (FloorCut): what lies there gets a copy of its shader with holes, and its own
// back after.

using System;
using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game;

/// <summary>How the lift stands. Leaf: 0 shut, 1 out of the way. Plate: 0 down, 1 level with the floor. Rail: 0 in the ground, 1 up.</summary>
internal readonly record struct LiftPose(float Leaf, float Plate, float Rail, bool Warn, bool Ready)
{
    public const double Length = 8, Travels = 1.5, Arrives = 6.5;

    /// <summary>`t` seconds after it began to bring a vehicle out, or to put one away: the same way backwards.</summary>
    public static LiftPose At(double t, bool outwards)
    {
        double u = Math.Clamp(outwards ? t : Length - t, 0, Length);
        return new(Ease(u, .4, 2.4), Ease(u, Travels, Arrives), Ease(u, .2, 1) - Ease(u, 7, 7.8),
            t > 0 && t < Length && !(outwards && t >= Arrives), outwards && t >= Arrives);
    }

    public const double Shuts = 1.8;
    /// <summary>What drove off left the plate up: it sinks a little and the leaves come over it. Nobody else sees when, so it is by our own clock.</summary>
    public static LiftPose Shut(double t) => t >= Shuts ? default : new(1 - Ease(t, .4, 1.7), 1 - .095f * Ease(t, 0, .4), 0, false, false);

    private static float Ease(double t, double from, double to) => (float)Mathf.SmoothStep(from, to, t);
}

internal sealed class HangarLift
{
    public const string Asset = "struct.lift.v1";
    // As in art/tools/bpy/lift.py.
    internal const float HalfX = 4.2f, HalfZ = 4.7f, Deep = 5.5f, Way = 5;
    private const float Sink = .22f, Slide = 4.45f;

    /// <summary>Its middle on the floor, +Z where the ship's nose points.</summary>
    public readonly Node3D Root;
    private readonly Node3D _left, _right, _plate, _rail, _caps, _warn, _ready;
    private readonly List<Light3D> _shaft = new(), _beacons = new();
    private readonly Sfx _sfx;
    private double _last;
    private Node _motor;

    /// <summary>There is a hole in the floor. As it was shown last.</summary>
    public bool Open { get; private set; }
    /// <summary>How far under the floor the plate is, m.</summary>
    public float Down { get; private set; } = Way;
    /// <summary>What is on the plate is to be seen: the hatch is not shut over it.</summary>
    public bool Seen { get; private set; }

    public HangarLift(AssetRegistry assets, HavenPort paint, Node3D parent, Transform3D at, Sfx sfx)
    {
        _sfx = sfx;
        parent.AddChild(Root = new Node3D { Name = "lift", Transform = at });
        Node3D model = null;
        assets.Attach(Asset, Root, node => model = node);
        if (model == null) return;
        paint.Finish(model, false);
        foreach (var mesh in AssetRegistry.Descendants<MeshInstance3D>(model)) mesh.VisibilityRangeEnd = 300;
        Node3D Part(string name) => AssetRegistry.FindNode(model, name);
        (_left, _right, _plate, _rail) = (Part("leaf.l"), Part("leaf.r"), Part("plate"), Part("rail"));
        (_caps, _warn, _ready) = (Part("rail.warn"), Part("lamp.warn"), Part("lamp.ready"));
        foreach (float y in new[] { -1.9f, -4.1f })
            Lamp(_shaft, new(0, y, 0), "ffdfae", y < -3 ? 1.5f : 1.1f, 7.5f);
        foreach (int s in new[] { -1, 1 })
            Lamp(_beacons, new(s * (HalfX + .1f), 1.15f, s * (HalfZ + .1f)), "ff8a1a", 1.6f, 6);
        Show(default, 0);
    }

    private void Lamp(List<Light3D> to, Vector3 at, string color, float energy, float reach)
    {
        var lamp = new OmniLight3D { Position = at, LightColor = new Color(color), LightEnergy = energy, OmniRange = reach, ShadowEnabled = false, Visible = false };
        Root.AddChild(lamp);
        to.Add(lamp);
    }

    /// <summary>Moves, `t` seconds after it began.</summary>
    public void Show(double t, bool outwards)
    {
        Show(LiftPose.At(t, outwards), t);
        Sound(t, outwards);
    }

    /// <summary>Stands so. A model without a part is drawn as it is.</summary>
    public void Show(LiftPose p, double t)
    {
        float slide = Mathf.SmoothStep(.18f, 1, p.Leaf) * Slide, sink = Mathf.Min(1, p.Leaf / .18f) * Sink;
        if (_left != null) _left.Position = new(slide, -sink, 0);
        if (_right != null) _right.Position = new(-slide, -sink, 0);
        Down = (1 - p.Plate) * Way;
        Seen = p.Leaf > 0;
        Open = Seen && p.Plate < 1;
        if (_plate != null) (_plate.Position, _plate.Visible) = (new(0, -Down, 0), Seen);
        if (_rail != null) (_rail.Position, _rail.Visible) = (new(0, (p.Rail - 1) * 1.06f, 0), p.Rail > 0);
        bool blink = p.Warn && t % .8 < .5;
        if (_caps != null) (_caps.Position, _caps.Visible) = (new(0, (p.Rail - 1) * 1.06f, 0), blink);
        if (_warn != null) _warn.Visible = blink;
        if (_ready != null) _ready.Visible = p.Ready;
        foreach (Light3D lamp in _shaft) lamp.Visible = Open;
        foreach (Light3D lamp in _beacons) lamp.Visible = blink;
    }

    // ---- sound ----------------------------------------------------------------

    private void Sound(double t, bool outwards)
    {
        double from = _last;
        _last = t;
        if (_sfx == null || t <= from || t - from > .5) return; // set, not played
        bool Passed(double at) => from < at && t >= at;
        Vector3 here = Root.GlobalPosition + Root.GlobalBasis.Y;
        if (from <= 0 || Passed(1.3)) _sfx.PlayAt(here, _horn, -9, 70);
        if (Passed(outwards ? .4 : 5.7)) _sfx.PlayAt("shuttle.hatch", here);
        if (Passed(LiftPose.Travels)) _motor = _sfx.Motor("motor.lumen_heavy", Root, Vector3.Zero);
        double speed = Math.Sin(Math.PI * Math.Clamp((t - LiftPose.Travels) / (LiftPose.Arrives - LiftPose.Travels), 0, 1));
        Sfx.Turn(_motor, .3 + .7 * speed, .55 + .35 * speed, t - from);
        if (!Passed(LiftPose.Arrives)) return;
        Sfx.Stop(_motor, .3f);
        _motor = null;
        _sfx.PlayAt("shuttle.land", here, -6);
    }

    private static readonly AudioStreamWav _horn = Horn();

    /// <summary>A short, low blast, as a lorry's reversing out.</summary>
    internal static AudioStreamWav Horn()
    {
        var x = new float[(int)(Sfx.Rate * .55)];
        for (int i = 0; i < x.Length; i++)
        {
            double s = (double)i / Sfx.Rate, tone = 0;
            foreach (double hz in new[] { 220.0, 277.2 })
                for (int k = 1; k <= 7; k += 2) tone += Math.Sin(2 * Math.PI * k * hz * s) / k;
            x[i] = (float)(tone * Math.Min(1, Math.Min(s / .02, (x.Length - i) / (.09 * Sfx.Rate))));
        }
        return Sfx.Wav(x);
    }

    // ---- the check ------------------------------------------------------------

    /// <summary>-selftest: how it begins and ends, that nothing goes back or runs into the hatch, and that the model has its parts.</summary>
    internal static void SelfCheck(Action<string, bool> check)
    {
        LiftPose a = LiftPose.At(0, true), z = LiftPose.At(LiftPose.Length, true);
        check("lift: out, from shut and down to open and up, the rails in the ground at both ends",
            a is { Leaf: 0, Plate: 0, Rail: 0, Warn: false } && z is { Leaf: 1, Plate: 1, Rail: 0, Warn: false, Ready: true });
        bool onward = true, clear = true, back = true, railed = true;
        for (double t = 0; t < LiftPose.Length; t += .02)
        {
            LiftPose p = LiftPose.At(t, true), next = LiftPose.At(t + .02, true), away = LiftPose.At(LiftPose.Length - t, false);
            onward &= next.Leaf >= p.Leaf && next.Plate >= p.Plate;
            clear &= p.Leaf >= 1 || (p.Plate - 1) * Way + 3.1f < -.5f; // the highest ship is 3 m
            railed &= p.Rail >= 1 || !(p.Leaf > .4f && p.Plate < .99f);
            back &= Mathf.IsEqualApprox(away.Leaf, p.Leaf, 1e-4f) && Mathf.IsEqualApprox(away.Plate, p.Plate, 1e-4f) && Mathf.IsEqualApprox(away.Rail, p.Rail, 1e-4f);
        }
        check("lift: hatch and platform never turn back", onward);
        check("lift: the hatch is out of the way before a ship reaches it", clear);
        check("lift: the rails are up while there is a hole", railed);
        check("lift: putting away is the same backwards", back);
        LiftPose left = LiftPose.Shut(0), over = LiftPose.Shut(LiftPose.Shuts);
        bool under = true;
        for (double t = 0; t < LiftPose.Shuts; t += .02) // the leaves are .16 thick, and slide while they are sunk
            under &= LiftPose.Shut(t) is var p && (p.Leaf >= 1 || (1 - p.Plate) * Way > Sink + .16f);
        check("lift: an empty plate is covered from level to shut, and the leaves pass over it", left is { Leaf: 1, Plate: 1 } && over is { Leaf: 0, Plate: 0 } && under);
        check("lift: the holes go into a shader once", FloorCut.WithHoles(FloorCut.Plain).Split("discard").Length == 1 + FloorCut.Most && FloorCut.WithHoles("shader_type sky;") == "shader_type sky;");
        // A second port looks at the same floor while the first has a lift open.
        var floor = new MeshInstance3D { Mesh = new Godot.BoxMesh { Size = new(40, .1f, 40), Material = new StandardMaterial3D() } };
        ((SceneTree)Engine.GetMainLoop()).Root.AddChild(floor);
        var shared = new FloorCut();
        var far = new Transform3D(Basis.Identity, new(14, 0, 0));
        foreach (int _ in shared.Find(floor, new[] { Transform3D.Identity }, floor)) { }
        shared.Open(new() { Transform3D.Identity }, default);
        foreach (int _ in shared.Find(floor, new[] { far }, floor)) { }
        shared.Open(new() { Transform3D.Identity, far }, default);
        check("lift: two ports share the holes in one floor", shared is { Surfaces: 1, Materials: 1 }
            && floor.GetActiveMaterial(0) is ShaderMaterial cut && cut.GetShaderParameter("lifts").AsInt32() == 2 && cut.Shader.Code.Split("uniform int lifts").Length == 2);
        floor.Free();
        var stage = new Node3D();
        Node3D model = null;
        new AssetRegistry(null).Attach(Asset, stage, m => model = m);
        string missing = "";
        foreach (string part in new[] { "frame", "leaf.l", "leaf.r", "plate", "rail", "rail.warn", "lamp.warn", "lamp.ready" })
            if (model == null || AssetRegistry.FindNode(model, part) == null) missing += " " + part;
        check("lift: the model has its parts" + (missing == "" ? "" : ", not" + missing), missing == "");
        stage.Free();
    }
}
