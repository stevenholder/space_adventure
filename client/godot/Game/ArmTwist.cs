// The arms' twist bones, driven (art/tools/bpy/twist.py builds and weights them).
//
// Linear-blend skinning cannot roll a ring of vertices between two frames
// that are T apart without shrinking it to cos(T/2): with only lowerarm and
// hand, a support hand turned palm-up (~170 degrees from the rest) pinched
// the wrist to a stalk -- the candy wrapper. The rig has, per arm,
// lowerarm_twist_01/02/03 (siblings of the hand, on the forearm at 1/3, 2/3
// and the wrist) and upperarm_twist_01 at the shoulder. Every frame, after the clip and
// after every other modifier (HandIk, ThirdPersonHold: this one keeps
// itself last), each forearm twist bone takes its share of the hand's twist
// about the forearm axis (relative to the rest), and the shoulder one turns
// back by half the upper arm's own twist about its axis, so the deltoid
// does not spin with the humerus. Only the twist bones move: no hand, elbow
// or socket goes anywhere. A skeleton without the bones never gets one
// (Fit), so mobs and old assets are untouched. `-uiArmTwist 0` turns it off
// (before/after renders).

using System;
using System.Collections.Generic;
using Godot;
using Sim = SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public sealed partial class ArmTwist : SkeletonModifier3D
    {
        /// <summary>Off with `-uiArmTwist 0` on the command line (the rig's before/after).</summary>
        public static readonly bool Enabled = ReadFlag() != "0";

        /// <summary>`-uiArmTwist log`: print each driver's twists every second (rig measurements).</summary>
        private static readonly bool Log = ReadFlag() == "log";

        private static string ReadFlag()
        {
            string[] a = OS.GetCmdlineUserArgs();
            for (int i = 0; i + 1 < a.Length; i++)
                if (a[i] == "-uiArmTwist") return a[i + 1];
            return "";
        }

        private double _logAt;

        private struct Side
        {
            public int Upper, Lower, Hand;
            public int[] Twist;          // forearm twist bones
            public double[] Share;       // ... and their share of the hand's twist
            public int Shoulder;         // upperarm_twist_01, -1 none
            public bool Ok;
        }

        private readonly Side[] _sides = new Side[2];
        private readonly double[] _hand = new double[2], _upper = new double[2];   // last twist (radians), for continuity
        private Skeleton3D _sk;

        /// <summary>Last frame's hand twist about the forearm, degrees (0 right, 1 left).</summary>
        public float HandTwist(int side) => (float)(_hand[side] * 180 / Math.PI);

        /// <summary>Last frame's upper-arm twist about its own axis, degrees.</summary>
        public float UpperTwist(int side) => (float)(_upper[side] * 180 / Math.PI);

        /// <summary>Gives every skeleton under `root` that has the twist bones its driver (once).</summary>
        public static void Fit(Node root)
        {
            if (root == null) return;
            var stack = new Stack<Node>();
            stack.Push(root);
            while (stack.Count > 0)
            {
                Node n = stack.Pop();
                if (n is Skeleton3D sk && Find(sk, "lowerarm_twist_01_r") >= 0 && sk.GetNodeOrNull("ArmTwist") == null)
                    sk.AddChild(new ArmTwist { Name = "ArmTwist" });
                foreach (Node c in n.GetChildren()) stack.Push(c);
            }
        }

        /// <summary>A bone by name, or by prefix (an imported skeleton may suffix names).</summary>
        private static int Find(Skeleton3D sk, string name)
        {
            int b = sk.FindBone(name);
            if (b >= 0) return b;
            for (int i = 0; i < sk.GetBoneCount(); i++)
                if (sk.GetBoneName(i).StartsWith(name)) return i;
            return -1;
        }

        private static int Child(Skeleton3D sk, int parent, string prefix)
        {
            if (parent < 0) return -1;
            foreach (int c in sk.GetBoneChildren(parent))
                if (sk.GetBoneName(c).StartsWith(prefix)) return c;
            return -1;
        }

        public override void _EnterTree()
        {
            _sk = GetParent() as Skeleton3D;
            if (_sk == null) return;
            for (int s = 0; s < 2; s++)
            {
                string x = s == 0 ? "r" : "l";
                int hand = Find(_sk, "hand_" + x), low = hand >= 0 ? _sk.GetBoneParent(hand) : -1, up = low >= 0 ? _sk.GetBoneParent(low) : -1;
                var tw = new List<int>();
                var share = new List<double>();
                for (int k = 0; k < Sim.ArmTwist.LowerShares.Length; k++)
                {
                    int b = Child(_sk, low, $"lowerarm_twist_0{k + 1}_{x}");
                    if (b >= 0) { tw.Add(b); share.Add(Sim.ArmTwist.LowerShares[k]); }
                }
                _sides[s] = new Side
                {
                    Upper = up, Lower = low, Hand = hand, Twist = tw.ToArray(), Share = share.ToArray(),
                    Shoulder = Child(_sk, up, "upperarm_twist_01_" + x),
                    Ok = up >= 0 && (tw.Count > 0 || Child(_sk, up, "upperarm_twist_01_" + x) >= 0),
                };
            }
            // Last among the skeleton's modifiers, whatever is added after us.
            _sk.ChildEnteredTree += OnSibling;
        }

        public override void _ExitTree()
        {
            if (_sk != null && IsInstanceValid(_sk)) _sk.ChildEnteredTree -= OnSibling;
        }

        private void OnSibling(Node n)
        {
            if (n != this) CallDeferred(MethodName.KeepLast);
        }

        private void KeepLast()
        {
            if (_sk != null && IsInstanceValid(_sk) && GetParent() == _sk && GetIndex() != _sk.GetChildCount() - 1)
                _sk.MoveChild(this, -1);
        }

        private static Sim.Quat Q(Quaternion q) => new Sim.Quat(q.X, q.Y, q.Z, q.W);
        private static Quaternion G(Sim.Quat q) => new Quaternion((float)q.X, (float)q.Y, (float)q.Z, (float)q.W);
        private static Sim.Vec3 V(Vector3 v) => new Sim.Vec3(v.X, v.Y, v.Z);

        /// <summary>A bone's rotation from its rest, in its parent's frame: pose = delta * rest.</summary>
        private static Sim.Quat Delta(Skeleton3D sk, int bone) =>
            Sim.ArmTwist.Mul(Q(sk.GetBonePoseRotation(bone).Normalized()), Inv(Q(RestRot(sk, bone))));

        private static Quaternion RestRot(Skeleton3D sk, int bone) => sk.GetBoneRest(bone).Basis.Orthonormalized().GetRotationQuaternion().Normalized();

        private static Sim.Quat Inv(Sim.Quat q) => new Sim.Quat(-q.X, -q.Y, -q.Z, q.W);

        /// <summary>Turn `bone` from its rest by `angle` about `axisParent` (a unit axis in its parent's frame).</summary>
        private static void SetTwist(Skeleton3D sk, int bone, Sim.Vec3 axisParent, double angle)
        {
            Quaternion q = G(Sim.ArmTwist.Mul(Sim.ArmTwist.AxisAngle(axisParent, angle), Q(RestRot(sk, bone)))).Normalized();
            sk.SetBonePoseRotation(bone, q);
        }

        public override void _ProcessModificationWithDelta(double delta)
        {
            Skeleton3D sk = GetSkeleton();
            if (sk == null || !Enabled) return;
            for (int s = 0; s < 2; s++)
            {
                Side a = _sides[s];
                if (!a.Ok || a.Hand >= sk.GetBoneCount()) continue;
                // The forearm: the hand's twist about elbow -> wrist, in the
                // forearm's frame. The twist bones are the hand's siblings, so
                // that frame is theirs too.
                Sim.Vec3 fore = V(sk.GetBoneRest(a.Hand).Origin).Normalized();
                if (a.Twist.Length > 0 && !fore.Equals(Sim.Vec3.Zero))
                {
                    double t = Sim.ArmTwist.Unwrap(_hand[s], Sim.ArmTwist.TwistAbout(Delta(sk, a.Hand), fore));
                    _hand[s] = t;
                    for (int k = 0; k < a.Twist.Length; k++) SetTwist(sk, a.Twist[k], fore, a.Share[k] * t);
                }
                // The upper arm: its twist about shoulder -> elbow in the
                // clavicle's frame (its rest axis there); the shoulder bone,
                // its child, turns back about the same axis in its frame.
                if (a.Shoulder >= 0)
                {
                    Vector3 elbowLocal = sk.GetBoneRest(a.Lower).Origin;
                    Sim.Vec3 axisUp = V(elbowLocal).Normalized();
                    Sim.Vec3 axisClav = V(RestRot(sk, a.Upper) * elbowLocal).Normalized();
                    if (!axisUp.Equals(Sim.Vec3.Zero))
                    {
                        double t = Sim.ArmTwist.Unwrap(_upper[s], Sim.ArmTwist.TwistAbout(Delta(sk, a.Upper), axisClav));
                        _upper[s] = t;
                        SetTwist(sk, a.Shoulder, axisUp, Sim.ArmTwist.UpperShare * t);
                    }
                }
            }
            if (Log && (_logAt -= delta) <= 0)
            {
                _logAt = 1.0;
                GD.Print($"armtwist: {GetPath()} hand r {HandTwist(0):F0} l {HandTwist(1):F0} upper r {UpperTwist(0):F0} l {UpperTwist(1):F0}");
            }
        }
    }
}
