// #155 the gunsmith SWAP's continuation (client/shared/Core/GunsmithSwap.cs)
// and #156 LINK MY VEHICLE's pick (client/shared/Core/VehicleLink.cs),
// driven reply by reply / case by case with no engine.

using System;
using System.Collections.Generic;
using System.Linq;
using SpaceAdventure.Game;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

internal static partial class Program
{
    private static void GunsmithSwapChecks()
    {
        const long gunA = 101, gunB = 202, scope = 900;
        // The happy path: only the strip's own reply moves it on; the fit names the recorded gun.
        var s = new GunsmithSwap();
        Check("swap: begins idle, a begin records gun / slot / part", !s.Pending && s.Begin(7, Op.Mod, gunA, "optic", scope)
            && s.Pending && s.State == GunsmithSwap.Step.Stripping && s.Weapon == gunA && s.Slot == "optic" && s.Replacement == scope);
        Check("swap: a second begin while one runs is refused, the first kept", !s.Begin(8, Op.Mod, gunB, "optic", 901) && s.Weapon == gunA && s.Seq == 7);
        Check("swap: an ammo reply in between is unrelated (same seq, other opcode)", s.OnReply(7, Op.Ammo, true) == GunsmithSwap.Outcome.Unrelated && s.State == GunsmithSwap.Step.Stripping);
        Check("swap: another mod reply in between is unrelated (other seq)", s.OnReply(6, Op.Mod, true) == GunsmithSwap.Outcome.Unrelated
            && s.OnReply(8, Op.Mod, false) == GunsmithSwap.Outcome.Unrelated && s.State == GunsmithSwap.Step.Stripping);
        // A slow reply: many frames, many unrelated replies, then the strip lands.
        for (ushort q = 20; q < 40; q++) s.OnReply(q, q % 2 == 0 ? Op.Ammo : Op.Mod, q % 3 == 0);
        Check("swap: a slow strip is still waited for after 20 unrelated replies", s.State == GunsmithSwap.Step.Stripping && s.Seq == 7);
        Check("swap: the strip's success says fit next, for the recorded gun A (not whatever is on screen)",
            s.OnReply(7, Op.Mod, true) == GunsmithSwap.Outcome.FitNext && s.Weapon == gunA && s.Slot == "optic" && s.Replacement == scope);
        s.Fitting(41);
        Check("swap: the fit is out under its own seq", s.State == GunsmithSwap.Step.Fitting && s.Seq == 41);
        Check("swap: the strip's seq no longer moves it", s.OnReply(7, Op.Mod, true) == GunsmithSwap.Outcome.Unrelated && s.Pending);
        Check("swap: the fit's ammo-opcode twin is unrelated", s.OnReply(41, Op.Ammo, false) == GunsmithSwap.Outcome.Unrelated && s.Pending);
        Check("swap: the fit's success ends it", s.OnReply(41, Op.Mod, true) == GunsmithSwap.Outcome.Swapped && !s.Pending && s.Weapon == 0);
        Check("swap: idle, every reply is unrelated", s.OnReply(41, Op.Mod, true) == GunsmithSwap.Outcome.Unrelated);

        // A refused strip: nothing changed, over.
        var r = new GunsmithSwap();
        r.Begin(50, Op.Mod, gunA, "muzzle", scope);
        Check("swap: a refused strip (bag_full) ends it with nothing changed", r.OnReply(50, Op.Mod, false) == GunsmithSwap.Outcome.StripRefused && !r.Pending);
        // A rejected fit: the partial result.
        var f = new GunsmithSwap();
        f.Begin(60, Op.Mod, gunA, "optic", scope);
        f.OnReply(60, Op.Mod, true);
        f.Fitting(61);
        Check("swap: a rejected fit is FitRefused (old part off, new not fitted), over", f.OnReply(61, Op.Mod, false) == GunsmithSwap.Outcome.FitRefused && !f.Pending);
        // The fit cannot continue (gun or part gone): Clear forgets it; a late reply is then unrelated.
        var g = new GunsmithSwap();
        g.Begin(70, Op.Mod, gunA, "optic", scope);
        g.OnReply(70, Op.Mod, true);
        g.Clear();
        Check("swap: abandoned after the strip, nothing pending, a late reply unrelated", !g.Pending && g.OnReply(70, Op.Mod, true) == GunsmithSwap.Outcome.Unrelated);
        // Disconnect mid-strip: Clear; a new swap can start.
        var d = new GunsmithSwap();
        d.Begin(80, Op.Mod, gunA, "optic", scope);
        d.Clear();
        Check("swap: a lost link clears it and a new swap may begin", !d.Pending && d.Begin(81, Op.Mod, gunB, "optic", scope) && d.Weapon == gunB);
        Check("swap: a begin needs a gun, a slot and a part", !new GunsmithSwap().Begin(1, Op.Mod, 0, "optic", 1)
            && !new GunsmithSwap().Begin(1, Op.Mod, 1, "", 1) && !new GunsmithSwap().Begin(1, Op.Mod, 1, "optic", 0));
    }

