// Phase 5 — ship prediction + replay, the same snap-then-replay contract
// as the body and rover predictors, over Flight.Apply.
//
// One wrinkle the others don't have: ω is carried state that is NOT on
// the wire. The snapshot snaps pos/quat/vel (GDD "Prediction"), so the
// replay's starting ω comes from our own record — each pending input
// stores the ω that held AFTER it applied, and the entry matching the
// ack seq is bit-identical to the server's ω at that tick, because both
// sides ran the same first-order response over the same inputs from the
// same ω=0 start (an unpiloted ship's ω decays to zero, and boarding is
// only possible when parked).
//
// The cruise drive's charge is carried the same way. Whether it runs is on the
// wire. At 100 m a tick, one input the server had to repeat is a correction of
// 100 m: the drawn pose takes it whole (RenderSmoother.SnapDistance), and so
// do the camera and everyone aboard, who hang on the ship.
//
// No UnityEngine: engine-free so SimDump can drive it headless.

using System.Collections.Generic;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>
    /// The end of a place for a ship that may not cross
    /// (server/internal/server/travel.go stepTravel): past it, it slides along.
    /// Outer: the ship stays within Radius of Centre; otherwise beyond it.
    /// </summary>
    public readonly struct TravelWall
    {
        /// <summary>How far past the border a ship is stopped.</summary>
        public const double Past = 100;

        public readonly Vec3 Centre;
        public readonly double Radius;
        public readonly bool Outer;
        public TravelWall(Vec3 centre, double radius, bool outer) { Centre = centre; Radius = radius; Outer = outer; }

        public void Hold(ref ShipSimState s)
        {
            Vec3 rel = s.Pos - Centre;
            double r = rel.Length, over = Outer ? r - Radius : Radius - r;
            if (r == 0 || over <= 0) return;
            Vec3 ahead = rel * ((Outer ? 1 : -1) / r);
            s.Pos -= ahead * over;
            double speed = Vec3.Dot(s.Vel, ahead);
            if (speed > 0) s.Vel -= ahead * speed;
        }
    }

    public sealed class ShipPredictor
    {
        private readonly struct Pending
        {
            public readonly ushort Seq;
            public readonly FlightInput Input;
            public readonly Vec3 OmegaAfter;
            public readonly int ChargeAfter;
            public Pending(ushort seq, FlightInput input, in ShipSimState after)
            {
                Seq = seq; Input = input; OmegaAfter = after.Omega; ChargeAfter = after.Charge;
            }
        }

        private const int MaxPending = 100;

        private readonly List<Pending> _pending = new List<Pending>();
        private ShipSimState _state;
        private TerrainField _terrain;
        private int _lastAck = -1;
        private bool _seeded;

        public ShipSimState State => _state;
        /// <summary>The drawn pose (Smoothing.cs).</summary>
        public readonly RenderSmoother Smooth = new RenderSmoother();

        public bool Ready => _terrain != null && _seeded;

        /// <summary>Inputs still unacked — the replay depth (see Predictor).</summary>
        public int PendingCount => _pending.Count;

        public void Seed(TerrainField terrain) => _terrain = terrain;

        /// <summary>Everything solid but this ship, set before each Apply (RoverPredictor.Colliders).</summary>
        public Collider[] Colliders;

        /// <summary>The vehicle's hull spheres (VehicleDef.Spheres), set with Colliders.</summary>
        public Collide.HullSphere[] Hull;

        /// <summary>The walls of the place the ship is in; none on a single host.</summary>
        public TravelWall[] Walls = System.Array.Empty<TravelWall>();

        /// <summary>Where no ship cruises; none, and it cannot at all.</summary>
        public CruiseZone[] Zones;

        private void Step(ref ShipSimState s, FlightInput input)
        {
            Flight.Apply(ref s, input, _terrain, Rules.DT, Colliders, Hull, Zones);
            foreach (var w in Walls) w.Hold(ref s);
        }

        public void Apply(ushort seq, FlightInput input)
        {
            if (!Ready) return;
            Step(ref _state, input);
            _pending.Add(new Pending(seq, input, _state));
            if (_pending.Count > MaxPending) _pending.RemoveAt(0);
            Smooth.Stepped(_state.Pos, _state.Quat);
        }

        public bool Reconcile(Vec3 pos, Vec3 vel, Quat quat, bool grounded, bool space, ushort ackSeq, bool cruising = false, bool charging = false)
        {
            if (_terrain == null) return false;
            if (_seeded && !Predictor.SeqNewer(ackSeq, (ushort)_lastAck)) return false;

            // The replay's ω: our own record at the acked input, which is the
            // server's ω at that tick (see the file comment). First reconcile
            // (nothing pending yet) starts from zero — a parked ship's ω.
            Vec3 omega = Vec3.Zero;
            int charge = 1; // charging, and we did not know
            foreach (var p in _pending)
                if (p.Seq == ackSeq) { omega = p.OmegaAfter; charge = System.Math.Max(1, p.ChargeAfter); break; }

            _lastAck = ackSeq;
            _seeded = true;

            _state = new ShipSimState
            {
                Pos = pos, Vel = vel, Quat = quat,
                Omega = omega, Grounded = grounded, Space = space,
                Cruising = cruising, Charge = charging ? charge : 0,
            };
            _pending.RemoveAll(p => !Predictor.SeqNewer(p.Seq, ackSeq));

            var s = _state;
            foreach (var p in _pending)
                Step(ref s, p.Input);
            _state = s;
            Smooth.Corrected(_state.Pos, _state.Quat);
            return true;
        }

        /// <summary>The same flight in the coordinates of another place (docs/SERVER-MESH.md "A crossing").</summary>
        public void Cross(Crossing by)
        {
            _state.Pos = by.Pos(_state.Pos);
            _state.Vel = by.Vel(_state.Vel, _state.Pos);
            _state.Quat = by.Turn * _state.Quat;
            Smooth.Cross(by);
        }

        public void Reset()
        {
            _pending.Clear();
            _lastAck = -1;
            _seeded = false;
            Smooth.Reset();
        }
    }
}
