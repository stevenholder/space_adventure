// The holes that the lifts need in what lies over their shafts (HangarLift.cs), one for all the
// ports on the same ground: they share its surfaces and materials. While none is open nothing is
// touched. While one is, every surface that reaches into a shaft wears a copy of its material
// whose shader leaves out what is inside the openings, all lifts in one.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using Godot;

namespace SpaceAdventure.Game;

internal sealed class FloorCut
{
    /// <summary>A port has no more pads than that, and no more holes are open at a time.</summary>
    internal const int Most = 4;
    private const float HalfX = HangarLift.HalfX, HalfZ = HangarLift.HalfZ, Deep = HangarLift.Deep;
    private static readonly StringName Count = "lifts";
    private static readonly StringName[] Inverse = Enumerable.Range(0, Most).Select(i => new StringName("lift_" + i)).ToArray();

    private readonly List<(GeometryInstance3D Node, int Surface, Material Own, ShaderMaterial Hole)> _floor = new();
    private readonly Dictionary<Material, ShaderMaterial> _holed = new();
    private readonly Dictionary<Shader, Shader> _shaders = new();
    private readonly HashSet<(GeometryInstance3D, int)> _known = new();
    private List<Transform3D> _open = new();
    private bool _worn;

    public int Surfaces => _floor.Count;
    public int Materials => _holed.Count;

    /// <summary>Finds what lies over the shafts, a few hundred things a step. `lifts`: what holds the lifts themselves, never cut.</summary>
    public IEnumerable<int> Find(Node floors, IReadOnlyList<Transform3D> pads, Node lifts)
    {
        var shaft = new Aabb(new(-HalfX, -Deep, -HalfZ), new(2 * HalfX, Deep, 2 * HalfZ));
        Transform3D[] home = pads.Select(p => p.AffineInverse()).ToArray();
        int seen = 0;
        foreach (GeometryInstance3D part in AssetRegistry.Descendants<GeometryInstance3D>(floors).ToArray())
        {
            if (++seen % 300 == 0) yield return 1;
            if (!GodotObject.IsInstanceValid(part) || part is Label3D || lifts.IsAncestorOf(part)) continue;
            // Paving is bent onto the planet as it is drawn, up to a metre from where the file has it.
            Transform3D at = part.GlobalTransform;
            // The water's sheets lie where their shader puts them and say so themselves.
            Aabb box = part.CustomAabb.Size != Vector3.Zero ? part.CustomAabb : part.GetAabb();
            if (!home.Any(h => (h * at * box).Grow(1).Intersects(shaft))) continue;
            if (part.MaterialOverride is { } all) Add(part, -1, all);
            else if (part is MeshInstance3D { Mesh: { } mesh } solid)
                for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                    if (solid.GetActiveMaterial(i) is { } own)
                    {
                        bool known = _holed.ContainsKey(own);
                        Add(solid, i, own);
                        if (!known) yield return 1; // a shader is compiled here
                    }
        }
    }

    private void Add(GeometryInstance3D node, int surface, Material own)
    {
        // Another port may have it already, and may have a lift open just now.
        if (!_known.Add((node, surface)) || Holed(own) is not { } hole) return;
        _floor.Add((node, surface, own, hole));
        if (!_worn) return;
        Pierce(hole);
        Put(node, surface, hole);
    }

    private static void Put(GeometryInstance3D node, int surface, Material worn)
    {
        if (surface < 0) node.MaterialOverride = worn;
        else ((MeshInstance3D)node).SetSurfaceOverrideMaterial(surface, worn);
    }

    private void Pierce(ShaderMaterial hole)
    {
        hole.SetShaderParameter(Count, _open.Count);
        for (int i = 0; i < _open.Count; i++) hole.SetShaderParameter(Inverse[i], new Projection(_open[i].AffineInverse()));
    }

    /// <summary>Wears the copies before any lift is open: looks the same, and has the graphics card ready.</summary>
    public void Warm(bool on) => Wear(on || _open.Count > 0);

    private void Wear(bool on)
    {
        if (on == _worn) return;
        _worn = on;
        if (on)
            foreach (var (own, hole) in _holed)
            {
                if (hole == null) continue;
                Pierce(hole);
                if (own is ShaderMaterial drawn) Copy(drawn, hole); // light and weather have moved on
            }
        foreach (var (node, surface, own, hole) in _floor)
            if (GodotObject.IsInstanceValid(node)) Put(node, surface, on ? hole : own);
    }

    /// <summary>Holes where these lifts stand, by how they lie in the world now; the ones nearest to the eye if there are too many.</summary>
    public void Open(List<Transform3D> lifts, Vector3 eye)
    {
        if (lifts.Count > Most) lifts = lifts.OrderBy(l => l.Origin.DistanceSquaredTo(eye)).Take(Most).ToList();
        if (lifts.SequenceEqual(_open)) return;
        _open = lifts;
        Wear(lifts.Count > 0);
        foreach (ShaderMaterial hole in _holed.Values) if (hole != null) Pierce(hole);
    }

    private static void Copy(ShaderMaterial from, ShaderMaterial to)
    {
        foreach (Godot.Collections.Dictionary uniform in from.Shader.GetShaderUniformList())
        {
            var name = uniform["name"].AsStringName();
            if (from.GetShaderParameter(name) is { VariantType: not Variant.Type.Nil } value) to.SetShaderParameter(name, value);
        }
    }

    /// <summary>The same material with nothing drawn inside the openings; null for a kind that cannot have them.</summary>
    private ShaderMaterial Holed(Material own)
    {
        if (_holed.TryGetValue(own, out ShaderMaterial done)) return done;
        ShaderMaterial hole = null;
        if (own is ShaderMaterial drawn && drawn.Shader != null)
        {
            hole = new ShaderMaterial { RenderPriority = drawn.RenderPriority };
            if (!_shaders.TryGetValue(drawn.Shader, out Shader cut))
                _shaders[drawn.Shader] = cut = new Shader { Code = WithHoles(drawn.Shader.Code) };
            hole.Shader = cut;
            Copy(drawn, hole);
        }
        else if (own is BaseMaterial3D plain)
        {
            hole = new ShaderMaterial { Shader = _plain ??= new Shader { Code = WithHoles(Plain) } };
            hole.SetShaderParameter("albedo", plain.AlbedoColor);
            hole.SetShaderParameter("tex", plain.AlbedoTexture);
            hole.SetShaderParameter("metal", plain.Metallic);
            hole.SetShaderParameter("rough", plain.Roughness);
            hole.SetShaderParameter("glow", plain.EmissionEnabled ? plain.Emission * plain.EmissionEnergyMultiplier : Colors.Black);
        }
        return _holed[own] = hole;
    }

    private Shader _plain;
    internal const string Plain = """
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

    internal static string WithHoles(string code)
    {
        Match body = Regex.Match(code, @"void\s+fragment\s*\(\s*\)\s*\{");
        if (!body.Success) return code;
        string test = "", uniforms = "uniform int lifts = 0;\n";
        for (int i = 0; i < Most; i++)
        {
            uniforms += $"uniform mat4 lift_{i};\n";
            test += FormattableString.Invariant($$"""

                        if (lifts > {{i}}) {
                            vec3 lift_at = (lift_{{i}} * INV_VIEW_MATRIX * vec4(VERTEX, 1.)).xyz;
                            if (abs(lift_at.x) < {{HalfX}} && abs(lift_at.z) < {{HalfZ}} && lift_at.y < .2 && lift_at.y > -{{Deep + .3f}}) discard;
                        }

                """);
        }
        return code.Insert(body.Index + body.Length, test).Insert(body.Index, uniforms);
    }
}
