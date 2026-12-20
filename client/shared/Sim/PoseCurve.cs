// Authored pose curves (Phase 27 task 4: reload, swings and fists as curves).
//
// A first-person weapon (or an IK target) moves along a small table of keys,
// each a time, a position and a rotation. Between keys: a cubic Hermite with
// Catmull-Rom tangents (non-uniform, so uneven key spacing does not kink the
// speed), zero tangent at the first and last key (the motion eases out of and
// into rest), on the position AND on the rotation quaternion's four
// components (signs aligned to the previous key, then normalised). C1 through
// every key, so a frame-to-frame step is never a jump unless the keys are.
//
// Engine-free like the rest of client/shared: doubles, no Godot type.

using System;

namespace SpaceAdventure.Sim
{
    public readonly struct PoseKey
    {
        public readonly double T;
        public readonly Vec3 P;
        public readonly Quat Q;

        public PoseKey(double t, Vec3 p, Quat q) { T = t; P = p; Q = q; }
    }

    public static class PoseCurve
    {
        /// <summary>Hermite basis on s in [0, 1]: (h00, h10, h01, h11).</summary>
        private static void Basis(double s, out double h00, out double h10, out double h01, out double h11)
        {
            double s2 = s * s, s3 = s2 * s;
            h00 = 2 * s3 - 3 * s2 + 1;
            h10 = s3 - 2 * s2 + s;
            h01 = -2 * s3 + 3 * s2;
            h11 = s3 - s2;
        }

        private static double Dot(Quat a, Quat b) => a.X * b.X + a.Y * b.Y + a.Z * b.Z + a.W * b.W;
        private static Quat Neg(Quat q) => new Quat(-q.X, -q.Y, -q.Z, -q.W);

        /// <summary>
        /// The pose at time `t` (clamped to the first and last key's times).
        /// Keys must be in increasing time; one key is a constant pose.
        /// </summary>
        public static void Eval(PoseKey[] k, double t, out Vec3 p, out Quat q)
        {
            if (k == null || k.Length == 0) { p = Vec3.Zero; q = Quat.Identity; return; }
            int n = k.Length;
            if (n == 1 || t <= k[0].T) { p = k[0].P; q = k[0].Q; return; }
            if (t >= k[n - 1].T) { p = k[n - 1].P; q = Aligned(k, n - 1); return; }
            int i = 0;
            while (i < n - 2 && t >= k[i + 1].T) i++;
            double h = k[i + 1].T - k[i].T;
            double s = h > 0 ? (t - k[i].T) / h : 1;
            Basis(s, out double h00, out double h10, out double h01, out double h11);

            Vec3 m0 = TangentP(k, i), m1 = TangentP(k, i + 1);
            p = k[i].P * h00 + m0 * (h10 * h) + k[i + 1].P * h01 + m1 * (h11 * h);

            // Quaternions as 4-vectors, each key on the previous one's hemisphere.
            Quat a = Aligned(k, i), b = Aligned(k, i + 1);
            Quat ta = TangentQ(k, i), tb = TangentQ(k, i + 1);
            double x = a.X * h00 + ta.X * h10 * h + b.X * h01 + tb.X * h11 * h;
            double y = a.Y * h00 + ta.Y * h10 * h + b.Y * h01 + tb.Y * h11 * h;
            double z = a.Z * h00 + ta.Z * h10 * h + b.Z * h01 + tb.Z * h11 * h;
            double w = a.W * h00 + ta.W * h10 * h + b.W * h01 + tb.W * h11 * h;
            double len = Math.Sqrt(x * x + y * y + z * z + w * w);
            q = len > 1e-12 ? new Quat(x / len, y / len, z / len, w / len) : a;
        }

        /// <summary>Key j's quaternion on the hemisphere of key j-1 (chained from key 0).</summary>
        private static Quat Aligned(PoseKey[] k, int j)
        {
            Quat q = k[0].Q;
            for (int i = 1; i <= j; i++) q = Dot(q, k[i].Q) < 0 ? Neg(k[i].Q) : k[i].Q;
            return q;
        }

        private static Vec3 TangentP(PoseKey[] k, int j)
        {
            if (j <= 0 || j >= k.Length - 1) return Vec3.Zero;
            double dt = k[j + 1].T - k[j - 1].T;
            return dt > 0 ? (k[j + 1].P - k[j - 1].P) * (1 / dt) : Vec3.Zero;
        }

        private static Quat TangentQ(PoseKey[] k, int j)
        {
            if (j <= 0 || j >= k.Length - 1) return new Quat(0, 0, 0, 0);
            double dt = k[j + 1].T - k[j - 1].T;
            if (dt <= 0) return new Quat(0, 0, 0, 0);
            Quat a = Aligned(k, j - 1), b = Aligned(k, j + 1);
            return new Quat((b.X - a.X) / dt, (b.Y - a.Y) / dt, (b.Z - a.Z) / dt, (b.W - a.W) / dt);
        }

        /// <summary>0..1 smoothstep: 3x^2 - 2x^3 on x clamped to [0, 1].</summary>
        public static double Smooth(double x)
        {
            x = x < 0 ? 0 : x > 1 ? 1 : x;
            return x * x * (3 - 2 * x);
        }
    }
}
