// The sealed lots of our faction as the server last told them, and where each
// lies in a ship (docs/INTERPLANETARY.md "What is drawn"). It decides nothing.

using System.Collections.Generic;
using System.Linq;
using SpaceAdventure.Net;

namespace SpaceAdventure.Sim
{
    public sealed class LotBook
    {
        private readonly Dictionary<string, LotRow> _lots = new Dictionary<string, LotRow>();

        /// <summary>Goes up with every message, so whoever draws knows when to look again.</summary>
        public int Turn { get; private set; }
        public int Count => _lots.Count;

        public void Apply(LotsMsg m)
        {
            if (m.Full) _lots.Clear();
            foreach (string id in m.Gone ?? new List<string>()) _lots.Remove(id);
            foreach (LotRow l in m.Lots ?? new List<LotRow>()) _lots[l.Id] = l;
            Turn++;
        }

        public void Clear()
        {
            _lots.Clear();
            Turn++;
        }

        /// <summary>Those aboard a mover, or at a stop.</summary>
        public IEnumerable<LotRow> At(string state) => _lots.Values.Where(l => l.State == state).OrderBy(l => l.Id, System.StringComparer.Ordinal);
    }

    /// <summary>The positions in the two ships of the home leg, in the ship's own metres.</summary>
    public static class CargoHold
    {
        public const string Lift = "ship.lift.", Carrier = "ship.carrier.";

        /// <summary>Which mover a vehicle is, "" for any other.</summary>
        public static string Mover(string vehicle) =>
            vehicle == null ? "" : vehicle.StartsWith(Lift, System.StringComparison.Ordinal) ? "lift" : vehicle.StartsWith(Carrier, System.StringComparison.Ordinal) ? "carrier" : "";

        /// <summary>Whose a cargo ship or a home world is, by the letter its faction's places begin with; '\0' for nobody's.</summary>
        public static char SideOf(string id) => id switch
        {
            Lift + "rivet" or Carrier + "rivet" or "tidemark" => 'C',
            Lift + "switchback" or Carrier + "switchback" or "cinderbank" => 'L',
            Lift + "lumen" or Carrier + "lumen" or "ilex" => 'A',
            _ => '\0',
        };

        /// <summary>Whether a lot is on that side: by the depot it is for.</summary>
        public static bool IsOf(LotRow lot, char side) => lot.Depot.Length > 0 && lot.Depot[0] == side;

        /// <summary>Where the middle of slot `slot` (A1, or A for a heavy piece) is on the floor of a mover's hold; false for a slot it does not have.</summary>
        public static bool Place(string mover, string slot, out double x, out double z)
        {
            x = z = 0;
            if (string.IsNullOrEmpty(slot) || slot.Length > 2) return false;
            int at = slot[0] - 'A', third = slot.Length == 2 ? slot[1] - '1' : -1;
            if (at < 0 || slot.Length == 2 && (third < 0 || third > 2)) return false;
            if (mover == "lift")
            {
                z = third < 0 ? -5 : 5 - 10 * third;
                return at == 0;
            }
            z = (64 - 16 * (at / 2)) * (at % 2 == 0 ? 1 : -1);
            x = third < 0 ? 0 : 8 * (third - 1);
            return mover == "carrier" && at < 8;
        }
    }
    /// <summary>
    /// Which place of a rack a lot has. The server says only at which stop it is; a
    /// lot keeps its place for as long as it is there, whoever comes and goes beside it.
    /// </summary>
    public sealed class LotShelf
    {
        private readonly Dictionary<string, int> _at = new Dictionary<string, int>();
        private readonly int _places;

        public LotShelf(int places) => _places = places;

        /// <summary>The place of each, the lowest free one for those that are new; whoever finds none is left out.</summary>
        public IReadOnlyDictionary<string, int> Keep(IEnumerable<string> ids)
        {
            var here = ids.ToList();
            foreach (string id in _at.Keys.Except(here).ToArray()) _at.Remove(id);
            var free = new SortedSet<int>(Enumerable.Range(0, _places).Except(_at.Values));
            foreach (string id in here.Where(id => !_at.ContainsKey(id)))
            {
                if (free.Count == 0) break;
                _at[id] = free.Min;
                free.Remove(free.Min);
            }
            return _at;
        }
    }

    /// <summary>Where the lots of a stop stand (docs/INTERPLANETARY.md "What is drawn"), in metres.</summary>
    public static class CargoStop
    {
        public const int Yard = 23, Bank = 8;
        public static readonly string[] Banks = { "armor", "ammo", "weapon" };

        /// <summary>
        /// Place n of a yard, in its frame: the three ready beds beside the hoist, then the racks, first the
        /// lower deck of A1 to A5 and B1 to B5, then the upper. `along`: the long side goes along the wall.
        /// </summary>
        public static (double X, double Y, double Z, bool Along) InYard(int n)
        {
            if (n < 3) return (13.3, .33, new[] { 8d, 1, -6 }[n], false);
            int bay = (n - 3) % 10;
            return (bay < 5 ? -34.7 : 34.7, n < 13 ? .3 : 2.46, -15.05 + 3.1 * (bay % 5), true);
        }

        /// <summary>Place n of a class's bank on a pier whose axis is at x, in the station's frame.</summary>
        public static (double X, double Y, double Z) OnPier(double x, string kind, int n)
        {
            int bank = System.Math.Max(0, System.Array.IndexOf(Banks, kind));
            return (x + System.Math.Sign(x) * (14 + 4 * (n % 4)), 0, -58 - 28 * bank + (n < 4 ? 5 : -5));
        }

        /// <summary>A heavy piece at rest in the pier's bay.</summary>
        public static (double X, double Y, double Z) Heavy(double x) => (x - System.Math.Sign(x) * 20, 0, -109);
    }
}
