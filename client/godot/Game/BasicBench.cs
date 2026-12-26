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
    /// <summary>The orders behind this one, the next first; only a table's first order carries them, and the table's limit.</summary>
    public System.Collections.Generic.List<BenchOrder> Queue { get; set; }
    public int Limit { get; set; }

    /// <summary>The same orders, near enough in time: nothing to draw again.</summary>
    public static bool Same(BenchOrder a, BenchOrder b)
    {
        if (a == null || b == null) return a == b;
        var x = a.All();
        var y = b.All();
        if (a.Limit != b.Limit || x.Count != y.Count) return false;
        for (int i = 0; i < x.Count; i++)
            if (x[i].Recipe != y[i].Recipe || x[i].Units != y[i].Units || System.Math.Abs(x[i].Left - y[i].Left) > .25) return false;
        return true;
    }

    /// <summary>Everything in the table, the oldest first.</summary>
    public System.Collections.Generic.List<BenchOrder> All()
    {
        var all = new System.Collections.Generic.List<BenchOrder> { this };
        if (Queue != null) all.AddRange(Queue);
        return all;
    }
    /// <summary>What the machine works on now; the last one made when it is idle.</summary>
    public BenchOrder Current { get { var all = All(); return all.Find(o => !o.Ready) ?? all[^1]; } }
    public int Stored => All().FindAll(o => o.Ready).Count;
    public int Working => All().FindAll(o => !o.Ready).Count;
}

// Common fabrication hardware bolted to the public worktop or the station cabinet.
// Local +Z faces the operator. All dimensions are in metres.
internal partial class BasicBench : Node3D
{
    private static readonly Color FrameColor = new("1b1e21"), Trim = new("82878b"),
        Amber = new("ffa943"), Green = new("59f4ad"), Cyan = new("87e1f5");
    public AssetRegistry Assets;
    public bool Forge, RaisedBed;
    public string Station => Forge ? "forge" : "bench";
    public static string Kit(bool forge) => forge ? "prop.press" : "prop.fabricator";
    private Color Accent => Forge ? Amber : Cyan;
    private Node3D bed, head, beam, output, fill, lamp, screen;
    private Label3D title, status, tally;
    private WorkEffect sparks;
    private BenchOrder order;
    private bool finished;
    /// <summary>An order just finished: the owner shows the table's next one.</summary>
    public System.Action Done;
    private int lastPercent, lastSecond;
    private float surface;
    private StandardMaterial3D billet;
    private OmniLight3D heat;
    private Vector3 Park => Forge ? new(0,.31f,0) : new(.253f,.36f,0);

    private static Node3D Part(Node3D parent, Vector3 at, Vector3 size, Color color, bool glow = false)
    {
        var part = WorkEffect.Box(parent,size,color,glow);
        part.Position = at;
        return part;
    }

    private static Label3D Line(Node3D parent, Vector3 at, float height, Color color, string text = "")
    {
        var label = new Label3D { FontSize = 56, PixelSize = height / 56, Text = text,
            Position = at, Modulate = color, OutlineSize = 0, Shaded = false, DoubleSided = false };
        parent.AddChild(label);
        return label;
    }

