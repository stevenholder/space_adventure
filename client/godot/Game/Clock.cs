// Wall-clock seconds since the process started, as a double, read from one
// place. Unity's Time.time was a float that every subsystem read directly;
// here the frame loop sets Dt once per frame and everyone reads Now.

using Godot;

namespace SpaceAdventure.Game
{
    public static class Clock
    {
        /// <summary>Seconds since startup. Monotonic.</summary>
        public static double Now => _stepped > 0 ? _at : Time.GetTicksUsec() / 1_000_000.0;

        // Rig only (-uiThirdStrip, -uiSwap): from here on a frame is this long, however slow the machine draws it.
        private static double _stepped, _at;
        internal static void StepFrames(double seconds) => (_at, _stepped, Engine.TimeScale) = (Now, seconds, seconds > 0 ? Engine.TimeScale : 1); // 0: as it was
        internal static void NextFrame()
        {
            if (_stepped <= 0) return;
            _at += Dt;
            Engine.TimeScale = _stepped * Engine.TimeScale / System.Math.Max(Dt, 1e-4);   // this frame's length is the best guess at the next one's
        }

        /// <summary>This frame's delta, set by Boot._Process before anything reads it.</summary>
        public static double Dt { get; internal set; }
    }
}
