using Godot;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace SpaceAdventure.Game
{
    /// <summary>
    /// Fits plates to a built body. The wearer's own skin, already morphed, is
    /// the reference: a plate is lifted off it only where it is too close, and
    /// takes the skin's weights, so it moves with what is under it. Runs once
    /// when a piece is put on; afterwards the regular skeleton does the work.
    /// </summary>
    internal sealed class ArmorSkin
    {
        /// <summary>A point of the wearer's skin in bind space.</summary>
        private readonly struct Sample
        {
            public readonly Vector3 P, N;
            public readonly int[] Bones;
            public readonly float[] Weights;
            public readonly int At;      // first influence, or -1: a face centre, for distance only
            public Sample(Vector3 p, Vector3 n, int[] bones, float[] weights, int at) { P = p; N = n; Bones = bones; Weights = weights; At = at; }
        }

        public const char BothLegs = '*';
        private const float Cell = .03f;
        private const float WeightReach = .09f, SurfaceReach = .05f;
        /// <summary>How far a plate's push spreads, so a lifted spot is a swell and not a dent.</summary>
        private const float Spread = .045f;

        private readonly Dictionary<Vector3I, List<Sample>> cells = new();
        private readonly Skin skin;
        private readonly int[] spines = { -1, -1, -1 };
        private readonly char[] leg = Array.Empty<char>();   // 'l' or 'r' for a leg's bone, else 0

        public ArmorSkin(Node3D wearer, bool includeArms = false)
        {
            Skeleton3D skeleton = null;
            foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(wearer))
            {
                if (mi.Skin == null || (mi.Name.ToString() is not ("legs" or "torso" or "chest") && !(includeArms && mi.Name == "arms"))) continue;
                skin ??= mi.Skin;
                skeleton ??= mi.GetNodeOrNull<Skeleton3D>(mi.Skeleton);
                for (int s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
                {
                    var a = mi.Mesh.SurfaceGetArrays(s);
                    var pos = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var normals = a[(int)Mesh.ArrayType.Normal].AsVector3Array();
                    var joints = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                    var weights = a[(int)Mesh.ArrayType.Weights].AsFloat32Array();
                    var index = a[(int)Mesh.ArrayType.Index].AsInt32Array();
                    if (joints.Length != pos.Length * 4 || weights.Length != joints.Length || normals.Length != pos.Length) continue;
                    for (int j = 0; j < pos.Length; j++) Add(new Sample(pos[j], normals[j], joints, weights, j * 4));
                    // The skin is coarse: where it is hollow a face stands proud of its corners.
                    for (int j = 0; j + 2 < index.Length; j += 3)
                    {
                        int p = index[j], q = index[j + 1], r = index[j + 2];
                        Add(new Sample((pos[p] + pos[q] + pos[r]) / 3, (normals[p] + normals[q] + normals[r]).Normalized(), null, null, -1));
                    }
                }
            }
            if (skin == null) return;
            leg = new char[skin.GetBindCount()];
            for (int i = 0; i < leg.Length; i++)
            {
                int bone = skin.GetBindBone(i);   // glTF skins bind by index and carry no names
                string n = bone >= 0 && skeleton != null ? skeleton.GetBoneName(bone) : skin.GetBindName(i).ToString();
                if (n is "spine_01" or "spine_02" or "spine_03") spines[n[^1] - '1'] = i;
                if (n.StartsWith("thigh_", StringComparison.Ordinal) || n.StartsWith("calf_", StringComparison.Ordinal))
                    leg[i] = n[n.IndexOf('_') + 1];
            }
        }

        private static Vector3I Key(Vector3 p) => new(Mathf.FloorToInt(p.X / Cell), Mathf.FloorToInt(p.Y / Cell), Mathf.FloorToInt(p.Z / Cell));

        private void Add(Sample s)
        {
            if (!cells.TryGetValue(Key(s.P), out var list)) cells[Key(s.P)] = list = new List<Sample>();
            list.Add(s);
        }

        public bool Compatible(Skin target)
        {
            if (skin == null || target == null || skin.GetBindCount() != target.GetBindCount()) return false;
            for (int i = 0; i < skin.GetBindCount(); i++)
                if (skin.GetBindName(i) != target.GetBindName(i) || skin.GetBindBone(i) != target.GetBindBone(i)) return false;
            return true;
        }

        /// <summary>Height of `p` over the skin and the skin's outward direction there; false when no skin is near.</summary>
        private bool Height(Vector3 p, out float height, out Vector3 normal)
        {
            float sum = 0, d = 0;
            var n = Vector3.Zero;
            Vector3I lo = Key(p - Vector3.One * SurfaceReach), hi = Key(p + Vector3.One * SurfaceReach);
            for (int x = lo.X; x <= hi.X; x++) for (int y = lo.Y; y <= hi.Y; y++) for (int z = lo.Z; z <= hi.Z; z++)
            {
                if (!cells.TryGetValue(new Vector3I(x, y, z), out var list)) continue;
                foreach (ref readonly var s in System.Runtime.InteropServices.CollectionsMarshal.AsSpan(list))
                {
                float q = s.P.DistanceSquaredTo(p);
                if (q > SurfaceReach * SurfaceReach) continue;
                float f = 1f / (.00006f + q);
                f *= f * f;
                sum += f; d += f * (p - s.P).Dot(s.N); n += f * s.N;
                }
            }
            height = sum > 0 ? d / sum : 0;
            normal = n.LengthSquared() > 1e-12f ? n.Normalized() : Vector3.Zero;
            return sum > 0 && normal != Vector3.Zero;
        }

        /// <summary>
        /// Whether a part is a closed shell with its back authored inside the
        /// limb: Bulwark's and Raider's thigh guards reach 50 mm in, where
        /// Scout's stay under 20. Lifting one would pull that back into view.
        /// </summary>
        public bool Sunk(Vector3[] pos)
        {
            foreach (var p in pos) if (Height(p, out float h, out _) && h < -.026f) return true;
            return false;
        }

        /// <summary>
        /// Lifts a plate until no vertex is nearer the skin than `gap`. The
        /// push is spread over its neighbourhood, inner and outer face alike,
        /// so the plate keeps its thickness. `rigid` moves the whole part as one.
        /// </summary>
        public void Lift(Vector3[] pos, float gap, bool rigid)
        {
            for (int pass = 0; pass < 2; pass++)
            {
                var push = new Vector3[pos.Length];
                float most = 0;
                var all = Vector3.Zero;
                Parallel.For(0, pos.Length, i =>
                {
                    if (Height(pos[i], out float h, out Vector3 n) && h < gap) push[i] = n * (gap - h);
                });
                foreach (var p in push) { all += p; most = Math.Max(most, p.Length()); }
                if (most <= 0) return;
                if (rigid)
                {
                    if (all.LengthSquared() < 1e-12f) return;
                    all = all.Normalized() * most;
                    for (int i = 0; i < pos.Length; i++) pos[i] += all;
                    continue;
                }
                // First how far (the most any near vertex needs), then the same
                // field averaged, so a face slides out whole instead of dimpling.
                var moved = Smooth(pos, Reach(pos, push));
                for (int i = 0; i < pos.Length; i++) pos[i] += moved[i];
            }
        }

        /// <summary>
        /// Trues the ragged rim the belt was cut with: vertices of its lower
        /// (upper) half are kept from hanging below (standing above) the
        /// average line of that half around them.
        /// </summary>
        public static void Trim(Vector3[] pos)
        {
            var mid = Vector3.Zero;
            foreach (var p in pos) mid += p / pos.Length;
            var turn = new float[pos.Length];
            for (int i = 0; i < pos.Length; i++) turn[i] = Mathf.Atan2(pos[i].X - mid.X, pos[i].Z - mid.Z);
            float[] Line(Func<int, float> of)
            {
                var o = new float[pos.Length];
                for (int i = 0; i < pos.Length; i++)
                {
                    float sum = 0;
                    for (int j = 0; j < pos.Length; j++)
                    {
                        float a = Mathf.AngleDifference(turn[i], turn[j]);
                        float f = Mathf.Exp(-a * a * 12f);
                        sum += f; o[i] += f * of(j);
                    }
                    o[i] /= sum;
                }
                return o;
            }
            var centre = Line(j => pos[j].Y);
            var half = Line(j => Math.Abs(pos[j].Y - centre[j]));
            for (int i = 0; i < pos.Length; i++)
                pos[i].Y = Mathf.Clamp(pos[i].Y, centre[i] - half[i], centre[i] + half[i]);
        }

        private static Vector3[] Reach(Vector3[] pos, Vector3[] push)
        {
            var o = new Vector3[pos.Length];
            var needy = new List<int>();
            for (int j = 0; j < push.Length; j++) if (push[j] != Vector3.Zero) needy.Add(j);
            Parallel.For(0, pos.Length, i =>
            {
                float best = 0;
                var dir = Vector3.Zero;
                foreach (int j in needy)
                {
                    float need = push[j].Length();
                    float q = pos[i].DistanceSquaredTo(pos[j]) / (4 * Spread * Spread);
                    if (q >= 1) continue;
                    float f = (1 - q) * (1 - q);
                    best = Math.Max(best, q < .25f ? need : need * f * 1.778f);
                    dir += push[j] * f;
                }
                if (best > 0 && dir.LengthSquared() > 1e-14f) o[i] = dir.Normalized() * best;
            });
            return o;
        }

        private static Vector3[] Smooth(Vector3[] pos, Vector3[] field)
        {
            var o = new Vector3[pos.Length];
            Parallel.For(0, pos.Length, i =>
            {
                float sum = 0;
                for (int j = 0; j < pos.Length; j++)
                {
                    float q = pos[i].DistanceSquaredTo(pos[j]) / (Spread * Spread);
                    if (q >= 1) continue;
                    float f = (1 - q) * (1 - q);
                    sum += f; o[i] += f * field[j];
                }
                o[i] /= sum;
            });
            return o;
        }

        /// <summary>
        /// Gives a plate the weights of the skin beside it, blended wide so it
        /// flexes as a sheet. `own` is the share its authored bone keeps: 1 is
        /// a hard plate, 0 is cloth. `side` is the leg it is worn on ('l', 'r');
        /// any other leg's motion is left out, so a raised knee does not drag
        /// what hangs at the waist, nor one thigh the other's guard. The belt
        /// takes BothLegs: it lies on the hips, and they turn with the thighs.
        /// </summary>
        public void Bind(Vector3[] pos, int[] joints, float[] weights, float own, char side) =>
            Parallel.For(0, pos.Length, i => Influence(pos[i], joints, weights, i * 4, own, side));

        /// <summary>What hangs on the belt moves as one, with the belt's weights where its top is fixed.</summary>
        public void Hang(Vector3[] pos, int[] joints, float[] weights, float own)
        {
            float top = float.MinValue;
            foreach (var p in pos) top = Math.Max(top, p.Y);
            var at = Vector3.Zero;
            int n = 0;
            foreach (var p in pos) if (p.Y > top - .02f) { at += p; n++; }
            Influence(at / n, joints, weights, 0, own, BothLegs);
            for (int i = 4; i < joints.Length; i++) { joints[i] = joints[i % 4]; weights[i] = weights[i % 4]; }
        }

        // A narrow triangle across a seam must take the same bend as the
        // points around it. Keep duplicate normals and UV seams coincident.
        // Run once on the morphed body, before binding equipment. Use the same
        // bind-space field on both sides of a mesh seam. Narrow triangles at the
        // waist and collar can flip if their endpoints follow unrelated bones.
        public void SmoothSeams(Node3D model, bool female)
        {
            if (skin == null || Array.Exists(spines, index => index < 0)) return;
            foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(model))
            {
                // Apply the same collar weights to both halves of the neck seam.
                if (mi.Mesh is not ArrayMesh src || mi.Name.ToString() is not ("legs" or "chest" or "torso" or "arms" or "head")) continue;
                if (mi.Skin == null || !Compatible(mi.Skin)) continue;
                bool arm = mi.Name == "arms";
                var copy = new ArrayMesh();
                for (int s = 0; s < src.GetSurfaceCount(); s++)
                {
                    var a = src.SurfaceGetArrays(s);
                    var pos = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var bones = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                    var weights = a[(int)Mesh.ArrayType.Weights].AsFloat32Array();
                    if (bones.Length == pos.Length * 4 && weights.Length == bones.Length)
                    {
                        for (int i = 0; i < pos.Length; i++)
                            if (pos[i].Y < 1.5f) SmoothVertex(pos[i], bones, weights, i * 4, arm, female);
                        a[(int)Mesh.ArrayType.Bones] = bones;
                        a[(int)Mesh.ArrayType.Weights] = weights;
                    }
                    copy.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(s), a);
                    copy.SurfaceSetMaterial(s, src.SurfaceGetMaterial(s));
                    copy.SurfaceSetName(s, src.SurfaceGetName(s));
                }
                mi.Mesh = copy;
            }
        }

        private void SmoothVertex(Vector3 p, int[] joints, float[] weights, int at, bool arm, bool female)
        {
            float x = Math.Abs(p.X);
            if (arm && x > .232f)
            {
                // Stop at the proximal forearm, well above the glove.
                float elbow = Mathf.SmoothStep(.34f, .39f, x) * Mathf.SmoothStep(1.127f, 1.151f, p.Y)
                    * (1 - Mathf.SmoothStep(1.227f, 1.28f, p.Y));
                if (elbow > 0) Influence(p, joints, weights, at, 1 - elbow, BothLegs, true);
                return;
            }
            float ribs = Mathf.SmoothStep(1.065f, 1.14f, p.Y)
                * (1 - Mathf.SmoothStep(female ? 1.263f : 1.324f, female ? 1.342f : 1.392f, p.Y))
                * (1 - Mathf.SmoothStep(.157f, .222f, x));
            if (ribs > 0)
            {
                // Distribute the bend along the three spine bones. Fade back
                // to the authored shoulder weights at the outside of the ribs.
                float y = Mathf.Clamp((p.Y - 1.075f) / .21f, 0, 1);
                float ease = Mathf.SmoothStep(0, 1, y);
                float t = female ? ease : Mathf.Lerp(y, ease, .32f);
                float lower = .43f * (1 - t) * (1 - t);
                float upper = .12f + .83f * t;
                Span<float> mix = stackalloc float[leg.Length];
                mix.Clear();
                for (int k = at; k < at + 4; k++) mix[joints[k]] += weights[k] * (1 - ribs);
                mix[spines[0]] += lower * ribs;
                mix[spines[1]] += (1 - lower - upper) * ribs;
                mix[spines[2]] += upper * ribs;
                StoreWeights(mix, joints, weights, at);
                return;
            }
            float hip = Mathf.SmoothStep(.84f, .96f, p.Y) * (1 - Mathf.SmoothStep(1.04f, 1.12f, p.Y));
            float blade = Mathf.SmoothStep(1.34f, 1.41f, p.Y) * (1 - Mathf.SmoothStep(1.46f, 1.5f, p.Y))
                * Mathf.SmoothStep(0, .05f, p.Z) * (1 - Mathf.SmoothStep(.13f, .155f, x));
            float chest = Mathf.SmoothStep(1.34f, 1.4f, p.Y) * (1 - Mathf.SmoothStep(1.44f, 1.485f, p.Y))
                * Mathf.SmoothStep(.05f, .09f, -p.Z) * (1 - Mathf.SmoothStep(.1f, .15f, x));
            float collar = Mathf.SmoothStep(1.44f, 1.47f, p.Y) * (1 - Mathf.SmoothStep(1.483f, 1.5f, p.Y))
                * (1 - Mathf.SmoothStep(.10f, .135f, x));
            float strength = Math.Max(Math.Max(hip, blade), Math.Max(collar, chest));
            if (strength > 0) Influence(p, joints, weights, at, 1 - strength, BothLegs, true);
        }

        public void Influence(Vector3 p, int[] joints, float[] weights, int at, float own, char side, bool smooth = false)
        {
            Span<float> sum = stackalloc float[leg.Length];
            sum.Clear();
            Vector3I lo = Key(p - Vector3.One * WeightReach), hi = Key(p + Vector3.One * WeightReach);
            for (int x = lo.X; x <= hi.X; x++) for (int y = lo.Y; y <= hi.Y; y++) for (int z = lo.Z; z <= hi.Z; z++)
            {
                if (!cells.TryGetValue(new Vector3I(x, y, z), out var list)) continue;
                foreach (ref readonly var s in System.Runtime.InteropServices.CollectionsMarshal.AsSpan(list))
                {
                if (s.At < 0) continue;
                float d = s.P.DistanceSquaredTo(p);
                if (d >= WeightReach * WeightReach) continue;
                float f = 1f / (.00045f + d);
                f = smooth ? Mathf.Exp(-d / .00094f) : f * f * f;
                for (int j = s.At; j < s.At + 4; j++) sum[s.Bones[j]] += f * s.Weights[j];
                }
            }
            float all = 0;
            for (int k = 0; k < sum.Length; k++) { if (leg[k] != 0 && leg[k] != side && side != BothLegs) sum[k] = 0; all += sum[k]; }
            if (all <= 0) return;   // no skin near: the part keeps its own bone
            for (int k = 0; k < sum.Length; k++) sum[k] *= (1 - own) / all;
            for (int j = at; j < at + 4; j++) sum[joints[j]] += own * weights[j];
            StoreWeights(sum, joints, weights, at);
        }

        private static void StoreWeights(Span<float> sum, int[] joints, float[] weights, int at)
        {
            Span<int> best = stackalloc int[4];
            Span<float> took = stackalloc float[4];
            float total = 0;
            for (int j = 0; j < 4; j++)
            {
                int b = 0;
                for (int k = 1; k < sum.Length; k++) if (sum[k] > sum[b]) b = k;
                best[j] = b; took[j] = sum[b]; total += sum[b]; sum[b] = 0;
            }
            for (int j = 0; j < 4; j++) { joints[at + j] = best[j]; weights[at + j] = took[j] / total; }
        }
    }
}
