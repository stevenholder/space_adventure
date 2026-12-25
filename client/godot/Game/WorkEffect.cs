using Godot;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game;

internal static class WorkBar
{
    public static Control Create(Node parent)
    {
        var bar = Styles.Progress(0f, Styles.Amber, "", 300f);
        bar.CustomMinimumSize = new(330, 24);
        foreach (Node child in bar.GetChildren())
            if (child is Label label)
            {
                label.AddThemeFontSizeOverride("font_size",17);
                label.AddThemeConstantOverride("outline_size",4);
                label.VerticalAlignment = VerticalAlignment.Center;
            }
        Styles.Pin(bar, Control.LayoutPreset.Center, 0, 42);
        bar.Visible = false;
        parent.AddChild(bar);
        return bar;
    }

    public static void Set(Control bar, float fraction, string label)
    {
        if (bar == null) return;
        bar.Visible = fraction >= 0;
        if (!bar.Visible) return;
        foreach (Node n in bar.GetChildren())
        {
            if (n is ColorRect fill) Styles.SetFill(fill, Mathf.Clamp(fraction, 0, 1));
            if (n is Label text) text.Text = label;
        }
    }
}

// A local, non-interactive workpiece. Both scenes drive it from server time.
internal partial class WorkEffect : Node3D
{
    private Node3D tip;
    private ViewModel pryHands;
    private readonly MeshInstance3D[] chips = new MeshInstance3D[18];
    private float elapsed, duration;
    private bool mining;
    private Vector3 outward;
    private OmniLight3D flash;

    private ViewModel drillHands;
    private Node3D beam;
    public static WorkEffect Mine(Node3D parent, Node3D ore, Vector3 eye, float seconds, ViewModel hands)
    {
        var fx = Start(parent, Vector3.Zero, seconds, hot:true);
        fx.mining = true;
        fx.AimAt(ore, eye);
        if (hands.MiningEmitter != null)
        {
            fx.drillHands = hands;
            fx.beam = new Node3D { Visible=false };
            fx.AddChild(fx.beam);
            foreach (var (radius, tint) in new[] { (.0027f,"fff6d3ff"), (.0055f,"ff9f33cf"), (.012f,"ff65172b") })
                fx.beam.AddChild(new MeshInstance3D {
                    Mesh = new CylinderMesh { TopRadius=radius, BottomRadius=radius, Height=1, RadialSegments=10 },
                    CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                    MaterialOverride = new StandardMaterial3D {
                        AlbedoColor = new Color(tint), ShadingMode=BaseMaterial3D.ShadingModeEnum.Unshaded,
                        Transparency=BaseMaterial3D.TransparencyEnum.Alpha, BlendMode=BaseMaterial3D.BlendModeEnum.Add
                    }
                });
        }
        for (int i = 0; i < fx.chips.Length; i++)
        {
            var piece = fx.chips[i];
            if (i % 3 == 0)
            {
                piece.Mesh = new SphereMesh { Radius=.034f, Height=.048f, RadialSegments=5, Rings=1 };
                piece.MaterialOverride = new StandardMaterial3D {
                    AlbedoColor = new Color(i%2==0 ? "675750" : "bd7848"), Roughness=.88f
                };
            }
        }
        return fx;
    }

