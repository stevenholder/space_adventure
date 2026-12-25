// The recorded half of the sound: art/sfx/sfx.json names every sound with its
// files, bus, level and range (built by art/tools/sfx.py; contract in
// art/README.md "Sounds"), and this plays them by name. Sfx.cs keeps the
// synthesized ones, which also stand in when a file is missing.

using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using Godot;

namespace SpaceAdventure.Game
{
    public sealed partial class Sfx
    {
        public const string Effects = "Effects", Ambience = "Ambience", Interface = "Interface";
        private const string Indoors = "Indoors";

        /// <summary>One-shots alive at once; past it the oldest placed one stops.</summary>
        private const int MaxVoices = 32;

        private sealed class Sound
        {
            public string Bus;
            public float Db, Pitch, Range;
            public bool Loop;
            public AudioStreamWav[] Files;
            public int Last = -1;
        }

        private readonly Dictionary<string, Sound> _bank = new Dictionary<string, Sound>();
        private readonly List<Node> _voices = new List<Node>();

        /// <summary>One-shots ring off walls: the station's rooms, not open ground.</summary>
        public bool Inside;

        public int Count => _bank.Count;
        public bool Has(string name) => _bank.ContainsKey(name);

        /// <summary>
        /// The mixer: Effects, Ambience and Interface under Master, each with
        /// a slider (SettingsView), and a limiter so a firefight cannot clip.
        /// </summary>
        public static void BuildBuses()
        {
            if (AudioServer.GetBusIndex(Effects) >= 0) return;
            foreach (string bus in new[] { Effects, Ambience, Interface, Indoors })
            {
                AudioServer.AddBus();
                AudioServer.SetBusName(AudioServer.BusCount - 1, bus);
                AudioServer.SetBusSend(AudioServer.BusCount - 1, bus == Indoors ? Effects : "Master");
            }
            AudioServer.AddBusEffect(AudioServer.GetBusIndex(Indoors),
                new AudioEffectReverb { RoomSize = 0.38f, Damping = 0.62f, Spread = 0.8f, Hipass = 0.12f, Dry = 1f, Wet = 0.13f });
            AudioServer.AddBusEffect(0, new AudioEffectHardLimiter { CeilingDb = -0.5f });
        }

        /// <summary>A slider's 0-1 as a bus volume. Squared: half way sounds about half as loud.</summary>
        public static void SetVolume(string bus, float v)
        {
            int i = AudioServer.GetBusIndex(bus);
            if (i < 0) return;
            AudioServer.SetBusMute(i, v <= 0.001f);
            AudioServer.SetBusVolumeDb(i, Mathf.LinearToDb(Math.Max(v * v, 1e-4f)));
        }

