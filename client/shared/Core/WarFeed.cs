// Which of the war's news a player is shown, and when: few, the important ones
// first, and nothing twice. All of it stays in the log on the map. Engine-free.

using System;
using System.Collections.Generic;
using System.Linq;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public sealed class WarLine
    {
        public WarNews News;
        public string Text = "", PlaceId = "";
        /// <summary>Whose mark goes with it, and whether it is good or bad for us.</summary>
        public string Faction = "";
        public Stance Side;
        public double At;
        internal int Weight;
    }

    public sealed class WarFeed
    {
        public const double Shows = 6.5, Again = 150;
        private const double Near = 1200, Close = 500;
        private const int Waiting = 3, Kept = 40;

        /// <summary>The newest first.</summary>
        public readonly List<WarLine> Log = new List<WarLine>();
        private readonly List<WarLine> _next = new List<WarLine>();
        private readonly Dictionary<string, double> _said = new Dictionary<string, double>();
        private WarLine _now;
        private double _since;

        public void Add(WarState war, WarNews n, Vec3 me, double now)
        {
            if (n == null || !war.Places.TryGetValue(n.Place ?? "", out WarPlace p)) return;
            string mine = war.Mine;
            var line = new WarLine { News = n, PlaceId = p.Id, Text = Words(n, p), Faction = n.By ?? "", At = now };
            line.Side = mine == "" ? Stance.Neutral : n.Kind == WarNews.Taken ? n.By == mine ? Stance.Friend : n.From == mine ? Stance.Enemy : Stance.Neutral
                : n.By != mine ? Stance.Neutral : n.Kind == WarNews.Delivered ? Stance.Friend : Stance.Enemy;
            Log.Insert(0, line);
            if (Log.Count > Kept) Log.RemoveAt(Kept);

            double far = war.Metres(me, p);
            bool ours = mine != "" && (n.By == mine || n.From == mine);
            line.Weight = n.Kind switch
            {
                WarNews.Taken => ours || far < Near ? 5 : 2,
                WarNews.Attacked => ours || far < Near ? 4 : 0,
                WarNews.Lost => ours ? 3 : 0,
                WarNews.Cut => ours ? 3 : 0,
                WarNews.Short => ours && (far < Near || p.Now.State == WarPlaceRow.Out) ? 2 : 0,
                WarNews.Delivered => far < Close ? 1 : 0,
                _ => 0,
            };
            if (line.Weight == 0) return;
            string key = n.Kind + p.Id;
            if (n.Kind != WarNews.Taken && _said.TryGetValue(key, out double when) && now - when < Again) return;
            _said[key] = now;
            if (n.Kind == WarNews.Taken) _next.RemoveAll(l => l.PlaceId == p.Id); // an attack on it is old news now
            _next.Add(line);
            if (_next.Count > Waiting) _next.Remove(_next.OrderBy(l => l.Weight).ThenBy(l => l.At).First());
        }

        /// <summary>The line on screen now, null for none, and how long it has been there.</summary>
        public WarLine Now(double now, out double since)
        {
            if (_now != null && now - _since >= Shows) _now = null;
            if (_now == null && _next.Count > 0)
            {
                _now = _next.OrderByDescending(l => l.Weight).ThenBy(l => l.At).First();
                _next.Remove(_now);
                _since = now;
            }
            since = now - _since;
            return _now;
        }

        public static string Words(WarNews n, WarPlace p)
        {
            string by = Factions.Short(n.By), at = p.Name;
            return n.Kind switch
            {
                WarNews.Taken when string.IsNullOrEmpty(n.From) => $"The {by} has taken {at}",
                WarNews.Taken => $"The {by} has taken {at} from the {Factions.Short(n.From)}",
                WarNews.Attacked when Factions.Is(n.From) => $"{at} is under attack by the {Factions.Short(n.From)}",
                WarNews.Attacked => $"{at} is under attack",
                WarNews.Delivered => $"A truck has reached {at}",
                WarNews.Lost => $"The truck to {at} was lost",
                WarNews.Short when p.Now.State == WarPlaceRow.Out => $"{at} has no supplies left",
                WarNews.Short => $"{at} is running short of supplies",
                WarNews.Cut => $"{at} is cut off",
                _ => at,
            };
        }
    }
}
