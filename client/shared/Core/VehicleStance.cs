// How a ground vehicle is drawn on decks and ramps. The simulation stands it on
// the floor under its middle, tilted as that floor is: at the foot of a ramp the
// nose of a truck would be in it and then jump up. Drawn, its axles stand on what
// is under each of them. On the terrain alone nothing changes. Drawing only.

using System;
using System.Collections.Generic;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public sealed class VehicleStance
    {
        /// <summary>How fast it takes up what the floors say, 1/s.</summary>
        public const double Follow = 15;

        private static readonly double Steep = Math.Tan(35 * Math.PI / 180);

        private readonly List<Collider> _near = new List<Collider>();
        private double _lift, _pitch;

        /// <summary>The colliders that a vehicle whose axles are this far from pos can stand on.</summary>
        private void Gather(Vec3 pos, double axle, Collider[][] solid)
        {
            _near.Clear();
            foreach (Collider[] cs in solid)
                foreach (Collider c in cs)
                {
                    Vec3 d = c.Center - pos;
                    double r = c.Half.X + c.Half.Y + c.Half.Z + axle + 2;
                    if (c.Kind != ColliderKind.Sphere && !c.Hull && Vec3.Dot(d, d) < r * r) _near.Add(c);
                }
        }

        /// <summary>The drawn pose of one that the simulation has at pos, q; its axles are front and rear metres ahead of that.</summary>
        public (Vec3 Pos, Quat Rot) Stand(Vec3 pos, Quat q, double front, double rear, TerrainField t, Collider[][] solid, double dt)
        {
            double lift = 0, pitch = 0, wheelbase = front - rear;
            if (wheelbase > 0.5)
            {
                Gather(pos, Math.Max(front, -rear), solid);
                Vec3 u = pos.Normalized(), nose = Quat.Rotate(q, new Vec3(0, 0, 1));
                if (_near.Count > 0)
                {
                    (double f, bool fb) = Under(pos + nose * front, front, t);
                    (double r, bool rb) = Under(pos + nose * rear, -rear, t);
                    Vec3 line = nose * wheelbase + u * (f - r);
                    if (fb || rb)
                    {
                        lift = r + (f - r) * (-rear / wheelbase);
                        Vec3 up = Quat.Rotate(q, new Vec3(0, 1, 0));
                        pitch = Math.Atan2(Vec3.Dot(line, up), Vec3.Dot(line, nose));
                    }
                }
            }
            double go = 1 - Math.Exp(-Follow * Math.Max(0, dt));
            _lift += (lift - _lift) * go;
            _pitch += (pitch - _pitch) * go;
            if (Math.Abs(_lift) < 1e-4 && Math.Abs(_pitch) < 1e-4) return (pos, q);
            double s = Math.Sin(-_pitch / 2), w = Math.Cos(_pitch / 2); // about the vehicle's own X
            return (pos + pos.Normalized() * _lift, new Quat(
                q.W * s + q.X * w, q.Y * w + q.Z * s, q.Z * w - q.Y * s, q.W * w - q.X * s));
        }

        /// <summary>How far over the axle its floor is, 0 where it hangs over nothing.</summary>
        private (double, bool) Under(Vec3 axle, double far, TerrainField t) =>
            Floors.Near(axle, axle.Normalized(), 0.35 + far * Steep, t, _near, out double high, out bool box) ? (high, box) : (0, false);
    }
}
