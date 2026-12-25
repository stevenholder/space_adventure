// A vehicle's drawn wheels (client/shared/Core/WheelMotion.cs), with no engine.

using System;
using SpaceAdventure.Game;

internal static partial class Program
{
    private static void WheelChecks()
    {
        const double dt = 1 / 60.0, L = 2.2;
        WheelMotion Run(double speed, double yawRate, int frames = 120, double step = dt)
        {
            var w = new WheelMotion();
            for (int i = 0; i < frames; i++) w.Step(speed * step, yawRate * step, L, step);
            return w;
        }
        Check("wheels: straight ahead they roll the metres driven and point ahead", Math.Abs(Run(10, 0).Travel - 20) < 1e-9 && Run(10, 0).Steer == 0);
        Check("wheels: in reverse they roll back", Math.Abs(Run(-5, 0).Travel + 10) < 1e-9);
        Check("wheels: at 16 m/s and 1.2 rad/s they stand at the bicycle's angle", Math.Abs(Run(16, 1.2).Steer - Math.Atan(L * 1.2 / 16)) < 1e-6);
        Check("wheels: the other turn is the other way", Math.Abs(Run(16, -1.2).Steer + Run(16, 1.2).Steer) < 1e-12);
        Check("wheels: backing up, the same yaw is the opposite lock", Math.Abs(Run(-8, 1.2).Steer + Run(8, 1.2).Steer) < 1e-12);
        Check("wheels: turning on the spot is full lock, and never more", Math.Abs(Run(0, 1.2).Steer - WheelMotion.MaxSteer) < 1e-6 && Run(0.5, 9).Steer <= WheelMotion.MaxSteer);
        Check("wheels: parked, a trembling pose moves nothing", Run(0, 0.01).Steer == 0);
        Check("wheels: 30 and 120 frames a second come to the same", Math.Abs(Run(8, 1.2, 15, 1 / 30.0).Steer - Run(8, 1.2, 60, 1 / 120.0).Steer) < 1e-9);
        var j = Run(10, 0);
        double at = j.Travel;
        j.Step(500, 2, L, dt); j.Step(double.NaN, 0, L, dt); j.Step(1, 1, L, 0);
        Check("wheels: put somewhere else, a bad pose or no time: nothing turns", j.Travel == at && j.Steer == 0);
        for (int i = 0; i < 120; i++) j.Step(10 * dt, 0, L, dt);
        var back = Run(8, 1.2);
        for (int i = 0; i < 120; i++) back.Step(8 * dt, 0, L, dt);
        Check("wheels: out of the turn they come straight again", Math.Abs(back.Steer) < 1e-6);
    }
}
