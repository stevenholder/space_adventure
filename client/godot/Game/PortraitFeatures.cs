using Godot;
using System.Collections.Generic;
using System.IO;

namespace SpaceAdventure.Game
{
    // The close and distant meshes share one surface. Map both LODs to
    // the same iris and brow landmarks produced by colonist_sculpt.features.
    internal static class PortraitFeatures
    {
        private static readonly Dictionary<(char, string), StandardMaterial3D> Materials = new();

        public static Material Apply(char frame, string name, Godot.Collections.Array arrays)
        {
            var pos = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            bool eyes = name == "eye";
            arrays[(int)Mesh.ArrayType.TexUV] = eyes ? EyeUV(pos) : BrowUV(pos);
            if (Materials.TryGetValue((frame, name), out var material)) return material;
            return Materials[(frame, name)] = new StandardMaterial3D
            {
                ResourceName = name,
                AlbedoTexture = ColonistSkin.LoadMap($"Colonist.{name}.{frame}"),
                TextureRepeat = false,
                TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
                Transparency = eyes ? BaseMaterial3D.TransparencyEnum.Disabled
                                    : BaseMaterial3D.TransparencyEnum.AlphaDepthPrePass,
                Roughness = eyes ? .19f : .91f
            };
        }

        private static Vector2[] EyeUV(Vector3[] pos)
        {
            if (pos.Length != 2 * 10 * (16 + 32)) throw new InvalidDataException("Unexpected eye rings");
            var uv = new Vector2[pos.Length];
            int start = 0;
            foreach (int spokes in new[] {16, 32})
            for (int side = 0; side < 2; side++)
            {
                // The first ring surrounds the pupil. Put the inner corner
                // at U < .5 on both eyes and preserve the iris diameter.
                var centre = Vector3.Zero;
                for (int j = 0; j < spokes; j++) centre += pos[start+j];
                centre /= spokes;
                for (int j = 0; j < 10 * spokes; j++)
                {
                    var d = (pos[start+j] - centre) / .044f;
                    uv[start+j] = new Vector2(.5f + Mathf.Sign(centre.X) * d.X, .5f - d.Y);
                }
                start += 10 * spokes;
            }
            return uv;
        }

        private static Vector2[] BrowUV(Vector3[] pos)
        {
            const int farCount = 2 * 13 * 2, frontCount = farCount + 2 * 25 * 5;
            if (pos.Length != frontCount + 2 * 56) throw new InvalidDataException("Unexpected brow grid");
            var uv = new Vector2[pos.Length];
            void Grid(int start, int cols, int rows)
            {
                for (int side = 0; side < 2; side++)
                for (int x = 0; x < cols; x++)
                for (int y = 0; y < rows; y++)
                {
                    float row = (float)y / (rows - 1);
                    float v = side == 0 ? row : 1 - row;
                    uv[start + (side * cols + x) * rows + y] =
                        new Vector2((float)x / (cols - 1), (side + v) * .5f);
                }
            }
            Grid(0, 13, 2);
            Grid(farCount, 25, 5);
            // Returns duplicate the perimeter in XY. Pin their UVs to the
            // same transparent edge so no hair wraps under the silhouette.
            var front = new Dictionary<Vector2, Vector2>();
            Vector2 XY(int i) => new(pos[i].X, pos[i].Y);
            for (int i = farCount; i < frontCount; i++) front[XY(i)] = uv[i];
            for (int i = frontCount; i < pos.Length; i++) uv[i] = front[XY(i)];
            return uv;
        }
    }
}
