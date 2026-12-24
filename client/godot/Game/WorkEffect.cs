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
    private readonly Node3D[] chips = new Node3D[18];
    private float elapsed, duration;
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
        fx.AddChild(new OmniLight3D { LightColor = new Color(hot ? "ff7920" : "92eaff"), OmniRange = .65f, LightEnergy = .55f });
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
        if (pryHands != null)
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
            chip.Position = tip.Position + v * (.32f * t) + Vector3.Down * (.49f * t * t);
            chip.Rotation = new(t * 5,angle,0);
            chip.Scale = Vector3.One * (1 - t);
        }
        if (u >= 1) QueueFree();
    }
}
