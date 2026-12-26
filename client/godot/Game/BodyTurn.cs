// The legs run where the body goes; the chest and the gun look where the
// player aims.
//
// The bodies carry one jog and one sprint, both straight ahead (the Universal
// Animation Library's free tier has no sidestep or back-pedal). Played for a
// body that moves sideways or backwards, the feet slide across the ground. So
// the gait's legs are turned toward the way the body moves, half at the pelvis
// and half at the hips, with the spine turned back by as much as the pelvis;
// and when the body moves backwards the gait plays in reverse.
//
// The holds are level, so a player looking up or down is tilted by hand: half
// the pitch in the spine, the other half in the neck and, with a gun, in the
// gun: ThirdPersonHold tips it about the shoulders and the hands' IK follows.
// Head and gun so end up at the whole of it. The body itself stays upright
// (PROTOCOL `pitch_q`), and a blade or empty hands only look.
//
// It writes the skeleton's own pose straight after the mixer has: worn pieces
// copy that pose (BoneMirror) and the hands' IK runs on top of it, so neither
// needs to know. Every clip keys every bone, so the next frame starts clean.

using Godot;

namespace SpaceAdventure.Game
{
    internal sealed class BodyTurn
    {
        /// <summary>Past this many degrees off the front the gait runs in reverse, until it is back under the second.</summary>
        internal const float BackAt = 115f, BackOff = 95f;   // a plain sidestep runs forwards
        private const float Ease = 10f;   // 1/s: how fast the legs come round

        private readonly Skeleton3D _sk;
        private readonly int _root, _pelvis, _spine, _thighL, _thighR;
        private float _turn;    // degrees the legs are turned now, + to the body's right
        private bool _back;

        /// <summary>The most the spine takes of a pitch, degrees; the neck and the gun take the rest.</summary>
        internal const float SpineMost = 35f;
        /// <summary>On the skeleton, for ThirdPersonHold: the degrees a held gun still has to be tipped up.</summary>
        internal static readonly StringName GunMeta = "gun_up";
        /// <summary>The third-person gun holds are posed with the barrel this far under level (human.py `aim3p`): taken out, so a gun points where its owner looks.</summary>
        internal const float HoldDroop = 8.3f;
        private readonly int[] _bend;
        private readonly int _neck;
        private readonly System.Collections.Generic.List<(int bone, float degrees)> _tilt = new();
        private float _pitch;    // degrees, + up
        private float _gun;      // 0 none .. 1 a gun in the hands

        private BodyTurn(Skeleton3D sk)
        {
            _sk = sk;
            _root = BoneMirror.Find(sk, "Root");
            _pelvis = BoneMirror.Find(sk, "pelvis");
            _spine = BoneMirror.Find(sk, "spine_01");
            _thighL = BoneMirror.Find(sk, "thigh_l");
            _thighR = BoneMirror.Find(sk, "thigh_r");
            _bend = new[] { _spine, BoneMirror.Find(sk, "spine_02"), BoneMirror.Find(sk, "spine_03") };
            _neck = BoneMirror.Find(sk, "neck_01");
        }

        /// <summary>For a body on the shared human skeleton, else null.</summary>
        public static BodyTurn For(Node model, AnimationPlayer player)
        {
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(model))
            {
                var legs = new BodyTurn(sk);
                if (legs._root < 0 || legs._pelvis < 0 || legs._spine < 0 || legs._thighL < 0 || legs._thighR < 0
                    || sk.GetBoneParent(legs._pelvis) != legs._root || sk.GetBoneParent(legs._spine) != legs._pelvis
                    || sk.GetBoneParent(legs._thighL) != legs._pelvis || sk.GetBoneParent(legs._thighR) != legs._pelvis) return null;
                legs.Acts = ActLayer.For(sk, player);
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

        /// <summary>Once a frame: how far up the body looks (degrees), and whether it holds a gun to point there.</summary>
        public void Look(float pitch, bool gun, float dt = 1f)
        {
            float w = Mathf.MoveToward(_gun, gun ? 1f : 0f, Mathf.Max(dt, 0f) / ViewModel.SwapDown);   // with the weapon, up or down
            if (pitch == _pitch && w == _gun && _sk.HasMeta(GunMeta)) return;
            (_pitch, _gun) = (pitch, w);
            _sk.SetMeta(GunMeta, w * (Share(pitch, w).rest + HoldDroop));
        }

        /// <summary>A pitch as what each of the three spine bones, and then the neck and the gun, add to it.</summary>
        internal static (float spine, float rest) Share(float pitch, float gun)
        {
            float back = Mathf.Clamp(pitch * (0.25f + 0.25f * gun), -SpineMost, SpineMost);
            return (back / 3f, pitch - back);
        }

        /// <summary>What the arms do besides, on the same skeleton (null: a body without the bones for it).</summary>
        internal ActLayer Acts { get; private set; }

        internal void Apply()
        {
            if (!GodotObject.IsInstanceValid(_sk)) return;
            Acts?.Apply();
            TurnLegs();
            Tilt();
        }

        private void Tilt()
        {
            if (Mathf.Abs(_pitch) < 0.5f || _neck < 0 || System.Array.IndexOf(_bend, -1) >= 0) return;
            (float spine, float rest) = Share(_pitch, _gun);
            _tilt.Clear();
            foreach (int b in _bend) _tilt.Add((b, spine));
            _tilt.Add((_neck, rest));
            // All about the body's own right (+X), so what a parent has turned
            // already does not matter: each bone's is worked out on the pose as it was.
            var to = new Quaternion[_tilt.Count];
            for (int i = 0; i < to.Length; i++)
            {
                Quaternion above = Quaternion.Identity;
                for (int p = _sk.GetBoneParent(_tilt[i].bone); p >= 0; p = _sk.GetBoneParent(p)) above = (_sk.GetBonePoseRotation(p) * above).Normalized();
                to[i] = (above.Inverse() * new Quaternion(Vector3.Right, Mathf.DegToRad(_tilt[i].degrees)) * above * _sk.GetBonePoseRotation(_tilt[i].bone)).Normalized();
            }
            for (int i = 0; i < to.Length; i++) _sk.SetBonePoseRotation(_tilt[i].bone, to[i]);
        }

        private void TurnLegs()
        {
            if (Mathf.Abs(_turn) < 0.5f) return;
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
