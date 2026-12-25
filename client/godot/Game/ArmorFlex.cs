using Godot;
using System;
using System.Collections.Generic;

namespace SpaceAdventure.Game
{
    // Sliding waist plates retract as the leading thigh closes against the
    // torso. Only the armor's private bind poses move, never the wearer's rig.
    internal sealed partial class ArmorFlex : Node
    {
        private Skeleton3D rig;
        private int pelvis, spine, left, right, kneeL, kneeR;
        private readonly List<(int index, Transform3D rest)> binds = new();
        private Skin skin;
        private float previous = float.NaN;
        private bool belt;
        private float mass;

        public static void Install(MeshInstance3D part, HashSet<int> used, bool isBelt, float mass)
        {
            var sk = part.GetNodeOrNull<Skeleton3D>(part.Skeleton);
            if (sk == null || used.Count == 0) return;
            int Find(string name) => BoneMirror.Find(sk, name);
            int hip = Find("pelvis"), chest = Find("spine_03"), l = Find("thigh_l"), r = Find("thigh_r");
            int kl = Find("calf_l"), kr = Find("calf_r");
            if (hip < 0 || chest < 0 || l < 0 || r < 0 || kl < 0 || kr < 0) return;
            var driver = new ArmorFlex
            {
                rig = sk, pelvis = hip, spine = chest, left = l, right = r, kneeL = kl, kneeR = kr,
                skin = (Skin)part.Skin.Duplicate(), belt = isBelt, mass = mass, ProcessPriority = AssetRegistry.MirrorPriority + 1
            };
            foreach (int i in used) driver.binds.Add((i, driver.skin.GetBindPose(i)));
            part.Skin = driver.skin;
            part.AddChild(driver);
        }

        public override void _Process(double delta)
        {
            Vector3 At(int i) => rig.GetBoneGlobalPose(i).Origin;
            var up = (At(spine) - At(pelvis)).Normalized();
            float closure = Math.Max(up.Dot((At(kneeL) - At(left)).Normalized()), up.Dot((At(kneeR) - At(right)).Normalized()));
            float lift = Mathf.SmoothStep(-.13f, .22f, closure);
            if (Math.Abs(previous - lift) < .001f) return;
            previous = lift;
            // Ramp the front lip above the rising knee while keeping the rear
            // edge seated at the hips. Expand the outer shell as it slides.
            // The two lamellae telescope under the breastplate in deep flexion.
            float compression = belt ? 0 : .59f;
            float y = belt ? 0 : 1.19f * compression + .045f + .09f * mass;
            var basis = new Basis(Vector3.Right * (1 + (belt ? .172f : 0) * lift), Vector3.Up * (1 - compression * lift),
                new Vector3(0, belt ? -.155f * lift : 0, 1 + (belt ? .38f : -.46f) * lift));
            float slide = belt ? 0 : -.159f - .094f * mass;
            var adjustment = new Transform3D(basis, new Vector3(0, y, slide) * lift);
            foreach (var (index, rest) in binds)
                skin.SetBindPose(index, rest * adjustment);
        }
    }
}
