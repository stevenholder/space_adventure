// The ground and the water of a place with a world file (docs/FRONTIER.md).
// Ported from server/internal/terrain/fine.go; Go is the reference.

using System;
using System.Buffers.Binary;

namespace SpaceAdventure.Sim
{
    public sealed class FineGround
    {
        public int N { get; private set; }     // cells along a face
        public int Block { get; private set; } // coarse cells along a block
        public int Sub { get; private set; }   // fine cells in a coarse one
        public double Datum { get; private set; }
        public double Low { get; private set; }
        public double High { get; private set; }

        private readonly ushort[][] _grid = new ushort[Face.Count][];
        private readonly ushort[][] _water = new ushort[Face.Count][];
        private ushort[][] _tiles; // by block number, null where only the coarse ground is

        /// <summary>How far apart, in metres, the points are that a normal is measured from.</summary>
        public const double NormalStep = 3.0;

        public int Blocks => N / Block;

        private double Radius(ushort code) => Low + code / 65535.0 * (High - Low);

        private static int Cell(double x, int n, out double into)
        {
            int i = (int)x;
            if (i < 0) i = 0;
            if (i > n - 1) i = n - 1;
            into = x - i;
            return i;
        }

        private double Bilinear(ushort[] t, int i, int w, double fu, double fv)
        {
            double a = Radius(t[i]), b = Radius(t[i + 1]), c = Radius(t[i + w]), d = Radius(t[i + w + 1]);
            double top = a + (b - a) * fu;
            double bot = c + (d - c) * fu;
            return top + (bot - top) * fv;
        }

        /// <summary>The radius of the ground in direction d.</summary>
        public double Sample(Vec3 d)
        {
            TerrainField.FaceOf(d, out int face, out double u, out double v);
            double x = (u + 1) * 0.5 * N, y = (v + 1) * 0.5 * N;
            int c = Cell(x, N, out double fu), r = Cell(y, N, out double fv);
            int bc = c / Block, br = r / Block;
            ushort[] t = _tiles[(face * Blocks + br) * Blocks + bc];
            if (t == null) return Bilinear(_grid[face], r * (N + 1) + c, N + 1, fu, fv);
            int m = Block * Sub;
            c = Cell((x - bc * Block) * Sub, m, out fu);
            r = Cell((y - br * Block) * Sub, m, out fv);
            return Bilinear(t, r * (m + 1) + c, m + 1, fu, fv);
        }

        /// <summary>The radius the water stands at in direction d, 0 where there is none.</summary>
        public double WaterAt(Vec3 d)
        {
            TerrainField.FaceOf(d, out int face, out double u, out double v);
            int c = Cell((u + 1) * 0.5 * N, N, out double fu), r = Cell((v + 1) * 0.5 * N, N, out double fv);
            ushort[] t = _water[face];
            int i = r * (N + 1) + c;
            if (t[i] == 0 || t[i + 1] == 0 || t[i + N + 1] == 0 || t[i + N + 2] == 0) return 0;
            return Bilinear(t, i, N + 1, fu, fv);
        }

        /// <summary>The water at a point of the lattice, 0 for none.</summary>
        public double WaterNode(int face, int row, int col)
        {
            ushort code = _water[face][row * (N + 1) + col];
            return code == 0 ? 0 : Radius(code);
        }

        /// <summary>Reads the sections `ground` and `water`. Throws where they are cut short.</summary>
        public static FineGround Read(byte[] ground, byte[] water)
        {
            double F64(int at) => BitConverter.Int64BitsToDouble(BinaryPrimitives.ReadInt64LittleEndian(ground.AsSpan(at)));
            int U16(int at) => BinaryPrimitives.ReadUInt16LittleEndian(ground.AsSpan(at));
            var g = new FineGround { Datum = F64(0), Low = F64(8), High = F64(16), N = U16(24), Block = U16(26), Sub = U16(28) };
            if (g.N == 0 || g.Block == 0 || g.Sub == 0 || g.N % g.Block != 0) throw new FormatException("ground: no lattice");
            uint count = BinaryPrimitives.ReadUInt32LittleEndian(ground.AsSpan(30));
            int at = 34, wet = 0;
            for (int f = 0; f < Face.Count; f++)
            {
                g._grid[f] = Unpack(ground, ref at, g.N + 1);
                g._water[f] = Unpack(water, ref wet, g.N + 1);
            }
            g._tiles = new ushort[Face.Count * g.Blocks * g.Blocks][];
            for (uint i = 0; i < count; i++)
            {
                uint key = BinaryPrimitives.ReadUInt32LittleEndian(ground.AsSpan(at));
                at += 4;
                g._tiles[key] = Unpack(ground, ref at, g.Block * g.Sub + 1);
            }
            return g;
        }

        // A square is written as what a plane through the neighbours misses, low bytes first.
        private static ushort[] Unpack(byte[] b, ref int at, int w)
        {
            int n = w * w;
            if (at + 2 * n > b.Length) throw new FormatException("ground: cut short");
            var t = new ushort[n];
            for (int i = 0; i < n; i++)
            {
                int left = i % w > 0 ? t[i - 1] : 0;
                int up = i >= w ? t[i - w] : 0;
                int both = i % w > 0 && i >= w ? t[i - w - 1] : 0;
                t[i] = (ushort)((b[at + i] | b[at + n + i] << 8) + left + up - both);
            }
            at += 2 * n;
            return t;
        }
    }

    public sealed partial class TerrainField
    {
        /// <summary>The ground of a place with a world file; Radii is only its outline then.</summary>
        public FineGround Fine { get; private set; }

        public TerrainField(TerrainField outline, FineGround fine) : this(outline.Radii, fine.Datum) { Fine = fine; }

        /// <summary>How deep the water is at d, 0 on dry land and over a deck.</summary>
        public double WaterDepth(Vec3 d)
        {
            if (Deck != null || Fine == null) return 0;
            double w = Fine.WaterAt(d);
            return w == 0 ? 0 : Math.Max(0, w - Fine.Sample(d));
        }
    }
}
