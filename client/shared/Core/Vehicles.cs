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
        /// <summary>The last saved position; null for a towed one.</summary>
        [JsonProperty("pos")] public double[] Pos { get; set; }
        [JsonProperty("locked")] public bool Locked { get; set; }
        [JsonProperty("auto")] public bool Auto { get; set; }

        public const string World = "world", Away = "away", Towed = "towed";
        [JsonIgnore] public bool Stands => State == World && Pos?.Length == 3;
    }

    /// <summary>The event `vehicle_taken`.</summary>
    public sealed class VehicleTaken
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("def")] public string Def { get; set; } = "";
        [JsonProperty("by")] public string By { get; set; } = "";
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

        private bool Theirs => Whose == Whose.Theirs;
        /// <summary>It has a crew of its own: one only rides along.</summary>
        private bool Crewed => (Def?.Crew ?? 0) > 0;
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

        /// <summary>Why it is no use to press, for the server's `locked`.</summary>
        public const string NotYours = "only its owner and their party can take the controls here";

        /// <summary>Where one of ours is, in words; `metres` below 0 when it is not in this world.</summary>
        public static string Where(OwnVehicle v, string here, double metres, Func<double, string> distance, Func<string, string> placeName) =>
            v.State == OwnVehicle.Towed ? "towed, back at next sign-in"
            : !string.IsNullOrEmpty(here) && v.Place != here ? "at " + placeName(v.Place)
            : v.State == OwnVehicle.Away ? "left in open space"
            : metres >= 0 ? distance(metres) : "";
    }
}
