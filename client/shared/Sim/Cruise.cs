// The cruise drive's zones and numbers, mirrored from
// server/internal/sim/cruise.go (GDD "Cruise drive"). The rule itself is a
// part of Flight.Apply.

using System;

namespace SpaceAdventure.Sim
{
    public static class CruiseRules
    {
        public const double Vmax = 2000.0;
        public const int Charge = 80; // ticks
        public const double Ease = 8.0;
        public const double Up = 2.0;
        public const double Turn = 0.25;
        public const double Drop = 0.5;
        public const double Clear = 1250.0;
        public const double Station = 1000.0;
        public const double Edge = 400000.0;

        /// <summary>Where a ship out of cruise counts as still slowing down (cruise.go).</summary>
        public const double Fast = FlightRules.VmaxBoost + 1;
    }

    /// <summary>A ball no ship cruises in.</summary>
    public readonly struct CruiseZone
    {
        public readonly Vec3 At;
        public readonly double R;
        public CruiseZone(Vec3 at, double r) { At = at; R = r; }

        /// <summary>How far a ship at pos, nose along fwd, may go before it has to be slow (cruise.go cruiseRoom).</summary>
        public static double Room(CruiseZone[] zones, Vec3 pos, Vec3 fwd)
        {
            if (zones == null || zones.Length == 0) return -1;
            double d = double.PositiveInfinity;
            foreach (CruiseZone z in zones) d = Math.Min(d, (pos - z.At).Length - z.R);
            if (Vec3.Dot(pos, fwd) > 0) d = Math.Min(d, CruiseRules.Edge - pos.Length);
            return d;
        }
    }
}
