// The planet, built from the u16 radius grid the server sends.
//
// Six cube-sphere faces, each a FaceGrid x FaceGrid vertex lattice. A vertex
// sits at DirOf(face, u, v) * radius, where the radius comes from the SAME
// sampler the simulation uses. That shared sampler is the point: if the mesh
// were built from its own interpolation the player would visibly stand above
// or sink into ground the server thinks is somewhere else, and the mismatch
// would be worst exactly at the cube-face seams where it is hardest to debug.
//
// Six indexed faces, each 47 m cell split 4 x 4, built once.

using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public static class TerrainMesh
    {
        /// <summary>Yield between faces to keep the flight controls live during approach.</summary>
        public static System.Collections.Generic.IEnumerable<int> Build(ArrayMesh mesh, TerrainField field, Material material)
        {
            for (int face = 0; face < Face.Count; face++)
            {
                mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, BuildFace(field, face));
                mesh.SurfaceSetMaterial(face, material);
                yield return 22+face*2;
            }
        }

        private static Godot.Collections.Array BuildFace(TerrainField field, int face)
        {
            int n = 4*(TerrainField.FaceGrid-1)+1;
            var lattice = new Vector3[n * n];
            var dirs = new Vec3[n * n];
            for (int row = 0; row < n; row++)
            {
                for (int col = 0; col < n; col++)
                {
                    // The grid runs over [-1, 1] in both face axes; index
                    // ordering matches PROTOCOL's "Terrain sampling", so the
                    // mesh and the sim address the same cell for the same
                    // direction.
                    double u = 2.0 * col / (n - 1) - 1.0;
                    double v = 2.0 * row / (n - 1) - 1.0;
                    Vec3 dir = TerrainField.DirOf(face, u, v);
                    int i = row * n + col;
                    dirs[i] = dir;
                    lattice[i] = Frame.ToGodot(dir * field.SampleRadius(dir));
                }
            }

            // DirOf's (u, v) handedness is not the same on every face, so a
            // uniform winding leaves some faces inside-out -- which shows up
            // only as the ground vanishing when you walk onto them. Rather
            // than hard-code which faces flip, MEASURE one triangle. Godot's
            // FRONT face is CLOCKWISE (the ArrayMesh docs; the smooth mesh's
            // comment said the opposite and was wrong -- the ground under
            // the player was culled and the far side showed through it, C98),
            // so a triangle whose counter-clockwise normal points OUT of the
            // planet is the one that must be reversed.
            bool flip = !FacesInward(lattice, new[] { 0, 1, n });

            // Subdivided so chords follow the collision sphere, indexed because
            // three vertices a triangle would triple a large buffer.
            var radial = new Vector3[n*n];
            for (int i=0; i<radial.Length; i++)
                radial[i] = Frame.ToGodot(field.SurfaceNormal(dirs[i]));
            var indices = new int[6*(n-1)*(n-1)];
            int k=0;
            for (int y=0; y<n-1; y++)
            for (int x=0; x<n-1; x++)
            {
                int a=y*n+x, b=a+1, c=a+n;
                if (flip) (b,c)=(c,b);
                indices[k++]=a; indices[k++]=b; indices[k++]=c;
                indices[k++]=c; indices[k++]=b; indices[k++]=a+n+1;
            }
            var buffers = new Godot.Collections.Array();
            buffers.Resize((int)Mesh.ArrayType.Max);
            buffers[(int)Mesh.ArrayType.Vertex]=lattice;
            buffers[(int)Mesh.ArrayType.Normal]=radial;
            buffers[(int)Mesh.ArrayType.Index]=indices;
            return buffers;
        }

        /// <summary>True when the first triangle's front normal points at the planet's centre.</summary>
        public static bool FacesInward(Vector3[] verts, int[] tris)
        {
            Vector3 a = verts[tris[0]], b = verts[tris[1]], c = verts[tris[2]];
            Vector3 normal = (b - a).Cross(c - a);
            return normal.Dot(a) < 0f; // `a` doubles as the outward direction
        }
    }
}
