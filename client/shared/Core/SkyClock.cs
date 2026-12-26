// What time it is at the servers (docs/SOLAR-SYSTEM.md "The clock"), counted on
// between two tellings by our own. Everybody works out the same sky from it.

using System;

namespace SpaceAdventure.Game
{
    public sealed class SkyClock
    {
        /// <summary>A telling this far off is another time, not another delay on the way.</summary>
        public const double Jump = 1;
        /// <summary>How much of a smaller difference goes away in a second: a planet's edge must not twitch.</summary>
        public const double Ease = .2;

        private double _ahead, _want, _last;
        public bool Told { get; private set; }

        /// <summary>The servers said it is `at` when ours, any that runs evenly, said `now`.</summary>
        public void Tell(double at, double now)
        {
            _want = at - now;
            if (Told && Math.Abs(_want - _ahead) < Jump) return;
            (_ahead, _last, Told) = (_want, now, true);
        }

        /// <summary>Unix seconds; until somebody has told us, `now` as it is.</summary>
        public double At(double now)
        {
            if (!Told) return now;
            _ahead += (_want - _ahead) * (1 - Math.Exp(-Ease * Math.Max(0, now - _last)));
            _last = now;
            return now + _ahead;
        }
    }
}
