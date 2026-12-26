// The stops of the freight at a home world as they are seen (docs/INTERPLANETARY.md
// "What is drawn"): the machines of the launch yard and of the station's pier, and
// for members of the faction the lots that wait there. What moves follows the ships
// one sees and the lots one is told of; nothing here is ever sent back.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private CargoYard _yard;
    private CargoPier _pier;

    /// <summary>Per frame, after CargoFrame has the ships.</summary>
    private void CargoStopsFrame(float dt)
    {
        bool lift = false, up = false, freighter = false; // which of them stand open, and the lift where
        foreach (EntityView v in _views.All)
        {
            if (v.PublicKind != CargoBody.Kind || v.Root == null || !v.EnginesOff) continue;
            bool high = Frame.Where(v.Root.GlobalPosition).Length > _terrain.Datum + 160;
            if (CargoHold.Mover(v.Label) == "carrier") freighter = true;
            else if (high) up = true;
            else lift = true;
        }
        // Another faction's yard and pier look empty: of ours nothing goes there, and of theirs we are told nothing.
        char side = CargoHold.SideOf(_here?.Id);
        LotRow[] At(string stop) => _lots.At(stop).Where(l => CargoHold.IsOf(l, side)).ToArray();
        IReadOnlyList<KitTown.Part> parts = _structures?.Parts;
        if (parts is { Count: > 0 } && parts.Any(p => p.Name == "hoist"))
        {
            if (_yard == null || !_yard.Has(parts)) _yard = new CargoYard(parts, _assets, _sfx);
            _yard.Tend(dt, lift, _lots.Turn, () => At("home"));
        }
        else _yard = null;

        Node built = _pier != null && IsInstanceValid(_pier.Station) ? _pier.Station : _stations.Select(s => s.Node?.GetNodeOrNull("HavenStation")).FirstOrDefault(CargoPier.Ready);
        if (built == null) _pier = null;
        else if (_pier == null || _pier.Station != built) _pier = new CargoPier((Node3D)built, _assets, _sfx);
        _pier?.Tend(dt, up, freighter, _lots.Turn, () => At("origin"));
    }
}

/// <summary>The lots drawn at one stop: each has its place for as long as it is there.</summary>
internal sealed class LotRack(AssetRegistry assets, bool flat)
{
    private readonly Dictionary<string, Node3D> _drawn = new();

    /// <summary>`stands`: every lot that has a place here, where, and under what.</summary>
    internal void Show(IEnumerable<(LotRow Lot, Node3D Under, Transform3D At)> stands)
    {
        var now = stands.ToDictionary(s => s.Lot.Id);
        foreach (string id in _drawn.Keys.Where(id => !now.ContainsKey(id)).ToArray())
        {
            if (GodotObject.IsInstanceValid(_drawn[id])) _drawn[id].QueueFree();
            _drawn.Remove(id);
        }
        foreach (var (lot, under, at) in now.Values)
        {
            if (_drawn.TryGetValue(lot.Id, out Node3D old) && GodotObject.IsInstanceValid(old)) continue;
            var pallet = new Node3D { Transform = at };
            under.AddChild(pallet);
            _drawn[lot.Id] = pallet;
            LotPallet.Build(pallet, lot, assets, flat);
        }
    }
}

/// <summary>A launch yard: door, bridge, hoist and the gates of its beds.</summary>
internal sealed class CargoYard
{
    private const float DoorTime = 3, BridgeTime = 3, HoistTime = 5, GateTime = 1.5f;

    private readonly IReadOnlyList<KitTown.Part> _parts;
    private readonly KitTown.Part _platform;
    private readonly Transform3D _hall;
    private readonly LotShelf _shelf = new(CargoStop.Yard);
    private readonly LotRack _rack;
    private readonly Sfx _sfx;
    private float _door = -1, _bridge = -1, _hoist = -1, _gate = -1;
    private bool _open;
    private int _turn = -1;

    internal CargoYard(IReadOnlyList<KitTown.Part> parts, AssetRegistry assets, Sfx sfx)
    {
        (_parts, _sfx, _rack) = (parts, sfx, new LotRack(assets, flat: false));
        _platform = parts.First(p => p.Name == "hoist");
        _hall = _platform.Rest.TranslatedLocal(new Vector3(0, 0, -2)); // it rests 2 m out from the hall's middle
    }

