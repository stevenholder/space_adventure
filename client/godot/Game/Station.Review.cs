using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    // Run the actual collision capsule to each interaction point at walking speed.
    private static readonly Vector3[] Route = {
        new(8,0,6), new(20,0,6), new(32,0,6), new(32,0,.5f),
        new(36,0,.5f), new(36,0,18), new(42,0,18)
    };
    private int leg;
    private float rangeSeconds;
    private bool direct;

    private void Review(float dt)
    {
        if (leg == 0 && walker.Position.Z == 18 && !walker.TestMove(walker.GlobalTransform,Vector3.Right * 16))
        {
            Fail("skip door open without confirmation");
            return;
        }
        Vector3 diff = Route[leg]-walker.Position;
        if (diff.Length() > .001f)
        {
            if (!direct && (leg == 2 || leg == 3)) rangeSeconds += dt;
            Walk(diff.LimitLength(Speed*dt));
            if (walker.Position.DistanceTo(Route[leg]) >= diff.Length()) Fail($"blocked on leg {leg}");
            return;
        }
        if (leg == 3 && (!walker.TestMove(walker.GlobalTransform, Vector3.Forward*4) || rangeSeconds >= 60))
        {
            Fail("range barrier or timing");
            return;
        }
        if (++leg < Route.Length) return;
        if (!direct)
        {
            GD.Print($"Station bench to range: {rangeSeconds:F2} s at {Speed} m/s");
            ResetWalk();
            Bypass(true);
            direct = true;
            leg = 5;
            return;
        }
        GD.Print("STATION PASS: training, firing barrier, closed gate and direct dock route");
        GetTree().Quit();
        SetPhysicsProcess(false);
    }

    private void Fail(string why)
    {
        GD.PushError($"Station review failed at {walker.Position}: {why}");
        SetPhysicsProcess(false);
        GetTree().Quit(1);
    }

    private static readonly (string Name, float X, float Z, float Yaw, float Pitch)[] Shots = {
        ("01-arrivals",8,18,38,0), ("02-salvage",8,11,0,4),
        ("03-fabrication",16,8,-60,0), ("04-range",32,.5f,0,0),
        ("05-dock",36,8,180,0), ("06-observation",8,17,125,0),
        ("07-departures",34,15,139,0), ("08-airlock",34,18,-90,0),
        ("09-skip",15,18,-90,0), ("10-seat",3.2f,16.7f,86,-21),
        ("11-threshold",6.5f,15.6f,-21,-18)
    };
    private int frame;
    private int warmup = 18; // Let the one-shot reflection probe finish before the first capture.
    public override void _Process(double delta)
    {
        if (Capture == null || Check) return;
        if (warmup-- > 0) return;
        var shot = Shots[frame / 6];
        walker.Position = new(shot.X,0,shot.Z);
        walker.RotationDegrees = new(0,shot.Yaw,0);
        eye.RotationDegrees = new(shot.Pitch,0,0);
        if (++frame % 6 != 0) return;
        using var image = GetViewport().GetTexture().GetImage();
        if (image == null || image.SavePng(System.IO.Path.Combine(Capture,shot.Name+".png")) != Error.Ok)
        {
            Fail("capture requires a rendered window and writable destination folder");
            SetProcess(false);
            return;
        }
        if (frame == Shots.Length * 6) { SetProcess(false); GetTree().Quit(); }
    }
}
