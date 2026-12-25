// A vehicle's alarm, synthesized: two notes to and fro, harsh enough to be heard
// over a fight and to be nobody's idea of music.

using System;
using Godot;

namespace SpaceAdventure.Game
{
    public sealed partial class Sfx
    {
        private readonly AudioStreamWav _siren = SirenLoop();

        public Node Siren(Node on, float range) => On(on, _siren, 6f, range);

        /// <summary>0.9 s, a whole number of every partial's periods in each half: no seam and no click at the change.</summary>
        private static AudioStreamWav SirenLoop()
        {
            int half = (int)(Rate * 0.45);
            var x = new float[2 * half];
            for (int i = 0; i < x.Length; i++)
            {
                double cycles = i < half ? 360 : 270, u = (double)(i % half) / half; // 800 Hz, 600 Hz
                double ph = 2 * Math.PI * cycles * u, tone = 0;
                for (int k = 1; k <= 9; k += 2) tone += Math.Sin(k * ph) / k; // a horn's odd partials
                x[i] = (float)(tone * Math.Min(1, 60 * Math.Min(u, 1 - u)));
            }
            AudioStreamWav wav = Wav(x);
            wav.LoopMode = AudioStreamWav.LoopModeEnum.Forward;
            wav.LoopEnd = x.Length;
            return wav;
        }
    }
}
