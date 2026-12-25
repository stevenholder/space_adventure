using Godot;
using SpaceAdventure.Sim;
using System;
using System.Collections.Generic;
using System.IO;

namespace SpaceAdventure.Game;

// A trial stand of mature trees and medicinal plants on Haven (#369), behind
// `-grove` and the review.grove.* rows of a local -artDir (art/docs/grove-preview.md).
// Scenery only, like the rest of Haven's trees: the server does not know it, so
// nothing here collides, has an entity id or can be harvested. Where everything
// stands is a pure function of the terrain and the world seed. With a file
// missing the coast keeps its own trees.
internal sealed partial class HavenGrove : Node3D
{
    internal const int Woodland = 250;
    internal static readonly string[] Maps = { "bark", "normal", "leaves", "emerald", "golden" };
    // Arc metres from the port, +Z north. Dry rolling ground south-west of it, off every road.
    internal static readonly Vector2 Centre = new(-110, -205), Half = new(42, 54);
    // Where one level of detail has handed over to the next, in metres from the
    // eye. Over the band before it both are drawn, each with its share of the pixels.
    private static readonly float[] TreeSteps = { 6.6f, 12.94f }, TreeBands = { .8f, 1.08f };
    private static readonly float[] PlantSteps = { 3.4f, 8f }, PlantBands = { .5f, .9f };
    private const float CellSize = 14, PlantBase = .434f;

    internal readonly record struct Spot(Vector2 At, Transform3D Frame, bool Gold, bool Fruit);

    /// <summary>One species in one cell: a batch per mesh per level, and who is in it.</summary>
    private sealed class Cell
    {
        public Spot[] Spots;
        public List<(MultiMeshInstance3D Batch, bool Fruit)>[] Levels = { new(), new(), new() };
        public List<int>[] Shown = { new(), new(), new() };
        public float[] Steps, Bands;
        public bool Tree;
    }

    private readonly List<Cell> _cells = new();
    private readonly List<ShaderMaterial> _paints = new();
    /// <summary>Trees, then plants, by the level drawn this frame; one that is changing counts for both.</summary>
    public readonly int[] Counts = new int[6];

    // ---- where things stand ----------------------------------------------------

    internal static float Lane(float v) => 1.55f * Mathf.Sin(v * .19f) + .64f * Mathf.Cos(v * .31f);

    /// <summary>The surface direction at arc coordinates from the port.</summary>
    internal static Vector3 Up(Vector2 q)
    {
        float arc = q.Length() / (float)TerrainField.HavenRadius;
        Vector2 flat = q.Normalized() * Mathf.Sin(arc);
        return new Vector3(flat.X, Mathf.Cos(arc), flat.Y);
    }

    /// <summary>A point of the planet that the stand takes over from the coast's own woodland.</summary>
    internal static bool Covers(Vector3 p)
    {
        Vector2 q = Local(p);
        return Mathf.Abs(q.X) < Half.X + 2 && Mathf.Abs(q.Y) < Half.Y + 2;
    }

    /// <summary>Whether a tuft of the coast's grass here would stand on the path, in a trunk or in a plant.</summary>
    internal bool InTheWay(Vector3 p)
    {
        if (!Covers(p)) return false;
        Vector2 q = Local(p);
        return Mathf.Abs(q.X - Lane(q.Y)) < 1.6f
            || _cells.Exists(c => Array.Exists(c.Spots, s => s.At.DistanceTo(q) < (c.Tree ? 1.5f : .8f)));
    }

    /// <summary>Arc metres from the middle of the stand; the other way round from Up.</summary>
    internal static Vector2 Local(Vector3 p)
    {
        Vector3 up = p.Normalized();
        return new Vector2(up.X, up.Z).Normalized() * Mathf.Acos(Mathf.Clamp(up.Y, -1, 1)) * (float)TerrainField.HavenRadius - Centre;
    }

