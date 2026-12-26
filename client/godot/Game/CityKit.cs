// The buildings of the capitals, the outposts and the stations (docs/WORLDS.md),
// drawn many at a time: a city has some four hundred pieces of a dozen models.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

/// <summary>What the places beside Haven are called. Defaults, open to review (docs/ROADMAP.md).</summary>
internal static class PlaceNames
{
    internal static (string Name, string About) Of(string world, string zone) => (world, zone) switch
    {
        ("tidemark", _) => ("Lantern Reach", "Capital of the Breakwater Compact"),
        ("cinderbank", _) => ("Hearthfall", "Capital of the Kiln League"),
        ("ilex", _) => ("Ringwood", "Capital of the Canopy Assembly"),
        (_, "watch") => ("Breakwater Landing", "The Compact's landing in Haven Lock, under Breakwater Watch"),
        (_, "crossing") => ("Kiln Landing", "The League's landing in Red Trestle, under Kiln Crossing"),
        (_, "vigil") => ("Canopy Landing", "The Assembly's landing in Rainwell, under Canopy Vigil"),
        _ => (zone, ""),
    };

    /// <summary>The shuttle line that a zone's port is on (server/data/haven/system.json).</summary>
    internal static string Line(string world, string zone) => zone switch
    {
        "watch" => "conflict.compact", "crossing" => "conflict.league", "vigil" => "conflict.assembly", _ => world,
    };

    /// <summary>The line that a station is the far end of; null for Haven's.</summary>
    internal static string LineOf(StationDef station) =>
        string.IsNullOrEmpty(station.Faction) ? null : station.Id.EndsWith(".station") ? station.Id[..^".station".Length] : station.Id;

    internal static string Kit(string faction) => faction switch { "compact" => "tidemark", "league" => "cinderbank", "assembly" => "ilex", _ => "" };
}

internal sealed class CityKit
{
    private const string Paint = """
        shader_type spatial;
        uniform sampler2D swatch : repeat_enable, filter_linear_mipmap_anisotropic;
        uniform vec4 paint : source_color;
        uniform float metal;
        uniform float rough;
        uniform float mark = 1.;
        varying vec3 at;
        varying vec3 side;
        void vertex() { at = VERTEX; side = NORMAL; }
        void fragment() {
            vec3 n = abs(side);
            vec2 p = n.y > max(n.x,n.z) ? at.xz : (n.x > n.z ? at.zy : at.xy);
            vec3 fine = texture(swatch,p*.42).rgb;
            float mottle = texture(swatch,p*.021).r*.55+texture(swatch,p*.0071).r*.45;
            float dust = texture(swatch,p*.09).r;
            float runs = texture(swatch,p*vec2(.16,.006)).r;
            float upright = 1.-smoothstep(.5,.8,n.y);
            // Plates of 3 by 2 m with a dark joint, on walls only.
            vec2 cell = abs(fract(p/vec2(3.,2.))-.5)*vec2(3.,2.);
            float joint = smoothstep(.0,.035,min(1.5-cell.x,1.-cell.y));
            float foot = 1.-smoothstep(.1,2.4,at.y);
            vec3 c = paint.rgb*(.86+.26*mottle+.1*(dust-.5)+.07*(fine.r-.5));
            c *= 1.-mark*upright*(.2*(1.-joint)+.24*smoothstep(.52,.8,runs*.7+dust*.3));
            c = mix(c,c*vec3(.6,.55,.5),mark*foot*upright*(.35+.5*dust));
            c = mix(c,vec3(.45,.42,.38),mark*.4*smoothstep(.55,.95,fine.g));
            c *= 1.-.26*smoothstep(.5,.8,side.y); // the sun is low: paving and roofs face the bright sky
            ALBEDO = c;
            METALLIC = metal;
            ROUGHNESS = clamp(rough+.22*(mottle-.5)+.12*(dust-.5),.62,.95);
            SPECULAR = .1;
        }
        """;

