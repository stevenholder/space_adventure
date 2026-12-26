// Vehicles as things in the world (#336, docs/VEHICLES.md): which are ours, what
// the prompt offers at one, changing seats, where ours stand, and the word that
// one was taken. The rules themselves are in client/shared/Core/Vehicles.cs.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private readonly OwnVehicles _owned = new OwnVehicles();
        private VehiclesTab _garage;
        private readonly Queue<string> _takenLines = new Queue<string>();
        private double _takenSince = -1;
        private const double TakenSeconds = 10;

        /// <summary>The vehicle we sit in stands still, by its last row (the server's rule: grounded, under 0.5 m/s).</summary>
        private bool _seatAtRest;
        /// <summary>F went down in a seat: held it changes the seat, let go it gets us out.</summary>
        private double _seatPress = -1;
        /// <summary>The vehicle we last asked a seat of: if it is new on our list, that is why.</summary>
        private uint _boarding;

        private void AskSeat(uint vehicle, ushort seat)
        {
            _boarding = vehicle;
            _net.Send(Encode.Board(vehicle, seat));
        }

        private void VehiclesReady()
        {
            _interact.Sight = SightOf;
            _interact.Kiosks = KiosksHere;
            _interact.Busy = _lifted.Contains;
            _views.Mine = _owned.Mine;
            _views.Side = SideOf;
        }

        private void GarageReady()
        {
            _garage = new VehiclesTab(_icons)
            {
                Rows = GarageRows,
                PinName = () => _map.Pin?.Name,
                TogglePin = r => _map.TogglePin(new HavenStop(VehiclesTab.PinOf(r), "Where you left it", r.Pin.Value, true)),
                Refresh = () => _locker?.Refresh(),
                Kiosk = () => KioskHere()?.Name,
                Ask = AskPort,
            };
        }

        private VehicleSight SightOf(EntityView v) => new VehicleSight
        {
            Whose = VehicleRules.WhoseIs(_owned.Mine(v.Id), v.Owner, v.PublicKind,
                name => _partyState.Members.Exists(m => m.name == name && m.id != _net.EntityId)),
            Owner = v.Owner,
            Def = _character.Defs.Vehicle(v.Label),
            Safe = SafeAt(Frame.Where(v.Root.GlobalPosition)),
            Seated = _views.SeatedIn(v.Id),
            Shut = _owned.Of(v.Id)?.Locked ?? _barred.Contains(v.Id),
            Kit = BreachKit() != null,
        };

        // ---- seats -------------------------------------------------------------

        /// <summary>A tap on a vehicle: the seat its prompt spoke of.</summary>
        private void EnterVehicle(EntityView v)
        {
            VehicleSight s = SightOf(v);
            ushort seat = IsFerry(v.Id) && _interact.Seat != 0 ? _interact.Seat : s.Enter;
            _barred.Remove(v.Id); // try the door again: its owner may have opened it
            if (seat == 0) VehicleNotice(VehicleRules.NoSeat(s));
            else AskSeat(v.Id, seat);
        }

        private void OpenHold(EntityView v)
        {
            VehicleSight s = SightOf(v);
            if (s.LockedOut) { BreakIn(v, s); return; }
            if (!s.HoldOpens)
            {
                VehicleNotice(s.Whose == Whose.Theirs && (s.Def?.Cargo ?? 0) > 0 ? $"only {s.Owner} and their party open this hold here" : "this vehicle has no cargo hold");
                return;
            }
            _chestView.OpenOn(v.Id, CargoOf(v));
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
        }

        private bool SeatSight(out VehicleSight sight)
        {
            sight = default;
            if (_seat == 0 || !_views.TryGet(_seatVehicle, out EntityView v) || v.Root == null) return false;
            sight = SightOf(v);
            sight.Seated[_seat] = _views.LabelOf(_net.EntityId); // our own row may be a moment behind
            return true;
        }

        private (uint Vehicle, ushort Seat, string Text) _hint;
        private double _hintSince;
        /// <summary>How much of the hint in a seat is drawn, 1..0.</summary>
        private float _hintShows = 1;

        /// <summary>What F does in this seat: for a few seconds, and again when that changes (the driver left: the wheel is free). The ferry's line is news and stays.</summary>
        private string SeatHint()
        {
            _hintShows = 1;
            string key = Binds.Name(Binds.Of("interact"));
            if (IsFerry(_seatVehicle)) return FerryHint(_seatVehicle);
            if (!SeatSight(out VehicleSight s)) return "";
            var hint = (_seatVehicle, _seat, VehicleRules.Inside(key, s, _seat, _seatAtRest) + VehicleRules.LockHint(Binds.Name(Binds.Of("lock")), s) + PilotHint() + StoreHint());
            if (hint != _hint) { _hint = hint; _hintSince = Clock.Now; }
            _hintShows = (float)VehicleRules.HintShows(Clock.Now - _hintSince);
            return _hintShows > 0 ? hint.Item3 : "";
        }

        /// <summary>F in a seat. With no other seat to go to it gets us out at once, at any speed (GDD; C32).</summary>
        private void PressInSeat()
        {
            if (SeatSight(out VehicleSight s) && s.Change(_seat, _seatAtRest) != 0) _seatPress = Clock.Now;
            else _net.Send(Encode.Disembark());
        }

        private void SeatPressFrame(bool held)
        {
            if (_seatPress < 0) return;
            if (_seat == 0) { _seatPress = -1; return; }
            if (!held)
            {
                _seatPress = -1;
                _net.Send(Encode.Disembark());
            }
            else if (Clock.Now - _seatPress >= StructureRules.HoldSeconds)
            {
                _seatPress = -1;
                ushort to = SeatSight(out VehicleSight s) ? s.Change(_seat, _seatAtRest) : (ushort)0;
                if (to != 0) AskSeat(_seatVehicle, to);
            }
        }

        private void VehicleNotice(string text)
        {
            _interact.Notice = text;
            _noticeUntil = Clock.Now + 3;
        }

        private string VehicleName(string def) => _character.Defs.Vehicle(def)?.Name ?? "vehicle";

        // ---- the two events ----------------------------------------------------

        private void OnVehicles(string json)
        {
            foreach (OwnVehicle v in _owned.Told(json, _here?.Id))
                if (v.Entity != 0 && v.Entity == _boarding) VehicleNotice($"this {VehicleName(v.Def).ToLowerInvariant()} is yours now");
            GarageChanged();
        }

        private void OnVehicleTaken(string json)
        {
            VehicleTaken t = _owned.Taken(json);
            if (t == null) return;
            _alarms.Gone(t.Id);
            GarageChanged();
            _takenLines.Enqueue(TakenLine(VehicleName(t.Def), t.By));
            GD.Print($"vehicle: {t.Def} taken by {t.By}");
        }

        internal static string TakenLine(string vehicle, string by) =>
            $"YOUR {vehicle.ToUpperInvariant()} WAS TAKEN by {(string.IsNullOrEmpty(by) ? "somebody" : by)}, with what is in its hold";

        /// <summary>
        /// The line to show now, null for none. Each has its full time on
        /// screen, from when there is a world to see: they come at sign-in too.
        /// </summary>
        private string TakenBanner()
        {
            if (_takenLines.Count == 0 || !_worldBuilt || _net.State != LinkState.Joined) return null;
            if (_takenSince < 0) { _takenSince = Clock.Now; _sfx.Play("ui.notify"); }
            if (Clock.Now - _takenSince < TakenSeconds) return _takenLines.Peek();
            _takenLines.Dequeue();
            _takenSince = -1;
            return null;
        }

        // ---- where ours are ----------------------------------------------------

        /// <summary>Ours that stand in this world, seen or not, except the one we sit in.</summary>
        private IEnumerable<(OwnVehicle v, Vector3 at)> OwnStanding()
        {
            foreach (OwnVehicle v in _owned.All)
            {
                if (_seat != 0 && v.Entity == _seatVehicle) continue;
                if (_views.TryGet(v.Entity, out EntityView view) && view.Root != null) yield return (v, Frame.Site(view.Root));
                else if (v.Stands && v.Entity != 0 && (_here == null || v.Place == _here.Id))
                    yield return (v, Frame.ToGodot(new Vec3(v.Pos[0], v.Pos[1], v.Pos[2])));
            }
        }

        /// <summary>Metres to walk or drive on the ground, straight on when one of the two is above it.</summary>
        private double MetresTo(Vector3 me, Vector3 at)
        {
            float ground = (float)_terrain.Datum;
            bool walk = _here?.Space != true && Math.Abs(me.Length() - ground) < ground * 0.2f && Math.Abs(at.Length() - ground) < ground * 0.2f;
            return walk ? me.AngleTo(at) * me.Length() : me.DistanceTo(at);
        }

        /// <summary>The compass has room for the nearest one of each kind; the map shows them all.</summary>
        private IEnumerable<(string name, Vector3 at)> OwnMarkers(Vector3 me) =>
            OwnStanding().Select(o => (o.v, o.at, metres: MetresTo(me, o.at))).GroupBy(o => o.v.Def)
                .Select(g => g.OrderBy(o => o.metres).First())
                .Select(o => ($"YOUR {VehicleName(o.v.Def).ToUpperInvariant()} {SkyBody.Distance(o.metres)}", o.at));

        private IEnumerable<MapMarker> OwnMapMarkers() => OwnStanding().Select(o =>
        {
            bool air = _character.Defs.Vehicle(o.v.Def)?.Moves == "air";
            return new MapMarker(o.at, air ? EntityType.Ship : EntityType.Vehicle,
                (_alarms.Of(o.v.Id, Clock.Now) != null ? "ALARM  " : "") + "Your " + VehicleName(o.v.Def), air ? "ship" : "rover");
        }).Concat(FriendsAlarms().Select(m => new MapMarker(m.at, EntityType.Vehicle, $"ALARM  {m.alarm.Owner}'s {VehicleName(m.alarm.Def)}",
            _character.Defs.Vehicle(m.alarm.Def)?.Moves == "air" ? "ship" : "rover")));

        /// <summary>All of ours in words, for the map's list.</summary>
        private List<(string name, string where)> OwnRows(Vector3 me)
        {
            var standing = OwnStanding().ToDictionary(o => o.v, o => MetresTo(me, o.at));
            List<string> names = OwnNames();
            return _owned.All.Select((v, i) => (names[i], WhereOurs(v, standing.TryGetValue(v, out double m) ? m : -1)
                + (_seat != 0 && v.Entity == _seatVehicle ? "" : _alarms.Of(v.Id, Clock.Now) != null ? ", ALARM" : v.Locked || !(_character.Defs.Vehicle(v.Def)?.Lock > 0) ? "" : ", unlocked"))).ToList();
        }

        private List<string> OwnNames() => VehicleRules.Numbered(_owned.All.Select(v => VehicleName(v.Def)));

        private string WhereOurs(OwnVehicle v, double metres) =>
            _seat != 0 && v.Entity == _seatVehicle ? "you are in it" : VehicleRules.Where(v, _here?.Id, metres, SkyBody.Distance, PlaceName, PortName);

        /// <summary>The same for the screen beside the backpack.</summary>
        private List<GarageRow> GarageRows()
        {
            Vector3 me = Frame.ToGodot(Viewer.Pos);
            var standing = OwnStanding().ToDictionary(o => o.v, o => o.at);
            List<string> names = OwnNames();
            PortDef kiosk = KioskHere();
            return _owned.All.Select((v, i) =>
            {
                bool stands = standing.TryGetValue(v, out Vector3 at), alarm = _alarms.Of(v.Id, Clock.Now) != null;
                VehicleDef def = _character.Defs.Vehicle(v.Def);
                bool inPort = kiosk != null && stands && InPort(kiosk, new Vec3(at.X, at.Y, at.Z));
                return new GarageRow(v.Id, names[i], WhereOurs(v, stands ? MetresTo(me, at) : -1) + (stands ? " away" : ""), VehicleRules.LockWords(v, def, alarm),
                    _here == null || v.Place == _here.Id, alarm, def, stands && _here?.Space != true ? at : null)
                {
                    AtPort = kiosk != null && (inPort || v.State == OwnVehicle.Towed && v.Port == kiosk.Id), Kg = v.Kg,
                    Offer = PortRules.Offer(v, kiosk, inPort, _ports.With(v.Entity) != null, _ports.Order, PortName),
                };
            }).ToList();
        }

        /// <summary>Our list has changed: the screen follows, and a pin does not stay where nothing of ours stands.</summary>
        private void GarageChanged()
        {
            if (_map.Pin is { } pin && pin.Name.StartsWith("Your ") && !OwnStanding().Any(o => o.at.DistanceTo(pin.Pos) < 5)) _map.TogglePin(pin);
            if (_locker?.InSection == true) _locker.Refresh();
        }
    }
}
