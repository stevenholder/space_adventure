// Sound: the synthesized half, made into AudioStreamWavs at startup and
// played flat (our own) or placed in
// the world (everyone else's). Shots differ by weapon family, so a DMR crack
// and an SMG rattle read apart before you see who fired.
//
// Placed sounds are muffled when something solid stands between them and the
// ear: a structure or rock (the sim colliders) or the ground itself (a hill,
// the planet's curve). Distance already dulls them -- AudioStreamPlayer3D's
// attenuation filter is on by default.
//
// Recorded sounds live in art/sfx and play by name (SfxBank.cs). Where the
// bank has a sound the synthesized one below only stands in for a missing file.

using System;
using System.Collections.Generic;
using Godot;
using Collider = SpaceAdventure.Sim.Collider;
using TerrainField = SpaceAdventure.Sim.TerrainField;
using Vec3 = SpaceAdventure.Sim.Vec3;

namespace SpaceAdventure.Game
{
    public sealed partial class Sfx
    {
        internal const int Rate = 22050;
        private readonly Node _root;
        private readonly Dictionary<string, AudioStreamWav> _shot = new Dictionary<string, AudioStreamWav>();
        private readonly AudioStreamWav[] _steps = new AudioStreamWav[4];
        private readonly AudioStreamWav[] _wades = new AudioStreamWav[3], _strokes = new AudioStreamWav[2];
        private int _wet;
        private readonly AudioStreamWav _splash, _impact, _magOut, _magIn, _rack, _dry, _swing, _swingHeavy, _boom, _headshot;

        public Sfx(Node root, string artRoot = null)
        {
            _root = root;
            BuildBuses();
            if (artRoot != null) LoadBank(artRoot);
            var rng = new Random(7);
            // weapon family -> (crack pitch Hz, length s, body thump Hz, noise share)
            _shot["rifle"] = Shot(rng, 900, 0.22, 110, 0.65);
            _shot["smg"] = Shot(rng, 1300, 0.12, 150, 0.7);
            _shot["dmr"] = Shot(rng, 600, 0.45, 70, 0.6);
            _shot["pistol"] = Shot(rng, 1100, 0.16, 130, 0.65);
            for (int i = 0; i < _steps.Length; i++) _steps[i] = Step(rng, 0.85 + 0.1 * i);
            _impact = Impact(rng);
            _magOut = Click(rng, 1800, 0.05, 2);
            _magIn = Click(rng, 1200, 0.07, 2);
            _rack = Click(rng, 2400, 0.09, 3);
            _dry = Click(rng, 3000, 0.03, 1);
            _swing = Whoosh(rng, 0.28, 1400);
            _swingHeavy = Whoosh(rng, 0.45, 800);
            _boom = Shot(rng, 300, 1.1, 45, 0.7);   // a shot's recipe, long and low: a burst
            _headshot = Ding(rng);
            _splash = Wash(rng, 0.9, 1900, 0.16, 26);
            for (int i = 0; i < _wades.Length; i++) _wades[i] = Wash(rng, 0.32, 900 + 150 * i, 0.07, 5);
            for (int i = 0; i < _strokes.Length; i++) _strokes[i] = Wash(rng, 0.7, 700 + 120 * i, 0.17, 9);
        }

        /// <summary>Every sound by name (self-test, -dumpSfx).</summary>
        public (string name, AudioStreamWav wav)[] All()
        {
            var all = new List<(string, AudioStreamWav)>();
            foreach (var kv in _shot) all.Add(("shot_" + kv.Key, kv.Value));
            for (int i = 0; i < _steps.Length; i++) all.Add(($"step_{i}", _steps[i]));
            all.Add(("impact", _impact)); all.Add(("mag_out", _magOut)); all.Add(("mag_in", _magIn));
            all.Add(("rack", _rack)); all.Add(("dry", _dry));
            all.Add(("swing", _swing)); all.Add(("swing_heavy", _swingHeavy)); all.Add(("boom", _boom)); all.Add(("headshot", _headshot));
            all.Add(("splash", _splash));
            for (int i = 0; i < _wades.Length; i++) all.Add(($"wade_{i}", _wades[i]));
            for (int i = 0; i < _strokes.Length; i++) all.Add(($"stroke_{i}", _strokes[i]));
            foreach (var kv in _cruise) all.Add((kv.Key, kv.Value));
            all.Add(("siren", _siren));
            return all.ToArray();
        }

