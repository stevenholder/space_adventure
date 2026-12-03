// Analytic two-bone IK (Phase 27 task 2: hands on the weapon).
//
// Engine-free like the rest of client/shared: no Godot type, doubles
// throughout, no Math.Pow. The client converts to Godot types at the edge.

using System;

namespace SpaceAdventure.Sim
{
    /// <summary>
    /// Closed-form two-bone (shoulder-elbow-hand) solve. No iteration, so the
    /// result is a pure function of its inputs and never pops between frames
    /// unless the inputs do.
    /// </summary>
    public static class HandIk
    {
        /// <summary>Reach is kept this far inside [|upper-lower|, upper+lower] (modifier: 1e-4f).</summary>
        public const double ReachMargin = 1e-4;

        /// <summary>Bones shorter than this make the solve degenerate (modifier: 1e-5f).</summary>
        public const double BoneEps = 1e-5;

        /// <summary>
        /// Solves a two-bone chain rooted at <paramref name="shoulder"/>
        /// reaching for <paramref name="target"/>, with the elbow bent toward
        /// <paramref name="pole"/>.
        /// <list type="bullet">
        /// <item><c>dir = (target - shoulder).Normalized()</c></item>
        /// <item><c>overshoot = |target - shoulder| - upper - lower</c>, before clamping
        /// (positive = beyond reach), in the caller's units; the engine scales it to world metres.</item>
        /// <item><c>dist = clamp(|target - shoulder|, |upper - lower| + 1e-4, upper + lower - 1e-4)</c></item>
        /// <item><c>hand = shoulder + dir * dist</c>: reach is clamped, never NaN.</item>
        /// <item><c>cosA = (upper^2 + dist^2 - lower^2) / (2 * upper * dist)</c>, clamped to [-1, 1].</item>
        /// <item><c>poleDir = (pole - shoulder).RejectFrom(dir).Normalized()</c>; when that is
        /// Zero (pole colinear with dir) it falls back to <c>poleFallback.RejectFrom(dir).Normalized()</c>,
        /// and only if that is also Zero to <c>Cross(dir, (0,1,0))</c>, then <c>Cross(dir, (1,0,0))</c>.</item>
        /// <item><c>elbow = shoulder + dir * (upper * cosA) + poleDir * (upper * sin(acos(cosA)))</c></item>
        /// </list>
        /// Mirrors the shipped modifier in client/godot/Game/HandIk.cs (Solve).
        /// </summary>
        /// <param name="shoulder">Chain root, world metres.</param>
        /// <param name="target">Desired hand position, world metres.</param>
        /// <param name="pole">Point the elbow bends toward.</param>
        /// <param name="poleFallback">Bend direction used when <paramref name="pole"/> is colinear
        /// with the reach line. The engine passes its upper bone's global basis X.</param>
        /// <param name="upper">Upper-arm bone length, metres.</param>
        /// <param name="lower">Forearm bone length, metres.</param>
        /// <param name="elbow">Solved elbow position.</param>
        /// <param name="hand">Solved hand position (the target, clamped to reach).</param>
        /// <param name="overshoot">How far the target lies beyond full extension (negative when
        /// within reach); 0 when the solve is degenerate.</param>
        /// <returns>
        /// False when either bone is shorter than <see cref="BoneEps"/> or shoulder-to-target is
        /// degenerate (Length &lt; <see cref="Vec3.NormEps"/>); then
        /// <paramref name="elbow"/> = <paramref name="hand"/> = <paramref name="shoulder"/>.
        /// </returns>
        public static bool Solve(Vec3 shoulder, Vec3 target, Vec3 pole, Vec3 poleFallback,
                                 double upper, double lower,
                                 out Vec3 elbow, out Vec3 hand, out double overshoot)
        {
            Vec3 toTarget = target - shoulder;
            double len = toTarget.Length;
            if (upper < BoneEps || lower < BoneEps || len < Vec3.NormEps)
            {
                elbow = shoulder;
                hand = shoulder;
                overshoot = 0;
                return false;
            }
            overshoot = len - upper - lower;

            Vec3 dir = toTarget.Normalized();
            double minReach = Math.Abs(upper - lower) + ReachMargin;
            double maxReach = upper + lower - ReachMargin;
            double dist = len < minReach ? minReach : (len > maxReach ? maxReach : len);
            hand = shoulder + dir * dist;

            double cosA = (upper * upper + dist * dist - lower * lower) / (2 * upper * dist);
            cosA = cosA < -1 ? -1 : (cosA > 1 ? 1 : cosA);

            Vec3 poleDir = (pole - shoulder).RejectFrom(dir).Normalized();
            if (poleDir.Equals(Vec3.Zero)) poleDir = poleFallback.RejectFrom(dir).Normalized();
            if (poleDir.Equals(Vec3.Zero)) poleDir = Vec3.Cross(dir, new Vec3(0, 1, 0)).Normalized();
            if (poleDir.Equals(Vec3.Zero)) poleDir = Vec3.Cross(dir, new Vec3(1, 0, 0)).Normalized();

            elbow = shoulder + dir * (upper * cosA) + poleDir * (upper * Math.Sin(Math.Acos(cosA)));
            return true;
        }
    }
}
