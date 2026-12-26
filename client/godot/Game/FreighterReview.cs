using System.Collections.Generic;
using System.IO;
using System.Linq;
using Godot;

namespace SpaceAdventure.Game;

// Source checkout only. Run with --resolution 1600x900 -- -shuttleCapture /absolute/folder -shuttle ship.lift.rivet
// The cargo ships of the home leg (docs/INTERPLANETARY.md): shut and open, from outside, in the hold and from 300 m.
internal partial class FreighterReview : Node3D
{
    public string Folder, Asset;
    private readonly Camera3D eye = new() { Near = .05f, Far = 4000, Current = true };
    private Node3D near, far;
    private readonly Node3D people = new(), load = new();
    private int frame;

    // In the vehicle's frame: +Z ahead, +X to the left of who looks ahead. Moved: the parts at their .end.
    // Load: the heaviest piece in its place. Far: the second level of detail.
    private readonly record struct View(string Name, Vector3 Eye, Vector3 Target, float Fov, bool Moved = false, bool Load = false, bool Far = false);
    private static readonly View[] Lift = {
        new("01-ahead", new(-34, 6, 40), new(0, 5.5f, 0), 46),
        new("02-stern", new(27, 7, -47), new(0, 5, -4), 48),
        new("03-open", new(-13, 1.7f, -45), new(0, 5, -5), 50, true),
        new("04-hold", new(-4, 1.7f, -20.5f), new(1, 3.4f, 8), 80, true),
        new("05-hold-out", new(4.5f, 1.7f, 10.5f), new(-1, 3.2f, -22), 80, true),
        new("06-loaded", new(-7, 1.7f, -21), new(1.5f, 3.6f, 4), 80, true, true),
        new("07-side", new(-70, 6, 0), new(0, 5.5f, 0), 34),
        new("08-above", new(24, 38, 30), new(0, 5, 0), 50),
        new("09-below-gear-up", new(-26, -12, 26), new(0, 3, 0), 52, true),
        new("10-cockpit", new(-7.5f, 18.5f, 21), new(0, 13.6f, 10), 42),
        new("11-gear", new(-19, .2f, 20), new(-12.5f, 2, 8), 60),
        new("12-300m", new(-190, 25, 232), new(0, 5, 0), 20),
        new("13-300m-lod1", new(-190, 25, 232), new(0, 5, 0), 20, Far: true),
        new("14-ahead-lod1", new(-34, 6, 40), new(0, 5.5f, 0), 46, Far: true),
    };
    private View[] views;

    public override void _Ready()
    {
        Directory.CreateDirectory(Folder);
        views = Lift;
        AddChild(eye);
        ShuttleReview.Light(this);
        GetNode<Node3D>("floor").Position = new(0, -2, 0);
        var assets = new AssetRegistry(null);
        assets.Attach(Asset, this, node => near = node);
        assets.Attach(Asset + ".lod1", this, node => far = node);
        if (near == null || far == null)
        {
            GD.PushError(Asset + " did not load");
            SetProcess(false);
            GetTree().Quit(1);
            return;
        }
        // The hold's own light, one lamp at each lamp.hold.<n>.
        foreach (Node3D ship in new[] { near, far })
            for (int i = 1; AssetRegistry.FindNode(ship, $"lamp.hold.{i}") is Node3D at; i++)
                at.AddChild(new OmniLight3D { LightColor = new Color("ffe9cc"), LightEnergy = 1.1f, OmniRange = 15, OmniAttenuation = 1.2f });
        foreach (Node3D ship in new[] { near, far })
        {
            var parts = AssetRegistry.Descendants<MeshInstance3D>(ship).ToList();
            GD.Print($"{ship.Name}: {parts.Sum(p => p.Mesh.GetFaces().Length / 3)} triangles, {parts.Sum(p => p.Mesh.GetSurfaceCount())} surfaces, {parts.Count} meshes");
        }
        AddChild(people);
        Stand(new(3.5f, 0, -13), 200, "idle");
        Stand(new(-5.5f, 0, 2), 60, "idle");
        Stand(new(-20, -2, -22), 30, "idle");
        Stand(new(-20, -2, 21), 150, "idle");
        Stand(new(.85f, 13.05f, 10.5f), 0, "sit_drive");
        Stand(new(-.85f, 13.05f, 10.5f), 0, "sit_drive");
        AddChild(load);
        load.AddChild(new MeshInstance3D
        {
            Mesh = new Godot.BoxMesh { Size = new(12, 8, 24) }, Position = new(0, 4, -5),
            MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("c9c2b4"), Roughness = .8f },
        });
    }

    private void Stand(Vector3 at, float yaw, string clip) =>
        new AssetRegistry(null).Attach("char.player", people, node =>
        {
            node.Position = at;
            node.RotationDegrees = new(0, yaw, 0);
            foreach (var player in AssetRegistry.Descendants<AnimationPlayer>(node))
            {
                player.Play(clip);
                player.Seek(.1, true);
            }
        });

    private readonly Dictionary<Node3D, Transform3D> rest = new();

    /// <summary>Every part.x to where its part.x.end is, or back.</summary>
    private void Pose(Node3D ship, bool moved)
    {
        foreach (var end in AssetRegistry.Descendants<Node3D>(ship).Where(n => n.Name.ToString().StartsWith("part") && n.Name.ToString().EndsWith("end")).ToList())
        {
            string name = end.Name.ToString();
            if (AssetRegistry.FindNode(ship, name[..^4]) is not Node3D part) { GD.PushError(name + " has no part"); continue; }
            rest.TryAdd(part, part.Transform);
            part.Transform = moved ? end.Transform : rest[part];
        }
    }

    public override void _Process(double delta)
    {
        var view = views[frame / 6];
        if (frame % 6 == 0)
        {
            (near.Visible, far.Visible) = (!view.Far, view.Far);
            Pose(near, view.Moved);
            Pose(far, view.Moved);
            load.Visible = view.Load;
            eye.Fov = view.Fov;
            eye.LookAtFromPosition(view.Eye, view.Target, Vector3.Up);
            GetNode<Node3D>("floor").Visible = view.Eye.Y > -2;
        }
        if (++frame % 6 != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        bool saved = image != null && image.SavePng(Path.Combine(Folder, view.Name + ".png")) == Error.Ok;
        if (!saved) GD.PushError("Could not capture " + view.Name);
        if (saved && frame < views.Length * 6) return;
        SetProcess(false);
        GetTree().Quit(saved ? 0 : 1);
    }
}
