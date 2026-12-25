// A vehicle's dashboard (client/shared/Core/DashRules.cs), with no engine.

using System;
using SpaceAdventure.Game;
using SpaceAdventure.Sim;

internal static partial class Program
{
    private static void DashChecks()
    {
        int Facing(Vec3 f) => DashRules.Heading(Bearing.Cardinals(new Vec3(0, 1500, 0), f).north);
        Check("dash: north, east, south and west read 0, 90, 180 and 270",
            Facing(new Vec3(0, 0, 1)) == 0 && Facing(new Vec3(1, 0, 0)) == 90 && Facing(new Vec3(0, 0, -1)) == 180 && Facing(new Vec3(-1, 0, 0)) == 270);
        Check("dash: just short of north is 0 and not 360", DashRules.Heading(-0.001) == 0 && DashRules.Heading(double.NaN) == -1);
        Check("dash: drive, stand, reverse", DashRules.Gear(5) == 'D' && DashRules.Gear(0.1) == 'N' && DashRules.Gear(-5) == 'R');
        Check("dash: a marker is a name and a distance", DashRules.Split("Old scrapyard   420 m") == ("Old scrapyard", "420 m") && DashRules.Split("Bag") == ("Bag", "") && DashRules.Split(null) == ("", ""));
        Check("dash: a climb is positive", DashRules.Grade(0.5) == 30 && DashRules.Grade(-0.5) == -30 && DashRules.Grade(1.1) == 90);
        Check("dash: full lock is a turn the hands can follow", Math.Abs(WheelMotion.MaxSteer * DashRules.WheelRatio * 180 / Math.PI - 45) < 1e-9);
    }
}
