// Arm twist bones: the swing/twist split their driver needs (client/godot/Game/ArmTwist.cs).
//
// Engine-free like the rest of client/shared: doubles, no Godot type.

using System;

namespace SpaceAdventure.Sim
{
    /// <summary>
    /// The rig's twist bones (art/tools/bpy/twist.py): per arm
    /// <c>lowerarm_twist_01/02/03</c> on the forearm at 1/3, 2/3 and 3/3 elbow
    /// to wrist, each taking that share of the hand's twist about the forearm,
    /// and <c>upperarm_twist_01</c> at the shoulder taking
    /// <see cref="UpperShare"/> of the upper arm's own twist.
    /// </summary>
    public static class ArmTwist
    {
        /// <summary>Each forearm twist bone's share of the hand's twist (= where it sits, elbow 0 .. wrist 1).</summary>
        public static readonly double[] LowerShares = { 1.0 / 3.0, 2.0 / 3.0, 1.0 };

        /// <summary>The shoulder twist bone's share of the upper arm's twist: it counter-turns.</summary>
        public const double UpperShare = -0.5;

        /// <summary>|twist| past this (radians) is wrapped back by a turn, so it never winds up.</summary>
        public const double Limit = 4 * Math.PI / 3;

        /// <summary>
        /// Twist of rotation <paramref name="q"/> about unit <paramref name="axis"/>
        /// (swing/twist split, q = swing * twist): radians in [-pi, pi).
        /// A rotation that is all swing gives 0; q's sign does not matter.
        /// </summary>
        public static double TwistAbout(Quat q, Vec3 axis)
        {
            double p = q.X * axis.X + q.Y * axis.Y + q.Z * axis.Z;
            if (Math.Abs(p) < 1e-12 && Math.Abs(q.W) < 1e-12) return 0;   // a half-turn swing: no twist defined
            return Wrap(2 * Math.Atan2(p, q.W));
        }

        /// <summary>An angle into [-pi, pi).</summary>
        public static double Wrap(double a)
        {
            a = (a + Math.PI) % (2 * Math.PI);
            if (a < 0) a += 2 * Math.PI;
            return a - Math.PI;
        }

        /// <summary>
        /// <paramref name="now"/> (from <see cref="TwistAbout"/>) moved by whole
        /// turns to the value nearest <paramref name="prev"/>: a twist through
        /// +-180 keeps going the way it went instead of flipping; past
        /// <see cref="Limit"/> it is wrapped back (a spin never winds the arm).
        /// </summary>
        public static double Unwrap(double prev, double now)
        {
            double x = now + 2 * Math.PI * Math.Round((prev - now) / (2 * Math.PI));
            if (x > Limit) x -= 2 * Math.PI;
            else if (x < -Limit) x += 2 * Math.PI;
            return x;
        }

        /// <summary>The rotation by <paramref name="angle"/> radians about unit <paramref name="axis"/>.</summary>
        public static Quat AxisAngle(Vec3 axis, double angle)
        {
            double s = Math.Sin(angle / 2);
            return new Quat(axis.X * s, axis.Y * s, axis.Z * s, Math.Cos(angle / 2));
        }

        /// <summary>a * b (apply b, then a).</summary>
        public static Quat Mul(Quat a, Quat b) => new Quat(
            a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y,
            a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
            a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W,
            a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z);
    }
}
