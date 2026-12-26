// Sealed freight between the worlds (docs/INTERPLANETARY.md "On the wire"): the
// message `freight`. Not to be mixed up with the trade in cases, Freight in War.cs.

using System;
using System.Collections.Generic;
using Newtonsoft.Json;

namespace SpaceAdventure.Net
{
    /// <summary>One sealed lot of our faction: a pallet of a class, or a heavy piece with a serial.</summary>
    public sealed class LotRow
    {
        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("class")] public string Class { get; set; } = "";
        [JsonProperty("qty")] public long Qty { get; set; }
        [JsonProperty("serial")] public string Serial { get; set; } = "";
        /// <summary>home, lift, origin, carrier, pier, ferry, capital, truck or depot.</summary>
        [JsonProperty("state")] public string State { get; set; } = "";
        [JsonProperty("depot")] public string Depot { get; set; } = "";
        /// <summary>Its position aboard: A1 to H3, or A to H for a heavy piece.</summary>
        [JsonProperty("slot")] public string Slot { get; set; } = "";
        /// <summary>Unix milliseconds.</summary>
        [JsonProperty("since")] public long Since { get; set; }
        [JsonProperty("due")] public long Due { get; set; }
        /// <summary>Why it does not go on: no_room, route or enemy.</summary>
        [JsonProperty("held")] public string Held { get; set; } = "";
    }

    /// <summary>A lift, freighter, shuttle or truck that is not at its stop.</summary>
    public sealed class LotRun
    {
        /// <summary>lift, carrier, ferry or truck.</summary>
        [JsonProperty("id")] public string Id { get; set; } = "";
        /// <summary>out or back.</summary>
        [JsonProperty("state")] public string State { get; set; } = "";
        [JsonProperty("since")] public long Since { get; set; }
        [JsonProperty("due")] public long Due { get; set; }
    }

    /// <summary>The message `freight`: everything, or what changed. Runs are always all of them.</summary>
    public sealed class LotsMsg
    {
        [JsonProperty("full")] public bool Full { get; set; }
        [JsonProperty("lots")] public List<LotRow> Lots { get; set; }
        [JsonProperty("gone")] public List<string> Gone { get; set; }
        [JsonProperty("runs")] public LotRun[] Runs { get; set; } = Array.Empty<LotRun>();

        public static LotsMsg Read(WireReader r) => Freight.Parse<LotsMsg>(r.ReadUtf8(r.Remaining, "freight"), "freight");
    }
}
