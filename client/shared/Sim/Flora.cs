// The trees and rocks of a world file (docs/FRONTIER.md), as things to bump into.
// Ported from server/internal/frontier/flora.go; Go is the reference.

using System;
using System.Buffers.Binary;

namespace SpaceAdventure.Sim
{
    /// <summary>One of the kinds: a tree is solid as an upright box, a rock (Ball) as a sphere.</summary>
    public sealed class FloraKind
    {
        public string Id = "";
        public bool Ball;
        public double R, H, Min, Max;
    }

    /// <summary>One tree or rock: where on a face, which kind, how it is turned and how large.</summary>
    public struct Plant
    {
        public ushort U, V;
        public byte Face, Kind, Yaw, Size;

        public readonly Vec3 Dir => TerrainField.DirOf(Face, U / 65535.0 * 2 - 1, V / 65535.0 * 2 - 1).Normalized();
        public readonly double Turn => Yaw / 256.0 * 2 * Math.PI;
        public readonly double Scale(FloraKind k) => k.Min + (k.Max - k.Min) * Size / 255;

        /// <summary>The section `flora`.</summary>
        public static Plant[] Read(byte[] b)
        {
            int n = (int)BinaryPrimitives.ReadUInt32LittleEndian(b);
            if (b.Length != 4 + 8 * n) throw new FormatException("flora: cut short");
            var all = new Plant[n];
            for (int i = 0; i < n; i++)
                all[i] = new Plant
                {
                    U = BinaryPrimitives.ReadUInt16LittleEndian(b.AsSpan(4 + 2 * i)), V = BinaryPrimitives.ReadUInt16LittleEndian(b.AsSpan(4 + 2 * n + 2 * i)),
                    Face = b[4 + 4 * n + i], Kind = b[4 + 5 * n + i], Yaw = b[4 + 6 * n + i], Size = b[4 + 7 * n + i],
                };
            return all;
        }

        /// <summary>What a body bumps into, by float as the server has it.</summary>
        public readonly Collider Solid(FloraKind k, FineGround ground)
        {
            Vec3 up = Dir;
            double s = Scale(k);
            Vec3 at = up * ground.Sample(up);
            if (k.Ball)
                return new Collider { Kind = ColliderKind.Sphere, Center = F(at + up * (k.R * s / 2)), Half = F(new Vec3(k.R * s, 0, 0)), Rot = Quat.Identity };
            Sim.Deck.Tangent(up, out Vec3 east, out _, out Vec3 north);
            Vec3 z = north * Math.Cos(Turn) + east * Math.Sin(Turn);
            Quat q = Quat.FromBasis(Vec3.Cross(up, z), up, z);
            return new Collider
            {
                Kind = ColliderKind.Box, Center = F(at + up * (k.H * s / 2 - .4)), Half = F(new Vec3(k.R * s, k.H * s / 2, k.R * s)),
                Rot = new Quat((float)q.X, (float)q.Y, (float)q.Z, (float)q.W),
            };
        }

        private static Vec3 F(Vec3 v) => new Vec3((float)v.X, (float)v.Y, (float)v.Z);
    }
}
