// Mirror of server/internal/terrain/deck.go: a flat floor out in space, a
// station's, across the line from the planet's centre through its middle.

using System;
using System.Collections.Generic;

namespace SpaceAdventure.Sim
{
    public sealed class Deck
    {
        /// <summary>A tick's fall, and less than its hull is thick.</summary>
        private const double Under = 1.5;

        public readonly Vec3 Pos;            // the middle of the floor
        public readonly double HalfX, HalfZ; // the floor's half size, to its east and its north
        public readonly double Height;       // how far up its air and its weight reach
        public readonly double[][] Wings;    // more floor at the same height: middle x and z, half size x and z
        public readonly Vec3 Up, East, North;
        public readonly double R;            // from the planet's centre to the middle

        public Deck(Vec3 pos, double halfX, double halfZ, double height, params double[][] wings)
        {
            Pos = pos; HalfX = halfX; HalfZ = halfZ; Height = height; Wings = wings ?? Array.Empty<double[]>();
            R = pos.Length;
            Tangent(pos, out East, out Up, out North);
        }

        /// <summary>The frame of a point over the planet, the one zones are laid out in: north is towards +Z.</summary>
        public static void Tangent(Vec3 p, out Vec3 east, out Vec3 up, out Vec3 north)
        {
            up = p.Normalized();
            Vec3 to = Math.Abs(up.Z) > 0.999 ? new Vec3(1, 0, 0) : new Vec3(0, 0, 1);
            north = (to - up * Vec3.Dot(to, up)).Normalized();
            east = Vec3.Cross(up, north);
        }

        /// <summary>The point x to the east, y up and z to the north of the middle.</summary>
        public Vec3 At(double x, double y, double z) => Pos + East * x + Up * y + North * z;

        public bool Over(Vec3 p)
        {
            Vec3 rel = p - Pos;
            double h = Vec3.Dot(rel, Up);
            if (h < -Under || h > Height) return false;
            double x = Vec3.Dot(rel, East), z = Vec3.Dot(rel, North);
            if (Math.Abs(x) <= HalfX && Math.Abs(z) <= HalfZ) return true;
            foreach (double[] w in Wings) if (Math.Abs(x - w[0]) <= w[2] && Math.Abs(z - w[1]) <= w[3]) return true;
            return false;
        }

        /// <summary>
        /// Holds a body on the deck: people do not pass its edge, ships do. Of
        /// several floors it is held on the one it is on, or the nearest.
        /// </summary>
        public void Keep(ref Vec3 p, ref Vec3 v, double r)
        {
            double midX = 0, midZ = 0, halfX = HalfX, halfZ = HalfZ;
            if (Wings.Length > 0)
            {
                Vec3 rel = p - Pos;
                double x = Vec3.Dot(rel, East), z = Vec3.Dot(rel, North);
                double Off(double mx, double mz, double hx, double hz)
                {
                    double dx = Math.Max(0, Math.Abs(x - mx) - (hx - r)), dz = Math.Max(0, Math.Abs(z - mz) - (hz - r));
                    return dx * dx + dz * dz;
                }
                double least = Off(0, 0, HalfX, HalfZ);
                foreach (double[] w in Wings)
                    if (Off(w[0], w[1], w[2], w[3]) is var o && o < least) { least = o; midX = w[0]; midZ = w[1]; halfX = w[2]; halfZ = w[3]; }
            }
            Hold(ref p, ref v, East, midX, halfX - r);
            Hold(ref p, ref v, North, midZ, halfZ - r);
        }

        private void Hold(ref Vec3 p, ref Vec3 v, Vec3 axis, double mid, double half)
        {
            double at = Vec3.Dot(p - Pos, axis) - mid;
            if (Math.Abs(at) <= half) return;
            p += axis * (Math.Sign(at) * half - at);
            double outward = Vec3.Dot(v, axis);
            if (outward * at > 0) v -= axis * outward;
        }
    }

    public sealed partial class TerrainField
    {
        /// <summary>This ground is a deck's flat floor; the radii do not count.</summary>
        public Deck Deck { get; private set; }

        private readonly List<TerrainField> _decks = new();

        /// <summary>The same planet with these decks over it, and no others.</summary>
        public TerrainField WithDecks(IEnumerable<Deck> decks)
        {
            var field = new TerrainField(Radii, Datum) { Fine = Fine };
            if (Fine != null) field.Fill();
            foreach (Deck d in decks) field._decks.Add(new TerrainField(Radii, Datum) { Deck = d });
            return field;
        }

        /// <summary>The ground at p: a deck's if p is over one, or else the planet's.</summary>
        public TerrainField At(Vec3 p)
        {
            foreach (TerrainField d in _decks) if (d.Deck.Over(p)) return d;
            return this;
        }
    }
}
