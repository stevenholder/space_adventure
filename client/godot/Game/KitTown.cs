// The buildings of the frontier's kits (docs/FRONTIER.md "The building kit"), drawn
// a town at a time. A house has some twenty finishes: here they are numbers on its
// corners and all their sheets one stack, so that a model is one thing to draw,
// or two or three with its leaves and its glass.

using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal sealed class KitTown
{
    private const string Paint = """
        shader_type spatial;
        render_mode HOW;
        uniform sampler2DArray skin : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2DArray relief : filter_linear_mipmap_anisotropic, repeat_enable;
        uniform sampler2DArray grain : filter_linear_mipmap, repeat_enable;
        varying flat vec4 kind; // sheet, metal, roughness, glow
        varying flat vec4 tint;
        // FLAG
        // WATER
        void vertex(){ kind=CUSTOM0; tint=vec4(COLOR.rgb*COLOR.rgb,COLOR.a); GO RAISE }
        void fragment(){
            float layer=floor(kind.x*255.+.5), shown=1.;
            vec4 c=texture(skin,vec3(UV,layer));
            CUT
            vec3 orm=texture(grain,vec3(UV,layer)).rgb;
            vec3 r=texture(relief,vec3(UV,layer)).xyz*2.-1.;
            // The way of the sheet over the surface, from how both run across the screen.
            vec3 n=normalize(NORMAL), px=dFdx(VERTEX), py=dFdy(VERTEX);
            vec2 ux=dFdx(UV), uy=dFdy(UV);
            vec3 a=cross(py,n), b=cross(n,px);
            vec3 t=a*ux.x+b*uy.x, s=a*ux.y+b*uy.y;
            float big=max(dot(t,t),dot(s,s));
            if(big>1e-16) NORMAL=normalize(mat3(t*inversesqrt(big),-s*inversesqrt(big),n)*vec3(r.xy*SIDE,max(r.z,.2)));
            ALBEDO=c.rgb*tint.rgb;
            FLY
            AO=orm.r;
            AO_LIGHT_AFFECT=.3;
            ROUGHNESS=clamp(orm.g*kind.z,.04,1.);
            METALLIC=orm.b*kind.y;
            SPECULAR=.35;
            EMISSION=ALBEDO*kind.w*kind.w*8.;
            WET
            END
        }
        """;

    private const float Cell = 64;
    private static readonly string[] Kits = { "struct.compact.", "struct.league.", "struct.assembly.", "struct.common.", "struct.wild." };
    internal static bool Has(string asset) => Kits.Any(asset.StartsWith);

    private sealed class Model
    {
        internal bool Flag, Moves, Store;
        internal int Raw, Supply; // how many cases of each it has room for
        internal readonly Skin[] Skins = { new(), new(), new(), new() }; // solid, leaves, glass, lake
        internal Aabb Box;
        internal ArrayMesh Mesh;
        internal string Part;    // what moves as a whole: its name
        internal Vector3 End;    // and the end of its way, from where it stands
        internal readonly List<(Vector3 At, Color Hue, float Reach, float Power)> Lamps = new();
    }

    /// <summary>A piece that moves, by the name of its node in the file, part.&lt;name&gt; (docs/INTERPLANETARY.md
    /// "The launch yards of the homes"). It stands at rest until somebody says otherwise; what is solid of it does not move.</summary>
    internal sealed record Part(string Name, Node3D Node, Transform3D Rest, Vector3 End)
    {
        /// <summary>0 at rest, 1 at the end of its way.</summary>
        internal void Go(float t) => Node.Transform = Rest.TranslatedLocal(End * t);
    }

    /// <summary>All of them, those of one name in the order of the zone's file.</summary>
    internal readonly List<Part> Parts = new();

    private sealed class Skin
    {
        internal readonly List<Vector3> At = new(), Up = new();
        internal readonly List<Vector2> Uv = new();
        internal readonly List<Color> Tint = new();
        internal readonly List<byte> Kind = new();
        internal readonly List<int> Index = new();
        internal readonly List<float> Cloth = new(); // what changes with the owner: KitMarks.cs
        internal readonly List<float> Going = new(); // of what turns: KitMoves.cs
    }

    private readonly AssetRegistry _assets;
    private readonly Dictionary<string, int> _sheets = new(); // by file name
    private ShaderMaterial[] _paints, _flags, _moving, _both;
    /// <summary>What of this town follows who holds the place and what it has in store.</summary>
    internal readonly KitFlags Flags = new();

    internal KitTown(AssetRegistry assets) => _assets = assets;

    // ---- models --------------------------------------------------------------------

    internal static JObject Header(byte[] file, out int body)
    {
        int n = BinaryPrimitives.ReadInt32LittleEndian(file.AsSpan(12));
        body = 20 + n + 8;
        return JObject.Parse(Encoding.UTF8.GetString(file, 20, n));
    }

    private static string SheetOf(JObject doc, JToken texture) =>
        texture == null ? null : Path.GetFileName((string)doc["images"][(int)doc["textures"][(int)texture["index"]]["source"]]["uri"]);

    private static ReadOnlySpan<T> Span<T>(byte[] file, JObject doc, int body, JToken accessor) where T : struct
    {
        JToken a = doc["accessors"][(int)accessor], v = doc["bufferViews"][(int)a["bufferView"]];
        int at = body + ((int?)v["byteOffset"] ?? 0) + ((int?)a["byteOffset"] ?? 0);
        return MemoryMarshal.Cast<byte, T>(file.AsSpan(at, (int)a["count"] * Marshal.SizeOf<T>()));
    }

    /// <summary>What of a model changes with the owner.</summary>
    internal static KitMarks Marks(string id, byte[] file, JObject doc, int body) => KitMarks.Of(doc, KitFlags.Is(id),
        part => Array.ConvertAll(Span<Vector3>(file, doc, body, part["attributes"]["POSITION"]).ToArray(), q => new Vector3(-q.X, q.Y, -q.Z)),
        part => Array.ConvertAll(Span<ushort>(file, doc, body, part["indices"]).ToArray(), i => (int)i));

    // The kit's models are one buffer of plain corners and no turned nodes (art/tools/bpy/frontier_kit.py).
    // They face -Z as every glTF does and are turned here, once, to stand as their solids do (Frame.ModelFlip).
    private Model Read(string id, byte[] file, JObject doc, int body)
    {
        ReadOnlySpan<T> Rows<T>(JToken accessor) where T : struct => Span<T>(file, doc, body, accessor);
        var low = new Vector3(1e9f, 1e9f, 1e9f);
        Vector3 high = -low;
        KitMarks marks = Marks(id, file, doc, body);
        var model = new Model { Flag = marks.Any };
        foreach (JToken node in doc["nodes"])
        {
            string called = (string)node["name"] ?? "";
            if (node["mesh"] == null)
            {
                float[] o = node["translation"]?.Select(v => (float)v).ToArray() ?? new float[3];
                var spot = new Vector3(-o[0], o[1], -o[2]);
                string[] said = called.Split('_');
                if (called.StartsWith("part.") && called.EndsWith(".end")) model.End = spot;
                else if (said.Length == 5 && said[0] == "light")
                    model.Lamps.Add((spot, new Color(said[2]), float.Parse(said[3], System.Globalization.CultureInfo.InvariantCulture), float.Parse(said[4], System.Globalization.CultureInfo.InvariantCulture)));
                continue;
            }
            if (called.StartsWith("part.")) model.Part = called[5..];
            Vector4 going = KitMoves.Going((string)node["name"]) ?? default;
            model.Moves |= going != default;
            var needs = KitMoves.Needs(going);
            model.Store |= needs.Store;
            (model.Raw, model.Supply) = (Math.Max(model.Raw, needs.Raw), Math.Max(model.Supply, needs.Supply));
            foreach (JToken part in doc["meshes"][(int)node["mesh"]]["primitives"])
            {
                if (marks.Gone.Contains(part)) continue; // the shader draws whose it is
                Vector4[] codes = marks.Corners.GetValueOrDefault(part);
                JToken m = doc["materials"][(int)part["material"]], pbr = m["pbrMetallicRoughness"];
                string mode = (string)m["alphaMode"];
                string finish = (string)m["name"];
                bool lake = LandPaint.Lake != null && KitMoves.IsLake(finish);
                Skin skin = model.Skins[lake ? 3 : mode == "BLEND" ? 2 : mode == "MASK" || marks.Squares.Contains(part) ? 1 : 0];
                float[] f = pbr["baseColorFactor"]?.Select(x => (float)x).ToArray() ?? new[] { 1f, 1, 1, 1 };
                float glow = m["emissiveFactor"] == null ? 0 : (float?)m["extensions"]?["KHR_materials_emissive_strength"]?["emissiveStrength"] ?? 1;
                string sheet = SheetOf(doc, pbr["baseColorTexture"]);
                // Roots, so that eight bits are enough for what is dark and for what glows a little.
                var tint = new Color(MathF.Sqrt(f[0]), MathF.Sqrt(f[1]), MathF.Sqrt(f[2]), f[3]);
                if (lake) tint = KitMoves.LakeDepth;
                byte B(float x) => (byte)Math.Clamp(x * 255 + .5f, 0, 255);
                byte layer = (byte)(sheet != null && _sheets.TryGetValue(sheet, out int k) ? k : KitMoves.Water(finish) ?? 0);
                byte metal = B((float?)pbr["metallicFactor"] ?? 1), rough = B((float?)pbr["roughnessFactor"] ?? 1), light = B(MathF.Sqrt(glow / 8));
                int start = skin.At.Count;
                foreach (Vector3 q in Rows<Vector3>(part["attributes"]["POSITION"]))
                {
                    var p = new Vector3(-q.X, q.Y, -q.Z);
                    skin.At.Add(p);
                    skin.Going.Add(going.X); skin.Going.Add(going.Y); skin.Going.Add(going.Z); skin.Going.Add(going.W);
                    if (model.Flag)
                    {
                        Vector4 code = codes?[skin.At.Count - 1 - start] ?? Vector4.Zero;
                        skin.Cloth.Add(code.X); skin.Cloth.Add(code.Y); skin.Cloth.Add(code.Z); skin.Cloth.Add(code.W);
                    }
                    low = low.Min(p);
                    high = high.Max(p);
                    skin.Tint.Add(tint);
                    skin.Kind.Add(layer); skin.Kind.Add(metal); skin.Kind.Add(rough); skin.Kind.Add(light);
                }
                foreach (Vector3 n in Rows<Vector3>(part["attributes"]["NORMAL"])) skin.Up.Add(new Vector3(-n.X, n.Y, -n.Z));
                foreach (Vector2 u in Rows<Vector2>(part["attributes"]["TEXCOORD_0"])) skin.Uv.Add(u);
                ReadOnlySpan<ushort> index = Rows<ushort>(part["indices"]);
                for (int i = 0; i < index.Length; i += 3) // Godot counts them the other way round
                {
                    if (!KitMarks.Shown(codes, index[i])) continue;
                    skin.Index.Add(start + index[i]); skin.Index.Add(start + index[i + 2]); skin.Index.Add(start + index[i + 1]);
                }
            }
        }
        model.Box = new Aabb(low, high - low);
        return model;
    }

    private void Build(Model model)
    {
        model.Mesh = new ArrayMesh();
        for (int i = 0; i < 4; i++)
        {
            Skin s = model.Skins[i];
            if (s.At.Count == 0) continue;
            var all = new Godot.Collections.Array();
            all.Resize((int)Mesh.ArrayType.Max);
            all[(int)Mesh.ArrayType.Vertex] = s.At.ToArray();
            all[(int)Mesh.ArrayType.Normal] = s.Up.ToArray();
            all[(int)Mesh.ArrayType.TexUV] = s.Uv.ToArray();
            all[(int)Mesh.ArrayType.Color] = s.Tint.ToArray();
            all[(int)Mesh.ArrayType.Custom0] = s.Kind.ToArray();
            all[(int)Mesh.ArrayType.Index] = s.Index.ToArray();
            Mesh.ArrayFormat more = 0;
            if (model.Flag)
            {
                all[(int)Mesh.ArrayType.Custom1] = s.Cloth.ToArray();
                more = (Mesh.ArrayFormat)((long)Mesh.ArrayCustomFormat.RgbaFloat << (int)Mesh.ArrayFormat.FormatCustom1Shift);
            }
            if (model.Moves)
            {
                all[(int)Mesh.ArrayType.Custom2] = s.Going.ToArray();
                more |= (Mesh.ArrayFormat)((long)Mesh.ArrayCustomFormat.RgbaFloat << (int)Mesh.ArrayFormat.FormatCustom2Shift);
            }
            model.Mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, all, flags: more);
            model.Mesh.SurfaceSetMaterial(model.Mesh.GetSurfaceCount() - 1, i == 3 ? LandPaint.Lake : (model.Flag ? model.Moves ? _both : _flags : model.Moves ? _moving : _paints)[i]);
            model.Skins[i] = null;
        }
    }

    // ---- sheets ----------------------------------------------------------------------

    private void LoadSheets(IEnumerable<string> names)
    {
        string[] files = new[] { "" }.Concat(names.Where(n => n != null).Distinct().OrderBy(n => n)).ToArray();
        for (int i = 1; i < files.Length; i++) _sheets[files[i]] = i;
        Texture2DArray Stack(string tail, int size, Color plain, bool normal)
        {
            var read = new Image[files.Length];
            Parallel.For(0, read.Length, i =>
            {
                string file = i == 0 ? "" : Path.Combine(_assets.Root, "tex", tail == "" ? files[i] : Path.GetFileNameWithoutExtension(files[i]) + tail + ".jpg");
                Image image = File.Exists(file) ? Image.LoadFromFile(file) : null;
                if (image == null || image.IsEmpty())
                {
                    if (i > 0 && tail == "") GD.PushWarning($"town: no sheet {file}");
                    image = Image.CreateEmpty(size, size, false, Image.Format.Rgba8);
                    image.Fill(plain);
                }
                if (image.GetWidth() != size || image.GetHeight() != size) image.Resize(size, size, Image.Interpolation.Lanczos);
                image.Convert(Image.Format.Rgba8);
                image.GenerateMipmaps(normal);
                if (!Look.Forward) image.CompressFromChannels(Image.CompressMode.S3Tc, Image.UsedChannels.Rgba); // one format for all, with alpha or without
                read[i] = image;
            });
            var stack = new Texture2DArray();
            stack.CreateFromImages(new Godot.Collections.Array<Image>(read));
            foreach (Image image in read) image.Dispose();
            return stack;
        }
        Texture2DArray skin = Stack("", 1024, Colors.White, false), relief = Stack("_n", 1024, new Color(.5f, .5f, 1), true), grain = Stack("_r", 512, Colors.White, false);
        string[] modes = { "cull_back", "cull_disabled", "cull_disabled, blend_mix, depth_draw_never" };
        string[] cuts = { "", "if(c.a<.4) discard;", "" };
        string[] ends = { "", "BACKLIGHT=ALBEDO*.35;", "ALPHA=min(1.,tint.a*c.a*shown);" };
        ShaderMaterial[] Paints(bool flag, bool moving = false) => Enumerable.Range(0, 3).Select(i =>
        {
            var m = new ShaderMaterial { Shader = new Shader { Code = KitMoves.Shade(KitFlags.Shade(Paint, flag), moving).Replace("HOW", modes[i]).Replace("CUT", cuts[i]).Replace("ALONE", i == 1 ? "else if(mark_of(f,q)>0.) discard;" : "").Replace("SIDE", i == 0 ? "1." : "(FRONT_FACING?1.:-1.)").Replace("END", ends[i]) } };
            m.SetShaderParameter("skin", skin);
            m.SetShaderParameter("relief", relief);
            m.SetShaderParameter("grain", grain);
            return m;
        }).ToArray();
        (_paints, _flags, _moving, _both) = (Paints(false), Paints(true), Paints(false, true), Paints(true, true));
    }

    // ---- the town ----------------------------------------------------------------------

    /// <summary>Every model once in each square of the map, near ones in full and far ones as their lod1.</summary>
    internal IEnumerable<int> Build(Node3D root, Prop[] props)
    {
        string[] ids = props.Select(p => p.Asset).Distinct().SelectMany(id => new[] { id, id + ".lod1" }).Where(_assets.Has).ToArray();
        var models = new Dictionary<string, Model>();
        Task work = Task.Run(() =>
        {
            var docs = ids.AsParallel().Select(id =>
            {
                byte[] file = File.ReadAllBytes(_assets.FileOf(id));
                JObject doc = Header(file, out int body);
                return (id, file, doc, body);
            }).ToArray();
            LoadSheets(docs.SelectMany(d => d.doc["materials"].Select(m => SheetOf(d.doc, m["pbrMetallicRoughness"]["baseColorTexture"]))));
            foreach (var (id, model) in docs.AsParallel().Select(d => (d.id, Read(d.id, d.file, d.doc, d.body))).ToArray()) models[id] = model;
        });
        Land.Track(work);
        while (!work.IsCompleted) yield return -1;
        work.GetAwaiter().GetResult();
        foreach (Model m in models.Values) { Build(m); yield return 50; }

        foreach (Prop p in props)
        {
            if (!models.TryGetValue(p.Asset, out Model m) || m.Part == null && m.Lamps.Count == 0) continue;
            var at = new Transform3D(Frame.BasisOf(new Quat(p.QuatX, p.QuatY, p.QuatZ, p.QuatW)), Frame.ToGodot(new Vec3(p.PosX, p.PosY, p.PosZ)));
            foreach (var (spot, hue, reach, power) in m.Lamps)
                root.AddChild(new OmniLight3D
                {
                    Position = at * spot, LightColor = hue, OmniRange = reach, LightEnergy = power, LightSpecular = .3f, ShadowEnabled = false,
                    DistanceFadeEnabled = true, DistanceFadeBegin = 90, DistanceFadeLength = 30,
                });
            if (m.Part == null) continue;
            var node = new MeshInstance3D { Name = $"part_{m.Part}_{Parts.Count(q => q.Name == m.Part) + 1}", Mesh = m.Mesh, Transform = at, VisibilityRangeEnd = 1200 };
            root.AddChild(node);
            Parts.Add(new Part(m.Part, node, at, m.End));
        }

        foreach (var stand in props.Where(p => !models.TryGetValue(p.Asset, out Model m) || m.Part == null).GroupBy(p => (p.Asset, Mathf.FloorToInt(p.PosX / Cell), Mathf.FloorToInt(p.PosY / Cell), Mathf.FloorToInt(p.PosZ / Cell))))
        {
            if (!models.TryGetValue(stand.Key.Asset, out Model near)) continue;
            Transform3D[] spots = stand.Select(p => new Transform3D(Frame.BasisOf(new Quat(p.QuatX, p.QuatY, p.QuatZ, p.QuatW)), Frame.ToGodot(new Vec3(p.PosX, p.PosY, p.PosZ)))).ToArray();
            Vector3 middle = spots.Aggregate(Vector3.Zero, (a, t) => a + t.Origin) / spots.Length;
            float[] Rows(Model model)
            {
                bool flag = model.Flag || model.Store;
                Color built = KitFlags.Built(stand.Key.Asset, model.Flag, model.Raw, model.Supply);
                int n = flag ? 16 : 12;
                var rows = new float[spots.Length * n];
                for (int i = 0; i < spots.Length; i++)
                {
                    Basis b = spots[i].Basis;
                    Vector3 o = spots[i].Origin - middle;
                    for (int k = 0; k < 3; k++)
                    {
                        rows[i * n + k * 4] = b.X[k]; rows[i * n + k * 4 + 1] = b.Y[k]; rows[i * n + k * 4 + 2] = b.Z[k]; rows[i * n + k * 4 + 3] = o[k];
                    }
                    if (flag) (rows[i * n + 12], rows[i * n + 13], rows[i * n + 14], rows[i * n + 15]) = (built.R, built.G, built.B, built.A);
                }
                return rows;
            }
            float size = near.Box.Size.Length();
            float sight = Mathf.Clamp(size * 130, 180, 2600), full = Mathf.Min(sight, 95 + 3 * size);
            Model far = models.GetValueOrDefault(stand.Key.Asset + ".lod1");
            void Stand(Model model, float from, float to)
            {
                var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = model.Flag || model.Store, Mesh = model.Mesh, InstanceCount = spots.Length, Buffer = Rows(model) };
                if ((model.Flag || model.Store) && !stand.Key.Asset.Contains(".wild.")) Flags.Stand(many, spots, stand.Key.Asset, model.Flag, model.Store, model.Raw, model.Supply);
                root.AddChild(new MultiMeshInstance3D
                {
                    Multimesh = many, Position = middle, VisibilityRangeBegin = from, VisibilityRangeEnd = to,
                    VisibilityRangeBeginMargin = from > 0 ? 4 : 0, VisibilityRangeEndMargin = 4,
                    CastShadow = near.Box.Size.Y < .5f ? GeometryInstance3D.ShadowCastingSetting.Off : GeometryInstance3D.ShadowCastingSetting.On,
                });
            }
            Stand(near, 0, far == null ? sight : full);
            // Both margins are a hold: who arrives inside them would see neither, so the far one starts that much sooner.
            if (far != null) Stand(far, full - 8, sight);
            yield return 60;
        }
    }
}
