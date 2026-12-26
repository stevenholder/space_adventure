using Godot;
using System.Linq;

namespace SpaceAdventure.Game
{
    // The imported idle is a forward fighting stance. Keep its breathing,
    // shoulder and arm motion over a level, two-footed base when unarmed.
    internal static class StandingPose
    {
        public static void Apply(Node3D model, BodyBuild build)
        {
            var player = AssetRegistry.Descendants<AnimationPlayer>(model).FirstOrDefault();
            var rig = AssetRegistry.Descendants<Skeleton3D>(model).FirstOrDefault();
            if (player == null || rig == null || !player.HasAnimation("idle")) return;

            // The asset registry shares the original library between characters.
            // Give this player its own idle and get-up. Other clips stay shared.
            var original = player.GetAnimationLibrary("");
            var source = original.GetAnimation("idle");
            var clip = (Animation)source.Duplicate();
            // Work in skeleton space, then express the bend about the parent's
            // local axis. The bind frames of left and right limbs are mirrored.
            Quaternion InitialFrame(int bone)
            {
                string name = BoneMirror.Canon(rig.GetBoneName(bone));
                if (name == "spine_03")
                    return rig.GetBoneGlobalRest(bone).Basis.GetRotationQuaternion();
                int parent = rig.GetBoneParent(bone);
                if (parent < 0) return Quaternion.Identity;
                for (int i = 0; i < source.GetTrackCount(); i++)
                    if (source.TrackGetType(i) == Animation.TrackType.Rotation3D &&
                        source.TrackGetPath(i).GetConcatenatedSubNames() == rig.GetBoneName(bone))
                        return InitialFrame(parent) * source.RotationTrackInterpolate(i, 0).Normalized();
                return InitialFrame(parent) * rig.GetBoneRest(bone).Basis.GetRotationQuaternion();
            }
            // The female mesh has a deeper lumbar hollow in its bind pose.
            // Roll the top of the pelvis back, carry the waist over the hips,
            // then return the rib cage over the feet. Compensate at the hips
            // so the leg chains do not inherit the pelvic tilt.
            float tuck = build.Frame == 'C' ? 9 : 5 + .03f * build.Heavy;
            float ribs = tuck * .52f;
            for (int t = 0; t < source.GetTrackCount(); t++)
            {
                string path = source.TrackGetPath(t).GetConcatenatedSubNames();
                int bone = rig.FindBone(path);
                if (bone < 0) continue;
                string name = BoneMirror.Canon(path);
                var rest = rig.GetBoneRest(bone);
                bool planted = name is "pelvis" or "thigh_l" or "thigh_r" or "calf_l" or "calf_r"
                    or "foot_l" or "foot_r" or "ball_l" or "ball_r";
                if (source.TrackGetType(t) == Animation.TrackType.Position3D && name == "pelvis")
                {
                    for (int k = 0; k < source.TrackGetKeyCount(t); k++)
                        clip.TrackSetKeyValue(t, k, rest.Origin - new Vector3(0, 0, .002f));
                    continue;
                }
                if (source.TrackGetType(t) != Animation.TrackType.Rotation3D) continue;
                bool spine = name is "spine_01" or "spine_02" or "spine_03" or "neck_01" or "head";
                bool forearm = name is "lowerarm_l" or "lowerarm_r";
                if (!planted && !spine && !forearm) continue;

                // Soft knees, level feet, gaze near horizontal. Keep every
                // joint's local length and the original wrist/finger tracks.
                float bend = name switch
                {
                    "pelvis" => tuck,
                    "spine_02" => -tuck * .18f,
                    "spine_03" => -tuck * .82f - ribs,
                    "neck_01" => ribs,
                    "thigh_l" or "thigh_r" => 4 - tuck,
                    "calf_l" or "calf_r" => -8,
                    "foot_l" or "foot_r" => 4,
                    "head" => -5,
                    "lowerarm_l" or "lowerarm_r" => build.Frame == 'C' ? -12 : -23,
                    _ => 0
                };
                int parent = rig.GetBoneParent(bone);
                var basis = forearm ? InitialFrame(parent).Normalized()
                    : rig.GetBoneGlobalRest(parent).Basis.GetRotationQuaternion();
                var adjust = new Quaternion(basis.Inverse() * Vector3.Right, Mathf.DegToRad(bend));
                var align = adjust * rest.Basis.GetRotationQuaternion();
                var first = source.RotationTrackInterpolate(t, 0).Normalized();
                for (int k = 0; k < source.TrackGetKeyCount(t); k++)
                {
                    var rotation = source.TrackGetKeyValue(t, k).AsQuaternion().Normalized();
                    var target = planted ? align : forearm ? adjust * rotation : align * first.Inverse() * rotation;
                    clip.TrackSetKeyValue(t, k, target.Normalized());
                }
            }
            var library = new AnimationLibrary();
            foreach (var key in original.GetAnimationList())
                library.AddAnimation(key, key.ToString() switch
                {
                    "idle" => clip,
                    "revive" => Revive(original.GetAnimation(key), rig),
                    _ => original.GetAnimation(key)
                });
            player.RemoveAnimationLibrary("");
            player.AddAnimationLibrary("", library);
        }

        // At the kneel the neck leans back while the head pitches forward
        // about 40 degrees, folding the throat into the underside of the jaw.
        // Transfer pitch to the neck, cancelling it in the head's parent
        // frame so the gaze still follows the original get-up.
        private static Animation Revive(Animation source, Skeleton3D rig)
        {
            int neck = BoneMirror.Find(rig, "neck_01"), head = BoneMirror.Find(rig, "head");
            if (neck < 0 || head < 0 || rig.GetBoneParent(head) != neck || source.Length <= 0)
                return source;
            int neckTrack = -1, headTrack = -1;
            for (int t = 0; t < source.GetTrackCount(); t++)
            {
                if (source.TrackGetType(t) != Animation.TrackType.Rotation3D) continue;
                string bone = source.TrackGetPath(t).GetConcatenatedSubNames();
                if (bone == rig.GetBoneName(neck)) neckTrack = t;
                if (bone == rig.GetBoneName(head)) headTrack = t;
            }
            if (neckTrack < 0 || headTrack < 0) return source;
            var clip = (Animation)source.Duplicate();
            var axis = rig.GetBoneGlobalRest(neck).Basis.GetRotationQuaternion().Inverse() * Vector3.Right;
            // Match the baked prone -> kneel -> stand easing. Both end
            // poses stay identical for blending with downed idle and gait.
            foreach (int t in new[] { neckTrack, headTrack })
                for (int k = 0; k < source.TrackGetKeyCount(t); k++)
                {
                    float phase = (float)(source.TrackGetKeyTime(t, k) / source.Length);
                    float weight = Mathf.SmoothStep(0, 1, 1 - Mathf.Abs(2 * phase - 1));
                    if (weight <= 0) continue;
                    var pitch = new Quaternion(axis, Mathf.DegToRad(-23f * weight));
                    var q = source.TrackGetKeyValue(t, k).AsQuaternion();
                    var rotated = t == neckTrack ? q * pitch : pitch.Inverse() * q;
                    clip.TrackSetKeyValue(t, k, rotated.Normalized());
                }
            return clip;
        }
    }
}