    private static void VehicleLinkChecks()
    {
        Defs d;
        try { d = LoadItems(null); }
        catch (System.Exception e) { Check("link: items.json loads", false, e.Message); return; }
        string rows = System.IO.File.ReadAllText(System.IO.Path.Combine(System.IO.Path.GetDirectoryName(FindItems()), "vehicles.json"));
        d.Vehicles = Newtonsoft.Json.JsonConvert.DeserializeObject<Defs>(rows).Vehicles;
        VehicleDef rover = d.Vehicle("vehicle.rover"), ship = d.Vehicle("ship.v1");
        Check("vehicles: the rover and the ship are rows, the ship with one seat and a rover's hold", rover?.Cargo == 400 && ship?.Cargo == 400
            && rover.Seats.Count == 2 && ship.Seats.Count == 1 && rover.Moves == "ground" && ship.Moves == "air");
        Check("vehicles: a seat's eye is its row's, and one that is not there does not throw",
            rover.Eye(2).Equals(new Vec3(-0.32, 1.68, 0.20)) && ship.Eye(1).Equals(new Vec3(0, 2.15, 0.85)) && rover.Eye(9).Y == 1.6);
        Check("vehicles: the ship's hull is five spheres, two of them in the wings, and a box round its body", ship.Spheres.Length == 5
            && ship.Spheres[0].R == 1.25 && ship.Spheres[3].Off.Equals(new Vec3(2.40, 1.30, -2.40))
            && ship.Collider(new Vec3(0, 150, 0), Quat.Identity, out var box) && box.Half.Equals(new Vec3(0.90, 1.25, 4.40)) && box.Center.Y == 151.25);
        const bool me = true, no = false;
        const float reach = 6f;
        VehicleLink.Candidate C(uint id, ushort t, bool mine, float m) => new VehicleLink.Candidate(id, t, t == EntityType.Ship ? "ship.v1" : "vehicle.rover", mine, m);
        string why;
        uint got = VehicleLink.Pick(d, new[] { C(1, EntityType.Vehicle, no, 2), C(2, EntityType.Vehicle, me, 4) }, reach, out why);
        Check("link: a shared rover at 2 m and my hauler at 4 m -> my hauler", got == 2 && why == "", $"{got} '{why}'");
        got = VehicleLink.Pick(d, new[] { C(1, EntityType.Vehicle, no, 2), C(2, EntityType.Ship, me, 4) }, reach, out why);
        Check("link: someone else's rover at 2 m and my ship at 4 m -> my ship", got == 2 && why == "", $"{got} '{why}'");
        got = VehicleLink.Pick(d, new[] { C(1, EntityType.Vehicle, no, 2), C(3, EntityType.Vehicle, no, 3) }, reach, out why);
        Check("link: only shared / foreign vehicles near -> none, and says why", got == 0 && why.Contains("shared or someone else's"), $"{got} '{why}'");
        got = VehicleLink.Pick(d, new[] { C(1, EntityType.Vehicle, no, 2), C(2, EntityType.Vehicle, me, 6.5f) }, reach, out why);
        Check("link: my vehicle beyond reach (6.5 m) -> none, says how far", got == 0 && why.Contains("6.5 m away") && why.Contains("within 6 m"), $"{got} '{why}'");
        got = VehicleLink.Pick(d, new[] { C(2, EntityType.Vehicle, me, 6f) }, reach, out why);
        Check("link: my vehicle at exactly 6 m is in reach (server: > reach is out_of_range)", got == 2, $"{got} '{why}'");
        got = VehicleLink.Pick(d, new[] { C(2, EntityType.Vehicle, me, 5), C(4, EntityType.Ship, me, 3) }, reach, out why);
        Check("link: two of mine in reach -> the nearer", got == 4, $"{got}");
        got = VehicleLink.Pick(d, new[] { C(5, EntityType.Structure, me, 1), C(6, EntityType.Player, me, 1) }, reach, out why);
        Check("link: chests and players are not vehicles", got == 0 && why == "no vehicle of yours within 6 m", $"{got} '{why}'");
        var noCargo = new Defs { Vehicles = new List<VehicleDef> { new VehicleDef { Id = "vehicle.rover" } } };
        got = VehicleLink.Pick(noCargo, new[] { C(2, EntityType.Vehicle, me, 3) }, reach, out why);
        Check("link: my vehicle without a cargo hold -> none (server: wrong_station)", got == 0 && why.Contains("no cargo hold"), $"{got} '{why}'");
    }

