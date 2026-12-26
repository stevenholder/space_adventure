// What wheels stand on besides the terrain: the tops of boxes and treads.
// Mirrored line for line from server/internal/sim/floors.go, which has the why.

using System;

namespace SpaceAdventure.Sim
{
    /// <summary>How a vehicle stood when the tick began.</summary>
    internal struct Wheels
    {
        public const double DriveStep = 0.35, FloorJoint = 0.1, OnTerrain = 0.002;

        private Vec3 _from, _n;
        private bool _grounded, _onBox;

        internal readonly Vec3 Normal => _n;
        internal readonly bool OnBox => _onBox;

        private static readonly double CosMaxSlope = Math.Cos(TerrainField.MaxSlope);
        private static readonly double CosDriveSlope = Math.Cos(DriveRules.DriveSlopeMax);

        public static Wheels Of(Vec3 pos, Vec3 up, Quat q, bool grounded, TerrainField t) => new Wheels
        {
            _from = pos,
            _n = Quat.Rotate(q, new Vec3(0, 1, 0)),
            _grounded = grounded,
            _onBox = grounded && pos.Length > t.SampleRadius(up) + OnTerrain,
        };

        internal static double Above(Vec3 n, Vec3 top, Vec3 p, Vec3 u) => Vec3.Dot(top - p, n) / Vec3.Dot(n, u);

        private double Lift(Vec3 p, Vec3 u) => !_onBox || Vec3.Dot(_n, u) < 0.1 ? 0 : Above(_n, _from, p, u);

        private double Base(Vec3 p, Vec3 u, TerrainField t) => !_grounded || _onBox ? 0 : t.SampleRadius(u) - p.Length;

        internal static bool Carries(in Collider c, Vec3 near, Vec3 u, out Vec3 n, out Vec3 top)
        {
            n = top = Vec3.Zero;
            return !c.Hull && Collide.TopFace(c, near, u, out n, out top) && Vec3.Dot(n, u) >= CosMaxSlope;
        }

        /// <summary>drive.go step 8b. True: something holds the hull up from below.</summary>
        public bool ResolveHull(ref Vec3 pos, ref Vec3 vel, Quat q, Collide.HullSphere[] hull, Collider[] cs, TerrainField t)
        {
            if (hull == null) return false;
            Vec3 up = pos.Normalized();
            double lift = Lift(pos, up);
            Vec3 p = pos + up * lift, v = vel;
            bool lain = false;
            foreach (Collide.HullSphere h in hull)
            {
                Vec3 off = Quat.Rotate(q, h.Off);
                for (int i = 0; i < cs.Length; i++)
                {
                    if (!Collide.Nearest(p + off, h.R, cs[i], up, out Vec3 n, out double depth)) continue;
                    if (DrivesOn(i, cs, p, p + off - n * (h.R - depth), up, t, out double over)) continue;
                    if (!_grounded && over > 0 && over < DriveStep) depth = Math.Min(depth, over);
                    p = p + n * depth;
                    double d = Vec3.Dot(v, n);
                    if (d < 0) v = v - n * d;
                    lain = lain || Vec3.Dot(n, up) >= CosMaxSlope;
                }
            }
            pos = p - up * lift;
            vel = v;
            return lain;
        }

        private bool DrivesOn(int c, Collider[] cs, Vec3 p, Vec3 at, Vec3 up, TerrainField t, out double over)
        {
            over = double.PositiveInfinity;
            if (!Carries(cs[c], at, up, out Vec3 n, out Vec3 top)) return false;
            double base_ = Base(p, up, t), step = _grounded ? DriveStep : 0;
            over = Over(n, top, p, up, base_);
            double high = Above(n, top, at, up) - step;
            if (high <= Above(_n, p + up * base_, at, up) || over <= step && Abreast(cs[c], n, p, up)) return true;
            for (int i = 0; i < cs.Length; i++)
            {
                if (!_grounded || i == c) continue;
                if (Carries(cs[i], at, up, out Vec3 rn, out Vec3 rtop) && Above(rn, rtop, at, up) >= high &&
                    Over(rn, rtop, p, up, base_) <= step && Abreast(cs[i], rn, p, up)) return true;
            }
            return false;
        }

        private double Over(Vec3 n, Vec3 top, Vec3 p, Vec3 up, double base_) =>
            Math.Min(Above(n, top, _from, up), Above(n, top, p, up) - base_);

