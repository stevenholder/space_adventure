// The flat map of a round planet: azimuthal and equidistant, so that from the
// middle every direction and every distance is the true one. The middle can be
// moved anywhere, which is how the map is turned. Engine-free.

using System;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public readonly struct GlobeView
    {
        public readonly Vec3 Middle, East, North;
        public readonly double Radius;

        /// <summary>How far from the middle the map still shows the ground: near the far side it would only be smeared out.</summary>
        public const double Edge = 150 * Math.PI / 180;

        /// <summary>The nearest a middle comes to a pole, where north turns round.</summary>
        private const double Highest = .985;

        public GlobeView(Vec3 middle, double radius)
        {
            Vec3 m = middle.Normalized();
            if (m.Length == 0) m = new Vec3(0, 1, 0);
            if (Math.Abs(m.Z) > Highest)
            {
                double flat = Math.Sqrt(m.X * m.X + m.Y * m.Y), k = flat < 1e-9 ? 0 : Math.Sqrt(1 - Highest * Highest) / flat;
                m = new Vec3(m.X * k, flat < 1e-9 ? Math.Sqrt(1 - Highest * Highest) : m.Y * k, Math.Sign(m.Z) * Highest);
            }
            Middle = m;
            Radius = radius;
            North = new Vec3(0, 0, 1).RejectFrom(m).Normalized();
            East = Vec3.Cross(North, m); // on the right of who faces north, as Bearing.cs has it; a site file's east is the other way (docs/FRONTIER.md)
        }

        /// <summary>Metres east and north of the middle.</summary>
        public (double X, double Y) To(Vec3 at)
        {
            Vec3 d = at.Normalized();
            double e = Vec3.Dot(d, East), n = Vec3.Dot(d, North), s = Math.Sqrt(e * e + n * n);
            double away = Math.Atan2(s, Vec3.Dot(d, Middle)) * Radius;
            return s < 1e-12 ? (0, 0) : (e / s * away, n / s * away);
        }

        /// <summary>The direction of a spot on the map.</summary>
        public Vec3 From(double x, double y)
        {
            double s = Math.Sqrt(x * x + y * y);
            if (s < 1e-9) return Middle;
            Vec3 way = East * (x / s) + North * (y / s);
            return Middle * Math.Cos(s / Radius) + way * Math.Sin(s / Radius);
        }

        /// <summary>Whether it is on the map; what is drawn on the ground ends a little before the ground does.</summary>
        public bool Shows(Vec3 at) => Vec3.Dot(at.Normalized(), Middle) > Math.Cos(Edge - .03);

        /// <summary>The map moved so far, as a hand drags it.</summary>
        public GlobeView Moved(double x, double y) => new GlobeView(From(x, y), Radius);

        public GlobeView OtherSide => new GlobeView(new Vec3(-Middle.X, -Middle.Y, -Middle.Z), Radius);
    }
}
