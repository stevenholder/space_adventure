using Godot;

namespace SpaceAdventure.Game
{
    // Bind-space shape shared by the portrait, distant head and scalp attachments.
    // The crown is above the brows and the rear adjustment stays behind the ears.
    internal static class CrownFit
    {
        private static Vector3 Offset(Vector3 p, char frame)
        {
            bool curvy = frame == 'C';
            bool husky = frame == 'D';
            float top = curvy ? 1.761f : 1.765f;
            float high = Mathf.SmoothStep(1.678f, top, p.Y);
            float rear = Mathf.SmoothStep(1.651f, 1.732f, p.Y) * Mathf.SmoothStep(-.010f, .048f, p.Z);

            // Vanguard's male crown is wider at the upper sides, with its
            // highest point further forward. Keep the female temples softer.
            float width = curvy ? -.064f : husky ? .091f : .078f;
            float forward = curvy ? .0010f : husky ? .0063f : .0058f;
            float back = curvy ? .0006f : husky ? .0053f : .0048f;
            float depth = curvy ? 1f : .34f + 1.28f * Mathf.SmoothStep(-.118f, .022f, p.Z);
            float drop = curvy ? .0047f : husky ? .0060f : .0053f;

            // Lower the centre more than the outer arc, blending through
            // the forehead without a hard break at the hairline.
            float centre = 1 - Mathf.SmoothStep(.010f, .067f, Mathf.Abs(p.X));
            float crest = 1 - Mathf.SmoothStep(.014f, .093f, Mathf.Abs(p.Z + .048f));
            return new Vector3(p.X * width * high,
                -drop * high * (.55f + .45f * centre * crest),
                -forward * high * depth - back * rear);
        }

        public static void Apply(Godot.Collections.Array arrays, char frame)
        {
            var pos = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
            var tangent = arrays[(int)Mesh.ArrayType.Tangent].VariantType == Variant.Type.Nil
                ? null : arrays[(int)Mesh.ArrayType.Tangent].AsFloat32Array();
            const float step = .0001f;
            for (int i = 0; i < pos.Length; i++)
            {
                var p = pos[i];
                if (p.Y <= 1.651f) continue;
                var offset = Offset(p, frame);
                if (offset == Vector3.Zero) continue;
                pos[i] += offset;
                // Transform the authored shading frame with the same local
                // derivative on either side of a paint or material seam.
                Vector3 Axis(Vector3 dir) => dir + (Offset(p + step * dir, frame) - offset) / step;
                var jacobian = new Basis(Axis(Vector3.Right), Axis(Vector3.Up), Axis(Vector3.Back));
                normals[i] = (jacobian.Inverse().Transposed() * normals[i]).Normalized();
                if (tangent == null) continue;
                int k = i * 4;
                var t = (jacobian * new Vector3(tangent[k], tangent[k+1], tangent[k+2])).Normalized();
                tangent[k] = t.X; tangent[k+1] = t.Y; tangent[k+2] = t.Z;
            }
            arrays[(int)Mesh.ArrayType.Vertex] = pos;
            arrays[(int)Mesh.ArrayType.Normal] = normals;
            if (tangent != null) arrays[(int)Mesh.ArrayType.Tangent] = tangent;
        }

        public static void FitHair(Node3D hair, char frame)
        {
            foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(hair))
            {
                if (part.Mesh is not ArrayMesh source) continue;
                part.Mesh = AssetRegistry.Cut(source, "crown." + frame, () =>
                {
                    var fitted = new ArrayMesh();
                    for (int i = 0; i < source.GetSurfaceCount(); i++)
                    {
                        var arrays = source.SurfaceGetArrays(i);
                        Apply(arrays, frame);
                        fitted.AddSurfaceFromArrays(source.SurfaceGetPrimitiveType(i), arrays);
                        fitted.SurfaceSetName(i, source.SurfaceGetName(i));
                        fitted.SurfaceSetMaterial(i, source.SurfaceGetMaterial(i));
                    }
                    return fitted;
                });
            }
        }
    }
}
