// The wheels of one drawn vehicle: the model's `wheel.fl`, `wheel.fr`,
// `wheel.rl`, `wheel.rr` nodes, and `wheel.ml`, `wheel.mr` between them on one with six, each with its origin at the hub and its axle
// along X (docs/VEHICLES.md). A model without them is drawn as it is.

using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game
{
    public sealed class VehicleWheels
    {
        private readonly List<(Node3D Node, float Radius, bool Front)> _wheels = new List<(Node3D, float, bool)>();
        private readonly WheelMotion _motion = new WheelMotion();
        private readonly float _wheelbase;

        /// <summary>How far ahead of the middle the front and the rear axle are, metres; both 0 without wheels.</summary>
        public readonly float Front, Rear;

        /// <summary>How the vehicle stands where its wheels are on a deck or a ramp.</summary>
        public readonly VehicleStance Stance = new VehicleStance();
        private Transform3D _last;
        private bool _hasLast;

        /// <summary>How they stand, for whatever else follows the vehicle's motion (Cockpit).</summary>
        public WheelMotion Motion => _motion;

        /// <summary>The model these are the wheels of.</summary>
        public readonly Node3D Model;

        public VehicleWheels(Node3D model)
        {
            Model = model;
            float front = 0, rear = 0;
            int behind = 0;
            foreach (string at in new[] { "fl", "fr", "ml", "mr", "rl", "rr" })
            {
                if (AssetRegistry.FindNode(model, "wheel." + at) is not MeshInstance3D { Mesh: not null } wheel) continue;
                float radius = wheel.Mesh.GetAabb().Size.Y / 2;
                if (radius < 0.01f) continue;
                _wheels.Add((wheel, radius, at[0] == 'f'));
                if (at[0] == 'f') front = wheel.Position.Z; else { rear += wheel.Position.Z; behind++; }
            }
            if (behind > 0) rear /= behind;   // two axles behind turn and stand as one between them
            _wheelbase = Mathf.Abs(rear - front);
            (Front, Rear) = (-front, -rear);   // the model's nose is -Z
        }

        /// <summary>Once a frame, when `hull` is where the vehicle is drawn.</summary>
        public void Step(Transform3D hull, double dt)
        {
            if (_wheels.Count == 0) return;
            if (_hasLast)
            {
                Vector3 nose = hull.Basis.Z.Normalized(), up = hull.Basis.Y.Normalized();
                Vector3 was = _last.Basis.Z.Slide(up);
                _motion.Step((hull.Origin - _last.Origin).Dot(nose), was.SignedAngleTo(nose, up), _wheelbase, dt);
            }
            _last = hull;
            _hasLast = true;
            foreach (var (node, radius, front) in _wheels)
            {
                // Rolling ahead takes the top of the wheel to the nose, the model's -Z.
                var roll = new Basis(Vector3.Right, -(float)System.Math.IEEERemainder(_motion.Travel / radius, System.Math.Tau));
                node.Basis = front ? new Basis(Vector3.Up, (float)_motion.Steer) * roll : roll;
            }
        }
    }
}
