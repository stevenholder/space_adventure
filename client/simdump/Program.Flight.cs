// A shuttle's instruments (client/shared/Core/FlightDeckRules.cs), with no engine.

using System;
using SpaceAdventure.Game;
using SpaceAdventure.Sim;

internal static partial class Program
{
    private static void FlightChecks()
    {
        bool Near(double a, double b, double by = 1e-6) => Math.Abs(a - b) < by;
        Vec3 up = new(0, 1, 0), north = new(0, 0, 1), east = new(1, 0, 0);
        var stops = new[] { new Vec3(0, 1500, 0), new Vec3(0, 1502, 300) };
        FlightReading At(Vec3 pos, Vec3 vel, Vec3 nose, Vec3 top, int to = 1) => FlightDeckRules.Read(pos, vel, nose, top, 1499, stops, to);

        FlightReading r = At(new(0, 1620, 0), new(0, 3, 4), north, up);
        Check("flight: speed, climb, altitude over the port and over the ground",
            Near(r.Speed, 5) && Near(r.Climb, 3) && Near(r.Altitude, 120) && Near(r.Ground, 120) && DashRules.Heading(r.North) == 0 && Near(r.Pitch, 0) && Near(r.Bank, 0));
        Check("flight: the pad ahead is ahead and below", Near(r.Aim, 0) && r.AimUp < -.3 && Near(r.Range, Math.Sqrt(118 * 118 + 300 * 300)));
        r = At(new(0, 1620, 0), default, east, up);
        Check("flight: heading east, a pad to the north is where north is, a quarter turn to the right on this ball", DashRules.Heading(r.North) == 90 && Near(r.Aim, Math.PI / 2));
        // Facing north on this ball east is to the left (Bearing.cs), so a lean to the right is to -X.
        double lean = .2;
        r = At(new(0, 1620, 0), default, north, new Vec3(-Math.Sin(lean), Math.Cos(lean), 0));
        Check("flight: leaning to the right is a bank to the right", Near(r.Bank, lean));
        r = At(new(0, 1620, 0), default, new Vec3(0, Math.Sin(.1), Math.Cos(.1)), new Vec3(0, Math.Cos(.1), -Math.Sin(.1)));
        Check("flight: nose up is a positive pitch, without a bank", Near(r.Pitch, .1) && Near(r.Bank, 0));
        Vec3 deck = stops[1] + stops[1].Normalized() * 5;
        Check("flight: over a deck on the water the deck is the ground", Near(At(deck, default, north, up).Ground, 5, 1e-3));
        Check("flight: nothing is under it in space", double.IsNaN(FlightDeckRules.Read(new(0, 5350, 0), default, north, up, double.NaN, null, 0).Ground));

        FerryNote Note(string line, string state, int end, int left) => FerryNote.Parse($"{{\"line\":\"{line}\",\"state\":\"{state}\",\"tick\":{(1000 + left) * Rules.TickHz},\"leg\":120,\"end\":{end},\"name\":\"Breakwater\",\"stops\":[[0,1500,0],[0,1502,300]]}}");
        Check("flight: a line at home points at its base, and on the way at where it lands",
            FlightDeckRules.Next(Note("compact", "boarding", 0, 30), 1000, false) == 1 && FlightDeckRules.Next(Note("compact", "away", 1, 30), 1000, false) == 1
            && FlightDeckRules.Next(Note("compact", "away", 0, 30), 1000, false) == 0);
        Check("flight: the station's line, on either side of the border",
            FlightDeckRules.Next(Note("station", "boarding", 0, 30), 1000, false) == 1 && FlightDeckRules.Next(Note("station", "away", 0, 150), 1000, false) == 1
            && FlightDeckRules.Next(Note("station", "away", 0, 20), 1000, false) == 0 && FlightDeckRules.Next(Note("station", "away", 0, 20), 1000, true) == 1);
        Check("flight: its phases", FlightDeckRules.Phase(Note("compact", "boarding", 0, 30), 1000, 0) == "BOARDING" && FlightDeckRules.Phase(Note("compact", "boarding", 0, 2), 1000, 0) == "DEPARTING"
            && FlightDeckRules.Phase(Note("compact", "away", 1, 50), 1000, 5) == "CLIMB" && FlightDeckRules.Phase(Note("compact", "away", 1, 30), 1000, 0) == "CRUISE"
            && FlightDeckRules.Phase(Note("compact", "away", 1, 5), 1000, -5) == "LANDING");
        Check("flight: the yoke stops where the model does", Near(FlightDeckRules.Yoke(9, -99).Turn, FlightDeckRules.YokeTurn) && Near(FlightDeckRules.Yoke(9, -99).Pull, -FlightDeckRules.YokePush));
        Check("flight: far is in thousands", FlightDeckRules.Metres(123.4) == "123" && FlightDeckRules.Metres(12345) == "12.3k" && FlightDeckRules.Metres(double.NaN) == "---");
        Check("flight: a hand under the field is 0 and not -0", FlightDeckRules.Metres(-0.04) == "0" && FlightDeckRules.Metres(-3.6) == "-4");
        ScoutChecks();
    }

