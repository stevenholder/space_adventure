using Godot;
using System;
using System.Collections.Generic;

namespace SpaceAdventure.Game
{
    // The armor and wearer share a rest space. Blend nearby surface influences
    // once on equip, then let the regular skeleton animate the fitted plates.
    internal sealed class ArmorSkin
    {
        private readonly List<(Vector3 p, int[] bones, float[] weights, int index)> samples = new();
        private readonly Skin skin;

        public ArmorSkin(Node3D wearer)
        {
            foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(wearer))
            {
                if (mi.Name.ToString() is not ("legs" or "torso" or "chest") || mi.Skin == null) continue;
                skin ??= mi.Skin;
                for (int i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
                {
                    var a = mi.Mesh.SurfaceGetArrays(i);
                    var pos = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var joints = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                    var weights = a[(int)Mesh.ArrayType.Weights].AsFloat32Array();
                    if (joints.Length != pos.Length * 4 || weights.Length != joints.Length) continue;
                    for (int j = 0; j < pos.Length; j++)
                        if (pos[j].Y is > .51f and < 1.34f) samples.Add((pos[j], joints, weights, j*4));
                }
            }
        }

        public bool Compatible(Skin target)
        {
            if (skin == null || target == null || skin.GetBindCount() != target.GetBindCount()) return false;
            for (int i = 0; i < skin.GetBindCount(); i++)
                if (skin.GetBindName(i) != target.GetBindName(i) || skin.GetBindBone(i) != target.GetBindBone(i)) return false;
            return true;
        }

        public void Bind(Godot.Collections.Array arrays, Vector3[] pos)
        {
            var joints = arrays[(int)Mesh.ArrayType.Bones].AsInt32Array();
            var weights = arrays[(int)Mesh.ArrayType.Weights].AsFloat32Array();
            if (joints.Length != pos.Length * 4 || weights.Length != joints.Length) return;
            var sum = new float[skin.GetBindCount()];
            for (int i = 0; i < pos.Length; i++)
            {
                var p = pos[i];
                Array.Clear(sum);
                foreach (var s in samples)
                {
                    float d = s.p.DistanceSquaredTo(p);
                    if (d >= .0144f) continue;
                    float f = 1f / (.00045f + d);
                    f *= f*f;
                    for (int j = s.index; j < s.index+4; j++) sum[s.bones[j]] += f * s.weights[j];
                }
                float total = 0;
                for (int j = 0; j < 4; j++)
                {
                    int best = 0;
                    for (int k = 1; k < sum.Length; k++) if (sum[k] > sum[best]) best = k;
                    if (sum[best] == 0 && j == 0) break;
                    joints[i*4+j] = best;
                    weights[i*4+j] = sum[best];
                    total += sum[best];
                    sum[best] = 0;
                }
                if (total > 0) for (int j = 0; j < 4; j++) weights[i*4+j] /= total;
            }
            arrays[(int)Mesh.ArrayType.Bones] = joints;
            arrays[(int)Mesh.ArrayType.Weights] = weights;
        }
    }
}
