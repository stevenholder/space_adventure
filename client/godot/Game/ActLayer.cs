// A motion of the arms over whatever the legs do (docs/MOVES.md "Clips"): the
// `act_*` clips stand still from the pelvis down, so their bones from
// `spine_01` up are laid over the gait that plays.
//
// What the hands hold decides how much of the body takes part. Nothing: all of
// it. A one-handed blade: only the free left arm, and a clip made for the right
// hand is mirrored. A weapon in both hands: the pose stays the weapon's, and
// the left hand alone goes where the clip has it (ThirdPersonHold, HandIk).

using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game
{
    internal sealed class ActLayer
    {
        internal enum Hands { Free, Left, Hold }

        /// <summary>On the skeleton, for ThirdPersonHold: where the left hand's bone goes, in the chest's frame, and how far it is on its way there (0: not at all).</summary>
        internal static readonly StringName HandMeta = "act_hand", WeightMeta = "act_weight";
        private const float In = 0.15f, Out = 0.2f;

        private readonly Skeleton3D _sk;
        private readonly AnimationPlayer _player;
        private readonly int _chest, _handL;
        private readonly List<int> _upper = new(), _left = new();   // parents before children
        private readonly Dictionary<int, int> _mirror = new();      // a bone of the left arm -> the right arm's
        private readonly Dictionary<string, Dictionary<int, int>> _tracks = new();
        private readonly Dictionary<int, Quaternion> _clip = new();
        private Animation _anim;
        private Dictionary<int, int> _track;
        private double _from;
        private bool _mirrored, _whole;

        /// <summary>What the body has in its hands now.</summary>
        internal Hands Holding;

        private ActLayer(Skeleton3D sk, AnimationPlayer player)
        {
            (_sk, _player) = (sk, player);
            _chest = BoneMirror.Find(sk, "spine_03");
            _handL = BoneMirror.Find(sk, "hand_l");
            Below(BoneMirror.Find(sk, "spine_01"), _upper);
            Below(BoneMirror.Find(sk, "clavicle_l"), _left);
            foreach (int b in _left)
            {
                string name = BoneMirror.Canon(sk.GetBoneName(b));
                _mirror[b] = name.EndsWith("_l") ? BoneMirror.Find(sk, name[..^1] + "r") : -1;
            }
        }

        public static ActLayer For(Skeleton3D sk, AnimationPlayer player)
        {
            var acts = new ActLayer(sk, player);
            return acts._chest < 0 || acts._handL < 0 || acts._left.Count == 0 || acts._mirror.ContainsValue(-1) ? null : acts;
        }

        private void Below(int bone, List<int> into)
        {
            if (bone < 0) return;
            into.Add(bone);
            foreach (int child in _sk.GetBoneChildren(bone)) Below(child, into);
        }

        /// <summary>Play `clip` once; `whole`: it was made for what the hands hold (a flinch, a swing), so all of it shows. False: this body has none.</summary>
        public bool Play(string clip, bool whole = false)
        {
            if (!_player.HasAnimation(clip)) return false;
            _whole = whole;
            _anim = _player.GetAnimation(clip);
            _from = Clock.Now;
            _mirrored = clip == "act_throw";   // the one that is the right hand's
            if (!_tracks.TryGetValue(clip, out _track))
            {
                _tracks[clip] = _track = new Dictionary<int, int>();
                for (int t = 0; t < _anim.GetTrackCount(); t++)
                    if (_anim.TrackGetType(t) == Animation.TrackType.Rotation3D && _sk.FindBone(_anim.TrackGetPath(t).GetConcatenatedSubNames()) is int b and >= 0)
                        _track[b] = t;
            }
            return true;
        }

        public void Stop() => _anim = null;
        /// <summary>Self-test: as if it had begun that much sooner.</summary>
        internal void Skip(double seconds) => _from -= seconds;

        /// <summary>How much of the motion shows `t` seconds into one that lasts `length`.</summary>
        internal static float Weight(double t, double length) =>
            Mathf.SmoothStep(0f, 1f, (float)System.Math.Min(t / In, (length - t) / Out));

        /// <summary>On the pose the mixer has just left.</summary>
        internal void Apply()
        {
            double t = _anim != null ? Clock.Now - _from : 0;
            if (_anim != null && t >= _anim.Length) _anim = null;
            float w = _anim != null ? Weight(t, _anim.Length) : 0f;
            Hands how = _whole ? Hands.Free : Holding;
            _sk.SetMeta(WeightMeta, how == Hands.Hold ? w : 0f);
            if (w <= 0f) return;
            _clip.Clear();
            foreach (int b in _upper) _clip[b] = _track.TryGetValue(b, out int track) ? _anim.RotationTrackInterpolate(track, t).Normalized() : _sk.GetBoneRest(b).Basis.GetRotationQuaternion();
            if (how != Hands.Free && _mirrored) MirrorArm();
            if (how == Hands.Hold)
            {
                Transform3D hand = Transform3D.Identity;
                for (int b = _handL; b != _chest && b >= 0; b = _sk.GetBoneParent(b)) hand = new Transform3D(new Basis(_clip[b]), _sk.GetBonePosePosition(b)) * hand;
                _sk.SetMeta(HandMeta, hand);
                return;
            }
            foreach (int b in how == Hands.Free ? _upper : _left) _sk.SetBonePoseRotation(b, _sk.GetBonePoseRotation(b).Slerp(_clip[b], w).Normalized());
        }

        /// <summary>
        /// The left arm as the mirror image of the clip's right one, both seen
        /// from the chest: how far each bone is turned from its rest, reflected
        /// across the body's middle (skeleton space: +X is its right).
        /// </summary>
        private void MirrorArm()
        {
            Quaternion rest = RestOf(_chest);
            var turned = new Dictionary<int, Quaternion> { [_chest] = rest };
            foreach (int l in _left)
            {
                int r = _mirror[l];
                Quaternion right = _clip[r];
                for (int p = _sk.GetBoneParent(r); p != _chest; p = _sk.GetBoneParent(p)) right = _clip[p] * right;
                Quaternion turn = rest * right * RestOf(r).Inverse();
                turned[l] = new Quaternion(turn.X, -turn.Y, -turn.Z, turn.W) * RestOf(l);
            }
            foreach (int l in _left) _clip[l] = (turned[_sk.GetBoneParent(l)].Inverse() * turned[l]).Normalized();
        }

        private Quaternion RestOf(int bone) => _sk.GetBoneGlobalRest(bone).Basis.GetRotationQuaternion();
    }
}
