// The cruise drive's sounds, synthesized: a rise that lasts as long as the
// charge, the leap, the hum on the way, and the drop at the end.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public sealed partial class Sfx
    {
        private readonly Dictionary<string, AudioStreamWav> _cruise = CruiseSounds();

        private static Dictionary<string, AudioStreamWav> CruiseSounds()
        {
            var rng = new Random(11);
            return new Dictionary<string, AudioStreamWav>
            {
                ["cruise_charge"] = CruiseRise(rng, CruiseRules.Charge * Rules.DT + 0.4), ["cruise_leap"] = CruiseFall(rng, 1.4, 70, 46, 0.55),
                ["cruise_hum"] = CruiseLoop(rng, 4), ["cruise_drop"] = CruiseFall(rng, 1.8, 190, 42, 0.3),
            };
        }

        /// <summary>Aboard, flat; with a range, from the ship that charges. The player, to stop it early.</summary>
        public Node CruiseCharge(Node on, float range = 0) => On(on, _cruise["cruise_charge"], range > 0 ? 0f : -19f, range);
        public void CruiseLeap(Node on = null, float range = 0) => On(on ?? _root, _cruise["cruise_leap"], range > 0 ? 4f : -13f, range);
        public void CruiseDrop() => On(_root, _cruise["cruise_drop"], -17f, 0);
        public Node CruiseHum(Node on)
        {
            var p = (AudioStreamPlayer)On(on, _cruise["cruise_hum"], -60f, 0);
            p.CreateTween().TweenProperty(p, "volume_db", -25f, 1.2).SetTrans(Tween.TransitionType.Expo).SetEase(Tween.EaseType.Out);
            return p;
        }

        private Node On(Node on, AudioStreamWav wav, float db, float range)
        {
            Node p = range > 0
                ? new AudioStreamPlayer3D { Stream = wav, VolumeDb = db, Bus = Effects, MaxDistance = range, UnitSize = 12 }
                : new AudioStreamPlayer { Stream = wav, VolumeDb = db, Bus = Effects };
            on.AddChild(p);
            p.Connect("finished", Callable.From(p.QueueFree));
            p.Call("play");
            return p;
        }

        /// <summary>A chord that climbs an octave and three quarters, its beat quickening, with air rushing in.</summary>
        private static AudioStreamWav CruiseRise(Random rng, double len)
        {
            var x = new float[(int)(Rate * len)];
            double ph = 0, beat = 0, lp = 0;
            for (int i = 0; i < x.Length; i++)
            {
                double u = Math.Min(1, i / (Rate * (len - 0.4))), f = 52 * Math.Pow(2, 1.75 * u * u);
                ph += 2 * Math.PI * f / Rate;
                beat += 2 * Math.PI * (3 + 13 * u * u) / Rate;
                double a = Math.Exp(-2 * Math.PI * (200 + 2600 * u * u) / Rate);
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);
                double tone = Math.Sin(ph) + .55 * Math.Sin(2 * ph + .4) + .33 * Math.Sin(3.01 * ph) + .2 * u * Math.Sin(5.02 * ph);
                double end = Math.Min(1, (x.Length - i) / (Rate * 0.4)); // under the leap
                x[i] = (float)((tone * (.78 + .22 * Math.Sin(beat)) * .5 + lp * 1.6 * u) * (.12 + .88 * u * u) * end * Math.Min(1, i / (Rate * .05)));
            }
            return Wav(x);
        }

        /// <summary>A tone that falls away under a gust: the leap is low, the drop starts higher.</summary>
        private static AudioStreamWav CruiseFall(Random rng, double len, double from, double to, double noise)
        {
            var x = new float[(int)(Rate * len)];
            double ph = 0, lp = 0;
            for (int i = 0; i < x.Length; i++)
            {
                double u = (double)i / x.Length, t = (double)i / Rate;
                ph += 2 * Math.PI * (to + (from - to) * Math.Exp(-4 * u)) / Rate;
                double a = Math.Exp(-2 * Math.PI * (150 + 2400 * Math.Exp(-5 * u)) / Rate);
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);
                double env = Math.Min(1, t / .03) * Math.Pow(1 - u, 1.6);
                x[i] = (float)(((1 - noise) * (Math.Sin(ph) + .4 * Math.Sin(2 * ph)) + noise * lp * 4) * env);
            }
            return Wav(x);
        }

        /// <summary>A low fifth that beats slowly over a rush of air. Every partial fits the length, and the noise is laid over its own end: no seam.</summary>
        private static AudioStreamWav CruiseLoop(Random rng, int seconds)
        {
            int n = Rate * seconds, lap = Rate / 2;
            var air = new double[n + lap];
            double lp = 0, a = Math.Exp(-2 * Math.PI * 520 / Rate);
            for (int i = -Rate / 4; i < air.Length; i++)
            {
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);
                if (i >= 0) air[i] = lp;
            }
            var x = new float[n];
            for (int i = 0; i < n; i++)
            {
                double t = 2 * Math.PI * i / Rate, k = Math.Min(1, (double)i / lap);
                double rush = air[i] * Math.Sqrt(k) + (i < lap ? air[n + i] * Math.Sqrt(1 - k) : 0);
                double tone = Math.Sin(58 * t) + .8 * Math.Sin(58.25 * t) + .45 * Math.Sin(87 * t) + .22 * Math.Sin(116.5 * t);
                x[i] = (float)(tone * .3 + rush * 2.2);
            }
            AudioStreamWav wav = Wav(x);
            wav.LoopMode = AudioStreamWav.LoopModeEnum.Forward;
            wav.LoopEnd = n;
            return wav;
        }
    }
}
