// Phase 4 — stepRover, mirrored from server/internal/sim/drive.go
// line-for-line (GDD "Phase 4 — ground drive model", steps 1–10). C30 diffs
// this against the Go sim at ≤ 1e-6 over ≥ 1000 ticks, so any change lands
// in both files or the gate goes red.
//
// No UnityEngine, project math types only (CONVENTIONS.md): normalize/lerp
// differ between engines, and this file exists to agree with Go, not Unity.

using System;

namespace SpaceAdventure.Sim
{
    /// <summary>GDD "Ground drive model" rule table.</summary>
    public static class DriveRules
    {
        public const double AccelDrive = 8.0;
        public const double VmaxDrive = 16.0;
        public const double SteerRate = 1.2;
        public const double Grip = 6.0;
        public const double DampDrive = 0.8;
        public const double HoldSpeed = 0.1;
        public const double DriveSlopeMax = 40.0 * Math.PI / 180.0;
    }

    /// <summary>How one vehicle drives (drive.go numbers): what its row in vehicles.json leaves out is the rule table's.</summary>
    public sealed class DriveNumbers
    {
        public double Vmax = DriveRules.VmaxDrive;
        /// <summary>Half of it backwards.</summary>
        public double Accel = DriveRules.AccelDrive;
        /// <summary>Against the way it goes; 0 for as Accel.</summary>
        public double Brake;
        public double Steer = DriveRules.SteerRate;

        internal static readonly DriveNumbers Common = new DriveNumbers();
    }

    /// <summary>The rover's mirrored state: the wire triplet plus carried grounded.</summary>
    public struct RoverState
    {
        public Vec3 Pos;
        public Vec3 Vel;
        public Quat Quat;
        public bool Grounded;
    }

    public static class Drive
    {
        /// <summary>One fixed-dt rover tick — the exact step order of drive.go.</summary>
        /// <summary>An efficacy multiplier: 0 (unset) is the 1.0 identity.</summary>
        public static double EffMult(double m) => m <= 0 ? 1 : m;

