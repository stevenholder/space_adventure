// #155 the gunsmith SWAP's continuation (client/shared/Core/GunsmithSwap.cs)
// and #156 LINK MY VEHICLE's pick (client/shared/Core/VehicleLink.cs),
// driven reply by reply / case by case with no engine.

using System.Collections.Generic;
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
        Check("vehicles: the rover and the ship are rows, with the holds and seats they had", rover?.Cargo == 400 && ship?.Cargo == 1500
            && rover.Seats.Count == 2 && ship.Seats.Count == 3 && rover.Moves == "ground" && ship.Moves == "air");
        Check("vehicles: a seat's eye is its row's, and one that is not there does not throw",
            rover.Eye(2).Equals(new Vec3(0.35, 1.55, -0.40)) && ship.Eye(1).Equals(new Vec3(0, 2.21, 1.90)) && rover.Eye(9).Y == 1.6);
        Check("vehicles: the ship's hull is three spheres of 1.4 m and a box round its middle", ship.Spheres.Length == 3
            && ship.Spheres[0].R == 1.40 && ship.Spheres[0].Off.Equals(new Vec3(0, 1.30, 2.40))
            && ship.Collider(new Vec3(0, 150, 0), Quat.Identity, out var box) && box.Half.Equals(new Vec3(1.40, 1.30, 3.60)) && box.Center.Y == 151.30);
        const string me = "Kade";
        const float reach = 6f;
        VehicleLink.Candidate C(uint id, ushort t, string owner, float m) => new VehicleLink.Candidate(id, t, t == EntityType.Ship ? "ship.v1" : "vehicle.rover", owner, m);
        string why;
        uint got = VehicleLink.Pick(d, me, new[] { C(1, EntityType.Vehicle, "", 2), C(2, EntityType.Vehicle, me, 4) }, reach, out why);
        Check("link: a shared rover at 2 m and my hauler at 4 m -> my hauler", got == 2 && why == "", $"{got} '{why}'");
        got = VehicleLink.Pick(d, me, new[] { C(1, EntityType.Vehicle, "Mira", 2), C(2, EntityType.Ship, me, 4) }, reach, out why);
        Check("link: someone else's rover at 2 m and my ship at 4 m -> my ship", got == 2 && why == "", $"{got} '{why}'");
        got = VehicleLink.Pick(d, me, new[] { C(1, EntityType.Vehicle, "", 2), C(3, EntityType.Vehicle, "Mira", 3) }, reach, out why);
        Check("link: only shared / foreign vehicles near -> none, and says why", got == 0 && why.Contains("shared or someone else's"), $"{got} '{why}'");
        got = VehicleLink.Pick(d, me, new[] { C(1, EntityType.Vehicle, "", 2), C(2, EntityType.Vehicle, me, 6.5f) }, reach, out why);
        Check("link: my vehicle beyond reach (6.5 m) -> none, says how far", got == 0 && why.Contains("6.5 m away") && why.Contains("within 6 m"), $"{got} '{why}'");
        got = VehicleLink.Pick(d, me, new[] { C(2, EntityType.Vehicle, me, 6f) }, reach, out why);
        Check("link: my vehicle at exactly 6 m is in reach (server: > reach is out_of_range)", got == 2, $"{got} '{why}'");
        got = VehicleLink.Pick(d, me, new[] { C(2, EntityType.Vehicle, me, 5), C(4, EntityType.Ship, me, 3) }, reach, out why);
        Check("link: two of mine in reach -> the nearer", got == 4, $"{got}");
        got = VehicleLink.Pick(d, "", new[] { C(1, EntityType.Vehicle, "", 2) }, reach, out why);
        Check("link: no name of mine yet never matches the public rover's empty owner", got == 0, $"{got}");
        got = VehicleLink.Pick(d, me, new[] { C(5, EntityType.Structure, me, 1), C(6, EntityType.Player, me, 1) }, reach, out why);
        Check("link: chests and players are not vehicles", got == 0 && why == "no vehicle of yours within 6 m", $"{got} '{why}'");
        var noCargo = new Defs { Vehicles = new List<VehicleDef> { new VehicleDef { Id = "vehicle.rover" } } };
        got = VehicleLink.Pick(noCargo, me, new[] { C(2, EntityType.Vehicle, me, 3) }, reach, out why);
        Check("link: my vehicle without a cargo hold -> none (server: wrong_station)", got == 0 && why.Contains("no cargo hold"), $"{got} '{why}'");
    }
}
