// First-person input and camera, on a planet.
//
// Three things make this different from a flat-world FPS controller:
//
// 1. "Up" is a different direction at every point on the sphere, so the
//    heading is re-seated into the local tangent plane every frame rather than
//    accumulated into a world rotation — accumulate and the horizon rolls as
//    you walk, which reads as the planet tilting.
// 2. The heading is OURS. It is never read back from the simulation, because
//    the look vector produced here is what sets the sim's facing: seeding from
//    that facing and re-applying an accumulated yaw feeds the yaw into itself
//    and the view spins forever off a single mouse movement. See _heading.
// 3. Movement is not applied here. This only produces the wish direction and
//    the look vector; Sim.Step owns what happens next, because the server runs
//    that exact code and any second opinion here is a desync.
//
// Signs, derived once (client/CONVENTIONS.md §3): the movement frame's right
// is facing × up. Rotating a vector about `up` by +θ (right-hand rule) moves
// it toward up × facing, which is LEFT — so mouse-right applies a negative
// yaw. Pitch is positive = looking up, rotating about that same right vector.
// SelfCheck below pins both, headless.
//
// 4. Recoil turns the REAL view (Phase 28; GDD "the camera never kicks" is
//    superseded): Kick queues an impulse that ViewRecoil (GameCore) eases
//    into the owned pitch and heading over ~60 ms, and settles back after
//    the burst by what the player did not pull down. The look vector `fire`
//    and `input` send is the kicked one, so the shots follow the climb.