        /// <summary>The family a weapon item sounds like.</summary>
        public static string Family(string item) =>
            // Skins ("weapon.smg.frost") sound like the gun they reskin.
            item.StartsWith("weapon.smg") ? "smg" : item.StartsWith("weapon.dmr") ? "dmr"
            : item.StartsWith("weapon.sidearm") ? "pistol" : "rifle";

        /// <summary>
        /// Phase 32: a shot as loud as its folded sound_radius over the bare
        /// gun's (`loudness` 1 = unchanged; a suppressor's 0.25 is 12 dB
        /// quieter and carries a quarter as far, a compensator's 1.3 louder).
        /// </summary>
        public void OwnShot(string item, double loudness = 1)
        {
            string family = Family(item);
            if (Has("shot." + family)) Play("shot." + family, LoudnessDb(loudness));
            else Play2D(_shot[family], -4f + LoudnessDb(loudness));
        }
        public void ShotAt(Vector3 at, string item, double loudness = 1)
        {
            string family = Family(item);
            float range = 120f * (float)Math.Clamp(loudness <= 0 ? 1 : loudness, 0.1, 2.0);
            if (_bank.TryGetValue("shot." + family, out Sound s))
            {
                AudioStreamWav wav = Pick(s, out float pitch);
                PlayAt(at, wav, s.Db + 6f + LoudnessDb(loudness), range, pitch);
            }
            else PlayAt(at, _shot[family], 2f + LoudnessDb(loudness), range);
        }
        public static float LoudnessDb(double loudness) => loudness <= 0 ? 0f : (float)(20 * Math.Log10(Math.Clamp(loudness, 0.05, 4.0)));
        public void ImpactAt(Vector3 at) => PlayAt(at, _impact, -2f, 40f);
        // Steps are background: -18/-10 dB was the loudest thing in the
        // 2026-10-01 playtest, -30/-24 still "a little loud" on 10-02. Others' carry 12 m, not 18, so a camp of
        // patrolling NPCs is not a drum line.
        public void StepAt(Vector3 at, int n)
        {
            const float range = 12; // m; a city's other steps are not even begun
            if (Ear != null && Ear().DistanceTo(at) > range) return;
            PlayAt(at, _steps[n & 3], -27f, range);
        }
        public void OwnStep(int n) => Play2D(_steps[n & 3], -33f);
        /// <summary>Into deep water, `hard` 0 (walked in) to 1 (fell in).</summary>
        public void Splash(float hard) => Play2D(_splash, Mathf.Lerp(-22f, -8f, hard), Mathf.Lerp(1.15f, 0.9f, hard));
        public void SplashAt(Vector3 at) => PlayAt(at, _splash, -8f, 40f);
        public void Wade() => Play2D(_wades[_wet++ % _wades.Length], -27f);
        public void Stroke() => Play2D(_strokes[_wet++ % _strokes.Length], -23f);
        public void WadeAt(Vector3 at, bool swims)
        {
            const float range = 20;
            if (Ear != null && Ear().DistanceTo(at) > range) return;
            PlayAt(at, swims ? _strokes[_wet++ % _strokes.Length] : _wades[_wet++ % _wades.Length], -19f, range);
        }
        public void DryFire() => Own("gun.dry", _dry, -8f);
        public void LampSwitch() => Play2D(_dry, -14f, 1.5f);
        /// <summary>Phase 28: your shot was a headshot. Bright and short, never confused with the impact's smack.</summary>
        public void Headshot() => Play2D(_headshot, -9f);
        public void Swing(bool heavy) => Play2D(heavy ? _swingHeavy : _swing, -6f);
        public void SwingAt(Vector3 at, bool heavy) => PlayAt(at, heavy ? _swingHeavy : _swing, -2f, 25f);
        /// <summary>A thrown charge bursting; a bigger blast carries further.</summary>
        public void ExplosionAt(Vector3 at, float radius) => PlayAt(at, _boom, 6f, 60f + radius * 20f);

