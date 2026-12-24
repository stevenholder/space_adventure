using Godot;
using System.Collections.Generic;
using Input = Godot.Input;

namespace SpaceAdventure.Game;

// Shared deck for offline review and server-owned solo training.
public partial class Station : Node3D
{
    public bool Check, StartInSalvage, StartInFabrication, StartInRange, StartInShuttle, StartAtGate;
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
        StartSound();
        if (!Check && Capture == null) Input.MouseMode = Input.MouseModeEnum.Captured;
    }

    private void ResetWalk()
    {
        bool bay = StartInSalvage && !Check;
        walker.Position = new(8,0,bay ? 11 : 18);
        walker.RotationDegrees = new(0,bay ? 0 : 38,0);
        eye.Rotation = Vector3.Zero;
        if (StartAtGate && !Check)
        {
            walker.Position = new(15, 0, 18);
            walker.RotationDegrees = new(0, -90, 0);
            eye.RotationDegrees = new(5, 0, 0);
        }
        else if (StartInShuttle && !Check)
        {
            walker.Position = new(33, 0, 16);
            walker.RotationDegrees = new(0, -107, 0);
            eye.RotationDegrees = new(4, 0, 0);
        }
        else if (StartInRange && !Check)
        {
            walker.Position = new(32, 0, 5.1f);
            walker.RotationDegrees = Vector3.Zero;
            eye.RotationDegrees = new(5, 0, 0);
        }
        else if (StartInFabrication && !Check)
        {
            walker.Position = new(19, 0, 8.5f);
            walker.RotationDegrees = new(0, -12, 0);
            eye.RotationDegrees = new(6, 0, 0);
        }
        confirm = false;
        bypass = false;
        SetGateTravel(0);
        if (LogWalk && Link == null) ResetWalkLog();
    }

    private bool AtGate => walker.Position.DistanceTo(new Vector3(20,0,18)) < 3;

    public override void _Input(InputEvent e)
    {
        if (Check || Capture != null) return;
        if (workshop != null)
        {
            if (e is InputEventKey { Pressed: true, Echo: false } key)
            {
                var code = key.PhysicalKeycode == Key.None ? key.Keycode : key.PhysicalKeycode;
                if (locker != null && code == UI.Binds.Of("sheet")) locker.Show(!locker.Inspecting);
                else if (locker?.Inspecting == true && (code == Key.Escape || code == UI.Binds.Of("bags"))) locker.Show(false);
                else if (code == Key.Escape || code == UI.Binds.Of("bags")) CloseWorkshop();
            }
            return;
        }
        if (e is InputEventKey { Pressed: true, Echo: false } k)
        {
            if (boarding) return;
            if (Link != null && SceneKey(k.Keycode)) return;
            if (Link != null) OnlineKey(k.PhysicalKeycode == Key.None ? k.Keycode : k.PhysicalKeycode);
            else GateKey(k.Keycode);
            if (k.Keycode == Key.Escape) Input.MouseMode = Input.MouseModeEnum.Visible;
            if (Link == null && k.Keycode == Key.R) ResetWalk();
        }
        if (cue == SceneCue.Approach) return;
        if (Link != null && step == "range" && Input.MouseMode == Input.MouseModeEnum.Captured &&
            e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left })
        {
            if (loaded == 0 && busy == "" && AtLine) Sound?.DryFire();
            SendStation("fire");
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
        var from = walker.Position;
        var hit = walker.MoveAndCollide(motion);
        if (hit != null) walker.MoveAndCollide(hit.GetRemainder().Slide(hit.GetNormal()));
        Footsteps(from);
    }

    public override void _PhysicsProcess(double delta)
    {
        if (bypass && gateTravel == 0) Sound?.PlayAt("door.open", GateAt, parent: this);
        if (bypass && gateTravel < 1)
            SetGateTravel(Mathf.Min(1, gateTravel + (float)delta / .72f));
        if (LogWalk && Capture == null && (Check || SessionCheck || Input.MouseMode == Input.MouseModeEnum.Captured || workshop != null))
            RecordWalk(delta);
        if (Check) { Review((float)delta); return; }
        if (Capture != null) return;
        if (Link != null && Link.State != SpaceAdventure.Net.LinkState.Joined) ShowCue(SceneCue.None);
        else AdvanceCue(delta);
        if (!AtGate) confirm = false;
        bool free = !SessionCheck && Input.MouseMode != Input.MouseModeEnum.Captured;
        if (Link != null)
        {
            TickOnline(delta);
            UpdateGuidance(free);
        }
        else prompt.Text = free ? "Click to resume    /    R  Reset walk" :
            AtGate && !bypass ? (confirm ? "Enter  Confirm skip to dock    /    Esc  Cancel" : "E  Skip training") :
            walker.Position.X > 39 && Mathf.Abs(walker.Position.Z-18) < 2 ? "Shuttle airlock    /    R  Restart walk" : "";
        if (pistol != null && step == "range")
        {
            bool aiming = !free && Input.IsMouseButtonPressed(MouseButton.Right);
            pistol.ArmsVisible = workshop == null;
            pistol.Tick(Vector2.Zero, 0, (float)delta, aiming, float.PositiveInfinity);
        }
        if (boarding || cue == SceneCue.Approach || free || (Link != null && Link.State != SpaceAdventure.Net.LinkState.Joined)) return;
        if (SessionCheck) { CheckSession(delta); return; }
        float Axis(Key a, Key b) => (Input.IsPhysicalKeyPressed(a) ? 1 : 0) - (Input.IsPhysicalKeyPressed(b) ? 1 : 0);
        var dir = Link == null ? new Vector3(Axis(Key.D, Key.A), 0, Axis(Key.S, Key.W))
            : new Vector3(Axis(UI.Binds.Of("right"), UI.Binds.Of("left")), 0, Axis(UI.Binds.Of("back"), UI.Binds.Of("forward")));
        Walk(walker.Basis * dir.Normalized() * Speed * (float)delta);
    }
}
