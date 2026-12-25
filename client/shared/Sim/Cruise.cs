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

        /// <summary>
        /// How long the way straight to a point takes in cruise from the speed v
        /// on, to stop metres from it: the rule run forward. NaN: over a quarter of an hour.
        /// </summary>
        public static double Seconds(CruiseZone[] zones, Vec3 from, Vec3 to, double stop, double v)
        {
            const double dt = 0.2;
            Vec3 way = to - from, dir = way.Normalized();
            double left = way.Length - stop, t = 0, charge = 0;
            bool on = v > CruiseRules.Fast;
            for (; left > 0; t += dt)
            {
                if (t > 900) return double.NaN;
                double room = Room(zones, from, dir), allowed = Math.Min(CruiseRules.Vmax, FlightRules.VmaxBoost + room / CruiseRules.Ease);
                if (room <= 0) { on = false; charge = 0; }
                else if (!on) on = (charge += dt / Rules.DT) >= CruiseRules.Charge;
                v = !on ? Math.Min(FlightRules.VmaxBoost, v + FlightRules.Accel * dt) : v > allowed ? Math.Max(allowed, v * Math.Exp(-dt / CruiseRules.Drop)) : v + (allowed - v) * (1 - Math.Exp(-dt / CruiseRules.Up));
                from += dir * (v * dt);
                left -= v * dt;
            }
            return t;
        }
    }
}
