// When a scout's gear and canopy move and where its controls stand (docs/SCOUT.md
// "In the game"), with no engine: the client draws it (client/godot/Game/Scout.cs)
// and SimDump checks it.

using System;

namespace SpaceAdventure.Game
{
    public static class ScoutRules
    {
        /// <summary>It stands: this near to what is under it, and this slow.</summary>
        public const double Standing = 0.6, Still = 0.5;
        /// <summary>Up once it has climbed this far, at this rate; out again below this while it sinks, no faster than ordinary flight.</summary>
        public const double GearUp = 6, GearClimb = 3, GearDown = 28, GearSpeed = 45;

        /// <summary>
        /// Whether the gear should be out. `ground`: metres to what is under it, NaN in
        /// open space. It moves once on the way up and once on the way down: near
        /// the ground, level flight and bobbing up and down change nothing.
        /// </summary>
        public static bool Gear(bool was, double ground, double climb, double speed)
        {
            if (!double.IsFinite(ground)) return false;
            if (ground < 2) return true;
            if (was) return !(ground > GearDown * 1.5 || climb > GearClimb && ground > GearUp || speed > GearSpeed * 1.2);
            return ground < GearDown && climb < -1 && speed < GearSpeed;
        }

        /// <summary>The canopy is open: only on the ground, with the seat empty and somebody beside it who may have it.</summary>
        public static bool Canopy(double ground, double speed, bool taken, bool asked) =>
            asked && !taken && speed < Still && double.IsFinite(ground) && ground < Standing;

        /// <summary>The stick's lean in radians, forward and to the right, and the throttle's place, -1 to 1. The rates are the mouse's, a full one is `RateFull`.</summary>
        public static (double Fore, double Right, double Throttle) Controls(double thrust, double roll, double yaw, double pitch, bool boost)
        {
            const double full = 12 * Math.PI / 180;
            return (Clamp(pitch / RateFull) * full, Clamp(-roll - 0.6 * yaw / RateFull) * full, Clamp(thrust * (boost ? 1 : 0.65)));
        }
        public const double RateFull = 2.0;
        private static double Clamp(double x) => Math.Clamp(x, -1, 1);

        /// <summary>What the flight is at, in a word.</summary>
        public static string Phase(double ground, double climb, double speed, bool cruising, bool charging) =>
            cruising ? "DRIVE" : charging ? "CHARGING"
            : !double.IsFinite(ground) ? speed < 1 ? "HOLDING" : "SPACE"
            : ground < Standing && speed < Still ? "LANDED"
            : climb > 1.5 ? "CLIMB" : climb < -1.5 ? "DESCENT" : speed < 2 ? "HOVER" : "CRUISE";

        /// <summary>The engines' light and noise, 0..1, of a ship we do not fly: what it shows of its speed.</summary>
        public static double PowerSeen(bool piloted, double speed) => !piloted ? 0 : Math.Clamp(0.25 + speed / 60, 0, 1);

        /// <summary>Seconds to the mark at this speed, as m:ss; "" when it is nowhere near arriving.</summary>
        public static string Eta(double range, double speed)
        {
            double s = speed > 2 && double.IsFinite(range) ? range / speed : double.NaN;
            return !(s < 5999) ? "" : $"{(int)s / 60}:{(int)s % 60:00}";
        }
    }
}
