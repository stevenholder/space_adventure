// What a vehicle's dashboard says, from numbers, with no engine: the client
// draws it (client/godot/Game/Cockpit.cs) and SimDump checks it.

using System;

namespace SpaceAdventure.Game
{
    public static class DashRules
    {
        /// <summary>The steering wheel turns this much for each degree of the front wheels: full lock is 45 degrees, which hands that never let go can follow.</summary>
        public const double WheelRatio = 1.8;
        /// <summary>Slower than this it stands, m/s.</summary>
        public const double Still = 0.3;

        /// <summary>Compass heading, 0..359, from the bearing at which north is seen (Bearing.Cardinals: radians, right positive). Facing east, north is seen 90 degrees to the left. -1 when there is none.</summary>
        public static int Heading(double northBearing)
        {
            if (!double.IsFinite(northBearing)) return -1;
            int d = (int)Math.Round(-northBearing * 180 / Math.PI) % 360;
            return d < 0 ? d + 360 : d;
        }

        /// <summary>D, N or R, from the speed along the nose.</summary>
        public static char Gear(double forward) => forward > Still ? 'D' : forward < -Still ? 'R' : 'N';

        /// <summary>An angle brought into -pi..pi.</summary>
        public static double Wrap(double radians) => Math.IEEERemainder(radians, 2 * Math.PI);

        /// <summary>The compass's marker text, "Name   123 m", as a name and a distance ("" when it has none).</summary>
        public static (string Name, string Distance) Split(string marker)
        {
            marker ??= "";
            int at = marker.LastIndexOf("   ", StringComparison.Ordinal);
            return at < 0 ? (marker.Trim(), "") : (marker.Substring(0, at).Trim(), marker.Substring(at).Trim());
        }

        /// <summary>The nose above (+) or below the horizon, whole degrees.</summary>
        public static int Grade(double noseDotUp) => (int)Math.Round(Math.Asin(Math.Clamp(noseDotUp, -1, 1)) * 180 / Math.PI);
    }
}