    /// <summary>
    /// Trees in the order they are placed, so a thinner stand is the start of a
    /// thicker one. `solid` is what already stands there (the rocks).
    /// </summary>
    internal static (List<Spot> Trees, List<Spot> Plants) Plan(TerrainField field, uint seed, int count, Collider[] solid)
    {
        Func<double> rng = Rng.Mulberry32(seed ^ 0x6707eu), look = Rng.Mulberry32(seed ^ 0xf0117u);
        float Rand(float a, float b) => a + (b - a) * (float)rng();
        float Bell(float s) => s * Mathf.Sqrt(-2 * Mathf.Log(Mathf.Max(1e-6f, (float)rng()))) * Mathf.Cos(Mathf.Tau * (float)rng());
        var near = new List<Collider>();
        foreach (Collider c in solid ?? Array.Empty<Collider>())
            if (Covers(Frame.ToGodot(c.Center))) near.Add(c);

        // `tilt`: how far the thing leans with the slope. `sink`: how deep its origin goes.
        bool Seat(Vector2 at, float size, float tilt, float sink, float clear, out Transform3D frame)
        {
            frame = Transform3D.Identity;
            Vector3 up = Up(Centre + at);
            Vec3 dir = Frame.ToSim(up).Normalized();
            float slope = (float)field.Slope(dir), radius = (float)field.SampleRadius(dir);
            if (slope > Mathf.DegToRad(24) || radius < TerrainField.HavenRadius + .8) return false;
            Vector3 point = up * radius;
            foreach (Collider c in near)
                if (Frame.ToGodot(c.Center).DistanceTo(point) < c.Half.X + clear) return false;
            Vector3 lean = up.Lerp(Frame.ToGodot(field.SurfaceNormal(dir)), tilt).Normalized();
            var basis = new Basis(new Quaternion(Vector3.Up, lean)) * new Basis(Vector3.Up, (float)look() * Mathf.Tau);
            frame = new Transform3D(basis.ScaledLocal(Vector3.One * size), point - lean * sink);
            return true;
        }

        var trees = new List<Spot>();
        var centres = new List<Vector2>();
        for (int i = 0; i < 32; i++) centres.Add(new(Rand(-Half.X, Half.X), Rand(-Half.Y, Half.Y)));
        var glades = new[] { new Vector2(2, 34), new Vector2(-7, -10) };
        for (int tries = 0; trees.Count < count && tries < 60000; tries++)
        {
            var q = new Vector2(Rand(-Half.X, Half.X), Rand(-Half.Y, Half.Y));
            if (rng() < .81) q = centres[(int)(rng() * centres.Count)] + new Vector2(Bell(5), Bell(6));
            if (Mathf.Abs(q.X) > Half.X || Mathf.Abs(q.Y) > Half.Y || Mathf.Abs(q.X - Lane(q.Y)) < 2.55f) continue;
            if (Array.Exists(glades, g => g.DistanceTo(q) < 7.5f) || trees.Exists(t => t.At.DistanceSquaredTo(q) < 7.4f)) continue;
            float size = 4 + 1.9f * (float)look();
            if (!Seat(q, size, .5f, .205f, 1.2f, out Transform3D frame)) continue;
            trees.Add(new Spot(q, frame, look() < .35, look() < .6));
        }

        var plants = new List<Spot>();
        for (int n = 0; n < 36; n++)
        {
            float v = Rand(-Half.Y + 4, Half.Y - 4);
            float u = Lane(v) + Rand(1.9f, n % 3 == 0 ? 17 : 6) * (n % 2 == 0 ? 1 : -1);
            for (int j = 2 + (int)(rng() * 4); j > 0; j--)
            {
                var q = new Vector2(u + Rand(-1.1f, 1.1f), v + Rand(-1.2f, 1.2f));
                float size = Rand(.55f, 1.05f);
                // The study sank the model's origin, its middle, into the ground. Its lowest leaf goes there instead.
                if (Mathf.Abs(q.X - Lane(q.Y)) < 1.3f || trees.Exists(t => t.At.DistanceTo(q) < 1.7f) ||
                    plants.Exists(p => p.At.DistanceTo(q) < .62f) ||
                    !Seat(q, size, 1, -(PlantBase - .07f) * size, .3f, out Transform3D frame)) continue;
                plants.Add(new Spot(q, frame, false, false));
            }
        }
        return (trees, plants);
    }

