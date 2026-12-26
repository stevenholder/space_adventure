// The ground and the water of a planet with a world file (docs/FRONTIER.md): too
// large for one mesh, so each cube face is halved again where the eye is near. The
// smallest piece is one block of the lattice, and its corners are the lattice's own,
// so what is drawn underfoot is the ground the simulation stands on.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal sealed partial class Land : Node3D
{
    private const int Quads = 64, Map = 256;
    private const double Split = 2.6;  // a piece is halved when nearer than this many of its own sides
    private const int AtOnce = 6;      // pieces being made
    private const ulong Upload = 2500; // microseconds a frame for handing them to the engine

    private sealed class Piece
    {
        public int Face, Level, X, Y;
        public Vec3 Middle;     // on the ground
        public double Side;     // metres
        public Piece[] Kids;
        public Node3D Node;
        public Task<Made> Work;
        public ulong Seen;
    }

    private sealed class Made
    {
        public Vector3[] Spots, Normals, WaterSpots, WaterNormals;
        public Color[] Cover, WaterDepths;
        public Vector2[] Uv;
        public int[] Corners, WaterCorners;
        public byte[] Ways;
        public float Reach;
    }

    private readonly struct Strip
    {
        public readonly Vec3 A, B;
        public readonly float Half;
        public readonly int Kind;
        public Strip(Vec3 a, Vec3 b, double half, int kind) { A = a; B = b; Half = (float)half; Kind = kind; }
    }

    private readonly WorldPack _pack;
    private readonly FineGround _ground;
    private readonly LandPaint _paint;
    private readonly int _deepest;
    private readonly Piece[] _roots = new Piece[Sim.Face.Count];
    private readonly Strip[] _strips;
    private readonly LandPlants _plants;
    private readonly List<Piece> _busy = new();
    private readonly List<Piece> _wanted = new();
    private readonly HashSet<Piece> _alive = new();
    private static readonly HashSet<Task> Running = new();
    private Vec3 _eye;
    private ulong _tick;

    internal bool Settled { get; private set; } // everything the eye should see is here

    internal Land(WorldPack pack, AssetRegistry assets)
    {
        Name = "Land";
        _pack = pack;
        _ground = pack.Ground;
        _paint = new LandPaint(assets);
        for (int n = _ground.Blocks; n > 1; n /= 2) _deepest++;
        for (int f = 0; f < _roots.Length; f++) _roots[f] = At(f, 0, 0, 0);
        _strips = Strips(pack, _ground.Datum);
        AddChild(_plants = new LandPlants(pack, this, assets));
    }

    internal static void Track(Task work)
    {
        lock (Running) Running.Add(work);
        work.ContinueWith(t => { lock (Running) Running.Remove(t); }, TaskContinuationOptions.ExecuteSynchronously);
    }

    /// <summary>Before the game goes: the makers stop at the piece in hand.</summary>
    internal static bool Finish(int milliseconds)
    {
        Task[] left;
        lock (Running) left = Running.ToArray();
        return ((IAsyncResult)Task.WhenAll(left)).AsyncWaitHandle.WaitOne(milliseconds);
    }

    private Piece At(int face, int level, int x, int y)
    {
        double w = 2.0 / (1 << level);
        Vec3 d = TerrainField.DirOf(face, -1 + (x + .5) * w, -1 + (y + .5) * w);
        return new Piece { Face = face, Level = level, X = x, Y = y, Middle = d * _ground.Sample(d), Side = _ground.Datum * Math.PI / 2 / (1 << level) };
    }

    // ---- which pieces ------------------------------------------------------

    /// <summary>Per frame: eye is where we look from, as the planet counts.</summary>
    internal void Look(Vec3 eye)
    {
        _eye = eye;
        _tick++;
        _wanted.Clear();
        ulong start = Time.GetTicksUsec();
        for (int i = _busy.Count - 1; i >= 0; i--)
        {
            Piece p = _busy[i];
            if (!p.Work.IsCompleted) continue;
            if (Time.GetTicksUsec() - start > Upload && _worldShown) break;
            Made made = p.Work.Result; // a maker that failed is a bug: let it be heard
            p.Work = null;
            _busy.RemoveAt(i);
            p.Node = Stand(p, made);
            _alive.Add(p);
        }
        foreach (Piece root in _roots) if (Able(root)) Show(root); else Hide(root);
        _plants.Look(eye);
        bool still = _wanted.Count == 0 && _busy.Count == 0;
        Settled = still && _plants.Settled;
        _worldShown |= still;
        // The coarse first: they stand in for the rest.
        foreach (Piece p in _wanted.OrderBy(p => p.Level).ThenBy(p => (p.Middle - _eye).Length).Take(AtOnce - _busy.Count))
        {
            Piece q = p;
            p.Work = Task.Run(() => Make(q));
            Track(p.Work);
            _busy.Add(p);
        }
        if (_tick % 120 == 0) Forget();
    }

    private bool _worldShown;

    private bool Wide(Piece p) => p.Level < _deepest && (p.Middle - _eye).Length < p.Side * Split;

    // Behind the horizon, the highest mountains and the eye's own height counted in.
    private bool Beyond(Piece p)
    {
        double r = _eye.Length, low = _ground.Datum - 30;
        if (p.Level == 0 || r < low) return false;
        double sight = Math.Acos(Math.Min(1, low / r)) + Math.Acos(low / Math.Max(low, Math.Min(_ground.High, p.Middle.Length + p.Side * .5)));
        double away = Math.Acos(Math.Clamp(Vec3.Dot(_eye, p.Middle) / (r * p.Middle.Length), -1, 1));
        return away - p.Side * .75 / _ground.Datum > sight;
    }

    private Piece[] Kids(Piece p)
    {
        if (p.Kids != null) return p.Kids;
        int x = 2 * p.X, y = 2 * p.Y, l = p.Level + 1;
        return p.Kids = new[] { At(p.Face, l, x, y), At(p.Face, l, x + 1, y), At(p.Face, l, x, y + 1), At(p.Face, l, x + 1, y + 1) };
    }

    private void Want(Piece p)
    {
        if (p.Node == null && p.Work == null) _wanted.Add(p);
    }

    // Can p be shown, itself or by its quarters? Asks for what is missing.
    private bool Able(Piece p)
    {
        p.Seen = _tick;
        if (Beyond(p)) return true;
        if (Wide(p))
        {
            bool all = true;
            foreach (Piece kid in Kids(p)) all &= Able(kid);
            if (all) return true;
        }
        if (p.Node != null) return true;
        Want(p);
        return !Wide(p) && p.Kids != null && p.Kids.All(Stands);
    }

    private static bool Stands(Piece p) => p.Node != null || p.Kids != null && p.Kids.All(Stands);

    private void Show(Piece p)
    {
        if (Beyond(p)) { Hide(p); return; }
        bool kids = Wide(p) && AllWhole(Kids(p)) || p.Node == null;
        if (p.Node != null) p.Node.Visible = !kids;
        if (p.Kids == null) return;
        foreach (Piece kid in p.Kids) if (kids) Show(kid); else Hide(kid);
    }

    private bool Whole(Piece p) => Beyond(p) || p.Node != null || p.Kids != null && AllWhole(p.Kids);

    // Not All(): the tree is walked in every frame.
    private bool AllWhole(Piece[] kids)
    {
        foreach (Piece kid in kids) if (!Whole(kid)) return false;
        return true;
    }

    private static void Hide(Piece p)
    {
        if (p.Node != null) p.Node.Visible = false;
        if (p.Kids != null) foreach (Piece kid in p.Kids) Hide(kid);
    }

    private void Forget()
    {
        foreach (Piece p in _alive.Where(p => _tick - p.Seen > 1200 && p.Level > 1).ToArray())
        {
            p.Node.QueueFree();
            p.Node = null;
            _alive.Remove(p);
        }
    }

    // ---- making one ----------------------------------------------------------

    private Vec3 Dir(Piece p, double col, double row)
    {
        double w = 2.0 / (1 << p.Level);
        return TerrainField.DirOf(p.Face, -1 + (p.X + col) * w, -1 + (p.Y + row) * w);
    }

    private Made Make(Piece p)
    {
        const int n = Quads + 1, wide = n + 2, rim = 4 * n;
        var at = new Vec3[wide * wide];
        for (int r = 0; r < wide; r++)
        for (int c = 0; c < wide; c++)
        {
            Vec3 d = Dir(p, (c - 1.0) / Quads, (r - 1.0) / Quads);
            at[r * wide + c] = d * _ground.Sample(d) - p.Middle;
        }
        var m = new Made { Spots = new Vector3[n * n + rim], Normals = new Vector3[n * n + rim], Cover = new Color[n * n + rim], Uv = new Vector2[n * n + rim] };
        for (int r = 0; r < n; r++)
        for (int c = 0; c < n; c++)
        {
            int i = r * n + c, k = (r + 1) * wide + c + 1;
            Vec3 across = Vec3.Cross(at[k + 1] - at[k - 1], at[k + wide] - at[k - wide]).Normalized();
            Vec3 d = Dir(p, (double)c / Quads, (double)r / Quads);
            m.Spots[i] = Frame.ToGodot(at[k]);
            m.Normals[i] = Frame.ToGodot(Vec3.Dot(across, d) < 0 ? across * -1 : across);
            var (wet, red, cold) = _pack.Cover(d);
            double water = _ground.WaterAt(d);
            m.Cover[i] = new Color(wet, red, cold, water == 0 ? 1 : (float)Math.Clamp((at[k] + p.Middle).Length - water + 8, 0, 16) / 16);
            m.Uv[i] = new Vector2((float)c / Quads, (float)r / Quads);
        }
        // An apron around it hides the gap to a neighbour of another size.
        Vector3 down = Frame.ToGodot(p.Middle.Normalized() * -(1.5 + p.Side * .012));
        for (int s = 0; s < 4; s++)
        for (int k = 0; k < n; k++)
        {
            int from = Edge(s, k, n), to = n * n + s * n + k;
            m.Spots[to] = m.Spots[from] + down;
            m.Normals[to] = m.Normals[from];
            m.Cover[to] = m.Cover[from];
            m.Uv[to] = m.Uv[from];
        }
        m.Corners = Corners(Inward(m.Spots, n, p));
        Wet(p, m);
        Roads(p, m);
        return m;
    }

    private static int Edge(int side, int k, int n) => side switch { 0 => k, 1 => k * n + n - 1, 2 => (n - 1) * n + n - 1 - k, _ => (n - 1 - k) * n };

    // The faces of the cube do not all turn the same way (TerrainMesh).
    private static bool Inward(Vector3[] v, int n, Piece p) => (v[1] - v[0]).Cross(v[n] - v[0]).Dot(Frame.ToGodot(p.Middle)) < 0;

    private static readonly int[][] Shared = new int[2][];

    private static int[] Corners(bool inward)
    {
        int which = inward ? 1 : 0;
        if (Shared[which] != null) return Shared[which];
        const int n = Quads + 1;
        var all = new List<int>(6 * Quads * Quads + 24 * Quads);
        void Quad(int a, int b, int c, int d)
        {
            if (!inward) (b, c) = (c, b);
            all.AddRange(new[] { a, b, c, c, b, d });
        }
        for (int r = 0; r < Quads; r++)
        for (int c = 0; c < Quads; c++) Quad(r * n + c, r * n + c + 1, (r + 1) * n + c, (r + 1) * n + c + 1);
        for (int s = 0; s < 4; s++)
        for (int k = 0; k < Quads; k++) Quad(Edge(s, k + 1, n), Edge(s, k, n), n * n + s * n + k + 1, n * n + s * n + k);
        return Shared[which] = all.ToArray();
    }

    /// <summary>The water over a piece, on the water's own lattice.</summary>
    private void Wet(Piece p, Made m)
    {
        int cells = _ground.N >> p.Level, quads = Math.Min(Quads, cells), step = cells / quads, w = quads + 1;
        var level = new double[w * w];
        bool any = false;
        for (int r = 0; r < w; r++)
        for (int c = 0; c < w; c++)
            any |= (level[r * w + c] = _ground.WaterNode(p.Face, p.Y * cells + r * step, p.X * cells + c * step)) > 0;
        if (!any) return;
        var spots = new List<Vector3>();
        var normals = new List<Vector3>();
        var depths = new List<Color>();
        var corners = new List<int>();
        var made = new int[w * w];
        int Corner(int i, double fallback)
        {
            if (made[i] > 0) return made[i] - 1;
            Vec3 d = Dir(p, (double)(i % w) / quads, (double)(i / w) / quads);
            double r = level[i] > 0 ? level[i] : fallback;
            spots.Add(Frame.ToGodot(d * r - p.Middle));
            normals.Add(Frame.ToGodot(d));
            depths.Add(new Color((float)Math.Clamp((r - _ground.Sample(d)) / 16, 0, 1), 0, 0));
            made[i] = spots.Count;
            return spots.Count - 1;
        }
        bool turn = Inward(m.Spots, Quads + 1, p);
        for (int r = 0; r < quads; r++)
        for (int c = 0; c < quads; c++)
        {
            int i = r * w + c;
            double a = level[i], b = level[i + 1], e = level[i + w], f = level[i + w + 1], most = Math.Max(Math.Max(a, b), Math.Max(e, f));
            // As the simulation has it: a cell is wet when all four corners are. From afar one is enough.
            if (step == 1 ? a == 0 || b == 0 || e == 0 || f == 0 : most == 0) continue;
            int A = Corner(i, most), B = Corner(i + 1, most), E = Corner(i + w, most), F = Corner(i + w + 1, most);
            if (!turn) (B, E) = (E, B);
            corners.AddRange(new[] { A, B, E, E, B, F });
        }
        if (corners.Count == 0) return;
        m.WaterSpots = spots.ToArray();
        m.WaterNormals = normals.ToArray();
        m.WaterDepths = depths.ToArray();
        m.WaterCorners = corners.ToArray();
    }

    // ---- roads and yards -------------------------------------------------------

    private const int Paved = 0, Gravel = 1, Foot = 2, Yard = 3;

    private static double YardOf(string type) => type switch
    {
        "capital" => 62, "town" => 46, "depot" => 40, "camp" or "outpost" => 26, "front" => 30,
        "habitat" or "cave" => 0, "wreck" => 12, _ => 22,
    };

    private static Strip[] Strips(WorldPack pack, double datum)
    {
        var all = new List<Strip>();
        foreach (WorldPack.Way way in pack.Map.Ways)
        {
            int kind = way.Kind == "road" || way.Kind == "lane" && way.Width >= 7 ? Paved : way.Kind is "track" or "spur" ? Gravel : way.Kind == "yard" ? Yard : Foot;
            for (int i = 1; i < way.Count; i++)
            {
                Vec3 a = way.Dir(i - 1) * (datum + way.Height(i - 1)), b = way.Dir(i) * (datum + way.Height(i));
                int parts = Math.Max(1, (int)Math.Round((b - a).Length / 4));
                bool Over(int k) // the deck of a bridge: the ground under it is no road
                {
                    Vec3 at = a + (b - a) * ((k + .5) / parts);
                    return at.Length - pack.Ground.Sample(at.Normalized()) > 2;
                }
                for (int k = 0, from = 0; k < parts; k++)
                {
                    if (Over(k)) { from = k + 1; continue; }
                    if (k + 1 < parts && !Over(k + 1)) continue;
                    all.Add(new Strip(a + (b - a) * ((double)from / parts), a + (b - a) * ((k + 1.0) / parts), way.Width / 2, kind));
                    from = k + 1;
                }
            }
        }
        var own = pack.Map.Ways.Where(w => w.Kind == "yard").Select(w => w.Id).ToHashSet(); // a place that says itself where it is trodden
        foreach (WorldPack.Site s in pack.Map.Nodes.Concat(pack.Map.Sites.Where(s => !own.Contains(s.Id))))
            if (YardOf(s.Type) is > 0 and double wide) all.Add(new Strip(s.Dir * (datum + s.Height), s.Dir * (datum + s.Height), wide, Yard));
        return all.ToArray();
    }

    /// <summary>A direction as a face counts: over its square, and along it times that.</summary>
    internal static (double Z, double U, double V) On(int face, Vec3 a) => face switch
    {
        Sim.Face.PX => (a.X, a.Y, a.Z), Sim.Face.NX => (-a.X, a.Y, a.Z), Sim.Face.PY => (a.Y, a.X, a.Z),
        Sim.Face.NY => (-a.Y, a.X, a.Z), Sim.Face.PZ => (a.Z, a.X, a.Y), _ => (-a.Z, a.X, a.Y),
    };

    /// <summary>Asked about a spot within reach of middle: how many metres it is off the nearest road, path or yard.</summary>
    internal Func<Vec3, double> Trodden(Vec3 middle, double reach)
    {
        Strip[] near = _strips.Where(s => ((s.A + s.B) * .5 - middle).Length < reach + (s.A - s.B).Length + s.Half + 20).ToArray();
        return at =>
        {
            double best = 99;
            foreach (Strip s in near)
            {
                Vec3 along = s.B - s.A;
                double len = Vec3.Dot(along, along), t = len == 0 ? 0 : Math.Clamp(Vec3.Dot(at - s.A, along) / len, 0, 1);
                best = Math.Min(best, (at - (s.A + along * t)).Length - s.Half * (s.Kind == Yard ? .8 : 1));
            }
            return best;
        };
    }

    /// <summary>How far each spot is from the edge of the nearest road, track, path and yard: one channel each, half is the edge.</summary>
    private void Roads(Piece p, Made m)
    {
        double px = p.Side / Map;
        m.Reach = (float)Math.Max(7, px * 2.5);
        float grow = (float)Math.Max(0, px - 4) * .4f; // from afar a road is thinner than a pixel of this
        float reach = m.Reach;
        Strip[] near = _strips.Where(s => ((s.A + s.B) * .5 - p.Middle).Length < p.Side * .8 + (s.A - s.B).Length + s.Half + reach + 60).ToArray();
        if (near.Length == 0) return;
        var dist = new float[4 * Map * Map];
        Array.Fill(dist, reach);
        double w = 2.0 / (1 << p.Level), u0 = -1 + p.X * w, v0 = -1 + p.Y * w;
        var spot = new Vec3[Map * Map];
        (double X, double Y) Px(Vec3 a)
        {
            var (z, u, v) = On(p.Face, a);
            return z < 1 ? (double.NaN, 0) : ((u / z - u0) / w * Map - .5, (v / z - v0) / w * Map - .5);
        }
        foreach (Strip s in near)
        {
            var (ax, ay) = Px(s.A);
            var (bx, by) = Px(s.B);
            if (double.IsNaN(ax) || double.IsNaN(bx)) continue;
            // At a corner of the cube a pixel is a good deal smaller than px.
            double room = (s.Half + reach + grow) / px * 1.8 + 1;
            int x0 = Math.Max(0, (int)(Math.Min(ax, bx) - room)), x1 = Math.Min(Map - 1, (int)(Math.Max(ax, bx) + room) + 1);
            int y0 = Math.Max(0, (int)(Math.Min(ay, by) - room)), y1 = Math.Min(Map - 1, (int)(Math.Max(ay, by) + room) + 1);
            Vec3 along = s.B - s.A;
            double len = Vec3.Dot(along, along);
            for (int y = y0; y <= y1; y++)
            for (int x = x0; x <= x1; x++)
            {
                int i = y * Map + x;
                if (spot[i].X == 0 && spot[i].Y == 0) spot[i] = Dir(p, (x + .5) / Map, (y + .5) / Map);
                Vec3 q = spot[i] * s.A.Length; // roads are level across
                double t = len == 0 ? 0 : Math.Clamp(Vec3.Dot(q - s.A, along) / len, 0, 1);
                float d = (float)(q - (s.A + along * t)).Length - s.Half - grow;
                if (d < dist[4 * i + s.Kind]) dist[4 * i + s.Kind] = d;
            }
        }
        m.Ways = new byte[4 * Map * Map];
        for (int i = 0; i < dist.Length; i++) m.Ways[i] = (byte)Math.Clamp((dist[i] / reach * .5f + .5f) * 255 + .5f, 0, 255);
    }

    // ---- standing it up --------------------------------------------------------

    private Node3D Stand(Piece p, Made m)
    {
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, Buffers(m.Spots, m.Normals, m.Cover, m.Uv, m.Corners));
        ImageTexture ways = null;
        if (m.Ways != null)
        {
            using Image map = Image.CreateFromData(Map, Map, false, Image.Format.Rgba8, m.Ways);
            ways = ImageTexture.CreateFromImage(map);
        }
        var node = new MeshInstance3D
        {
            Name = $"{p.Face}-{p.Level}-{p.X}-{p.Y}", Mesh = mesh, Position = Frame.ToGodot(p.Middle), Visible = false,
            MaterialOverride = _paint.Ground(Frame.ToGodot(p.Middle), ways, m.Reach),
            CastShadow = p.Level == _deepest ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
        };
        if (m.WaterSpots != null)
        {
            var water = new ArrayMesh();
            water.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, Buffers(m.WaterSpots, m.WaterNormals, m.WaterDepths, null, m.WaterCorners));
            node.AddChild(new MeshInstance3D { Name = "Water", Mesh = water, MaterialOverride = _paint.Water, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        }
        AddChild(node);
        return node;
    }

    private static Godot.Collections.Array Buffers(Vector3[] spots, Vector3[] normals, Color[] colors, Vector2[] uv, int[] corners)
    {
        var b = new Godot.Collections.Array();
        b.Resize((int)Mesh.ArrayType.Max);
        b[(int)Mesh.ArrayType.Vertex] = spots;
        b[(int)Mesh.ArrayType.Normal] = normals;
        b[(int)Mesh.ArrayType.Color] = colors;
        if (uv != null) b[(int)Mesh.ArrayType.TexUV] = uv;
        b[(int)Mesh.ArrayType.Index] = corners;
        return b;
    }

    internal void Sunlight(Vector3 way) => _paint.Sunlight(way, GlobalPosition);
}
