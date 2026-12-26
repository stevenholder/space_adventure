using Godot;
using System;
using System.Collections.Generic;
using Arrays = Godot.Collections.Array;

namespace SpaceAdventure.Game
{
    // Fit the player attachments once in the same Y-up bind space as the
    // portrait. Animation uses ordinary skin weights, including on other clients.
    internal static class HeadgearFit
    {
        private const int Vertex = (int)Mesh.ArrayType.Vertex, Index = (int)Mesh.ArrayType.Index;
        private static float Rise(float a, float b, float x) => Mathf.SmoothStep(a, b, x);
        private static float Below(float a, float b, float x) => 1 - Rise(a, b, x);

        public static void Fit(Node3D piece, Node3D model, string id, BodyBuild build)
        {
            bool hair = id.StartsWith("hair.", StringComparison.Ordinal);
            bool raider = id == "armor.helmet.raider";
            if (!hair && !raider && id is not ("armor.helmet.scout" or "armor.helmet.bulwark")) return;
            foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(piece))
            {
                if (part.Mesh is not ArrayMesh source || part.Skin == null) continue;
                if (!hair && !part.Name.ToString().StartsWith("head__helmet", StringComparison.Ordinal)) continue;
                part.Mesh = AssetRegistry.Cut(source, "fit." + id + "." + build.Frame, () =>
                {
                    var mesh = new ArrayMesh();
                    var rig = part.GetNode<Skeleton3D>(part.Skeleton);
                    int Joint(string name)
                    {
                        int bone = BoneMirror.Find(rig, name);
                        for (int i = 0; i < part.Skin.GetBindCount(); i++)
                            if ((bone >= 0 && part.Skin.GetBindBone(i) == bone) ||
                                part.Skin.GetBindName(i) == name) return i;
                        return -1;
                    }
                    int head = Joint("head"), neck = Joint("neck_01"), chest = Joint("spine_03");
                    Arrays boot = null;
                    Vector3[] lip = null;
                    Material rubber = null;
                    for (int i = 0; i < source.GetSurfaceCount(); i++)
                    {
                        var a = source.SurfaceGetArrays(i);
                        string name = source.SurfaceGetName(i);
                        if (hair) CrownFit.Apply(a, build.Frame);
                        if (id == "hair.beard") CrownFit.Deform(a, p => Beard(p, build.Frame));
                        if (!hair || id == "hair.long")
                        {
                            if (!hair && !raider && name == "armor_boot")
                            {
                                boot = a;
                                lip = a[Vertex].AsVector3Array();
                                rubber = part.GetActiveMaterial(i);
                            }
                            if (!hair && !raider && name == "armor_trim") OpenNeck(a);
                            if (head >= 0 && neck >= 0 && chest >= 0)
                                WeightRim(a, id, head, neck, chest);
                            CrownFit.Deform(a, p => LowerEdge(p, id));
                        }
                        mesh.AddSurfaceFromArrays(source.SurfaceGetPrimitiveType(i), a);
                        mesh.SurfaceSetName(i, name);
                        mesh.SurfaceSetMaterial(i, source.SurfaceGetMaterial(i));
                    }
                    if (head >= 0 && boot != null) Seal(mesh, boot, lip, head, rubber);
                    if (head >= 0 && id is ("hair.long" or "hair.buns" or "hair.simple_parted"))
                        LinePart(model, mesh, build.Frame, head, part.GetActiveMaterial(0));
                    return mesh;
                });
            }
        }

        private static Vector3 Beard(Vector3 p, char frame)
        {
            // Move the outer chin forward below the lip, keeping the root
            // under the jaw. The shorter C face has a higher mouth and chin.
            float x = Math.Abs(p.X);
            bool c = frame == 'C', d = frame == 'D';
            float jaw = Below(1.536f, 1.576f, p.Y);
            float cheek = Rise(.017f, .059f, x);
            float front = Below(-.142f, -.058f, p.Z);
            float taper = Below(1.595f, 1.638f, p.Y);
            float side = Rise(.034f, .056f, x);
            float width = d ? .128f : c ? -.031f : .033f;
            float lift = Rise(1.563f, 1.583f, p.Y) * Below(.006f, .042f, x);
            float depth = .009f + (c ? .002f * lift : 0) + .011f * jaw + (d ? .005f : c ? -.003f : 0) * cheek;
            // Tuck the sideburns back against the cheeks, particularly where
            // the wide D jaw narrows again in front of the ears.
            float y = p.Y + taper * ((c ? .005f + .005f * jaw : 0) + .0055f * lift);
            float target = (c ? .059f : d ? .068f : .063f)
                - (c ? .014f : .011f) * Below(1.542f, 1.577f, y)
                + (c ? .011f : d ? .004f : .007f) * Rise(1.578f, 1.624f, y);
            float spread = x * (1 + width * cheek * taper);
            float inset = c ? .0017f : d ? .0043f : .0031f;
            float cheekbone = .0021f * Rise(1.568f, 1.581f, y) * Below(1.590f, 1.603f, y);
            float skin = target + cheekbone - inset + .53f * (x - .061f);
            float fitted = Mathf.Lerp(spread, skin, side * Rise(-.121f, -.079f, p.Z));
            // The lower sideburn bridges the angled jaw. Keep its outer
            // ridge clear while the thinner edge by the ear stays tucked in.
            float bridge = side * Rise(-.134f, -.087f, p.Z) * Below(-.066f, -.042f, p.Z)
                * Rise(1.529f, 1.552f, y) * Below(1.563f, 1.589f, y);
            fitted += (c ? .009f : d ? .0095f : .0075f) * bridge;
            fitted += (c ? .0035f : .0015f) * side * Rise(-.095f, -.064f, p.Z)
                * Rise(1.529f, 1.555f, y) * Below(1.559f, 1.576f, y);
            float burn = side * Rise(-.118f, -.051f, p.Z) * Rise(1.543f, 1.582f, p.Y);
            return new Vector3(Math.Sign(p.X) * (fitted - x), y - p.Y, -depth * front * taper - .012f * burn);
        }

