// Phase 33 the machine panel's LINK MY VEHICLE (#156): which vehicle to name
// as a machine's input or output. The server (machines.go linkTargetLocked)
// takes only an owned rover or ship whose OWNER is the requester, within
// machineLinkReach of the machine, whose vehicle item has a cargo hold
// (cargo > 0); anything else is not_yours / out_of_range / wrong_station.
// The pick mirrors those rules BEFORE ranking by distance, so a shared rover
// parked closer never shadows the player's own hauler a little further out,
// and says why when nothing qualifies instead of sending a doomed request.
// Ownership is the owner NAME the spawn row carries (`rover\0Kade`, the
// public rover bare), matched against our own name, as Interact's hold
// prompt does; the server keys on the token and stays the authority.
// Engine-free so the headless self-test pins the cases.

using System;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    public static class VehicleLink
    {
        /// <summary>One vehicle in view: its entity id and type, its owner's name ("" = the public one), metres from the machine.</summary>
        public readonly struct Candidate
        {
            public readonly uint Id;
            public readonly ushort Type;
            public readonly string Owner;
            public readonly float Metres;
            public Candidate(uint id, ushort type, string owner, float metres)
            { Id = id; Type = type; Owner = owner ?? ""; Metres = metres; }
        }

        /// <summary>
        /// The vehicle item an entity of `type` is (cargo.go vehicleItemOf):
        /// the lowest item id (ordinal, as Go compares) of kind vehicle whose
        /// asset is the entity def's ("ship" or "vehicle", ships.go
        /// vehicleEntity, ship checked first). Null when the defs do not say.
        /// </summary>
        public static ItemDef VehicleItemOf(Defs defs, ushort type)
        {
            if (defs?.Items == null || defs.Entities == null) return null;
            string kind = type == EntityType.Ship ? "ship" : "vehicle";
            string best = null;
            foreach (var kv in defs.Items)
            {
                ItemDef it = kv.Value;
                if (it == null || it.Kind != "vehicle" || EntityKindOf(defs, it) != kind) continue;
                if (best == null || string.CompareOrdinal(kv.Key, best) < 0) best = kv.Key;
            }
            return best == null ? null : defs.Items[best];
        }

        private static string EntityKindOf(Defs defs, ItemDef it)
        {
            foreach (string def in new[] { "ship", "vehicle" })
                if (defs.Entities.TryGetValue(def, out EntityDef ed) && ed != null && !string.IsNullOrEmpty(ed.Asset) && ed.Asset == it.Asset)
                    return def;
            return "";
        }

        /// <summary>Whether `c` is a vehicle the server would link for player `me` (reach aside).</summary>
        public static bool IsMyHold(Defs defs, string me, Candidate c) =>
            (c.Type == EntityType.Vehicle || c.Type == EntityType.Ship)
            && !string.IsNullOrEmpty(me) && c.Owner == me
            && (VehicleItemOf(defs, c.Type)?.Cargo ?? 0) > 0;

        /// <summary>
        /// The nearest of `me`'s own cargo vehicles within `reach` metres of
        /// the machine, 0 for none; `why` then says what is wrong in the
        /// player's words ("" when one was picked).
        /// </summary>
        public static uint Pick(Defs defs, string me, IEnumerable<Candidate> cands, float reach, out string why)
        {
            uint best = 0;
            float bestD = float.MaxValue;
            bool foreignNear = false, mineNoHold = false;
            float mineFar = float.MaxValue;
            foreach (Candidate c in cands ?? Array.Empty<Candidate>())
            {
                if (c.Type != EntityType.Vehicle && c.Type != EntityType.Ship) continue;
                bool mine = !string.IsNullOrEmpty(me) && c.Owner == me;
                bool near = c.Metres <= reach;
                if (!mine) { if (near) foreignNear = true; continue; }
                if (!IsMyHold(defs, me, c)) { if (near) mineNoHold = true; continue; }
                if (!near) { mineFar = Math.Min(mineFar, c.Metres); continue; }
                if (c.Metres < bestD) { bestD = c.Metres; best = c.Id; }
            }
            why = best != 0 ? ""
                : mineNoHold ? "your vehicle here has no cargo hold to link"
                : mineFar < float.MaxValue ? $"your vehicle is {mineFar:0.#} m away: park it within {reach:0} m of the machine"
                : foreignNear ? $"no vehicle of yours within {reach:0} m (a shared or someone else's vehicle cannot be linked)"
                : $"no vehicle of yours within {reach:0} m";
            return best;
        }
    }
}
