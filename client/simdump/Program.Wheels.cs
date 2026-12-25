// A vehicle's drawn wheels (client/shared/Core/WheelMotion.cs), with no engine.

using System;
using SpaceAdventure.Game;
using SpaceAdventure.Sim;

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

    // A truck's axles on a ramp and a deck: Core/VehicleStance.cs.
    private static void StanceChecks()
    {
        const double R = 5000, Deg = Math.PI / 180, F = 2.5;
        var flat = TerrainField.FromWire(new ushort[6 * TerrainField.FaceGrid * TerrainField.FaceGrid], R, R);
        double pitch = 12 * Deg;
        // The ramp's foot is at z 0; its top meets the deck's at z 20.
        var up = new Quat(-Math.Sin(pitch / 2), 0, 0, Math.Cos(pitch / 2));
        Vec3 n = Quat.Rotate(up, new Vec3(0, 1, 0)), along = Quat.Rotate(up, new Vec3(0, 0, 1));
        double high = 20 * Math.Tan(pitch);
        var solid = new[]
        {
            new[]
            {
                new Collider { Center = new Vec3(0, R, 0) + along * 10 - n * 0.2, Half = new Vec3(4, 0.2, 10 / Math.Cos(pitch) * 1.05), Rot = up },
                new Collider { Center = new Vec3(0, R + high - 0.2, 40), Half = new Vec3(4, 0.2, 20), Rot = Quat.Identity },
            },
            Array.Empty<Collider>(),
        };
        (double lean, double lift) At(double z, bool ramp, double y, int frames = 300)
        {
            var s = new VehicleStance();
            Vec3 pos = new Vec3(0, R + y, z);
            Quat q = ramp ? up : Quat.Identity;
            (Vec3 p, Quat r) = (pos, q);
            for (int i = 0; i < frames; i++) (p, r) = s.Stand(pos, q, F, -F, flat, solid, 1 / 60.0);
            Vec3 nose = Quat.Rotate(r, new Vec3(0, 0, 1));
            return (Math.Asin(nose.Y) / Deg, p.Length - pos.Length);
        }
        Check("stance: on the terrain alone, not a hair", At(-100, false, 0) is var a && a.lean == 0 && a.lift == 0);
        Check("stance: on the ramp it leans as the ramp does", At(10, true, 10 * Math.Tan(pitch)) is var b && Math.Abs(b.lean - 12) < 0.2 && Math.Abs(b.lift) < 0.02, $"{At(10, true, 10 * Math.Tan(pitch))}");
        Check("stance: on the deck it is level", At(30, false, high) is var c && Math.Abs(c.lean) < 0.05 && Math.Abs(c.lift) < 0.02);
        // The middle just before the foot, and just after: the same picture.
        var before = At(-0.05, false, 0); var after = At(0.05, true, 0.05 * Math.Tan(pitch));
        Check("stance: at the foot the front wheels are on the ramp, half as steep", before.lean > 5 && before.lean < 7.5, $"{before.lean:F2} deg, {before.lift:F2} m");
        Check("stance: and nothing jumps as the middle gets there", Math.Abs(before.lean - after.lean) < 0.6 && Math.Abs(before.lift - after.lift) < 0.05, $"{before} {after}");
        before = At(19.95, true, 19.95 * Math.Tan(pitch)); after = At(20.05, false, high);
        Check("stance: nor at the top", Math.Abs(before.lean - after.lean) < 0.6 && Math.Abs(before.lift - after.lift) < 0.05 && before.lean > 5 && before.lean < 7.5, $"{before} {after}");
        Check("stance: it gets there in steps", At(-0.05, false, 0, 1) is var d && d.lean > 0.5 && d.lean < 3);
    }
}
