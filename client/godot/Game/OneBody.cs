// A dressed person as one thing to draw. Somebody in a town wears some thirty
// parts with as many paints: each is drawn on its own, again for every part of
// the sun's shadow, and each garment has a skeleton of its own to be moved. From
// where nobody can tell a seam any more all of it is one mesh on the body's own
// skeleton, its paints put into the corners. Closer the parts are drawn as they
// are, and the one mesh casts the shadow for them.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using Godot;

namespace SpaceAdventure.Game;

internal sealed class OneBody
{
    internal const float From = 30, Back = 26; // metres off, for an eye without a scope
    private const float Coarse = .012f;        // metres the far mesh may be off: a quarter of a pixel at From
    private const string Apart = "sa_apart";   // what a body holds up and puts away is not part of it

    /// <summary>What somebody of one look is drawn with, shared by all who look like that.</summary>
    private sealed class Look_
    {
        internal Task<Made> Work;
        internal ArrayMesh Mesh;
        internal bool Failed;
    }

    private sealed class Made
    {
        internal Godot.Collections.Array Far;
        internal Godot.Collections.Dictionary Lods;
        internal int Had, Left;
    }

    /// <summary>The corners of one surface.</summary>
    private sealed class Raw
    {
        internal Func<Godot.Collections.Array> Of; // still to be read from here
        internal Vector3[] At, Up;
        internal Vector2[] Uv;
        internal Color[] Tint;
        internal int[] Bones, Index;
        internal float[] Weights;
    }

    private sealed class Pixels
    {
        internal Func<Image> Of;
        private float[] _all; // four each, linear
        private readonly float[] _means = new float[3];
        private int _w, _h;

        internal void Ready()
        {
            lock (this)
            {
                if (_all != null) return;
                using Image small = Of() ?? throw new System.IO.InvalidDataException("a picture cannot be read");
                if (small.IsCompressed()) small.Decompress();
                small.ClearMipmaps();
                small.Convert(Image.Format.Rgba8);
                if (small.GetWidth() > 128 || small.GetHeight() > 128) small.Resize(Math.Min(128, small.GetWidth()), Math.Min(128, small.GetHeight()), Image.Interpolation.Trilinear);
                (_w, _h) = (small.GetWidth(), small.GetHeight());
                byte[] from = small.GetData();
                for (int i = 0; i < from.Length; i++) if (i % 4 < 3) _means[i % 4] += from[i] / 255f / (_w * _h);
                var all = new float[from.Length];
                for (int i = 0; i < all.Length; i++) all[i] = i % 4 == 3 ? from[i] / 255f : Linear(from[i] / 255f);
                _all = all;
            }
        }

        internal Color At(Vector2 uv)
        {
            int x = (int)((uv.X - MathF.Floor(uv.X)) * _w) % _w, y = (int)((uv.Y - MathF.Floor(uv.Y)) * _h) % _h, i = 4 * (y * _w + x);
            return new Color(_all[i], _all[i + 1], _all[i + 2], _all[i + 3]);
        }

        /// <summary>Of a sheet that holds numbers and no colours.</summary>
        internal float Mean(int channel) => _means[channel];
    }

    /// <summary>What a surface is painted with, as far as it can be seen from afar.</summary>
    private sealed class Paint
    {
        internal Color Albedo = Colors.White, Skin; // linear
        internal bool Corners, Encoded, Both, Cloth, Pants;
        internal Pixels Sheet, Metals, Roughs;
        internal int MetalOf, RoughOf;
        internal float Metal, Rough = 1, Shine = .5f, Glow;

        internal string Key => $"{Albedo.ToHtml()}{Skin.ToHtml()}{Corners}{Encoded}{Both}{Cloth}{Pants}{Metal:F2} {Rough:F2} {Shine:F2} {Glow:F2} {Sheet?.GetHashCode()} {Metals?.GetHashCode()} {Roughs?.GetHashCode()};";
    }

    private sealed class Part
    {
        internal Raw Raw;
        internal Paint Paint;
        internal int[] Bone;         // of the body's skeleton, by the part's own number; one for a part that hangs on a bone
        internal Transform3D[] Lay;  // by the same number: from the part to where it lies on the body at rest
    }

