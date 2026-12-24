using Godot;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game;

public partial class Station
{
    // The shuttle shares the station's meshes, weathered materials and orbital sky.
    // Keeping it in this viewport lets the public world assemble behind it.
    private Camera3D chase;
    private Node3D shuttle;
    private Control flightHud;
    private float flightTime, shown, touchdown;
    private ulong previousFrame, longestFrame;
    private int frames;
    public bool Descending => chase != null;

    public void BeginDescent()
    {
        if (Descending) return;
        ShowCue(SceneCue.None);
        prompt.Hide();
        guidance?.Hide();
        SetPhysicsProcess(false);
        SetProcessInput(false);
        HearDescent();
        shuttle = new Node3D();
        AddChild(shuttle);
        void PartCopy(string name, float x, float z)
        {
            var part = (Node3D)modules[name].Duplicate();
            shuttle.AddChild(part);
            part.Position = new(x,0,z);
        }
        PartCopy("fuselage",0,0);
        PartCopy("livery",0,0);
        PartCopy("pylon",0,-6.32f);
        var plume = new ShaderMaterial { Shader = new Shader { Code = """
            shader_type spatial;
            render_mode blend_add, unshaded, depth_draw_never, cull_disabled;
            void fragment() {
                float t = UV.y;
                float flicker = 0.9 + 0.1*sin(t*34.0-TIME*27.0);
                ALBEDO = mix(vec3(0.06,0.46,1.0),vec3(0.65,1.0,1.0),pow(t,5.0));
                ALPHA = t*t*flicker*1.35;
            }
            """ } };
        foreach (float x in new[] { -5f, 5f })
        {
            PartCopy("nacelle",x,-6.32f);
            shuttle.AddChild(new MeshInstance3D {
                Position = new(x,1.41f,-15.1f), RotationDegrees = new(-90,0,0),
                Mesh = new CylinderMesh { TopRadius = .08f, BottomRadius = .76f, Height = 8,
                    CapTop = false, CapBottom = false }, MaterialOverride = plume });
            shuttle.AddChild(new MeshInstance3D {
                Position = new(x,1.41f,-11.16f),
                Mesh = new SphereMesh { Radius = .73f, Height = 1.46f },
                MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("ceffff"),
                    ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded } });
            shuttle.AddChild(new OmniLight3D { Position = new(x,1.41f,-11.6f),
                LightColor = new Color("55cfff"), LightEnergy = 5, OmniRange = 4 });
        }
        chase = new Camera3D { Fov = 48, Far = 100, Position = new(-300,80,0) };
        AddChild(chase);
        chase.MakeCurrent();
        var shade = new ColorRect { MouseFilter = Control.MouseFilterEnum.Ignore,
            Material = new ShaderMaterial { Shader = new Shader { Code = """
                shader_type canvas_item;
                void fragment() {
                    COLOR = vec4(0.015,0.035,0.065,0.96*smoothstep(0.57,0.99,UV.y));
                }
                """ } } };
        AddChild(shade);
        shade.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        flightHud = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        AddChild(flightHud);
        flightHud.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        flightHud.Draw += DrawFlight;
        AdvanceFlight(0,0);
    }

    public bool AdvanceFlight(double delta, int progress)
    {
        flightTime += (float)delta;
        if (BoardCheck)
        {
            ulong now = Time.GetTicksMsec();
            if (previousFrame != 0 && now - previousFrame > longestFrame)
            {
                longestFrame = now - previousFrame;
                if (longestFrame > 65) GD.Print($"Descent frame {longestFrame} ms at step {progress}");
            }
            previousFrame = now;
            frames++;
        }
        shown = Mathf.MoveToward(shown,progress, (float)delta * 45);
        float t = Mathf.SmoothStep(0,100,shown);
        chase.RotationDegrees = new(8 - t*20, 90 - t*12 + 2*Mathf.Sin(.8f*flightTime), -9 + t*10);
        shuttle.Position = chase.GlobalTransform * new Vector3(-2 + 6*t, -1.9f + .23f*Mathf.Sin(flightTime*2), -29 - 14*t);
        shuttle.RotationDegrees = new(17 + 18*t, -141 + t*10, 9 - 25*t + 2*Mathf.Sin(flightTime*1.8f));
        flightHud.QueueRedraw();
        HearFlight(t);
        if (shown < 100) return false;
        touchdown += (float)delta;
        if (touchdown < .32f) return false;
        if (BoardCheck) GD.Print($"Descent complete: {frames} frames, longest {longestFrame} ms");
        return true;
    }

    private void DrawFlight()
    {
        Control screen = flightHud;
        Vector2 size = screen.Size;
        float unit = Mathf.Min(size.X / 1600, size.Y / 900);
        if (unit <= 0) return;
        float left = size.X * .065f, width = size.X - 2*left, y = size.Y - 80*unit;
        var font = Styles.Display ?? ThemeDB.FallbackFont;
        void Text(string text, float dy, int px, Color color, HorizontalAlignment align = HorizontalAlignment.Left)
            => screen.DrawString(font,new(left,y + dy*unit),text,align,width,Mathf.RoundToInt(px*unit),color);
        string stage = shown switch {
            < 20 => "Leaving orbit",
            < 42 => "Loading terrain",
            < 65 => "Approaching the relay",
            < 100 => "Preparing landing pad",
            _ => "Landing cleared"
        };
        Text("SHUTTLE   /   05", -93, 24, Yellow);
        Text("COLONY 01", -26, 72, Light);
        Text(stage, -28, 31, Light, HorizontalAlignment.Right);
        Text($"{Mathf.FloorToInt(shown)}%", -68, 38, Yellow, HorizontalAlignment.Right);
        screen.DrawRect(new Rect2(left,y,width,8*unit),new Color("536577"));
        screen.DrawRect(new Rect2(left,y,width*shown/100,8*unit),Yellow);
    }
}