    // #336: whose a vehicle is, what its prompt says and which seat a press asks
    // for (docs/VEHICLES.md "Who may do what"); our own list and its events.
    private static void VehicleRuleChecks()
    {
        // No player's ship has three seats now; the rule still holds for one that will.
        var ship = new VehicleDef { Id = "ship.crewed", Name = "Crewed Ship", Moves = "air", Cargo = 1500, Seats = { new VehicleDef.SeatDef(), new VehicleDef.SeatDef(), new VehicleDef.SeatDef() } };
        var rover = new VehicleDef { Id = "vehicle.rover", Name = "Rover", Moves = "ground", Cargo = 400, Seats = { new VehicleDef.SeatDef(), new VehicleDef.SeatDef() } };
        VehicleSight At(VehicleDef d, Whose w, bool safe, params (int seat, string who)[] seated) => new VehicleSight
            { Def = d, Whose = w, Owner = w == Whose.Mine ? "Nova" : w is Whose.Party or Whose.Theirs ? "Ada" : "", Safe = safe, Seated = Enumerable.ToDictionary(seated, p => p.seat, p => p.who) };
        void Says(string what, VehicleSight s, ushort seat, string line)
        {
            string got = VehicleRules.Prompt("F", s);
            Check("vehicle prompt: " + what, got == line && s.Enter == seat, $"seat {s.Enter} '{got}'");
        }
        Says("ours", At(ship, Whose.Mine, true), 1, "F  ·  fly  ·  hold for your cargo hold");
        Says("a party member's", At(rover, Whose.Party, true), 1, "F  ·  drive (Ada's, your party)  ·  hold for its cargo hold");
        Says("somebody's in a safe zone: a seat, no hold", At(ship, Whose.Theirs, true), 2, "F  ·  ride along (Ada's)");
        Says("somebody's outside of one: stealing, and it says so", At(ship, Whose.Theirs, false), 1, "F  ·  STEAL (Ada's)  ·  hold for its cargo hold");
        Says("the owner at the controls: only a seat", At(ship, Whose.Theirs, false, (1, "Ada")), 2, "F  ·  ride along (Ada's)  ·  hold for its cargo hold");
        Says("somebody else at the controls", At(ship, Whose.Theirs, true, (1, "Bo"), (2, "Cy")), 3, "F  ·  ride along with Bo (Ada's)");
        Says("full", At(rover, Whose.Theirs, true, (1, "Ada"), (2, "Cy")), 0, "no free seat (Ada's)");
        var single = new VehicleDef { Id = "vehicle.buggy", Name = "Buggy", Moves = "ground", Cargo = 150, Seats = { new VehicleDef.SeatDef() } };
        Says("somebody's empty one-seater in a safe zone: free, but not ours to take", At(single, Whose.Theirs, true), 0, "only Ada and their party can drive it here");
        Says("the same for a rover with its other seat taken", At(rover, Whose.Theirs, true, (2, "Cy")), 0, "only Ada and their party can drive it here");
        Says("a one-seater with somebody in it is full", At(single, Whose.Theirs, true, (1, "Ada")), 0, "no free seat (Ada's)");
        Says("outside of a safe zone an empty one-seater can be stolen", At(single, Whose.Theirs, false), 1, "F  ·  STEAL (Ada's)  ·  hold for its cargo hold");
        Says("ours and full: still the hold", At(rover, Whose.Mine, true, (1, "Bo"), (2, "Cy")), 0, "no free seat  ·  hold F for your cargo hold");
        Says("nobody's", At(ship, Whose.Nobody, true), 1, "F  ·  take it, it has no owner  ·  hold for its cargo hold");
        Says("the world rover", At(rover, Whose.Shared, true), 1, "F  ·  drive  ·  hold for the SHARED hold (anyone can take from it)");
        Says("the station's loaner", At(ship, Whose.Loaner, true), 1, "F  ·  fly the loaner  ·  no cargo hold");

        Check("vehicle seat: the hint stays, fades and is gone", VehicleRules.HintShows(0) == 1 && VehicleRules.HintShows(4) == 1 && VehicleRules.HintShows(4.5) == 0.5 && VehicleRules.HintShows(60) == 0);

        void Sits(string what, VehicleSight s, ushort seat, bool rest, ushort to, string line)
        {
            string got = VehicleRules.Inside("F", s, seat, rest);
            Check("vehicle seat: " + what, got == line && s.Change(seat, rest) == to, $"to {s.Change(seat, rest)} '{got}'");
        }
        Sits("a passenger of a friend takes the free controls", At(ship, Whose.Party, true, (2, "Nova")), 2, true, 1, "F  ·  exit ship  ·  hold to take the controls");
        Sits("a stranger's at rest in a safe zone: only another seat", At(ship, Whose.Theirs, true, (2, "Nova")), 2, true, 3, "F  ·  exit ship  ·  hold to change seat");
        Sits("the same with nobody steering, on the move: the controls", At(ship, Whose.Theirs, true, (2, "Nova")), 2, false, 1, "F  ·  exit ship  ·  hold to take the controls");
        Sits("a stranger's outside of a safe zone: stealing", At(rover, Whose.Theirs, false, (2, "Nova")), 2, true, 1, "F  ·  exit rover  ·  hold to STEAL it (Ada's)");
        Sits("the driver goes to the back", At(rover, Whose.Mine, true, (1, "Nova")), 1, true, 2, "F  ·  exit rover  ·  hold to leave the controls");
        Sits("a full rover: out only", At(rover, Whose.Mine, true, (1, "Nova"), (2, "Bo")), 1, true, 0, "F  ·  exit rover");
        var buggy = new VehicleDef { Id = "vehicle.buggy.neutral", Name = "Buggy", Moves = "ground", Cargo = 150, Seats = { new VehicleDef.SeatDef() } };
        Sits("a one-seater has no other seat to go to", At(buggy, Whose.Mine, true, (1, "Nova")), 1, true, 0, "F  ·  exit buggy");
        Sits("the last seat goes round to the first free one", At(ship, Whose.Mine, true, (1, "Bo"), (3, "Nova")), 3, true, 2, "F  ·  exit ship  ·  hold to change seat");

        Check("vehicle: ours by the list, whatever the name says", VehicleRules.WhoseIs(false, "Nova", "", _ => false) == Whose.Theirs
            && VehicleRules.WhoseIs(true, "Old name", "", _ => false) == Whose.Mine && VehicleRules.WhoseIs(false, "Ada", "", n => n == "Ada") == Whose.Party
            && VehicleRules.WhoseIs(false, "", "", null) == Whose.Nobody && VehicleRules.WhoseIs(false, "", "shared", null) == Whose.Shared
            && VehicleRules.WhoseIs(false, "", "loaner", null) == Whose.Loaner && VehicleRules.WhoseIs(false, "", "ferry", null) == Whose.Ferry);

        // The scheduled shuttle (docs/SHUTTLE.md): the front seats are its crew's.
        var shuttle = new VehicleDef { Id = "ship.shuttle", Moves = "air", Crew = 2, Seats = { new VehicleDef.SeatDef(), new VehicleDef.SeatDef(), new VehicleDef.SeatDef(), new VehicleDef.SeatDef() } };
        Says("the shuttle: a seat behind the crew", At(shuttle, Whose.Ferry, true), 3, "F  ·  take a seat");
        Says("the shuttle: full", At(shuttle, Whose.Ferry, true, (3, "Ada"), (4, "Bo")), 0, "no free seat");
        Sits("the shuttle: nobody changes to the controls", At(shuttle, Whose.Ferry, true, (3, "Nova")), 3, false, 0, "F  ·  exit ship");
        FerryNote F(string state, int left) => FerryNote.Parse($"{{\"state\":\"{state}\",\"tick\":{(1000 + left) * SpaceAdventure.Sim.Rules.TickHz},\"cases\":3,\"leg\":120}}");
        Check("shuttle: the board", F("boarding", 42).Board(1000) == "BOARDING  0:42" && F("boarding", 3).Board(1000) == "DEPARTING"
            && F("away", 130).Board(1000) == "NEXT  2:10" && F("away", 0).Board(1000) == "ARRIVING" && FerryNote.Parse("nonsense").Board(1000) == "NO SERVICE");
        int T(int sec) => (1000 + sec) * SpaceAdventure.Sim.Rules.TickHz;
        FerryNote L(string state, int end, int left, int next) => FerryNote.Parse($"{{\"line\":\"compact\",\"vehicle\":\"ship.shuttle.rivet\",\"state\":\"{state}\",\"tick\":{T(left)},\"cases\":3,\"leg\":110,\"end\":{end},\"next\":{T(next)}}}");
        Check("shuttle: the boards of a line with both ends here", L("boarding", 1, 69, 129).Board(1000, 1) == "BOARDING  1:09" && L("boarding", 1, 69, 129).Board(1000, 0) == "NEXT  2:09"
            && L("away", 0, 30, 140).Board(1000, 0) == "NEXT  0:30" && L("away", 0, 30, 140).Board(1000, 1) == "NEXT  2:20" && L("away", 0, 30, 140).Hint("F", 1000) == "lands in 0:30");
        Check("shuttle: the hint in a seat", F("boarding", 42).Hint("F", 1000) == "F  ·  get up  ·  leaves in 0:42" && F("boarding", 3).Hint("F", 1000) == "ramp closed  ·  leaving now"
            && F("away", 175).Hint("F", 1000) == "lands in 0:55" && F("away", 35).Hint("F", 1000) == "lands in 0:35");
        Check("shuttle: gear out and engines down only near the ground", F("boarding", 42).Upright(1000, 0) && F("away", 178).Upright(1000, 2) && !F("away", 170).Upright(1000, 10)
            && !F("away", 175).Upright(1000, 99) && F("away", 129).Upright(1000, 51) && !F("away", 40).Upright(1000, 99) && F("away", 9).Upright(1000, 99) && F("none", 0).Upright(1000, 99));

        // #338: locks. Nothing tells a stranger that a door is shut before they try it.
        var van = new VehicleDef { Id = "ship.v1", Name = "Scout Ship", Moves = "air", Cargo = 1500, Lock = 90, Seats = ship.Seats };
        VehicleSight Door(Whose w, bool safe, bool shut, bool kit) { var s = At(van, w, safe); s.Shut = shut; s.Kit = kit; return s; }
        Says("a door not tried yet", Door(Whose.Theirs, false, false, true), 1, "F  ·  STEAL (Ada's)  ·  hold for its cargo hold");
        Says("shut, and we have a kit", Door(Whose.Theirs, false, true, true), 1, "LOCKED (Ada's)  ·  hold F to BREAK IN");
        Says("shut, and we have none", Door(Whose.Theirs, false, true, false), 1, "LOCKED (Ada's)  ·  a breach kit opens it");
        Says("shut in a safe zone: a kit is no use", Door(Whose.Theirs, true, true, true), 2, "LOCKED (Ada's)");
        Says("a friend's lock is open to us", Door(Whose.Party, false, true, true), 1, "F  ·  fly (Ada's, your party)  ·  hold for its cargo hold");
        Check("vehicle lock: only its owner's key fits", VehicleRules.LockHint("L", Door(Whose.Mine, true, true, false)) == "  ·  L to unlock"
            && VehicleRules.LockHint("L", Door(Whose.Mine, true, false, false)) == "  ·  L to lock" && VehicleRules.LockHint("L", Door(Whose.Party, true, true, false)) == ""
            && VehicleRules.LockHint("L", At(ship, Whose.Mine, true)) == "");

        var alarms = new VehicleAlarms();
        Check("vehicle alarm: a stranger's is heard, not read", alarms.Told("{\"state\":\"on\",\"def\":\"ship.v1\",\"entity\":9}", 0) == null
            && Enumerable.SequenceEqual(alarms.Howling, new uint[] { 9 }) && !Enumerable.Any(alarms.Marks(1)));
        var on = alarms.Told("{\"state\":\"on\",\"def\":\"ship.v1\",\"entity\":9,\"id\":\"a\",\"place\":\"space\",\"pos\":[1,2,3],\"owner\":\"Nova\"}", 0);
        Check("vehicle alarm: ours is marked while it lasts", on?.Pos.Length == 3 && alarms.Of("a", 100) != null && VehicleRules.AlarmLine(on, "Rover", true, "") == "SOMEBODY IS BREAKING INTO YOUR ROVER");
        var open = alarms.Told("{\"state\":\"opened\",\"def\":\"ship.v1\",\"id\":\"a\",\"owner\":\"Nova\"}", 90);
        Check("vehicle alarm: and for two minutes after", alarms.Of("a", 209) != null && alarms.Of("a", 211) == null
            && VehicleRules.AlarmLine(open, "Rover", false, "Haven") == "NOVA'S ROVER WAS BROKEN OPEN at Haven");
        alarms.Told("{\"state\":\"off\",\"def\":\"ship.v1\",\"entity\":9}", 110);
        var late = alarms.Told("{\"state\":\"failed\",\"def\":\"ship.v1\",\"id\":\"b\",\"ago\":7500}", 300);
        Check("vehicle alarm: what we read hours later says so and marks nothing", alarms.Howling.Count == 0 && alarms.Of("b", 300) == null
            && VehicleRules.AlarmLine(late, "Rover", true, "") == "THE BREAK-IN AT YOUR ROVER ENDED, nobody got in, 2 h ago", VehicleRules.AlarmLine(late, "Rover", true, ""));
        Check("vehicle alarm: nonsense is not one", alarms.Told("nonsense", 0) == null && alarms.Told("null", 0) == null);

        var own = new OwnVehicles();
        var first = own.Told("[{\"id\":\"a\",\"def\":\"ship.v1\",\"entity\":7,\"place\":\"haven\",\"state\":\"world\",\"pos\":[1,2,3]},{\"id\":\"b\",\"def\":\"vehicle.rover\",\"place\":\"haven\",\"state\":\"towed\"}]", "haven");
        Check("own vehicles: the first list names nothing new, and marks by entity", first.Count == 0 && own.Mine(7) && !own.Mine(0) && !own.Mine(8) && own.All.Count == 2 && own.Of(7).Stands && !own.All[1].Stands);
        own.Arrive(new Dictionary<uint, uint> { [7] = 40 }, "space");
        Check("own vehicles: a crossing gives it the entity it has there", own.Of(40)?.Id == "a" && own.Of(40).Place == "space" && !own.Mine(7));
        var fresh = own.Told("[{\"id\":\"a\",\"def\":\"ship.v1\",\"entity\":40,\"place\":\"space\",\"state\":\"world\",\"pos\":[1,2,3]},{\"id\":\"c\",\"def\":\"ship.v1\",\"entity\":41,\"place\":\"space\",\"state\":\"world\",\"pos\":[1,2,3]}]", "space");
        Check("own vehicles: the next list tells what is new, and keeps what is elsewhere", fresh.Count == 1 && fresh[0].Id == "c" && own.All.Count == 3);
        string Where(string id) => VehicleRules.Where(Enumerable.First(own.All, v => v.Id == id), "space", 84, m => $"{m:0} m", p => p == "haven" ? "Haven" : p);
        Check("own vehicles: where they are, in words", Where("a") == "84 m" && Where("b").StartsWith("towed"), $"{Where("a")} / {Where("b")}");
        Check("own vehicles: two of a kind have names of their own", string.Join(",", VehicleRules.Numbered(new[] { "Buggy", "Rover", "Buggy", "Buggy" })) == "Buggy,Rover,Buggy 2,Buggy 3");
        var bolt = new VehicleDef { Lock = 45 };
        Check("own vehicles: the lock in words", VehicleRules.LockWords(new OwnVehicle { Locked = true, Auto = true }, bolt, false) == "locked, locks itself"
            && VehicleRules.LockWords(new OwnVehicle(), bolt, true) == "somebody is or was at it, unlocked, does not lock itself" && VehicleRules.LockWords(new OwnVehicle(), new VehicleDef(), false) == "");
        var taken = own.Taken("{\"id\":\"a\",\"def\":\"ship.v1\",\"by\":\"Bo\"}");
        Check("own vehicles: a taken one is ours no more", taken.By == "Bo" && !own.Mine(40) && own.All.Count == 2);
        own.Told("[]", "space");
        Check("own vehicles: an empty list empties this place only", own.All.Count == 1 && own.All[0].Id == "b" && own.Told("nonsense", "space").Count == 0 && own.Taken("nonsense") == null);
        Ports();
    }

