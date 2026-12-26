// The supply war on the wire (docs/FRONTIER-WAR.md "On the wire"): the message
// `war`, the event `standing`, and the bodies and answers of its commands.

using System;
using System.Collections.Generic;
using Newtonsoft.Json;

namespace SpaceAdventure.Net
{
    /// <summary>The parts of server/data/war.json a client counts with.</summary>
    public sealed class WarRules
    {
        public sealed class Kind
        {
            [JsonProperty("pays")] public double Pays { get; set; }
            [JsonProperty("pays_raw")] public double PaysRaw { get; set; }
            [JsonProperty("supply")] public double Supply { get; set; }
            [JsonProperty("raw")] public double Raw { get; set; }
            [JsonProperty("turns")] public double Turns { get; set; }
            [JsonProperty("uses")] public double Uses { get; set; }
            [JsonProperty("holds_supply")] public double HoldsSupply { get; set; }
            [JsonProperty("holds_raw")] public double HoldsRaw { get; set; }

            public double Holds(string good) => good == Freight.Raw ? HoldsRaw : HoldsSupply;
        }

        public sealed class Prices
        {
            [JsonProperty("supply")] public double Supply { get; set; }
            [JsonProperty("raw")] public double Raw { get; set; }
            /// <summary>What buying costs over the price, as a part of it.</summary>
            [JsonProperty("fee")] public double Fee { get; set; }
        }

        public sealed class Trucks { [JsonProperty("speed")] public double Speed { get; set; } = 10; }

        public sealed class Captures
        {
            [JsonProperty("radius")] public double Radius { get; set; } = 12;
            [JsonProperty("seconds")] public double Seconds { get; set; } = 60;
        }

        [JsonProperty("kinds")] public Dictionary<string, Kind> Kinds { get; set; } = new Dictionary<string, Kind>();
        [JsonProperty("price")] public Prices Price { get; set; } = new Prices();
        [JsonProperty("supplied")] public double Supplied { get; set; } = .25;
        [JsonProperty("truck")] public Trucks Truck { get; set; } = new Trucks();
        [JsonProperty("capture")] public Captures Capture { get; set; } = new Captures();
        /// <summary>The vehicles a supplied place lends.</summary>
        [JsonProperty("draw")] public string[] Draw { get; set; } = Array.Empty<string>();
    }

    /// <summary>One place as it is now.</summary>
    public sealed class WarPlaceRow
    {
        [JsonProperty("owner")] public string Owner { get; set; } = "";
        /// <summary>0 to 100, of <see cref="By"/>.</summary>
        [JsonProperty("bar")] public double Bar { get; set; }
        [JsonProperty("by")] public string By { get; set; } = "";
        [JsonProperty("supply")] public double Supply { get; set; }
        [JsonProperty("raw")] public double Raw { get; set; }
        [JsonProperty("state")] public string State { get; set; } = "";
        [JsonProperty("cut")] public bool Cut { get; set; }
        /// <summary>How many of each faction stand at the capture point, "" for guests; null for nobody.</summary>
        [JsonProperty("here")] public Dictionary<string, int> Here { get; set; }
        /// <summary>In a full message: capture, counter, recruit and store, metres from the planet's middle.</summary>
        [JsonProperty("marks")] public Dictionary<string, double[]> Marks { get; set; }

        public const string Supplied = "supplied", Short = "short", Out = "out";
    }

    /// <summary>A faction's truck on its way.</summary>
    public sealed class WarTruckRow
    {
        [JsonProperty("id")] public long Id { get; set; }
        [JsonProperty("faction")] public string Faction { get; set; } = "";
        [JsonProperty("from")] public string From { get; set; } = "";
        [JsonProperty("to")] public string To { get; set; } = "";
        [JsonProperty("way")] public string[] Way { get; set; } = Array.Empty<string>();
        /// <summary>Metres along the way from its first place.</summary>
        [JsonProperty("at")] public double At { get; set; }
        [JsonProperty("good")] public string Good { get; set; } = "";
        [JsonProperty("cases")] public int Cases { get; set; }
        /// <summary>The vehicle, 0 while it is only a point on the map.</summary>
        [JsonProperty("entity")] public uint Entity { get; set; }
        [JsonProperty("state")] public string State { get; set; } = "";

        public const string Driving = "driving", Stopped = "stopped", Fighting = "fighting";
    }

    public sealed class WarNews
    {
        [JsonProperty("kind")] public string Kind { get; set; } = "";
        [JsonProperty("place")] public string Place { get; set; } = "";
        [JsonProperty("by")] public string By { get; set; } = "";
        [JsonProperty("from")] public string From { get; set; } = "";

