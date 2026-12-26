// The supply war as a client keeps it (client/shared/Core/War*.cs, GlobeView.cs),
// on a small world of its own, with no engine.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Newtonsoft.Json;
using SpaceAdventure.Game;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

internal static partial class Program
{
    private const double WarDatum = 5000;

    /// <summary>C0 - C5 by road, C5 - X1 by track, X1 - L5 by road, C0 - L5 by a trail; 0.1 of a degree of the way is 8.7 m.</summary>
    private static WarState WarWorld()
    {
        const string plan = @"{""nodes"":[
            {""id"":""C0"",""type"":""capital"",""lon"":0,""lat"":0,""owner"":""compact"",""name"":""Tidemark""},
            {""id"":""C5"",""type"":""depot"",""lon"":10,""lat"":0,""owner"":""compact"",""name"":""Fifthwater""},
            {""id"":""X1"",""type"":""front"",""lon"":20,""lat"":0,""owner"":"""",""name"":""Stillwater""},
            {""id"":""L5"",""type"":""outpost"",""lon"":30,""lat"":0,""owner"":""league"",""name"":""Ember Post""}],
          ""sites"":[{""id"":""s1"",""type"":""cave"",""lon"":2,""lat"":0,""label"":""Low Cave""}],
          ""ways"":[
            {""id"":""C0-C5"",""kind"":""road"",""line"":[0,0,0, 4,3,0, 10,0,0]},
            {""id"":""C5-X1"",""kind"":""track"",""line"":[10,0,0, 20,0,0]},
            {""id"":""L5-X1"",""kind"":""road"",""line"":[30,0,0, 20,0,0]},
            {""id"":""C0-L5"",""kind"":""trail"",""line"":[0,0,0, 15,20,0, 30,0,0]},
            {""id"":""lane7"",""kind"":""lane"",""line"":[0,0,0, 1,0,0]}]}";
        return new WarState(JsonConvert.DeserializeObject<WorldPack.Plan>(plan), WarDatum);
    }

    private static WarMsg War(string json) => WarMsg.Read(new WireReader(Encoding.UTF8.GetBytes(json)));

    private const string WarFull = @"{""full"":true,
        ""rules"":{""kinds"":{
            ""capital"":{""pays"":1,""pays_raw"":1.5,""supply"":30,""holds_supply"":600,""holds_raw"":600},
            ""depot"":{""pays"":1.2,""uses"":4,""holds_supply"":400},
            ""outpost"":{""pays"":1.6,""uses"":10,""holds_supply"":80},
            ""front"":{""pays"":1.8,""uses"":12,""holds_supply"":80}},
          ""price"":{""supply"":12,""raw"":7,""fee"":0.1},""supplied"":0.25,""truck"":{""speed"":10},""capture"":{""radius"":12,""seconds"":60},""draw"":[""vehicle.rover""]},
        ""places"":{
            ""C0"":{""owner"":""compact"",""bar"":100,""by"":""compact"",""supply"":360,""raw"":10,""state"":""supplied"",""marks"":{""recruit"":[0,5000,0]}},
            ""C5"":{""owner"":""compact"",""bar"":100,""by"":""compact"",""supply"":200,""state"":""supplied""},
            ""X1"":{""owner"":"""",""supply"":20,""state"":""supplied"",""marks"":{""capture"":[0,5000,100],""counter"":[0,5000,140]}},
            ""L5"":{""owner"":""league"",""bar"":100,""by"":""league"",""supply"":0,""state"":""out"",""cut"":true},
            ""Z9"":{""owner"":""league""}},
        ""trucks"":[{""id"":7,""faction"":""compact"",""from"":""C5"",""to"":""C0"",""way"":[""C5"",""C0""],""at"":100,""good"":""supply"",""cases"":20,""state"":""driving""}]}";

