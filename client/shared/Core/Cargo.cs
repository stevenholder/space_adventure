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
}
