using Godot;
using System;
using System.IO;
using System.IO.Compression;
using System.Runtime.InteropServices;

namespace SpaceAdventure.Game
{
    // A close-view patch for the Colonist skin surfaces. The distant LOD
    // indexes the original vertices, so it keeps the shipped triangle budget.
    // The patch shares the neck and wrist boundaries with the fitted body.
    internal static class PortraitSculpt
    {
        private sealed class Patch
        {
            private readonly int original;
            private readonly Vector3[] lean, heavy, leanNormals, heavyNormals;
            private readonly int[] joints, indices, colorSource;
            private Patch eyes, brows;
            private readonly float[] weights;
            private readonly Vector2[] uv;

            private static T[] Read<T>(Stream stream, int count) where T : unmanaged
            {
                var data = new T[count];
                stream.ReadExactly(MemoryMarshal.AsBytes(data.AsSpan()));
                return data;
            }

            private static Vector3[] Normals(Stream stream, int count)
            {
                var data = Read<short>(stream, 3 * count);
                var result = new Vector3[count];
                for (int i = 0; i < count; i++)
                    result[i] = new Vector3(data[3*i], data[3*i+1], data[3*i+2]) / 32767f;
                return result;
            }

            public Patch(Stream stream, bool face, bool rigidFeature = false)
            {
                int[] meta = Read<int>(stream, 3);
                original = meta[0];
                int count = meta[1];
                lean = Read<Vector3>(stream, count);
                heavy = rigidFeature ? lean : Read<Vector3>(stream, count);
                leanNormals = Normals(stream, count);
                heavyNormals = rigidFeature ? leanNormals : Normals(stream, count);
                joints = Array.ConvertAll(Read<byte>(stream, 4 * count), b => (int)b);
                weights = Array.ConvertAll(Read<ushort>(stream, 4 * count), w => w / 65535f);
                uv = face ? Read<Vector2>(stream, count) : null;
                indices = Read<int>(stream, meta[2]);
                if (rigidFeature) colorSource = Read<int>(stream, count);
            }

            // Only the skin changes with the mass slider. Eye and brow
            // geometry is rigid and retains its original LOD indices.
            public void ReadFeatures(Stream stream)
            {
                eyes = new Patch(stream, false, true);
                brows = new Patch(stream, false, true);
            }

            private static T[] Append<T>(T[] src, T[] tail)
            {
                int start = src.Length;
                Array.Resize(ref src, start + tail.Length);
                tail.CopyTo(src, start);
                return src;
            }

            private bool Expand(Godot.Collections.Array a, float mass)
            {
                var pos = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                if (pos.Length != original) return false;
                var norm = a[(int)Mesh.ArrayType.Normal].AsVector3Array();
                var bone = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                var weight = a[(int)Mesh.ArrayType.Weights].AsFloat32Array();
                if (norm.Length != original || bone.Length != 4 * original || weight.Length != bone.Length)
                    return false;
                int total = original + lean.Length;
                Array.Resize(ref pos, total);
                Array.Resize(ref norm, total);
                for (int i = 0; i < lean.Length; i++)
                {
                    pos[original+i] = lean[i].Lerp(heavy[i], mass);
                    norm[original+i] = leanNormals[i].Lerp(heavyNormals[i], mass).Normalized();
                }
                if (colorSource != null)
                {
                    var colors = a[(int)Mesh.ArrayType.Color].AsColorArray();
                    if (colors.Length != original) return false;
                    a[(int)Mesh.ArrayType.Color] = Append(colors, Array.ConvertAll(colorSource, k => colors[k]));
                }
                if (uv != null)
                {
                    var tex = a[(int)Mesh.ArrayType.TexUV].AsVector2Array();
                    if (tex.Length != original) return false;
                    a[(int)Mesh.ArrayType.TexUV] = Append(tex, uv);
                }
                // GLTF can generate tangents on import. Keep the old ones for
                // the far mesh and generate an orthogonal frame on the new skin.
                if (a[(int)Mesh.ArrayType.Tangent].VariantType != Variant.Type.Nil)
                {
                    var tangent = a[(int)Mesh.ArrayType.Tangent].AsFloat32Array();
                    Array.Resize(ref tangent, 4 * total);
                    for (int i = original; i < total; i++)
                    {
                        var t = norm[i].Cross(Math.Abs(norm[i].Y) < .99f ? Vector3.Up : Vector3.Right).Normalized();
                        tangent[i*4] = t.X; tangent[i*4+1] = t.Y; tangent[i*4+2] = t.Z; tangent[i*4+3] = 1;
                    }
                    a[(int)Mesh.ArrayType.Tangent] = tangent;
                }
                a[(int)Mesh.ArrayType.Vertex] = pos;
                a[(int)Mesh.ArrayType.Normal] = norm;
                a[(int)Mesh.ArrayType.Bones] = Append(bone, joints);
                a[(int)Mesh.ArrayType.Weights] = Append(weight, weights);
                a[(int)Mesh.ArrayType.Index] = indices;
                return true;
            }

