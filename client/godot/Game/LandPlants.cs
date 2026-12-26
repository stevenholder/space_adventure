// The trees and rocks of a world file, and the grass around the eye. What stands
// where comes from the file and is solid (Sim/Flora.cs); the grass is only drawn.
// Models: art/README.md "The frontier's nature", one mesh a level of detail.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal sealed partial class LandPlants : Node3D
{
    private const int Blocks = 32, Cells = 128;      // along a face: 245 m, and 61 m
    private const float Close = 300, Whole = 75;     // a block nearer than the one is drawn by cells, a cell nearer than the other in full
    private const float Sight = 1700;                // of a treetop, over the horizon
    private const float Patch = 20, Meadow = 88;     // metres: a patch of grass, and how far there is any

    private sealed class Lot // of plants, all of one place and one level of detail
    {
        public Task<List<(int Kind, float[] Rows)>> Work;
        public Node3D Node;
        public ulong Seen;
        public Vec3 Middle;
        public bool Grass;
        public int Level;
    }

    private readonly WorldPack _pack;
    private readonly Land _land;
    private readonly Mesh[][] _kinds;                 // by kind, by level
    private readonly Mesh[] _grass;
    private readonly Solids _built;                   // no grass through a floor
    private readonly int[][] _cells;                  // the plants of a cell
    private readonly Dictionary<(int, int, int), Lot> _lots = new(); // by level (3: grass), cell and block
    private readonly List<Lot> _fresh = new();
    private ulong _tick;

    internal bool Settled { get; private set; }

    internal LandPlants(WorldPack pack, Land land, AssetRegistry assets)
    {
        Name = "Plants";
        _pack = pack;
        _land = land;
        _built = new Solids(pack.Built.ToArray());
        var library = new FloraLibrary();
        _paints = library.Materials;
        _kinds = pack.Map.Flora.Select(k => library.Levels(assets, k.Id, false)).ToArray();
        _grass = Grasses.Select(id => library.Levels(assets, id, true)[0]).ToArray();

        var all = new List<int>[Sim.Face.Count * Cells * Cells];
        for (int i = 0; i < pack.Flora.Length; i++)
        {
            Plant p = pack.Flora[i];
            int at = (p.Face * Cells + p.V * Cells / 65536) * Cells + p.U * Cells / 65536;
            (all[at] ??= new List<int>()).Add(i);
        }
        _cells = Array.ConvertAll(all, l => l?.ToArray());
    }

    // ---- paint -----------------------------------------------------------------

    private const string Code = """
        shader_type spatial;
        render_mode CULL;
        uniform sampler2D skin : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2D relief : hint_normal, filter_linear_mipmap, repeat_enable;
        uniform float cut = 0.;
        uniform float sway = 0.;
        uniform float grass = 0.;
        uniform float rough = .9;
        uniform vec3 planet;
        varying float fade;
        varying vec3 tone;
        void vertex(){
            vec3 at=MODEL_MATRIX[3].xyz-planet;
            float high=max(VERTEX.y,0.);
            float t=TIME*1.3+dot(at,vec3(.09,.07,.08));
            float gust=.6+.4*sin(TIME*.37+dot(at,vec3(.013,.011,.017)));
            VERTEX.xz+=sway*gust*high*vec2(sin(t)+.4*sin(t*2.7+VERTEX.x*3.),.6*cos(t*.9)+.3*sin(t*3.1+VERTEX.z*3.));
            if(grass>0.){
                float d=length((MODELVIEW_MATRIX*vec4(0.,0.,0.,1.)).xyz);
                VERTEX*=1.-smoothstep(grass*.62,grass,d);
                NORMAL=normalize(mix(NORMAL,vec3(0.,1.,0.),.72));
            }
            tone=pow(COLOR.rgb,vec3(2.2))*TINT;
        }
        void fragment(){
            vec4 c=texture(skin,UV);
            if(cut>0.){
                // A leaf far off keeps its size: the smaller copies are paler at the edge.
                vec2 px=UV*vec2(textureSize(skin,0));
                float level=max(0.,.5*log2(max(dot(dFdx(px),dFdx(px)),dot(dFdy(px),dFdy(px)))));
                if(c.a*(1.+level*.28)<cut) discard;
            }
            ALBEDO=c.rgb*tone;
            NORMAL_MAP=texture(relief,UV).xyz;
            NORMAL_MAP_DEPTH=.9;
            if(!FRONT_FACING && cut>0.) NORMAL=-NORMAL;
            ROUGHNESS=rough;
            SPECULAR=.18;
            /* BACK */
        }
        """;

    // Shared with Haven. Mesh names and materials come from frontier_flora.py.
    internal sealed class FloraLibrary
    {
        internal readonly List<ShaderMaterial> Materials = new();
        internal bool TintByIndex { get; init; }
        private readonly Dictionary<string, Texture2D> sheets = new Dictionary<string, Texture2D>();
        private readonly Dictionary<string, ShaderMaterial> paints = new Dictionary<string, ShaderMaterial>();
        internal Mesh[] Levels(AssetRegistry assets, string id, bool grass)
        {
            var levels = new Mesh[3];
            if (assets.Scene(id) is not { } scene) { GD.PushWarning($"land: no model {id}"); return levels; }
            foreach (MeshInstance3D part in AssetRegistry.Descendants<MeshInstance3D>(scene))
            {
                string name = part.Name;
                int level = name.StartsWith("lod") ? name[3] - '0' : 0;
                if (level is < 0 or > 2) continue;
                for (int i = 0; i < part.Mesh.GetSurfaceCount(); i++)
                {
                    string sheet = part.Mesh.SurfaceGetMaterial(i)?.ResourceName ?? "";
                    if (!paints.TryGetValue(sheet, out ShaderMaterial paint)) paints[sheet] = paint = Paint(sheet, assets.Root, sheets, grass, Materials, TintByIndex);
                    part.Mesh.SurfaceSetMaterial(i, paint);
                }
                levels[level] = part.Mesh;
            }
            scene.Free();
            return levels;
        }
    }

    private static ShaderMaterial Paint(string sheet, string root, Dictionary<string, Texture2D> sheets, bool grass, List<ShaderMaterial> materials, bool tintByIndex)
    {
        // By the names in the models.
        bool leaf = sheet is "leaf" or "ground" or "far";
        string file = "flora_" + (sheet == "leaf" ? "leaves" : sheet) + (leaf ? ".png" : ".jpg");
        Texture2D Sheet(string name, bool normal)
        {
            if (sheets.TryGetValue(name, out Texture2D had)) return had;
            string path = Path.Combine(root, "tex", name);
            Image image = File.Exists(path) ? Image.LoadFromFile(path) : null;
            if (image == null || image.IsEmpty())
            {
                if (sheet != "far" || !normal) GD.PushWarning($"land: no sheet {name}");
                image = Image.CreateEmpty(4, 4, false, Image.Format.Rgba8);
                image.Fill(normal ? new Color(.5f, .5f, 1) : Colors.White);
            }
            image.Convert(Image.Format.Rgba8);
            image.GenerateMipmaps(normal);
            return sheets[name] = ImageTexture.CreateFromImage(image);
        }
        // Haven uses the same instance order across all detail levels. Frontier
        // keeps its authored per-instance values and short cell-local origins.
        string tint = tintByIndex ? "(vec3(.96,1.,.89)*(.91+.26*fract(float(INSTANCE_ID)*.618034)))" : "(INSTANCE_CUSTOM.rgb*2.)";
        var paint = new ShaderMaterial { Shader = new Shader { Code = Code.Replace("TINT", tint).Replace("CULL", sheet is "leaf" or "ground" ? "cull_disabled" : "cull_back")
            .Replace("/* BACK */", leaf ? "BACKLIGHT=ALBEDO*.4;" : "") } };
        paint.SetShaderParameter("skin", Sheet(file, false));
        paint.SetShaderParameter("relief", Sheet(Path.GetFileNameWithoutExtension(file) + "_n.jpg", true));
        paint.SetShaderParameter("cut", leaf ? .5f : 0f);
        paint.SetShaderParameter("sway", grass ? .10f : sheet == "leaf" ? .006f : 0f);
        paint.SetShaderParameter("grass", grass ? (tintByIndex ? 132 : Meadow) : 0f);
        materials.Add(paint);
        return paint;
    }

    private readonly List<ShaderMaterial> _paints;
    private static readonly StringName Planet = "planet";

    // ---- what is wanted ----------------------------------------------------------

    internal void Look(Vec3 eye)
    {
        if (++_tick % 2 == 0) return; // half as often will do
        Vector3 middle = GlobalPosition;
        foreach (ShaderMaterial p in _paints) p.SetShaderParameter(Planet, middle);
        double height = Math.Max(0, eye.Length - _pack.Ground.Datum);
        int busy = 0;
        ulong start = Time.GetTicksUsec();
        foreach (Lot lot in _lots.Values)
        {
            if (lot.Work == null) continue;
            if (!lot.Work.IsCompleted) { busy++; continue; }
            if (Time.GetTicksUsec() - start > 1500) { busy++; continue; }
            lot.Node = Stand(lot);
            lot.Work = null;
        }
        int asked = 0;
        void Want(int level, int face, int cell, Vec3 at)
        {
            var key = (level, face, cell);
            if (_lots.TryGetValue(key, out Lot lot)) { lot.Seen = _tick; return; }
            if (busy + asked > 10) { asked++; return; }
            asked++;
            lot = new Lot { Middle = at, Seen = _tick, Grass = level == 3, Level = level };
            _lots[key] = lot;
            Task<List<(int, float[])>> work = Task.Run(() => level == 3 ? Sow(face, cell, at) : Rows(level, face, cell, at));
            lot.Work = work;
            Land.Track(work);
        }
        Vec3 up = eye.Normalized();
        if (height < 2500)
            Around(Blocks, Sight + height, up, eye, (face, r, c, at, d) =>
            {
                if (d > Close) { Want(2, face, r * Blocks + c, at); return; }
                const int k = Cells / Blocks;
                for (int y = r * k; y < (r + 1) * k; y++)
                for (int x = c * k; x < (c + 1) * k; x++)
                {
                    if (_cells[(face * Cells + y) * Cells + x] == null) continue;
                    Vec3 m = Middle(Cells, face, y, x);
                    Want((m - eye).Length < Whole ? 0 : 1, face, y * Cells + x, m);
                }
            });
        if (height < 900 && _pack.Ground.Sample(up) > eye.Length - 60)
        {
            int n = Patches;
            Around(n, Meadow + Patch, up, eye, (face, r, c, at, d) => { if (d < Meadow + Patch * .7) Want(3, face, r * n + c, at); });
        }
        Settled = asked == 0 && busy == 0;
        // What was wanted stays until what is wanted now can stand in for it.
        bool ready = Settled;
        foreach (var (key, lot) in _lots.Where(l => l.Value.Seen != _tick && l.Value.Work == null && (ready || _tick - l.Value.Seen > 240)).ToArray())
        {
            lot.Node?.QueueFree();
            _lots.Remove(key);
        }
    }

    private int Patches => (int)(_pack.Ground.Datum * Math.PI / 2 / Patch);

    private Vec3 Middle(int n, int face, int r, int c)
    {
        Vec3 d = TerrainField.DirOf(face, (c + .5) / n * 2 - 1, (r + .5) / n * 2 - 1);
        return d * _pack.Ground.Sample(d);
    }

    // The squares of an n by n face whose middles are within reach of the eye.
    private void Around(int n, double reach, Vec3 up, Vec3 eye, Action<int, int, int, Vec3, double> found)
    {
        double wide = reach / _pack.Ground.Datum * 1.5;
        for (int face = 0; face < Sim.Face.Count; face++)
        {
            var (z, u, v) = Land.On(face, up);
            if (z < .25) continue;
            u /= z; v /= z;
            double w = wide * (1 + u * u + v * v); // a face is stretched towards its corners
            int c0 = Math.Max(0, (int)((u - w + 1) / 2 * n)), c1 = Math.Min(n - 1, (int)((u + w + 1) / 2 * n));
            int r0 = Math.Max(0, (int)((v - w + 1) / 2 * n)), r1 = Math.Min(n - 1, (int)((v + w + 1) / 2 * n));
            for (int r = r0; r <= r1; r++)
            for (int c = c0; c <= c1; c++)
            {
                Vec3 at = Middle(n, face, r, c);
                double d = (at - eye).Length;
                if (d < reach) found(face, r, c, at, d);
            }
        }
    }

    // ---- making them ----------------------------------------------------------------

    // Sixteen floats each: the transform by rows, then its tone.
    private static void Row(List<float> rows, Vec3 up, double turn, double size, Vec3 at, double r, double g, double b)
    {
        Deck.Tangent(up, out Vec3 east, out _, out Vec3 north);
        Vec3 z = north * Math.Cos(turn) + east * Math.Sin(turn), x = Vec3.Cross(up, z);
        foreach (var (a, y, c, o) in new[] { (x.X, up.X, z.X, at.X), (x.Y, up.Y, z.Y, at.Y), (x.Z, up.Z, z.Z, at.Z) })
        {
            rows.Add((float)(a * size)); rows.Add((float)(y * size)); rows.Add((float)(c * size)); rows.Add((float)o);
        }
        rows.Add((float)r); rows.Add((float)g); rows.Add((float)b); rows.Add(1);
    }

    private List<(int, float[])> Rows(int level, int face, int cell, Vec3 middle)
    {
        var lists = new Dictionary<int, List<float>>();
        void Add(int[] plants)
        {
            if (plants == null) return;
            foreach (int i in plants)
            {
                Plant p = _pack.Flora[i];
                FloraKind k = _pack.Map.Flora[p.Kind];
                double s = p.Scale(k);
                if (level == 2 && k.Ball && s < 1.5) continue; // smaller than a pixel or two
                if (!lists.TryGetValue(p.Kind, out List<float> rows)) lists[p.Kind] = rows = new();
                Vec3 up = p.Dir;
                double light = .43 + .14 * ((p.Yaw * 37 & 255) / 255.0), warm = .03 * ((p.Size * 91 & 255) / 255.0 - .5);
                Row(rows, up, p.Turn, s, up * _pack.Ground.Sample(up) - middle, light + warm, light, light - warm);
            }
        }
        if (level < 2) Add(_cells[face * Cells * Cells + cell]);
        else
            for (int y = 0; y < Cells / Blocks; y++)
            for (int x = 0; x < Cells / Blocks; x++)
                Add(_cells[(face * Cells + cell / Blocks * (Cells / Blocks) + y) * Cells + cell % Blocks * (Cells / Blocks) + x]);
        return lists.Select(l => (l.Key, l.Value.ToArray())).ToList();
    }

    private static readonly string[] Grasses = { "veg.grass.gold", "veg.grass.green", "veg.grass.red", "veg.reed", "veg.fern", "veg.bush", "veg.scrub", "veg.flower" };

    private List<(int, float[])> Sow(int face, int cell, Vec3 middle)
    {
        var lists = new List<float>[Grasses.Length];
        int n = Patches, r = cell / n, c = cell % n;
        Func<double> rand = Rng.Mulberry32((uint)(face * 7919 + cell) * 2654435761u);
        Func<Vec3, double> trodden = _land.Trodden(middle, Patch);
        Collider[] floors = _built.Near(middle, Patch).Where(b => b.Kind != ColliderKind.Sphere).ToArray();
        bool Under(Vec3 at, Vec3 up)
        {
            foreach (Collider b in floors)
            {
                Vec3 d = at - b.Center;
                double rise = Vec3.Dot(d, up); // under its top, and not under a roof
                if (rise > b.Half.Y + .15 || rise < -b.Half.Y - 1.6) continue;
                Vec3 q = Quat.Rotate(new Quat(-b.Rot.X, -b.Rot.Y, -b.Rot.Z, b.Rot.W), d);
                if (Math.Abs(q.X) < b.Half.X + .2 && Math.Abs(q.Z) < b.Half.Z + .2) return true;
            }
            return false;
        }
        const int count = 620;
        for (int i = 0; i < count; i++)
        {
            Vec3 up = TerrainField.DirOf(face, (c + rand()) / n * 2 - 1, (r + rand()) / n * 2 - 1);
            double pick = rand(), size = .75 + .6 * rand(), turn = rand() * Math.Tau;
            double h = _pack.Ground.Sample(up), water = _pack.Ground.WaterAt(up);
            var (wet, red, cold) = _pack.Cover(up);
            double over = water == 0 ? 9 : h - water;
            if (over < -.5) continue;
            Vec3 at = up * h;
            // The same waves as in the grass's colour: thick here, thin there.
            double wave = .5 + .5 * Math.Sin(at.X * .071 + 2 * Math.Sin(at.Y * .043)) * Math.Sin(at.Z * .063 + 2 * Math.Sin(at.X * .037));
            double bloom = .5 + .5 * Math.Sin(at.X * .031 + 1.7 * Math.Sin(at.Z * .057 + 4)) * Math.Sin(at.Y * .039 + 1.3 * Math.Sin(at.X * .061));
            if (trodden(at) < .5 + .8 * rand()) continue;
            if (floors.Length > 0 && Under(at, up)) continue;
            if (cold > .72 || h - _pack.Ground.Datum > 260) continue;
            Deck.Tangent(up, out Vec3 east, out _, out Vec3 north);
            double rise = _pack.Ground.Sample((up + east * .0004).Normalized()) - h, along = _pack.Ground.Sample((up + north * .0004).Normalized()) - h;
            double slope = Math.Sqrt(rise * rise + along * along) / (_pack.Ground.Datum * .0004);
            if (slope > .55 || slope > .3 && pick < .7) continue;
            int kind;
            if (over < .5) { if (pick > .4) continue; kind = 3; size *= .9; }
            else if (red > .62) { if (pick > .30 + .25 * wave) continue; kind = pick < .06 ? 6 : 2; }
            else if (wet > .55) kind = pick < .14 ? 4 : pick < .19 ? 5 : pick < .22 && bloom > .6 ? 7 : 1;
            else kind = bloom > .62 && pick < .34 ? 7 : pick < .035 ? 6 : pick < .055 ? 5 : wet + .25 * (wave - .5) > .42 ? 1 : 0;
            if (kind < 2 && rand() > .72 + .5 * wave) continue;
            double light = (kind == 0 ? .31 : kind == 7 ? .4 : .42) + .1 * rand() + .06 * wave;
            if (kind == 5 && wet < .55) Row(lists[kind] ??= new(), up, turn, size * .8, at - up * .1 - middle, light * 1.02, light * .74, light * .62); // a dry bush is olive
            else Row(lists[kind] ??= new(), up, turn, size, at - up * .03 - middle, light * 1.02, light, light * .96);
        }
        var made = new List<(int, float[])>();
        for (int k = 0; k < lists.Length; k++) if (lists[k] != null) made.Add((k, lists[k].ToArray()));
        return made;
    }

    private Node3D Stand(Lot lot)
    {
        var node = new Node3D { Position = Frame.ToGodot(lot.Middle) };
        foreach (var (kind, rows) in lot.Work.Result)
        {
            Mesh mesh = lot.Grass ? _grass[kind] : _kinds[kind][lot.Level] ?? _kinds[kind][0];
            if (mesh == null) continue;
            var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = mesh, InstanceCount = rows.Length / 16 };
            many.Buffer = rows;
            node.AddChild(new MultiMeshInstance3D { Multimesh = many, CastShadow = lot.Grass || lot.Level == 2 ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On });
        }
        AddChild(node);
        return node;
    }
}
