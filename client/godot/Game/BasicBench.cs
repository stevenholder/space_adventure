using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

// A view of the server's order, expressed against the local monotonic clock.
// Passing the deadline changes the display only. Collection is a server action.
internal sealed class BenchOrder
{
    public string Recipe { get; set; }
    public int Units { get; set; }
    public double Duration { get; set; }
    public double Remaining { get; set; }
    private readonly double received = Clock.Now;
    public double Left => System.Math.Max(0, Remaining - (Clock.Now - received));
    public float Progress => Duration > 0 ? Mathf.Clamp((float)(1 - Left / Duration),0,1) : 1;
    public bool Ready => Left <= 0;
}

// Common fabrication hardware bolted to the public worktop or the station cabinet.
// Local +Z faces the operator. All dimensions are in metres.
internal partial class BasicBench : Node3D
{
    private static readonly Color FrameColor = new("182938"), Trim = new("687e89"),
        Amber = new("ffa943"), Green = new("59f4ad"), Cyan = new("87e1f5");
    private Node3D head, beam, output, fill, lamp, screen;
    public bool Freestanding;
    private Label3D title, status;
    private WorkEffect sparks;
    private BenchOrder order;
    private bool finished;
    private int lastPercent = -1, lastSecond = -1;

    private MeshInstance3D Part(Node3D parent, Vector3 at, Vector3 size, Color color, bool glow = false)
    {
        var part = WorkEffect.Box(parent,size,color,glow);
        part.Position = at;
        return part;
    }

    private Label3D Line(Vector3 at, float height)
    {
        var label = new Label3D { FontSize = 56, PixelSize = height / 56,
            Position = at, Modulate = Cyan, OutlineSize = 0 };
        screen.AddChild(label);
        return label;
    }

    public override void _Ready()
    {
        // Recessed tray, runner, moving print head and interlock strip.
        Part(this,new(.29f,.022f,0),new(.92f,.044f,.61f),FrameColor);
        foreach (int side in new[]{-1,1})
        {
            Part(this,new(.29f+.44f*side,.06f,0),new(.045f,.056f,.61f),Trim);
            Part(this,new(.29f+.42f*side,.32f,-.24f),new(.07f,.63f,.08f),Trim);
            Part(this,new(.29f+.42f*side,.34f,-.194f),new(.023f,.41f,.012f),Cyan,true);
        }
        Part(this,new(.29f,.63f,-.22f),new(1,.11f,.14f),FrameColor);
        Part(this,new(.29f,.63f,-.145f),new(.94f,.025f,.016f),Trim);
        head = Part(this,new(.29f,.57f,-.06f),new(.17f,.15f,.4f),Trim);
        Part(head,new(0,-.11f,.117f),new(.068f,.08f,.065f),FrameColor);
        Part(head,new(0,-.154f,.117f),new(.04f,.014f,.04f),Cyan,true);
        beam = Part(this,Vector3.Zero,new(.004f,.004f,1),Cyan,true);
        beam.Hide();
        // A swivelling instrument above the vise stays legible from the aisle.
        screen = new Node3D { Position = new(-.52f,Freestanding ? .52f : .28f,0) };
        AddChild(screen);
        Part(this,new(-.52f,screen.Position.Y/2,0),new(.084f,screen.Position.Y,.09f),Trim);
        Part(screen,Vector3.Zero,new(.72f,.44f,.105f),FrameColor);
        foreach (int side in new[]{-1,1})
        {
            Part(screen,new(side*.34f,0,.043f),new(.022f,.39f,.037f),Trim);
            Part(screen,new(side*.26f,.202f,.054f),new(.097f,.012f,.01f),Amber);
        }
        Part(screen,new(0,0,.055f),new(.65f,.34f,.018f),new Color("081720"));
        title = Line(new(0,.095f,.071f),.037f);
        status = Line(new(0,-.096f,.071f),.039f);
        Part(screen,new(0,0,.071f),new(.56f,.032f,.012f),Trim);
        fill = Part(screen,new(0,0,.081f),new(.56f,.031f,.01f),Amber,true);
        lamp = Part(this,new(.29f,.038f,.312f),new(.83f,.021f,.012f),Cyan,true);
        Idle();
    }

