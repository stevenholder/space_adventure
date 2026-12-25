// The lift that brings a ship or a rover up out of a port's floor, or puts it away (#518,
// docs/HANGARS.md). A PROTOTYPE: only the rig puts one up (Boot.Lift.cs).
//
// Everything that moves is a function of the seconds since it began, so all who look on see the
// same, and whoever comes in the middle sees the middle. The floor over the shaft is cut only
// while it is open: what lies there gets a copy of its shader with a hole, and its own back after.

using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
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

    private static float Ease(double t, double from, double to) => (float)Mathf.SmoothStep(from, to, t);
}

internal sealed class HangarLift
{
    public const string Asset = "struct.lift.v1";
    // As in art/tools/bpy/lift.py.
    private const float HalfX = 4.2f, HalfZ = 4.7f, Deep = 5.5f, Way = 5, Sink = .22f, Slide = 4.45f;

    /// <summary>Its middle on the floor, +Z where the ship's nose points.</summary>
    public readonly Node3D Root;
    /// <summary>What stands on the platform hangs here, its feet at zero.</summary>
    public readonly Node3D Load = new() { Name = "load" };
    private readonly Node3D _left, _right, _plate, _rail, _caps, _warn, _ready;
    private readonly List<Light3D> _shaft = new(), _beacons = new();
    private readonly List<(GeometryInstance3D Node, int Surface, Material Own, Material Hole)> _floor = new();
    private readonly Sfx _sfx;
    private bool _cut;
    private double _last;
    private Node _motor;

    /// <summary>`floors`: what the hole goes through, with everything under it.</summary>
    public HangarLift(AssetRegistry assets, Node3D parent, Transform3D at, IEnumerable<Node> floors, Sfx sfx)
    {
        _sfx = sfx;
        parent.AddChild(Root = new Node3D { Name = "lift" });
        Root.GlobalTransform = at;
        Node3D model = null;
        assets.Attach(Asset, Root, node => model = node);
        Root.AddChild(Load);
        if (model == null) return;
        new HavenPort().Finish(model, false);
        Node3D Part(string name) => AssetRegistry.FindNode(model, name);
        (_left, _right, _plate, _rail) = (Part("leaf.l"), Part("leaf.r"), Part("plate"), Part("rail"));
        (_caps, _warn, _ready) = (Part("rail.warn"), Part("lamp.warn"), Part("lamp.ready"));
        foreach (float y in new[] { -1.9f, -4.1f })
            Lamp(_shaft, new(0, y, 0), "ffdfae", y < -3 ? 1.5f : 1.1f, 7.5f);
        foreach (int s in new[] { -1, 1 })
            Lamp(_beacons, new(s * (HalfX + .1f), 1.15f, s * (HalfZ + .1f)), "ff8a1a", 1.6f, 6);
        foreach (Node floor in floors) Find(floor);
        Show(0, true);
    }

    private void Lamp(List<Light3D> to, Vector3 at, string color, float energy, float reach)
    {
        var lamp = new OmniLight3D { Position = at, LightColor = new Color(color), LightEnergy = energy, OmniRange = reach, ShadowEnabled = false, Visible = false };
        Root.AddChild(lamp);
        to.Add(lamp);
    }

    /// <summary>Stands as it does `t` seconds after it began. A model without a part is drawn as it is.</summary>
    public void Show(double t, bool outwards)
    {
        LiftPose p = LiftPose.At(t, outwards);
        float slide = Mathf.SmoothStep(.18f, 1, p.Leaf) * Slide, sink = Mathf.Min(1, p.Leaf / .18f) * Sink;
        if (_left != null) _left.Position = new(slide, -sink, 0);
        if (_right != null) _right.Position = new(-slide, -sink, 0);
        if (_plate != null) _plate.Position = new(0, (p.Plate - 1) * Way, 0);
        Load.Position = new(0, (p.Plate - 1) * Way + .04f, 0);
        if (_rail != null) _rail.Position = new(0, (p.Rail - 1) * 1.06f, 0);
        bool blink = p.Warn && t % .8 < .5;
        if (_caps != null) (_caps.Position, _caps.Visible) = (new(0, (p.Rail - 1) * 1.06f, 0), blink);
        if (_warn != null) _warn.Visible = blink;
        if (_ready != null) _ready.Visible = p.Ready;
        bool open = p.Leaf > 0 && p.Plate < 1;
        foreach (Light3D lamp in _shaft) lamp.Visible = open;
        foreach (Light3D lamp in _beacons) lamp.Visible = blink;
        if (open != _cut) Cut(open);
        Sound(t, outwards);
    }