    /// <summary>docs/HANGARS.md: where pads are, what we are told of lifts and lines, and what can be asked at a kiosk.</summary>
    private static void Ports()
    {
        const double r = 1500;
        var flat = new TerrainField(Enumerable.Repeat(r, Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid).ToArray(), r);
        var up = new Vec3(.3, .8, -.5).Normalized();
        var defs = new Defs
        {
            Places = new List<PlaceDef>
            {
                new PlaceDef { Id = "haven", Radius = r },
                new PlaceDef { Id = "space", Stations = new[] { new StationDef { Id = "st", Pos = new double[] { 0, 2400, 0 }, Half = new double[] { 30, 24 }, Height = 14 } } },
            },
            Security = new List<SecurityDef> { new SecurityDef { Zone = "far", Dir = new[] { up.X, up.Y, up.Z } } },
        };

        // Somebody pushes against a box that ends at tick 40. The server runs an input 6 ticks after it is made.
        {
            State truth = Step.SpawnState(flat);
            var walk = new Input { MoveY = 1, LookDir = truth.Facing };
            var wall = new[] { new SpaceAdventure.Sim.Collider { Kind = SpaceAdventure.Sim.ColliderKind.Box, Center = truth.Pos + truth.Facing * 4, Rot = Quat.Identity, Half = new Vec3(2, 2, 2) } };
            var p = new Predictor();
            p.Seed(flat, Array.Empty<SpaceAdventure.Sim.Collider>());
            p.Reconcile(truth.Pos, truth.Vel, truth.Facing, truth.Grounded, 0);
            Vec3 look = truth.Facing, from = truth.Pos;
            double most = 0, held = 0;
            for (int made = 1; made <= 80; made++)
            {
                p.SetColliders(Array.Empty<SpaceAdventure.Sim.Collider>(), made <= 40 ? wall : null);
                p.Apply((ushort)made, walk);
                int ran = made - 6;
                if (ran < 1) continue;
                var input = walk;
                input.Colliders = ran <= 40 ? wall : Array.Empty<SpaceAdventure.Sim.Collider>();
                look = Step.Apply(ref truth, input, look, flat, Rules.DT);
                p.Reconcile(truth.Pos, truth.Vel, truth.Facing, truth.Grounded, (ushort)ran, truth.Move);
                most = Math.Max(most, p.LastCorrection);
                if (ran == 40) held = (truth.Pos - from).Length;
            }
            Check("port: no correction when a lift's box goes away", most < 1e-6 && held < 4 && (truth.Pos - from).Length > held + 3, $"{most:0.0000} m, held at {held:0.0}, then {(truth.Pos - from).Length:0.0}");
        }
        var port = new PortDef { Id = "haven.port", Name = "Haven Port", Place = "haven" };
        PortSpot Spot(double x, double z, double yaw = 0, double height = 0) => new PortSpot { No = 3, At = new[] { x, z }, Yaw = yaw, Height = height };
        bool Near(Vec3 a, Vec3 b, double by = 1e-9) => (a - b).Length < by;
        PortPose mid = PortPose.Of(port, Spot(0, 55), defs, flat);
        Check("port: a pad of the middle zone stands on the planet, nose north", Near(mid.Pos, new Vec3(0, r, 55).Normalized() * r) && mid.Ahead.X == 0 && mid.Ahead.Z > .999 && Math.Abs(Vec3.Dot(mid.Up, mid.Ahead)) < 1e-12);
        PortPose east = PortPose.Of(port, Spot(0, 0, 90, 2), defs, flat);
        Check("port: 90 degrees is east, and a deck is over the datum", Near(east.Ahead, new Vec3(1, 0, 0)) && Near(east.Pos, new Vec3(0, r + 2, 0)));
        port.Zone = "far";
        PortPose far = PortPose.Of(port, Spot(10, 20), defs, flat);
        Check("port: one of another zone is in its frame", Near(far.Pos.Normalized() * r, far.Pos) && Math.Abs((far.Pos - up * r).Length - Math.Sqrt(500)) < .01);
        port.Zone = "";
        PortPose deck = PortPose.Of(new PortDef { Id = "st", Station = true, Place = "space" }, Spot(-20, 6), defs, null);
        Check("port: a station's is on its deck", Near(deck.Pos, new Vec3(-20, 2400, 6)) && deck.Ahead.Z == 1);
        Check("port: the opening and its box", deck.Over(deck.Pos + new Vec3(4.1, 1, -4.6)) && !deck.Over(deck.Pos + new Vec3(4.3, 1, 0)) && deck.Over(deck.Pos + new Vec3(4.3, 1, 0), .4)
            && !deck.Over(deck.Pos + new Vec3(0, 7, 0)) && Near(deck.Box.Center, deck.Pos + new Vec3(0, 1.25, 0)) && Near(deck.Box.Half, new Vec3(4.2, 1.25, 4.7)));

        var board = new PortBoard();
        board.Lifted(7, "{\"port\":\"haven.port\",\"pad\":3,\"dir\":\"out\",\"tick\":200}");
        Check("port: a lift moves from its tick for 8 s", board.With(7).Since(12) == 2 && board.On("haven.port", 3).Note.Out && board.On("haven.port", 2) == null && board.With(0) == null);
        board.Pass(17.9);
        bool still = board.Moves.Count == 1;
        board.Pass(18);
        Check("port: and then no more", still && board.Moves.Count == 0 && board.Lifted(7, "nonsense") == null && board.Lifted(7, "{}") == null);
        board.Told("{\"port\":\"haven.port\",\"line\":3,\"position\":2,\"vehicle\":\"9\"}");
        Check("port: our place in the line", board.Line("haven.port") == 3 && board.Order.Position == 2 && PortRules.Place(board.Order) == "Place 2 of 3 in the line");
        board.Told("{\"port\":\"st\",\"line\":1}");
        bool kept = board.Order.Position == 2;
        PortNote idle = board.Told("{\"port\":\"haven.port\",\"line\":3,\"vehicle\":\"8\",\"reason\":\"idle\"}");
        Check("port: another port's line, or word of another vehicle, does not touch it", kept && idle != null && board.Order.Position == 2 && board.Line("haven.port") == 3);
        board.Told("{\"port\":\"haven.port\",\"line\":2}");
        Check("port: a line without a place in it is not ours any more", board.Order.Position == 0 && board.Line("haven.port") == 2 && board.Told("null") == null);

        var stored = new OwnVehicle { Id = "9", State = OwnVehicle.Towed, Port = "haven.port", Place = "haven" };
        var stands = new OwnVehicle { Id = "8", State = OwnVehicle.World, Place = "haven" };
        var none = new PortNote();
        var waits = new PortNote { Port = "haven.port", Vehicle = "9", Position = 1, Line = 1 };
        string Offer(OwnVehicle v, PortDef at, bool inPort = false, bool moves = false, PortNote order = null)
        {
            PortOffer o = PortRules.Offer(v, at, inPort, moves, order ?? none, id => id == "st" ? "the station" : id);
            return $"{o.Ask} {o.Text} {o.Note}".TrimEnd();
        }
        Check("port: what can be asked", Offer(stored, null) == "Nothing TAKE OUT At a kiosk" && Offer(stored, port) == "Fetch TAKE OUT" && Offer(stands, port, true) == "Store STORE"
            && Offer(stands, port) == "Nothing STORE It does not stand at this port" && Offer(stands, port, true, true) == "Nothing STORE It is on the lift", Offer(stored, port));
        Check("port: while one waits", Offer(stored, null, order: waits) == "Leave LEAVE THE LINE Place 1 of 1 in the line" && Offer(new OwnVehicle { Id = "7", State = OwnVehicle.Towed, Port = "haven.port" }, port, order: waits).StartsWith("Nothing")
            && Offer(new OwnVehicle { Id = "7", State = OwnVehicle.Towed, Port = "st" }, port) == "Nothing TAKE OUT It is stored at the station");
        Check("port: the kiosk's screen", PortRules.Pad(2, "", null) == "02  •  free" && PortRules.Pad(2, PortRules.Whose("Kade", "Lumen Scout"), new PortBoard.Move { Note = new LiftNote { Dir = "out" } }) == "02  •  Kade's Lumen Scout coming up"
            && PortRules.Pad(4, PortRules.Whose("", "Buggy"), null) == "04  •  Buggy" && PortRules.Waiting(0) == "Nobody waits");
        Check("port: where one is stored, in words", VehicleRules.Where(stored, "haven", -1, null, null, id => "Haven Port") == "stored, Haven Port");
        bool words = true;
        foreach (string code in new[] { "out_of_range", "not_here", "in_world", "busy", "occupied", "moving", "alarm" }) words &= PortRules.Refusal(code, true, false) != null;
        foreach (string reason in new[] { PortNote.Idle, PortNote.Unused, PortNote.Left }) words &= PortRules.Told(reason, "Buggy", "Haven Port") != null;
        Check("port: every refusal and reason has words", words && PortRules.Refusal("not_yours", true, false) == null);
    }
}