        /// <summary>Mag out, mag in, rack -- timed to the reload.</summary>
        public void Reload(double seconds, bool pistol = false)
        {
            Later(seconds * (pistol ? .32 : .22), () => Own("gun.mag_out", _magOut, -8f));
            Later(seconds * (pistol ? .75 : .60), () => Own("gun.mag_in", _magIn, -6f));
            Later(seconds * 0.85, () => Own("gun.rack", _rack, -6f));
        }

        private void Later(double s, Action a)
        {
            if (!_root.IsInsideTree()) return;
            _root.GetTree().CreateTimer(s).Timeout += a;
        }

        private void Own(string name, AudioStreamWav standIn, float db)
        {
            if (Has(name)) Play(name);
            else Play2D(standIn, db);
        }

        private void Play2D(AudioStreamWav s, float db, float pitch = 1f, string bus = Effects)
        {
            var p = new AudioStreamPlayer { Stream = s, VolumeDb = db, PitchScale = pitch, Bus = BusOf(bus) };
            Voice(p);
            _root.AddChild(p);
            p.Finished += p.QueueFree;
            p.Play();
        }

        /// <summary>Where the listener is and what the world is made of; null = never muffle.</summary>
        public Func<Vector3> Ear;
        public Collider[] Colliders;
        public TerrainField Terrain;

        /// <summary>How much quieter, and how dull, a sound behind cover is.</summary>
        internal const float MuffleDb = -9f, MuffleHz = 700f;

        /// <summary>Metres at which a placed sound is as loud as its level says.</summary>
        private const float Unit = 4f;

        internal AudioStreamPlayer3D PlayAt(Vector3 at, AudioStreamWav s, float db, float range, float pitch = 1f, string bus = Effects, Node3D parent = null)
        {
            var p = new AudioStreamPlayer3D { Stream = s, VolumeDb = db, MaxDistance = range, UnitSize = Unit, PitchScale = pitch, Bus = BusOf(bus) };
            if (parent == null && Ear != null && Occluded(Ear(), at, Colliders, Terrain))
            {
                p.VolumeDb += MuffleDb;
                p.AttenuationFilterCutoffHz = MuffleHz;
            }
            Voice(p);
            (parent ?? _root).AddChild(p);
            p.GlobalPosition = at;
            p.Finished += p.QueueFree;
            p.Play();
            return p;
        }

        /// <summary>
        /// Is the straight line from the ear to a sound blocked? Both ends are
        /// lifted 1 m off the ground (a footstep is AT the ground) and the
        /// last half metre at each end is ignored, so the body making the
        /// sound, or the one hearing it, never hides it from itself.
        /// </summary>
        public static bool Occluded(Vector3 ear, Vector3 at, Collider[] colliders, TerrainField terrain)
        {
            Vector3 from = ear, to = at + Frame.Up(at);
            Vector3 d = to - from;
            float len = d.Length();
            if (len < 1.5f) return false;
            Vector3 dir = d / len;
            if (ViewModel.Blocked(from + dir * 0.5f, dir, len - 1f, colliders, null) < len - 1f) return true;
            if (terrain == null) return false;
            // ponytail: a sample every ~2 m catches hills and the horizon; a
            // ridge thinner than that can leak, which nobody will hear.
            int n = Math.Max(2, (int)(len / 2f));
            for (int i = 1; i < n; i++)
            {
                Vec3 q = Frame.Where(from + d * ((float)i / n));
                if (terrain.SampleRadius(q.Normalized()) > q.Length) return true;
            }
            return false;
        }