    // The scout (client/shared/Core/ScoutRules.cs, docs/SCOUT.md).
    private static void ScoutChecks()
    {
        // Climb at 8 m/s to 120 m, cruise fast and low over a hill 20 m below, and set down: up once, down once.
        bool gear = true;
        int moves = 0;
        double upAt = 0, downAt = 0;
        void Fly(double from, double to, double climb, double speed)
        {
            int steps = Math.Max(60, (int)Math.Abs((to - from) / climb * 60));
            for (int i = 0; i <= steps; i++)
            {
                double ground = from + (to - from) * i / steps;
                bool now = ScoutRules.Gear(gear, ground, climb, speed);
                if (now == gear) continue;
                gear = now;
                moves++;
                if (now) downAt = ground; else upAt = ground;
            }
        }
        Fly(0, 120, 8, 12);
        Fly(120, 20, -6, 70);
        Fly(20, 90, 5, 70);
        Fly(90, 0, -4, 12);
        Fly(0, 0, 0.01, 0);
        Check("scout: the gear goes up once and comes down once", gear && moves == 2 && upAt > 5 && upAt < 10 && downAt > 20 && downAt < 30, $"{moves} moves, up at {upAt:F1} m, down at {downAt:F1} m");
        bool shaky = true;
        int shakes = 0;
        for (int i = 0; i < 600; i++) { bool n = ScoutRules.Gear(shaky, 27 + 3 * Math.Sin(i * .1), 1.8 * Math.Cos(i * .1), 6); if (n != shaky) shakes++; shaky = n; }
        Check("scout: hovering up and down does not flap the gear", shakes <= 2, $"{shakes} moves");
        Check("scout: in open space the gear is in", !ScoutRules.Gear(true, double.NaN, 0, 0));
        Check("scout: the canopy opens on the ground, for an empty seat, and never in the air",
            ScoutRules.Canopy(0, 0, false, true) && !ScoutRules.Canopy(0, 0, true, true) && !ScoutRules.Canopy(0, 0, false, false)
            && !ScoutRules.Canopy(3, 0, false, true) && !ScoutRules.Canopy(0, 4, false, true) && !ScoutRules.Canopy(double.NaN, 0, false, true));
        var c = ScoutRules.Controls(1, -1, 9, 9, false);
        Check("scout: the controls stop where the model does", c.Fore <= 12.01 * Math.PI / 180 && Math.Abs(c.Right) <= 12.01 * Math.PI / 180 && c.Throttle > .6 && c.Throttle < .7 && ScoutRules.Controls(1, 0, 0, 0, true).Throttle == 1);
        Check("scout: its phases", ScoutRules.Phase(0, 0, 0, false, false) == "LANDED" && ScoutRules.Phase(40, 6, 20, false, false) == "CLIMB" && ScoutRules.Phase(40, -6, 20, false, false) == "DESCENT"
            && ScoutRules.Phase(40, 0, 1, false, false) == "HOVER" && ScoutRules.Phase(double.NaN, 0, 60, false, false) == "SPACE" && ScoutRules.Phase(double.NaN, 0, 3000, true, false) == "DRIVE");
        Check("scout: the time to the mark", ScoutRules.Eta(600, 5) == "2:00" && ScoutRules.Eta(600, 0) == "" && ScoutRules.Eta(double.NaN, 5) == "" && ScoutRules.Eta(1e9, 5) == "");
    }
}
