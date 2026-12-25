// Crouch, slide, roll and climb in the own client (docs/MOVES.md parts 4 and 5): what the
// keys ask for, and the eye, gun and body that follow the predicted move.
// The rules are Sim.Move's; others' bodies follow their rows (Entities).
using Godot;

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
            byte move = _seat == 0 && !_selfDowned && !_hud.Dead ? _predictor.State.Move : Sim.Move.None;
            float drop = _seat != 0 ? 0f : _selfDowned ? DownedEyeDrop : (float)(FpsController.EyeHeight - Sim.Move.Eye(move));
            _fps.EyeDrop = _seat != 0 || _selfDowned ? drop : Mathf.Lerp(_fps.EyeDrop, drop, 1f - Mathf.Exp(-EyeEase * dt));
            _viewModel.Move = move;
        }

        private static void MovesChecks(System.Action<string, bool> check)
        {
            byte Of(int flags) => Net.EntityFlags.MoveOf((byte)flags);
            check("moves: a player's row says crouched, rolling, sliding, climbing or standing", Of(0x41) == Sim.Move.Crouch && Of(0x81) == Sim.Move.Roll
                && Of(0xc1) == Sim.Move.Slide && Of(0x11) == Sim.Move.Climb && Of(0x03) == Sim.Move.None);
            check("moves: a downed or dead one has no move, nor one that drags", Of(0x60) == 0 && Of(0x44) == 0 && Of(0x50) == 0);
            check("moves: the eye stands at the view's height", Mathf.Abs((float)Sim.Move.Eye(Sim.Move.None) - FpsController.EyeHeight) < 1e-6f);
        }
    }
}
