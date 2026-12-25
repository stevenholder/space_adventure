// Vehicle locks (#338, docs/VEHICLES.md "Locks and breaking in"): the owner's
// key, a stranger's locked door, breaking in with a kit, and the alarm as it is
// heard, seen, read and marked. The rules are in client/shared/Core/Vehicles.cs.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private const string BreachItem = "tool.breach";

        private readonly VehicleAlarms _alarms = new VehicleAlarms();
        /// <summary>Strangers' vehicles whose door did not open for us. Nothing says so before one tries.</summary>
        private readonly HashSet<uint> _barred = new HashSet<uint>();
        private readonly Dictionary<uint, Howl> _howls = new Dictionary<uint, Howl>();
        /// <summary>A break-in of ours runs.</summary>
        private bool _breaching;
        /// <summary>The vehicle whose lock we asked to be broken.</summary>
        private uint _breachOf;
        private double _lockPress = -1;
        private bool _askedAuto;

        private void ForgetLocks()
        {
            _alarms.Clear();
            _barred.Clear();
            _breaching = false;
            _breachOf = 0;
            _lockPress = -1;
        }

        // ---- the owner's key ---------------------------------------------------

        /// <summary>The vehicle of ours that the key is for: the one we sit in, else the one we look at.</summary>
        private OwnVehicle KeyFits()
        {
            OwnVehicle v = _owned.Of(_seat != 0 ? _seatVehicle : _interact.Target);
            return v != null && _character.Defs.Vehicle(v.Def)?.Lock > 0 ? v : null;
        }

        /// <summary>A tap turns the lock; held, the key switches whether it locks itself behind the last one out.</summary>
        private void LockKeyFrame()
        {
            Key key = Binds.Of("lock");
            if (_input.Pressed(key) && !ModalOpen && !_map.Open && !_selfDowned && KeyFits() != null) _lockPress = Clock.Now;
            if (_lockPress < 0) return;
            bool held = _input.Held(key), auto = Clock.Now - _lockPress >= StructureRules.HoldSeconds;
            if (held && !auto) return;
            _lockPress = -1;
            TurnLock(auto);
        }

        private void TurnLock(bool auto)
        {
            if (KeyFits() is not { } v) return;
            _askedAuto = auto;
            string what = auto ? $"\"auto\":{(v.Auto ? "false" : "true")}" : $"\"locked\":{(v.Locked ? "false" : "true")}";
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.VehicleLock, $"{{\"vehicle\":{v.Entity},{what}}}"));
        }

        private void OnLockResult(CmdResult r)
        {
            if (!r.Ok) { VehicleNotice(LockRefusal(r)); return; }
            try
            {
                var o = JObject.Parse(r.Body);
                bool locked = (bool)o["locked"], auto = (bool)o["auto"];
                VehicleNotice(_askedAuto ? (auto ? "it locks itself behind you" : "it stays open behind you, until you lock it") : locked ? "locked" : "unlocked");
                _sfx.Play("ui.click");
            }
            catch (Exception e) when (e is Newtonsoft.Json.JsonException or ArgumentException or FormatException) { }
        }

        private static string LockRefusal(CmdResult r) =>
            r.StatusCode == Status.NotFound ? "it is gone" : VehicleRules.Refusal(ReasonCode(r.Body)) ?? Reason(r.Body);

        // ---- a stranger's door -------------------------------------------------

        /// <summary>The server's `locked` from outside. False: that was about the controls, not the door.</summary>
        private bool DoorShut(uint vehicle, ushort seat)
        {
            if (!_views.TryGet(vehicle, out EntityView v) || v.Root == null) return false;
            VehicleSight s = SightOf(v);
            if (s.Whose != Whose.Theirs || !(s.Def?.Lock > 0) || seat == 1 && s.Safe) return false;
            _barred.Add(vehicle);
            VehicleNotice(VehicleRules.Prompt(Binds.Name(Binds.Of("interact")), SightOf(v)));
            return true;
        }

        /// <summary>The kit to use: of those that are not worn out, the one with the least left.</summary>
        private ItemStack BreachKit() =>
            _character.Inventory?.Where(st => st.item == BreachItem && st.dur > 0).OrderBy(st => st.dur).FirstOrDefault();

        private void BreakIn(EntityView v, VehicleSight s)
        {
            if (s.Safe) { VehicleNotice(VehicleRules.Refusal("safe_zone")); return; }
            if (BreachKit() is not { } kit) { VehicleNotice(VehicleRules.Refusal("no_tool")); return; }
            _breachOf = v.Id;
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.VehicleBreach, $"{{\"vehicle\":{v.Id},\"uid\":{kit.uid}}}"));
        }

        private void OnBreachResult(CmdResult r)
        {
            if (!r.Ok)
            {
                if (ReasonCode(r.Body) is "not_locked" or "yours") _barred.Remove(_breachOf);
                VehicleNotice(LockRefusal(r));
                return;
            }
            _character.OnWallet(r.Body); // the kit's wear
            double secs = 0;
            try { secs = (double?)JObject.Parse(r.Body)["seconds"] ?? 0; }
            catch (Exception e) when (e is Newtonsoft.Json.JsonException or ArgumentException or FormatException) { }
            _breaching = true;
            _channelStart = Clock.Now;
            _channelEnd = Clock.Now + secs;
            _channelLabel = $"BREAKING IN  ·  stand still, {Binds.Name(Binds.Of("interact"))} to stop";
        }

        /// <summary>channel_end. False: it is not of a break-in.</summary>
        private bool OnBreachEnd(string json)
        {
            string reason;
            uint vehicle;
            try
            {
                var o = JObject.Parse(string.IsNullOrEmpty(json) ? "{}" : json);
                if ((string)o["kind"] != "breach") return false;
                reason = (string)o["reason"] ?? "";
                vehicle = (uint?)o["target"] ?? 0;
            }
            catch (Exception e) when (e is Newtonsoft.Json.JsonException or ArgumentException or FormatException or InvalidCastException or OverflowException) { return false; }
            _breaching = false;
            _channelStart = _channelEnd = -1;
            if (reason is "done" or "unlocked") _barred.Remove(vehicle);
            VehicleNotice(VehicleRules.BreachEnd(reason));
            GD.Print($"vehicle: break-in {reason}");
            return true;
        }

        // ---- the alarm ---------------------------------------------------------

        private string PlaceName(string id) => _character.Defs.Places?.Find(p => p.Id == id)?.Name ?? id;

        private void OnVehicleAlarm(string json)
        {
            if (_alarms.Told(json, Clock.Now) is not { } a) return;
            bool mine = _owned.All.Any(v => v.Id == a.Id) || a.Owner == _views.LabelOf(_net.EntityId);
            string there = _here != null && !string.IsNullOrEmpty(a.Place) && a.Place != _here.Id ? PlaceName(a.Place) : "";
            string line = VehicleRules.AlarmLine(a, VehicleName(a.Def), mine, there);
            _takenLines.Enqueue(line);
            GD.Print("vehicle: " + line);
        }

        /// <summary>Everything that howls and is near enough to be drawn has a siren and a light.</summary>
        private void AlarmFrame()
        {
            foreach (uint id in _alarms.Howling)
            {
                if (_howls.TryGetValue(id, out Howl on) && GodotObject.IsInstanceValid(on)) continue;
                if (!_views.TryGet(id, out EntityView v) || v.Root == null) continue;
                if (v.Model == null) continue; // the light goes on its roof
                _howls[id] = new Howl(_sfx, Roof(v));
                v.Root.AddChild(_howls[id]);
            }
            if (_howls.Count == 0) return;
            foreach (uint id in _howls.Keys.ToArray())
                if (!_alarms.Howling.Contains(id) || !GodotObject.IsInstanceValid(_howls[id]))
                {
                    if (GodotObject.IsInstanceValid(_howls[id])) _howls[id].QueueFree();
                    _howls.Remove(id);
                }
        }

        /// <summary>The middle of the drawn vehicle's top, in its own space.</summary>
        private static Vector3 Roof(EntityView v)
        {
            Transform3D home = v.Root.GlobalTransform.AffineInverse();
            Aabb? all = null;
            foreach (Node n in v.Model.FindChildren("*", "MeshInstance3D", true, false))
                if (n is MeshInstance3D { Mesh: not null } m && m.IsVisibleInTree())
                {
                    Aabb box = home * m.GlobalTransform * m.GetAabb();
                    all = all?.Merge(box) ?? box;
                }
            return all is { } a ? new Vector3(a.GetCenter().X, a.End.Y, a.GetCenter().Z) : new Vector3(0, 2.5f, 0);
        }

        /// <summary>Marked for an alarm and in this world: where it stands now if we see it, else where it stood.</summary>
        private IEnumerable<(VehicleAlarm alarm, Vector3 at)> AlarmsHere()
        {
            foreach (VehicleAlarm a in _alarms.Marks(Clock.Now))
            {
                if (_seat != 0 && a.Entity == _seatVehicle) continue;
                if (_here != null && !string.IsNullOrEmpty(a.Place) && a.Place != _here.Id) continue;
                if (a.Entity != 0 && _views.TryGet(a.Entity, out EntityView v) && v.Root != null) yield return (a, Frame.Site(v.Root));
                else if (a.Pos?.Length == 3) yield return (a, Frame.ToGodot(new Vec3(a.Pos[0], a.Pos[1], a.Pos[2])));
            }
        }

        private IEnumerable<(VehicleAlarm alarm, Vector3 at)> FriendsAlarms() => AlarmsHere().Where(m => !_owned.All.Any(v => v.Id == m.alarm.Id));

        private (string name, Vector3 at)? AlarmMarker(Vector3 me)
        {
            foreach (var (a, at) in AlarmsHere().OrderBy(m => MetresTo(me, m.at)))
            {
                string whose = _owned.All.Any(v => v.Id == a.Id) ? "YOUR" : a.Owner.ToUpperInvariant() + "'S";
                return ($"ALARM  {whose} {VehicleName(a.Def).ToUpperInvariant()} {SkyBody.Distance(MetresTo(me, at))}", at);
            }
            return null;
        }
    }

    /// <summary>A vehicle whose alarm is on: it howls, and an amber light flashes on its roof.</summary>
    internal sealed partial class Howl : Node3D
    {
        /// <summary>The server's number: everybody within 120 m hears it.</summary>
        public const float Hear = 120;
        private const double Beat = 0.9; // s, the siren's own

        private readonly OmniLight3D _lamp;
        private readonly MeshInstance3D _bulb;
        private readonly StandardMaterial3D _paint;

        public Howl() { }

        public Howl(Sfx sfx, Vector3 roof)
        {
            Position = roof + new Vector3(0, 0.06f, 0);
            var amber = new Color("ff9a2e");
            _paint = new StandardMaterial3D { AlbedoColor = new Color("5a3410"), EmissionEnabled = true, Emission = amber };
            _bulb = new MeshInstance3D { Mesh = new SphereMesh { Radius = 0.11f, Height = 0.22f }, MaterialOverride = _paint, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
            _lamp = new OmniLight3D { LightColor = amber, OmniRange = 14, Position = new Vector3(0, 0.5f, 0) };
            AddChild(_bulb);
            AddChild(_lamp);
            Ready += () => sfx.Siren(this, Hear);
        }

        public override void _Process(double delta)
        {
            if (_lamp == null) return;
            bool lit = Clock.Now % (Beat / 2) < Beat / 4;
            _lamp.LightEnergy = lit ? 5 : 0;
            _paint.EmissionEnergyMultiplier = lit ? 1.4f : 0.1f;
        }
    }
}