        private void LoadBank(string artRoot)
        {
            string dir = Path.Combine(artRoot, "sfx"), catalog = Path.Combine(dir, "sfx.json");
            if (!File.Exists(catalog)) { GD.PushWarning($"sfx: no {catalog}, synthesized sounds only"); return; }
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllBytes(catalog));
                foreach (JsonElement s in doc.RootElement.GetProperty("sounds").EnumerateArray())
                {
                    float Num(string key) => s.TryGetProperty(key, out var v) ? v.GetSingle() : 0f;
                    var sound = new Sound
                    {
                        Bus = s.GetProperty("bus").GetString(), Db = Num("db"), Pitch = Num("pitch"), Range = Num("range"),
                        Loop = s.TryGetProperty("loop", out var l) && l.GetBoolean(),
                    };
                    var files = new List<AudioStreamWav>();
                    foreach (JsonElement f in s.GetProperty("files").EnumerateArray())
                        files.Add(ReadWav(Path.Combine(dir, f.GetString()), sound.Loop));
                    sound.Files = files.ToArray();
                    _bank[s.GetProperty("name").GetString()] = sound;
                }
            }
            catch (Exception e) { GD.PushWarning($"sfx: {catalog}: {e.Message}"); }
        }

        /// <summary>16-bit mono PCM, the only thing sfx.py writes (verify_sfx.mjs holds it to that).</summary>
        private static AudioStreamWav ReadWav(string path, bool loop)
        {
            byte[] b = File.ReadAllBytes(path);
            if (b.Length < 46 || BitConverter.ToInt32(b, 36) != 0x61746164 || BitConverter.ToInt16(b, 22) != 1 || BitConverter.ToInt16(b, 34) != 16)
                throw new InvalidDataException($"{path} is not plain 16-bit mono");
            var wav = new AudioStreamWav
            {
                Format = AudioStreamWav.FormatEnum.Format16Bits, MixRate = BitConverter.ToInt32(b, 24), Stereo = false, Data = b[44..],
            };
            if (loop) { wav.LoopMode = AudioStreamWav.LoopModeEnum.Forward; wav.LoopEnd = (b.Length - 44) / 2; }
            return wav;
        }

        private Sound Find(string name)
        {
            if (_bank.TryGetValue(name, out Sound s)) return s;
            if (_bank.Count > 0) GD.PushWarning($"sfx: no sound '{name}'");
            return null;
        }

        /// <summary>Never the same variant twice in a row, and never at quite the same pitch.</summary>
        private static AudioStreamWav Pick(Sound s, out float pitch)
        {
            int i = s.Files.Length < 2 ? 0 : s.Last < 0 ? Random.Shared.Next(s.Files.Length)
                : (s.Last + 1 + Random.Shared.Next(s.Files.Length - 1)) % s.Files.Length;
            s.Last = i;
            pitch = 1f + s.Pitch * (2f * Random.Shared.NextSingle() - 1f);
            return s.Files[i];
        }

        private string BusOf(string bus) => Inside && bus == Effects ? Indoors : bus;

        /// <summary>Plays a sound flat: the player's own, or the interface's.</summary>
        public void Play(string name, float db = 0f)
        {
            if (Find(name) is not Sound s) return;
            AudioStreamWav wav = Pick(s, out float pitch);
            Play2D(wav, s.Db + db, pitch, s.Bus);
        }

        /// <summary>
        /// Plays a sound at a place. Without a parent that place is in the
        /// world and cover muffles it; a parent is another space (the station).
        /// Returns the player, for a sound that may have to stop early.
        /// </summary>
        public Node PlayAt(string name, Vector3 at, float db = 0f, Node3D parent = null)
        {
            if (Find(name) is not Sound s) return null;
            AudioStreamWav wav = Pick(s, out float pitch);
            return PlayAt(at, wav, s.Db + db, s.Range > 0 ? s.Range : 40f, pitch, s.Bus, parent);
        }

        /// <summary>Starts a loop on a node, flat or at a place, fading in. It ends with Stop, or with the node.</summary>
        public Node Loop(string name, Node parent, Vector3? at = null, float fadeIn = 0.5f)
        {
            if (Find(name) is not Sound s) return null;
            Node p;
            if (at is Vector3 where)
                p = new AudioStreamPlayer3D { Stream = s.Files[0], VolumeDb = s.Db, Bus = s.Bus, MaxDistance = s.Range > 0 ? s.Range : 40f, UnitSize = Unit, Position = where };
            else
                p = new AudioStreamPlayer { Stream = s.Files[0], VolumeDb = s.Db, Bus = s.Bus };
            parent.AddChild(p);
            if (fadeIn > 0)
            {
                p.Set("volume_db", s.Db - 40f);
                p.CreateTween().TweenProperty(p, "volume_db", s.Db, fadeIn).SetTrans(Tween.TransitionType.Expo).SetEase(Tween.EaseType.Out);
            }
            p.Call("play");
            return p;
        }

        /// <summary>A loop that starts silent and is worked with Turn, every frame: a vehicle's motor. At a place it is no louder nearer than Unit.</summary>
        public Node Motor(string name, Node3D on, Vector3? at)
        {
            Node p = Loop(name, on, at, 0);
            if (p == null) return null;
            p.SetMeta("db", p.Get("volume_db"));
            if (p is AudioStreamPlayer3D placed) placed.MaxDb = placed.VolumeDb;
            p.Set("volume_db", -60f);
            return p;
        }

        /// <summary>A motor loop's gain (0..1) and pitch for this frame; the gain is eased, so nothing clicks.</summary>
        public static void Turn(Node p, double gain, double pitch, double dt)
        {
            if (p == null || !GodotObject.IsInstanceValid(p)) return;
            float to = (float)Math.Max(-60, (float)p.GetMeta("db") + MotorVoice.Db(gain)), now = (float)p.Get("volume_db");
            p.Set("volume_db", now + (to - now) * (float)(1 - Math.Exp(-12 * dt)));
            p.Set("pitch_scale", (float)Math.Clamp(pitch, 0.1, 4));
        }

        /// <summary>Fades a player out and frees it. Null and already finished are fine.</summary>
        public static void Stop(Node player, float seconds = 0.15f)
        {
            if (player == null || !GodotObject.IsInstanceValid(player) || !player.IsInsideTree()) return;
            Tween t = player.CreateTween();
            t.TweenProperty(player, "volume_db", -60f, seconds);
            t.TweenCallback(Callable.From(player.QueueFree));
        }

        /// <summary>Room for one more voice: past the cap the oldest placed sound gives way, never the player's own.</summary>
        private void Voice(Node p)
        {
            _voices.RemoveAll(v => !GodotObject.IsInstanceValid(v) || v.IsQueuedForDeletion());
            if (_voices.Count >= MaxVoices)
            {
                int i = Math.Max(0, _voices.FindIndex(v => v is AudioStreamPlayer3D));
                _voices[i].QueueFree();
                _voices.RemoveAt(i);
            }
            _voices.Add(p);
        }
    }
}