        public static void Apply(ref RoverState s, double throttle, double steer,
                                 TerrainField t, double dt, double effMult = 0, Collider[] colliders = null,
                                 Collide.HullSphere[] hull = null, DriveNumbers row = null)
        {
            DriveNumbers d = row ?? DriveNumbers.Common;
            t = t.ForWheels(); // with the water that carries it
            throttle = Sanitise(throttle);
            steer = Sanitise(steer);

            Vec3 pos = s.Pos, vel = s.Vel;

            // 1–2: local up, heading from the quat's forward projected to the
            // tangent plane. Fallback per the GDD: rotate(quat, +Y) projected.
            Vec3 up = pos.Normalized();
            Vec3 h = Tangential(Quat.Rotate(s.Quat, new Vec3(0, 0, 1)), up);
            if (h.Length < Rules.EpsDegen)
                h = Tangential(Quat.Rotate(s.Quat, new Vec3(0, 1, 0)), up);
            h = h.Normalized();
            Wheels w = Wheels.Of(pos, up, s.Quat, s.Grounded, t);
            bool wasGrounded = s.Grounded, wet = t.Under(pos) > 0, floats = wet && Water.Afloat(t, pos);

            // 3: steer, grounded only. Positive steer = toward local +X =
            // negative rotation about up (right-hand rule).
            if (s.Grounded && steer != 0)
                h = RotateAboutAxis(h, up, -steer * d.Steer * dt);

            // 4: throttle, grounded only, and under the slope cutoff OR
            // pointed downhill (drive.go step 4): past drive_slope_max uphill
            // throttle is refused, downhill still works, so a rover parked on
            // a scarp can always drive off it. Reverse at half accel.
            // In water no slope refuses, and what floats goes only to the nearer
            // shore (Water.cs).
            if (floats && throttle != 0 && !Water.Allows(t, pos, h, throttle)) throttle = 0;
            if (s.Grounded && throttle != 0 && (wet || w.DriveAllowed(t, up, h, throttle)))
            {
                double a = (throttle < 0 ? d.Accel * 0.5 : d.Accel) * EffMult(effMult);
                if (d.Brake > 0 && throttle * Vec3.Dot(vel, h) < 0) a = d.Brake * EffMult(effMult);
                vel += h * (throttle * a * dt);
            }

            // 5: gravity, always, along local −up.
            vel -= up * (Rules.Gravity * dt);

            // 6: grip and coast, tangent-frame split, grounded only.
            if (s.Grounded)
            {
                double vr0 = Vec3.Dot(vel, up);
                Vec3 vt0 = vel - up * vr0;
                double vf = Vec3.Dot(vt0, h);
                Vec3 vlat = vt0 - h * vf;
                vlat *= Math.Exp(-DriveRules.Grip * dt);
                if (throttle == 0)
                {
                    vf *= Math.Exp(-DriveRules.DampDrive * dt);
                    // Static friction, mirroring drive.go: parked is parked.
                    if (vf * vf + Vec3.Dot(vlat, vlat) < DriveRules.HoldSpeed * DriveRules.HoldSpeed)
                    {
                        vf = 0;
                        vlat = Vec3.Zero;
                    }
                }
                vel = up * vr0 + h * vf + vlat;
            }

            // 7: clamp tangential speed.
            double vr = Vec3.Dot(vel, up);
            Vec3 vt = vel - up * vr;
            double l = vt.Length, most = floats ? Math.Min(d.Vmax, Water.AfloatVmax) : d.Vmax;
            if (l > most)
                vel = vt * (most / l) + up * vr;

            // 8: integrate.
            pos += vel * dt;

            // 8b: the hull out of anything solid but the floors it drives on, by
            // the tick's starting pose (drive.go 8b).
            bool solid = colliders != null && colliders.Length > 0;
            bool lain = solid && w.ResolveHull(ref pos, ref vel, s.Quat, hull, colliders, t);

            // 9: terrain following — the origin point, like a body's foot — or
            // the floor under it that is higher.
            Vec3 u = pos.Normalized();
            double r = t.SampleRadius(u);
            Vec3 n = u, on = pos, floor = u;
            bool onBox = false;
            s.Grounded = pos.Length <= r + Rules.GroundSnap;
            if (solid)
            {
                s.Grounded = s.Grounded || w.ReachesGround(pos, u, r, t);
                onBox = w.FloorUnder(pos, u, r, colliders, out on, out floor);
            }
            if (onBox && on.Length > r)
            {
                pos = on; n = floor; s.Grounded = true;
                h = h - u * (Vec3.Dot(h, n) / Vec3.Dot(n, u)); // straight up onto it (drive.go)
            }
            else if (s.Grounded || onBox)
            {
                pos = u * r; n = t.SurfaceNormal(u); s.Grounded = true;
                if (wet) h = h - u * (Vec3.Dot(h, n) / Vec3.Dot(n, u)); // as on a box (drive.go)
            }
            // 9a: water too deep for its wheels stops it at its edge (drive.go 9a).
            if (!floats && !onBox && Water.EntersDeep(t, s.Pos, pos, wet && w.OnBox))
            {
                pos = s.Pos; vel = Vec3.Zero; s.Grounded = wasGrounded;
                u = pos.Normalized();
                n = wasGrounded ? w.Normal : u;
                if (wasGrounded) h = h - u * (Vec3.Dot(h, n) / Vec3.Dot(n, u));
            }
            double rad = Vec3.Dot(vel, u);
            if (s.Grounded && rad < 0) vel -= u * rad;
            // 9b: it lies on something with its middle over nothing (drive.go 9b).
            if (lain && !s.Grounded && throttle != 0)
                vel += h * (throttle * d.Accel * 0.5 * EffMult(effMult) * dt);

            // 10: orientation from the ground normal (radial up when airborne).
            Vec3 h2 = Tangential(h, n);
            if (h2.Length < Rules.EpsDegen)
                h2 = Tangential(Quat.Rotate(s.Quat, new Vec3(0, 1, 0)), n);
            h2 = h2.Normalized();

            s.Pos = pos;
            s.Vel = vel;
            s.Quat = Quat.FromBasis(Vec3.Cross(n, h2), n, h2);
        }

        // Rodrigues, the exact expression of drive.go's rotateAboutAxis — not
        // a quaternion — so the two sims agree to C30's bar.
        private static Vec3 RotateAboutAxis(Vec3 v, Vec3 k, double ang)
        {
            double c = Math.Cos(ang), s = Math.Sin(ang);
            return v * c + Vec3.Cross(k, v) * s + k * (Vec3.Dot(k, v) * (1 - c));
        }

        private static Vec3 Tangential(Vec3 v, Vec3 up) => v - up * Vec3.Dot(v, up);

        private static double Sanitise(double x)
        {
            if (double.IsNaN(x) || double.IsInfinity(x)) return 0;
            if (x < -1) return -1;
            if (x > 1) return 1;
            return x;
        }
    }
}