    internal bool Has(IReadOnlyList<KitTown.Part> parts) => ReferenceEquals(_parts, parts) && GodotObject.IsInstanceValid(_platform.Node);

    /// <summary>`ship`: the lift stands on the pad with its door open. The bridge goes out only through an open door, and the door waits for it.</summary>
    internal void Tend(float dt, bool ship, int turn, System.Func<LotRow[]> lots)
    {
        bool first = _door < 0;
        Go("door", ref _door, ship || _bridge > 0, first ? 0 : dt / DoorTime);
        Go("bridge", ref _bridge, ship && _door >= 1, first ? 0 : dt / BridgeTime);
        Go("hoist", ref _hoist, ship, first ? 0 : dt / HoistTime);
        Go("gate", ref _gate, _hoist <= 0, first ? 0 : dt / GateTime);
        if (!first && ship != _open) _sfx.PlayAt("shuttle.hatch", _platform.Node.GlobalPosition + Vector3.Up * 6, 3);
        _open = ship;
        if (_turn == turn) return;
        _turn = turn;
        LotRow[] here = lots();
        IReadOnlyDictionary<string, int> at = _shelf.Keep(here.Where(l => l.Serial == "").Select(l => l.Id));
        LotRow heavy = here.FirstOrDefault(l => l.Serial != ""); // the next one waits on the platform
        _rack.Show(here.Where(l => l == heavy || at.ContainsKey(l.Id)).Select(l =>
        {
            if (l == heavy) return (l, _platform.Node, new Transform3D(Basis.Identity, new Vector3(0, .02f, 0)));
            var (x, y, z, along) = CargoStop.InYard(at[l.Id]);
            var turn = along ? new Basis(Vector3.Up, Mathf.Pi / 2) : Basis.Identity;
            return (l, (Node3D)_platform.Node.GetParent(), _hall * new Transform3D(turn, new Vector3((float)x, (float)y, (float)z)));
        }));
    }

    /// <summary>`by` 0: at once, for the first frame.</summary>
    private void Go(string name, ref float at, bool on, float by)
    {
        float want = on ? 1 : 0, next = by <= 0 ? want : Mathf.MoveToward(at, want, by);
        if (next == at) return;
        at = next;
        foreach (KitTown.Part p in _parts) if (p.Name == name) p.Go(Mathf.SmoothStep(0, 1, next));
    }
}

/// <summary>The freight pier of a home station: its two gates, the collar and clamps of the freighter, the crane.</summary>
internal sealed class CargoPier
{
    private sealed class Moves
    {
        internal (Node3D Node, Transform3D Home)[] Nodes;

        /// <summary>To `by` from rest, in the station's axes, or its own.</summary>
        internal void Go(Vector3 by, bool own = false)
        {
            foreach (var (node, rest) in Nodes) node.Transform = own ? rest.TranslatedLocal(by) : rest.Translated(by);
        }
    }

    private readonly Moves _lift, _carrier, _collar1, _collar2, _clamps, _crane, _trolley, _hook;
    private readonly Dictionary<string, LotShelf> _banks = CargoStop.Banks.ToDictionary(b => b, _ => new LotShelf(CargoStop.Bank));
    private readonly LotRack _rack;
    private readonly double _x;
    private readonly Sfx _sfx;
    private float _liftAt = -1, _carrierAt = -1, _collar, _works;
    private double _t;
    private bool _wasLift, _wasCarrier, _any;
    private int _turn = -1;

    internal Node3D Station { get; }

    /// <summary>Whether a built station has a pier, and all of it stands.</summary>
    internal static bool Ready(Node station) => station != null && HavenStation.Part(station, "crane.hook").Any() && HavenStation.Part(station, "gate.lift.1").Any();

