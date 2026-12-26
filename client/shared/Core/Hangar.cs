// The ports where vehicles are put away and brought out by a lift, as far as no
// engine is needed (docs/HANGARS.md): where their pads and kiosks are, what we
// were told of lifts and lines, what one may ask at a kiosk, and the words for
// all of it. The server decides (server/internal/server/hangar.go).

using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>A pad or a kiosk: its middle on the floor, and how it lies. +Z is where a nose or a front points.</summary>
    public readonly struct PortPose
    {
        public readonly Vec3 Pos, Up, Ahead;
        public PortPose(Vec3 pos, Vec3 up, Vec3 ahead) { Pos = pos; Up = up; Ahead = ahead; }
        public Quat Rot => Quat.FromBasis(Vec3.Cross(Up, Ahead), Up, Ahead);

        /// <summary>The server's newPorts. `ground` is the planet's, and not asked for a station's.</summary>
        public static PortPose Of(PortDef port, PortSpot spot, Defs defs, TerrainField ground)
        {
            double turn = spot.Yaw * Math.PI / 180;
            if (port.Station)
            {
                Deck deck = defs.Places.SelectMany(p => p.Stations).First(s => s.Id == port.Id).Deck;
                return new PortPose(deck.At(spot.At[0], 0, spot.At[1]), deck.Up, deck.North * Math.Cos(turn) + deck.East * Math.Sin(turn));
            }
            double[] zone = port.Zone == "" ? null : defs.Security.Find(z => z.Zone == port.Zone)?.Dir;
            Vec3 up = zone == null ? new Vec3(0, 1, 0) : new Vec3(zone[0], zone[1], zone[2]).Normalized();
            // The zone's frame, and again at the spot.
            Vec3 Level(Vec3 v, Vec3 at) => (v - at * Vec3.Dot(v, at)).Normalized();
            Vec3 north = Level(new Vec3(0, 0, 1), up);
            double r = defs.Places?.Find(p => p.Id == port.Place)?.Radius ?? ground.Datum;
            Vec3 dir = (up * r + Vec3.Cross(up, north) * spot.At[0] + north * spot.At[1]).Normalized();
            north = Level(north, dir);
            return new PortPose(dir * (ground.SampleRadius(dir) + spot.Height), dir, north * Math.Cos(turn) + Vec3.Cross(dir, north) * Math.Sin(turn));
        }

        /// <summary>p as it is seen from here: x to the side, y up, z ahead.</summary>
        public Vec3 In(Vec3 p) { Vec3 d = p - Pos; return new Vec3(Vec3.Dot(d, Vec3.Cross(Up, Ahead)), Vec3.Dot(d, Up), Vec3.Dot(d, Ahead)); }

        /// <summary>In or above the opening of a lift, or within `margin` of it.</summary>
        public bool Over(Vec3 p, double margin = 0)
        {
            Vec3 at = In(p);
            return Math.Abs(at.X) < PortDef.LiftHalfX + margin && Math.Abs(at.Z) < PortDef.LiftHalfZ + margin && at.Y > -1 && at.Y < 6;
        }

        /// <summary>What stops everybody while the lift moves.</summary>
        public Sim.Collider Box => new Sim.Collider
        {
            Kind = Sim.ColliderKind.Box, Center = Pos + Up * (PortRules.High / 2), Rot = Rot,
            Half = new Vec3(PortDef.LiftHalfX, PortRules.High / 2, PortDef.LiftHalfZ),
        };
    }

    /// <summary>What we were told of the lifts and lines in this place.</summary>
    public sealed class PortBoard
    {
        /// <summary>A lift that moves with Vehicle on it.</summary>
        public sealed class Move
        {
            public uint Vehicle;
            public LiftNote Note;
            /// <summary>What it stops people with; null where we do not know its pad.</summary>
            public Sim.Collider? Box;
            /// <summary>Seconds since it began, by the clock that bodies are drawn on; below 0 before that has come to it.</summary>
            public double Since(double now) => now - Note.Tick / (double)Rules.TickHz;
        }

        private readonly List<Move> _moves = new List<Move>();
        private readonly Dictionary<string, int> _lines = new Dictionary<string, int>();

        public IReadOnlyList<Move> Moves => _moves;
        /// <summary>Our own order: the port, our place from 1 and the vehicle; Position 0 for none.</summary>
        public PortNote Order { get; private set; } = new PortNote();

        public Move Lifted(uint vehicle, string json)
        {
            LiftNote note = Read<LiftNote>(json);
            if (note == null || note.Port == "") return null;
            _moves.RemoveAll(m => m.Note.Port == note.Port && m.Note.Pad == note.Pad);
            var move = new Move { Vehicle = vehicle, Note = note };
            _moves.Add(move);
            return move;
        }

        /// <summary>One event `port`. Returns it when it has a word for us.</summary>
        public PortNote Told(string json)
        {
            PortNote note = Read<PortNote>(json);
            if (note == null || note.Port == "") return null;
            if (note.Reason != "") return note;
            _lines[note.Port] = note.Line;
            // Whoever waits is told their place each time, so a note without one says that we do not.
            if (note.Position > 0) Order = note;
            else if (Order.Port == note.Port) Order = new PortNote();
            return null;
        }

        public int Line(string port) => _lines.TryGetValue(port, out int n) ? n : 0;
        public Move On(string port, int pad) => _moves.Find(m => m.Note.Port == port && m.Note.Pad == pad);
        public Move With(uint vehicle) => vehicle == 0 ? null : _moves.Find(m => m.Vehicle == vehicle);
        /// <summary>Forgets those that are over. One that went down stays a second more: word that it is gone may be later than that.</summary>
        public void Pass(double now) { if (_moves.Count > 0) _moves.RemoveAll(m => m.Since(now) >= PortRules.Seconds + (m.Note.Out ? 0 : 1)); }
        /// <summary>Another place, or a new join: it tells us its own.</summary>
        public void Clear() { _moves.Clear(); _lines.Clear(); Order = new PortNote(); }

        private static T Read<T>(string json) where T : class
        {
            try { return JsonConvert.DeserializeObject<T>(json); }
            catch (JsonException) { return null; }
        }
    }

    public enum PortAsk { Fetch, Store, Leave, Nothing }

    /// <summary>The button of one of ours: what it asks for, what it says, and under it why not, or what else there is to know.</summary>
    public readonly struct PortOffer
    {
        public readonly PortAsk Ask;
        public readonly string Text, Note;
        public PortOffer(PortAsk ask, string text, string note = "") { Ask = ask; Text = text; Note = note; }
    }

    public static class PortRules
    {
        /// <summary>A lift's way, s, and how high nobody gets over it meanwhile, m; from how near a kiosk works.</summary>
        public const double Seconds = 8, High = 2.5, Kiosk = 3;

        /// <summary>
        /// What can be asked for v. `kiosk` is the one we stand at, null away from any. `inPort`: v stands
        /// on its ground, and `moves`: on a lift that does.
        /// </summary>
        public static PortOffer Offer(OwnVehicle v, PortDef kiosk, bool inPort, bool moves, PortNote order, Func<string, string> portName)
        {
            if (order.Position > 0 && order.Vehicle == v.Id) return new PortOffer(PortAsk.Leave, "LEAVE THE LINE", Place(order));
            bool stored = v.State == OwnVehicle.Towed;
            string text = stored ? "TAKE OUT" : "STORE";
            if (moves) return new PortOffer(PortAsk.Nothing, text, "It is on the lift");
            if (kiosk == null) return new PortOffer(PortAsk.Nothing, text, "At a kiosk");
            if (stored)
                return v.Port != kiosk.Id ? new PortOffer(PortAsk.Nothing, text, v.Port == "" ? "It is stored at no port" : "It is stored at " + portName(v.Port))
                    : order.Position > 0 ? new PortOffer(PortAsk.Nothing, text, "You wait for another one") : new PortOffer(PortAsk.Fetch, text);
            return inPort ? new PortOffer(PortAsk.Store, text) : new PortOffer(PortAsk.Nothing, text, "It does not stand at this port");
        }

        public static string Place(PortNote order) => $"Place {order.Position} of {Math.Max(order.Line, order.Position)} in the line";

        /// <summary>A line of a kiosk's screen, `whose` empty for a free pad.</summary>
        public static string Pad(int no, string whose, PortBoard.Move move) =>
            $"{no:00}  •  " + (whose == "" ? "free" : whose + (move == null ? "" : move.Note.Out ? " coming up" : " going down"));

        public static string Waiting(int line) => line == 0 ? "Nobody waits" : line == 1 ? "1 waits for a pad" : $"{line} wait for a pad";

        /// <summary>"Kade's Lumen Scout"; without an owner only what it is.</summary>
        public static string Whose(string owner, string vehicle) => string.IsNullOrEmpty(owner) ? vehicle : $"{owner}'s {vehicle}";

        /// <summary>Why it was refused, null for a code that means the same everywhere. `seated`: asked from the driver's seat.</summary>
        public static string Refusal(string code, bool store, bool seated) => code switch
        {
            "out_of_range" => seated ? "stand on a pad with a lift" : "go to a kiosk",
            "not_here" => store ? "it does not stand at this port" : "it is stored at another port",
            "in_world" => "it is out already",
            "busy" => store ? "the lift there moves" : "you wait for another one",
            "occupied" => "somebody sits in it",
            "moving" => "it has to stand still, on the ground",
            "alarm" => "not so soon after a break-in",
            _ => null,
        };

        /// <summary>A command that worked: what happens now.</summary>
        public static string Done(string vehicle, bool store, int pad, int position, int of) =>
            position > 0 ? $"every pad is taken: you are number {position} of {of} in the line"
            : pad > 0 ? $"your {vehicle} {(store ? "goes down" : "comes up")} on pad {pad:00}"
            : store ? $"the port's tug puts your {vehicle} away" : "you are out of the line";

        /// <summary>What the port has to tell us by itself.</summary>
        public static string Told(string reason, string vehicle, string port) => reason switch
        {
            PortNote.Idle => $"YOUR {vehicle.ToUpperInvariant()} STOOD EMPTY FOR 10 MINUTES and was stored at {port}",
            PortNote.Unused => $"NOBODY TOOK YOUR {vehicle.ToUpperInvariant()}, it was stored again at {port}",
            PortNote.Left => $"YOU LEFT, your place in the line at {port} is gone",
            _ => null,
        };
    }
}