    // ---- drawing them ------------------------------------------------------------

    /// <summary>The stand, or null: not asked for, or not all of its files are here.</summary>
    internal static HavenGrove Create(AssetRegistry assets, TerrainField field, uint seed, Collider[] solid)
    {
        string[] args = OS.GetCmdlineUserArgs();
        if (Array.IndexOf(args, "-grove") < 0) return null;
        int at = Array.IndexOf(args, "-groveTrees");
        int count = at >= 0 && at + 1 < args.Length && int.TryParse(args[at + 1], out int n) ? Math.Clamp(n, 1, 500) : Woodland;
        var grove = new HavenGrove { Name = "Grove" };
        try
        {
            grove.Build(assets, Plan(field, seed, count, solid));
            return grove;
        }
        catch (Exception e)
        {
            grove.Free();
            GD.PushWarning($"grove: keeping the coast as it is: {e.Message}");
            return null;
        }
    }

    private void Build(AssetRegistry assets, (List<Spot> Trees, List<Spot> Plants) plan)
    {
        var maps = new Dictionary<string, Texture2D>();
        foreach (string map in Maps)
        {
            string file = assets.FileOf("review.grove.map." + map);
            using Image image = file != null && File.Exists(file) ? Image.LoadFromFile(file) : null;
            if (image == null || image.IsEmpty()) throw new FileNotFoundException("no map " + map);
            image.GenerateMipmaps(map == "normal");
            maps[map] = ImageTexture.CreateFromImage(image);
        }
        var treePaint = new Shader { Code = Fade + TreePaint };
        var plantPaint = new Shader { Code = Fade + PlantPaint };
        var trees = new List<(Mesh, bool)>[3];
        var plants = new List<(Mesh, bool)>[3];
        for (int level = 0; level < 3; level++)
        {
            trees[level] = Parts(assets, "review.grove.tree." + level, (name, from, offset) =>
            {
                int kind = name.Contains("Braid") ? 1 : name.Contains("Blades") ? 2 : name.Contains("Clusters") ? 3 : 0;
                var paint = Paint(treePaint, level, TreeSteps, TreeBands);
                paint.SetShaderParameter("tint", from.AlbedoColor);
                paint.SetShaderParameter("rough", from.Roughness);
                paint.SetShaderParameter("kind", kind);
                paint.SetShaderParameter("offset", offset);
                if (kind > 0) paint.SetShaderParameter("paint", maps[new[] { "bark", "leaves", "emerald" }[kind - 1]]);
                if (kind == 1) paint.SetShaderParameter("barknormal", maps["normal"]);
                if (kind == 3) paint.SetShaderParameter("gold", maps["golden"]);
                return paint;
            });
            plants[level] = Parts(assets, "review.grove.plant." + level, (_, from, _) =>
            {
                if (from.AlbedoTexture == null || from.RoughnessTexture == null) throw new InvalidDataException("a plant without its maps");
                var paint = Paint(plantPaint, level, PlantSteps, PlantBands);
                paint.SetShaderParameter("paint", from.AlbedoTexture);
                paint.SetShaderParameter("surface", from.RoughnessTexture);
                return paint;
            });
        }
        // Far trees throw the shadow of a few blobs and a stem, not of their leaves.
        var proxy = (Mesh)ShadowShape();
        proxy.SurfaceSetMaterial(0, Paint(treePaint, 2, TreeSteps, TreeBands));
        Batches(plan.Trees, trees, proxy, TreeSteps, TreeBands);
        Batches(plan.Plants, plants, null, PlantSteps, PlantBands);
        GD.Print($"grove: {plan.Trees.Count} trees, {plan.Trees.FindAll(t => t.Gold).Count} golden, " +
                 $"{plan.Trees.FindAll(t => t.Fruit).Count} in fruit, {plan.Plants.Count} plants, {_cells.Count} cells");
    }