    internal CargoPier(Node3D station, AssetRegistry assets, Sfx sfx)
    {
        (Station, _sfx, _rack) = (station, sfx, new LotRack(assets, flat: false));
        Moves Of(params string[] names) => new() { Nodes = names.SelectMany(n => HavenStation.Part(station, n)).Select(n => (n, n.Transform)).ToArray() };
        (_lift, _carrier) = (Of("gate.lift.1", "gate.lift.2"), Of("gate.carrier.1", "gate.carrier.2"));
        (_collar1, _collar2, _clamps) = (Of("collar.1"), Of("collar.2"), Of("clamp.1", "clamp.2"));
        (_crane, _trolley, _hook) = (Of("crane"), Of("crane.trolley"), Of("crane.hook"));
        _x = _lift.Nodes[0].Home.Origin.X;
    }

    /// <summary>Which ship stands at its berth, open.</summary>
    internal void Tend(float dt, bool lift, bool carrier, int turn, System.Func<LotRow[]> lots)
    {
        bool first = _liftAt < 0;
        float To(float at, bool on, float time) => first ? (on ? 1 : 0) : Mathf.MoveToward(at, on ? 1 : 0, dt / time);
        // The collar is at the ship before the gate opens, and leaves it only when the gate is shut.
        _collar = To(_collar, carrier || _carrierAt > 0, 4);
        float liftAt = To(_liftAt, lift, 3), carrierAt = To(_carrierAt, carrier && _collar >= 1, 3);
        if (liftAt != _liftAt) _lift.Go(new Vector3(8.1f * Mathf.SmoothStep(0, 1, liftAt), 0, 0), own: true);
        if (carrierAt != _carrierAt) _carrier.Go(new Vector3(8.1f * Mathf.SmoothStep(0, 1, carrierAt), 0, 0), own: true);
        (_liftAt, _carrierAt) = (liftAt, carrierAt);
        float reach = Mathf.SmoothStep(0, 1, _collar);
        _collar1.Go(new Vector3(0, 0, -2.5f * reach));
        _collar2.Go(new Vector3(0, 0, -5 * reach));
        _clamps.Go(new Vector3(0, 0, -3.2f * reach));

        // The crane goes over the banks while a ship is open and there is something to move.
        _works = To(_works, (lift || carrier) && _any, 6);
        if (_works > 0) _t += dt;
        float s = Mathf.SmoothStep(0, 1, _works), z = s * 29 * Mathf.Sin((float)_t * .16f), x = s * 6.5f * Mathf.Sin((float)_t * .37f);
        _crane.Go(new Vector3(0, 0, z));
        _trolley.Go(new Vector3(x, 0, z));
        _hook.Go(new Vector3(x, -s * 6.5f * Mathf.Max(0, Mathf.Sin((float)_t * .53f)), z));

        if (!first && lift != _wasLift) _sfx.PlayAt("shuttle.hatch", Station.ToGlobal(_lift.Nodes[0].Home.Origin + Vector3.Up * 5), 3);
        if (!first && carrier != _wasCarrier) _sfx.PlayAt("shuttle.hatch", Station.ToGlobal(_carrier.Nodes[0].Home.Origin + Vector3.Up * 5), 3);
        (_wasLift, _wasCarrier) = (lift, carrier);

        if (_turn == turn) return;
        _turn = turn;
        LotRow[] here = lots();
        _any = here.Length > 0;
        LotRow heavy = here.FirstOrDefault(l => l.Serial != ""); // the bay has room for one
        var stands = new List<(LotRow, Node3D, Transform3D)>();
        void Add(LotRow l, (double X, double Y, double Z) at) => stands.Add((l, Station, new Transform3D(Basis.Identity, new Vector3((float)at.X, (float)at.Y, (float)at.Z))));
        if (heavy != null) Add(heavy, CargoStop.Heavy(_x));
        foreach (var (kind, shelf) in _banks)
        {
            LotRow[] own = here.Where(l => l.Serial == "" && l.Class == kind).ToArray();
            IReadOnlyDictionary<string, int> at = shelf.Keep(own.Select(l => l.Id));
            foreach (LotRow l in own.Where(l => at.ContainsKey(l.Id))) Add(l, CargoStop.OnPier(_x, kind, at[l.Id]));
        }
        _rack.Show(stands);
    }
}