        // ---- synthesis ---------------------------------------------------------

        /// <summary>A crack (bright decaying noise) over a thump (falling sine).</summary>
        private static AudioStreamWav Shot(Random rng, double crack, double len, double thump, double noise)
        {
            int n = (int)(Rate * len);
            var x = new float[n];
            double lp = 0, ph = 0, a = Math.Exp(-2 * Math.PI * crack / Rate);
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / Rate;
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);      // one-pole low-pass noise
                double env = Math.Exp(-t / (len * 0.18));
                ph += 2 * Math.PI * thump * (1.0 + 2.0 * Math.Exp(-t * 40)) / Rate;
                x[i] = (float)(noise * lp * 3.0 * env + (1 - noise) * Math.Sin(ph) * Math.Exp(-t / (len * 0.35)));
            }
            return Wav(x);
        }

        /// <summary>
        /// A boot on dust: mostly a low, soft thump (a falling sine around
        /// 80 Hz) with a little dull grit on top. The first step sound was
        /// pure low-passed noise at 500 Hz -- a hiss, and the playtest's
        /// most-hated sound twice over.
        /// </summary>
        private static AudioStreamWav Step(Random rng, double pitch)
        {
            int n = (int)(Rate * 0.14);
            var x = new float[n];
            double lp = 0, lp2 = 0, a = Math.Exp(-2 * Math.PI * 700 * pitch / Rate), ph = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / Rate;
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);
                lp2 = a * lp2 + (1 - a) * lp;                              // two poles: grit, not hiss
                ph += 2 * Math.PI * 80 * pitch * (1.0 + 0.6 * Math.Exp(-t * 60)) / Rate;
                double attack = Math.Min(1.0, t / 0.006);
                double thump = Math.Sin(ph) * Math.Exp(-t / 0.035);
                double grit = lp2 * 6.0 * Math.Exp(-t / 0.018);
                x[i] = (float)(attack * (0.8 * thump + 0.35 * grit));
            }
            return Wav(x);
        }

        /// <summary>
        /// A blade through air: band-passed noise whose pitch rises then
        /// falls with a swell -- fast for a sword, lower and longer for a
        /// two-hander.
        /// </summary>
        private static AudioStreamWav Whoosh(Random rng, double len, double hz)
        {
            int n = (int)(Rate * len);
            var x = new float[n];
            double lp = 0, hp = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / Rate, u = t / len;
                double f = hz * (0.6 + 0.8 * Math.Sin(Math.PI * u));
                double a = Math.Exp(-2 * Math.PI * f / Rate);
                double w = rng.NextDouble() * 2 - 1;
                lp = a * lp + (1 - a) * w;
                hp = 0.97 * hp + (lp - hp) * 0.03;                     // take the rumble out
                double env = Math.Pow(Math.Sin(Math.PI * u), 2);
                x[i] = (float)((lp - hp) * 4.0 * env);
            }
            return Wav(x);
        }

        /// <summary>A round striking a body or rock: a dull smack.</summary>
        private static AudioStreamWav Impact(Random rng)
        {
            int n = (int)(Rate * 0.15);
            var x = new float[n];
            double lp = 0, a = Math.Exp(-2 * Math.PI * 1500 / Rate), ph = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / Rate;
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);
                ph += 2 * Math.PI * 220 / Rate;
                x[i] = (float)((lp * 2.5 + 0.5 * Math.Sin(ph)) * Math.Exp(-t / 0.03));
            }
            return Wav(x);
        }

        /// <summary>
        /// The headshot cue: a tick, then two inharmonic bell partials (2.6 and
        /// 3.9 kHz, a struck-plate ratio) dying in ~90 ms -- high and pitched
        /// where every gunshot and impact is low and noisy.
        /// </summary>
        private static AudioStreamWav Ding(Random rng)
        {
            int n = (int)(Rate * 0.16);
            var x = new float[n];
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / Rate;
                double tick = (rng.NextDouble() * 2 - 1) * Math.Exp(-t / 0.002) * 0.5;
                double bell = Math.Sin(2 * Math.PI * 2600 * t) * Math.Exp(-t / 0.035)
                    + 0.55 * Math.Sin(2 * Math.PI * 3900 * t) * Math.Exp(-t / 0.022);
                double attack = Math.Min(1, t / 0.0015);   // no click at sample 0
                x[i] = (float)((tick + bell) * attack);
            }
            return Wav(x);
        }

        /// <summary>Water moved aside: noise that swells over `swell` s and gets duller as it dies, and `bubbles` closing in it, each a short rising note.</summary>
        private static AudioStreamWav Wash(Random rng, double len, double hz, double swell, int bubbles)
        {
            int n = (int)(Rate * len);
            var x = new float[n];
            double lp = 0, lp2 = 0, slow = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / Rate, u = t / len;
                double a = Math.Exp(-2 * Math.PI * hz * (1.3 - u) / Rate);
                lp = a * lp + (1 - a) * (rng.NextDouble() * 2 - 1);
                lp2 = a * lp2 + (1 - a) * lp;
                slow = 0.985 * slow + 0.015 * lp2;                      // the rumble, taken out again
                double env = t < swell ? Math.Pow(t / swell, 0.6) : Math.Pow(1 - (t - swell) / (len - swell), 2.2);
                x[i] = (float)((lp2 - slow) * 5.0 * env);
            }
            for (int k = 0; k < bubbles; k++)
            {
                int at = (int)(n * (0.1 + 0.7 * rng.NextDouble()));
                double f = 350 + 900 * rng.NextDouble(), tau = 0.012 + 0.02 * rng.NextDouble(), loud = 0.12 * rng.NextDouble() * (1 - (double)at / n), ph = 0;
                for (int i = at; i < n && i < at + (int)(Rate * tau * 5); i++)
                {
                    double t = (double)(i - at) / Rate;
                    ph += 2 * Math.PI * f * (1 + 6 * t) / Rate;
                    x[i] += (float)(loud * Math.Sin(ph) * Math.Min(1, t / 0.002) * Math.Exp(-t / tau));
                }
            }
            return Wav(x);
        }

        /// <summary>A mechanical click: `taps` short bright ticks a few ms apart.</summary>
        private static AudioStreamWav Click(Random rng, double hz, double len, int taps)
        {
            int n = (int)(Rate * len);
            var x = new float[n];
            for (int k = 0; k < taps; k++)
            {
                int at = (int)(Rate * (0.012 * k));
                for (int i = at; i < n; i++)
                {
                    double t = (double)(i - at) / Rate;
                    x[i] += (float)((Math.Sin(2 * Math.PI * hz * t) * 0.6 + (rng.NextDouble() * 2 - 1) * 0.4) * Math.Exp(-t / 0.004));
                }
            }
            return Wav(x);
        }

        internal static AudioStreamWav Wav(float[] x)
        {
            float peak = 1e-6f;
            foreach (float v in x) peak = Math.Max(peak, Math.Abs(v));
            var data = new byte[x.Length * 2];
            for (int i = 0; i < x.Length; i++)
            {
                short s = (short)Math.Round(x[i] / peak * 0.9f * short.MaxValue);
                data[2 * i] = (byte)(s & 0xff);
                data[2 * i + 1] = (byte)((s >> 8) & 0xff);
            }
            return new AudioStreamWav { Format = AudioStreamWav.FormatEnum.Format16Bits, MixRate = Rate, Stereo = false, Data = data };
        }
    }
}
