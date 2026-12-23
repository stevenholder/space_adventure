using Godot;
using System.Collections.Generic;
using Input = Godot.Input;

namespace SpaceAdventure.Game;

// Offline spatial review only. No character, inventory, or multiplayer state.
public partial class Station : Node3D
{
    public bool Check;
    public string Capture;
    private readonly CharacterBody3D walker = new();
    private readonly Camera3D eye = new() { Fov = 72, Near = .04f };
    private readonly StaticBody3D shell = new();
    private readonly List<Box> panels = new(), lamps = new();
    private const float Speed = 3.5f;
    private static readonly Color Cream = new("ede4cd"), Navy = new("234256"),
        Black = new("172632"), Steel = new("657782"), Orange = new("fb792b"),
        Yellow = new("ffae30"), Light = new("fff1cb"), Teal = new("73f4ee");
    private StaticBody3D skip;
    private Label prompt;
    private bool confirm, bypass;

    public override void _Ready()
    {
        GetViewport().Msaa3D = Viewport.Msaa.Msaa4X;
        AddChild(shell);
        if (!LoadLounge())
        {
            ProcessMode = ProcessModeEnum.Disabled;
            return;
        }
        FinishLounge();
        Habitat();
        Furnish();
        Lighting();
        foreach (var parts in new[] { panels, lamps })
        {
            var material = new StandardMaterial3D {
                VertexColorUseAsAlbedo = true, Roughness = .72f,
                ShadingMode = parts == lamps ? BaseMaterial3D.ShadingModeEnum.Unshaded :
                    BaseMaterial3D.ShadingModeEnum.PerPixel };
            // BoxMesh uses outward cross products. Godot renders clockwise triangles.
            // Reverse the indices here to preserve outward lighting and shadow normals.
            using var source = BoxMesh.Build(parts, "Station");
            var data = source.SurfaceGetArrays(0);
            int[] indices = data[(int)Mesh.ArrayType.Index].AsInt32Array();
            System.Array.Reverse(indices);
            data[(int)Mesh.ArrayType.Index] = indices;
            var mesh = new ArrayMesh();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, data);
            AddChild(new MeshInstance3D { Mesh = mesh, MaterialOverride = material });
        }
        walker.MotionMode = CharacterBody3D.MotionModeEnum.Floating;
        AddChild(walker);
        walker.AddChild(new CollisionShape3D {
            Position = new(0,.92f,0), Shape = new CapsuleShape3D { Radius = .36f, Height = 1.8f } });
        walker.AddChild(eye);
        eye.Position = new(0,1.65f,0);
        prompt = new Label { HorizontalAlignment = HorizontalAlignment.Center };
        prompt.AddThemeFontSizeOverride("font_size", 28);
        prompt.AddThemeConstantOverride("outline_size", 8);
        AddChild(prompt);
        prompt.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterBottom);
        prompt.GrowHorizontal = Control.GrowDirection.Both;
        prompt.Position -= new Vector2(0,120);
        ResetWalk();
        if (!Check && Capture == null) Input.MouseMode = Input.MouseModeEnum.Captured;
    }

    private void ResetWalk()
    {
        walker.Position = new(8,0,18);
        walker.RotationDegrees = new(0,38,0);
        eye.Rotation = Vector3.Zero;
        confirm = false;
        Bypass(false);
    }

    private void Bypass(bool open)
    {
        bypass = open;
        skip.Visible = !open;
        skip.CollisionLayer = open ? 0u : 1u;
    }

    private bool AtGate => walker.Position.DistanceTo(new Vector3(20,0,18)) < 3;

    public override void _Input(InputEvent e)
    {
        if (Check || Capture != null) return;
        if (e is InputEventKey { Pressed: true, Echo: false } k)
        {
            if (k.Keycode == Key.Escape)
            {
                confirm = false;
                Input.MouseMode = Input.MouseModeEnum.Visible;
            }
            if (k.Keycode == Key.R) ResetWalk();
            if (k.Keycode == Key.E && AtGate && !bypass) confirm = true;
            if (k.Keycode == Key.Enter && AtGate && confirm) Bypass(true);
        }
        if (e is InputEventMouseButton { Pressed: true }) Input.MouseMode = Input.MouseModeEnum.Captured;
        if (e is InputEventMouseMotion m && Input.MouseMode == Input.MouseModeEnum.Captured)
        {
            walker.RotateY(-m.Relative.X * .002f);
            eye.Rotation = new(Mathf.Clamp(eye.Rotation.X - m.Relative.Y * .002f, -1.45f, 1.45f),0,0);
        }
    }

    private void Walk(Vector3 motion)
    {
        var hit = walker.MoveAndCollide(motion);
        if (hit != null) walker.MoveAndCollide(hit.GetRemainder().Slide(hit.GetNormal()));
    }

    public override void _PhysicsProcess(double delta)
    {
        if (Check) { Review((float)delta); return; }
        if (Capture != null) return;
        if (!AtGate) confirm = false;
        bool free = Input.MouseMode != Input.MouseModeEnum.Captured;
        prompt.Text = free ? "Click to resume    /    R  Reset walk" :
            AtGate && !bypass ? (confirm ? "Enter  Confirm skip to dock    /    Esc  Cancel" : "E  Skip training") :
            walker.Position.X > 39 && Mathf.Abs(walker.Position.Z-18) < 2 ? "Shuttle airlock    /    R  Restart walk" : "";
        if (free) return;
        float Axis(Key a, Key b) => (Input.IsPhysicalKeyPressed(a) ? 1 : 0) - (Input.IsPhysicalKeyPressed(b) ? 1 : 0);
        var dir = new Vector3(Axis(Key.D, Key.A), 0, Axis(Key.S, Key.W));
        Walk(walker.Basis * dir.Normalized() * Speed * (float)delta);
    }
}