    /// <summary>Each mesh of a model with its own paint on it, and whether it is fruit.</summary>
    private static List<(Mesh, bool)> Parts(AssetRegistry assets, string id, Func<string, BaseMaterial3D, Vector3, ShaderMaterial> paint)
    {
        Node scene = assets.Scene(id) ?? throw new FileNotFoundException("no model " + id);
        var parts = new List<(Mesh, bool)>();
        foreach (MeshInstance3D part in AssetRegistry.Descendants<MeshInstance3D>(scene))
        {
            string name = part.Name;
            for (int i = 0; i < part.Mesh.GetSurfaceCount(); i++)
                part.Mesh.SurfaceSetMaterial(i, paint(name, (BaseMaterial3D)part.Mesh.SurfaceGetMaterial(i), part.Position));
            parts.Add((part.Mesh, name.Contains("Fruit")));
        }
        scene.Free();
        if (parts.Count == 0) throw new InvalidDataException("no mesh in " + id);
        return parts;
    }

    private ShaderMaterial Paint(Shader shader, int level, float[] steps, float[] bands)
    {
        var paint = new ShaderMaterial { Shader = shader };
        paint.SetShaderParameter("tier", level);
        paint.SetShaderParameter("steps", new Vector4(steps[0] - bands[0], steps[0], steps[1] - bands[1], steps[1]));
        _paints.Add(paint);
        return paint;
    }