    private static readonly Dictionary<string, Look_> Looks = new();
    private static readonly Dictionary<(Mesh, string kind, int), Raw> Raws = new();
    private static readonly Dictionary<Texture2D, Pixels> Sheets = new();
    private static readonly Dictionary<(Skin, string), (int[] bone, Transform3D[] lay)> Skins = new();
    private static readonly Dictionary<string, Dictionary<string, int>> Bones = new(); // of a body, by name
    private static ShaderMaterial _paint;
    private static ulong _asked;
    private static int _busy;

    private readonly EntityView _view;
    private readonly List<MeshInstance3D> _parts = new();
    private readonly HashSet<MeshInstance3D> _all = new();
    private IEnumerator<bool> _reading;
    private Look_ _look;
    private MeshInstance3D _far, _shade;
    private bool _away;

    private OneBody(EntityView view) => _view = view;

    /// <summary>Its one mesh is there, and casts what shadow the person has.</summary>
    internal bool Casts => _shade != null;
    internal bool Away => _away;
    internal bool Has(MeshInstance3D part) => _all.Contains(part);
    internal bool Whole(MeshInstance3D part) => part == _far || part == _shade;

    /// <summary>Each frame somebody is in range: d as an eye without a scope would have it.</summary>
    internal static void Step(EntityView view, float d, int step)
    {
        if (!Headless.HasValue) Headless = DisplayServer.GetName() == "headless";
        if (Headless.Value || view.Type is not (Net.EntityType.Npc or Net.EntityType.Player)) return;
        OneBody one = view.One ??= new OneBody(view);
        if (one._far == null)
        {
            if (Off) return;
            ulong start = Time.GetTicksUsec();
            bool ready = one.Ready();
            float took = (Time.GetTicksUsec() - start) / 1000f;
            if (took > .01f) { Spent += took; Steps++; }
            if (took > Longest) (Longest, LongestAt) = (took, $"{view.Label} {(ready ? "stands" : one._look == null ? "read " + one._parts.Count : "meshed")}");
            if (!ready) return;
        }
        bool away = Always ?? d > (one._away ? Back : From);
        if (away != one._away) one.Send(away);
        var casts = step < 3 ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off;
        if (away && one._far.CastShadow != casts) one._far.CastShadow = casts;
    }

    private static bool? Headless;

    // For the playtest's `perf` and `whole` commands.
    internal static bool Off;
    internal static bool? Always;
    internal static float Spent, Longest;
    internal static int Steps;
    internal static string LongestAt = "";

    /// <summary>Before it puts on or takes off something: the parts are drawn again, until there is a mesh of the new look.</summary>
    internal void Undo()
    {
        if (_away) Send(false);
        foreach (MeshInstance3D m in new[] { _far, _shade }) if (m != null && GodotObject.IsInstanceValid(m)) { m.GetParent()?.RemoveChild(m); m.QueueFree(); }
        _far = _shade = null;
        _look = null;
        _reading = null;
        _parts.Clear();
        _all.Clear();
        _view.Thin = -1;
    }

    /// <summary>In a seat somebody is drawn as their parts, however far off.</summary>
    internal void Near()
    {
        if (_away) Send(false);
    }

    private void Send(bool away)
    {
        _away = away;
        foreach (MeshInstance3D part in _parts) if (GodotObject.IsInstanceValid(part)) part.Visible = !away;
        // Their garments' skeletons rest meanwhile.
        foreach (Node3D worn in _view.WornNodes.Values)
        {
            if (!GodotObject.IsInstanceValid(worn)) continue;
            worn.Visible = !away;
            worn.ProcessMode = away ? Node.ProcessModeEnum.Disabled : Node.ProcessModeEnum.Inherit;
        }
        _far.Visible = away;
        _shade.Visible = !away;
        _view.Owed = Mathf.Max(_view.Owed, away ? 0 : 1); // and catch up at once
    }

    // ---- making it -----------------------------------------------------------------