    /// <summary>The crowbar's end on rock: stone chips off the face at each blow, nothing between them.</summary>
    private ViewModel blows;
    public static WorkEffect Blows(Node3D parent, Node3D ore, Vector3 eye, float seconds, ViewModel hands)
    {
        var fx = Start(parent, Vector3.Zero, seconds);
        fx.mining = true;
        fx.AimAt(ore, eye);
        fx.mining = false;
        fx.blows = hands;
        fx.tip.Visible = fx.flash.Visible = false;
        for (int i = 0; i < fx.chips.Length; i++)
        {
            fx.chips[i].Visible = false;
            fx.chips[i].Mesh = new SphereMesh { Radius=.012f+.006f*(i%3), Height=.03f, RadialSegments=5, Rings=1 };
            fx.chips[i].MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color(i%3==0 ? "8d8378" : i%3==1 ? "675750" : "a89a88"), Roughness=.9f };
        }
        return fx;
    }

    // Sample once per mesh swap rather than raycasting every render frame.
    internal void AimAt(Node3D ore, Vector3 eye)
    {
        if (!mining) return;
        Vector3 target = ((Node3D)GetParent()).ToGlobal(Vector3.Up*.46f);
        float nearest = float.MaxValue;
        Vector3 hit = target;
        foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(ore))
        {
            if (mi.Mesh == null) continue;
            var faces = mi.Mesh.GetFaces();
            var from = mi.ToLocal(eye);
            var to = mi.ToLocal(target);
            for (int i=0; i+2<faces.Length; i+=3)
            {
                var ray = Geometry3D.RayIntersectsTriangle(from, (to-from).Normalized(), faces[i],faces[i+1],faces[i+2]);
                if (ray.VariantType != Variant.Type.Vector3) continue;
                var p = mi.ToGlobal(ray.AsVector3());
                float d = p.DistanceSquaredTo(eye);
                if (d < nearest) { nearest=d; hit=p; }
            }
        }
        var normal = (eye-hit).Normalized();
        outward = GlobalBasis.Inverse()*normal;
        GlobalPosition = hit + .025f*normal;
    }
    public Vector3 Contact => tip.Position + Position;
    public float Progress => Mathf.Clamp(elapsed / duration, 0, 1);

    public static WorkEffect Start(Node3D parent, Vector3 position, float seconds, ViewModel pryHands = null, bool hot = false)
    {
        var fx = new WorkEffect { pryHands = pryHands, Position = position, duration = Mathf.Max(.01f,seconds) };
        parent.AddChild(fx);
        fx.tip = Box(fx, new(.016f,.023f,.016f), new Color(hot ? "ff9236" : "abfaff"), true);
        for (int i = 0; i < fx.chips.Length; i++)
            fx.chips[i] = Box(fx, new(.008f,.008f,i%4 == 0 ? .012f : .043f),
                new Color(i%4 == 0 ? "676f78" : i%2 == 0 ? "ff9a39" : "ffe8ad"), i%4 != 0);
        fx.flash = new OmniLight3D { LightColor = new Color(hot ? "ff7920" : "92eaff"), OmniRange = .65f, LightEnergy = .55f };
        fx.AddChild(fx.flash);
        return fx;
    }

    public static MeshInstance3D Box(Node3D parent, Vector3 size, Color color, bool glow)
    {
        var mesh = new MeshInstance3D {
            Mesh = new Godot.BoxMesh { Size = size },
            MaterialOverride = new StandardMaterial3D { AlbedoColor = color,
                Metallic = .55f, Roughness = .32f, EmissionEnabled = glow, Emission = color, EmissionEnergyMultiplier = 2 },
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        };
        parent.AddChild(mesh);
        return mesh;
    }

    public override void _Process(double delta)
    {
        elapsed += (float)delta;
        float u = Progress;
        if (blows != null)
        {
            float age = blows.SinceBlow;
            var side = Vector3.Up.Cross(outward).Normalized();
            for (int i = 0; i < chips.Length; i++)
            {
                float a = i * 2.4f, k = .55f + .45f * (i % 5) / 4f;
                var v = outward * (.7f + .5f * k) + side * (Mathf.Cos(a) * 1.1f * k) + Vector3.Up * (.9f * k + .7f * Mathf.Sin(a));
                chips[i].Visible = age is >= 0 and < .42f;
                chips[i].Position = v * age + Vector3.Down * (4.9f * age * age);
                chips[i].Rotation = new(age * 11, a, age * 7);
                chips[i].Scale = Vector3.One * (1f - Mathf.Max(0f, age) / .42f * .6f);
            }
            if (u >= 1) QueueFree();
            return;
        }
        if (mining)
        {
            float pulse = .5f + .5f*Mathf.Sin(elapsed*43);
            tip.Position = new(.012f*Mathf.Sin(elapsed*17),.008f*Mathf.Cos(elapsed*22),0);
            tip.Scale = Vector3.One*(1.3f+pulse);
            flash.LightEnergy = .16f+.47f*pulse;
            flash.Position = outward*.09f;
            if (beam != null)
            {
                beam.Visible = drillHands.LaserOn;
                if (beam.Visible)
                {
                    var start = drillHands.MiningEmitter.GlobalPosition;
                    var end = tip.GlobalPosition;
                    var deltaBeam = end - start;
                    var y = deltaBeam.Normalized();
                    var x = y.Cross(Mathf.Abs(y.Y) > .98f ? Vector3.Right : Vector3.Up).Normalized();
                    beam.GlobalTransform = new Transform3D(new Basis(x,deltaBeam,x.Cross(y)), (start+end)*.5f);
                }
            }
        }
        else if (pryHands != null)
        {
            Visible = pryHands.Prying && elapsed > .22f;
            tip.Position = ToLocal(pryHands.PryContact(GlobalPosition));
        }
        else tip.Position = new(.14f * Mathf.Sin(elapsed * 5), .035f, .05f * Mathf.Cos(elapsed * 8));
        for (int i = 0; i < chips.Length; i++)
        {
            float t = (elapsed * 2.6f + i * .38197f) % 1;
            float angle = i * 2.4f;
            var v = new Vector3(Mathf.Cos(angle), .35f + i%5 * .18f, Mathf.Sin(angle));
            var chip = chips[i];
            if (mining)
            {
                bool stone = i%3==0;
                t = (elapsed*(stone ? 2.25f : 4.2f) + i*.38197f) % 1f;
                var side = Vector3.Up.Cross(outward).Normalized();
                float age = t*(stone ? .445f : .238f);
                var velocity = outward*(.66f+.11f*(i%4)) + side*(Mathf.Cos(angle)*1.45f)
                    + Vector3.Up*(.74f+1.25f*Mathf.Sin(angle));
                chip.Position = tip.Position + velocity*age + Vector3.Down*(4.9f*age*age);
                chip.Rotation = new(t*7,angle,t*5);
                chip.Scale = Vector3.One*(1f-t*t)*(stone ? 1.17f : .82f);
                chip.Visible = chip.Position.Y+Position.Y > .015f;
                continue;
            }
            chip.Position = tip.Position + v * (.32f * t) + Vector3.Down * (.49f * t * t);
            chip.Rotation = new(t * 5,angle,0);
            chip.Scale = Vector3.One * (1 - t);
        }
        if (u >= 1) QueueFree();
    }
}
