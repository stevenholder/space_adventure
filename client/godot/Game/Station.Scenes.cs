using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    // Captions never own a checkpoint. Arrival and certification play over live input.
    private enum SceneCue { None, Arrival, Certified, Approach }
    private SceneCue cue;
    private double cueTime;
    private PanelContainer caption;
    private Label heading, narration;
    private Camera3D feed;
    private Node3D chart;
    private Godot.Environment chartLighting;

    private bool AtDock => step is "qualified" or "skipped" &&
        walker.Position.DistanceTo(new Vector3(39,0,18)) <= 3.5f;
    private string DockHint => AtDock
        ? starterCells == 0 ? "P  Preview descent    /    F10  Leave station"
            : boarding ? "Boarding for Colony 01…"
            : boardConfirm ? "Colony 01   /   Relay landing pad\nSuit  ·  Pocket Pulser  ·  " + starterCells + " live cells\nEnter  Board shuttle    /    Esc  Cancel"
            : "Colony 01    /    E  Review kit and board    /    P  Preview descent"
        : step == "skipped" ? "Through the gate to 05 Shuttle dock"
        : "Follow the 05 signs to the shuttle dock";

    private void ShowCue(SceneCue next)
    {
        if (cue == SceneCue.Approach)
        {
            eye.MakeCurrent();
            chart.Visible = false;
        }
        cue = next;
        cueTime = 0;
        if (next == SceneCue.None)
        {
            if (caption != null) caption.Hide();
            return;
        }
        if (caption == null)
        {
            caption = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
            caption.AddThemeStyleboxOverride("panel", new StyleBoxFlat {
                BgColor = new Color("10131aeb"), BorderColor = new Color("ffae19"),
                BorderWidthLeft = 4, ContentMarginLeft = 18, ContentMarginRight = 18,
                ContentMarginTop = 11, ContentMarginBottom = 13 });
            AddChild(caption);
            caption.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.TopLeft);
            caption.Position = new(24,24);
            var stack = new VBoxContainer();
            caption.AddChild(stack);
            Label Line(int size, Color tint)
            {
                var label = new Label();
                label.AddThemeFontSizeOverride("font_size",size);
                label.AddThemeColorOverride("font_color",tint);
                stack.AddChild(label);
                return label;
            }
            heading = Line(16,new Color("ffae19"));
            narration = Line(21,new Color("e8e2d0"));
        }
        caption.Show();
        if (next == SceneCue.Approach)
        {
            if (feed == null) BuildApproach();
            feed.MakeCurrent();
        }
        AdvanceCue(0);
    }

    private void AdvanceCue(double delta)
    {
        if (cue == SceneCue.None) return;
        cueTime += delta;
        if (cueTime >= (cue == SceneCue.Certified ? 5 : 8))
        {
            ShowCue(SceneCue.None);
            return;
        }
        (string title, string line) = cue switch {
            SceneCue.Arrival when cueTime < 4 => ("01   ARRIVALS", "Welcome, colonist. The relay crew needs you down there."),
            SceneCue.Arrival => ("FIRST STEPS", "Build a Pocket Pulser from salvage.\nPass the range test for shuttle clearance."),
            SceneCue.Certified => ("FIRST STEPS   /   COMPLETE", replay
                ? "Practice complete. Your colony gear is unchanged."
                : "Range passed. You’re cleared for the Colony 01 shuttle."),
            _ when cueTime < 3 => ("COLONY 01   /   FLIGHT PREVIEW", "Our approach takes us over the colony relay."),
            _ => ("COLONY 01   /   APPROACH MODEL", "Look for the dish on the tall mast beside the landing pad.")
        };
        heading.Text = title + "      ·      SPACE  Skip scene";
        narration.Text = line;
        if (cue != SceneCue.Approach) return;
        chart.Visible = cueTime >= 3;
        feed.Environment = chart.Visible ? chartLighting : null;
        if (!chart.Visible)
        {
            feed.Position = new(30,1.65f,18);
            feed.RotationDegrees = new(1,158,0);
            return;
        }
        float t = Mathf.SmoothStep(0,1,(float)(cueTime-3)/5);
        feed.Position = chart.Position + new Vector3(10,54,36).Lerp(new(5,16,33),t);
        feed.LookAt(chart.Position + Vector3.Up * 5);
    }

    private bool SceneKey(Key key)
    {
        if (key == Key.Space && cue != SceneCue.None)
        {
            ShowCue(SceneCue.None);
            return true;
        }
        if (cue == SceneCue.Approach)
        {
            if (key == Key.Escape || key == Key.P) ShowCue(SceneCue.None);
            return true;
        }
        if (key != Key.P || !AtDock) return false;
        boardConfirm = false;
        ShowCue(SceneCue.Approach);
        return true;
    }

    // A local navigation model, outside the deck. No bodies, player relocation or network actions.
    private void BuildApproach()
    {
        chartLighting = new Godot.Environment {
            BackgroundMode = Godot.Environment.BGMode.Color,
            BackgroundColor = new Color("042133"),
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("91dbff"), AmbientLightEnergy = .65f };
        feed = new Camera3D { Fov = 57 };
        AddChild(feed);
        chart = new Node3D { Position = new(0,-240,0) };
        AddChild(chart);
        var registry = new AssetRegistry(null);
        // The colony layout in server/data/zones/relay.json, viewed from the pad side.
        void Piece(string kind, float x, float z, float yaw = 0) =>
            registry.Attach($"struct.{kind}.colony",chart,node => {
                node.Position = new(x,0,z);
                node.RotationDegrees = new(0,yaw,0);
            });
        Piece("mast",0,0);
        Piece("hab",-9,3,25);
        Piece("tower",9,-6);
        Piece("cover4",3,7,10);
        Piece("cover4",-4,-7,-30);
        var grid = new Shader { Code = """
            shader_type spatial;
            render_mode unshaded, fog_disabled;
            void fragment() {
                vec2 p = (UV - 0.5) * 240.0;
                vec2 d = abs(fract(p / 4.0 - 0.5) - 0.5) / max(fwidth(p / 4.0),vec2(0.0001));
                float line = 1.0 - min(min(d.x,d.y),1.0);
                float r = length(p);
                float ring = 1.0 - smoothstep(0.0,0.12,abs(mod(r+8.0,16.0)-8.0));
                ALBEDO = vec3(0.005,0.02,0.035) + vec3(0.06,0.29,0.34) * (line*0.48+ring);
            }
            """ };
        chart.AddChild(new MeshInstance3D {
            Mesh = new PlaneMesh { Size = new(240,240) },
            MaterialOverride = new ShaderMaterial { Shader = grid } });
        chart.AddChild(new MeshInstance3D {
            Position = new(-6,.04f,12),
            Mesh = new TorusMesh { InnerRadius = 3.7f, OuterRadius = 4 },
            MaterialOverride = new StandardMaterial3D { AlbedoColor = Yellow,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded } });
        chart.AddChild(new Label3D { Position = new(0,14,0), Text = "RELAY",
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled, FontSize = 64,
            PixelSize = .025f, Modulate = Teal, OutlineSize = 12 });
        chart.AddChild(new Label3D { Position = new(-6,.12f,12), Text = "01",
            RotationDegrees = new(-90,0,0), FontSize = 96, PixelSize = .029f, Modulate = Yellow });
    }
}