    // A little of it each frame, of one person at a time.
    private bool Ready()
    {
        if (_look == null)
        {
            if (_asked == Engine.GetProcessFrames()) return false;
            _asked = Engine.GetProcessFrames();
            _reading ??= Read();
            ulong start = Time.GetTicksUsec();
            while (_look == null)
                if (!_reading.MoveNext() || !_reading.Current || Time.GetTicksUsec() - start > 700) break;
            if (_look == null) return false;
        }
        if (_look.Failed) return false;
        if (_look.Mesh == null)
        {
            if (!_look.Work.IsCompleted || _asked == Engine.GetProcessFrames()) return false;
            _asked = Engine.GetProcessFrames();
            Task<Made> work = _look.Work;
            _look.Work = null;
            if (!work.IsCompletedSuccessfully || work.Result == null)
            {
                _look.Failed = true;
                GD.PushWarning($"one body: {_view.Label}: {work.Exception?.GetBaseException().Message ?? "nothing to draw"}");
                return false;
            }
            Made made = work.Result;
            _look.Mesh = new ArrayMesh();
            _look.Mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, made.Far, null, made.Lods);
            _look.Mesh.SurfaceSetMaterial(0, _paint ??= Shade());
        }
        Skeleton3D rig = Rig(_view);
        if (rig == null) return false;
        Skin skin = Common(rig);
        // Where any pose of it can reach, so that nobody has to ask its bones.
        var room = new Aabb(new(-1.7f, -.6f, -1.7f), new(3.4f, 3.2f, 3.4f));
        MeshInstance3D Stand(string name, Mesh mesh, GeometryInstance3D.ShadowCastingSetting casts)
        {
            var m = new MeshInstance3D { Name = name, Mesh = mesh, Skin = skin, Skeleton = "..", CustomAabb = room, CastShadow = casts, Visible = false };
            rig.AddChild(m);
            return m;
        }
        _far = Stand("whole", _look.Mesh, GeometryInstance3D.ShadowCastingSetting.On);
        _shade = Stand("shade", _look.Mesh, GeometryInstance3D.ShadowCastingSetting.ShadowsOnly);
        _shade.Visible = true;
        _view.Thin = -1;
        return true;
    }

    private static Skeleton3D Rig(EntityView view) => AssetRegistry.Descendants<Skeleton3D>(view.Model).FirstOrDefault();

    // The body's own, when it knows every bone; its meshes keep that one posed anyway.
    private static readonly Dictionary<string, Skin> Commons = new();
    private static Skin Common(Skeleton3D rig)
    {
        string key = $"{rig.GetBoneCount()} {rig.GetBoneGlobalRest(rig.GetBoneCount() - 1)} {rig.GetBoneGlobalRest(rig.GetBoneCount() / 2)}";
        if (Commons.TryGetValue(key, out Skin skin)) return skin;
        skin = new Skin();
        for (int i = 0; i < rig.GetBoneCount(); i++) skin.AddBind(i, rig.GetBoneGlobalRest(i).AffineInverse());
        return Commons[key] = skin;
    }

    private IEnumerator<bool> Read()
    {
        Skeleton3D rig = Rig(_view);
        if (rig == null) { _look = new Look_ { Failed = true }; yield break; }
        var parts = new List<Part>();
        string who = (string)_view.Model.GetMeta("asset", "");
        var key = new StringBuilder(who);
        if (!Bones.TryGetValue(who, out var bones))
        {
            Bones[who] = bones = new();
            for (int i = 0; i < rig.GetBoneCount(); i++) bones.TryAdd(rig.GetBoneName(i), i);
            for (int i = 0; i < rig.GetBoneCount(); i++) bones.TryAdd(BoneMirror.Canon(rig.GetBoneName(i)), i);
            yield return true;
        }
        var found = new List<MeshInstance3D>();
        // BoneMirror.Find, asked once: the names are the generator's.
        int Bone(string name) => bones.TryGetValue(name, out int b) || bones.TryGetValue(BoneMirror.Canon(name), out b) ? b : -1;
        void Walk(Node at)
        {
            if (at == _view.Held || at is Node3D { Visible: false } && at != _view.Model || at.HasMeta(Apart)) return;
            if (at is MeshInstance3D { Mesh: not null } m && m != _far && m != _shade) found.Add(m);
            foreach (Node kid in at.GetChildren()) Walk(kid);
        }
        Walk(_view.Model);
        foreach (MeshInstance3D m in found)
        {
            Mesh mesh = m.Mesh;
            string kind = mesh is not PrimitiveMesh plain ? null : $"{plain.GetType().Name}{plain.GetAabb().Size}{(plain is CylinderMesh c ? c.TopRadius / c.BottomRadius : 0)}";
            int[] bone;
            Transform3D[] lay;
            if (m.Skin != null && m.GetNodeOrNull(m.Skeleton) is Skeleton3D own)
            {
                if (!Same(In(_view.Model, rig).AffineInverse() * In(_view.Model, own))) { Fail($"{m.Name} lies elsewhere"); yield break; }
                if (!Skins.TryGetValue((m.Skin, who), out var known))
                {
                    int n = m.Skin.GetBindCount();
                    known = (new int[n], new Transform3D[n]);
                    for (int i = 0; i < n; i++)
                    {
                        string name = m.Skin.GetBindName(i);
                        int mine = name != "" ? own.FindBone(name) : m.Skin.GetBindBone(i);
                        int b = mine < 0 ? -1 : own == rig ? mine : Bone(own.GetBoneName(mine));
                        known.bone[i] = Math.Max(b, 0);
                        known.lay[i] = b < 0 ? Transform3D.Identity : rig.GetBoneGlobalRest(b) * m.Skin.GetBindPose(i);
                    }
                    Skins[(m.Skin, who)] = known;
                    yield return true;
                }
                (bone, lay) = known;
            }
            else
            {
                BoneAttachment3D mount = null;
                for (Node n = m; n != null && n != rig; n = n.GetParent()) if (n is BoneAttachment3D b) { mount = b; break; }
                if (mount == null || mount.GetParent() != rig || mount.BoneIdx < 0) continue; // it stays a thing of its own
                bone = new[] { mount.BoneIdx };
                lay = new[] { rig.GetBoneGlobalRest(mount.BoneIdx) * In(mount, m) };
            }
            _parts.Add(m);
            _all.Add(m);
            for (int i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                Paint paint = PaintOf(m.GetActiveMaterial(i));
                if (paint == null)
                {
                    if (m.GetActiveMaterial(i) is ShaderMaterial { Shader: { } shader } && shader.Code.Contains("POSITION = vec4(2.0")) continue; // Entities' Hidden
                    Fail($"{m.Name}/{i} has a paint of its own");
                    yield break;
                }
                bool fresh = false;
                Raw raw;
                if (AssetRegistry.Source(mesh, i) is { } source) raw = new Raw { Of = source };
                else if (Shape(mesh) is { } shape) raw = shape;
                else if (!Raws.TryGetValue((kind == null ? mesh : null, kind, i), out raw))
                {
                    // Asked of the graphics card, which may take three hundred milliseconds.
                    while (!AssetRegistry.Quiet) yield return false;
                    ulong start = Time.GetTicksUsec();
                    Raws[(kind == null ? mesh : null, kind, i)] = raw = RawOf(mesh.SurfaceGetArrays(i));
                    GD.Print($"one body: {m.Name}/{i} {kind} of {who} asked of the card, {(Time.GetTicksUsec() - start) / 1000f:F1} ms");
                    fresh = true;
                }
                parts.Add(new Part { Raw = raw, Paint = paint, Bone = bone, Lay = lay });
                key.Append(kind ?? mesh.GetInstanceId().ToString()).Append('/').Append(i).Append(paint.Key);
                if (bone.Length == 1) key.Append(bone[0]).Append(lay[0].Origin);
                if (fresh) yield return true;
            }
            yield return true;
        }
        string id = key.ToString();
        if (!Looks.TryGetValue(id, out Look_ look))
        {
            while (_busy > 1) yield return false;
            System.Threading.Interlocked.Increment(ref _busy);
            Part[] all = parts.ToArray();
            look = Looks[id] = new Look_ { Work = Task.Run(() => { try { return Make(all); } finally { System.Threading.Interlocked.Decrement(ref _busy); } }) };
            Land.Track(look.Work);
        }
        _look = look;
    }

    // The plain shapes, made here: the engine's own would have to be asked of the graphics card.
    private static Raw Shape(Mesh mesh)
    {
        var at = new List<Vector3>();
        var up = new List<Vector3>();
        var index = new List<int>();
        // Turned round the upright axis: by its half section from the bottom up, a pair with the way each end faces.
        void Turn(int n, IEnumerable<(Vector2 a, Vector2 b, Vector2 up, Vector2 upB)> section)
        {
            foreach (var (a, b, ua, ub) in section)
            {
                int first = at.Count;
                for (int i = 0; i <= n; i++)
                {
                    float x = MathF.Sin(MathF.Tau * i / n), z = MathF.Cos(MathF.Tau * i / n);
                    at.Add(new(a.X * x, a.Y, a.X * z)); up.Add(new(ua.X * x, ua.Y, ua.X * z));
                    at.Add(new(b.X * x, b.Y, b.X * z)); up.Add(new(ub.X * x, ub.Y, ub.X * z));
                    if (i == n) break;
                    int k = first + 2 * i;
                    index.AddRange(new[] { k, k + 1, k + 2, k + 2, k + 1, k + 3 });
                }
            }
        }
        IEnumerable<(Vector2, Vector2, Vector2, Vector2)> Arc(Vector2 middle, Vector2 size, float from, float to, int steps)
        {
            Vector2 On(int i) => Vector2.FromAngle(Mathf.Lerp(from, to, (float)i / steps));
            for (int i = 0; i < steps; i++) yield return (middle + On(i) * size, middle + On(i + 1) * size, (On(i) / size).Normalized(), (On(i + 1) / size).Normalized());
        }
        switch (mesh)
        {
            case Godot.BoxMesh b:
                foreach (var (u, v) in new[] { (Vector3.Right, Vector3.Up), (Vector3.Up, Vector3.Back), (Vector3.Back, Vector3.Right), (Vector3.Up, Vector3.Right), (Vector3.Back, Vector3.Up), (Vector3.Right, Vector3.Back) })
                {
                    Vector3 way = u.Cross(v);
                    int k = at.Count;
                    foreach (var (x, y) in new[] { (-1, -1), (1, -1), (1, 1), (-1, 1) }) { at.Add((way + u * x + v * y) * b.Size / 2); up.Add(way); }
                    index.AddRange(new[] { k, k + 2, k + 1, k, k + 3, k + 2 }); // clockwise is the front
                }
                break;
            case CylinderMesh c:
                float h = c.Height / 2;
                Vector2 side = new Vector2(c.Height, c.BottomRadius - c.TopRadius).Normalized();
                Turn(c.RadialSegments, new[] { (new Vector2(0, -h), new Vector2(c.BottomRadius, -h), Vector2.Up, Vector2.Up), (new(c.BottomRadius, -h), new(c.TopRadius, h), side, side), (new(c.TopRadius, h), new(0, h), Vector2.Down, Vector2.Down) });
                break;
            case SphereMesh { IsHemisphere: false } s: Turn(s.RadialSegments, Arc(Vector2.Zero, new(s.Radius, s.Height / 2), -MathF.PI / 2, MathF.PI / 2, s.Rings + 1)); break;
            case TorusMesh t:
                float thick = (t.OuterRadius - t.InnerRadius) / 2;
                Turn(t.Rings, Arc(new(t.InnerRadius + thick, 0), new(thick, thick), 0, MathF.Tau, t.RingSegments));
                break;
            default: return null;
        }
        return new Raw { At = at.ToArray(), Up = up.ToArray(), Index = index.ToArray() };
    }

    /// <summary>The shapes above are as large as the engine's and face outward; null, or the first that does not.</summary>
    internal static string ShapesWrong()
    {
        foreach (PrimitiveMesh mesh in new PrimitiveMesh[] { new Godot.BoxMesh { Size = new(.1f, .2f, .3f) }, new CylinderMesh { TopRadius = .2f, BottomRadius = .3f, Height = .5f, RadialSegments = 24 },
                     new SphereMesh { Radius = .05f, Height = .1f, RadialSegments = 12, Rings = 5 }, new TorusMesh { InnerRadius = .06f, OuterRadius = .1f, Rings = 24, RingSegments = 8 } })
        {
            Raw r = Shape(mesh);
            var box = new Aabb(r.At[0], Vector3.Zero);
            foreach (Vector3 p in r.At) box = box.Expand(p);
            Aabb real = mesh.GetAabb();
            if ((box.Position - real.Position).Length() > .002f || (box.End - real.End).Length() > .002f) return $"{mesh.GetType().Name} is {box}, not {real}";
            for (int i = 0; i < r.Index.Length; i += 3)
            {
                var (a, b, c) = (r.At[r.Index[i]], r.At[r.Index[i + 1]], r.At[r.Index[i + 2]]);
                Vector3 way = (c - a).Cross(b - a);
                if (way.Length() > 1e-9f && way.Dot(r.Up[r.Index[i]]) <= 0) return $"{mesh.GetType().Name} is inside out at {i}";
            }
        }
        return null;
    }

    /// <summary>For the selftest: makes a person's mesh at once; how many triangles they had, how many are left, and how large it is.</summary>
    internal static (int had, int left, Aabb box) Try(EntityView view)
    {
        var one = new OneBody(view);
        for (IEnumerator<bool> read = one.Read(); one._look == null && read.MoveNext();) { }
        if (one._look?.Work?.Result is not { } made) return default;
        var at = made.Far[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var box = new Aabb(at[0], Vector3.Zero);
        foreach (Vector3 p in at) box = box.Expand(p);
        return (made.Had, made.Left, box);
    }

    private void Fail(string why)
    {
        _look = new Look_ { Failed = true };
        GD.PushWarning($"one body: {_view.Label}: {why}");
    }

    // Where a node is in one above it.
    private static Transform3D In(Node top, Node3D at)
    {
        Transform3D t = at.Transform;
        for (Node n = at.GetParent(); n != null && n != top; n = n.GetParent()) if (n is Node3D up) t = up.Transform * t;
        return t;
    }

    private static bool Same(Transform3D t) =>
        t.Origin.Length() < .004f && (t.Basis.X - Vector3.Right).Length() + (t.Basis.Y - Vector3.Up).Length() + (t.Basis.Z - Vector3.Back).Length() < .004f;

    private static Raw RawOf(Godot.Collections.Array a)
    {
        T Of<[MustBeVariant] T>(Mesh.ArrayType what) where T : class => a[(int)what].VariantType == Variant.Type.Nil ? null : a[(int)what].As<T>();
        return new Raw
        {
            At = Of<Vector3[]>(Mesh.ArrayType.Vertex), Up = Of<Vector3[]>(Mesh.ArrayType.Normal), Uv = Of<Vector2[]>(Mesh.ArrayType.TexUV), Tint = Of<Color[]>(Mesh.ArrayType.Color),
            Bones = Of<int[]>(Mesh.ArrayType.Bones), Weights = Of<float[]>(Mesh.ArrayType.Weights), Index = Of<int[]>(Mesh.ArrayType.Index),
        };
    }

    private static readonly Dictionary<string, Pixels> Files = new();

    private static Pixels SheetOf(Texture2D of)
    {
        if (of == null) return null;
        if (Sheets.TryGetValue(of, out Pixels p)) return p;
        var (file, read) = AssetRegistry.Source(of);
        if (file != null && Files.TryGetValue(file, out p)) return Sheets[of] = p;
        ulong start = Time.GetTicksUsec();
        if (read == null && of.GetImage() is { } image && !image.IsEmpty())
        {
            read = () => (Image)image.Duplicate();
            GD.Print($"one body: a picture {of.GetSize()} {of.ResourcePath} {of.ResourceName} asked of the card, {(Time.GetTicksUsec() - start) / 1000f:F1} ms");
        }
        p = Sheets[of] = read == null ? null : new Pixels { Of = read };
        if (file != null) Files[file] = p;
        return p;
    }

    private static Paint PaintOf(Material m)
    {
        if (m is BaseMaterial3D b)
            return new Paint
            {
                Albedo = b.AlbedoColor.SrgbToLinear(), Sheet = SheetOf(b.AlbedoTexture), Corners = b.VertexColorUseAsAlbedo, Encoded = b.VertexColorIsSrgb,
                Metal = b.Metallic, Metals = b.Metallic > 0 ? SheetOf(b.MetallicTexture) : null, MetalOf = Math.Min((int)b.MetallicTextureChannel, 2),
                Rough = b.Roughness, Roughs = SheetOf(b.RoughnessTexture), RoughOf = Math.Min((int)b.RoughnessTextureChannel, 2),
                Shine = b.SpecularMode == BaseMaterial3D.SpecularModeEnum.Disabled ? 0 : b.MetallicSpecular,
                Glow = b.EmissionEnabled ? b.EmissionEnergyMultiplier * Mathf.Max(b.Emission.R, Mathf.Max(b.Emission.G, b.Emission.B)) : 0,
                Both = b.CullMode == BaseMaterial3D.CullModeEnum.Disabled,
            };
        if (m is ShaderMaterial s && s.GetShaderParameter("pants") is { VariantType: Variant.Type.Bool } pants) // HavenWorkwear's cloth
        {
            Color C(string name) { Vector4 v = s.GetShaderParameter(name).AsVector4(); return new Color(v.X, v.Y, v.Z).SrgbToLinear(); }
            return new Paint { Cloth = true, Pants = pants.AsBool(), Albedo = C("base"), Skin = C("skin"), Rough = .85f };
        }
        return null;
    }

    private static float Linear(float c) => c <= .04045f ? c / 12.92f : MathF.Pow((c + .055f) / 1.055f, 2.4f);

    // On a worker.
    private static Made Make(Part[] parts)
    {
        foreach (Part p in parts) if (p.Raw.Of != null) p.Raw = RawOf(p.Raw.Of());
        int corners = parts.Sum(p => p.Raw.At.Length), n = 0;
        if (corners == 0) return null;
        var at = new Vector3[corners];
        var up = new Vector3[corners];
        var tint = new Color[corners];
        var how = new byte[corners * 4];
        var bones = new int[corners * 4];
        var weights = new float[corners * 4];
        var index = new List<int>();
        byte B(float x) => (byte)Math.Clamp(x * 255 + .5f, 0, 255);
        foreach (Part p in parts)
        {
            Raw r = p.Raw;
            Paint q = p.Paint;
            q.Sheet?.Ready(); q.Metals?.Ready(); q.Roughs?.Ready();
            float metal = q.Metal * (q.Metals?.Mean(q.MetalOf) ?? 1), rough = q.Rough * (q.Roughs?.Mean(q.RoughOf) ?? 1);
            byte m = B(metal), o = B(rough), s = B(q.Shine), g = B(MathF.Sqrt(q.Glow / 8));
            int each = r.Bones == null || r.Bones.Length == 0 ? 0 : r.Bones.Length / r.At.Length;
            Basis[] turn = Array.ConvertAll(p.Lay, l => l.Basis.Inverse().Transposed());
            for (int v = 0; v < r.At.Length; v++)
            {
                int to = n + v;
                Vector3 a = Vector3.Zero, u = Vector3.Zero, normal = r.Up?[v] ?? Vector3.Up;
                if (each == 0)
                {
                    a = p.Lay[0] * r.At[v];
                    u = turn[0] * normal;
                    bones[4 * to] = p.Bone[0];
                    weights[4 * to] = 1;
                }
                else
                {
                    float sum = 0;
                    for (int k = 0; k < each; k++) // the first four are the heaviest
                    {
                        int b = r.Bones[v * each + k];
                        float w = r.Weights[v * each + k];
                        if (w <= 0 || b >= p.Lay.Length) continue;
                        a += p.Lay[b] * r.At[v] * w;
                        u += turn[b] * normal * w;
                        sum += w;
                        if (k < 4) (bones[4 * to + k], weights[4 * to + k]) = (p.Bone[b], w);
                    }
                    if (sum > 0) a /= sum;
                    float four = weights[4 * to] + weights[4 * to + 1] + weights[4 * to + 2] + weights[4 * to + 3];
                    if (four > 0) for (int k = 0; k < 4; k++) weights[4 * to + k] /= four;
                }
                at[to] = a;
                up[to] = u.Normalized();
                Color c = q.Albedo;
                Vector2 uv = r.Uv?[v] ?? Vector2.Zero;
                if (q.Cloth) c = q.Pants || uv.X > 0 ? c : q.Skin;
                if (q.Sheet != null) c *= q.Sheet.At(uv);
                if (q.Corners && r.Tint != null) c *= q.Encoded ? r.Tint[v].SrgbToLinear() : r.Tint[v];
                tint[to] = new Color(c.R, c.G, c.B).LinearToSrgb().Clamp();
                (how[4 * to], how[4 * to + 1], how[4 * to + 2], how[4 * to + 3]) = (m, o, s, g);
            }
            int first = index.Count;
            if (r.Index != null) foreach (int i in r.Index) index.Add(n + i);
            else for (int i = 0; i < r.At.Length; i++) index.Add(n + i);
            if (q.Both) for (int i = first, end = index.Count; i < end; i += 3) { index.Add(index[i]); index.Add(index[i + 2]); index.Add(index[i + 1]); }
            n += r.At.Length;
        }
        int had = index.Count / 3;
        int[] whole = Weld(index, at, up, tint, how);
        static Godot.Collections.Array Slots() { var a = new Godot.Collections.Array(); a.Resize((int)Mesh.ArrayType.Max); return a; }
        var made = new Made { Had = had };
        var full = Slots();
        full[(int)Mesh.ArrayType.Vertex] = at;
        full[(int)Mesh.ArrayType.Normal] = up;
        full[(int)Mesh.ArrayType.Color] = tint;
        full[(int)Mesh.ArrayType.Bones] = bones;
        full[(int)Mesh.ArrayType.Weights] = weights;
        full[(int)Mesh.ArrayType.Index] = whole;
        var levels = new List<(float off, int[] index)>();
        using (var mesh = new ImporterMesh())
        {
            mesh.AddSurface(Mesh.PrimitiveType.Triangles, full);
            mesh.GenerateLods(60, 0, new Godot.Collections.Array());
            for (int i = 0; i < mesh.GetSurfaceLodCount(0); i++) levels.Add((mesh.GetSurfaceLodSize(0, i), mesh.GetSurfaceLodIndices(0, i)));
        }
        int near = levels.FindLastIndex(l => l.off <= Coarse);
        int[] top = near < 0 ? whole : levels[near].index;
        var kept = levels.Skip(near + 1).ToArray();
        // Only the corners that are left.
        var where = new int[corners];
        int count = 0;
        foreach (int i in top.Concat(kept.SelectMany(l => l.index))) if (where[i] == 0) where[i] = ++count;
        T[] Few<T>(T[] from, int each)
        {
            var few = new T[count * each];
            for (int i = 0; i < corners; i++) if (where[i] > 0) Array.Copy(from, i * each, few, (where[i] - 1) * each, each);
            return few;
        }
        int[] Again(int[] old) => Array.ConvertAll(old, i => where[i] - 1);
        made.Left = top.Length / 3;
        made.Far = Slots();
        made.Far[(int)Mesh.ArrayType.Vertex] = Few(at, 1);
        made.Far[(int)Mesh.ArrayType.Normal] = Few(up, 1);
        made.Far[(int)Mesh.ArrayType.Color] = Few(tint, 1);
        made.Far[(int)Mesh.ArrayType.Custom0] = Few(how, 4);
        made.Far[(int)Mesh.ArrayType.Bones] = Few(bones, 4);
        made.Far[(int)Mesh.ArrayType.Weights] = Few(weights, 4);
        made.Far[(int)Mesh.ArrayType.Index] = Again(top);
        made.Lods = new Godot.Collections.Dictionary();
        foreach (var (off, less) in kept) made.Lods[off] = Again(less);
        return made;
    }

    // The corners of one place and one paint are one: there are no sheets left that need them apart,
    // and only what hangs together can be made simpler.
    private static int[] Weld(List<int> index, Vector3[] at, Vector3[] up, Color[] tint, byte[] how)
    {
        var first = new Dictionary<(Vector3I, int, int), int>(at.Length);
        var next = new int[at.Length]; // another at the same place that faces elsewhere
        var to = new int[at.Length];
        var way = (Vector3[])up.Clone();
        Array.Fill(next, -1);
        for (int i = 0; i < at.Length; i++)
        {
            int tone = (int)(tint[i].R * 31) << 10 | (int)(tint[i].G * 31) << 5 | (int)(tint[i].B * 31);
            var key = ((Vector3I)(at[i] * 5000).Round(), tone, BitConverter.ToInt32(how, i * 4));
            to[i] = i;
            if (!first.TryGetValue(key, out int j)) { first[key] = i; continue; }
            for (; ; j = next[j])
            {
                if (way[j].Dot(up[i]) > .5f) { to[i] = j; up[j] += up[i]; break; }
                if (next[j] < 0) { next[j] = i; break; }
            }
        }
        for (int i = 0; i < up.Length; i++) up[i] = up[i].Normalized();
        var left = new List<int>(index.Count);
        for (int i = 0; i + 2 < index.Count; i += 3)
        {
            int a = to[index[i]], b = to[index[i + 1]], c = to[index[i + 2]];
            if (a != b && b != c && a != c) { left.Add(a); left.Add(b); left.Add(c); }
        }
        return left.ToArray();
    }

    private static ShaderMaterial Shade() => new()
    {
        Shader = new Shader
        {
            Code = """
                shader_type spatial;
                varying flat vec4 how; // metal, roughness, shine, glow
                varying vec3 tone;
                void vertex(){
                    how=CUSTOM0;
                    tone=OUTPUT_IS_SRGB ? COLOR.rgb : mix(pow((COLOR.rgb+vec3(.055))/1.055,vec3(2.4)),COLOR.rgb/12.92,lessThan(COLOR.rgb,vec3(.04045)));
                }
                void fragment(){
                    ALBEDO=tone;
                    METALLIC=how.x;
                    ROUGHNESS=how.y;
                    SPECULAR=how.z;
                    EMISSION=tone*how.w*how.w*8.;
                }
                """,
        },
    };

    /// <summary>Marks what somebody holds up and puts away, so that it stays a thing of its own.</summary>
    internal static void KeepApart(Node node) => node.SetMeta(Apart, true);

    /// <summary>Before the game goes.</summary>
    internal static void Free()
    {
        Looks.Clear(); Raws.Clear(); Sheets.Clear(); Files.Clear(); Skins.Clear(); Bones.Clear(); Commons.Clear();
        _paint = null;
    }
}
