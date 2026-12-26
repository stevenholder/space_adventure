using Godot;
using System;

namespace SpaceAdventure.Game
{
    // Wire format: base asset ~ frame + muscle and heavy percentages (000..100).
    public readonly record struct BodyBuild(char Frame, int Muscle, int Heavy)
    {
        public string Label => Frame switch { 'C' => "Curvy", 'D' => "Husky", _ => "Athletic" };
        public static string PlayerId(string id) => id switch
        {
            "char.ubc" => Preset('B').Id,
            "char.ubc.f" => Preset('C').Id,
            _ => id
        };
        public int Lean => 100 - Muscle - Heavy;
        public static BodyBuild Preset(char frame) => frame switch
        {
            'C' => new('C', 21, 49),
            'D' => new('D', 32, 60),
            _ => new('B', 82, 8)
        };
        /// <summary>Where a new character starts: the middle of the triangle.</summary>
        public static BodyBuild Balanced(bool female) => new(female ? 'C' : 'B', 33, 33);
        public string Id => (Frame == 'C' ? "char.player.f" : "char.player") +
            FormattableString.Invariant($"~{Frame}{Muscle:000}{Heavy:000}");

        public static BodyBuild Parse(string id)
        {
            if (id == null || id.Length < 8 || id[^8] != '~' || id[^7] is not ('B' or 'C' or 'D') ||
                !int.TryParse(id[^6..^3], out int m) || !int.TryParse(id[^3..], out int h) ||
                m < 0 || h < 0 || m + h > 100) return default;
            var b = new BodyBuild(id[^7], m, h);
            return b.Id == id ? b : default;
        }

        public static string Asset(string id) => Parse(id) == default ? id : id[..^8];

        // Colonist GLBs and their matching armor use a common 1.76 m Y-up bind space.
        // Warp both through the same continuous field, preserving seams at part boundaries.
        Vector3 Warp(Vector3 p)
        {
            float x = Math.Abs(p.X), y = p.Y;
            if (x >= .36f || y <= .16f || y >= 1.49f) return p;
            float m = Muscle * .01f, h = Heavy * .01f;
            float wide = Frame == 'D' ? .055f : 0;
            float chest = Mathf.SmoothStep(1.1f, 1.36f, y);
            float hip = Mathf.SmoothStep(.68f, .91f, y);
            float leg = Mathf.SmoothStep(.16f, .32f, y) * (1 - .75f *
                (1 - Mathf.SmoothStep(0, .13f, Math.Abs(y - .49f))));
            float girth = Mathf.Lerp(leg * (-.11f + .21f*m + .26f*h + wide),
                Mathf.Lerp(-.105f + .1f*m + .36f*h + wide, -.09f + .22f*m + .2f*h + wide, chest), hip);
            float f = (1 - Mathf.SmoothStep(.21f, .36f, x)) * (1 - Mathf.SmoothStep(1.39f, 1.49f, y));
            float axis = Mathf.Lerp(.14f, .09f, Mathf.SmoothStep(.16f, .76f, y)) * (1 - hip);
            // At high mass, distribute more waist volume forward so the arm swing
            // clears the flanks. The same profile is used for body and clothing.
            float flank = Mathf.SmoothStep(55f, 100f, Heavy) * Mathf.SmoothStep(.08f, .145f, x)
                * (1 - Mathf.SmoothStep(.22f, .29f, x)) * (1 - Mathf.SmoothStep(.045f, .19f, Math.Abs(y - 1.075f)));
            if (Frame == 'C') flank = 0;
            p.X += f * (girth - .14f * flank) * (p.X - axis * Mathf.Clamp(p.X / .08f, -1, 1));
            p.Z += f * girth * (p.Z + .02f) * (1 + .35f*h*hip*(1-chest) + .08f*flank);
            return p;
        }

        /// <summary>
        /// How a worn part follows the body, by its mesh name ("<bone>__<part>").
        /// Plates over soft skin take the skin's motion; a pouch is a box and
        /// stays one. The rest (arms, shins, helmet, boots) ride their own bone.
        /// `gap` is the least height over the skin, `own` the share a plate's
        /// own bone keeps (ArmorSkin.Bind), `legs` whether it rides a leg. The
        /// heights are the pieces' own (armor_scout.py): a plate asked to stand
        /// higher than it was made is pushed out into the arm or thigh beside it.
        /// </summary>
        static (bool follow, bool rigid, float gap, float own, bool legs) Rule(string part) =>
            part.Contains("__pouch") ? (true, true, .012f, 1, false)
            : part.Contains("__belt") ? (true, false, .006f, .25f, false)
            : part.Contains("__abs") ? (true, false, .009f, .5f, false)
            : part.Contains("__chest_strap") ? (true, false, .008f, .3f, false)
            : part.Contains("__chest") ? (true, false, .008f, .5f, false)
            : part.Contains("__back") ? (true, false, .009f, .5f, false)
            : part.Contains("__tasset") ? (true, false, .008f, 1, true)
            : part.StartsWith("thigh_", StringComparison.Ordinal) ? (true, false, .0045f, 0, true)
            : part.Contains("__knee") ? (true, false, .004f, .5f, true)
            : default;

        public void Fit(Node3D instance, Node3D wearer = null)
        {
            if (this == default) return;
            ArmorSkin body = null;
            foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(instance))
            {
                if (mi.Mesh is not ArrayMesh src || mi.Name.ToString() == "head" ||
                    mi.Name.ToString().StartsWith("hand", StringComparison.Ordinal)) continue;
                var (follow, rigid, gap, own, legs) = wearer != null ? Rule(mi.Name) : default;
                if (follow) follow = (body ??= new ArmorSkin(wearer)).Compatible(mi.Skin);

                // All surfaces of a part are fitted together, or its rim would
                // leave its face, and each place once however many vertices share it.
                int surfaces = src.GetSurfaceCount();
                var arrays = new Godot.Collections.Array[surfaces];
                var at = new System.Collections.Generic.Dictionary<Vector3, int>();
                var from = new System.Collections.Generic.List<Vector3>();
                var joints = new System.Collections.Generic.List<int>();
                var weights = new System.Collections.Generic.List<float>();
                for (int i = 0; i < surfaces; i++)
                {
                    arrays[i] = src.SurfaceGetArrays(i);
                    var pos = arrays[i][(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var b = follow ? arrays[i][(int)Mesh.ArrayType.Bones].AsInt32Array() : null;
                    var w = follow ? arrays[i][(int)Mesh.ArrayType.Weights].AsFloat32Array() : null;
                    follow = follow && b.Length == pos.Length * 4 && w.Length == b.Length;
                    for (int j = 0; j < pos.Length; j++)
                    {
                        if (!at.TryAdd(pos[j], from.Count)) continue;
                        from.Add(pos[j]);
                        if (!follow) continue;
                        for (int k = j * 4; k < j * 4 + 4; k++) { joints.Add(b[k]); weights.Add(w[k]); }
                    }
                }
                var to = new Vector3[from.Count];
                var shift = Vector3.Zero;
                if (follow && rigid)
                {
                    var centre = Vector3.Zero;
                    foreach (var p in from) centre += p / from.Count;
                    shift = Warp(centre) - centre;
                }
                for (int j = 0; j < to.Length; j++) to[j] = follow && rigid ? from[j] + shift : Warp(from[j]);
                int[] bones = joints.ToArray();
                float[] shares = weights.ToArray();
                if (follow)
                {
                    if (mi.Name.ToString().Contains("__belt")) ArmorSkin.Trim(to);
                    if (!legs || !body.Sunk(to)) body.Lift(to, gap, rigid);
                    if (rigid) body.Hang(to, bones, shares, Rule("__belt").own);
                    else body.Bind(to, bones, shares, own, legs ? mi.Name.ToString()[mi.Name.ToString().IndexOf("__", StringComparison.Ordinal) - 1] : mi.Name.ToString().Contains("__belt") ? ArmorSkin.BothLegs : '\0');
                }

                var copy = new ArrayMesh();
                for (int i = 0; i < surfaces; i++)
                {
                    var a = arrays[i];
                    var pos = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var normals = a[(int)Mesh.ArrayType.Normal].AsVector3Array();
                    var b = follow ? new int[pos.Length * 4] : null;
                    var w = follow ? new float[pos.Length * 4] : null;
                    for (int j = 0; j < pos.Length; j++)
                    {
                        Vector3 p = pos[j], q = Warp(p);
                        int k = at[p];
                        pos[j] = to[k];
                        if (follow) { Array.Copy(bones, k * 4, b, j * 4, 4); Array.Copy(shares, k * 4, w, j * 4, 4); }
                        if (p == q || normals.Length != pos.Length || (follow && rigid)) continue;
                        const float d = .0001f;
                        var jacobian = new Basis(Warp(p + Vector3.Right * d) - q, Warp(p + Vector3.Up * d) - q, Warp(p + Vector3.Back * d) - q);
                        normals[j] = (jacobian.Inverse().Transposed() * normals[j]).Normalized();
                    }
                    a[(int)Mesh.ArrayType.Vertex] = pos;
                    if (normals.Length > 0) a[(int)Mesh.ArrayType.Normal] = normals;
                    if (follow) { a[(int)Mesh.ArrayType.Bones] = b; a[(int)Mesh.ArrayType.Weights] = w; }
                    copy.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(i), a);
                    copy.SurfaceSetMaterial(i, src.SurfaceGetMaterial(i));
                    copy.SurfaceSetName(i, src.SurfaceGetName(i));
                    AssetRegistry.Keep(copy, i, a);
                }
                mi.Mesh = copy;
            }
        }
    }
}
