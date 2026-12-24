// Mirror of server/internal/terrain/deck.go: a flat floor out in space, a
// station's, across the +Y axis.

using System;
using System.Collections.Generic;

namespace SpaceAdventure.Sim
{
    public sealed class Deck
    {
        /// <summary>A tick's fall, and less than its hull is thick.</summary>
        private const double Under = 1.5;

        public Vec3 Pos;            // the middle of the floor: 0, y, 0
        public double HalfX, HalfZ; // the floor's half size
        public double Height;       // how far up its air and its weight reach

        public bool Over(Vec3 p) => Math.Abs(p.X) <= HalfX && Math.Abs(p.Z) <= HalfZ
            && p.Y >= Pos.Y - Under && p.Y <= Pos.Y + Height;

        /// <summary>Holds a body on the deck: people do not pass its edge, ships do.</summary>
        public void Keep(ref Vec3 p, ref Vec3 v, double r)
        {
            double x = HalfX - r, z = HalfZ - r;
            if (Math.Abs(p.X) > x) { p = new Vec3(x * Math.Sign(p.X), p.Y, p.Z); if (v.X * p.X > 0) v = new Vec3(0, v.Y, v.Z); }
            if (Math.Abs(p.Z) > z) { p = new Vec3(p.X, p.Y, z * Math.Sign(p.Z)); if (v.Z * p.Z > 0) v = new Vec3(v.X, v.Y, 0); }
        }
    }

    public sealed partial class TerrainField
    {
        /// <summary>This ground is a deck's flat floor; the radii do not count.</summary>
        public Deck Deck { get; private set; }

        private readonly List<TerrainField> _decks = new();

        /// <summary>Puts a deck over the planet.</summary>
        public TerrainField AddDeck(Deck d)
        {
            _decks.Add(new TerrainField(Radii) { Deck = d });
            return this;
        }

        /// <summary>The ground at p: a deck's if p is over one, or else the planet's.</summary>
        public TerrainField At(Vec3 p)
        {
            foreach (TerrainField d in _decks) if (d.Deck.Over(p)) return d;
            return this;
        }
    }
}
