// The scheduled shuttle in words (docs/SHUTTLE.md): the event `ferry`, the
// boards, the prompt in it. Engine-free, so SimDump pins the cases.

using System;
using Newtonsoft.Json;

namespace SpaceAdventure.Game
{
    /// <summary>The event `ferry`, one for each line.</summary>
    public sealed class FerryNote
    {
        /// <summary>The line to Haven Station; the others stay on the planet.</summary>
        public const string Station = "station";
        [JsonProperty("line")] public string Line { get; set; } = Station;
        /// <summary>The vehicle that flies it, and no other line.</summary>
        [JsonProperty("vehicle")] public string Vehicle { get; set; } = "";
        [JsonProperty("state")] public string State { get; set; } = None;
        /// <summary>When it leaves (boarding) or lands here (away), in the server's ticks.</summary>
        [JsonProperty("tick")] public uint Tick { get; set; }
        [JsonProperty("cases")] public int Cases { get; set; }
        /// <summary>Seconds from one landing to the next, at the other end.</summary>
        [JsonProperty("leg")] public double Leg { get; set; }

        /// <summary>Of a line with both ends here: where it stands or lands at Tick, 0 the port and 1 the base, and when it lands at the other one.</summary>
        [JsonProperty("end")] public int End { get; set; }
        [JsonProperty("next")] public uint Next { get; set; }

        /// <summary>The name of the far end, and where it stands at the port and there, in the coordinates of this host.</summary>
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("stops")] public double[][] Stops { get; set; }

        public const string None = "none", Boarding = "boarding", Away = "away";

        public static FerryNote Parse(string json)
        {
            try { return JsonConvert.DeserializeObject<FerryNote>(json) ?? new FerryNote(); }
            catch (JsonException) { return new FerryNote(); }
        }

        /// <summary>Seconds left at the server's time `now` (its ticks in seconds).</summary>
        public double Left(double now) => State == None ? 0 : Math.Max(0, Tick / (double)Sim.Rules.TickHz - now);

        /// <summary>Seconds until it lands, at whichever end. On its way out, this place's next landing is a whole leg after that.</summary>
        public double Lands(double now) => Left(now) > Leg ? Left(now) - Leg : Left(now);

        /// <summary>Gear out and engines turned down: from 10 s before it lands to 5 s after it lifted off, `aloft` seconds ago.</summary>
        public bool Upright(double now, double aloft) => State != Away || aloft < 5 || Lands(now) < 10;

        /// <summary>The ramp shuts so long before it leaves (the server's ferryShut).</summary>
        public const double Shut = 4;
        public bool Open(double now) => State == None || State == Boarding && Left(now) > Shut;

        /// <summary>The boards at both ends: one line. `end` counts where both are here.</summary>
        public string Board(double now, int end = 0) => State switch
        {
            Boarding or Away when Next != 0 && end != End => "NEXT  " + Clocked(Math.Max(0, Next / (double)Sim.Rules.TickHz - now)),
            Boarding => Open(now) ? "BOARDING  " + Clocked(Left(now)) : "DEPARTING",
            Away => Left(now) < 1 ? "ARRIVING" : "NEXT  " + Clocked(Left(now)),
            _ => "NO SERVICE",
        };

        /// <summary>The hint in one of its seats.</summary>
        public string Hint(string key, double now)
        {
            if (State == None) return $"{key}  ·  get up  ·  no service today";
            if (Open(now)) return $"{key}  ·  get up  ·  leaves in {Clocked(Left(now))}";
            if (State == Boarding) return "ramp closed  ·  leaving now";
            return $"lands in {Clocked(Lands(now))}";
        }

        public static string Clocked(double seconds)
        {
            int s = (int)Math.Ceiling(seconds);
            return $"{s / 60}:{s % 60:00}";
        }
    }
}