        public const string Taken = "taken", Attacked = "attacked", Delivered = "delivered", Lost = "lost", Short = "short", Cut = "cut";
    }

    /// <summary>The message `war`: everything, or what changed.</summary>
    public sealed class WarMsg
    {
        [JsonProperty("full")] public bool Full { get; set; }
        [JsonProperty("rules")] public WarRules Rules { get; set; }
        [JsonProperty("places")] public Dictionary<string, WarPlaceRow> Places { get; set; }
        [JsonProperty("trucks")] public List<WarTruckRow> Trucks { get; set; }
        [JsonProperty("gone")] public List<long> Gone { get; set; }
        [JsonProperty("news")] public List<WarNews> News { get; set; }

        /// <summary>The message `war`: JSON to the end of the frame.</summary>
        public static WarMsg Read(WireReader r) => Freight.Parse<WarMsg>(r.ReadUtf8(r.Remaining, "war"), "war");
    }

    /// <summary>The event `standing`: which faction we are in and what each thinks of us.</summary>
    public sealed class WarStanding
    {
        [JsonProperty("faction")] public string Faction { get; set; } = "";
        /// <summary>The rank in our own faction, as the standing it begins at.</summary>
        [JsonProperty("rank")] public int Rank { get; set; }
        [JsonProperty("standing")] public Dictionary<string, int> Standing { get; set; } = new Dictionary<string, int>();
        /// <summary>When we last left one, unix seconds, 0 for never.</summary>
        [JsonProperty("left")] public long Left { get; set; }

        public int With(string faction) => Standing != null && Standing.TryGetValue(faction ?? "", out int n) ? n : 0;

        public static WarStanding Parse(byte[] data) => Freight.Parse<WarStanding>(WireReader.Utf8.GetString(data), "standing");
    }

    /// <summary>The answer to `freight`: the store after it, and the next case's prices.</summary>
    public sealed class FreightReply
    {
        [JsonProperty("stock")] public double Stock { get; set; }
        [JsonProperty("holds")] public double Holds { get; set; }
        [JsonProperty("buy")] public double Buy { get; set; }
        [JsonProperty("sell")] public double Sell { get; set; }
        /// <summary>How many it was.</summary>
        [JsonProperty("cases")] public int Cases { get; set; }
        /// <summary>The hold of the vehicle that was named, null for the bag.</summary>
        [JsonProperty("hold")] public Newtonsoft.Json.Linq.JToken Hold { get; set; }
    }

    /// <summary>The answer to `faction_store`.</summary>
    public sealed class StoreReply
    {
        public sealed class Row
        {
            [JsonProperty("item")] public string Item { get; set; } = "";
            [JsonProperty("qty")] public int Qty { get; set; }
            [JsonProperty("price")] public int Price { get; set; }
            /// <summary>The standing a buyer needs.</summary>
            [JsonProperty("rank")] public int Rank { get; set; }
        }

        [JsonProperty("rows")] public List<Row> Rows { get; set; } = new List<Row>();
    }

    /// <summary>The bodies of the commands 0x0030 to 0x0034.</summary>
    public static class Freight
    {
        public const string Supply = "supply", Raw = "raw";
        public static string Item(string good) => "freight." + good;

        public static byte[] Pledge(ushort seq, uint npc, bool join) => Cmd(seq, Op.Pledge, new { npc, join });

        /// <summary>Above 0 buys, below 0 sells, 0 asks. vehicle 0 is the bag.</summary>
        public static byte[] Trade(ushort seq, string place, string good, int qty, uint vehicle = 0) =>
            vehicle == 0 ? Cmd(seq, Op.Freight, new { place, good, qty }) : Cmd(seq, Op.Freight, new { place, good, qty, vehicle });

        public static byte[] Draw(ushort seq, string place, string vehicle) => Cmd(seq, Op.Draw, new { place, vehicle });
        public static byte[] RespawnAt(ushort seq, string place) => Cmd(seq, Op.RespawnAt, new { place });
        public static byte[] Store(ushort seq, uint npc) => Cmd(seq, Op.FactionStore, new { npc });
        public static byte[] Buy(ushort seq, uint npc, string item, int qty) => Cmd(seq, Op.FactionStore, new { npc, item, qty });

        private static byte[] Cmd(ushort seq, ushort op, object body) => Encode.Cmd(seq, op, JsonConvert.SerializeObject(body));

        /// <summary>A JSON payload, or a WireException: one bad message is dropped, not the connection.</summary>
        public static T Parse<T>(string json, string what) where T : class
        {
            try { return JsonConvert.DeserializeObject<T>(json) ?? throw new WireException(what + ": empty"); }
            catch (JsonException e) { throw new WireException(what + ": " + e.Message); }
        }
    }
}