    private const float Cell = 150;
    private readonly ImageTexture _swatch = Station.SurfaceMap();
    private readonly Shader _shader = Look.Shader(Paint);
    private readonly Dictionary<string, Material> _paints = new();

    internal static bool Has(string asset) =>
        asset.StartsWith("struct.tidemark.") || asset.StartsWith("struct.cinderbank.") || asset.StartsWith("struct.ilex.");

    private static string Piece(string asset) => asset[(asset.LastIndexOf('.') + 1)..];
    internal static bool Flat(string asset) => Piece(asset) is "street" or "paving" or "pad";
    internal static bool Small(string asset) => Piece(asset) is "lamp" or "planter" or "bell" or "ladle";

    private Material Finish(string kit, BaseMaterial3D from)
    {
        if (from.EmissionEnabled || from.Transparency != BaseMaterial3D.TransparencyEnum.Disabled) return from;
        string key = $"{kit}/{from.ResourceName}/{from.AlbedoColor}";
        if (_paints.TryGetValue(key, out Material done)) return done;
        var paint = new ShaderMaterial { Shader = _shader };
        paint.SetShaderParameter("swatch", _swatch);
        paint.SetShaderParameter("paint", Look.Value(from.AlbedoColor));
        paint.SetShaderParameter("metal", from.Metallic);
        paint.SetShaderParameter("rough", from.Roughness);
        paint.SetShaderParameter("mark", from.ResourceName.Contains("lass") ? .15f : 1f);
        return _paints[key] = paint;
    }