        // The pressure shell has a closed grid across its underside. Open
        // only the central quads inside the gasket, before rolling the rim.
        private static void OpenNeck(Arrays a)
        {
            var v = a[Vertex].AsVector3Array();
            var t = a[Index].AsInt32Array();
            static bool Inside(Vector3 p) => Math.Abs(p.X) < .061f && p.Z > -.123f && p.Z < 0 && p.Y <= 1.532f;
            int count = 0;
            for (int i = 0; i < t.Length; i += 3)
            {
                if (Inside(v[t[i]]) && Inside(v[t[i+1]]) && Inside(v[t[i+2]])) continue;
                t[count++] = t[i]; t[count++] = t[i+1]; t[count++] = t[i+2];
            }
            Array.Resize(ref t, count);
            a[Index] = t;
        }

        private static float Ends(Vector3 p) =>
            Below(1.490f, 1.645f, p.Y) * Rise(-.105f, .010f, p.Z);

        private static Vector3 LowerEdge(Vector3 p, string id)
        {
            float x = p.X, y = p.Y, z = p.Z;
            if (id == "hair.long")
                return new Vector3(0, .015f * Below(1.490f, 1.630f, y), .009f * Ends(p));
            if (id == "armor.helmet.raider")
                return new Vector3(.09f * x, .033f, .023f) * Below(1.520f, 1.610f, y);

            // Keep the front seal below the chin. Lift the rear around the
            // nape, with additional room on the inner edge of the opening.
            float g = Below(1.490f, 1.645f, y);
            float back = Rise(-.103f, -.014f, z);
            float low = Below(1.520f, 1.565f, y);
            float rim = Rise(-.065f, -.016f, z) * Below(-.008f, .058f, z);
            float side = .32f * low * Below(.048f, .086f, Math.Abs(x)) * Rise(-.143f, -.076f, z);
            return new Vector3(x * ((1 + side) * (1 + g * .18f) - 1),
                g * (.006f + .052f * back),
                .018f * rim * low + g * (.024f * back - .023f * (1 - back) * Rise(-.207f, -.142f, z)));
        }

        private static void WeightRim(Arrays a, string id, int head, int neck, int chest)
        {
            var v = a[Vertex].AsVector3Array();
            var joints = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
            var w = a[(int)Mesh.ArrayType.Weights].AsFloat32Array();
            if (w.Length != 4 * v.Length || joints.Length != w.Length) return;
            for (int i = 0; i < v.Length; i++)
            {
                Vector3 p = v[i];
                float n, s;
                if (id == "hair.long")
                {
                    n = .25f * Ends(p);
                    s = .63f * Ends(p);
                }
                else if (id == "armor.helmet.raider")
                {
                    n = .54f * Below(1.520f, 1.610f, p.Y);
                    s = 0;
                }
                else
                {
                    float rear = Below(1.490f, 1.645f, p.Y) * Rise(-.103f, -.014f, p.Z);
                    n = .50f * rear;
                    s = .16f * rear * Below(1.500f, 1.540f, p.Y);
                }
                if (n + s == 0) continue;
                int j = i * 4;
                joints[j] = head; joints[j+1] = neck; joints[j+2] = chest;
                w[j] = 1 - n - s; w[j+1] = n; w[j+2] = s; w[j+3] = 0;
            }
            a[(int)Mesh.ArrayType.Bones] = joints;
            a[(int)Mesh.ArrayType.Weights] = w;
        }

