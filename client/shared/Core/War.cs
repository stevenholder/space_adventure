// The supply war as a client knows it (docs/FRONTIER-WAR.md): who holds which
// place, what is on the road and where it is now, and who is a friend. The server
// decides all of it; this keeps what it said and moves the trucks between two
// messages. Engine-free, so SimDump tests it.

using System;
using System.Collections.Generic;
using System.Linq;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public enum Stance { Neutral, Friend, Enemy }

    public static class Factions
    {
        public const string Compact = "compact", League = "league", Assembly = "assembly";
        /// <summary>Who holds a crossing for nobody: everybody's enemy.</summary>
        public const string Raider = "raider";
        public static readonly string[] All = { Compact, League, Assembly };
        /// <summary>Below this a faction's people shoot at somebody of no faction (ROADMAP Phase 34).</summary>
        public const int Hated = -25;
        /// <summary>What leaving costs, and how long until one may join again (ROADMAP Phase 34).</summary>
        public const int LeaveCost = 30, LeaveHours = 24;

        public static bool Is(string id) => Array.IndexOf(All, id) >= 0;

        public static string Name(string id) => id switch
        {
            Compact => "Breakwater Compact", League => "Kiln League", Assembly => "Canopy Assembly", Raider => "Raiders", _ => "Nobody",
        };

        public static string Short(string id) => id switch
        {
            Compact => "Compact", League => "League", Assembly => "Assembly", Raider => "Raiders", _ => "Nobody",
        };

        /// <summary>What a member of that standing is called (ROADMAP Phase 34).</summary>
        public static string Rank(int standing) => standing >= 75 ? "Officer" : standing >= 50 ? "Veteran" : standing >= 25 ? "Trooper" : "Recruit";

        /// <summary>The faction of npc.&lt;faction&gt;.*, "" for everybody else.</summary>
        public static string OfNpc(string label)
        {
            if (label == null || !label.StartsWith("npc.", StringComparison.Ordinal)) return "";
            int dot = label.IndexOf('.', 4);
            if (dot < 0) return "";
            var id = label.AsSpan(4, dot - 4);   // asked of everybody in every frame: no new text
            foreach (string f in All) if (id.SequenceEqual(f)) return f;
            return id.SequenceEqual(Raider) ? Raider : "";
        }

        /// <summary>What somebody of theirs is to me: standing is what they think of me.</summary>
        public static Stance Toward(string mine, string theirs, int standing = 0)
        {
            if (string.IsNullOrEmpty(theirs)) return Stance.Neutral;
            if (theirs == Raider) return Stance.Enemy;
            if (theirs == mine) return Stance.Friend;
            return Is(mine) || standing < Hated ? Stance.Enemy : Stance.Neutral;
        }
    }

    /// <summary>One of the 42.</summary>
    public sealed class WarPlace
    {
        public string Id = "", Name = "", Kind = "";
        public Vec3 Dir;
        public WarPlaceRow Now = new WarPlaceRow();
        /// <summary>The server has told us how it is.</summary>
        public bool Known;
        public readonly Dictionary<string, Vec3> Marks = new Dictionary<string, Vec3>();

        public string Owner => Now.Owner ?? "";
        public double Stock(string good) => good == Freight.Raw ? Now.Raw : Now.Supply;

        public const string Capital = "capital", Town = "town", Depot = "depot", Camp = "camp", Outpost = "outpost", Front = "front";

        public static string KindName(string kind) => kind switch
        {
            Capital => "Capital", Town => "Town", Depot => "Depot", Camp => "Mining camp", Outpost => "Outpost", Front => "Crossing", _ => kind,
        };

        /// <summary>How far from its middle one is in it, metres.</summary>
        public double Reach => Kind switch { Capital => 330, Town => 170, Depot => 130, Front => 130, _ => 110 };
    }

    /// <summary>A small place: nobody holds it, and it is on the map once one was there.</summary>
    public sealed class SmallPlace
    {
        public string Id = "", Name = "", Kind = "";
        public Vec3 Dir;
        public bool Found;
    }

    public sealed class WarRoad
    {
        public WarPlace A, B;
        public string Kind = "";
        /// <summary>Directions from the planet's middle, and how far along each is.</summary>
        public Vec3[] Line = Array.Empty<Vec3>();
        public double[] Along = Array.Empty<double>();
        public double Length => Along.Length == 0 ? 0 : Along[Along.Length - 1];
        public bool Trucks => Kind == "road" || Kind == "track";
        /// <summary>Who holds both ends, "" if they are not one's.</summary>
        public string Holder => A.Owner == B.Owner ? A.Owner : "";

        /// <summary>The spot at metres from A, and the way on from there.</summary>
        public (Vec3 At, Vec3 On) Spot(double at)
        {
            at = Math.Max(0, Math.Min(Length, at));
            int i = Array.BinarySearch(Along, at);
            if (i < 0) i = ~i;
            i = Math.Max(1, Math.Min(Along.Length - 1, i));
            double part = Along[i] - Along[i - 1], t = part <= 0 ? 0 : (at - Along[i - 1]) / part;
            return ((Line[i - 1] + (Line[i] - Line[i - 1]) * t).Normalized(), (Line[i] - Line[i - 1]).Normalized());
        }
    }

    public sealed class WarTruck
    {
        public WarTruckRow Row;
        internal double Told;   // when
        internal double Off;    // what we showed was this much ahead of what came
        internal WarRoad[] Way; // null: a way we do not know
        public double Length => Way?.Sum(r => r.Length) ?? 0;
    }

    public enum BarPhase { Held, Nobodys, Clearing, Taking, Contested, Back }

    /// <summary>What the bar at a capture point says.</summary>
    public struct WarBar
    {
        public WarPlace Place;
        public BarPhase Phase;
        /// <summary>Whose the filled part is, and who moves it ("" for guests).</summary>
        public string Of, Actor;
        public double Percent;
        /// <summary>Why it does not move for us, "" for no reason.</summary>
        public string Why;
    }

    public sealed class WarState
    {
        private const double Settle = 1.2, Jump = 80; // seconds to ease into a correction, metres past which it is shown at once

        public readonly double Datum;
        public readonly Dictionary<string, WarPlace> Places = new Dictionary<string, WarPlace>();
        public readonly List<WarRoad> Roads = new List<WarRoad>();
        public readonly SmallPlace[] Small;
        public WarRules Rules { get; private set; } = new WarRules();
        public WarStanding Me { get; private set; } = new WarStanding();
        /// <summary>A full message has come: there is a war here.</summary>
        public bool On { get; private set; }
        /// <summary>Counts the changes of places, for whoever draws them.</summary>
        public int Version { get; private set; }
        private readonly Dictionary<long, WarTruck> _trucks = new Dictionary<long, WarTruck>();

        public string Mine => Me.Faction ?? "";
        public IEnumerable<WarTruck> Trucks => _trucks.Values;

        public WarState(WorldPack.Plan plan, double datum)
        {
            Datum = datum;
            foreach (WorldPack.Node n in plan.Nodes)
                Places[n.Id] = new WarPlace { Id = n.Id, Name = n.Name, Kind = n.Type, Dir = n.Dir, Now = new WarPlaceRow { Owner = n.Owner ?? "", By = n.Owner ?? "" } };
            Small = plan.Sites.Select(s => new SmallPlace { Id = s.Id, Name = s.Label, Kind = s.Type, Dir = s.Dir }).ToArray();
            foreach (WorldPack.Way w in plan.Ways)
            {
                int dash = w.Id.IndexOf('-');
                if (dash < 0 || w.Count < 2 || !Places.TryGetValue(w.Id.Substring(0, dash), out WarPlace a) || !Places.TryGetValue(w.Id.Substring(dash + 1), out WarPlace b)) continue;
                var road = new WarRoad { A = a, B = b, Kind = w.Kind, Line = new Vec3[w.Count], Along = new double[w.Count] };
                for (int i = 0; i < w.Count; i++)
                {
                    road.Line[i] = w.Dir(i);
                    if (i > 0) road.Along[i] = road.Along[i - 1] + (road.Line[i] - road.Line[i - 1]).Length * datum;
                }
                Roads.Add(road);
            }
        }

        // ---- what the server says ----------------------------------------------

        public void Apply(WarMsg m, double now)
        {
            if (m.Rules != null) Rules = m.Rules;
            if (m.Full)
            {
                On = true;
                _trucks.Clear();
                foreach (WarPlace p in Places.Values) p.Known = false;
            }
            if (m.Places != null)
                foreach (KeyValuePair<string, WarPlaceRow> row in m.Places)
                {
                    if (row.Value == null || !Places.TryGetValue(row.Key, out WarPlace p)) continue;
                    row.Value.Here ??= m.Full ? null : p.Now?.Here; // told only when it changes, {} when they are gone
                    p.Now = row.Value;
                    p.Known = true;
                    if (row.Value.Marks == null) continue;
                    p.Marks.Clear();
                    foreach (KeyValuePair<string, double[]> mark in row.Value.Marks)
                        if (mark.Value?.Length == 3) p.Marks[mark.Key] = new Vec3(mark.Value[0], mark.Value[1], mark.Value[2]);
                }
            if (m.Trucks != null)
                foreach (WarTruckRow row in m.Trucks)
                {
                    if (row == null) continue;
                    _trucks.TryGetValue(row.Id, out WarTruck old);
                    var t = new WarTruck { Row = row, Told = now, Way = Along(row.Way) };
                    if (old != null && old.Row.Way != null && row.Way != null && old.Row.Way.SequenceEqual(row.Way))
                    {
                        double off = At(old, now) - row.At;
                        if (Math.Abs(off) < Jump) t.Off = off;
                    }
                    _trucks[row.Id] = t;
                }
            if (m.Gone != null) foreach (long id in m.Gone) _trucks.Remove(id);
            Version++;
        }

        public void Apply(WarStanding s)
        {
            Me = s;
            Version++;
        }

        /// <summary>A place as a `freight` answer says it is, before the next message does.</summary>
        public void Stocked(string place, string good, double stock)
        {
            if (!Places.TryGetValue(place ?? "", out WarPlace p)) return;
            if (good == Freight.Raw) p.Now.Raw = stock; else p.Now.Supply = stock;
            Version++;
        }

        /// <summary>Whether a place's people and machines have something to do, as the server counts it (war.War.Works).</summary>
        public bool Works(WarPlace p)
        {
            if (!Rules.Kinds.TryGetValue(p.Kind, out WarRules.Kind k)) return true;
            double raw = Math.Floor(p.Now.Raw), supply = Math.Floor(p.Now.Supply);
            if (k.Turns > 0) return raw >= 1 && supply < k.HoldsSupply - 1;
            if (k.Raw > 0) return raw < k.HoldsRaw - 1;
            if (k.Supply > 0) return supply < k.HoldsSupply - 1;
            return supply >= 1;
        }

        // ---- roads and trucks --------------------------------------------------

        /// <summary>The way between two neighbours: a truck's before a trail, and the shorter.</summary>
        public WarRoad Between(string a, string b) =>
            Roads.Where(r => r.A.Id == a && r.B.Id == b || r.A.Id == b && r.B.Id == a).OrderBy(r => r.Trucks ? 0 : 1).ThenBy(r => r.Length).FirstOrDefault();

        private WarRoad[] Along(string[] way)
        {
            if (way == null || way.Length < 2) return null;
            var all = new WarRoad[way.Length - 1];
            for (int i = 0; i < all.Length; i++)
                if ((all[i] = Between(way[i], way[i + 1])) == null) return null;
            return all;
        }

        /// <summary>Metres along its way now: as fast as trucks drive since we were last told.</summary>
        public double At(WarTruck t, double now)
        {
            double since = Math.Max(0, now - t.Told);
            double at = t.Row.At + (t.Row.State == WarTruckRow.Driving ? since * Rules.Truck.Speed : 0) + t.Off * Math.Max(0, 1 - since / Settle);
            return t.Way == null ? at : Math.Max(0, Math.Min(t.Length, at));
        }

        /// <summary>Where a truck is, and the way it goes; false for one on a way we do not have.</summary>
        public bool Spot(WarTruck t, double now, out Vec3 at, out Vec3 on)
        {
            at = on = default;
            if (t.Way == null) return false;
            double left = At(t, now);
            for (int i = 0; i < t.Way.Length; i++)
            {
                WarRoad r = t.Way[i];
                if (left > r.Length && i < t.Way.Length - 1) { left -= r.Length; continue; }
                bool forth = r.A.Id == t.Row.Way[i];
                (at, on) = r.Spot(forth ? left : r.Length - left);
                if (!forth) on = -on;
                return true;
            }
            return false;
        }

        /// <summary>Metres by road from one place to every other, for a truck.</summary>
        public Dictionary<string, double> RoadsFrom(string from)
        {
            var far = new Dictionary<string, double> { [from] = 0 };
            var done = new HashSet<string>();
            while (true)
            {
                string at = null;
                foreach (KeyValuePair<string, double> f in far) if (!done.Contains(f.Key) && (at == null || f.Value < far[at])) at = f.Key;
                if (at == null) return far;
                done.Add(at);
                foreach (WarRoad r in Roads)
                {
                    if (!r.Trucks || r.A.Id != at && r.B.Id != at) continue;
                    string to = r.A.Id == at ? r.B.Id : r.A.Id;
                    double d = far[at] + r.Length;
                    if (!far.TryGetValue(to, out double was) || d < was) far[to] = d;
                }
            }
        }

        // ---- who and where -----------------------------------------------------

        public Stance Toward(string faction) => Factions.Toward(Mine, faction, Me.With(faction));

        private double Metres(Vec3 a, Vec3 b) => Math.Atan2(Vec3.Cross(a, b).Length, Vec3.Dot(a, b)) * Datum;

        public double Metres(Vec3 at, WarPlace p) => Metres(at, p.Dir);

        /// <summary>The place one stands in, null for the open country.</summary>
        public WarPlace In(Vec3 at, double more = 0)
        {
            WarPlace best = null;
            foreach (WarPlace p in Places.Values)
                if (Metres(at, p.Dir) < p.Reach + more && (best == null || Metres(at, p.Dir) < Metres(at, best.Dir))) best = p;
            return best;
        }

        private string _in = "";
        private readonly Dictionary<string, double> _named = new Dictionary<string, double>();

        /// <summary>The place just come into, once; null otherwise. Standing on its border does not say it again and again.</summary>
        public WarPlace Entered(Vec3 at, double now)
        {
            if (_in != "" && Places.TryGetValue(_in, out WarPlace old) && Metres(at, old.Dir) < old.Reach + 40) return null;
            WarPlace p = In(at);
            _in = p?.Id ?? "";
            if (p == null || _named.TryGetValue(p.Id, out double when) && now - when < 90) return null;
            _named[p.Id] = now;
            return p;
        }

        /// <summary>Marks the small places within sight of here as found; the ids of the new ones.</summary>
        public List<string> Find(Vec3 at, double near = 140)
        {
            var found = new List<string>();
            foreach (SmallPlace s in Small)
                if (!s.Found && Metres(at, s.Dir) < near)
                {
                    s.Found = true;
                    found.Add(s.Id);
                }
            return found;
        }

        /// <summary>A mark of a place within reach of the feet, null for none.</summary>
        public WarPlace NearMark(string mark, Vec3 feet, double reach)
        {
            foreach (WarPlace p in Places.Values)
                if (p.Marks.TryGetValue(mark, out Vec3 at) && (at - feet).Length <= reach) return p;
            return null;
        }

        /// <summary>Whether a faction could take p: the server's rule (server/internal/war CanTake).</summary>
        public bool CanTake(WarPlace p, string faction)
        {
            if (p.Kind == WarPlace.Capital || !Factions.Is(faction) || p.Owner == faction) return false;
            foreach (WarRoad r in Roads)
            {
                WarPlace q = r.A == p ? r.B : r.B == p ? r.A : null;
                if (q != null && q.Owner == faction && q.Now.State != WarPlaceRow.Out) return true;
            }
            return false;
        }

        /// <summary>The bar of the capture point one stands at; false anywhere else.</summary>
        public bool Bar(Vec3 feet, out WarBar bar)
        {
            bar = default;
            WarPlace p = On ? NearMark("capture", feet, Rules.Capture.Radius) : null;
            if (p == null || !p.Known || p.Kind == WarPlace.Capital) return false; // nobody takes a capital
            bar = BarOf(p);
            return true;
        }

        public WarBar BarOf(WarPlace p)
        {
            string by = p.Now.By ?? "";
            var bar = new WarBar { Place = p, Of = by, Actor = "", Percent = p.Now.Bar, Why = "" };
            string[] here = (p.Now.Here ?? new Dictionary<string, int>()).Where(h => h.Value > 0).Select(h => h.Key).ToArray();
            BarPhase rest = p.Owner == "" ? BarPhase.Nobodys : BarPhase.Held;
            bool whole = p.Owner == "" ? p.Now.Bar <= 0 : by == p.Owner && p.Now.Bar >= 100;
            if (p.Kind == WarPlace.Capital) { bar.Phase = rest; bar.Why = "A capital cannot be taken"; }
            else if (here.Length > 1) bar.Phase = BarPhase.Contested;
            else if (here.Length == 0) { bar.Phase = whole || by == "" ? rest : BarPhase.Back; bar.Actor = p.Owner; }
            else
            {
                bar.Actor = here[0];
                if (bar.Actor == by && by != "") bar.Phase = p.Now.Bar >= 100 ? rest : by == p.Owner ? BarPhase.Back : BarPhase.Taking;
                else if (bar.Actor == p.Owner && bar.Actor != "") bar.Phase = BarPhase.Back;
                else if (by == "")
                {
                    bar.Phase = Factions.Is(bar.Actor) && CanTake(p, bar.Actor) ? BarPhase.Taking : rest;
                    if (bar.Actor == "" && Mine == "") bar.Why = "Join a faction to take it";
                }
                else bar.Phase = bar.Actor == "" || CanTake(p, bar.Actor) ? BarPhase.Clearing : rest;
                if (bar.Phase == rest && bar.Actor == Mine && Mine != "" && Mine != p.Owner) bar.Why = "None of your supplied places is next to it";
            }
            return bar;
        }

        /// <summary>Where a dead member may come back, the nearest first (docs/FRONTIER-WAR.md "Places").</summary>
        public List<WarPlace> Respawns(Vec3 body) =>
            Places.Values.Where(p => Mine != "" && p.Known && p.Owner == Mine && p.Now.State != WarPlaceRow.Out && !p.Now.Cut).OrderBy(p => Metres(body, p.Dir)).ToList();
    }
}
