using Godot;
using Input = Godot.Input;

namespace SpaceAdventure.Game;

public partial class Station
{
    public System.Func<bool> MenuOpen;
    public System.Action ToggleMenu;
    private bool menuVisible;
    private double sprintHoldUntil;
    private readonly Gunplay rangeGun = new();
    private CombatFx rangeFx;
    private RayCast3D muzzleClearance;
    private float DeckClearance()
    {
        if (step != "range") return float.PositiveInfinity;
        if (muzzleClearance == null)
        {
            muzzleClearance = new RayCast3D { Enabled = false, TargetPosition = Vector3.Forward * ViewModel.Reach };
            eye.AddChild(muzzleClearance);
            muzzleClearance.AddException(walker);
        }
        muzzleClearance.ForceRaycastUpdate();
        return muzzleClearance.IsColliding()
            ? eye.GlobalPosition.DistanceTo(muzzleClearance.GetCollisionPoint()) : float.PositiveInfinity;
    }
    private bool rangeAim, checkAim, checkedSights;
    private Net.WeaponDef RangeWeapon => trainee.Defs.Item(recipe.Output.Item).Weapon;
    private double RangeStance(bool aimed) => ConeOfFire.Stance(RangeWeapon,aimed,
        walkVelocity > ConeOfFire.MovingSpeed, walker.Position.Y > .01f && !walker.IsOnFloor());

    private void FireAtRange()
    {
        if (!AtLine || !pistol.Armed || busy != "" ||
            !rangeGun.Trigger(RangeWeapon,loaded,pistol.GunUp,pistol.ReloadProgress >= 0,Sound)) return;
        SendStation("fire");
        rangeGun.Fire(recipe.Output.Item,RangeWeapon,rangeAim,RangeStance(rangeAim),
            controller,pistol,rangeFx ??= new CombatFx(this));
        Sound?.OwnShot(recipe.Output.Item);
    }

    public void Escape()
    {
        if (boarding) return;
        if (locker?.Inspecting == true || locker?.InSection == true) locker.Show(false);
        else if (workshop != null) CloseWorkshop();
        else if (cue == SceneCue.Approach) ShowCue(SceneCue.None);
        else if (confirm || boardConfirm) confirm = boardConfirm = false;
        else
        {
            ShowCue(SceneCue.None);
            ToggleMenu?.Invoke();
            SyncMenu();
        }
    }

    public void SyncMenu()
    {
        bool open = MenuOpen?.Invoke() == true;
        if (open == menuVisible) return;
        menuVisible = open;
        deckInput.EndFrame();
        Input.MouseMode = open ? Input.MouseModeEnum.Visible : Input.MouseModeEnum.Captured;
        if (LogWalk) Note(open ? "Game menu opened" : "Game menu closed");
    }

    // Loopback headless playtest. Exercise binding events through the same
    // FPS controller as manual input before walking the rest of the route.
    public bool CheckControls;
    private int controlTick;
    private float peak, fastest;

    private bool TestControls(double dt)
    {
        if (step != "salvage" || controlTick > 85) return false;
        void KeyEvent(Key key, bool down)
        {
            Input.ParseInputEvent(new InputEventKey { Keycode = key, PhysicalKeycode = key, Pressed = down });
            Input.FlushBufferedEvents();
        }
        void Press(Key key) { KeyEvent(key,true); KeyEvent(key,false); }
        switch (controlTick++)
        {
            case 0:
                Press(Key.Escape);
                return true;
            case 1:
                if (!MenuOpen()) Fail("Escape did not open game menu");
                Press(Key.Escape);
                return true;
            case 2:
                if (MenuOpen()) Fail("Escape did not return to game");
                walker.Rotation = Vector3.Zero;
                ResetController();
                KeyEvent(UI.Binds.Of("forward"),true);
                KeyEvent(UI.Binds.Of("sprint"),true);
                break;
            case 15: KeyEvent(UI.Binds.Of("jump"),true); break;
            case 19: KeyEvent(UI.Binds.Of("jump"),false); break;
            case 40:
                KeyEvent(UI.Binds.Of("forward"),false);
                KeyEvent(UI.Binds.Of("sprint"),false);
                break;
            case 85:
                if (fastest < Sim.Rules.SprintSpeed - .1 || peak < .9f || !walker.IsOnFloor())
                    Fail($"controls: speed {fastest}, apex {peak}, grounded {walker.IsOnFloor()}");
                else GD.Print("STATION CONTROLS PASS: Escape, sprint, jump and landing");
                walker.Velocity = Vector3.Zero;
                walker.Position = new(walker.Position.X,0,walker.Position.Z);
                return true;
        }
        ControlDeck(dt,false);
        peak = Mathf.Max(peak,walker.Position.Y);
        fastest = Mathf.Max(fastest,walkVelocity);
        return true;
    }

    private void ResetController()
    {
        walker.Velocity = Vector3.Zero;
        controller = new FpsController(eye,deckInput);
        // The deck's up axis stays fixed. Seed the common FPS controller
        // with the actual restored look, including pitch.
        controller.FaceToward(Vector3.Up, Vector3.Up - eye.GlobalBasis.Z);
        deckInput.EndFrame();
    }

    private void ControlDeck(double dt, bool free)
    {
        controller.MouseLookEnabled = !free;
        controller.Sensitivity = FpsController.BaseSensitivity * MouseSensitivity;
        deckInput.Muted = free;
        var li = controller.Sample(Frame.ToSim(Vector3.Up),Frame.ToSim(-walker.Basis.Z));
        var look = Frame.ToGodot(li.Look);
        walker.Rotation = new(0,Mathf.Atan2(-look.X,-look.Z),0);
        eye.Rotation = new(controller.PitchRadians,0,0);
        bool armed = step == "range" && pistol?.Armed == true;
        rangeAim = armed && !free && deckInput.RightButtonHeld && !pistol.Lowered;
        Boot.ApplyGunActions(ref li,armed,rangeAim,ref sprintHoldUntil);
        if (armed && !free && li.FirePressed)
        {
            controller.Recoil.Hold(Clock.Now);
            FireAtRange();
        }
        MoveOnDeck(li,dt);
    }

    private void MoveOnDeck(LocalInput li, double dt)
    {
        bool grounded = walker.IsOnFloor() || walker.Position.Y <= .001f;
        var body = new Sim.State { Vel = Frame.ToSim(walker.Velocity), Facing = Frame.ToSim(-walker.Basis.Z) };
        var command = new Sim.Input { MoveX = li.MoveX, MoveY = li.MoveY, ActionMask = li.ActionMask };
        Sim.Step.ApplyLocomotion(ref body,command,Frame.ToSim(Vector3.Up),grounded ? Sim.Mode.Ground : Sim.Mode.Air,dt);
        walker.Velocity = Frame.ToGodot(body.Vel);
        bool jumping = grounded && walker.Velocity.Y > 0;
        if (jumping && LogWalk) Note("Jump");
        // Keep the floor contact when standing still, including on a crate.
        if (grounded && !jumping) walker.Velocity += Vector3.Down * .1f;
        walker.MoveAndSlide();
        walkVelocity = new Vector2(walker.Velocity.X,walker.Velocity.Z).Length();
        if (pistol != null)
        {
            bool sprint = (li.ActionMask & Net.Action.Sprint) != 0 &&
                walkVelocity > Sim.Rules.WalkSpeed + (pistol.Sprinting ? 0 : .5);
            if (LogWalk && sprint && !pistol.Sprinting) Note("Sprint");
            pistol.Sprinting = sprint;
        }
    }
}
