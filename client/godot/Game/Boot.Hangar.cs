// The ports as one sees and uses them (#518, docs/HANGARS.md): the lift in each pad and the
// vehicle that goes up or down with it, what the kiosks' screens say, asking for a vehicle or
// putting one away, and the words of it. The rules and words are in client/shared/Core/Hangar.cs.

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
        private readonly PortBoard _ports = new PortBoard();
        private readonly List<PortView> _portViews = new List<PortView>();
        private IEnumerator<int> _portWork;
        private HavenPort _portPaint;
        /// <summary>What is on a lift that moves, this frame.</summary>
        private readonly HashSet<uint> _lifted = new HashSet<uint>();
        private double _storePress = -1;
        private (string Name, bool Store) _asked;
        private PortDef _kioskShown;

        /// <summary>A port that is drawn: its lifts and what its kiosks say.</summary>
        private sealed class PortView
        {
            public PortDef Def;
            /// <summary>What it stands on, and is built again with.</summary>
            public Node Ground, Props;
            public Node3D Root;
            public readonly FloorCut Cut = new FloorCut();
            public readonly List<PadView> Pads = new List<PadView>();
            public readonly List<(Label3D[] Rows, Label3D Line)> Screens = new List<(Label3D[], Label3D)>();
            public List<Transform3D> Open = new List<Transform3D>();
            public double Looked = -1;
        }

        private sealed class PadView
        {
            public int No;
            public HangarLift Lift;
            /// <summary>The plate is up; since when nobody's vehicle is on it, and since when it goes down for that.</summary>
            public bool Up;
            public double Left = -1, Shuts = -1;
            public PortBoard.Move Move;
            /// <summary>Whose vehicle is there, for the screen.</summary>
            public string Whose = "";
        }

        private string PlaceId => _here?.Id ?? _character.Defs.Planet?.Id;
        private string PortName(string id) => _character.Defs.Ports.Find(p => p.Id == id)?.Name ?? id;
        private IEnumerable<PortDef> PortsHere => _character.Defs.Ports.Where(p => p.Place == PlaceId && (p.Zone == "" || _character.Defs.Security.Exists(z => z.Zone == p.Zone)));
        private PortPose PoseOf(PortDef port, PortSpot spot) => PortPose.Of(port, spot, _character.Defs, _terrain);

        // ---- building them ------------------------------------------------------

        /// <summary>One step a frame, once the ground and the stations stand: the lifts of every port in sight, and the holes they will need.</summary>
        private void PortsFrame()
        {
            if (_portWork != null)
            {
                if (!_portWork.MoveNext()) _portWork = null;
                return;
            }
            if (!_worldBuilt || _startup != null || _landingWork != null || _stationWork != null || _aheadWork != null || _aheadFrames.Count > 0 || _character.Defs?.Ports == null) return;
            Node Under(PortDef p) => p.Station ? _stations.Find(s => s.Def.Id == p.Id).Node?.GetNodeOrNull("HavenStation")
                : !_standIn && p.Place == (_drawn?.Id ?? _character.Defs.Planet?.Id) ? _planet : null;
            foreach (PortView gone in _portViews.Where(v => !IsInstanceValid(v.Root) || !IsInstanceValid(v.Ground) || v.Ground != Under(v.Def) || v.Props != PropsOf(v.Def)).ToArray())
            {
                if (IsInstanceValid(gone.Root)) gone.Root.QueueFree();
                _portViews.Remove(gone);
            }
            foreach (PortDef p in _character.Defs.Ports)
                if (!_portViews.Exists(v => v.Def.Id == p.Id) && Under(p) is { } ground)
                {
                    _portWork = BuildPort(p, ground).GetEnumerator();
                    return;
                }
        }

        private Node PropsOf(PortDef p) => p.Station ? null : _structures.Props;

        private IEnumerable<int> BuildPort(PortDef def, Node ground)
        {
            var view = new PortView { Def = def, Ground = ground, Props = PropsOf(def), Root = new Node3D { Name = "Port " + def.Id } };
            _portPaint ??= new HavenPort();
            (def.Station ? ground : _scenery).AddChild(view.Root);
            _portViews.Add(view);
            foreach (bool _ in _assets.PrepareModel(HangarLift.Asset)) yield return -1;
            Transform3D At(PortSpot spot)
            {
                if (def.Station) return new Transform3D(new Basis(Vector3.Up, Mathf.DegToRad((float)spot.Yaw)), new((float)spot.At[0], 0, (float)spot.At[1]));
                PortPose pose = PortPose.Of(def, spot, _character.Defs, _drawnField);
                return new Transform3D(Frame.BasisOf(pose.Rot), Frame.ToGodot(pose.Pos));
            }
            foreach (PortSpot pad in def.Pads.Take(FloorCut.Most))
            {
                if (!IsInstanceValid(view.Root)) yield break;
                view.Pads.Add(new PadView { No = pad.No, Lift = new HangarLift(_assets, _portPaint, view.Root, At(pad), _sfx) });
                yield return 1;
            }
            foreach (PortSpot spot in def.Kiosks)
            {
                if (!IsInstanceValid(view.Root)) yield break;
                var kiosk = new Node3D { Name = "kiosk", Transform = At(spot) };
                view.Root.AddChild(kiosk);
                // The ground's zone draws its own (relay.json).
                if (def.Station) _assets.Attach(PortKiosk.Asset, kiosk, model => { _portPaint.Finish(model, false); foreach (var mesh in AssetRegistry.Descendants<MeshInstance3D>(model)) mesh.VisibilityRangeEnd = 250; });
                view.Screens.Add(PortKiosk.Write(kiosk, def.Name, view.Pads.Count));
                yield return 1;
            }
            Transform3D[] pads = view.Pads.Select(p => p.Lift.Root.GlobalTransform).ToArray();
            foreach (int step in view.Cut.Find(def.Station ? ground : _scenery, pads, view.Root))
            {
                yield return step;
                if (!IsInstanceValid(view.Root)) yield break;
            }
            if (DisplayServer.GetName() != "headless")
            {
                // One small picture from above with everything in it that a lift needs, so that the
                // first one does not have to wait for the graphics card.
                var eye = new SubViewport { Size = new(96, 96), Msaa3D = GetViewport().Msaa3D, RenderTargetUpdateMode = SubViewport.UpdateMode.Always };
                AddChild(eye);
                Vector3 middle = pads.Aggregate(Vector3.Zero, (sum, p) => sum + p.Origin) / pads.Length, up = pads[0].Basis.Y;
                var camera = new Camera3D { Fov = 125, Far = 120 };
                eye.AddChild(camera);
                camera.LookAtFromPosition(middle + up * 11, middle, pads[0].Basis.Z);
                camera.MakeCurrent();
                view.Cut.Wear(true);
                for (int i = 0; i < 4; i++) yield return 1;
                if (IsInstanceValid(view.Root) && view.Open.Count == 0) view.Cut.Wear(false);
                eye.QueueFree();
            }
            GD.Print($"hangar: {def.Id}: {view.Pads.Count} lifts, {view.Cut.Surfaces} surfaces over them in {view.Cut.Materials} materials");
        }

        // ---- the lifts ----------------------------------------------------------

        private void OnLift(uint vehicle, string json)
        {
            if (_ports.Lifted(vehicle, json) is not { } move) return;
            PortDef port = PortsHere.FirstOrDefault(p => p.Id == move.Note.Port);
            PortSpot pad = port?.Pads.FirstOrDefault(p => p.No == move.Note.Pad);
            if (pad != null) move.Box = PoseOf(port, pad).Box;
            GD.Print($"hangar: {move.Note.Port} pad {move.Note.Pad} {move.Note.Dir} with {vehicle} since {move.Since(ServerNow):0.00} s");
        }

        /// <summary>Per frame, once the vehicles have their places: on a lift they go up and down with it.</summary>
        private void LiftFrame()
        {
            PortsFrame();
            KioskFrame();
            double now = ServerNow;
            _ports.Pass(now);
            _lifted.Clear();
            foreach (PortBoard.Move m in _ports.Moves) _lifted.Add(m.Vehicle);
            foreach (PortView port in _portViews)
            {
                if (!IsInstanceValid(port.Root)) continue;
                bool here = port.Def.Place == PlaceId;
                bool look = Clock.Now - port.Looked > .2, open = false;
                if (look) port.Looked = Clock.Now;
                foreach (PadView pad in port.Pads)
                {
                    PortBoard.Move move = here ? _ports.On(port.Def.Id, pad.No) : null;
                    if (move != null) Ride(pad, move, now);
                    else Rest(pad, look);
                    open |= pad.Lift.Open;
                }
                if (look) WriteScreens(port, here);
                if (!open && port.Open.Count == 0) continue;
                List<Transform3D> holes = port.Pads.Where(p => p.Lift.Open).Select(p => p.Lift.Root.GlobalTransform).ToList();
                if (holes.SequenceEqual(port.Open)) continue;
                port.Open = holes;
                port.Cut.Open(holes);
            }
        }

        private void Ride(PadView pad, PortBoard.Move move, double now)
        {
            (pad.Move, pad.Up, pad.Left, pad.Shuts) = (move, move.Note.Out, -1, -1);
            pad.Lift.Show(Math.Clamp(move.Since(now), 0, PortRules.Seconds), move.Note.Out);
            if (!_views.TryGet(move.Vehicle, out EntityView v) || v.Root == null) return;
            pad.Whose = WhoseVehicle(v);
            v.Root.GlobalPosition -= pad.Lift.Root.GlobalBasis.Y * pad.Lift.Down;
            if (!pad.Lift.Seen) v.Root.Visible = false;
        }

        /// <summary>No lift moves there: the plate is up under what is parked on it, else the leaves are shut.</summary>
        private void Rest(PadView pad, bool look)
        {
            if (pad.Move != null)
            {
                pad.Move = null;
                pad.Lift.Show(pad.Up ? LiftPose.At(LiftPose.Length, true) : default, 0);
            }
            if (look)
            {
                Transform3D home = pad.Lift.Root.GlobalTransform.AffineInverse();
                bool On(EntityView v, float past)
                {
                    if (v.Root == null || !v.Root.Visible) return false;
                    Vector3 at = home * v.Root.GlobalPosition;
                    return Mathf.Abs(at.X) < HangarLift.HalfX + past && Mathf.Abs(at.Z) < HangarLift.HalfZ + past && at.Y is > -1 and < 1.2f;
                }
                EntityView parked = _views.All.FirstOrDefault(v => v.IsVehicle && On(v, 0));
                pad.Whose = parked == null ? "" : WhoseVehicle(parked);
                if (parked != null)
                {
                    pad.Left = -1;
                    if (!pad.Up || pad.Shuts >= 0) pad.Lift.Show(LiftPose.At(LiftPose.Length, true), 0);
                    (pad.Up, pad.Shuts) = (true, -1);
                }
                else if (pad.Up && pad.Shuts < 0)
                {
                    if (pad.Left < 0) pad.Left = Clock.Now;
                    Vector3 self = home * Frame.Draw(_predictor.State.Pos);
                    bool stood = _seat == 0 && Mathf.Abs(self.X) < HangarLift.HalfX + .4f && Mathf.Abs(self.Z) < HangarLift.HalfZ + .4f && Mathf.Abs(self.Y) < 3
                        || _views.All.Any(v => v.Type is EntityType.Player or EntityType.Npc && v.ParentId == 0 && On(v, .4f));
                    if (Clock.Now - pad.Left > 1 && !stood) pad.Shuts = Clock.Now; // nobody sees another walk on air
                }
            }
            if (pad.Shuts < 0) return;
            double t = Clock.Now - pad.Shuts;
            pad.Lift.Show(LiftPose.Shut(t), t);
            if (t >= LiftPose.Shuts) (pad.Up, pad.Shuts) = (false, -1);
        }

        private string WhoseVehicle(EntityView v) => PortRules.Whose(v.Owner, VehicleName(v.Label));

        private void WriteScreens(PortView port, bool here)
        {
            foreach (var (rows, line) in port.Screens)
            {
                if (!line.IsInsideTree() || line.GlobalPosition.DistanceTo(_camera.GlobalPosition) > PortKiosk.Read) continue;
                for (int i = 0; i < rows.Length; i++)
                {
                    PadView pad = port.Pads[i];
                    string text = here ? PortRules.Pad(pad.No, pad.Whose, pad.Move) : $"{pad.No:00}";
                    if (rows[i].Text == text) continue;
                    (rows[i].Text, rows[i].Modulate) = (text, pad.Move != null ? PortKiosk.Moving : pad.Whose != "" ? PortKiosk.Taken : PortKiosk.Free);
                }
                string wait = PortRules.Waiting(_ports.Line(port.Def.Id));
                if (line.Text != wait) line.Text = wait;
            }
        }

        /// <summary>What the lifts that move stop everybody with, but for `except`, in the tick the server will run the input we make now: their box, then what came up.</summary>
        private void AddLifts(List<Sim.Collider> to, uint except)
        {
            uint runs = _timeline.NewestTick + (ushort)(_seq - _acked);
            foreach (PortBoard.Move m in _ports.Moves)
            {
                if (m.Box is not { } box || m.Vehicle == except) continue;
                if (runs <= m.Note.Tick + PortRules.Seconds * Rules.TickHz) to.Add(box); // the server clears it after that tick's steps
                else if (m.Note.Out && _views.TryGet(m.Vehicle, out EntityView v) && v.Root != null) AddHull(to, v);
            }
        }

        private Sim.Collider[] LiftsNow()
        {
            if (_ports.Moves.Count == 0) return Array.Empty<Sim.Collider>();
            var solid = new List<Sim.Collider>();
            AddLifts(solid, 0);
            return solid.ToArray();
        }

        // ---- at a kiosk -----------------------------------------------------------

        /// <summary>The kiosk we stand at, on foot; null for none.</summary>
        private PortDef KioskHere()
        {
            if (_seat != 0 || _character.Defs?.Ports == null) return null;
            Vec3 me = _predictor.State.Pos;
            return PortsHere.FirstOrDefault(p => p.Kiosks.Any(k => (PoseOf(p, k).Pos - me).Length <= PortRules.Kiosk));
        }

        private IEnumerable<(PortDef Port, Vector3 Foot)> KiosksHere() =>
            PortsHere.SelectMany(p => p.Kiosks.Select(k => (p, Frame.Draw(PoseOf(p, k).Pos))));

        private IEnumerable<(string, Vector3, bool)> KioskMarks => _character.Defs?.Ports == null ? null : KiosksHere().Select(k => (k.Port.Name, k.Foot,
            _interact.Kiosk == k.Port && k.Foot.DistanceTo(_camera.GlobalPosition) < 5));

        private bool InPort(PortDef port, Vec3 at) => port.Kiosks.Any(k => (PoseOf(port, k).Pos - at).Length <= PortDef.Reach);

        private void OpenKiosk()
        {
            _garage.Status = "";
            OpenUiPanel("vehicles");
        }

        /// <summary>The screen knows at once that we came to a kiosk or left it.</summary>
        private void KioskFrame()
        {
            if (_locker?.InSection != true) return;
            PortDef now = KioskHere();
            if (now == _kioskShown) return;
            _kioskShown = now;
            _garage.Status = "";
            _locker.Refresh();
        }

        private void AskPort(GarageRow row)
        {
            bool store = row.Offer.Ask == PortAsk.Store;
            _asked = (row.Name, store);
            string id = row.Offer.Ask == PortAsk.Leave ? "" : row.Id;
            _net.Send(Encode.Cmd(NextCmdSeq(), store ? Op.VehicleStore : Op.VehicleFetch, new JObject { ["vehicle"] = id }.ToString(Newtonsoft.Json.Formatting.None)));
        }

        private void OnPortResult(CmdResult r)
        {
            string text;
            int pad = 0;
            if (r.Ok)
            {
                int position = 0, of = 0;
                try
                {
                    var o = JObject.Parse(r.Body);
                    (pad, position, of) = ((int?)o["pad"] ?? 0, (int?)o["position"] ?? 0, (int?)o["of"] ?? 0);
                }
                catch (Exception e) when (e is Newtonsoft.Json.JsonException or ArgumentException or FormatException or OverflowException) { }
                text = PortRules.Done(_asked.Name, _asked.Store, pad, position, of);
                _sfx.Play("ui.click");
            }
            else text = PortRules.Refusal(ReasonCode(r.Body), _asked.Store, _seat != 0) ?? Reason(r.Body);
            VehicleNotice(text);
            _garage.Status = pad > 0 ? "" : char.ToUpperInvariant(text[0]) + text[1..];
            if (pad > 0 && _locker?.InSection == true) CloseLocker(); // the lift is the thing to see now
            else if (_locker?.InSection == true) _locker.Refresh();
        }

        private void OnPort(string json)
        {
            bool waited = _ports.Order.Position > 0;
            string wanted = _ports.Order.Vehicle;
            PortNote note = _ports.Told(json);
            string Named(string id) => _owned.All.FirstOrDefault(v => v.Id == id) is { } v ? VehicleName(v.Def) : "vehicle";
            if (note != null && PortRules.Told(note.Reason, Named(note.Vehicle), PortName(note.Port)) is { } line)
            {
                _takenLines.Enqueue(line);
                GD.Print("hangar: " + line);
            }
            // Our turn: the lift has begun with it, and then the line is one shorter.
            else if (waited && _ports.Order.Position == 0 && _ports.Moves.LastOrDefault(m => m.Note.Out && _owned.Of(m.Vehicle)?.Id == wanted) is { } lift)
            {
                VehicleNotice(PortRules.Done(Named(wanted), false, lift.Note.Pad, 0, 0));
                _sfx.Play("ui.notify");
            }
            if (_locker?.InSection == true) _locker.Refresh();
        }

        // ---- from the driver's seat ---------------------------------------------

        /// <summary>The pad of a lift under the vehicle of ours that we steer, 0 for none.</summary>
        private int PadUnder()
        {
            if (_seat != 1 || !_owned.Mine(_seatVehicle) || !_views.TryGet(_seatVehicle, out EntityView v) || v.Root == null || _character.Defs?.Ports == null) return 0;
            Vec3 at = Frame.Where(v.Root.GlobalPosition);
            foreach (PortDef p in PortsHere)
                foreach (PortSpot pad in p.Pads)
                {
                    Vec3 on = PoseOf(p, pad).In(at);
                    if (Math.Abs(on.X) < 2.5 && Math.Abs(on.Z) < 2.5 && Math.Abs(on.Y) < 1.5) return pad.No;
                }
            return 0;
        }

        private string StoreHint() => _seatAtRest && PadUnder() is > 0 and var pad ? $"  ·  hold {Binds.Name(Binds.Of("store"))} to store it here, pad {pad:00}" : "";

        private void StoreKeyFrame()
        {
            Key key = Binds.Of("store");
            if (_input.Pressed(key) && _seat == 1 && !ModalOpen && !_map.Open) _storePress = Clock.Now;
            if (_storePress < 0) return;
            if (!_input.Held(key) || _seat != 1) { _storePress = -1; return; }
            if (Clock.Now - _storePress < StructureRules.HoldSeconds) return;
            _storePress = -1;
            StoreSeated();
        }

        private void StoreSeated()
        {
            if (_owned.Of(_seatVehicle) is not { } v) { VehicleNotice(VehicleRules.WhoStores); return; }
            _asked = (VehicleName(v.Def), true);
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.VehicleStore, new JObject { ["vehicle"] = v.Id }.ToString(Newtonsoft.Json.Formatting.None)));
        }

        private void ForgetPorts()
        {
            _ports.Clear();
            _storePress = -1;
        }
    }

    /// <summary>The post with a screen (art/tools/bpy/kiosk.py), as far as it says something.</summary>
    internal static class PortKiosk
    {
        public const string Asset = "struct.field.kiosk";
        public const float Read = 30;
        public static readonly Color Free = new("8fb7c4"), Taken = new("fff1d2"), Moving = new("ffb52e");
        // The middle of the glass, 1.72 by 1.02 m, and how far it leans back; the sign over it.
        private static readonly Vector3 Glass = new(0, 1.604f, .152f), Sign = new(0, 2.461f, -.105f);
        private const float Lean = 9, Edge = -.79f;

        public static (Label3D[] Rows, Label3D Line) Write(Node3D kiosk, string port, int pads)
        {
            var glass = new Node3D { Position = Glass, RotationDegrees = new(-Lean, 0, 0) };
            kiosk.AddChild(glass);
            Label3D Text(Node3D on, string text, Vector3 at, float size, Color color, float seen, HorizontalAlignment side = HorizontalAlignment.Left)
            {
                var label = new Label3D
                {
                    Text = text, Position = at, FontSize = 80, PixelSize = size / 80, Font = UI.Styles.Display, Modulate = color, OutlineSize = 0,
                    HorizontalAlignment = side, VisibilityRangeEnd = seen, DoubleSided = false,
                };
                on.AddChild(label);
                return label;
            }
            Text(glass, port.ToUpperInvariant(), new(Edge, .4f, 0), .135f, new("ffc36c"), Read);
            float step = Mathf.Min(.15f, .62f / pads);
            var rows = new Label3D[pads];
            for (int i = 0; i < pads; i++) rows[i] = Text(glass, "", new(Edge, .23f - step * i, 0), .092f, Free, Read);
            Label3D line = Text(glass, "", new(Edge, -.42f, 0), .08f, new("87ffef"), Read);
            foreach (int face in new[] { -1, 1 })
            {
                var board = new Node3D { Position = Sign + new Vector3(0, 0, .09f * face), RotationDegrees = new(0, face < 0 ? 180 : 0, 0) };
                kiosk.AddChild(board);
                Text(board, "VEHICLE LIFTS", Vector3.Zero, .25f, new("fff1d2"), 110, HorizontalAlignment.Center);
            }
            return (rows, line);
        }
    }
}
