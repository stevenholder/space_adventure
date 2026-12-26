using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace SpaceAdventure.Game;

// Source checkout only. Run with --resolution 1280x720 -- -orbitalCapture /absolute/folder [-station tidemark.station]
// [-views /absolute/file]: other views, a line each: name, then where the eye is and what it looks at, in the station's frame.
internal partial class OrbitalReview : Node3D
{
    public string Folder;
    private readonly Camera3D eye = new() { Near = .05f, Far = 6000, Fov = 60 };
    private IEnumerator<int> build;
    private Godot.Environment env;
    private float density;
    private Vector3 origin;
    private Basis level;
    private float planetRadius;
    private int frame;

    private (string Name, Vector3 Eye, Vector3 Target)[] Views = {
        ("01-ground", new(0,151.7f,0), new(0,7,0)),
        ("02-1500m", new(0,-220,1484), new(0,7,0)),
        ("03-300m", new(66,65,285), new(0,6,0)),
        ("04-mouth", new(-4,10,35), new(0,4,-4)),
        ("05-pad", new(-20,1.68f,6), new(-6,4,-15)),
        ("06-arrivals", new(2,1.68f,-10), new(0,5,-24)),
        ("07-back", new(-60,58,-152), new(0,6,0)),
        ("08-underside", new(26,-173,54), new(0,4,0)),
        ("09-overflight", new(70,130,112), new(0,5,0)),
        ("10-departure", new(10,1.68f,-6), new(14,5,24)),
        ("11-final", new(21,15,73), new(0,7,0)),
        ("12-planet", new(-64,148,71), new(-22,0,19)),
        ("13-services", new(21,1.68f,-14), new(30,2.2f,-9)),
    };

    public override void _Ready()
    {
        Directory.CreateDirectory(Folder);
        var path = ProjectSettings.GlobalizePath("res://../../server/data/haven/system.json");
        var data = JObject.Parse(File.ReadAllText(path));
        // As the server sends it: with the shape of the hull it names.
        foreach (JObject s in data["places"].SelectMany(p => p["stations"] ?? new JArray()))
            for (string hull = (string)s["hull"]; hull != null; hull = (string)data["hulls"][hull]["like"])
                foreach (JProperty part in data["hulls"][hull])
                    if (s[part.Name] == null) s.Add(part);
        if (Boot.Arg("-views") is string views)
            Views = File.ReadLines(views).Select(l => l.Split(' ', System.StringSplitOptions.RemoveEmptyEntries)).Where(w => w.Length == 7).Select(w =>
            {
                float[] v = w.Skip(1).Select(n => float.Parse(n, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
                return (w[0], new Vector3(v[0], v[1], v[2]), new Vector3(v[3], v[4], v[5]));
            }).ToArray();
        var places = data["places"].ToObject<PlaceDef[]>();
        string want = Boot.Arg("-station") ?? "space.haven-station";
        PlaceDef place = places.Single(p => p.Stations.Any(s => s.Id == want));
        var def = place.Stations.Single(s => s.Id == want);
        level = new(Frame.ToGodot(def.Deck.East), Frame.ToGodot(def.Deck.Up), Frame.ToGodot(def.Deck.North));
        planetRadius = (float)(place.Space ? places.Single(p => p.Id == "haven") : place).Radius;
        float radius = planetRadius;
        origin = new((float)def.Pos[0], (float)def.Pos[1], (float)def.Pos[2]);
        var sun = new DirectionalLight3D { ShadowEnabled = true };
        AddChild(sun);
        AddChild(eye);
        const uint seed = 19308;
        env = Sky.Install(this, seed, null).Environment;
        var planet = new MeshInstance3D { Mesh = new SphereMesh { Radius = radius, Height = 2*radius, Rings = 128, RadialSegments = 256 } };
        AddChild(planet);
        // Same sphere as a space login before terrain arrives. Skip surface scatter.
        HavenCoast.Install(planet, null, env, sun, seed).First();
        if (!place.Space) planet.MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color(WorldLook.Globe(place.Id).land), Roughness = 1 };
        density = env.FogDensity;
        build = HavenStation.Build(def, this, new AssetRegistry(null)).GetEnumerator();
    }

    public override void _Process(double delta)
    {
        if (build != null)
        {
            if (build.MoveNext()) return;
            build.Dispose();
            build = null;
            var station = GetNode<Node3D>("HavenStation");
            int total = 0, distant = 0;
            foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(station))
            {
                int triangles = part.Mesh.GetFaces().Length / 3;
                total += triangles;
                if (part.VisibilityRangeEnd == 0) distant += triangles;
            }
            GD.Print($"Haven Station mesh triangles including field, excluding text: {total} near, {distant} far");
        }
        var view = Views[frame / 4];
        if (frame % 4 == 0)
        {
            bool ground = view.Name == "01-ground";
            var pos = ground ? level.Y * (planetRadius + 1.7f) : origin + level * view.Eye;
            eye.LookAtFromPosition(pos, origin + level * view.Target, ground ? -level.Z : level.Y);
            float air = Boot.AirAt(pos.Length() - planetRadius);
            env.FogDensity = density * air;
            ((ShaderMaterial)env.Sky.SkyMaterial).SetShaderParameter("air", air);
        }
        if (++frame % 4 != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        if (image == null || image.SavePng(Path.Combine(Folder, view.Name + ".png")) != Error.Ok)
        {
            GD.PushError("Could not capture " + view.Name);
            SetProcess(false);
            GetTree().Quit(1);
        }
        else if (frame == Views.Length * 4)
        {
            SetProcess(false);
            GetTree().Quit();
        }
    }
}
