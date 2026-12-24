// Phase 33 the machine panel's LINK MY VEHICLE (#156): which vehicle to name
// as a machine's input or output. The server (machines.go linkTargetLocked)
// takes only an owned rover or ship whose OWNER is the requester, within
// machineLinkReach of the machine, whose row in vehicles.json has a cargo hold
// (cargo > 0); anything else is not_yours / out_of_range / wrong_station.
// The pick mirrors those rules BEFORE ranking by distance, so a shared rover
// parked closer never shadows the player's own hauler a little further out,
// and says why when nothing qualifies instead of sending a doomed request.
// Ownership is the owner NAME the spawn row carries (`vehicle.rover\0Kade`, the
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
            /// <summary>Its id in the defs' vehicles, as the spawn row names it.</summary>
            public readonly string Def;
            public readonly string Owner;
            public readonly float Metres;
            public Candidate(uint id, ushort type, string def, string owner, float metres)
            { Id = id; Type = type; Def = def; Owner = owner ?? ""; Metres = metres; }
        }

        /// <summary>Whether `c` is a vehicle the server would link for player `me` (reach aside).</summary>
        public static bool IsMyHold(Defs defs, string me, Candidate c) =>
            (c.Type == EntityType.Vehicle || c.Type == EntityType.Ship)
            && !string.IsNullOrEmpty(me) && c.Owner == me
            && (defs?.Vehicle(c.Def)?.Cargo ?? 0) > 0;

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
