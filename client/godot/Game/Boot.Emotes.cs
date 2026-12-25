// Our own gestures (docs/MOVES.md "Emotes"). The server only passes them on;
// while ours plays we see our body from outside: the mouse turns the camera
// about it and not the body. Moving, any action, a hit or a seat ends it.

using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private const float EmoteBack = 3f, EmoteUp = 1.3f;   // m: the camera behind the point it turns about, and that point over the feet

        private EmoteView _emoteView;
        private ActEvent? _emote;      // the one that plays, null for none
        private bool _emoteShown;      // our body has begun it
        private Vec3 _emoteLook;
        private int _emoteHealth;

        private void SendEmote(string id)
        {
            _emoteView.Show(false);
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.Emote, $"{{\"id\":\"{id}\"}}"));
        }

        /// <summary>Our own `act`: the server has passed it on.</summary>
        private void StartEmote(ActEvent act)
        {
            (_emote, _emoteShown, _emoteLook, _emoteHealth) = (act, false, _predictor.State.Facing, _hud.Health);
        }

        /// <summary>Whether an input ends a gesture: a step, any action, the trigger.</summary>
        internal static bool EndsEmote(in LocalInput li) => li.MoveX != 0 || li.MoveY != 0 || li.ActionMask != 0 || li.FirePressed || li.InteractPressed;

        private void EmoteInput(ref LocalInput li)
        {
            if (_emoteView.Open)
                for (int i = 0; i < EmoteView.All.Length; i++)
                    if (_input.Pressed(Key.Key1 + i)) { SendEmote(EmoteView.On(i + 1)); break; }
            if (_emote == null) return;
            if (EndsEmote(li) || _seat != 0 || _selfDowned || _hud.Dead || _hud.Health < _emoteHealth) { _emote = null; return; }
            li.Look = _emoteLook;   // the camera turns, the body stays
        }

        /// <summary>After our camera has been put at the eye.</summary>
        private void EmoteFrame()
        {
            if (_emote is not ActEvent act) return;
            if (!_views.ShowSelf(_net.EntityId, _predictor.Smooth.Pos, _predictor.State.Facing)) { _emote = null; return; }
            if (!_views.Emotes(_net.EntityId))
            {
                if (_emoteShown) { _emote = null; return; }   // played to its end
                _views.OnAct(_net.EntityId, act);
                _emoteShown = _views.Emotes(_net.EntityId);
                if (!_emoteShown) return;   // the body is still loading
            }
            Vector3 about = Frame.Draw(_predictor.Smooth.Pos) + Frame.ToGodot(_predictor.Smooth.Pos.Normalized()) * EmoteUp, back = _camera.GlobalBasis.Z.Normalized();
            float clear = ViewModel.Blocked(about, back, EmoteBack + 0.3f, _colliders, _terrain);
            _camera.GlobalPosition = about + back * Mathf.Clamp(clear - 0.3f, 0.6f, EmoteBack);
        }
    }
}
