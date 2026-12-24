// Phase 33 the machine panel's LINK MY VEHICLE (#156): which vehicle to name
// as a machine's input or output. The server (machines.go linkTargetLocked)
// takes only an owned rover or ship whose OWNER is the requester, within
// machineLinkReach of the machine, whose row in vehicles.json has a cargo hold
// (cargo > 0); anything else is not_yours / out_of_range / wrong_station.
// The pick mirrors those rules BEFORE ranking by distance, so a shared rover
// parked closer never shadows the player's own hauler a little further out,
// and says why when nothing qualifies instead of sending a doomed request.
// Which are ours is told by the event `vehicles` (OwnVehicles), never by a name.
// Engine-free so the headless self-test pins the cases.

using System;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    public static class VehicleLink
    {
        /// <summary>One vehicle in view: its entity id and type, whether it is ours, metres from the machine.</summary>
        public readonly struct Candidate
        {
            public readonly uint Id;
            public readonly ushort Type;
            /// <summary>Its id in the defs' vehicles, as the spawn row names it.</summary>
            public readonly string Def;
            public readonly bool Mine;
            public readonly float Metres;
            public Candidate(uint id, ushort type, string def, bool mine, float metres)
            { Id = id; Type = type; Def = def; Mine = mine; Metres = metres; }
        }

        /// <summary>Whether `c` is a vehicle the server would link for us (reach aside).</summary>
        public static bool IsMyHold(Defs defs, Candidate c) =>
            (c.Type == EntityType.Vehicle || c.Type == EntityType.Ship)
            && c.Mine
            && (defs?.Vehicle(c.Def)?.Cargo ?? 0) > 0;

        /// <summary>
        /// The nearest of our own cargo vehicles within `reach` metres of
        /// the machine, 0 for none; `why` then says what is wrong in the
        /// player's words ("" when one was picked).
        /// </summary>
        public static uint Pick(Defs defs, IEnumerable<Candidate> cands, float reach, out string why)
        {
            uint best = 0;
            float bestD = float.MaxValue;
            bool foreignNear = false, mineNoHold = false;
            float mineFar = float.MaxValue;
            foreach (Candidate c in cands ?? Array.Empty<Candidate>())
            {
                if (c.Type != EntityType.Vehicle && c.Type != EntityType.Ship) continue;
                bool mine = c.Mine;
                bool near = c.Metres <= reach;
                if (!mine) { if (near) foreignNear = true; continue; }
                if (!IsMyHold(defs, c)) { if (near) mineNoHold = true; continue; }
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