            public static void Apply(MeshInstance3D part, BodyBuild body, Patch patch, PaintUv paint, string[] names)
            {
                if (part.Mesh is not ArrayMesh src) return;
                float mass = body.Heavy * .01f;
                var mesh = new ArrayMesh();
                bool applied = false;
                for (int i = 0; i < src.GetSurfaceCount(); i++)
                {
                    var arrays = src.SurfaceGetArrays(i);
                    var source = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    bool detail = patch != null && (patch.Expand(arrays, mass) ||
                        patch.eyes?.Expand(arrays, mass) == true || patch.brows?.Expand(arrays, mass) == true);
                    string name = names != null && i < names.Length ? names[i] : null;
                    // Fit both sets of vertices before duplicating the UV seams.
                    if (detail && part.Name == "head" && name == "skin")
                        CrownFit.Apply(arrays, body.Frame);
                    bool mapped = paint.Apply(part.Name, i, arrays, detail ? source : null);
                    applied |= mapped;
                    Material material = src.SurfaceGetMaterial(i);
                    // Bare feet retain the boot coverage key used for armour.
                    if (mapped && name is "skin" or "boot")
                        material = ColonistSkin.MaterialFor(body.Frame, name);
                    else if (detail && part.Name == "head" && name is "eye" or "brow")
                        material = PortraitFeatures.Apply(body.Frame, name, arrays);
                    if (detail)
                    {
                        var lod = new Godot.Collections.Dictionary { { .0035f, source } };
                        mesh.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(i), arrays, null, lod);
                        applied = true;
                    }
                    else mesh.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(i), arrays);
                    mesh.SurfaceSetMaterial(i, material);
                    mesh.SurfaceSetName(i, src.SurfaceGetName(i));
                }
                if (applied) part.Mesh = mesh;
                else GD.PushWarning($"Missing sculpt source for {part.Name}. Rebuild with colonist_sculpt.py.");
            }
        }

        private static (Patch Face, Patch Arms, Patch Husky) Load(string asset, bool hasHusky)
        {
            using var packed = typeof(PortraitSculpt).Assembly.GetManifestResourceStream(asset);
            using var data = new GZipStream(packed, CompressionMode.Decompress);
            var face = new Patch(data, true);
            var arms = new Patch(data, false);
            face.ReadFeatures(data);
            var husky = hasHusky ? new Patch(data, true) : null;
            husky?.ReadFeatures(data);
            return (face, arms, husky);
        }

        private static readonly Lazy<(Patch Face, Patch Arms, Patch Husky)> Male = new(() => Load("Colonist.player", true));
        private static readonly Lazy<(Patch Face, Patch Arms, Patch Husky)> Female = new(() => Load("Colonist.player_f", false));

        public static void Apply(Node3D model, BodyBuild body, AssetRegistry assets)
        {
            var patches = (body.Frame == 'C' ? Female : Male).Value;
            var face = body.Frame == 'D' ? patches.Husky : patches.Face;
            var paint = PaintUv.For(body.Frame);
            var asset = BodyBuild.Asset(body.Id);
            foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(model))
            {
                string name = part.Name;
                if (name is "head" or "arms" or "chest" or "torso" or "legs")
                    Patch.Apply(part, body, name == "head" ? face : name == "arms" ? patches.Arms : null,
                        paint, assets.Surfaces(asset, name));
            }
        }
    }
}