    /// <summary>Every model once in each square of the map, as often as it stands there.</summary>
    internal IEnumerable<int> Build(Node3D root, IEnumerable<Prop> props, AssetRegistry assets, bool preload)
    {
        var stands = props.GroupBy(p => (p.Asset, Mathf.FloorToInt(p.PosX / Cell), Mathf.FloorToInt(p.PosY / Cell), Mathf.FloorToInt(p.PosZ / Cell)))
            .GroupBy(g => g.Key.Asset);
        foreach (var model in stands)
        {
            if (preload)
                foreach (bool _ in assets.PrepareModel(model.Key)) yield return -1;
            var parts = new List<(Mesh Mesh, Transform3D At)>();
            var stage = new Node3D();
            assets.Attach(model.Key, stage, holder =>
            {
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(holder))
                {
                    Transform3D at = mi.Transform;
                    for (Node n = mi.GetParent(); n is Node3D up && n != stage; n = n.GetParent()) at = up.Transform * at;
                    var mesh = (ArrayMesh)mi.Mesh.Duplicate();
                    for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                        if (mi.GetActiveMaterial(i) is BaseMaterial3D mat) mesh.SurfaceSetMaterial(i, Finish(model.Key.Split('.')[1], mat));
                    parts.Add((mesh, at));
                }
            });
            stage.Free();
            foreach (var cell in model)
            {
                Transform3D[] spots = cell.Select(p => new Transform3D(
                    Frame.BasisOf(new Quat(p.QuatX, p.QuatY, p.QuatZ, p.QuatW)).Scaled(Vector3.One * (p.Scale <= 0 ? 1 : p.Scale)),
                    Frame.ToGodot(new Vec3(p.PosX, p.PosY, p.PosZ)))).ToArray();
                Vector3 middle = spots.Aggregate(Vector3.Zero, (a, t) => a + t.Origin) / spots.Length;
                foreach (var (mesh, at) in parts)
                {
                    var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = spots.Length };
                    for (int i = 0; i < spots.Length; i++)
                    {
                        Transform3D t = spots[i] * at;
                        t.Origin -= middle;
                        many.SetInstanceTransform(i, t);
                    }
                    root.AddChild(new MultiMeshInstance3D
                    {
                        Name = model.Key.Replace('.', '_'), Multimesh = many, Position = middle,
                        VisibilityRangeEnd = Small(model.Key) ? 420 : 0,
                        CastShadow = Flat(model.Key) ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
                    });
                }
            }
            yield return 60;
        }
    }

    /// <summary>The names over the square and the landing field, and when the shuttle comes.</summary>
    internal static void Signs(Node3D planet, TerrainField ground, Defs defs, PlaceDef place)
    {
        foreach (SecurityDef site in defs.Security)
        {
            if (site.Dir is not { Length: 3 }) continue;
            var dir = new Vec3(site.Dir[0], site.Dir[1], site.Dir[2]).Normalized();
            Deck.Tangent(dir, out Vec3 east, out Vec3 up, out Vec3 north);
            string line = PlaceNames.Line(place.Id, site.Zone), name = PlaceNames.Of(place.Id, site.Zone).Name.ToUpperInvariant();
            StationDef station = place.Stations.FirstOrDefault(s => PlaceNames.LineOf(s) == line);
            string color = station?.Faction switch { "compact" => "2458b8", "league" => "bc442b", _ => "17664f" };

            // A panel on two posts, its front to the north; turned by yaw. The board on it counts down.
            void Panel(double x, double z, float yaw, float wide, float high, string title, float size, string sub, bool board)
            {
                Vec3 at = (up * ground.Datum + east * x + north * z).Normalized();
                Deck.Tangent(at, out Vec3 e, out Vec3 u, out Vec3 n);
                var node = new Node3D { Name = "sign", Transform = new Transform3D(
                    new Basis(Frame.ToGodot(e), Frame.ToGodot(u), Frame.ToGodot(n)) * new Basis(Vector3.Up, Mathf.DegToRad(yaw)), Frame.ToGodot(at * ground.SampleRadius(at))) };
                planet.AddChild(node);
                void Bar(Vector3 pos, Vector3 extent, string tint, bool lit = false)
                {
                    var m = new StandardMaterial3D { AlbedoColor = new Color(tint), Roughness = .6f, Metallic = .25f };
                    if (lit) { m.EmissionEnabled = true; m.Emission = m.AlbedoColor; m.EmissionEnergyMultiplier = .7f; }
                    node.AddChild(new MeshInstance3D { Mesh = new Godot.BoxMesh { Size = extent }, Position = pos, MaterialOverride = m, VisibilityRangeEnd = 300 });
                }
                float tall = board ? 2.1f : 1.7f;
                foreach (int s in new[] { -1, 1 }) Bar(new(s * (wide / 2 - .3f), (high + tall / 2) / 2, 0), new(.3f, high + tall / 2, .34f), "39444e");
                Bar(new(0, high, 0), new(wide, tall, .3f), "14232d");
                Bar(new(0, high + tall / 2 + .1f, 0), new(wide + .3f, .2f, .46f), color);
                Bar(new(0, high - tall / 2 - .05f, 0), new(wide + .1f, .1f, .4f), "ffa637", true);
                foreach (int face in new[] { 1, -1 })
                {
                    void Type(string text, float y, float height, string tint, bool counts = false)
                    {
                        var label = new Label3D { Text = text, Position = new(0, high + y, .17f * face), RotationDegrees = new(0, face > 0 ? 0 : 180, 0),
                            FontSize = 96, PixelSize = height / 96, OutlineSize = 0, Modulate = new Color(tint), VisibilityRangeEnd = 260 };
                        node.AddChild(label);
                        if (!counts) return;
                        label.AddToGroup(Boot.FerryBoards);
                        label.SetMeta(Boot.FerryLine, line);
                        label.SetMeta(Boot.FerryEnd, 0);
                    }
                    Type(title, board ? .55f : .28f, size, "f5eed6");
                    Type(sub, board ? -.05f : -.45f, size * .52f, "ffc36c");
                    if (board) Type("NO SERVICE", -.62f, .56f, "ffc36c", true);
                }
            }
            Panel(0, -18.4, 0, site.Zone == "capital" ? 17 : 15, 8.7f, name, 1.05f, PlaceNames.Of(place.Id, site.Zone).About.ToUpperInvariant(), false);
            Panel(-34, 44.5, 180, 8.6f, 5.3f, "SHUTTLE", .72f, $"{station?.Name.ToUpperInvariant()}   •   FREE", true);
        }
    }
}
