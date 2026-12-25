using System.IO;
using Godot;

namespace SpaceAdventure.Game;

// Source checkout only. Run with --resolution 1672x941 -- -shuttleCapture /absolute/folder [-shuttle ship.shuttle.rivet]
// Views 1 to 7 stand where the approved pictures in docs/art-direction/flight do.
internal partial class ShuttleReview : Node3D
{
    public string Folder, Asset = "ship.shuttle";
    private readonly Camera3D eye = new() { Near = .05f, Far = 4000 };
    private Node3D craft;
    private readonly Node3D people = new() { Visible = false };
    private int frame;

    // In the vehicle's frame: +Z ahead, +X to the left of who looks ahead.
    private static readonly (string Name, Vector3 Eye, Vector3 Target, float Fov, bool Shut, float Tilt)[] Views = {
        ("01-hull-C", new(17.2f,4.5f,14.2f), new(.4f,2.35f,-.55f), 36, false, 0),
        ("02-hull-C-board", new(7.2f,3.9f,-18.2f), new(.6f,2.4f,-5f), 41, false, 0),
        ("03-cabin-1", new(1.1f,2.9f,-15.4f), new(.1f,2.5f,-4), 50, false, 0),
        ("04-cabin-3", new(0,3.05f,-6.1f), new(0,2.72f,2), 72, false, 0),
        ("05-cabin-4", new(.1f,3.02f,2.55f), new(-.05f,2.58f,6), 74, false, 0),
        ("06-cabin-5", new(.05f,3.02f,4.35f), new(-.05f,2.6f,-3), 72, false, 0),
        ("07-bench-ahead", new(1.45f,2.6f,-1.6f), new(.2f,2.5f,3.2f), 75, false, 0),
        ("08-bench-across", new(1.45f,2.6f,-2.5f), new(-1.4f,2.45f,-3.6f), 75, false, 0),
        ("09-pilot", new(.85f,2.65f,4.3f), new(.55f,2.45f,8), 75, false, 0),
        ("10-shut-aft", new(10.6f,4.1f,-16.6f), new(.1f,2.75f,-2.2f), 41, true, 0),
        ("11-shut-ahead", new(17.2f,1.6f,14.2f), new(.4f,2.6f,-.55f), 36, true, 0),
        ("12-shut-cabin", new(1.45f,2.6f,-.7f), new(-.3f,2.5f,-7), 75, true, 0),
        ("13-side", new(34,2.9f,0), new(0,2.9f,0), 30, false, 0),
        ("14-below", new(7,-7,9), new(0,1.5f,0), 60, true, 0),
        ("15-above", new(-9,13,11), new(0,3,-1), 50, false, 0),
        ("16-seated", new(-.5f,3.05f,-6.6f), new(.55f,2.45f,-1), 66, false, 0),
        ("17-seated-bench", new(-.8f,2.5f,-3.4f), new(1.5f,2.15f,-3.9f), 75, false, 0),
        ("18-seated-crew", new(0,2.9f,3.2f), new(.75f,2.3f,4.7f), 80, false, 0),
        ("19-tilt-aft", new(11.5f,4.6f,-17.5f), new(.6f,3.6f,-3.5f), 44, false, 90),
        ("20-tilt-front", new(17.2f,4.5f,14.2f), new(.4f,3.2f,-1.2f), 38, false, 90),
        ("21-tilt-side", new(34,3.4f,0), new(0,3.4f,0), 30, false, 90),
        ("22-tilt-below", new(6.4f,.5f,-9.2f), new(2.9f,3.3f,-5.3f), 72, false, 90),
        ("23-tilt-half", new(34,3.4f,0), new(0,3.4f,0), 30, false, 45),
        ("24-tilt-pivot", new(6.2f,8.2f,-1.2f), new(2.7f,4.1f,-5.9f), 50, false, 90),
        ("25-level-pivot", new(3.4f,8.4f,-1), new(2.7f,4.1f,-5.9f), 50, false, 0),
        // As small as on the field, 60 m off.
        ("26-far", new(46,3,39), new(0,3,0), 24, false, 0),
        ("27-far-aft", new(26,3,-54), new(0,3,0), 24, false, 90),
        // The cockpit with its crew, who hold the yokes.
        ("28-seated-pilot-eye", new(.85f,2.65f,4.3f), new(.85f,2.4f,5.3f), 75, false, 0),
        ("29-seated-aisle", new(0,3.0f,3.0f), new(0,2.3f,5.0f), 82, false, 0),
    };