        // Continue the rubber seal from the top course of the ribbed boot
        // into the shell. The rear of the ring sits 16 mm lower than the front
        // before fitting, so select the course in its own sloping plane.
        private static void Seal(ArrayMesh mesh, Arrays boot, Vector3[] original, int head, Material material)
        {
            var ring = new Dictionary<Vector3, int>();
            for (int i = 0; i < original.Length; i++)
                if (original[i].Y + .08f * original[i].Z > 1.505f)
                    ring.TryAdd(original[i], i);
            if (ring.Count < 3) return;
            static float Angle(Vector3 p) => Mathf.Atan2(p.X, -p.Z - .041f);
            var row = new List<Vector3>(ring.Keys);
            row.Sort((a, b) => Angle(a).CompareTo(Angle(b)));
            int n = row.Count;
            var src = boot[Vertex].AsVector3Array();
            var bones = boot[(int)Mesh.ArrayType.Bones].AsInt32Array();
            var weights = boot[(int)Mesh.ArrayType.Weights].AsFloat32Array();
            var v = new Vector3[n*2];
            var normals = new Vector3[n*2];
            var uv = new Vector2[n*2];
            var b = new int[n*8];
            var w = new float[n*8];
            var t = new int[n*6];
            for (int i = 0; i < n; i++)
            {
                int j = ring[row[i]], next = (i+1)%n;
                var d = new Vector3(Mathf.Sin(Angle(row[i])), 0, -Mathf.Cos(Angle(row[i])));
                v[i] = src[j];
                v[i+n] = new Vector3(.087f * d.X, 1.588f + .013f * d.Z, -.055f + .118f * d.Z);
                normals[i] = normals[i+n] = d;
                uv[i] = uv[i+n] = new Vector2(.5f, .5f);
                Array.Copy(bones, 4*j, b, 4*i, 4);
                Array.Copy(weights, 4*j, w, 4*i, 4);
                b[4*(i+n)] = head; w[4*(i+n)] = 1;
                int k = i * 6;
                t[k] = i; t[k+1] = next; t[k+2] = i+n;
                t[k+3] = i+n; t[k+4] = next; t[k+5] = next+n;
            }
            Surface(mesh, "seal", material, v, t, uv, normals, b, w);
        }

        private static void Surface(ArrayMesh mesh, string name, Material material, Vector3[] v,
            int[] t, Vector2[] uv, Vector3[] normals, int[] bones, float[] weights)
        {
            using var a = new Arrays();
            a.Resize((int)Mesh.ArrayType.Max);
            a[Vertex] = v;
            a[Index] = t;
            a[(int)Mesh.ArrayType.TexUV] = uv;
            a[(int)Mesh.ArrayType.Normal] = normals;
            a[(int)Mesh.ArrayType.Bones] = bones;
            a[(int)Mesh.ArrayType.Weights] = weights;
            int s = mesh.GetSurfaceCount();
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, a);
            mesh.SurfaceSetName(s, name);
            mesh.SurfaceSetMaterial(s, material);
        }

        // A thin hair-coloured lining under the individually modelled locks.
        // Reuse the distant scalp triangles and the style's own material.
        private static void LinePart(Node3D model, ArrayMesh mesh, char frame, int head, Material hair)
        {
            foreach (var face in AssetRegistry.Descendants<MeshInstance3D>(model))
            {
                if (face.Name != "head" || face.Mesh is not ArrayMesh skin) continue;
                int index = skin.SurfaceFindByName("skin");
                if (index < 0) return;
                var a = skin.SurfaceGetArrays(index);
                var v = a[Vertex].AsVector3Array();
                var norm = a[(int)Mesh.ArrayType.Normal].AsVector3Array();
                var far = PaintUv.For(frame).DistantHead(index, v.Length);
                var map = new Dictionary<int, int>();
                var positions = new List<Vector3>();
                var normals = new List<Vector3>();
                var indices = new List<int>();
                static bool UnderHair(Vector3 p) =>
                    p.Y > 1.603f + .051f * Below(-.105f, .018f, p.Z) + .045f * Below(-.127f, -.078f, p.Z)
                    && (p.Y > 1.660f || Math.Abs(p.X) < .069f || p.Z > 0);
                for (int i = 0; i < far.Length; i += 3)
                {
                    if (!UnderHair(v[far[i]]) || !UnderHair(v[far[i+1]]) || !UnderHair(v[far[i+2]])) continue;
                    for (int j = i; j < i+3; j++)
                    {
                        int k = far[j];
                        if (!map.TryGetValue(k, out int to))
                        {
                            to = positions.Count;
                            map[k] = to;
                            positions.Add(v[k] + norm[k] * .0019f);
                            normals.Add(norm[k]);
                        }
                        indices.Add(to);
                    }
                }
                if (indices.Count == 0) return;
                int count = positions.Count;
                var bones = new int[4 * count];
                var weights = new float[4 * count];
                var uv = new Vector2[count];
                for (int i = 0; i < count; i++)
                {
                    bones[4*i] = head;
                    weights[4*i] = 1;
                    uv[i] = new Vector2(.5f, .5f);
                }
                Surface(mesh, "hair", hair, positions.ToArray(), indices.ToArray(), uv, normals.ToArray(), bones, weights);
                return;
            }
        }
    }
}