    public override void _Ready()
    {
        // Both instruments are bolted to the deck. Keep the approach side
        // clear and place the operator panel beside the moving tool.
        float side = Forge ? -1 : 1;
        float riser = RaisedBed ? .078f : 0;
        if (RaisedBed)
        {
            Part(this,new(side*.32f,.033f,0),new(.92f,.066f,.69f),FrameColor);
            Part(this,new(side*.32f,.071f,0),new(.954f,.014f,.703f),Trim);
        }
        bed = new Node3D { Position = new(side*.32f,riser,0) };
        AddChild(bed);
        Assets.Attach(Kit(Forge)+"_bridge",bed,null);
        head = new Node3D();
        bed.AddChild(head);
        Assets.Attach(Kit(Forge)+"_tool",head,null);
        if (Forge)
        {
            heat = new OmniLight3D { LightColor=new Color("ff641f"), OmniRange=.88f, LightEnergy=0 };
            bed.AddChild(heat);
        }
        else
        {
            beam = Part(bed,Vector3.Zero,new(.009f,.009f,1),Cyan,true);
            Part(head,new(0,.162f,.144f),new(.112f,.01f,.009f),Cyan,true);
        }
        // Work lights, illuminated side rails and a recessed status strip.
        foreach (int i in new[]{-1,1})
        {
            Part(bed,new(i*.448f,.121f,0),new(.017f,.006f,.48f),Accent,true);
            Part(bed,new(i*.372f,.343f,-.203f),new(.015f,.295f,.009f),Accent,true);
        }
        Part(bed,new(0,.565f,-.199f),new(.62f,.009f,.039f),Accent,true);
        lamp = Part(bed,new(0,.024f,.375f),new(.72f,.013f,.009f),Accent,true);
        // Both machine fronts face local +Z. Cant the fixed controls toward the operator.
        screen = new Node3D { Position=new(-side*.549f, RaisedBed ? .255f : .205f,0),
            RotationDegrees=new(RaisedBed ? -26 : -44,side*12,0) };
        AddChild(screen);
        Part(this,new(-side*.549f,.039f,0),new(.525f,.078f,.51f),FrameColor);
        Part(this,new(-side*.549f,.107f,-.074f),new(.396f,.165f,.17f),Trim);
        Assets.Attach("prop.work_console",screen,null);
        var glass = Part(screen,new(0,.01f,.052f),new(.606f,.343f,.009f),new Color("06141e"));
        ((StandardMaterial3D)((MeshInstance3D)glass).MaterialOverride).ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded;
        Line(screen,new(0,.145f,.061f),.022f,Accent,Forge ? "F O R G E     /     0 2" : "F A B     /     0 1");
        title = Line(screen,new(0,.066f,.061f),.042f,Colors.White);
        status = Line(screen,new(0,-.101f,.061f),.034f,Accent);
        Part(screen,new(0,-.016f,.061f),new(.53f,.028f,.006f),Trim);
        tally = Line(screen,new(0,-.146f,.061f),.02f,Trim);
        fill = Part(screen,new(0,-.016f,.066f),new(.53f,.028f,.005f),Amber,true);
        Idle();
    }

    /// <summary>The line under the clock: what waits its turn and what is stored.</summary>
    public void Tally(int waiting, int stored)
    {
        string text = (waiting > 0 ? $"NEXT {waiting}" : "") + (waiting > 0 && stored > 0 ? "   /   " : "") + (stored > 0 ? $"STORED {stored}" : "");
        if (tally.Text == text) return;
        tally.Text = text;
        tally.Modulate = stored > 0 ? Green : Trim;
    }

    private void Idle()
    {
        title.Text = Forge ? "THERMAL PRESS" : "WORKBENCH";
        title.PixelSize = .042f / 56;
        status.Text = "AVAILABLE";
        status.Modulate = Accent;
        fill.Hide();
        head.Position = Park;
        beam?.Hide();
        if (Forge) heat.LightEnergy = 0;
        Tint(lamp,Accent);
        SetProcess(false);
    }

    private static void Tint(Node3D part, Color tint)
    {
        var material = (StandardMaterial3D)((MeshInstance3D)part).MaterialOverride;
        material.Emission = material.AlbedoColor = tint;
    }

    private void LoadPress(RecipeDef recipe)
    {
        string item = recipe?.Output?.Item;
        bool plate = item == "mat.plate.steel";
        billet = new StandardMaterial3D {
            AlbedoColor = item == "mat.ingot.copper" ? new Color("cf794d") : Trim,
            Roughness = .32f, Metallic = .72f, EmissionEnabled = true, Emission = new Color("ff490a")
        };
        // The die bears on a single workpiece. The rest of the batch is
        // stacked for collection once the last stroke finishes.
        surface = plate ? .093f : .135f;
        for (int i=0; i<Mathf.Min(order.Units,3); i++)
        {
            float h = surface-.06f;
            var blank = new MeshInstance3D { Mesh = new Godot.BoxMesh { Size = new(plate ? .42f : .34f,h,.17f) }, MaterialOverride = billet };
            blank.Position = new(0,.06f+(i+.5f)*h,.04f);
            blank.Visible = i==0;
            output.AddChild(blank);
        }
    }