        private static bool Abreast(in Collider c, Vec3 n, Vec3 p, Vec3 up)
        {
            Vec3 across = Vec3.Cross(up, n);
            if (across.Length < 1e-3) return true;
            across = across.Normalized();
            Vec3 l = Quat.Rotate(new Quat(-c.Rot.X, -c.Rot.Y, -c.Rot.Z, c.Rot.W), across);
            double wide = Math.Abs(l.X) * c.Half.X + Math.Abs(l.Y) * c.Half.Y + Math.Abs(l.Z) * c.Half.Z;
            return Math.Abs(Vec3.Dot(p - c.Center, across)) <= wide;
        }

        private bool Reaches(double was, double is_)
        {
            double down = _grounded ? DriveStep : Rules.GroundSnap;
            return Math.Min(was, is_) <= DriveStep && Math.Max(was, is_) >= -down;
        }

        public bool ReachesGround(Vec3 pos, Vec3 u, double r, TerrainField t)
        {
            if (!_onBox) return false;
            double was = t.SampleRadius(_from.Normalized()) - _from.Length;
            return Reaches(was, r - pos.Length - Lift(pos, u));
        }

        /// <summary>How far from the planet's centre the highest top is under a ship that came from from to pos (floors.go shipFloor).</summary>
        public static bool ShipFloor(Vec3 from, Vec3 pos, Collider[] cs, out double r)
        {
            Vec3 up = pos.Normalized();
            r = 0;
            bool ok = false;
            for (int i = 0; i < cs.Length; i++)
            {
                if (!Carries(cs[i], pos, up, out Vec3 n, out Vec3 top) || Above(n, top, from, up) > Rules.GroundSnap) continue;
                Vec3 at = pos + up * Above(n, top, pos, up);
                if (at.Length <= r || !Collide.OverTop(cs[i], at, FloorJoint)) continue;
                r = at.Length; ok = true;
            }
            return ok;
        }

        public bool FloorUnder(Vec3 pos, Vec3 u, double r, Collider[] cs, out Vec3 on, out Vec3 n)
        {
            on = pos; n = u;
            bool ok = false;
            double lift = Lift(pos, u), base_ = _grounded && !_onBox ? r - pos.Length : lift;
            Vec3 p = pos + u * lift;
            double best = double.NegativeInfinity;
            for (int i = 0; i < cs.Length; i++)
            {
                if (!Carries(cs[i], p, u, out Vec3 fn, out Vec3 top)) continue;
                double dy = Above(fn, top, pos, u);
                if (dy <= best || !Reaches(Above(fn, top, _from, u), dy - base_)) continue;
                Vec3 at = pos + u * dy;
                if (!Collide.OverTop(cs[i], at, FloorJoint)) continue;
                best = dy; on = at; n = fn; ok = true;
            }
            return ok;
        }

        /// <summary>drive.go driveAllowed: on a box or tread the slope is the floor's.</summary>
        public bool DriveAllowed(TerrainField t, Vec3 up, Vec3 h, double throttle)
        {
            Vec3 n = _n;
            if (_onBox)
            {
                if (Vec3.Dot(n, up) >= CosDriveSlope) return true;
            }
            else
            {
                if (t.Slope(up) <= DriveRules.DriveSlopeMax) return true;
                n = t.SurfaceNormal(up);
            }
            Vec3 g = up * -1.0;
            Vec3 downhill = (g - n * Vec3.Dot(g, n)).Normalized();
            Vec3 dir = h;
            if (throttle < 0) dir = h * -1.0;
            return Vec3.Dot(dir, downhill) > 0;
        }
    }

    /// <summary>What a vehicle is drawn on (Core/VehicleStance.cs); the simulation asks Wheels.</summary>
    public static class Floors
    {
        /// <summary>
        /// How far over p, along u, the highest floor is that is no further than
        /// reach from it, up or down. box: it is a box's or a tread's top. False: none.
        /// </summary>
        public static bool Near(Vec3 p, Vec3 u, double reach, TerrainField t, System.Collections.Generic.List<Collider> cs, out double high, out bool box)
        {
            high = t.SampleRadius(u) - p.Length;
            box = false;
            bool any = Math.Abs(high) <= reach;
            foreach (Collider c in cs)
            {
                if (!Wheels.Carries(c, p, u, out Vec3 n, out Vec3 top)) continue;
                double dy = Wheels.Above(n, top, p, u);
                if (Math.Abs(dy) > reach || any && dy <= high || !Collide.OverTop(c, p + u * dy, Wheels.FloorJoint)) continue;
                high = dy; box = any = true;
            }
            return any;
        }
    }
}
