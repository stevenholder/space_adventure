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
        // Soft masks in the shared bind space, in metres. Sample the original
        // position for both layers so one control cannot move the other's landmarks.
        static float Bell(float distance, float radius) =>
            1 - Mathf.SmoothStep(0, radius, Math.Abs(distance));

        Vector3 Contour(Vector3 p, float muscle, float fat)
        {
            float x = Math.Abs(p.X), y = p.Y, z = p.Z;
            bool female = Frame == 'C';
            float side = Math.Sign(p.X);
            float tone = muscle * (1 - .65f * fat);
            float mass = fat * (Frame == 'D' ? 1.11f : 1);
            float fore = Mathf.SmoothStep(0, .10f, -z);
            float rear = Mathf.SmoothStep(0, .09f, z);
            float lateral = Mathf.SmoothStep(.025f, .14f, x);
            float trunk = 1 - Mathf.SmoothStep(.15f, .212f, x);
            var delta = Vector3.Zero;

            // Rib cage, lats and pectorals. Stay clear of the neck seam.
            float ribs = Bell(y - 1.303f, .175f);
            float pec = Bell(y - (female ? 1.25f : 1.32f), .117f)
                * Bell(x - .083f, .113f);
            delta.X += lateral * trunk * ribs * (.020f * tone + .006f * mass);
            delta.Z += trunk * ribs * rear * (.014f * tone + .009f * mass);
            delta.Z -= fore * pec * (.014f * tone + (female ? .008f : .014f) * mass);

            // The softer layer carries further down the waist and around the seat.
            float waist = Bell(y - 1.108f, .230f);
            float hip = Bell(y - .915f, .173f);
            float seat = Bell(y - .904f, .175f) * Bell(x - .096f, .134f);
            delta.X += lateral * (waist * (.023f * mass - .011f * tone)
                + hip * (female ? .038f : .014f) * mass);
            delta.Z -= fore * Bell(y - 1.103f, .214f) * Bell(x, .198f)
                * ((female ? .013f : .023f) * mass - .014f * tone);
            delta.Z += rear * (seat * (.003f * tone + (female ? -.004f : .001f) * mass)
                + waist * .021f * mass + Bell(y - 1.135f, .156f) * trunk * (female ? .013f : .005f));

            // Taper around the knee and ankle. Add quadriceps to the front and
            // calf to the rear without pushing the inner thighs together.
            float quad = Bell(y - .669f, .195f);
            float calf = Bell(y - .355f, .149f);
            float outer = Mathf.SmoothStep(.08f, .163f, x);
            delta.X += outer * (quad * (.018f * tone + (female ? .024f : .014f) * mass)
                + calf * (.016f * tone + .011f * mass));
            delta.Z += Mathf.Clamp((z + .022f) / .057f, -1, 1)
                * (quad * ((z < -.022f ? .021f : .012f) * tone + .013f * mass)
                    + calf * ((z > -.022f ? .016f : .005f) * tone + .007f * mass));

            // The arms are oblique in bind space. Expand across the humerus,
            // never along it. The upper arm profile ends before the wrist.
            float shoulder = female ? .165f : .187f;
            float u = x - shoulder, v = y - 1.406f;
            float along = .66f * u - .75f * v;
            float across = .75f * u + .66f * v;
            float cap = Bell(along - .020f, .116f);
            float biceps = Bell(along - .145f, .135f);
            float sleeve = Mathf.SmoothStep(.10f, .187f, x)
                * (1 - Mathf.SmoothStep(.075f, .147f, Math.Abs(across)))
                * (1 - Mathf.SmoothStep(.32f, .36f, x));
            float bulk = sleeve * ((.27f * tone + .12f * mass) * cap
                + (.47f * tone + .25f * mass) * biceps);
            delta.X += .75f * across * bulk + sleeve * cap * .013f * tone;
            delta.Y += .66f * across * bulk;
            delta.Z += (z + .019f) * bulk;
            // A little brachioradialis volume joins the elbow to the taper
            // of the forearm. The hand-weighted region begins past x = .377.
            float forearm = Bell(along - .258f, .114f)
                * Bell(across, .124f) * Bell(z + .053f, .151f)
                * (.22f * tone + .15f * mass);
            delta.X += .75f * across * forearm;
            delta.Y += .66f * across * forearm;
            delta.Z += (z + .043f) * forearm;
            delta.X *= side;
            // Neither the head nor any vertex weighted to a hand is in this range.
            return delta * (1 - Mathf.SmoothStep(.334f, .376f, x))
                * (1 - Mathf.SmoothStep(1.456f, 1.488f, y));
        }

        Vector3 Warp(Vector3 p)
        {
            float x = Math.Abs(p.X), y = p.Y;
            if (x >= .376f || y <= .16f || y >= 1.49f) return p;
            float m = Muscle * .01f, h = Heavy * .01f;
            var contour = Contour(p, m, h);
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
            return p + contour;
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
        (bool follow, bool rigid, float gap, float own, bool legs) Rule(string part) =>
            part.Contains("__pouch") ? (true, true, .012f, 1, false)
            : part.Contains("__belt") ? (true, false, .0085f, .21f, false)
            : part.Contains("__abs") ? (true, false, .009f, .5f, false)
            : part.Contains("__chest_strap") ? (true, false, .008f, .30f, false)
            : part.Contains("__chest") ? (true, false, Frame == 'C' ? .008f : .011f, Frame == 'C' ? .5f : .32f, false)
            : part.Contains("__back") ? (true, false, .009f, .5f, false)
            : part.Contains("__tasset") ? (true, false, .008f, 1, true)
            : part.StartsWith("thigh_", StringComparison.Ordinal) ? (true, false, .0045f, 0, true)
            : part.Contains("__knee") ? (true, false, .004f, .5f, true)
            : default;

        public void Fit(Node3D instance, Node3D wearer = null, bool scout = false)
        {
            if (this == default) return;
            ArmorSkin body = null;
            foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(instance))
            {
                // The lower neck belongs to the head mesh. Fit its rim with
                // the matching chest vertices. Warp stops below the face.
                if (mi.Mesh is not ArrayMesh src ||
                    mi.Name.ToString().StartsWith("hand", StringComparison.Ordinal)) continue;
                var (follow, rigid, gap, own, legs) = wearer != null ? Rule(mi.Name) : default;
                string part = mi.Name;
                bool cap = scout && Frame == 'C' && part.Contains("__pauldron");
                if (cap) follow = true;
                if (scout && part.Contains("__abs")) own = .04f;
                if (scout && part.Contains("__chest_strap")) own = .05f;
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
                // Keep the rigid shoulder shell above the enlarged deltoid.
                if (Frame != 'C' && wearer != null && mi.Name.ToString().Contains("__pauldron"))
                    for (int j = 0; j < to.Length; j++)
                        to[j] += new Vector3(Math.Sign(to[j].X) * .003f, .006f, 0);
                if (scout && part.Contains("__helmet"))
                    for (int k = 0; k < to.Length; k++)
                        to[k].X += Math.Sign(to[k].X) * .006f * (1 - Mathf.SmoothStep(1.54f, 1.58f, to[k].Y));

                int[] bones = joints.ToArray();
                float[] shares = weights.ToArray();
                if (follow && cap)
                {
                    // Anchor the medial rim to the clavicle side of the joint.
                    // Keep the outer shell and lower strap riding the upper arm.
                    for (int i = 0; i < to.Length; i++)
                    {
                        var p = to[i];
                        float f = (1 - Mathf.SmoothStep(.18f, .214f, Math.Abs(p.X))) * Mathf.SmoothStep(1.394f, 1.45f, p.Y);
                        if (f > 0) body.Influence(p - new Vector3(.034f * Math.Sign(p.X), 0, 0), bones, shares, 4 * i, 1 - f, '\0');
                    }
                }
                else if (follow)
                {
                    if (part.Contains("__belt")) ArmorSkin.Trim(to);
                    if (!legs || !body.Sunk(to)) body.Lift(to, gap, rigid);
                    if (scout && Frame != 'C' && part.Contains("__chest"))
                        for (int k = 0; k < to.Length; k++)
                        {
                            var p = to[k];
                            float f = Mathf.SmoothStep(.112f, .16f, Math.Abs(p.X))
                                * (1 - Mathf.SmoothStep(.042f, .097f, Math.Abs(p.Y - 1.30f)));
                            to[k] += new Vector3(.005f * Math.Sign(p.X), 0, .003f * Math.Sign(p.Z)) * f;
                        }

                    char side = legs ? part[part.IndexOf("__", StringComparison.Ordinal) - 1]
                        : part.Contains("__belt") ? ArmorSkin.BothLegs : '\0';
                    if (scout && Frame == 'C' && part.Contains("__knee"))
                    {
                        // Keep the cup on the calf while the lower inside
                        // corner follows the knee through squat and crawl.
                        for (int k = 0; k < to.Length; k++)
                        {
                            var p = to[k];
                            float inner = (1 - Mathf.SmoothStep(.085f, .123f, Math.Abs(p.X)))
                                * Mathf.SmoothStep(.046f, .062f, -p.Z) * (1 - Mathf.SmoothStep(.459f, .479f, p.Y));
                            body.Influence(p, bones, shares, k * 4, .54f - .45f * inner, side);
                        }
                    }
                    else if (rigid) body.Hang(to, bones, shares, Rule("__belt").own);
                    else body.Bind(to, bones, shares, own, side);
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
                }
                mi.Mesh = copy;
            }
            if (wearer == null) new ArmorSkin(instance, includeArms: true).SmoothSeams(instance, Frame == 'C');
        }
    }
}