    // Models made to lie on the tray: base at the origin, at most 0.4 m wide.
    private static readonly string[] OnTray = { "prop.component.", "mat.", "ammo.", "mod.", "gadget.", "consumable.", "charm." };

    public void Present(BenchOrder next, Defs defs, AssetRegistry assets)
    {
        if (order == next) return;
        order = next;
        if (IsInstanceValid(output)) output.QueueFree();
        if (IsInstanceValid(sparks)) sparks.QueueFree();
        if (next == null) { Idle(); return; }
        var recipe = defs.Recipes?.Find(r => r.Id == next.Recipe);
        title.Text = ((recipe?.Name ?? "Order") + (next.Units > 1 ? $" ×{next.Units}" : "")).ToUpperInvariant();
        title.PixelSize = Mathf.Min(.042f,.87f/title.Text.Length) / 56;
        output = new Node3D();
        bed.AddChild(output);
        string model = recipe?.Output == null ? "" : defs.ItemAsset(recipe.Output.Item);
        surface = .14f;
        if (Forge) LoadPress(recipe);
        else if (System.Array.Exists(OnTray, model.StartsWith) && assets.Has(model))
            assets.Attach(model,output,n => {
                n.Position = new(0,.06f,.04f);
                n.RotationDegrees = new(0,-9,0);
            });
        else if (model.StartsWith("weapon.") && assets.Has(model))
        {
            assets.Attach(model,output,n => {
                n.Position = new(0,.194f,.036f);
                n.RotationDegrees = new(0,90,36);
            });
            Part(output,new(.08f,.137f,0),new(.13f,.156f,.078f),Trim);
            Part(output,new(.08f,.214f,0),new(.14f,.022f,.085f),FrameColor);
            surface = .234f;
        }
        else
        {
            Part(output,new(0,.13f,0),new(.39f,.14f,.27f),Trim);
            Part(output,new(0,.21f,0),new(.41f,.034f,.29f),FrameColor);
            Part(output,new(0,.13f,.138f),new(.16f,.036f,.008f),Green,true);
            surface = .226f;
        }
        finished = false;
        lastPercent = lastSecond = -1;
        fill.Show();
        if (!order.Ready)
            sparks = WorkEffect.Start(bed,new(0,surface-.035f,.04f),(float)order.Left, hot: Forge);
        SetProcess(true);
        _Process(0);
    }

    public override void _Process(double delta)
    {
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
        fill.Position = new(-.265f+.265f*u,-.016f,.066f);
        if (Forge)
        {
            float stroke = finished ? 0 : Mathf.Pow(Mathf.Abs(Mathf.Sin((float)order.Left * 4)), 5);
            head.Position = Park.Lerp(new(0,surface,0),stroke);
            if (IsInstanceValid(sparks)) sparks.Visible = stroke > .56f;
            billet.EmissionEnergyMultiplier = finished ? 0 : 1.3f + 1.2f*stroke;
            heat.Position = new(0,.2f,.14f);
            heat.LightEnergy = finished ? 0 : .42f+stroke;
        }
        else
        {
            beam.Visible = !finished && IsInstanceValid(sparks);
            if (beam.Visible)
            {
                var point = sparks.Contact;
                head.Position = new(point.X,.36f,point.Z-.04f);
                var emitter = head.Position + new Vector3(0,0,.04f);
                beam.Position = (emitter+point)/2;
                beam.LookAt(bed.ToGlobal(point),bed.GlobalBasis.X);
                beam.Scale = new(1,1,emitter.DistanceTo(point));
            }
        }
        if (finished)
        {
            head.Position = Park;
            foreach (Node3D piece in output.GetChildren()) piece.Show();
            output.Position = new(0,0,.092f);
            if (IsInstanceValid(sparks)) sparks.QueueFree();
            SetProcess(false);
            Done?.Invoke();
        }
    }
}
