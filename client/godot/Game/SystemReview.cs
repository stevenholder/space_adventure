using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace SpaceAdventure.Game;

// Source checkout only. Run with --resolution 1280x720 -- -systemCapture /absolute/folder
// The sun and the planets from the ground, from space and close by, and the system chart.
internal partial class SystemReview : Node3D
{
    public string Folder;
    private readonly Camera3D eye = new() { Near = .05f, Far = 10000, Fov = 60 };
    private readonly CanvasLayer hud = new();
    private readonly List<(string name, Vector3 from, Vector3 to, string chart)> views = new();
    private List<PlaceDef> places;
    private SolarSystem sky;
    private HavenAtlas atlas;
    private MeshInstance3D planet;
    private DirectionalLight3D sun;
    private Godot.Environment env;
    private float density;
    private int frame;

    public override void _Ready()
    {
        Directory.CreateDirectory(Folder);
        var path = ProjectSettings.GlobalizePath("res://../../server/data/haven/system.json");
        places = JObject.Parse(File.ReadAllText(path))["places"].ToObject<List<PlaceDef>>();
        Vector3 Of(string id) => Frame.ToGodot(SolarSystem.At(places.Single(p => p.Id == id).Origin));
        float radius = (float)places.Single(p => p.Id == "haven").Radius;
        sun = new DirectionalLight3D();
        AddChild(sun);
        AddChild(eye);
        AddChild(hud);
        var root = new Control();
        hud.AddChild(root);
        root.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        const uint seed = 19308;
        env = Sky.Install(this, seed, null).Environment;
        planet = new MeshInstance3D { Mesh = new SphereMesh { Radius = radius, Height = 2 * radius, Rings = 128, RadialSegments = 256 } };
        AddChild(planet);
        HavenCoast.Install(planet, null, env, sun, seed).First();
        density = env.FogDensity;
        sky = new SolarSystem(places, root) { Chosen = "tidemark" };
        AddChild(sky);
        atlas = new HavenAtlas { Visible = false };
        root.AddChild(atlas);
        atlas.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        var smooth = new TerrainField(Enumerable.Repeat((double)radius, Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid).ToArray(), radius);
        atlas.UpdateStops([new HavenStop("Haven Port", "", new(0, radius, 0), true)], new(0, radius + 2, 0), radius);
        atlas.Refresh(smooth, Vector3.Forward, []);

        // From straight outside a body, on the side that shows a quarter of its night.
        Vector3 Beside(string id, float from)
        {
            Vector3 lit = (Of("sun") - Of(id)).Normalized();
            return Of(id) + (lit + lit.Cross(Vector3.Up).Normalized()).Normalized() * from;
        }
        Vector3 port = new(0, radius + 2, 0), up = new(0, 5400, 0);
        void Sky_(string name, Vector3 from, string id) => views.Add((name, from, Of(id), null));
        Sky_("01-ground-sun", port, "sun");
        Sky_("02-ground-tidemark", port, "tidemark");
        Sky_("03-station-sun", up, "sun");
        Sky_("04-station-frontier", up, "conflict");
        views.Add(("05-haven-far-ground", new(5000, 4800, 0), Vector3.Zero, null));
        views.Add(("05-haven-fading", new(0, 8000, 0), Vector3.Zero, null));
        views.Add(("06-haven-ball", new(0, 10000, 0), Vector3.Zero, null));
        foreach (string id in new[] { "tidemark", "cinderbank", "ilex", "conflict" })
            Sky_("07-" + id, Beside(id, (float)places.Single(p => p.Id == id).Enter * 1.6f), id);
        Sky_("08-sun-far", Of("sun") * .8f, "sun");
        Sky_("09-sun-border", Of("sun") * (1 - 9900f / Of("sun").Length()), "sun");
        views.Add(("10-chart-ground", port, up, "System view"));
        views.Add(("11-chart-space", Of("tidemark") * .5f, up, "tidemark"));
        views.Add(("12-chart-region", port, up, "Region view"));
    }

    public override void _Process(double delta)
    {
        var (name, from, to, chart) = views[frame / 4];
        if (frame % 4 == 0)
        {
            Vector3 way = (to - from).Normalized();
            eye.LookAtFromPosition(from, to, Mathf.Abs(way.Y) > .99f ? Vector3.Forward : Vector3.Up);
            float air = Boot.AirAt(from.Length() - (float)places.Single(p => p.Id == "haven").Radius);
            env.FogDensity = density * air;
            ((ShaderMaterial)env.Sky.SkyMaterial).SetShaderParameter("air", air);
            atlas.Visible = chart != null;
            if (chart != null)
            {
                atlas.Opened(places, true);
                atlas.UpdateStops([], from, (float)places.Single(p => p.Id == "haven").Radius);
                if (places.Exists(p => p.Id == chart)) atlas.PressBody(chart);
                else atlas.SelectStop(chart);
                atlas.QueueRedraw();
            }
            sky.Look(eye, air, planet, sun, chart == null, null, places.Single(p => p.Id == "haven"));
        }
        if (++frame % 4 != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        bool saved = image != null && image.SavePng(Path.Combine(Folder, name + ".png")) == Error.Ok;
        if (!saved) GD.PushError("Could not capture " + name);
        if (saved && frame < views.Count * 4) return;
        SetProcess(false);
        GetTree().Quit(saved ? 0 : 1);
    }
}
