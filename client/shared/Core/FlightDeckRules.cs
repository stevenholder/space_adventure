// What a shuttle's instruments say (docs/SHUTTLE.md "Instruments"), from where it
// is and how it lies, with no engine: the client draws it
// (client/godot/Game/FlightDeck.cs) and SimDump checks it.

using System;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>One reading of the instruments. Metres, seconds, radians; right, up and clockwise are positive.</summary>
    public struct FlightReading
    {
        /// <summary>Over the ground and in all, and how fast it climbs, m/s.</summary>
        public double Speed, Climb;
        /// <summary>Above the port's field, and above what is under it (NaN with nothing under it).</summary>
        public double Altitude, Ground;
        /// <summary>The bearing north is seen at, as Bearing.Cardinals has it.</summary>
        public double North;
        public double Pitch, Bank;
        /// <summary>The next landing: from the nose to the right and above the horizon, and how far.</summary>
        public double Aim, AimUp, Range;
        /// <summary>How fast the nose turns to the right, rad/s.</summary>
        public double Turn;
    }

    public static class FlightDeckRules
    {
        /// <summary>Nearer to a pad than this, across, its height is what is under us: some are decks over water.</summary>
        public const double PadReach = 14;
        /// <summary>The yoke's stops (the model leaves room for 35 degrees and 6 cm), and what brings it there.</summary>
        public const double YokeTurn = 28 * Math.PI / 180, YokePush = 0.045, FullTurn = 0.12, FullClimb = 8;

        /// <summary>`nose` and `top` are the hull's axes; `ground` the radius of the ground under it, NaN for none; `stops` the two pads; `to` the one it goes to.</summary>
        public static FlightReading Read(Vec3 pos, Vec3 vel, Vec3 nose, Vec3 top, double ground, Vec3[] stops, int to)
        {
            Vec3 up = pos.Normalized();
            var r = new FlightReading
            {
                Speed = vel.Length, Climb = Vec3.Dot(vel, up), Ground = double.NaN, Altitude = double.NaN, Range = double.NaN, Aim = double.NaN,
                North = Bearing.Cardinals(pos, nose).north,
                Pitch = Math.Asin(Math.Clamp(Vec3.Dot(nose, up), -1, 1)),
            };
            // How far the hull's top leans to the right of upright, seen from behind.
            Vec3 right = Vec3.Cross(nose, up);
            if (right.Length > 1e-6) r.Bank = Math.Atan2(Vec3.Dot(top, right.Normalized()), Vec3.Dot(top, Vec3.Cross(right.Normalized(), nose)));
            if (double.IsFinite(ground)) r.Ground = pos.Length - ground;
            if (stops is not { Length: 2 } || stops[0].Length < 1) return r;
            r.Altitude = pos.Length - stops[0].Length;
            foreach (Vec3 pad in stops)
                if ((pos - pad).RejectFrom(up).Length < PadReach && Math.Abs(pos.Length - pad.Length) < 200) r.Ground = pos.Length - pad.Length;
            Toward(ref r, pos, nose, stops[to]);
            return r;
        }

        /// <summary>The needle, the box and the distance: to this place.</summary>
        public static void Toward(ref FlightReading r, Vec3 pos, Vec3 nose, Vec3 mark)
        {
            Vec3 way = mark - pos;
            r.Range = way.Length;
            r.Aim = Bearing.To(pos, nose, mark);
            r.AimUp = r.Range < 1 ? 0 : Math.Asin(Math.Clamp(Vec3.Dot(way, pos.Normalized()) / r.Range, -1, 1));
        }

        /// <summary>The pad the instruments point at, 0 the port and 1 the far end: standing, the other one; in the air, the one it lands at.</summary>
        public static int Next(FerryNote note, double now, bool space)
        {
            int here = note.Line == FerryNote.Station ? space ? 1 : 0 : note.End;
            if (note.State != FerryNote.Away) return 1 - here;
            return note.Left(now) > note.Leg && note.Line == FerryNote.Station ? 1 - here : here;
        }

        /// <summary>What the flight is at, in a word.</summary>
        public static string Phase(FerryNote note, double now, double climb) => note.State switch
        {
            FerryNote.Boarding => note.Open(now) ? "BOARDING" : "DEPARTING",
            FerryNote.Away when note.Lands(now) < 10 => "LANDING",
            FerryNote.Away when note.Lands(now) < 25 => "APPROACH",
            FerryNote.Away => climb > 1.5 ? "CLIMB" : climb < -1.5 ? "DESCENT" : "CRUISE",
            _ => "STANDBY",
        };

        /// <summary>Seconds until the ship leaves or lands.</summary>
        public static double Clock(FerryNote note, double now) => note.State == FerryNote.Away ? note.Lands(now) : note.Left(now);

        /// <summary>Where the crew hold the yoke: turned with the turn, pulled (+) to climb.</summary>
        public static (double Turn, double Pull) Yoke(double turn, double climb) =>
            (Math.Clamp(turn / FullTurn, -1, 1) * YokeTurn, Math.Clamp(climb / FullClimb, -1, 1) * YokePush);

        // + 0.0: a craft 4 cm low stands at 0 and not at -0.
        public static string Metres(double m) => !double.IsFinite(m) ? "---" : Math.Abs(m) < 9999.5 ? (Math.Round(m) + 0.0).ToString("0") : (m / 1000).ToString("0.0", System.Globalization.CultureInfo.InvariantCulture) + "k";
    }
}