using System;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>What the player asked for this frame, ready for the wire.</summary>
    public struct LocalInput
    {
        public double MoveX, MoveY;
        public Vec3 Look;
        public int ActionMask;
        public bool FirePressed;
        /// <summary>The roll key went down this frame; it goes out in one input (Boot.MovesInput).</summary>
        public bool RollPressed;
        public bool InteractPressed;
        /// <summary>Phase 23: F is down this frame (hold F on your own structure picks it up).</summary>
        public bool InteractHeld;
    }

    /// <summary>
    /// Reads input and maintains the eye direction. Owns the camera's
    /// orientation; owns no simulation state.
    /// </summary>
    public sealed class FpsController
    {
        /// <summary>Eye height above the foot position (GDD on-foot table).</summary>
        public const float EyeHeight = 1.7f;

        private const float PitchLimit = 89f * Mathf.Pi / 180f;

        private readonly Camera3D _camera;
        private readonly InputState _input;

        /// <summary>
        /// The body's heading: a world-space unit vector, tangent to the
        /// surface, owned entirely by this class and never re-derived from
        /// the simulation (see the header).
        /// </summary>
        private Vector3 _heading;
        private bool _headingSet;

        /// <summary>Radians, positive = looking up.</summary>
        private float _pitch;

        /// <summary>Radians per pixel of pointer delta (0.12°/px, as before).</summary>
        public const float BaseSensitivity = 0.12f * Mathf.Pi / 180f;
        public float Sensitivity { get; set; } = BaseSensitivity;

        public bool MouseLookEnabled { get; set; } = true;

        /// <summary>Pointer movement this frame, for the viewmodel's sway.</summary>
        public Vector2 LookDelta { get; private set; }
        /// <summary>Pixels of mouse motion the rig adds every frame (-uiTurn): a turn with the sway a real mouse has.</summary>
        public Vector2 RigLook;

        /// <summary>Phase 28 view recoil: what the kicks turned and what is still owed.</summary>
        public readonly ViewRecoil Recoil = new ViewRecoil();
        /// <summary>Off in a seat (no view recoil there): anything owed is dropped.</summary>
        public bool RecoilEnabled { get; set; } = true;
        /// <summary>Every yaw turn applied (mouse + recoil), degrees, + = right: the rig's view-yaw column.</summary>
        public double YawTurnedDeg { get; private set; }
        public double PitchDeg => _pitch * 180.0 / Math.PI;

        /// <summary>
        /// One shot's view recoil: `upDeg` of climb and `sideDeg` (+ right),
        /// eased in; after `settleSeconds` without another, what is owed
        /// settles back at `recoverDegPerSec`.
        /// </summary>
        public void Kick(float upDeg, float sideDeg, double settleSeconds, double recoverDegPerSec)
        {
            if (RecoilEnabled) Recoil.Kick(Clock.Now, upDeg, sideDeg, settleSeconds, recoverDegPerSec);
        }

        public FpsController(Camera3D camera, InputState input)
        {
            _camera = camera;
            _input = input;
        }

        /// <summary>Pitch in radians, for the HUD and for `pitch_q` parity checks.</summary>
        public float PitchRadians => _pitch;

        /// <summary>
        /// Points the view at a world position (the -uiFace screenshot rig;
        /// headless has no mouse). Sets the owned heading and pitch the same
        /// way mouse look would have.
        /// </summary>
        public void FaceToward(Vector3 eye, Vector3 worldPoint)
        {
            Vector3 up = Level ?? Frame.Up(eye);
            Vector3 to = worldPoint - eye;
            if (_cabin is Basis cabin) { to = cabin.Inverse() * to; up = Vector3.Up; }
            Aim(to, up);
        }

        /// <summary>The heading and pitch that look along `to`.</summary>
        private void Aim(Vector3 to, Vector3 up)
        {
            float rise = to.Dot(up);
            // The RAW horizontal component, not Tangent() — that helper
            // normalises, and atan2(rise, 1) pinned the pitch at the clamp.
            Vector3 horizontal = to - up * rise;
            if (horizontal.LengthSquared() < 1e-8f) return;
            _heading = horizontal.Normalized();
            _headingSet = true;
            _pitch = Mathf.Clamp(Mathf.Atan2(rise, horizontal.Length()), -PitchLimit, PitchLimit);
        }

        /// <summary>
        /// The ship we are a passenger of, or null. While there is one the
        /// heading and pitch are the cabin's own: its up is our up, and it
        /// takes our look along when it turns (GDD "Camera and rig").
        /// </summary>
        private Basis? _cabin;
        private Basis _inCabin = Basis.Identity;

        /// <summary>The up of the floor we stand on, where that is not the planet's: a station's deck. The view alone follows it.</summary>
        public Vector3? Level;

        /// <summary>In a cabin, or out of it (null) under `up`. We go on looking the same way.</summary>
        public void Ride(Basis? cabin, Vector3 up)
        {
            if (_cabin.HasValue != cabin.HasValue && _headingSet)
            {
                Basis was = _cabin ?? Basis.Identity;
                Vector3 oldUp = _cabin.HasValue ? Vector3.Up : up;
                _heading = Tangent(_heading, oldUp);
                Vector3 look = was * _heading.Rotated(_heading.Cross(oldUp).Normalized(), _pitch);
                if (cabin is Basis into) Aim(into.Inverse() * look, Vector3.Up);
                else Aim(look, up);
            }
            _cabin = cabin;
        }

        /// <summary>The cabin as drawn this frame, once it has moved: our look goes with it.</summary>
        public void CarryCamera(Basis cabin)
        {
            if (_cabin == null) return;
            _cabin = cabin;
            _camera.GlobalBasis = cabin * _inCabin;
        }

        /// <summary>
        /// Samples input and rebuilds the look direction against `up`.
        /// </summary>
        public LocalInput Sample(Vec3 simUp, Vec3 simFacing)
        {
            Vector3 up = _cabin.HasValue ? Vector3.Up : Level ?? Frame.ToGodot(simUp).Normalized();
            if (!_headingSet)
            {
                // First frame only: adopt the body's facing so the view starts
                // where the server says the body is pointing.
                _heading = Tangent((_cabin ?? Basis.Identity).Inverse() * Frame.ToGodot(simFacing), up);
                _headingSet = true;
            }

            Vector2 delta = MouseLookEnabled ? _input.MouseDelta : Vector2.Zero;
            delta += RigLook;   // the screenshot rig's steady mouse turn (-uiTurn)
            LookDelta = delta;

            var result = new LocalInput();
            result.Look = Frame.ToSim(Look(up, delta));

            if (_input.Held(UI.Binds.Of("left"))) result.MoveX -= 1;
            if (_input.Held(UI.Binds.Of("right"))) result.MoveX += 1;
            if (_input.Held(UI.Binds.Of("back"))) result.MoveY -= 1;
            if (_input.Held(UI.Binds.Of("forward"))) result.MoveY += 1;
            if (_input.Held(UI.Binds.Of("sprint"))) result.ActionMask |= Net.Action.Sprint;
            if (_input.Held(UI.Binds.Of("jump"))) result.ActionMask |= Net.Action.Jump;
            if (_input.Held(UI.Binds.Of("crouch"))) result.ActionMask |= Net.Action.Crouch;
            result.RollPressed = _input.Pressed(UI.Binds.Of("roll"));
            // F interacts (Phase 13 keybinds); E is a hotbar key.
            result.InteractPressed = _input.Pressed(UI.Binds.Of("interact"));
            result.InteractHeld = _input.Held(UI.Binds.Of("interact"));
            // A click with the cursor free is a UI click (a journal button, a
            // shop row), never a shot -- claiming a mission used to fire the
            // rifle. Captured pointer = the world has the mouse.
            result.FirePressed = _input.LeftButtonHeld && Godot.Input.MouseMode == Godot.Input.MouseModeEnum.Captured;
            return result;
        }

        /// <summary>
        /// Applies a pointer delta to the owned heading and pitch, rebuilds
        /// the look vector and orients the camera. Split from Sample so the
        /// sign rules can be checked without a Godot Input singleton.
        /// </summary>
        private Vector3 Look(Vector3 up, Vector2 delta)
        {
            // Walking moves `up`, so the heading has to be re-seated into the
            // new tangent plane each frame. Projecting the PREVIOUS heading is
            // parallel transport: it preserves the direction the player chose
            // instead of recomputing one, which is what keeps the horizon
            // still while you walk over a hill.
            _heading = Tangent(_heading, up);

            // The player's turn, then the recoil's on top of it: the mouse
            // pulling against the climb pays off what recovery would return.
            float mouseYaw = delta.X * Sensitivity, mousePitch = -delta.Y * Sensitivity;
            float kickYaw = 0f, kickPitch = 0f;
            if (RecoilEnabled)
            {
                Recoil.Player(mousePitch * R2D, mouseYaw * R2D);
                var (rp, ry) = Recoil.Step(Clock.Now, Clock.Dt);
                kickPitch = (float)(rp / R2D); kickYaw = (float)(ry / R2D);
            }
            else Recoil.Clear();
            float yaw = mouseYaw + kickYaw;
            YawTurnedDeg += yaw * R2D;

            // Yaw as a DELTA to the heading we own. Negative: +θ about `up`
            // turns toward up × facing, the movement frame's LEFT.
            if (yaw != 0f) _heading = Tangent(_heading.Rotated(up, -yaw), up);
            // Pointer +Y is down; looking up is positive pitch.
            float wantPitch = _pitch + mousePitch + kickPitch;
            _pitch = Mathf.Clamp(wantPitch, -PitchLimit, PitchLimit);
            // A kick the clamp ate was never turned, so it is never recovered.
            if (kickPitch > 0f && wantPitch > _pitch) Recoil.Clamped(Mathf.Min(wantPitch - _pitch, kickPitch) * R2D);

            // Pitch about the body's right (facing × up). Absolute and
            // clamped, so it is rebuilt from the angle rather than accumulated.
            Vector3 right = _heading.Cross(up).Normalized();
            Vector3 look = _heading.Rotated(right, _pitch).Normalized();

            // Camera3D looks down its own −Z; LookingAt is for the camera only.
            _inCabin = Basis.LookingAt(look, up);
            if (_camera != null)
                _camera.GlobalBasis = (_cabin ?? Basis.Identity) * _inCabin;
            return (_cabin ?? Basis.Identity) * look;
        }

        /// <summary>
        /// Projects v into the tangent plane at `up` and normalises it, with a
        /// fallback for the degenerate case where v is parallel to up.
        /// </summary>
        private static Vector3 Tangent(Vector3 v, Vector3 up)
        {
            Vector3 t = v.Slide(up);
            if (t.LengthSquared() < 1e-8f)
            {
                t = Vector3.Forward.Slide(up);
                if (t.LengthSquared() < 1e-8f) t = Vector3.Right.Slide(up);
            }
            return t.Normalized();
        }

        /// <summary>Metres the eye sits under a standing one: downed on the ground (Phase 31, camera only), crouched, sliding or rolling (Boot.MovesFrame; the server shoots from there too).</summary>
        public float EyeDrop;

        /// <summary>Places the camera at the eye of a body standing at `simPos`.</summary>
        public void PlaceCamera(Vec3 simPos)
        {
            if (_camera == null) return;
            Vector3 pos = Frame.Draw(simPos);
            Vector3 up = Frame.ToGodot(simPos.Normalized());
            Vector3 eye = pos + up * (EyeHeight - EyeDrop);
            // Looking down, the camera leans out over the body (Phase 19,
            // GDD "First-person body, in the world"): from DipStartDeg it
            // rises (DipLift) and moves out along the facing (DipBack is
            // negative = forward), fully at DipFullDeg. The near-cut body
            // under you is a 0.35 m-wide torso cap; from the axis it hides
            // the legs and a chest plate sits in the 0.30 m cut band, so
            // straight down the eye stands 30 cm ahead (inside the 0.35 m
            // body radius) and 16 cm up: cap or plate at the bottom of the
            // view, knees and feet ahead. The server's shot origin stays at
            // the eye; the few centimetres do not matter to a hit.
            // ponytail: linear in pitch; a curve if a body still clips.
            float downDeg = -_pitch * 180f / Mathf.Pi;
            float t = Mathf.Clamp((downDeg - DipStartDeg) / (DipFullDeg - DipStartDeg), 0f, 1f);
            if (t > 0f)
            {
                Vector3 fwd = (-_camera.GlobalBasis.Z).Slide(up);
                eye += up * (DipLift * t);
                if (fwd.LengthSquared() > 1e-8f) eye -= fwd.Normalized() * (DipBack * t);
            }
            _camera.GlobalPosition = eye;
        }

        private const double R2D = 180.0 / Math.PI;

        private const float DipStartDeg = 20f, DipFullDeg = 89f, DipLift = 0.16f, DipBack = -0.30f;

        /// <summary>
        /// Pins the sign rules: mouse-right turns toward the movement frame's
        /// right (facing × up), mouse-up raises the look vector. Runs under
        /// `-selftest`, no camera and no Input singleton involved.
        /// </summary>
        public static int SelfCheck(Action<string, bool> check)
        {
            var f = new FpsController(null, null);
            Vector3 up = new Vector3(0, 1, 0);
            Vec3 facing = new Vec3(0, 0, -1);
            f._heading = Tangent(Frame.ToGodot(facing), up);
            f._headingSet = true;
            Vector3 right = f._heading.Cross(up); // the Sim's movement right

            Vector3 before = f._heading;
            f.Look(up, new Vector2(100f, 0f));              // mouse right
            check("mouse right turns toward facing × up", f._heading.Dot(right) > 0.1f && f._heading.Dot(before) > 0.9f);

            f._heading = before; f._pitch = 0f;
            Vector3 look = f.Look(up, new Vector2(0f, -100f)); // mouse up (pointer +Y is down)
            check("mouse up looks up", look.Dot(up) > 0.1f);

            f._heading = before; f._pitch = 0f;
            f.Look(up, new Vector2(0f, -100000f));
            check("pitch clamps below the pole", f.Look(up, Vector2.Zero).Dot(up) < 0.9999f);

            // Parallel transport: a heading re-seated onto a tilted up keeps
            // its direction rather than snapping to a world axis.
            f._heading = before; f._pitch = 0f;
            Vector3 tilted = new Vector3(0.3f, 1f, 0f).Normalized();
            f.Look(tilted, Vector2.Zero);
            check("heading survives a change of up", f._heading.Dot(before) > 0.95f && Mathf.Abs(f._heading.Dot(tilted)) < 1e-5f);

            // A passenger (#352): the look goes with the cabin, also over the
            // top, where upright has no heading; getting in or out turns nothing.
            f._heading = before; f._pitch = 0.3f;
            look = f.Look(up, Vector2.Zero);
            Basis level = new Basis(up, 0.4f), climbing = level * new Basis(Vector3.Right, -Mathf.Pi / 2);
            f.Ride(level, up);
            Vector3 inside = level.Inverse() * look;
            check("a passenger gets in without the view turning", f.Look(up, Vector2.Zero).DistanceTo(look) < 1e-3f);
            f.Ride(climbing, up);
            Vector3 climbed = f.Look(up, Vector2.Zero);
            check("a passenger's look goes with the ship", climbed.DistanceTo(climbing * inside) < 1e-3f && climbed.DistanceTo(look) > 0.5f);
            f.Ride(null, up);
            check("a passenger gets out without the view turning", f.Look(up, Vector2.Zero).DistanceTo(climbed) < 2e-2f);
            return 0;
        }
    }
}
