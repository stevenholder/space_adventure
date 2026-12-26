using System.Collections.Generic;
using System.IO;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

// Source checkout only. Run with --resolution 1600x900 -- -shuttleCapture /absolute/folder -shuttle ship.lift.rivet
// The cargo ships of the home leg (docs/INTERPLANETARY.md): shut and open, from outside, in the hold and from 300 m.
internal partial class FreighterReview : Node3D
{
    public string Folder, Asset;
    private readonly Camera3D eye = new() { Near = .05f, Far = 4000, Current = true };
    private Node3D near, far;
    private readonly Node3D people = new(), load = new(), lots = new();
    private int frame;

    // In the vehicle's frame: +Z ahead, +X to the left of who looks ahead. Moved: the parts at their .end.
    // Load: with sealed lots, on a lift a heavy piece in their place. Far: the second level of detail.
    private readonly record struct View(string Name, Vector3 Eye, Vector3 Target, float Fov, bool Moved = false, bool Load = false, bool Far = false, bool Lots = false);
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
        new("15-lots", new(-7, 1.7f, -21), new(1.5f, 1.6f, -4), 70, true, Lots: true),
        new("16-lots-near", new(-4.6f, 1.7f, -9.5f), new(.3f, .7f, -14.6f), 55, true, Lots: true),
        new("17-lots-mark", new(4.4f, 1.5f, .8f), new(0, .7f, 5), 50, true, Lots: true),
        new("18-heavy", new(-7.5f, 2.6f, -15), new(0, 1.7f, -4), 70, true, true),
    };
    private static readonly View[] Carrier = {
        new("01-ahead", new(-62, 20, 138), new(0, 3, 40), 50),
        new("02-stern", new(58, 26, -138), new(0, 3, -35), 48),
        new("03-hatch-open", new(-52, 6, -9), new(-12, 4.5f, 1), 58, true),
        new("04-hatch-shut", new(-44, 9, 22), new(-12, 3.5f, 0), 52),
        new("05-hold", new(5, 1.7f, -70), new(-1, 4.6f, 10), 75),
        new("06-middle", new(9, 1.7f, -15), new(-6, 4, 8), 80, true),
        new("07-loaded", new(3, 1.7f, 2), new(0, 3.8f, 40), 80, false, true),
        new("08-side", new(-265, 8, 0), new(0, 5, 0), 38),
        new("09-above", new(80, 90, 70), new(0, 5, 0), 58),
        new("10-below", new(-70, -45, 90), new(0, 0, 10), 60),
        new("11-wheelhouse", new(-16, 24, 92), new(0, 16.5f, 70), 46),
        new("12-seated", new(-3.4f, 18.1f, 68.2f), new(1.5f, 17.3f, 73), 80),
        new("13-nose", new(-9, 4, 106), new(0, 3.5f, 80), 60),
        new("14-300m", new(-245, 45, 180), new(0, 5, 0), 34),
        new("15-300m-lod1", new(-245, 45, 180), new(0, 5, 0), 34, Far: true),
        new("16-ahead-lod1", new(-62, 20, 138), new(0, 3, 40), 50, Far: true),
        new("17-hold-lod1", new(5, 1.7f, -70), new(-1, 4.6f, 10), 75, Far: true),
        new("18-lots", new(-6, 1.7f, 55), new(1, 1, 66), 70, Load: true),
    };
    private View[] views;
    private bool line;

    public override void _Ready()
    {
        Directory.CreateDirectory(Folder);
        line = Asset.StartsWith("ship.carrier");
        views = line ? Carrier : Lift;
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
        Vector3[] stand = line ? new Vector3[] { new(5, 0, -56), new(-9, 0, -22), new(3, 0, 6), new(-10, 0, 0), new(8, 0, 30) }
            : new Vector3[] { new(3.5f, 0, -13), new(-5.5f, 0, 2), new(-20, -2, -22), new(-20, -2, 21) };
        for (int i = 0; i < stand.Length; i++) Stand(stand[i], 200 + i * 130, "idle");
        foreach (float x in line ? new[] { 1.1f, -1.1f } : new[] { .85f, -.85f })
            Stand(line ? new(x, 16.52f, 71) : new(x, 13.05f, 10.5f), 0, "sit_drive");
        AddChild(load);
        AddChild(lots);
        void Lot(Node3D under, string slot, string kind, int crates)
        {
            CargoHold.Place(line ? "carrier" : "lift", slot, out double x, out double z);
            var at = new Node3D { Position = new((float)x, 0, (float)z), RotationDegrees = new(0, line && crates == 0 ? 90 : 0, 0) };
            under.AddChild(at);
            LotPallet.Build(at, new LotRow { Class = kind, Qty = crates, Serial = crates == 0 ? "1" : "" }, assets);
        }
        foreach (string slot in line ? new[] { "A", "C", "E" } : new[] { "A" })
            if (line && slot != "E") foreach (var (n, kind, crates) in new[] { (1, "ammo", 6), (2, "armor", 6), (3, "weapon", slot == "A" ? 6 : 4) }) Lot(load, slot + n, kind, crates);
            else Lot(load, slot, "", 0);
        if (!line) foreach (var (slot, kind, crates) in new[] { ("A1", "ammo", 6), ("A2", "weapon", 5), ("A3", "armor", 4) }) Lot(lots, slot, kind, crates);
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
            (load.Visible, lots.Visible) = (view.Load, view.Lots);
            eye.Fov = view.Fov;
            eye.LookAtFromPosition(view.Eye, view.Target, Vector3.Up);
            GetNode<Node3D>("floor").Visible = !line && view.Eye.Y > -2;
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
