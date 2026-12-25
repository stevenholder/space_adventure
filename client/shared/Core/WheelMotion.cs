// How a vehicle's wheels stand, from how its body moved: they roll the metres
// it went and the front pair points where the turn goes. Taken from the drawn
// motion and not from the driver's keys, so a vehicle somebody else drives,
// whose keys nobody sends us, looks the same as our own. Drawing only.

using System;

namespace SpaceAdventure.Game
{
    public sealed class WheelMotion
    {
        /// <summary>The most the front wheels turn; past this a tyre goes into its arch.</summary>
        public const double MaxSteer = 25 * Math.PI / 180;
        /// <summary>How fast the front wheels follow, 1/s.</summary>
        public const double Follow = 12;
        /// <summary>Faster than anything drives, m/s: it was put there, not driven.</summary>
        public const double Jump = 60;
        /// <summary>Slower than this it stands, m/s and rad/s.</summary>
        public const double Still = 0.05;

        /// <summary>Metres rolled, backwards negative. A wheel has turned Travel / its radius.</summary>
        public double Travel { get; private set; }
        /// <summary>The front wheels' angle to the body, radians, same sense as the body's own yaw.</summary>
        public double Steer { get; private set; }
        /// <summary>Metres a second along the nose, eased, backwards negative.</summary>
        public double Speed { get; private set; }

        /// <summary>One frame: metres along the nose, radians of yaw, metres between the axles, seconds.</summary>
        public void Step(double forward, double yaw, double wheelbase, double dt)
        {
            if (!(dt > 0) || !double.IsFinite(forward) || !double.IsFinite(yaw) || Math.Abs(forward) > Jump * dt) return;
            Travel += forward;
            Speed += (forward / dt - Speed) * (1 - Math.Exp(-Follow * dt));
            double target = 0;
            if (Math.Abs(yaw) > Still * dt)
            {
                // The bicycle: tan(steer) = wheelbase · yaw rate / speed. In reverse the
                // wheels point the other way for the same yaw. A rover turns on the
                // spot too; there it is full lock.
                target = Math.Atan2(wheelbase * Math.Abs(yaw), Math.Abs(forward)) * Math.Sign(yaw);
                if (forward < -Still * dt) target = -target;
                target = Math.Clamp(target, -MaxSteer, MaxSteer);
            }
            Steer += (target - Steer) * (1 - Math.Exp(-Follow * dt));
        }
    }
}
