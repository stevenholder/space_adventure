// How a ground vehicle's motor sounds (client/shared/Core/MotorRules.cs), with no engine.

using System;
using SpaceAdventure.Game;

internal static partial class Program
{
    private static void MotorChecks()
    {
        const double dt = 1 / 60.0;
        var drive = new MotorKind(0.35, 1.75);
        var engine = new MotorKind(0.48, 1.30, new[] { 0.26, 0.48, 0.74, 1.05 });
        MotorVoice Run(MotorKind kind, double speed, double seconds = 3, double step = dt)
        {
            var m = new MotorVoice(kind);
            for (double t = 0; t < seconds; t += step) m.Step(speed, step);
            return m;
        }
        Check("motor: an electric drive that stands is silent, an engine idles", Run(drive, 0).Run == 0 && Run(drive, 0).Idle == 0 && Run(engine, 0).Idle == 1 && Run(engine, 0).Run == 0);
        bool rises = true;
        for (double v = 1; v <= MotorVoice.Top; v++) rises &= Run(drive, v).Pitch > Run(drive, v - 1).Pitch;
        Check("motor: an electric drive's pitch rises all the way", rises && Math.Abs(Run(drive, MotorVoice.Top).Pitch - 1.75) < 0.01);
        Check("motor: backwards sounds like forwards", Math.Abs(Run(engine, -7).Pitch - Run(engine, 7).Pitch) < 1e-12);

        var pull = new MotorVoice(engine);
        int shifts = 0, gear = 0;
        double before = 0, was0 = 0, drop = 0;
        for (double v = 0; v < MotorVoice.Top; v += 5 * dt)
        {
            pull.Step(v, dt);
            if (pull.Gear > gear) { shifts++; before = was0; }
            gear = pull.Gear;
            was0 = pull.Revs;
            drop = Math.Max(drop, before - was0);
        }
        Check("motor: pulling away it goes up through its four gears, and the revs fall at a change", shifts == 3 && drop > 0.2);
        int hunts = 0;
        for (int i = 0; i < 600; i++) { pull.Step(0.74 * MotorVoice.Top + 0.5 * Math.Sin(i * 0.2), dt); if (pull.Gear != gear) { hunts++; gear = pull.Gear; } }
        Check("motor: at the edge of a gear it does not hunt", hunts <= 1);
        for (int i = 0; i < 300; i++) pull.Step(0, dt);
        Check("motor: stopped, it is in first and idles", pull.Gear == 0 && pull.Revs < 0.01 && pull.Idle > 0.99);

        bool sane = true;
        foreach (MotorKind kind in new[] { drive, engine })
            for (double v = -30; v <= 30; v += 0.5)
            {
                MotorVoice m = Run(kind, v, 0.5);
                sane &= m.Pitch > 0.2 && m.Pitch < 2.2 && m.Run is >= 0 and <= 1 && m.Idle is >= 0 and <= 1 && m.Tyres is >= 0 and <= 1;
            }
        Check("motor: no speed gives a pitch or a gain out of range", sane);
        var bad = Run(engine, 8);
        double was = bad.Pitch;
        bad.Step(double.NaN, dt); bad.Step(3, 0);
        Check("motor: a bad speed or no time changes nothing", bad.Pitch == was);
        Check("motor: 30 and 120 frames a second come to the same", Math.Abs(Run(engine, 9, 4, 1 / 30.0).Pitch - Run(engine, 9, 4, 1 / 120.0).Pitch) < 0.01);
    }
}
