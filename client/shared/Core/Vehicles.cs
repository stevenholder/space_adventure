// Whose a vehicle is and what one may do with it, for the prompt, the seat that
// is asked for and the markers (docs/VEHICLES.md "Who may do what"). The server
// decides; this only keeps the client from promising the wrong thing.
// Engine-free, so the headless self-test pins the cases.

using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>One row of the event `vehicles`: one of ours.</summary>
    public sealed class OwnVehicle
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("def")] public string Def { get; set; } = "";
        /// <summary>0 when it is not in the world we are in.</summary>
        [JsonProperty("entity")] public uint Entity { get; set; }
        [JsonProperty("place")] public string Place { get; set; } = "";
        [JsonProperty("state")] public string State { get; set; } = "";
        /// <summary>The port it is stored at; empty for one that is not, or that waits for us at none.</summary>
        [JsonProperty("port")] public string Port { get; set; } = "";
        /// <summary>What is in its hold.</summary>
        [JsonProperty("kg")] public double Kg { get; set; }
        /// <summary>The last saved position; null for a towed one.</summary>
        [JsonProperty("pos")] public double[] Pos { get; set; }
        [JsonProperty("locked")] public bool Locked { get; set; }
        [JsonProperty("auto")] public bool Auto { get; set; }

        public const string World = "world", Away = "away", Towed = "towed";
        [JsonIgnore] public bool Stands => State == World && Pos?.Length == 3;
    }

    /// <summary>The event `lift`: entity_id is on a pad's lift, which began to move at Tick and takes 8 s.</summary>
    public sealed class LiftNote
    {
        [JsonProperty("port")] public string Port { get; set; } = "";
        [JsonProperty("pad")] public int Pad { get; set; }
        [JsonProperty("dir")] public string Dir { get; set; } = "";
        [JsonProperty("tick")] public uint Tick { get; set; }
        [JsonIgnore] public bool Out => Dir == "out";
    }

    /// <summary>The event `port`: how many wait for a lift there, and what it is to us (docs/HANGARS.md "Wire").</summary>
    public sealed class PortNote
    {
        [JsonProperty("port")] public string Port { get; set; } = "";
        [JsonProperty("line")] public int Line { get; set; }
        /// <summary>Our place in the line, from 1; 0 when we are not in it.</summary>
        [JsonProperty("position")] public int Position { get; set; }
        [JsonProperty("vehicle")] public string Vehicle { get; set; } = "";
        /// <summary>Idle, Unused, Left, or empty.</summary>
        [JsonProperty("reason")] public string Reason { get; set; } = "";
        public const string Idle = "idle", Unused = "unused", Left = "left";
    }

    /// <summary>The event `vehicle_taken`.</summary>
    public sealed class VehicleTaken
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("def")] public string Def { get; set; } = "";
        [JsonProperty("by")] public string By { get; set; } = "";
    }

    /// <summary>The event `vehicle_alarm`. Everybody near gets the first three; the rest is for the owner and their party.</summary>
    public sealed class VehicleAlarm
    {
        [JsonProperty("state")] public string State { get; set; } = "";
        [JsonProperty("def")] public string Def { get; set; } = "";
        [JsonProperty("entity")] public uint Entity { get; set; }
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("place")] public string Place { get; set; } = "";
        [JsonProperty("pos")] public double[] Pos { get; set; }
        [JsonProperty("owner")] public string Owner { get; set; } = "";
        /// <summary>Seconds since, for one that waited for us.</summary>
        [JsonProperty("ago")] public double Ago { get; set; }

        public const string On = "on", Off = "off", Opened = "opened", Failed = "failed";
        /// <summary>It is meant for us, not only heard.</summary>
        [JsonIgnore] public bool Told => !string.IsNullOrEmpty(Id);
    }

    /// <summary>What howls round us, and what of ours or our party's is marked for it.</summary>
    public sealed class VehicleAlarms
    {
        /// <summary>Seconds a mark stays after the attempt; one whose end never came goes after `Lost`.</summary>
        public const double Marked = 120, Lost = 300;

        private readonly HashSet<uint> _howling = new HashSet<uint>();
        private readonly Dictionary<string, (VehicleAlarm alarm, double until)> _marks = new Dictionary<string, (VehicleAlarm, double)>();

        public IReadOnlyCollection<uint> Howling => _howling;

        /// <summary>One event. Returns it when it is for us to read, else null.</summary>
        public VehicleAlarm Told(string json, double now)
        {
            VehicleAlarm a;
            try { a = JsonConvert.DeserializeObject<VehicleAlarm>(json); }
            catch (JsonException) { return null; }
            if (a == null) return null;
            if (!a.Told)
            {
                if (a.State == VehicleAlarm.On) _howling.Add(a.Entity);
                else if (a.State == VehicleAlarm.Off) _howling.Remove(a.Entity);
                return null;
            }
            _marks[a.Id] = (a, now + (a.State == VehicleAlarm.On ? Lost : Marked) - a.Ago);
            return a;
        }

        public IEnumerable<VehicleAlarm> Marks(double now) => _marks.Values.Where(m => now < m.until).Select(m => m.alarm);
        public VehicleAlarm Of(string id, double now) => _marks.TryGetValue(id, out var m) && now < m.until ? m.alarm : null;

        /// <summary>Another place: its noise is not this one's, and our marks have no entity here yet.</summary>
        public void Arrive()
        {
            _howling.Clear();
            foreach (var m in _marks.Values) m.alarm.Entity = 0;
        }

        public void Gone(string id) => _marks.Remove(id);
        public void Clear() { _howling.Clear(); _marks.Clear(); }
    }

    /// <summary>All of our vehicles that we were told of, by their id and never by a name.</summary>
    public sealed class OwnVehicles
    {
        private List<OwnVehicle> _all = new List<OwnVehicle>();
        private bool _told;

        public IReadOnlyList<OwnVehicle> All => _all;
        public OwnVehicle Of(uint entity) => entity == 0 ? null : _all.Find(v => v.Entity == entity);
        public bool Mine(uint entity) => Of(entity) != null;

        /// <summary>
        /// A new list, of what the host of `place` knows. What stands in
        /// another place stays as we last heard. Returns the ones that are new
        /// to us; none for the first list.
        /// </summary>
        public List<OwnVehicle> Told(string json, string place)
        {
            List<OwnVehicle> rows;
            try { rows = JsonConvert.DeserializeObject<List<OwnVehicle>>(json) ?? new List<OwnVehicle>(); }
            catch (JsonException) { return new List<OwnVehicle>(); }
            var fresh = _told ? rows.FindAll(r => !_all.Exists(v => v.Id == r.Id)) : new List<OwnVehicle>();
            _all = rows.Concat(_all.Where(v => !string.IsNullOrEmpty(place) && v.Place != place && !rows.Exists(r => r.Id == v.Id))).ToList();
            _told = true;
            return fresh;
        }

        public VehicleTaken Taken(string json)
        {
            VehicleTaken t;
            try { t = JsonConvert.DeserializeObject<VehicleTaken>(json); }
            catch (JsonException) { return null; }
            if (t != null) _all.RemoveAll(v => v.Id == t.Id);
            return t;
        }

        /// <summary>We crossed to `place`: what came along has a new entity there, the rest is out of sight.</summary>
        public void Arrive(IReadOnlyDictionary<uint, uint> ids, string place)
        {
            foreach (OwnVehicle v in _all)
                if (ids.TryGetValue(v.Entity, out uint now)) { v.Entity = now; v.Place = place; }
                else v.Entity = 0;
        }

        public void Clear() { _all.Clear(); _told = false; }
    }

    public enum Whose { Mine, Party, Theirs, Nobody, Shared, Loaner, Ferry }

    /// <summary>One vehicle as it stands before us, or round us.</summary>
    public struct VehicleSight
    {
        public Whose Whose;
        /// <summary>Its owner's name, "" for nobody's.</summary>
        public string Owner;
        public VehicleDef Def;
        /// <summary>It is in a safe zone.</summary>
        public bool Safe;
        /// <summary>Who sits where, by seat number.</summary>
        public Dictionary<int, string> Seated;
        /// <summary>Its lock is shut: ours by our list, a stranger's once its door did not open.</summary>
        public bool Shut;
        /// <summary>We carry a breach kit that is not worn out.</summary>
        public bool Kit;

        private bool Theirs => Whose == Whose.Theirs;
        /// <summary>It has a crew of its own: one only rides along.</summary>
        private bool Crewed => (Def?.Crew ?? 0) > 0;
        private bool Lockable => (Def?.Lock ?? 0) > 0;
        /// <summary>A stranger's locked door: no seat and no hold.</summary>
        public bool LockedOut => Theirs && Lockable && Shut;
        /// <summary>Holding the key breaks in.</summary>
        public bool Breaks => LockedOut && !Safe && Kit;
        /// <summary>We have the key to its lock.</summary>
        public bool Locks => Whose == Whose.Mine && Lockable;
        private bool Free(int seat) => Seated == null || !Seated.ContainsKey(seat);
        /// <summary>Taking the controls makes it ours, and it was somebody's.</summary>
        public bool Steals => Theirs && !Safe;
        public bool HoldOpens => (Def?.Cargo ?? 0) > 0 && Whose != Whose.Loaner && (!Theirs || !Safe);

        private ushort Passenger(int after = 1)
        {
            int crew = Def?.Seats.Count ?? 0;
            for (int i = 0; i < crew; i++)
            {
                int seat = (after + i) % crew + 1;
                if (seat > 1 && seat > Def.Crew && Free(seat)) return (ushort)seat;
            }
            return 0;
        }

        /// <summary>The seat to ask for from outside: the controls if they are free and may be had, else the first other one; 0 for none.</summary>
        public ushort Enter => !Crewed && Free(1) && (!Theirs || !Safe) ? (ushort)1 : Passenger();

        /// <summary>The controls are free but not ours to take here, and there is no other seat.</summary>
        public bool Barred => !Crewed && Enter == 0 && Free(1);

        /// <summary>
        /// The seat to change to from `seat`, 0 for none. The controls come
        /// first. Somebody else's in a safe zone may be had only while it moves.
        /// </summary>
        public ushort Change(ushort seat, bool atRest) =>
            Crewed ? (ushort)0 : seat != 1 && Free(1) && (!Theirs || !Safe || !atRest) ? (ushort)1 : Passenger(seat);
    }

    public static class VehicleRules
    {
        /// <summary>
        /// `mine` is from our own list. The spawn row gives the owner's name
        /// and what kind of public one it is.
        /// </summary>
        // ponytail: a party member is known by name here, and names are not
        // unique; a stranger with a friend's name reads as the friend.
        public static Whose WhoseIs(bool mine, string owner, string kind, Func<string, bool> inParty) =>
            mine ? Whose.Mine
            : kind == "shared" ? Whose.Shared
            : kind == "loaner" ? Whose.Loaner
            : kind == "ferry" ? Whose.Ferry
            : string.IsNullOrEmpty(owner) ? Whose.Nobody
            : inParty != null && inParty(owner) ? Whose.Party : Whose.Theirs;

        private static string Verb(VehicleDef d) => d?.Moves == "air" ? "fly" : "drive";

        /// <summary>Why there is no seat to ask for (`Enter` is 0).</summary>
        public static string NoSeat(VehicleSight s) =>
            s.Barred ? $"only {s.Owner} and their party can {Verb(s.Def)} it here" : "no free seat";

        /// <summary>The prompt at a vehicle, from outside.</summary>
        public static string Prompt(string key, VehicleSight s)
        {
            string of = s.Whose switch { Whose.Theirs => $" ({s.Owner}'s)", Whose.Party => $" ({s.Owner}'s, your party)", _ => "" };
            ushort seat = s.Enter;
            string line;
            if (s.LockedOut) return "LOCKED" + of + (s.Safe ? "" : s.Breaks ? $"  ·  hold {key} to BREAK IN" : "  ·  a breach kit opens it");
            if (seat == 0) line = s.Barred ? NoSeat(s) : NoSeat(s) + of;
            else if (s.Whose == Whose.Ferry) line = $"{key}  ·  take a seat";
            else if (seat > 1)
                line = $"{key}  ·  ride along{(s.Seated != null && s.Seated.TryGetValue(1, out string pilot) && pilot != "" && pilot != s.Owner ? " with " + pilot : "")}{of}";
            else if (s.Steals) line = $"{key}  ·  STEAL{of}";
            else line = s.Whose switch
            {
                Whose.Nobody => $"{key}  ·  take it, it has no owner",
                Whose.Loaner => $"{key}  ·  {Verb(s.Def)} the loaner  ·  no cargo hold",
                _ => $"{key}  ·  {Verb(s.Def)}{of}",
            };
            if (!s.HoldOpens) return line;
            return line + (seat == 0 ? $"  ·  hold {key}" : "  ·  hold") + (s.Whose switch
            {
                Whose.Mine => " for your cargo hold",
                Whose.Shared => " for the SHARED hold (anyone can take from it)",
                _ => " for its cargo hold",
            });
        }

        /// <summary>The hint in a seat: out with a tap, to another seat by holding.</summary>
        public static string Inside(string key, VehicleSight s, ushort seat, bool atRest)
        {
            string exit = $"{key}  ·  exit {(s.Def?.Moves == "air" ? "ship" : (s.Def?.Name ?? "vehicle").ToLowerInvariant())}";
            ushort to = s.Change(seat, atRest);
            if (to == 0) return exit;
            if (to > 1) return exit + (seat == 1 ? "  ·  hold to leave the controls" : "  ·  hold to change seat");
            return exit + (s.Steals ? $"  ·  hold to STEAL it ({s.Owner}'s)" : "  ·  hold to take the controls");
        }

        /// <summary>Seconds the hint in a seat stays, the last of them fading.</summary>
        public const double HintSeconds = 5, HintFade = 1;
        /// <summary>How much of that hint is left to see, 1..0, `since` seconds after it was first true.</summary>
        public static double HintShows(double since) => Math.Clamp((HintSeconds - since) / HintFade, 0, 1);

        /// <summary>The lock's part of the line at or in one of ours, "" for any other.</summary>
        public static string LockHint(string key, VehicleSight s) => !s.Locks ? "" : $"  ·  {key} to {(s.Shut ? "unlock" : "lock")}";

        /// <summary>Why a lock or a break-in was refused, null for a code that means the same everywhere.</summary>
        public static string Refusal(string code) => code switch
        {
            "out_of_range" => "go closer to its side",
            "safe_zone" => "nobody can break in here, this is a safe zone",
            "not_locked" => "it is not locked",
            "yours" => "it opens for you",
            "busy" => "not now",
            "in_progress" => "somebody is at that lock already",
            "not_owned" or "no_tool" => "a breach kit opens it",
            "broken" => "this breach kit is worn out",
            "no_lock" => "it has no lock",
            "not_yours" => "only its owner can lock it",
            _ => null,
        };

        /// <summary>How our break-in ended.</summary>
        public static string BreachEnd(string reason) => reason switch
        {
            "done" => "it is open",
            "moved" => "you moved, the lock holds",
            "hit" => "you were hit, the lock holds",
            "gone" => "it is out of reach",
            "unlocked" => "it is not locked any more",
            "cancel" => "you let it be",
            _ => "the lock holds",
        };

        /// <summary>An alarm in words, for its owner (`mine`) or somebody of their party; `place` "" for here.</summary>
        public static string AlarmLine(VehicleAlarm a, string vehicle, bool mine, string place)
        {
            string of = (mine ? "YOUR " : string.IsNullOrEmpty(a.Owner) ? "A FRIEND'S " : a.Owner.ToUpperInvariant() + "'S ") + vehicle.ToUpperInvariant();
            string where = string.IsNullOrEmpty(place) ? "" : " at " + place;
            string line = a.State switch
            {
                VehicleAlarm.On => $"SOMEBODY IS BREAKING INTO {of}{where}",
                VehicleAlarm.Opened => $"{of} WAS BROKEN OPEN{where}",
                _ => $"THE BREAK-IN AT {of} ENDED{where}, nobody got in",
            };
            return a.Ago < 60 ? line : line + ", " + Ago(a.Ago) + " ago";
        }

        private static string Ago(double seconds) =>
            seconds < 2 * 3600 ? $"{(int)(seconds / 60)} min" : seconds < 48 * 3600 ? $"{(int)(seconds / 3600)} h" : $"{(int)(seconds / 86400)} days";

        /// <summary>Why it is no use to press, for the server's `locked`.</summary>
        public const string WhoStores = "only its owner can store it";
        public const string NotYours = "only its owner and their party can take the controls here";

        /// <summary>A name for each of ours in their order: the second Buggy is "Buggy 2".</summary>
        public static List<string> Numbered(IEnumerable<string> names)
        {
            var seen = new Dictionary<string, int>();
            var all = new List<string>();
            foreach (string name in names)
            {
                seen.TryGetValue(name, out int n);
                seen[name] = ++n;
                all.Add(n == 1 ? name : $"{name} {n}");
            }
            return all;
        }

        /// <summary>The lock of one of ours, in words; "" for one that has none.</summary>
        public static string LockWords(OwnVehicle v, VehicleDef def, bool alarm) =>
            !(def?.Lock > 0) ? "" : (alarm ? "somebody is or was at it, " : "") + (v.Locked ? "locked" : "unlocked") + (v.Auto ? ", locks itself" : ", does not lock itself");

        /// <summary>Where one of ours is, in words; `metres` below 0 when it is not in this world.</summary>
        public static string Where(OwnVehicle v, string here, double metres, Func<double, string> distance, Func<string, string> placeName, Func<string, string> portName = null) =>
            v.State == OwnVehicle.Towed ? string.IsNullOrEmpty(v.Port) || portName == null ? "towed, back at next sign-in" : "stored, " + portName(v.Port)
            : !string.IsNullOrEmpty(here) && v.Place != here ? "at " + placeName(v.Place)
            : v.State == OwnVehicle.Away ? "left in open space"
            : metres >= 0 ? distance(metres) : "";
    }
}
