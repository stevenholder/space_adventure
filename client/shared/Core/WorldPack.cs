// The file with a place's ground, water, plants, colliders and props (docs/FRONTIER.md
// "The world file"). Engine-free: SimDump reads one too.

using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>The message `pack`: which file.</summary>
    public sealed class PackName
    {
        [JsonProperty("place")] public string Place { get; set; } = "";
        [JsonProperty("sha256")] public string Sha { get; set; } = "";
        [JsonProperty("bytes")] public int Bytes { get; set; }

        /// <summary>The message `pack`: the name, to the end of the frame.</summary>
        public static PackName Read(WireReader r) => Parse(r.ReadUtf8(r.Remaining, "pack"));

        /// <summary>Null for one that could name a file of ours, or nothing.</summary>
        public static PackName Parse(string json)
        {
            PackName p;
            try { p = JsonConvert.DeserializeObject<PackName>(json); }
            catch (JsonException) { return null; }
            bool plain = p != null && p.Sha?.Length == 64 && p.Sha.All(c => c is >= '0' and <= '9' or >= 'a' and <= 'f')
                && !string.IsNullOrEmpty(p.Place) && p.Place.All(c => c is >= 'a' and <= 'z' or >= '0' and <= '9' or '-' or '_')
                && p.Bytes is > 0 and < 200_000_000;
            return plain ? p : null;
        }

        public string File => $"{Place}-{Sha[..24]}.pack";

        /// <summary>Where it is: the server of the /ws address.</summary>
        public string Url(string ws)
        {
            var b = new UriBuilder(ws) { Path = $"/pack/{Place}/{Sha}", Query = "" };
            bool plain = b.Uri.IsDefaultPort;
            b.Scheme = b.Scheme == "wss" ? "https" : "http";
            if (plain) b.Port = -1;
            return b.Uri.ToString();
        }

        public bool Matches(byte[] file)
        {
            if (file.Length != Bytes) return false;
            using var sha = SHA256.Create();
            return string.Concat(sha.ComputeHash(file).Select(b => b.ToString("x2"))) == Sha;
        }
    }

    public sealed class WorldPack
    {
        /// <summary>The section `plan`.</summary>
        public sealed class Plan
        {
            [JsonProperty("nodes")] public Node[] Nodes = Array.Empty<Node>();
            [JsonProperty("sites")] public Site[] Sites = Array.Empty<Site>();
            [JsonProperty("ways")] public Way[] Ways = Array.Empty<Way>();
            [JsonProperty("bridges")] public Way[] Bridges = Array.Empty<Way>();
            [JsonProperty("flora")] public FloraKind[] Flora = Array.Empty<FloraKind>();
        }

        public class Site
        {
            [JsonProperty("id")] public string Id = "";
            [JsonProperty("type")] public string Type = "";
            [JsonProperty("lon")] public double Lon;
            [JsonProperty("lat")] public double Lat;
            [JsonProperty("height")] public double Height;
            [JsonProperty("label")] public string Label = "";
            public Vec3 Dir => WorldPack.Dir(Lon, Lat);
        }

        public sealed class Node : Site
        {
            [JsonProperty("name")] public string Name = "";
            [JsonProperty("owner")] public string Owner = "";
        }

        /// <summary>A road, a path, a lane of a town, or a bridge (its two ends).</summary>
        public sealed class Way
        {
            [JsonProperty("id")] public string Id = "";
            [JsonProperty("way")] public string Of = "";
            [JsonProperty("kind")] public string Kind = "";
            [JsonProperty("width")] public double Width;
            [JsonProperty("water")] public double Water;
            [JsonProperty("line")] public double[] Line = Array.Empty<double>();
            public int Count => Line.Length / 3;
            public Vec3 Dir(int i) => WorldPack.Dir(Line[3 * i], Line[3 * i + 1]);
            public double Height(int i) => Line[3 * i + 2];
        }

        public FineGround Ground { get; private set; }
        public Plant[] Flora { get; private set; }
        public Plan Map { get; private set; }
        public Sim.Collider[] Built { get; private set; } // what the server stood there
        public Prop[] Props { get; private set; }
        private byte[] _cover;

        /// <summary>The direction of a point of the map: north is +Z, longitude 0 is +Y.</summary>
        public static Vec3 Dir(double lon, double lat)
        {
            lon *= Math.PI / 180;
            lat *= Math.PI / 180;
            return new Vec3(Math.Cos(lat) * Math.Sin(lon), Math.Cos(lat) * Math.Cos(lon), Math.Sin(lat));
        }

        /// <summary>How wet, how red and how cold the land is, 0 to 1.</summary>
        public (float Wet, float Red, float Cold) Cover(Vec3 d)
        {
            TerrainField.FaceOf(d, out int face, out double u, out double v);
            int w = Ground.N + 1;
            int c = (int)Math.Round((u + 1) / 2 * Ground.N), r = (int)Math.Round((v + 1) / 2 * Ground.N), i = (face * w + r) * w + c;
            int all = Face.Count * w * w;
            return (_cover[i] / 255f, _cover[all + i] / 255f, _cover[2 * all + i] / 255f);
        }

        /// <summary>The trees and rocks as solids. Slow: not on the frame's thread.</summary>
        public Sim.Collider[] Woods()
        {
            var all = new Sim.Collider[Flora.Length];
            System.Threading.Tasks.Parallel.For(0, all.Length, i => all[i] = Flora[i].Solid(Map.Flora[Flora[i].Kind], Ground));
            return all;
        }

        /// <summary>The most a world file may unpack to: 400 MB, where the game's own have tens.</summary>
        private const int MaxPlain = 400_000_000;

        /// <summary>Takes a file apart. Slow: not on the frame's thread.</summary>
        public static WorldPack Read(byte[] file)
        {
            using var plain = new MemoryStream();
            using (var zip = new GZipStream(new MemoryStream(file), CompressionMode.Decompress))
            {
                var some = new byte[1 << 16];
                for (int n; (n = zip.Read(some, 0, some.Length)) > 0;)
                {
                    if (plain.Length + n > MaxPlain) throw new FormatException("world file: too large");
                    plain.Write(some, 0, n);
                }
            }
            byte[] b = plain.GetBuffer();
            int size = (int)plain.Length;
            if (size < 4 || Encoding.ASCII.GetString(b, 0, 4) != "SAP1") throw new FormatException("not a world file");
            var part = new Dictionary<string, byte[]>();
            for (int at = 4; at < size;)
            {
                int n = b[at];
                string name = Encoding.ASCII.GetString(b, at + 1, n);
                int len = (int)BinaryPrimitives.ReadUInt32LittleEndian(b.AsSpan(at + 1 + n));
                at += 5 + n;
                if (len < 0 || at + len > size) throw new FormatException("world file: cut short in " + name);
                part[name] = b.AsSpan(at, len).ToArray();
                at += len;
            }
            var p = new WorldPack
            {
                Ground = FineGround.Read(part["ground"], part["water"]),
                Flora = Plant.Read(part["flora"]),
                Map = JsonConvert.DeserializeObject<Plan>(Encoding.UTF8.GetString(part["plan"])),
                _cover = part["cover"],
            };
            if (p.Flora.Any(f => f.Kind >= p.Map.Flora.Length)) throw new FormatException("flora: a kind without a row");
            Net.Collider[] rows = Decode.ColliderRows(new WireReader(part["colliders"]));
            p.Built = Array.ConvertAll(rows, c => new Sim.Collider
            {
                Kind = (Sim.ColliderKind)c.Kind,
                Center = new Vec3(c.CenterX, c.CenterY, c.CenterZ),
                Half = new Vec3(c.HalfX, c.HalfY, c.HalfZ),
                Rot = new Quat(c.QuatX, c.QuatY, c.QuatZ, c.QuatW),
            });
            p.Props = Decode.PropRows(new WireReader(part["props"]));
            return p;
        }
    }
}
