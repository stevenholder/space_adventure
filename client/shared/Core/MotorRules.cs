// How a ground vehicle's motor sounds, from how fast it is drawn moving, with no
// engine: the client plays it (client/godot/Game/VehicleSound.cs) and SimDump
// checks it. From the drawn motion and not from the driver's keys, like the
// wheels: nobody sends us somebody else's keys. Sound only.

using System;

namespace SpaceAdventure.Game
{
    /// <summary>A motor's character: how far its pitch runs, and its gears (none for an electric drive).</summary>
    public sealed class MotorKind
    {
        /// <summary>The run loop's pitch at no revs and at full.</summary>
        public readonly double Low, High;
        /// <summary>The shares of the top speed where each gear ends; null for an electric drive.</summary>
        public readonly double[] Gears;
        public MotorKind(double low, double high, double[] gears = null) { Low = low; High = high; Gears = gears; }
        public bool Electric => Gears == null;
    }

    public sealed class MotorVoice
    {
        /// <summary>As fast as a ground vehicle goes on the flat, m/s.</summary>
        public const double Top = 16;
        /// <summary>A gear is left downwards this far under where it was entered.</summary>
        public const double Hysteresis = 0.82;
        /// <summary>Revs where an engine turns in a gear just taken.</summary>
        public const double Bottom = 0.38;

        private readonly MotorKind _kind;
        private double _speed;
        private bool _any;

        public MotorVoice(MotorKind kind) => _kind = kind;

        /// <summary>0 at idle (or standing), 1 as fast as it turns.</summary>
        public double Revs { get; private set; }
        /// <summary>How hard it pulls, 0..1.</summary>
        public double Load { get; private set; }
        public int Gear { get; private set; }

        /// <summary>One frame: metres a second along the nose, seconds.</summary>
        public void Step(double forward, double dt)
        {
            if (!(dt > 0) || !double.IsFinite(forward)) return;
            double v = Math.Min(Math.Abs(forward), Top * 1.25), was = _any ? _speed : v;
            _speed = v;
            _any = true;
            double pull = Math.Clamp((v - was) / dt / 6, 0, 1);
            Load += (Math.Max(pull, 0.35 * v / Top) - Load) * (1 - Math.Exp(-5 * dt));
            double at = v / Top, target = at;
            if (!_kind.Electric)
            {
                double[] g = _kind.Gears;
                while (Gear < g.Length - 1 && at > g[Gear]) Gear++;
                while (Gear > 0 && at < g[Gear - 1] * Hysteresis) Gear--;
                double low = Gear == 0 ? 0 : Bottom;
                double from = Gear == 0 ? 0 : g[Gear - 1] * Hysteresis;
                target = low + (1 - low) * Math.Clamp((at - from) / (g[Gear] - from), 0, 1.1);
                target = Math.Min(1, target + 0.10 * pull);   // it slips a little when it pulls
            }
            target = Math.Min(target, 1.15);
            // An engine lets its revs go quicker than it finds them: that is what a gear change sounds like.
            Revs += (target - Revs) * (1 - Math.Exp(-(_kind.Electric ? 14 : target < Revs ? 16 : 9) * dt));
        }

        /// <summary>The run loop's pitch, 1 as recorded.</summary>
        public double Pitch => _kind.Low + (_kind.High - _kind.Low) * Revs;
        /// <summary>The idle loop's: it hands over before it is far from its own.</summary>
        public double IdlePitch => 1 + 1.1 * Revs;

        /// <summary>The run loop's gain, 0..1. An electric drive that stands is silent.</summary>
        public double Run => (_kind.Electric ? Smooth(Revs / 0.22) : Smooth(Revs / 0.30)) * (0.55 + 0.45 * Load);
        /// <summary>The idle loop's.</summary>
        public double Idle => _kind.Electric ? 0 : 1 - Smooth((Revs - 0.05) / 0.30);
        /// <summary>The tyres'.</summary>
        public double Tyres => Smooth(_speed / Top) * 0.9;

        private static double Smooth(double u) { u = Math.Clamp(u, 0, 1); return u * u * (3 - 2 * u); }

        /// <summary>A gain as decibels, floored where nobody hears it.</summary>
        public static double Db(double gain) => gain <= 0.001 ? -60 : 20 * Math.Log10(gain);
    }
}