    // ---- the hole -------------------------------------------------------------

    private void Cut(bool open)
    {
        _cut = open;
        foreach (var (node, surface, own, hole) in _floor)
        {
            if (!GodotObject.IsInstanceValid(node)) continue;
            if (surface < 0) node.MaterialOverride = open ? hole : own;
            else ((MeshInstance3D)node).SetSurfaceOverrideMaterial(surface, open ? hole : own);
        }
    }

    /// <summary>Every surface under `node` that reaches into the shaft, with the material it wears there and one with a hole.</summary>
    private void Find(Node node)
    {
        foreach (GeometryInstance3D part in AssetRegistry.Descendants<GeometryInstance3D>(node))
        {
            if (part is Label3D || Root.IsAncestorOf(part)) continue;
            // Paving is bent onto the planet as it is drawn, up to a metre from where the file has it.
            Aabb reach = (Root.GlobalTransform.AffineInverse() * part.GlobalTransform * part.GetAabb()).Grow(1);
            if (!reach.Intersects(new Aabb(new(-HalfX, -Deep, -HalfZ), new(2 * HalfX, Deep, 2 * HalfZ)))) continue;
            if (part.MaterialOverride is { } all) _floor.Add((part, -1, all, Holed(all)));
            else if (part is MeshInstance3D { Mesh: { } mesh } solid)
                for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                    if (solid.GetActiveMaterial(i) is { } own) _floor.Add((solid, i, own, Holed(own)));
        }
    }

    private readonly Dictionary<Material, Material> _holed = new();
    private readonly Dictionary<Shader, Shader> _shaders = new();

    /// <summary>The same material with nothing drawn inside the opening.</summary>
    private Material Holed(Material own)
    {
        if (_holed.TryGetValue(own, out Material done)) return done;
        ShaderMaterial hole;
        if (own is ShaderMaterial drawn && drawn.Shader != null)
        {
            hole = new ShaderMaterial { RenderPriority = drawn.RenderPriority };
            if (!_shaders.TryGetValue(drawn.Shader, out Shader cut))
                _shaders[drawn.Shader] = cut = new Shader { Code = WithHole(drawn.Shader.Code) };
            hole.Shader = cut;
            foreach (Godot.Collections.Dictionary uniform in drawn.Shader.GetShaderUniformList())
            {
                var name = uniform["name"].AsStringName();
                if (drawn.GetShaderParameter(name) is { VariantType: not Variant.Type.Nil } value) hole.SetShaderParameter(name, value);
            }
        }
        else if (own is BaseMaterial3D plain)
        {
            hole = new ShaderMaterial { Shader = new Shader { Code = WithHole(Plain) } };
            hole.SetShaderParameter("albedo", plain.AlbedoColor);
            hole.SetShaderParameter("tex", plain.AlbedoTexture);
            hole.SetShaderParameter("metal", plain.Metallic);
            hole.SetShaderParameter("rough", plain.Roughness);
            hole.SetShaderParameter("glow", plain.EmissionEnabled ? plain.Emission * plain.EmissionEnergyMultiplier : Colors.Black);
        }
        else return _holed[own] = own;
        hole.SetShaderParameter("lift_inv", new Projection(Root.GlobalTransform.AffineInverse()));
        return _holed[own] = hole;
    }

    private const string Plain = """
        shader_type spatial;
        uniform vec4 albedo : source_color;
        uniform sampler2D tex : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform vec4 glow : source_color;
        uniform float metal;
        uniform float rough;
        void fragment() {
            ALBEDO = albedo.rgb * texture(tex, UV).rgb;
            METALLIC = metal;
            ROUGHNESS = rough;
            EMISSION = glow.rgb;
        }
        """;

    internal static string WithHole(string code)
    {
        Match body = Regex.Match(code, @"void\s+fragment\s*\(\s*\)\s*\{");
        if (!body.Success) return code;
        code = code.Insert(body.Index + body.Length, FormattableString.Invariant($$"""

                    vec3 lift_at = (lift_inv * INV_VIEW_MATRIX * vec4(VERTEX, 1.)).xyz;
                    if (abs(lift_at.x) < {{HalfX}} && abs(lift_at.z) < {{HalfZ}} && lift_at.y < .2 && lift_at.y > -{{Deep + .3f}}) discard;

            """));
        return code.Insert(body.Index, "uniform mat4 lift_inv;\n");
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
        check("lift: the hole goes into a shader once", WithHole(Plain).Split("discard").Length == 2 && WithHole("shader_type sky;") == "shader_type sky;");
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
