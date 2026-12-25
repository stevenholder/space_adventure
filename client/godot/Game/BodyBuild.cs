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

        // Leave room for the moving skin beneath rigid plates. Work in common bind
        // space before the build morph so that the gap tracks each wearer's girth.
        Vector3 Clearance(Vector3 p, string part)
        {
            bool female = Frame == 'C';
            if (part.StartsWith("pelvis__", StringComparison.Ordinal))
            {
                p.Y = 1.06f + .088f * Mathf.SmoothStep(-.015f, .095f, -p.Z) + (p.Y - (female ? 1.002f : 1.016f)) * .54f;
                p.X *= female ? 1.048f - .055f * Mathf.SmoothStep(55, 100, Heavy) : 1.10f;
                if (!female && part.Contains("__belt"))
                {
                    // Thin only the outer rim where a broad waist meets the swinging arm.
                    float side = Mathf.SmoothStep(.128f, .162f, Math.Abs(p.X)) * Mathf.SmoothStep(50, 100, Heavy);
                    float width = Math.Abs(p.X);
                    p.X = Math.Sign(p.X) * Mathf.Lerp(width, .151f + (width - .151f) * .32f, side);
                    p.Y += .032f * side;
                }
                p.Z = (p.Z + .025f) * 1.25f - .029f;
                if (part.Contains("pouch"))
                {
                    p.Y = 1.055f + (p.Y - 1.10f) * .75f;
                    p.X *= .81f;
                    p.Z = part.Contains("side") ? .072f + (p.Z + .03f)*.65f : .105f + (p.Z + .18f)*.72f;
                }
            }
            else if (part.Contains("__abs"))
            {
                p.Y = 1.19f + (p.Y - 1.07f)*.47f;
                p.X *= .73f;
                p.Z -= female ? .043f : .034f;
            }
            else if (part.Contains("__back")) p.Z += .02f;
            else if (part.StartsWith("thigh_", StringComparison.Ordinal))
            {
                float side = part.StartsWith("thigh_l", StringComparison.Ordinal) ? -1 : 1;
                p.Y = .66f + (p.Y - .75f) * .68f;
                var radial = new Vector2(side * p.X - .11f, p.Z + (female ? .048f : .026f));
                float angle = .80f + .68f * Mathf.Atan2(radial.X, -radial.Y);
                float radius = .108f + (radial.Length() - .087f) * .65f;
                p.X = side * (.136f + Mathf.Sin(angle) * radius);
                p.Z = -Mathf.Cos(angle) * radius - (female ? .059f : .036f);
            }
            return p;
        }

        public void Fit(Node3D instance, Node3D wearer = null)
        {
            if (this == default) return;
            ArmorSkin binding = null;
            foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(instance))
            {
                if (mi.Mesh is not ArrayMesh src || mi.Name.ToString() == "head" ||
                    mi.Name.ToString().StartsWith("hand", StringComparison.Ordinal)) continue;
                var copy = new ArrayMesh();
                string part = mi.Name;
                var build = this;
                var moving = Frame != 'C' && wearer != null && (part.Contains("__belt") || part.Contains("__abs"))
                    ? new System.Collections.Generic.HashSet<int>() : null;
                Vector3 Map(Vector3 point) => build.Warp(wearer != null ? build.Clearance(point, part) : point);
                bool bind = wearer != null && (part.StartsWith("pelvis__", StringComparison.Ordinal) || part.Contains("__abs") || part.StartsWith("thigh_", StringComparison.Ordinal));
                if (bind) bind = (binding ??= new ArmorSkin(wearer)).Compatible(mi.Skin);
                for (int i = 0; i < src.GetSurfaceCount(); i++)
                {
                    var arrays = src.SurfaceGetArrays(i);
                    var pos = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
                    for (int j = 0; j < pos.Length; j++)
                    {
                        var p = pos[j];
                        pos[j] = Map(p);
                        if (pos[j] == p || j >= normals.Length) continue;
                        const float d = .0001f;
                        var jacobian = new Basis(Map(p + Vector3.Right*d) - pos[j],
                            Map(p + Vector3.Up*d) - pos[j], Map(p + Vector3.Back*d) - pos[j]);
                        normals[j] = (jacobian.Inverse().Transposed() * normals[j]).Normalized();
                    }
                    if (bind) binding.Bind(arrays, pos);
                    if (moving != null) moving.UnionWith(arrays[(int)Mesh.ArrayType.Bones].AsInt32Array());
                    arrays[(int)Mesh.ArrayType.Vertex] = pos;
                    if (normals.Length > 0) arrays[(int)Mesh.ArrayType.Normal] = normals;
                    copy.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(i), arrays);
                    copy.SurfaceSetMaterial(i, src.SurfaceGetMaterial(i));
                    copy.SurfaceSetName(i, src.SurfaceGetName(i));
                }
                mi.Mesh = copy;
                if (moving != null) ArmorFlex.Install(mi, moving, part.Contains("__belt"), Heavy * .01f);
            }
        }
    }
}
