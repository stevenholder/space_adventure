// Looks at a planet of a world file without a server (docs/FRONTIER.md):
//   go run ./cmd/server pack -out f.pack          (in server/)
//   ... --resolution 1600x900 -- -landReview f.pack -landViews views.txt -landShots dir [-landStay]
// -landSolids draws the world's solids over it as red wire: what the server has walls of.
// A line of views.txt: name longitude latitude metres-over-the-ground course pitch [field of view].
// @20 for the metres is 20 over the sea. A line "hold L4 compact" gives a place to another from there on ("hold L4": to nobody), and "hold L4 league 100 50" with 100 of raw freight and 50 of supply in store, once a line "rules" and war.json on one line said what a place holds. With -landStay the window stays and takes the list again whenever the file changes, until a line says quit.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal sealed partial class LandReview : Node3D
{
    private readonly record struct View(string Name, double Lon, double Lat, double High, double Course, double Pitch, float Fov, bool Sea, string[] Hold = null);

    private readonly Camera3D _eye = new() { Near = .05f, Far = 10000 };
    private readonly Queue<View> _views = new();
    private readonly List<double> _times = new();
    private readonly DirectionalLight3D _sun = new() { ShadowEnabled = true };
    private readonly System.Diagnostics.Stopwatch _clock = System.Diagnostics.Stopwatch.StartNew();
    private WorldPack _pack;
    private MeshInstance3D _planet;
    private Land _land;
    private MeshInstance3D _wire;
    private IEnumerator<int> _props;
    private Structures _structures;
    private WarState _war;
    private Godot.Environment _env;
    private float _fog;
    private DateTime _read;
    private View? _now;
    private int _still;
    private bool _quit;

    public override void _Ready()
    {
        Directory.CreateDirectory(Boot.Arg("-landShots"));
        _pack = WorldPack.Read(File.ReadAllBytes(Boot.Arg("-landReview")));
        Say("read");
        AddChild(_eye);
        AddChild(_sun);
        _env = Sky.Install(this, 19308, null).Environment;
        WorldLook.Over("conflict", _env, _sun);
        _fog = _env.FogDensity;
        Say("sky");
        var assets = new AssetRegistry(null);
        AddChild(_planet = new MeshInstance3D { Name = "Planet" });
        _planet.AddChild(_land = new Land(_pack, assets));
        Say("textures");
        _war = new WarState(_pack.Map, _pack.Ground.Datum);
        _structures = new Structures(this, null, assets);
        _props = _structures.BuildProps(_pack.Props, true).GetEnumerator();
        DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
    }

    private void Say(string what) => GD.Print(FormattableString.Invariant($"land review: {_clock.Elapsed.TotalSeconds:F1} s {what}"));

    /// <summary>The edges of every solid within 400 m, once for each view.</summary>
    private void Solids(Vector3 eye)
    {
        _wire?.Free();
        var at = new List<Vector3>();
        foreach (Sim.Collider c in _pack.Built)
        {
            Vector3 o = Frame.ToGodot(c.Center) - eye;
            if (o.LengthSquared() > 160000) continue;
            Basis b = Frame.BasisOf(c.Rot);
            Vector3 x = b.X * (float)c.Half.X, y = b.Y * (float)c.Half.Y, z = b.Z * (float)c.Half.Z;
            foreach (var (a, k, l) in new[] { (x, y, z), (y, z, x), (z, x, y) })
                foreach (var (p, q) in new[] { (1, 1), (1, -1), (-1, 1), (-1, -1) })
                {
                    at.Add(o + k * p + l * q - a);
                    at.Add(o + k * p + l * q + a);
                }
        }
        var all = new Godot.Collections.Array();
        all.Resize((int)Mesh.ArrayType.Max);
        all[(int)Mesh.ArrayType.Vertex] = at.ToArray();
        var lines = new ArrayMesh();
        if (at.Count > 0) lines.AddSurfaceFromArrays(Mesh.PrimitiveType.Lines, all);
        AddChild(_wire = new MeshInstance3D
        {
            Mesh = lines, Position = eye,
            MaterialOverride = new StandardMaterial3D { AlbedoColor = Colors.Red, ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, DisableFog = true },
        });
    }

    private void ReadViews()
    {
        string file = Boot.Arg("-landViews");
        if (File.GetLastWriteTimeUtc(file) == _read) return;
        _read = File.GetLastWriteTimeUtc(file);
        foreach (string line in File.ReadAllLines(file))
        {
            string[] a = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (a.Length == 0 || a[0].StartsWith('#')) continue;
            if (a[0] == "quit") { _quit = true; continue; }
            if (a[0] == "rules") { _views.Enqueue(default(View) with { Hold = new[] { a[0], line[line.IndexOf('{')..] } }); continue; }
            if (a[0] == "hold") { _views.Enqueue(default(View) with { Hold = a }); continue; }
            double F(int i, double d) => a.Length > i ? double.Parse(a[i], CultureInfo.InvariantCulture) : d;
            bool sea = a.Length > 3 && a[3].StartsWith('@');
            if (sea) a[3] = a[3][1..];
            _views.Enqueue(new View(a[0], F(1, 0), F(2, 0), F(3, 1.7), F(4, 0), F(5, 0), (float)F(6, 70), sea));
        }
    }

    public override void _Process(double delta)
    {
        if (_props != null)
        {
            for (ulong start = Time.GetTicksUsec(); _props != null && Time.GetTicksUsec() - start < 20000;)
    if (!_props.MoveNext()) { _props = null; Say("props"); }
                else if (_props.Current == -1) break;
            return;
        }
        if (_now == null)
        {
            ReadViews();
            if (!_views.TryDequeue(out View next))
            {
                if (!_quit && Array.IndexOf(OS.GetCmdlineUserArgs(), "-landStay") >= 0) { OS.DelayMsec(50); return; }
                SetProcess(false);
                Land.Finish(5000);
                GetTree().Quit();
                return;
            }
            if (next.Hold is { } hold)
            {
                if (hold[0] == "rules") { _war.Apply(new WarMsg { Full = true, Rules = Newtonsoft.Json.JsonConvert.DeserializeObject<WarRules>(hold[1]) }, 0); return; }
                double Has(int i) => hold.Length > i ? double.Parse(hold[i], CultureInfo.InvariantCulture) : 0;
                _war.Apply(new WarMsg { Places = new() { [hold[1]] = new WarPlaceRow { Owner = hold.Length > 2 ? hold[2] : "", Raw = Has(3), Supply = Has(4) } } }, 0);
                return;
            }
            _now = next;
            _still = 0;
            _times.Clear();
            Place(next);
        }
        View v = _now.Value;
        _structures.Flags?.Follow(_war, 10);
        _land.Look(Frame.ToSim(_eye.GlobalPosition));
        if (!_land.Settled) { _still = 0; return; }
        if (++_still > 10) _times.Add(delta);
        if (_still < 40) return;
        _times.Sort();
        using Image image = GetViewport().GetTexture().GetImage();
        image.SavePng(Path.Combine(Boot.Arg("-landShots"), v.Name + ".png"));
        Say(FormattableString.Invariant($"{v.Name}: {_times[_times.Count / 2] * 1000:F1} ms a frame, {Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):F0} draws, {Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1e6:F2} M triangles, {Performance.GetMonitor(Performance.Monitor.RenderVideoMemUsed) / 1e6:F0} MB"));
        _now = null;
    }

    private void Place(View v)
    {
        Vec3 up = WorldPack.Dir(v.Lon, v.Lat);
        double ground = v.Sea ? _pack.Ground.Datum : Math.Max(_pack.Ground.Sample(up), _pack.Ground.WaterAt(up));
        Deck.Tangent(up, out Vec3 east, out _, out Vec3 north);
        double c = v.Course * Math.PI / 180, p = v.Pitch * Math.PI / 180;
        Vec3 way = (north * Math.Cos(c) + east * Math.Sin(c)) * Math.Cos(p) + up * Math.Sin(p);
        _eye.Fov = v.Fov;
        _eye.LookAtFromPosition(Frame.ToGodot(up * (ground + v.High)), Frame.ToGodot(up * (ground + v.High) + way * 100), Math.Abs(v.Pitch) > 85 ? Frame.ToGodot(north) : Frame.ToGodot(up));
        if (Array.IndexOf(OS.GetCmdlineUserArgs(), "-landSolids") >= 0) Solids(_eye.Position);
        float air = Boot.AirAt((float)(ground + v.High - _pack.Ground.Datum), _pack.Ground);
        _env.FogDensity = _fog * air;
        (_env.Sky.SkyMaterial as ShaderMaterial)?.SetShaderParameter("air", air);
        Vector3 light = WorldLook.Sunlight(new Vector3(.62f, .35f, .70f).Normalized(), Frame.ToGodot(up), air, _planet);
        _sun.LookAtFromPosition(Vector3.Zero, -light, Mathf.Abs(light.Y) > .99f ? Vector3.Right : Vector3.Up);
    }
}
