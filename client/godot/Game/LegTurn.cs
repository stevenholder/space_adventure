// The legs run where the body goes; the chest looks where the player aims.
//
// The bodies carry one jog and one sprint, both straight ahead (the Universal
// Animation Library's free tier has no sidestep or back-pedal). Played for a
// body that moves sideways or backwards, the feet slide across the ground. So
// the gait's legs are turned toward the way the body moves, half at the pelvis
// and half at the hips, with the spine turned back by as much as the pelvis;
// and when the body moves backwards the gait plays in reverse.
//
// It writes the skeleton's own pose straight after the mixer has: worn pieces
// copy that pose (BoneMirror) and the hands' IK runs on top of it, so neither
// needs to know. Every clip keys every bone, so the next frame starts clean.

using Godot;

namespace SpaceAdventure.Game
{
    internal sealed class LegTurn
    {
        /// <summary>Past this many degrees off the front the gait runs in reverse, until it is back under the second.</summary>
        internal const float BackAt = 100f, BackOff = 80f;
        private const float Ease = 10f;   // 1/s: how fast the legs come round

        private readonly Skeleton3D _sk;
        private readonly int _root, _pelvis, _spine, _thighL, _thighR;
        private float _turn;    // degrees the legs are turned now, + to the body's right
        private bool _back;

        private LegTurn(Skeleton3D sk)
        {
            _sk = sk;
            _root = BoneMirror.Find(sk, "Root");
            _pelvis = BoneMirror.Find(sk, "pelvis");
            _spine = BoneMirror.Find(sk, "spine_01");
            _thighL = BoneMirror.Find(sk, "thigh_l");
            _thighR = BoneMirror.Find(sk, "thigh_r");
        }

        /// <summary>For a body on the shared human skeleton, else null.</summary>
        public static LegTurn For(Node model, AnimationPlayer player)
        {
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(model))
            {
                var legs = new LegTurn(sk);
                if (legs._root < 0 || legs._pelvis < 0 || legs._spine < 0 || legs._thighL < 0 || legs._thighR < 0
                    || sk.GetBoneParent(legs._pelvis) != legs._root || sk.GetBoneParent(legs._spine) != legs._pelvis
                    || sk.GetBoneParent(legs._thighL) != legs._pelvis || sk.GetBoneParent(legs._thighR) != legs._pelvis) return null;
                player.MixerApplied += legs.Apply;
                return legs;
            }
            return null;
        }

        /// <summary>Degrees between the way a skeleton faces (-Z) and the way it moves, + to its right; 0 when it stands.</summary>
        internal static float Heading(Basis model, Vector3 move)
        {
            float ahead = move.Dot(-model.Z.Normalized()), right = move.Dot(model.X.Normalized());
            return ahead * ahead + right * right < 1e-6f ? 0f : Mathf.RadToDeg(Mathf.Atan2(right, ahead));
        }

        /// <summary>A heading as a turn of the legs (never past BackAt) and whether the gait runs in reverse.</summary>
        internal static (float turn, bool back) Split(float heading, bool wasBack)
        {
            bool back = Mathf.Abs(heading) > (wasBack ? BackOff : BackAt);
            return (back ? heading - 180f * Mathf.Sign(heading) : heading, back);
        }

        /// <summary>Once a frame: the way a body in a gait moves (world space), or null for any other clip. True: play the gait in reverse.</summary>
        public bool Aim(Vector3? move, float dt)
        {
            float to = 0f;
            if (move is Vector3 m) (to, _back) = Split(Heading(_sk.GlobalBasis, m), _back);
            else _back = false;
            _turn = Mathf.Lerp(_turn, to, 1f - Mathf.Exp(-Ease * Mathf.Max(dt, 0f)));
            return _back;
        }

        internal void Apply()
        {
            if (Mathf.Abs(_turn) < 0.5f || !GodotObject.IsInstanceValid(_sk)) return;
            // Skeleton space is the model's: +Y up, facing -Z; a turn to the right is about -Y.
            var half = new Quaternion(Vector3.Up, Mathf.DegToRad(-_turn * 0.5f));
            Quaternion root = _sk.GetBonePoseRotation(_root), pelvis = root * _sk.GetBonePoseRotation(_pelvis), turned = half * pelvis;
            Quaternion spine = pelvis * _sk.GetBonePoseRotation(_spine);
            foreach (int thigh in new[] { _thighL, _thighR })
                _sk.SetBonePoseRotation(thigh, (turned.Inverse() * half * half * pelvis * _sk.GetBonePoseRotation(thigh)).Normalized());
            _sk.SetBonePoseRotation(_spine, (turned.Inverse() * spine).Normalized());
            _sk.SetBonePoseRotation(_pelvis, (root.Inverse() * turned).Normalized());
        }
    }
}