    private void Batches(List<Spot> spots, List<(Mesh Mesh, bool Fruit)>[] levels, Mesh proxy, float[] steps, float[] bands)
    {
        var cells = new Dictionary<Vector2I, List<Spot>>();
        foreach (Spot s in spots)
        {
            var key = (Vector2I)(s.At / CellSize).Round();
            if (!cells.TryGetValue(key, out var list)) cells[key] = list = new();
            list.Add(s);
        }
        foreach (var list in cells.Values)
        {
            var cell = new Cell { Spots = list.ToArray(), Steps = steps, Bands = bands, Tree = proxy != null };
            var box = new Aabb(list[0].Frame.Origin, Vector3.Zero);
            foreach (Spot s in list) box = box.Merge(new Aabb(s.Frame.Origin, Vector3.Zero).Grow(s.Frame.Basis.X.Length()));
            for (int level = 0; level < 3; level++)
            {
                void Add(Mesh mesh, bool fruit, GeometryInstance3D.ShadowCastingSetting shadow)
                {
                    var batch = new MultiMeshInstance3D { Visible = false, CustomAabb = box, CastShadow = shadow,
                        Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                            UseCustomData = true, Mesh = mesh, InstanceCount = list.Count, VisibleInstanceCount = 0 } };
                    AddChild(batch);
                    cell.Levels[level].Add((batch, fruit));
                }
                bool far = level == 2 && proxy != null;
                foreach (var (mesh, fruit) in levels[level])
                    Add(mesh, fruit, far ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On);
                if (far) Add(proxy, false, GeometryInstance3D.ShadowCastingSetting.ShadowsOnly);
            }
            _cells.Add(cell);
        }
    }

    /// <summary>The levels of detail to draw at this distance: one, or two while one gives way to the next.</summary>
    internal static bool Shows(int level, float d, float[] steps, float[] bands) =>
        (level == 0 || d >= steps[level - 1] - bands[level - 1]) && (level == 2 || d <= steps[level]);

    public override void _Process(double delta)
    {
        if (GetViewport().GetCamera3D() is not Camera3D camera) return;
        Vector3 eye = ToLocal(camera.GlobalPosition);
        foreach (ShaderMaterial paint in _paints) paint.SetShaderParameter("viewer", camera.GlobalPosition);
        Array.Clear(Counts);
        var now = new List<int>();
        foreach (Cell cell in _cells)
            for (int level = 0; level < 3; level++)
            {
                now.Clear();
                for (int i = 0; i < cell.Spots.Length; i++)
                    if (Shows(level, eye.DistanceTo(cell.Spots[i].Frame.Origin), cell.Steps, cell.Bands)) now.Add(i);
                Counts[(cell.Tree ? 0 : 3) + level] += now.Count;
                if (Same(now, cell.Shown[level])) continue;
                cell.Shown[level] = new List<int>(now);
                foreach (var (batch, fruit) in cell.Levels[level])
                {
                    int n = 0;
                    foreach (int i in now)
                    {
                        Spot s = cell.Spots[i];
                        if (fruit && !s.Fruit) continue;
                        batch.Multimesh.SetInstanceTransform(n, s.Frame);
                        batch.Multimesh.SetInstanceCustomData(n++, new Color(s.Gold ? 1 : 0, 0, 0));
                    }
                    batch.Multimesh.VisibleInstanceCount = n;
                    batch.Visible = n > 0;
                }
            }
    }

    private static bool Same(List<int> a, List<int> b)
    {
        if (a.Count != b.Count) return false;
        for (int i = 0; i < a.Count; i++) if (a[i] != b[i]) return false;
        return true;
    }

    // The crown as blobs and the stem as three segments, in the units of the tree model (metres / size).
    private static ArrayMesh ShadowShape()
    {
        var crown = new[] {
            new Vector4(.25f,.57f,.29f,.11f), new(.29f,.53f,-.32f,.12f), new(.30f,.63f,.12f,.13f), new(-.21f,.45f,.37f,.13f),
            new(-.25f,.37f,-.29f,.11f), new(.10f,.66f,-.04f,.11f), new(.03f,.55f,-.32f,.14f), new(-.07f,.46f,-.42f,.15f),
            new(.07f,.65f,-.27f,.14f), new(.01f,.52f,.42f,.12f), new(.13f,.50f,-.40f,.13f), new(.35f,.62f,-.16f,.12f),
            new(-.03f,.59f,.30f,.14f), new(-.36f,.56f,-.03f,.15f), new(-.21f,.62f,.19f,.12f), new(-.31f,.44f,-.16f,.12f),
            new(-.40f,.32f,-.23f,.10f), new(.01f,.64f,-.15f,.10f), new(-.04f,.63f,.09f,.10f) };
        var stem = new[] { Vector3.Zero, new(-.025f,.19f,.048f), new(0,.35f,-.015f), new(0,.53f,-.052f) };
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        void Tri(Vector3 a, Vector3 b, Vector3 c) { st.AddVertex(a); st.AddVertex(b); st.AddVertex(c); }
        // A blob is a ragged star, each turned its own way, or the shadows on open ground are plain hexagons.
        for (int k = 0; k < crown.Length; k++)
        {
            Vector4 q = crown[k];
            var c = new Vector3(q.X, q.Y, q.Z);
            Vector3 Rim(int i) => c + Vector3.Right.Rotated(Vector3.Up, k * 1.7f + i * Mathf.Pi / 7) * q.W * (i % 2 == 1 ? .62f : 1.1f + .22f * Mathf.Sin(k * 2.3f + i * 1.9f));
            for (int i = 0; i < 14; i++)
            {
                Tri(Rim(i), Rim((i + 1) % 14), c + Vector3.Up * .049f);
                Tri(Rim((i + 1) % 14), Rim(i), c + Vector3.Down * .057f);
            }
        }
        for (int i = 0; i < 6; i++)
        {
            Vector3 a = Vector3.Right.Rotated(Vector3.Up, i * Mathf.Pi / 3) * .073f, b = Vector3.Right.Rotated(Vector3.Up, (i + 1) * Mathf.Pi / 3) * .073f;
            for (int j = 0; j < 3; j++) { Tri(stem[j] + a, stem[j] + b, stem[j + 1] + a); Tri(stem[j] + b, stem[j + 1] + b, stem[j + 1] + a); }
        }
        st.GenerateNormals();
        return st.Commit();
    }

    // The game has no temporal anti-aliasing, so the pixels that change hands are a
    // fixed pattern; the study's moved every frame and would crawl here.
    private const string Fade = """
        shader_type spatial;
        render_mode cull_disabled;
        uniform int tier;
        uniform vec4 steps;
        uniform vec3 viewer;
        varying flat vec2 mix_in;   // the share of pixels this level still has; 1 for the farther level of the two
        vec2 fade(vec3 at) {
            float d=length(viewer-at);
            float a=smoothstep(steps.x,steps.y,d), b=smoothstep(steps.z,steps.w,d);
            if(tier==0) return vec2(1.-a,0.);
            if(tier==2) return vec2(b,1.);
            return d<steps.y+.01 ? vec2(a,1.) : vec2(1.-b,0.);
        }
        bool gone(vec2 pixel, vec2 share) {
            float n=fract(52.982*fract(dot(floor(pixel),vec2(.06711056,.00583715))));
            return share.y>.5 ? 1.-n>share.x : n>=share.x;
        }
        """;

    // From the approved study (test/production-art/forest/game/tree.gdshader).
    private const string TreePaint = """
        uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic;
        uniform sampler2D gold : source_color, filter_linear_mipmap_anisotropic;
        uniform sampler2D barknormal : hint_normal, filter_linear_mipmap_anisotropic;
        uniform vec4 tint : source_color = vec4(1.);
        uniform float rough = .8;
        uniform int kind;
        uniform vec3 offset;
        varying flat float golden;
        varying float local_h;
        void vertex(){
            local_h=VERTEX.y+offset.y;
            VERTEX+=offset;
            vec3 origin=MODEL_MATRIX[3].xyz;
            if(kind>=2){
                vec3 wp=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
                float seed=dot(origin.xz,vec2(1.237,2.218));
                float gust=sin(dot(wp.xz,vec2(.62,.27))-TIME*1.47);
                float detail=sin(TIME*3.27+dot(wp,vec3(4.21,2.8,3.15))+seed);
                float flex=kind==2 ? (.18+.82*smoothstep(.02,.98,UV.y)) : .64;
                float sway=.057*gust+.028*detail+.024*sin(TIME*1.72+seed);
                vec3 motion=vec3(sway,.026*detail,.48*sway)*flex;
                if(tier==0){
                    vec3 delta=wp-viewer;
                    float contact=1.-smoothstep(.48,1.6,length(delta*vec3(1.,1.25,1.)));
                    vec2 pull=normalize(origin.xz-viewer.xz+vec2(.001));
                    motion+=vec3(.83*pull.x,.84,.83*pull.y)*contact*(.78+.22*flex);
                }
                VERTEX+=(motion*mat3(MODEL_MATRIX))/dot(MODEL_MATRIX[0].xyz,MODEL_MATRIX[0].xyz);
            }
            golden=INSTANCE_CUSTOM.r;
            mix_in=fade(origin);
        }
        void fragment(){
            if(gone(FRAGCOORD.xy,mix_in)) discard;
            vec4 tex=tint;
            if(kind>0) tex=texture(paint,UV);
            if(kind==3 && golden>.5) tex=texture(gold,UV);
            if(kind==3 && tex.a<.43) discard;
            if(kind==1){
                vec3 grain=texture(paint,UV*5.3).rgb;
                tex.rgb*=clamp(.84+grain*.65,.82,1.22);
                tex.rgb*=mix(.65,1.,smoothstep(0.,.16,local_h));
                NORMAL_MAP=mix(texture(barknormal,UV).rgb,texture(barknormal,UV*5.3).rgb,.29);
            }
            if(kind==2){
                float axis=abs(UV.x-.5);
                float rib=abs(fract((UV.y-axis*.63)*18.)-.5);
                float vein=(1.-smoothstep(.015,.07,rib))*.15+(1.-smoothstep(.002,.015,axis))*.26;
                tex.rgb*=1.+vein*(1.-smoothstep(.001,.018,fwidth(UV.y)));
            }
            ALBEDO=tex.rgb;
            // Haven's sky light is even, so fruit in the shade would be a flat patch of one colour.
            if(kind==0) ALBEDO*=.82+.3*(INV_VIEW_MATRIX*vec4(NORMAL,0.)).y+.25*pow(1.-abs(dot(NORMAL,VIEW)),2.);
            ROUGHNESS=rough;
            SPECULAR=kind>=2 ? .12 : .35;
            if(kind>=2){
                BACKLIGHT=tex.rgb*vec3(.46,.4,.24);
                EMISSION=tex.rgb*(FRONT_FACING ? .035 : .105);
            }
        }
        """;

    private const string PlantPaint = """
        uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic;
        uniform sampler2D surface : filter_linear_mipmap_anisotropic;
        void vertex(){
            vec3 origin=MODEL_MATRIX[3].xyz;
            float seed=dot(origin.xz,vec2(1.237,2.218));
            float lift=smoothstep(-.3,.42,VERTEX.y);
            VERTEX.xz+=vec2(.022,.013)*lift*sin(TIME*1.72+seed);
            mix_in=fade(origin);
        }
        void fragment(){
            if(gone(FRAGCOORD.xy,mix_in)) discard;
            ALBEDO=texture(paint,UV).rgb;
            ROUGHNESS=texture(surface,UV).g;
            SPECULAR=.3;
            BACKLIGHT=ALBEDO*.25;
        }
        """;

    // ---- checks ------------------------------------------------------------------

    internal static void SelfCheck(Action<string, bool> check)
    {
        int cells = Sim.Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid;
        var radii = new double[cells];
        for (int i = 0; i < cells; i++) radii[i] = TerrainField.HavenRadius + 4;
        var level = new TerrainField(radii, TerrainField.HavenRadius);
        var rock = new Collider { Kind = ColliderKind.Sphere, Center = level.SampleRadius(Frame.ToSim(Up(Centre)).Normalized()) * Frame.ToSim(Up(Centre)).Normalized(), Half = new Vec3(5, 0, 0) };
        var thin = Plan(level, 19308, 60, null);
        var thick = Plan(level, 19308, Woodland, null);
        var again = Plan(level, 19308, Woodland, null);
        check("grove: the same world gives the same stand, and a thinner one is the start of a thicker one",
            thick.Trees.Count == Woodland && thin.Trees.Count == 60 && thick.Plants.Count > 40
            && thin.Trees.TrueForAll(t => t == thick.Trees[thin.Trees.IndexOf(t)])
            && System.Linq.Enumerable.SequenceEqual(thick.Trees, again.Trees) && System.Linq.Enumerable.SequenceEqual(thick.Plants, again.Plants));
        check("grove: the path stays open, trees keep apart, and everything stands on its patch",
            thick.Trees.TrueForAll(t => Mathf.Abs(t.At.X - Lane(t.At.Y)) >= 2.55f && Covers(t.Frame.Origin)
                && !thick.Trees.Exists(o => o != t && o.At.DistanceSquaredTo(t.At) < 7.4f))
            && thick.Plants.TrueForAll(p => Mathf.Abs(p.At.X - Lane(p.At.Y)) >= 1.3f && Covers(p.Frame.Origin)));
        check("grove: roots go into the ground and a plant's lowest leaf stands on it",
            thick.Trees.TrueForAll(t => Mathf.Abs(t.Frame.Origin.Length() - 1503.795f) < .02f)
            && thick.Plants.TrueForAll(p => p.Frame * new Vector3(0, -PlantBase, 0) is var foot && foot.Length() is > 1503.9f and < 1504f));
        check("grove: golden leaves and fruit do not go together",
            thick.Trees.Exists(t => t.Gold && t.Fruit) && thick.Trees.Exists(t => t.Gold && !t.Fruit)
            && thick.Trees.Exists(t => !t.Gold && t.Fruit) && thick.Trees.Exists(t => !t.Gold && !t.Fruit));
        check("grove: nothing grows out of a rock", Plan(level, 19308, Woodland, new[] { rock }).Trees.TrueForAll(
            t => t.Frame.Origin.DistanceTo(Frame.ToGodot(rock.Center)) > 6f));
        bool one = true;
        foreach (var (steps, bands) in new[] { (TreeSteps, TreeBands), (PlantSteps, PlantBands) })
            for (float d = 0; d < 40; d += .01f)
            {
                int shown = 0;
                for (int i = 0; i < 3; i++) if (Shows(i, d, steps, bands)) shown++;
                one &= shown is 1 or 2;
            }
        check("grove: at every distance one level of detail is drawn, or two that change hands", one);
        check("grove: the port, the roads' ends and the camps are not on its patch", !Covers(new Vector3(0, 1500, 0))
            && !Covers(new Vector3(-.23933f, .961055f, .138178f) * 1500) && !Covers(new Vector3(-.695945f, .595159f, -.401804f) * 1500));
    }
}