    private void Idle()
    {
        title.Text = "BASIC FABRICATOR";
        title.PixelSize = .037f / 56;
        status.Text = "AVAILABLE";
        status.Modulate = Cyan;
        fill.Hide();
        head.Position = new(.29f,.57f,-.06f);
        Tint(lamp,Cyan);
        SetProcess(Freestanding);
    }

    private static void Tint(Node3D part, Color tint)
    {
        var material = (StandardMaterial3D)((MeshInstance3D)part).MaterialOverride;
        material.Emission = material.AlbedoColor = tint;
    }

    public void Present(BenchOrder next, Defs defs, AssetRegistry assets)
    {
        if (order == next) return;
        order = next;
        if (IsInstanceValid(output)) output.QueueFree();
        if (IsInstanceValid(sparks)) sparks.QueueFree();
        beam.Hide();
        if (next == null) { Idle(); return; }
        var recipe = defs.Recipes?.Find(r => r.Id == next.Recipe);
        string name = recipe?.Name ?? "Order";
        title.Text = (name + (next.Units > 1 ? $" ×{next.Units}" : "")).ToUpperInvariant();
        title.PixelSize = Mathf.Min(.037f,.95f / title.Text.Length) / 56;
        output = new Node3D { Position = new(.29f,.16f,.06f) };
        AddChild(output);
        string model = recipe?.Output == null ? "" : defs.ItemAsset(recipe.Output.Item);
        if (model.StartsWith("prop.component.") && assets.Has(model))
        {
            // Component GLBs share a base pivot. The tray top is 44 mm above the bench.
            assets.Attach(model,output,n => {
                n.Position = new(0,-.115f,0);
                n.RotationDegrees = new(0,-9,0);
            });
        }
        else if (model.StartsWith("weapon.") && assets.Has(model))
            {
                assets.Attach(model,output,n => n.RotationDegrees = new(0,90,36));
                Part(output,new(.08f,-.082f,0),new(.13f,.156f,.078f),Trim);
                Part(output,new(.08f,-.008f,0),new(.14f,.022f,.085f),FrameColor);
            }
        else
        {
            Part(output,Vector3.Zero,new(.39f,.18f,.27f),Trim);
            Part(output,new(0,.095f,0),new(.41f,.034f,.29f),FrameColor);
            Part(output,new(0,0,.138f),new(.16f,.036f,.008f),Green,true);
        }
        finished = false;
        lastPercent = lastSecond = -1;
        fill.Show();
        if (!order.Ready)
            sparks = WorkEffect.Start(this,new(.29f,.18f,.06f),(float)order.Left);
        SetProcess(true);
        _Process(0);
    }

    public override void _Process(double delta)
    {
        if (Freestanding && GetViewport().GetCamera3D() is Camera3D camera &&
            screen.GlobalPosition.DistanceSquaredTo(camera.GlobalPosition) < 36)
        {
            var local = ToLocal(camera.GlobalPosition) - screen.Position;
            screen.Rotation = new(-.19f,Mathf.Atan2(local.X,local.Z),0);
        }
        if (order == null || finished) return;
        float u = order.Progress;
        finished = order.Ready;
        int percent = (int)(100*u), seconds = Mathf.CeilToInt((float)order.Left);
        if (percent != lastPercent || seconds != lastSecond || finished)
        {
            lastPercent = percent;
            lastSecond = seconds;
            status.Text = finished ? "READY   /   COLLECT" : $"{percent}%    {seconds/60:00}:{seconds%60:00}";
            status.Modulate = finished ? Green : Amber;
            Tint(fill,status.Modulate);
            Tint(lamp,status.Modulate);
        }
        fill.Scale = new(Mathf.Max(.001f,u),1,1);
        fill.Position = new(-.28f+.28f*u,0,.081f);
        output.Position = new(.29f,.16f,finished ? .15f : .06f);
        beam.Visible = !finished && IsInstanceValid(sparks);
        if (beam.Visible)
        {
            var point = sparks.Contact;
            head.Position = new(point.X,.57f,-.06f);
            var emitter = head.Position + new Vector3(0,-.16f,.117f);
            beam.Position = (emitter+point)/2;
            beam.LookAt(ToGlobal(point),GlobalBasis.X);
            beam.Scale = new(1,1,emitter.DistanceTo(point));
        }
        if (finished)
        {
            head.Position = new(.64f,.57f,-.06f);
            if (IsInstanceValid(sparks)) sparks.QueueFree();
            SetProcess(Freestanding);
        }
    }
}