    private static void WarChecks()
    {
        bool Near(double a, double b, double by = 1e-6) => Math.Abs(a - b) < by;
        WarState w = WarWorld();
        Check("war: no war before the server says so", !w.On && w.Places.Count == 4 && w.Roads.Count == 4 && w.Small.Length == 1);
        w.Apply(War(WarFull), 100);
        Check("war: a full message, and a place we do not have is passed over", w.On && w.Places["C5"].Known && w.Places["C5"].Now.Supply == 200 && !w.Places.ContainsKey("Z9"));

        // Trucks: at their speed between two messages, over the line of the road, no further than its end.
        WarTruck t = w.Trucks.Single();
        WarRoad road = w.Between("C0", "C5");
        Check("war: a truck drives between two messages", Near(w.At(t, 100), 100) && Near(w.At(t, 103), 130));
        Check("war: and not past its end", Near(w.At(t, 100000), road.Length) && Near(w.At(t, 50), 100));
        w.Spot(t, 100, out Vec3 at, out Vec3 on);
        (Vec3 same, Vec3 _) = road.Spot(road.Length - 100);
        Check("war: driven against the line's direction it is as far from the other end, and faces that way",
            (at - same).Length < 1e-12 && Vec3.Dot(on, w.Places["C0"].Dir - at) > 0);
        w.Apply(War(@"{""trucks"":[{""id"":7,""faction"":""compact"",""way"":[""C5"",""C0""],""at"":120,""state"":""driving""}]}"), 103);
        t = w.Trucks.Single();
        Check("war: a small correction is eased in", Near(w.At(t, 103), 130) && w.At(t, 103.6) > 126 && Near(w.At(t, 105), 140));
        w.Apply(War(@"{""trucks"":[{""id"":7,""faction"":""compact"",""way"":[""C5"",""C0""],""at"":400,""state"":""stopped""}]}"), 105);
        Check("war: a big one is shown at once, and a stopped truck stands", Near(w.At(w.Trucks.Single(), 105), 400) && Near(w.At(w.Trucks.Single(), 200), 400));
        w.Apply(War(@"{""trucks"":[{""id"":8,""way"":[""C5"",""Q1""],""at"":4,""state"":""driving""}],""gone"":[7]}"), 106);
        Check("war: one that is gone is gone, one on a way we do not know is nowhere", w.Trucks.Single().Row.Id == 8 && !w.Spot(w.Trucks.Single(), 106, out _, out _));
        Check("war: a truck does not take the trail", w.RoadsFrom("C0")["L5"] > w.Between("C0", "C5").Length + w.Between("C5", "X1").Length && w.Between("C0", "L5").Kind == "trail");

        // Marks stay when only the numbers change.
        w.Apply(War(@"{""places"":{""X1"":{""owner"":"""",""bar"":40,""by"":""compact"",""supply"":20,""state"":""supplied"",""here"":{""compact"":2}}}}"), 107);
        var point = new Vec3(0, 5000, 90);
        w.Apply(War(@"{""places"":{""X1"":{""bar"":40,""by"":""compact"",""supply"":20,""state"":""supplied""}}}"), 107);
        Check("war: who stands there outlives a change that does not name them", w.Places["X1"].Now.Here?["compact"] == 2);
        Check("war: marks outlive a change", w.Bar(point, out WarBar bar) && bar.Phase == BarPhase.Taking && bar.Actor == "compact" && bar.Percent == 40);
        Check("war: past the radius there is no bar", !w.Bar(new Vec3(0, 5000, 80), out _));

        // The words of the bar.
        WarBar Bar(string place)
        {
            w.Apply(War(@"{""places"":{""X1"":" + place + "}}"), 108);
            return w.BarOf(w.Places["X1"]);
        }
        Check("war: two there, contested", Bar(@"{""bar"":40,""by"":""compact"",""here"":{""compact"":2,""league"":1}}").Phase == BarPhase.Contested);
        Check("war: nobody there, it goes back", Bar(@"{""bar"":40,""by"":""compact"",""here"":{}}").Phase == BarPhase.Back && Bar(@"{""bar"":0}").Phase == BarPhase.Nobodys);
        Check("war: held", Bar(@"{""owner"":""compact"",""bar"":100,""by"":""compact"",""here"":{""compact"":1}}").Phase == BarPhase.Held);
        Check("war: guests bring it down", Bar(@"{""owner"":""compact"",""bar"":70,""by"":""compact"",""here"":{"""":1}}").Phase == BarPhase.Clearing);
        Check("war: its owner brings it back", Bar(@"{""owner"":""compact"",""bar"":70,""by"":""compact"",""here"":{""compact"":1}}").Phase == BarPhase.Back
            && Bar(@"{""owner"":""compact"",""bar"":30,""by"":""league"",""here"":{""compact"":1}}").Phase == BarPhase.Back);
        Check("war: a guest at nobody's place is told to join", Bar(@"{""here"":{"""":1}}") is WarBar guest && guest.Phase == BarPhase.Nobodys && guest.Why != "");
        w.Apply(new WarStanding { Faction = "league", Standing = new Dictionary<string, int> { ["compact"] = -30 } });
        Check("war: who holds nothing supplied beside it is told so", Bar(@"{""here"":{""league"":1}}") is WarBar no && no.Phase == BarPhase.Nobodys && no.Why != "" && !w.CanTake(w.Places["X1"], "league"));
        Check("war: a capital is nobody's to take", !w.CanTake(w.Places["C0"], "league") && w.CanTake(w.Places["X1"], "compact"));

        // Friends.
        Check("war: sides", Factions.Toward("league", "league") == Stance.Friend && Factions.Toward("league", "compact") == Stance.Enemy && Factions.Toward("", "compact") == Stance.Neutral
            && Factions.Toward("", "compact", -26) == Stance.Enemy && Factions.Toward("", "raider") == Stance.Enemy && Factions.Toward("league", "") == Stance.Neutral);
        Check("war: whose somebody is", Factions.OfNpc("npc.compact.guard") == "compact" && Factions.OfNpc("npc.raider.gunner") == "raider" && Factions.OfNpc("npc.haven.mira") == "" && Factions.OfNpc("npc.guard") == "" && Factions.OfNpc(null) == "");

        // Where one is.
        Vec3 Lon(double lon) => WorldPack.Dir(lon, 0);
        Check("war: come into a place, once", w.Entered(Lon(20), 200)?.Id == "X1" && w.Entered(Lon(20), 201) == null);
        Check("war: its border does not say it again", w.Entered(Lon(20 + 160 / (WarDatum * Math.PI / 180)), 202) == null && w.Entered(Lon(20), 203) == null);
        Check("war: nor going out and in at once, but later", w.Entered(Lon(25), 204) == null && w.Entered(Lon(20), 205) == null && w.Entered(Lon(25), 300) == null && w.Entered(Lon(20), 301)?.Id == "X1");
        Check("war: a small place is found when near", w.Find(Lon(9)).Count == 0 && w.Find(Lon(2.5)).Single() == "s1" && w.Find(Lon(2.5)).Count == 0);

        // Money: the sums of server/internal/war (TestTrade has the same).
        w = WarWorld();
        w.Apply(War(WarFull), 0);
        WarPlace c5 = w.Places["C5"], x1 = w.Places["X1"], c0 = w.Places["C0"];
        Check("war: a price by how full it is", Near(WarMarket.Price(w.Rules, c5, "supply", 200), 12 * 1.2 * 1.25) && Near(WarMarket.Price(w.Rules, c5, "supply", 400), 12 * 1.2 * .5) && WarMarket.Price(w.Rules, c5, "raw", 0) == 0);
        (int many, int cost) = WarMarket.Quote(w.Rules, c5, "supply", 1000);
        Check("war: its last quarter is not for sale", many == 100 && cost > 0, many + " for " + cost);
        Check("war: it takes no more than it holds", WarMarket.Quote(w.Rules, x1, "supply", -100).Cases == -60);
        Check("war: there and back always loses", WarMarket.Quote(w.Rules, c5, "supply", 10).Credits > -WarMarket.Quote(w.Rules, c5, "supply", -10).Credits);
        Check("war: nobody's counter serves nobody, another's only guests", !WarMarket.Serves(x1, "") && WarMarket.Serves(c5, "") && !WarMarket.Serves(c5, "league"));
        List<WarMarket.Offer> best = WarMarket.Elsewhere(w, c0, "supply", 10);
        Check("war: where a load brings most", best.Count == 2 && best[0].Place.Id == "L5" && best[0].Credits > best[1].Credits && best[1].Place == c5);
        w.Apply(new WarStanding { Faction = "compact" });
        Check("war: and not at an enemy's", WarMarket.Elsewhere(w, c0, "supply", 10).Single().Place == c5);
        Check("war: how long it lasts", Near(WarMarket.Lasts(w.Rules, c5), 50) && double.IsInfinity(WarMarket.Lasts(w.Rules, c0)));
        Check("war: respawning at one's own, the nearest first", string.Join(" ", w.Respawns(Lon(9)).Select(p => p.Id)) == "C5 C0");

        FeedChecks(w, Lon);
        GlobeChecks();
        PackChecks();
        CargoChecks();
    }

    private static void FeedChecks(WarState w, Func<double, Vec3> lon)
    {
        WarNews News(string kind, string place, string by, string from = "") => new WarNews { Kind = kind, Place = place, By = by, From = from };
        var feed = new WarFeed();
        feed.Add(w, News("delivered", "C5", "compact"), lon(20), 0);
        Check("feed: a truck far off is only in the log", feed.Now(0, out _) == null && feed.Log.Count == 1);
        feed.Add(w, News("short", "C5", "compact"), lon(10), 1);
        feed.Add(w, News("taken", "X1", "league"), lon(10), 1);
        Check("feed: the most important first", feed.Now(1, out _)?.Text == "The League has taken Stillwater");
        Check("feed: one after the other", feed.Now(2, out double since)?.News.Kind == "taken" && since == 1 && feed.Now(8, out _)?.News.Kind == "short" && feed.Now(16, out _) == null);
        feed.Add(w, News("attacked", "C5", "compact", "league"), lon(10), 20);
        feed.Add(w, News("attacked", "C5", "compact", "league"), lon(10), 21);
        Check("feed: the same is not said twice", feed.Now(21, out _)?.Side == Stance.Enemy && feed.Now(30, out _) == null && feed.Log.Count == 5);
        feed.Add(w, News("attacked", "C5", "compact", "league"), lon(10), 200);
        feed.Add(w, News("taken", "C5", "league", "compact"), lon(10), 200);
        Check("feed: taken ends the attack", feed.Now(200, out _)?.News.Kind == "taken" && feed.Now(210, out _) == null);
        for (int i = 0; i < 100; i++) feed.Add(w, News("taken", "C5", "league", "compact"), lon(10), 300);
        int shown = 0;
        for (double now = 300; feed.Now(now, out _) != null; now += WarFeed.Shows) shown++;
        Check("feed: never a long queue, never an endless log", shown <= 3 && feed.Log.Count == 40, shown + " shown, " + feed.Log.Count + " kept");
        feed.Add(w, News("taken", "nowhere", "league"), lon(10), 400);
        Check("feed: a place we do not know says nothing", feed.Now(400, out _) == null);
    }

    private static void GlobeChecks()
    {
        const double r = 5000;
        var here = new GlobeView(new Vec3(0, 1, 0), r);
        (double x, double y) = here.To(WorldPack.Dir(10, 0));
        Check("globe: longitude grows to the left, for east is on the right hand", Math.Abs(x + r * 10 * Math.PI / 180) < 1e-6 && Math.Abs(y) < 1e-6);
        (x, y) = here.To(WorldPack.Dir(0, 10));
        Check("globe: north is up", Math.Abs(x) < 1e-6 && Math.Abs(y - r * 10 * Math.PI / 180) < 1e-6);
        bool hand = true, compass = true;
        foreach (double lat in new[] { -40.0, 0, 55 })
        {
            Vec3 at = WorldPack.Dir(70, lat) * r;
            var map = new GlobeView(at, r);
            for (int turn = 0; turn < 360; turn += 30)
            {
                double a = turn * Math.PI / 180;
                Vec3 facing = map.North * Math.Cos(a) + map.East * Math.Sin(a);
                (double fx, double fy) = map.To(at + facing * 20);
                (double rx, double ry) = map.To(at + Vec3.Cross(facing, at.Normalized()) * 20);
                hand &= Math.Abs(rx - fy) < .01 && Math.Abs(ry + fx) < .01; // a quarter turn clockwise on paper
                (double north, double east, _, _) = Bearing.Cardinals(at, facing);
                compass &= Math.Abs(Math.Sin(north + a)) < 1e-6 && Math.Cos(north + a) > 0 && Math.Abs(Math.Sin(east + a - Math.PI / 2)) < 1e-6 && Math.Cos(east + a - Math.PI / 2) > 0;
            }
        }
        Check("globe: what is at a player's right hand is right of the arrow", hand);
        Check("globe: the compass and the map say the same north and east", compass);
        double seam = 0;
        foreach (double middle in new[] { 180.0, -170, 150, 60 }) // over longitude 180, wherever the map is turned to
        {
            var map = new GlobeView(WorldPack.Dir(middle, 5), r);
            for (double lon = 170; lon < 190; lon += .01)
            {
                (double ax, double ay) = map.To(WorldPack.Dir(lon > 180 ? lon - 360 : lon, 0));
                (double bx, double by) = map.To(WorldPack.Dir(lon + .01 > 180 ? lon + .01 - 360 : lon + .01, 0));
                seam = Math.Max(seam, Math.Sqrt((ax - bx) * (ax - bx) + (ay - by) * (ay - by)));
            }
        }
        Check("globe: no line over the whole map at longitude 180", seam < 5, F(seam) + " m for .87 m");
        double worst = 0, off = 0;
        var random = new Random(7);
        for (int i = 0; i < 2000; i++)
        {
            Vec3 Any() => new Vec3(random.NextDouble() - .5, random.NextDouble() - .5, random.NextDouble() - .5).Normalized();
            var view = new GlobeView(Any(), r);
            Vec3 d = Any();
            (x, y) = view.To(d);
            worst = Math.Max(worst, (view.From(x, y) - d).Length);
            off = Math.Max(off, Math.Abs(Math.Sqrt(x * x + y * y) - r * Math.Acos(Math.Max(-1, Math.Min(1, Vec3.Dot(view.Middle, d))))));
        }
        Check("globe: there and back is the same spot", worst < 1e-6, F(worst));
        Check("globe: distances from the middle are true", off < 1e-3, F(off));
        GlobeView moved = here.Moved(1000, 0);
        (x, y) = moved.To(here.Middle);
        Check("globe: dragged, what was in the middle is as far to the side", Math.Abs(x + 1000) < 1e-6 && Math.Abs(y) < 1e-6);
        Check("globe: the far side is not smeared over the edge", !here.Shows(new Vec3(0, -1, 0)) && here.OtherSide.Shows(new Vec3(0, -1, 0)) && here.Shows(WorldPack.Dir(140, 0)));
        foreach (Vec3 pole in new[] { new Vec3(0, 0, 1), new Vec3(0, 0, -1), new Vec3(1e-12, 0, 1) })
        {
            var top = new GlobeView(pole, r);
            Check("globe: at a pole there is still an up", Math.Abs(top.North.Length - 1) < 1e-9 && Math.Abs(top.East.Length - 1) < 1e-9 && top.Shows(pole));
        }
    }

    /// <summary>With SA_PLAN=the plan of a real pack: every place has its ways, and a truck its place on each.</summary>
    /// <summary>The slots of the two cargo ships of the home leg lie in their holds, apart from each other (docs/INTERPLANETARY.md).</summary>
    private static void CargoChecks()
    {
        foreach (var (mover, slots, half, stern, bow) in new[] { ("lift", 3, 8.0, -22.0, 12.0), ("carrier", 24, 12.0, -72.0, 72.0) })
        {
            var at = new List<(double X, double Z)>();
            for (char p = 'A'; p <= 'I'; p++)
                foreach (string n in new[] { "1", "2", "3", "4" })
                    if (CargoHold.Place(mover, p + n, out double x, out double z)) at.Add((x, z));
            bool inside = at.All(s => Math.Abs(s.X) + 1.2 <= half && s.Z - .9 >= stern && s.Z + .9 <= bow && (mover == "lift" || Math.Abs(s.Z) > 8));
            Check("cargo: " + mover + " has " + slots + " slots, in the hold and apart", at.Count == slots && inside && at.Distinct().Count() == slots, at.Count.ToString());
        }
        Check("cargo: a heavy piece lies in the middle, and no slot is no place", CargoHold.Place("lift", "A", out _, out double mid) && mid == -5 && !CargoHold.Place("lift", "B", out _, out _) &&
            CargoHold.Place("carrier", "B", out _, out double aft) && aft == -64 && !CargoHold.Place("carrier", "", out _, out _) && !CargoHold.Place("truck", "A1", out _, out _));
        var book = new LotBook();
        LotRow Lot(string id, string state) => new LotRow { Id = id, State = state };
        book.Apply(new LotsMsg { Full = true, Lots = new() { Lot("b", "lift"), Lot("a", "lift"), Lot("c", "home") } });
        book.Apply(new LotsMsg { Lots = new() { Lot("a", "origin") }, Gone = new() { "c" } });
        Check("cargo: what changed changes, what is gone is gone", string.Join(",", book.At("lift").Select(l => l.Id)) == "b" && book.At("origin").Count() == 1 && book.Count == 2 && book.Turn == 2);
        book.Apply(new LotsMsg { Full = true });
        Check("cargo: a full message starts anew", book.Count == 0);

        var shelf = new LotShelf(3);
        shelf.Keep(new[] { "a", "b", "c", "d" });
        IReadOnlyDictionary<string, int> kept = shelf.Keep(new[] { "b", "c", "d" });
        Check("cargo: a lot keeps its place while others go, and a new one takes the free one", kept.Count == 3 && kept["b"] == 1 && kept["c"] == 2 && kept["d"] == 0, string.Join(" ", kept));
        Check("cargo: a lot is shown in its own faction's yard, pier and ships only", CargoHold.IsOf(new LotRow { Depot = "C5" }, CargoHold.SideOf("ship.lift.rivet")) &&
            CargoHold.IsOf(new LotRow { Depot = "L0" }, CargoHold.SideOf("cinderbank")) && !CargoHold.IsOf(new LotRow { Depot = "C5" }, CargoHold.SideOf("ilex")) &&
            !CargoHold.IsOf(new LotRow { Depot = "" }, CargoHold.SideOf("haven")) && !CargoHold.IsOf(new LotRow { Depot = "C5" }, CargoHold.SideOf(null)));
        var yard = Enumerable.Range(0, CargoStop.Yard).Select(CargoStop.InYard).ToList();
        Check("cargo: the places of a yard lie in the hall, a pallet apart", yard.All(y => Math.Abs(y.X) < 35.4 && y.Z > -16.6 && y.Z < 12) &&
            yard.All(a => yard.All(c => a == c || a.X != c.X || Math.Abs(a.Z - c.Z) > 2.4 || Math.Abs(a.Y - c.Y) > 1.6)));
        foreach (double axis in new[] { 124.0, -140 })
        {
            var pier = CargoStop.Banks.SelectMany(k => Enumerable.Range(0, CargoStop.Bank).Select(n => CargoStop.OnPier(axis, k, n))).ToList();
            Check("cargo: the places of the pier at " + axis + " are apart, out of the lane, away from the station", pier.Distinct().Count() == 24 && pier.All(q => Math.Abs(q.X) >= Math.Abs(axis) + 14 && q.Z < -46 && q.Z > -128)
                && Math.Abs(CargoStop.Heavy(axis).X) == Math.Abs(axis) - 20);
        }
    }

    private static void PackChecks()
    {
        string file = Environment.GetEnvironmentVariable("SA_PLAN");
        if (string.IsNullOrEmpty(file)) return;
        var w = new WarState(JsonConvert.DeserializeObject<WorldPack.Plan>(File.ReadAllText(file)), WarDatum);
        Check("war: the planet's 42 places and 78 ways", w.Places.Count == 42 && w.Roads.Count == 78, w.Places.Count + ", " + w.Roads.Count);
        Dictionary<string, double> far = w.RoadsFrom("C0");
        Check("war: trucks could reach every place", far.Count == 42, string.Join(" ", w.Places.Keys.Where(k => !far.ContainsKey(k))));
        double ends = w.Roads.Max(r => Math.Max(w.Metres(r.Line[0], r.A), w.Metres(r.Line[r.Line.Length - 1], r.B)));
        Check("war: a way starts and ends at its places", ends < 400, F(ends) + " m");
        foreach (string[] over in new[] { new[] { "L10", "Y1", "A9" }, new[] { "A9", "Y1", "L10" } }) // over longitude 180
        {
            w.Apply(new WarMsg { Full = true, Places = new(), Trucks = new() { new WarTruckRow { Id = 7, From = over[0], To = over[2], Way = over, State = WarTruckRow.Driving, Good = "supply", Cases = 20 } } }, 0);
            WarTruck t = w.Trucks.SingleOrDefault();
            double step = 0, bend = 0, drawn = 0;
            int icons = w.Trucks.Count();
            Vec3 was = default, look = default;
            bool ok = t != null;
            for (double now = 0; ok && now < t.Length / w.Rules.Truck.Speed; now += .5)
            {
                ok = w.Spot(t, now, out Vec3 at, out Vec3 on);
                if (now > 0)
                {
                    step = Math.Max(step, (at - was).Length * WarDatum);
                    bend = Math.Max(bend, Math.Acos(Math.Max(-1, Math.Min(1, Vec3.Dot(on.Normalized(), look.Normalized())))) * 180 / Math.PI);
                    foreach (string from in over)
                    {
                        var map = new GlobeView(w.Places[from].Dir, WarDatum);
                        (double ax, double ay) = map.To(was);
                        (double bx, double by) = map.To(at);
                        drawn = Math.Max(drawn, Math.Sqrt((ax - bx) * (ax - bx) + (ay - by) * (ay - by)));
                    }
                }
                (was, look) = (at, on);
            }
            Check("war: a truck " + string.Join("-", over) + " goes on over longitude 180, on the ground and on the map", ok && icons == 1 && step < 6 && drawn < 7,
                F(step) + " m a step, " + F(drawn) + " m on the map, " + F(bend) + " degrees at most");
        }
        double closest = double.MaxValue;
        foreach (WarPlace a in w.Places.Values) foreach (WarPlace b in w.Places.Values) if (a != b) closest = Math.Min(closest, w.Metres(a.Dir, b) - a.Reach - b.Reach);
        Check("war: no two places overlap", closest > 0, F(closest) + " m between");
    }
}
