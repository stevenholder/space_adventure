// Crouch, slide, roll and climb in the own client (docs/MOVES.md parts 4 and 5): what the
// keys ask for, and the eye, gun and body that follow the predicted move.
// The rules are Sim.Move's; others' bodies follow their rows (Entities).
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private bool _crouching;   // the crouch key as sent
        private bool _rollDue;     // a press that no input has carried yet

        /// <summary>After Sample: Ctrl also picks rows in the bags, so a panel starts no crouch and no roll (it keeps a crouch that was held).</summary>
        private void MovesInput(ref LocalInput li)
        {
            _crouching = (li.ActionMask & Net.Action.Crouch) != 0 && (_crouching || !ModalOpen);
            if (!_crouching) li.ActionMask &= ~Net.Action.Crouch;
            _rollDue |= li.RollPressed && !ModalOpen;
        }

        /// <summary>One press of roll goes out in the next input and in no other.</summary>
        private void TakeRoll(ref LocalInput li)
        {
            if (_rollDue) li.ActionMask |= Net.Action.Roll;
            _rollDue = false;
        }

        /// <summary>1/s: the eye is within 5 % of where the move puts it after 0.12 s.</summary>
        private const float EyeEase = 25f;

        private void MovesFrame(float dt)
        {
            State body = _predictor.State;
            byte move = _seat == 0 && !_selfDowned && !_hud.Dead ? body.Move : Sim.Move.None;
            float drop = _seat != 0 ? 0f : (float)(FpsController.EyeHeight - (_selfDowned && !body.Swims ? FpsController.EyeHeight - DownedEyeDrop
                : body.Swims ? Sim.Move.Eye(body) : Sim.Move.Eye(move)));
            _fps.EyeDrop = _seat != 0 || _selfDowned ? drop : Mathf.Lerp(_fps.EyeDrop, drop, 1f - Mathf.Exp(-EyeEase * dt));
            // The eye never goes under, however fast the body came down.
            if (_seat == 0 && body.Water > 0) _fps.EyeDrop = Mathf.Min(_fps.EyeDrop, (float)(FpsController.EyeHeight - body.Water - Sim.Water.Eye / 2));
            _viewModel.Move = move;
            _viewModel.Swims = _seat == 0 && body.Swims;
            WaterSounds(body, dt);
        }

        private double _wasUnder, _stroke;

        /// <summary>A splash on the way in and out, a stroke for every 1.3 m swum.</summary>
        private void WaterSounds(in State body, float dt)
        {
            double under = _seat == 0 ? body.Water : 0;
            if (under > Sim.Water.DashDepth && _wasUnder <= Sim.Water.DashDepth)
                _sfx.Splash(Mathf.Clamp((float)-Vec3.Dot(body.Vel, body.Pos.Normalized()) / 6f, 0f, 1f));
            // In again only once it is out: at the edge the depth goes up and down.
            if (under > Sim.Water.DashDepth || under < 0.2) _wasUnder = under;
            _stroke = _viewModel.Swims && !_hud.Dead ? _stroke + body.Vel.Length * dt : 0;
            if (_stroke > 1.3) { _stroke = 0; _sfx.Stroke(); }
        }

        /// <summary>True, and the player is told why, when the water has their hands.</summary>
        private bool SwimsInstead(string cannot)
        {
            if (_seat != 0 || !_predictor.State.Swims) return false;
            Tell($"you cannot {cannot} while you swim");
            return true;
        }

        private static void MovesChecks(System.Action<string, bool> check)
        {
            byte Of(int flags) => Net.EntityFlags.MoveOf((byte)flags);
            check("moves: a player's row says crouched, rolling, sliding, climbing or standing", Of(0x41) == Sim.Move.Crouch && Of(0x81) == Sim.Move.Roll
                && Of(0xc1) == Sim.Move.Slide && Of(0x11) == Sim.Move.Climb && Of(0x03) == Sim.Move.None);
            check("moves: a downed or dead one has no move, nor one that drags", Of(0x60) == 0 && Of(0x44) == 0 && Of(0x50) == 0);
            var swimmer = new State { Water = 1.5 };
            check("water: a swimmer's eye is 0.2 m over the surface and its hands are busy; at 1.0 m it still wades", Mathf.IsEqualApprox((float)Sim.Move.Eye(swimmer), 1.7f)
                && Sim.Move.HandsBusy(swimmer) && !Sim.Move.HandsBusy(new State { Water = 1.0 }) && !new State { Water = 1.5, Move = Sim.Move.Climb }.Swims);
            check("water: a swimmer is drawn at the surface, treading at its place, and so are the downed and the dead", CharacterAnim.Lift(1.5f, true, false, false) == 0f
                && Mathf.IsEqualApprox(CharacterAnim.Lift(1.5f, true, false, true), 1.5f - CharacterAnim.ProneIn) && CharacterAnim.Lift(.8f, false, false, false) == 0f
                && Mathf.IsEqualApprox(CharacterAnim.Lift(1.5f, false, true, false), 1.5f - CharacterAnim.LyingIn) && CharacterAnim.Lift(.1f, false, true, false) == 0f);
            check("water: a shot, a reload and a throw refused in the water say why", UI.Refusals.Text("swimming") == "not while you swim");
            check("moves: the eye stands at the view's height", Mathf.Abs((float)Sim.Move.Eye(Sim.Move.None) - FpsController.EyeHeight) < 1e-6f);
        }
    }
}
