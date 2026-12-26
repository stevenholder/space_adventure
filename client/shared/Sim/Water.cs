// Water (docs/FRONTIER.md "Water"): only a place with a world file has any. The
// same rules in the same order as server/internal/sim/water.go and
// server/internal/terrain/water.go; t69 compares the two.

using System;

namespace SpaceAdventure.Sim
{
    public static class Water
    {
        /// <summary>Metres over the feet: more than this and a body swims.</summary>
        public const double SwimDepth = 1.0;
        public const double SwimSpeed = 2.0, SwimAccel = 8.0, SwimDrag = 3.0;
        /// <summary>The highest edge over the water a swimmer gets out onto.</summary>
        public const double SwimClimb = 0.5;
        /// <summary>Of the speed, for each metre of depth.</summary>
        public const double WadeSlow = 0.5;
        /// <summary>No slide and no roll in more.</summary>
        public const double DashDepth = 0.5;
        /// <summary>The eyes over the water.</summary>
        public const double Eye = 0.2;
        /// <summary>How deep what floats is in the water: a body's feet, a vehicle's wheels or gear.</summary>
        public const double BodyDraught = 1.5, WheelDraught = 1.0;
        public const double AfloatVmax = 2.0;
        private const double ShoreStep = 4.0;
        private const int ShoreSteps = 30;

        /// <summary>What is left of the speed with the feet this deep.</summary>
        public static double Wading(double under) => 1 - WadeSlow * Math.Min(under, SwimDepth);

        /// <summary>The velocity of a swimmer: the stroke, and its weight, which the water takes up at the floating depth.</summary>
        internal static void Swim(ref State s, Vec3 target, Vec3 up, double dt)
        {
            double vr = Vec3.Dot(s.Vel, up);
            Vec3 vt = s.Vel - up * vr;
            vt = target.Length > 0 ? Step.Approach(vt, target, SwimAccel * dt) : vt * Math.Exp(-SwimDrag * dt);
            s.Vel = vt + up * Math.Max(vr - Rules.Gravity * dt, -Rules.TerminalSpeed);
        }

        /// <summary>How high over at the ground is there, if one can stand on it.</summary>
        internal static double BankAhead(Vec3 at, TerrainField t)
        {
            Vec3 d = at.Normalized();
            double h = t.SampleRadius(d) - at.Length;
            return h >= Move.ClimbMin && t.Walkable(d) ? h : 0;
        }

        /// <summary>Whether the water carries a ground vehicle here: t is ForWheels.</summary>
        public static bool Afloat(TerrainField t, Vec3 pos) =>
            t.Under(pos) >= WheelDraught - 1e-3 && t.WaterDepth(pos) > WheelDraught;

        /// <summary>Whether wheels that are in the water at to have left the shallows, or a ramp into the water, for more than they go through.</summary>
        internal static bool EntersDeep(TerrainField t, Vec3 from, Vec3 to, bool ramp) =>
            t.Under(to) > 0 && t.WaterDepth(to) > WheelDraught && (ramp || t.WaterDepth(from) <= WheelDraught);

        private static int ShoreAhead(TerrainField t, Vec3 pos, Vec3 dir)
        {
            for (int i = 1; i <= ShoreSteps; i++)
                if (t.WaterDepth(pos + dir * (ShoreStep * i)) <= WheelDraught) return i;
            return ShoreSteps + 1;
        }

        /// <summary>Whether what floats at pos may go the way of its throttle: to the nearer shore of the two along h.</summary>
        internal static bool Allows(TerrainField t, Vec3 pos, Vec3 h, double throttle)
        {
            if (throttle < 0) h = h * -1;
            return ShoreAhead(t, pos, h) <= ShoreAhead(t, pos, h * -1);
        }
    }

    public sealed partial class TerrainField
    {
        // The ground with its water, for who floats this deep; _bodies and _wheels
        // are the two there are of this one.
        private double _draught;
        private TerrainField _bodies, _wheels;

        /// <summary>The same ground with the water as part of it, for who floats at that draught. A place without water is its own.</summary>
        public TerrainField ForBodies() => _bodies ?? this;
        public TerrainField ForWheels() => _wheels ?? this;

        private void Fill()
        {
            _bodies = new TerrainField(Radii, Datum) { Fine = Fine, _draught = Water.BodyDraught };
            _wheels = new TerrainField(Radii, Datum) { Fine = Fine, _draught = Water.WheelDraught };
        }

        /// <summary>How deep the water is at d, 0 on dry land and over a deck.</summary>
        public double WaterDepth(Vec3 d)
        {
            if (Deck != null || Fine == null) return 0;
            double w = Fine.WaterAt(d);
            return w == 0 ? 0 : Math.Max(0, w - Fine.Sample(d));
        }

        /// <summary>How far p, which is nowhere below the ground, is under water: 0 over it, so also on a bridge.</summary>
        public double Under(Vec3 p)
        {
            if (Deck != null || Fine == null) return 0;
            double w = Fine.WaterAt(p);
            return w == 0 ? 0 : Math.Max(0, w - p.Length);
        }
    }
}