    public override void _Ready()
    {
        Directory.CreateDirectory(Folder);
        AddChild(eye);
        Light(this);
        new AssetRegistry(null).Attach(Asset, this, node => craft = node);
        if (craft == null)
        {
            GD.PushError(Asset + " did not load");
            SetProcess(false);
            GetTree().Quit(1);
            return;
        }
        // The lamps are painted into the cabin. These only light who sits in it.
        foreach (var at in new Vector3[] { new(0, 3.5f, -5.4f), new(0, 3.5f, -1.4f), new(0, 3.6f, 4.3f) })
            craft.AddChild(new OmniLight3D { Position = at, LightColor = new Color("ffcf94"), LightEnergy = .35f, OmniRange = 4.6f });
        Seat("char.player", new(.85f, 1.4f, 4.3f), 0, "sit_drive");
        Seat("char.player.f", new(-.85f, 1.4f, 4.3f), 0, "sit_drive");
        Seat("char.player.f", new(1.45f, 1.4f, -5.2f), -90, "sit");
        Seat("char.player", new(1.45f, 1.4f, -4.3f), -90, "sit");
        int triangles = 0, surfaces = 0;
        foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(craft))
        {
            triangles += part.Mesh.GetFaces().Length / 3;
            surfaces += part.Mesh.GetSurfaceCount();
        }
        GD.Print($"{Asset}: {triangles} triangles, {surfaces} surfaces");
        foreach (var player in AssetRegistry.Descendants<AnimationPlayer>(craft))
            foreach (string clip in player.GetAnimationList())
                GD.Print($"clip {clip} {player.GetAnimation(clip).Length:F2} s");
        AddChild(people);
    }

    /// <summary>The light of Haven's coast (HavenCoast.Install) and a floor, without the coast.</summary>
    internal static void Light(Node3D on)
    {
        var sun = new DirectionalLight3D
        {
            ShadowEnabled = true, LightColor = new Color("ffebc8"), LightEnergy = .9f,
            DirectionalShadowMaxDistance = 60, ShadowNormalBias = .7f, ShadowBias = .045f,
        };
        Look.Sun(sun);
        on.AddChild(sun);
        sun.LookAtFromPosition(Vector3.Zero, new Vector3(-.64f, -.61f, -.31f), Vector3.Up);
        on.AddChild(new WorldEnvironment { Environment = new Godot.Environment
        {
            BackgroundMode = Godot.Environment.BGMode.Sky,
            Sky = new Godot.Sky { SkyMaterial = new ProceduralSkyMaterial
            {
                SkyTopColor = new Color("2f7fd6"), SkyHorizonColor = new Color("a9d3ee"),
                GroundHorizonColor = new Color("a9d3ee"), GroundBottomColor = new Color("8c7a6c"),
            } },
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("b8d5ef"), AmbientLightEnergy = .32f,
            ReflectedLightSource = Godot.Environment.ReflectionSource.Disabled,
            GlowEnabled = Look.Forward, GlowIntensity = .7f, GlowHdrThreshold = 1.2f,
        } });
        on.AddChild(new MeshInstance3D
        {
            Name = "floor", Mesh = new PlaneMesh { Size = new(400, 400) },
            MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("8d7f78"), Roughness = .95f },
        });
    }

    /// <summary>A colonist in a seat, feet at `at`, to see that the seats fit.</summary>
    private void Seat(string body, Vector3 at, float yaw, string clip)
    {
        new AssetRegistry(null).Attach(body, people, node =>
        {
            node.Position = at;
            node.RotationDegrees = new(0, yaw, 0);
            foreach (var player in AssetRegistry.Descendants<AnimationPlayer>(node))
            {
                player.Play(clip);
                player.Seek(.1, true);
            }
        });
    }

    private void Pose(bool shut)
    {
        foreach (var player in AssetRegistry.Descendants<AnimationPlayer>(craft))
            foreach (string clip in player.GetAnimationList())
            {
                player.Play(clip);
                player.Seek(shut ? player.GetAnimation(clip).Length : 0, true);
                player.Pause();
            }
    }

    public override void _Process(double delta)
    {
        var view = Views[frame / 4];
        if (frame % 4 == 0)
        {
            Pose(view.Shut);
            // +90 about their own X: exhausts straight down.
            foreach (string pod in new[] { "nacelle.l", "nacelle.r" })
                if (AssetRegistry.FindNode(craft, pod) is Node3D n) n.RotationDegrees = new(view.Tilt, 0, 0);
            people.Visible = view.Name.Contains("seated");
            // The first is the pilot: their own eye does not see their head.
            foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(people.GetChild(0)))
                if (part.Name.ToString().StartsWith("head")) part.Visible = !view.Name.EndsWith("pilot-eye");
            craft.Position = new(0, view.Shut && view.Name != "12-shut-cabin" ? 1.5f : 0, 0);
            eye.Fov = view.Fov;
            eye.LookAtFromPosition(craft.Position + view.Eye, craft.Position + view.Target, Vector3.Up);
            GetNode<Node3D>("floor").Visible = view.Eye.Y > 0;
        }
        if (++frame % 4 != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        bool saved = image != null && image.SavePng(Path.Combine(Folder, view.Name + ".png")) == Error.Ok;
        if (!saved) GD.PushError("Could not capture " + view.Name);
        if (saved && frame < Views.Length * 4) return;
        SetProcess(false);
        GetTree().Quit(saved ? 0 : 1);
    }
}
