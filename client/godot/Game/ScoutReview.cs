using System.IO;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

// Source checkout only. Run with --resolution 1672x941 -- -shuttleCapture /absolute/folder -shuttle ship.scout[.rivet]
// The scout as the game draws it (Scout.cs), at each thing it does, without a server.
internal partial class ScoutReview : Node3D
{
    public string Folder, Asset = "ship.scout";
    private const int Settle = 14; // frames for the hands and the instruments
    private readonly Camera3D eye = new() { Near = .05f, Far = 4000, Current = true };
    private EntityView craft;
    private Node3D pilot;
    private Sfx sfx;
    private int frame;

    private enum Does { Stand, Open, Sit, Climb, Fly, Land, Fold }

    // In the vehicle's frame: +Z ahead, +X to the left of who looks ahead.
    private static readonly (string Name, Vector3 Eye, Vector3 Target, float Fov, Does Does)[] Views = {
        ("01-stand", new(9.5f,2.6f,10), new(0,1.35f,-.3f), 40, Does.Stand),
        ("02-open", new(9.5f,3.4f,9), new(.2f,1.9f,0), 42, Does.Open),
        ("03-ladder", new(4.6f,1.7f,4.2f), new(.3f,1.9f,.6f), 60, Does.Open),
        ("04-aft", new(8,3.4f,-10.5f), new(0,1.5f,-.6f), 40, Does.Stand),
        ("05-side", new(20,1.7f,0), new(0,1.5f,0), 30, Does.Stand),
        ("06-above", new(-6,10,8), new(0,1,0), 48, Does.Stand),
        ("07-pilot-eye", new(0,2.15f,.85f), new(0,2.05f,6), 75, Does.Fly),
        ("08-pilot-down", new(0,2.15f,.85f), new(0,1.55f,1.75f), 80, Does.Fly),
        ("09-pilot-stick", new(-.34f,1.86f,1.16f), new(0,1.62f,1.27f), 60, Does.Sit),
        ("10-pilot-throttle", new(.02f,1.88f,1.14f), new(.34f,1.62f,1.21f), 60, Does.Sit),
        ("11-seated", new(3.4f,2.9f,4.2f), new(0,2,.7f), 40, Does.Sit),
        ("12-climb", new(10,-1.5f,11), new(0,1.3f,0), 40, Does.Climb),
        ("13-fly", new(9,3.6f,-12), new(0,1.5f,0), 42, Does.Fly),
        ("14-below", new(5,-6,6), new(0,1,0), 60, Does.Land),
        ("15-belly-down", new(4.6f,-2.4f,6.2f), new(.2f,.75f,.6f), 41, Does.Climb),
        ("16-belly-half", new(4.6f,-2.4f,6.2f), new(.2f,.75f,.6f), 41, Does.Fold),
        ("17-belly-up", new(4.6f,-2.4f,6.2f), new(.2f,.75f,.6f), 41, Does.Fly),
        ("18-seated-side", new(3.2f,1.65f,1), new(0,1.5f,1), 24, Does.Sit),
        ("19-far", new(42,3,34), new(0,1.5f,0), 14, Does.Stand),
    };

    public override void _Ready()
    {
        Directory.CreateDirectory(Folder);
        AddChild(eye);
        ShuttleReview.Light(this);
        sfx = new Sfx(this);
        craft = new EntityView { Id = 1, Label = Asset, Root = new Node3D() };
        AddChild(craft.Root);
        var assets = new AssetRegistry(null);
        assets.Attach(Asset, craft.Root, node => craft.Model = node);
        assets.Attach("char.player", craft.Root, node => pilot = node);
        if (craft.Model != null && pilot != null) return;
        GD.PushError(Asset + " or its pilot did not load");
        SetProcess(false);
        GetTree().Quit(1);
    }

    public override void _Process(double delta)
    {
        var view = Views[frame / Settle];
        bool sits = view.Does >= Does.Sit, flies = view.Does > Does.Sit;
        if (frame % Settle == 0)
        {
            craft.Root.Position = new(0, view.Does switch { Does.Climb or Does.Fold => 4, Does.Land => 12, Does.Fly => 60, _ => 0 }, 0);
            craft.Root.RotationDegrees = view.Does == Does.Fly ? new(-4, 0, 6) : Vector3.Zero;
            craft.Root.GetNodeOrNull("scout-body")?.Free(); // so that the next begins as it should be
            pilot.Visible = sits;
            (pilot.Position, pilot.RotationDegrees) = (new(0, .9f, .85f), Vector3.Zero);
            foreach (var player in AssetRegistry.Descendants<AnimationPlayer>(pilot)) { player.Play("sit_drive"); player.Seek(.1, true); }
            foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(pilot)) // their own eye does not see it
                if (part.Name.ToString().StartsWith("head")) part.Visible = !view.Name.Contains("pilot-");
        }
        // Folding: from the first look, which has the gear out, to half of its way up.
        bool folds = view.Does == Does.Fold;
        ScoutBody.Of(craft, sfx).Tend(folds ? 1 / 15f : 1 / 30f, new ScoutFeed
        {
            Ours = sits, Taken = sits, Asked = view.Does == Does.Open, Pilot = sits ? pilot : null, Hull = .82f,
            Up = new Vec3(0, 1, 0), Datum = -12, Ground = folds && frame % Settle > 0 ? 40 : craft.Root.Position.Y,
            Vel = view.Does switch { Does.Climb => new(0, 2, 1), Does.Fold => new(0, 4, 1), Does.Fly => Frame.ToSim(craft.Root.GlobalBasis.Z) * 38, Does.Land => new(0, -4, 1), _ => default },
            Flown = flies ? new FlightInput { Thrust = view.Does == Does.Land ? 0 : 1, YawRate = .7, PitchRate = -.4 } : default,
            Mark = Frame.Where(new Vector3(500, 40, 1800)), MarkName = "Kiln",
        });
        Transform3D at = craft.Root.GlobalTransform;
        eye.Fov = view.Fov;
        eye.Near = view.Name == "18-seated-side" ? 2.95f : .05f; // cut open at the edge of the seat
        eye.LookAtFromPosition(at * view.Eye, at * view.Target, view.Name.Contains("pilot-") ? at.Basis.Y : Vector3.Up);
        if (++frame % Settle != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        bool saved = image != null && image.SavePng(Path.Combine(Folder, view.Name + ".png")) == Error.Ok;
        GD.Print($"{Asset} {view.Name}: {ScoutBody.Of(craft, sfx).Describe()}");
        if (!saved) GD.PushError("Could not capture " + view.Name);
        if (saved && frame < Views.Length * Settle) return;
        SetProcess(false);
        GetTree().Quit(saved ? 0 : 1);
    }
}
