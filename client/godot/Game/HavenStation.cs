// The station over Haven, as far as it stands: the hangar the server simulates
// (server/data/haven/system.json), dressed with the arrivals kit. Everything
// solid is drawn from the same boxes that stop a ship.
//
// Keep the flight envelope free. Details land on the skin and the ceiling
// and the only objects between the pads are painted navigation aids.

using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

internal static class HavenStation
{
    private const string Hull = "8f9aa3", Dark = "2b3640", Amber = "ffa637", Cream = "f5eed6", Teal = "79d8d0";
    private const float Near = 420; // the inside is drawn from here on

    /// <summary>Builds it a step at a time; -1 waits for a model.</summary>
    public static IEnumerable<int> Build(StationDef def, Node parent, AssetRegistry assets)
    {
        var root = new Node3D { Name = "HavenStation", Position = new((float)def.Pos[0], (float)def.Pos[1], (float)def.Pos[2]) };
        parent.AddChild(root);
        float x = (float)def.Half[0], z = (float)def.Half[1], h = (float)def.Height;
        ImageTexture grain = Grain();
        yield return 1;

        StandardMaterial3D Paint(string tint, float metal = .35f, float rough = .55f) => new()
        {
            AlbedoColor = new Color(tint), AlbedoTexture = grain, Metallic = metal, Roughness = rough,
            Uv1Triplanar = true, Uv1Scale = Vector3.One * .11f,
        };
        StandardMaterial3D Light(string tint, float energy) => new()
        {
            AlbedoColor = new Color(tint), EmissionEnabled = true, Emission = new Color(tint), EmissionEnergyMultiplier = energy,
        };
        StandardMaterial3D hull = Paint(Hull), dark = Paint(Dark), amber = Paint(Amber, .1f), panel = Paint("1a2c5c", .7f, .25f);
        StandardMaterial3D lamp = Light(Cream, 1.8f), edge = Light(Amber, 2f), teal = Light(Teal, 1.4f);
        var swatch = Station.SurfaceMap();
        var floor = new ShaderMaterial { Shader = new Shader { Code = DeckCode } };
        floor.SetShaderParameter("swatch", swatch);
        floor.SetShaderParameter("bounds", new Vector2(x,z));

        MeshInstance3D Box(Vector3 at, Vector3 size, Material paint, float seen = 0)
        {
            var part = new MeshInstance3D { Mesh = new Godot.BoxMesh { Size = size }, Position = at, MaterialOverride = paint, VisibilityRangeEnd = seen };
            root.AddChild(part);
            return part;
        }

        // What stops you is what you see. Thin ones are its solar wings.
        foreach (double[] b in def.Solids)
            Box(new((float)b[0], (float)b[1], (float)b[2]), new((float)b[3] * 2, (float)b[4] * 2, (float)b[5] * 2), b[4] < .5 ? panel : hull);
        // The floor, down to the hull under it.
        Box(new(0, -.8f, 0), new(2 * x + 4, 1.6f, 2 * z + 4), floor);
        yield return 2;

        // ---- outside: read from a kilometre away -------------------------------
        foreach (int s in new[] { -1, 1 })
        {
            Box(new(s * (x + 20), 7.6f, -6), new(36, .5f, .7f), hull);               // the wing's spar
            for (int i = 0; i < 6; i++) Box(new(s * (x + 6 + i * 6), 8.02f, -6), new(.18f, .45f, 18), hull);
            Box(new(s * (x + 2.05f), 4.5f, 0), new(.12f, 1.1f, 2 * z), lamp);         // a row of lit decks
            Box(new(s * (x + 2.05f), -4.5f, 0), new(.12f, .5f, 2 * z), lamp);
            Box(new(s * (x + .15f), h / 2, z + 2.05f), new(1, h + 1, .2f), edge);     // the mouth
        }
        Box(new(0, h + .25f, z + 2.05f), new(2 * x + 1.3f, .9f, .2f), edge);
        Box(new(0, -.55f, z + 2.05f), new(2 * x + 1.3f, .5f, .2f), edge);
        Box(new(0, -11, -4), new(18, 6, 18), hull);
        Box(new(0, -17, -4), new(7, 8, 7), dark);
        Box(new(0, -21.2f, -4), new(7.6f, .4f, 7.6f), lamp);
        Box(new(-14, h + 9, -14), new(1.2f, 12, 1.2f), hull);
        Box(new(-14, h + 15.2f, -14), new(1.6f, .6f, 1.6f), Light("ff5a45", 4));
        Box(new(14, h + 5.5f, -12), new(12, 3, 14), dark);
        Box(new(14, h + 5.5f, -4.95f), new(10, .8f, .15f), lamp);
        yield return 3;

        void Sign(string text, Vector3 at, float height, string tint, float yaw = 0, float seen = Near) => root.AddChild(new Label3D
        {
            Text = text, Position = at, RotationDegrees = new(0, yaw, 0), FontSize = 96, PixelSize = height / 96,
            OutlineSize = 0, Modulate = new Color(tint), VisibilityRangeEnd = seen,
        });
        Box(new(0, h + 2.45f, z + 2.08f), new(x * 1.36f, 3.15f, .22f), dark);
        Sign(def.Name.ToUpperInvariant(), new(0, h + 2.45f, z + 2.24f), 2.85f, Cream, 0, 2500);

        // ---- inside --------------------------------------------------------------
        for (int i = -1; i <= 1; i++)
        {
            Box(new(i * 18, h - .1f, 0), new(1.4f, .2f, 2 * z - 4), dark, Near);
            foreach (int k in new[] { -1, 1 })
                root.AddChild(new OmniLight3D
                {
                    Position = new(i * 18, h - 2.5f, k * 11), OmniRange = 24, LightEnergy = 2.6f,
                    LightColor = new Color(k < 0 ? "ffdfae" : "c7e5ff"),
                    OmniAttenuation = .8f, ShadowEnabled = false, DistanceFadeEnabled = true, DistanceFadeBegin = 250, DistanceFadeLength = 80,
                });
        }
        foreach (int s in new[] { -1, 1 })
        {
            Box(new(s * (x - .06f), 6.2f, 0), new(.12f, .12f, 2 * z), teal, Near);
            Box(new(0, .012f, s * (z - .6f)), new(2 * x, .02f, .25f), amber, Near);
        }
        Box(new(0, 6.2f, -z + .06f), new(2 * x, .12f, .12f), teal, Near);
        // The field that holds the air in, and people: ships pass it.
        var field = Box(new(0, h / 2, z), new(2 * x, h, .02f), new ShaderMaterial { Shader = new Shader { Code = FieldCode } }, Near);
        field.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        yield return 4;

        foreach (string part in new[] { "struct.haven.pad", "struct.lounge.liner", "struct.lounge.portal", "struct.lounge.rib" })
        {
            if (!assets.Has(part)) continue;
            foreach (bool _ in assets.PrepareModel(part)) yield return -1;
        }
        var finishShader = new Shader { Code = Station.FinishCode };
        var finishes = new Dictionary<string, ShaderMaterial>();
        void Put(string part, float px, float py, float pz, float yaw = 0) => assets.Attach(part, root, node =>
        {
            node.Position = new(px, py, pz);
            node.RotationDegrees = new(0, yaw, 0);
            foreach (var mesh in AssetRegistry.Descendants<MeshInstance3D>(node))
            {
                mesh.VisibilityRangeEnd = Near;
                for (int i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
                {
                    if (mesh.GetActiveMaterial(i) is not BaseMaterial3D mat || mat.EmissionEnabled) continue;
                    if (!finishes.TryGetValue(mat.ResourceName, out var finish))
                    {
                        finish = new ShaderMaterial { Shader = finishShader };
                        finish.SetShaderParameter("swatch", swatch);
                        finish.SetShaderParameter("paint", mat.AlbedoColor);
                        finish.SetShaderParameter("rough", mat.Roughness);
                        finish.SetShaderParameter("metal", mat.Metallic);
                        finishes.Add(mat.ResourceName, finish);
                    }
                    mesh.SetSurfaceOverrideMaterial(i, finish);
                }
            }
        });
        for (int i = 0; i < def.Pads.Length; i++)
        {
            float px = (float)def.Pads[i][0], pz = (float)def.Pads[i][1];
            // The ring is 60 mm above its model origin. Leave the paint
            // 12 mm proud of the deck so it remains visible on approach.
            Put("struct.haven.pad", px, -.048f, pz);
            Sign($"{i + 1:00}", new(px, .06f, pz + 5.2f), 1.1f, Amber);
            ((Node3D)root.GetChild(root.GetChildCount() - 1)).RotationDegrees = new(-90, 0, 0);
            yield return 5;
        }
        for (float at = -x + 1.5f; at < x; at += 3)
        {
            if (Mathf.Abs(at) > 3) Put("struct.lounge.liner", at, 0, -z);
            if (Mathf.Abs(at) % 6 > 3) Put("struct.lounge.rib", at, h - 4.94f, -z);
            yield return 6;
        }
        for (float at = -z + 1.5f; at < z; at += 3)
        {
            Put("struct.lounge.liner", -x, 0, at, 90);
            Put("struct.lounge.liner", x, 0, at, -90);
            yield return 7;
        }
        Put("struct.lounge.portal", 0, 0, -z + .1f);
        Box(new(0, 1.62f, -z + .02f), new(3.1f, 3.24f, .1f), dark, Near);
        Sign("ARRIVALS", new(0, 3.89f, -z + .65f), .42f, Cream);
        Box(new(0, 8.6f, -z + .08f), new(22, 3.4f, .16f), dark, Near);
        Sign(def.Name.ToUpperInvariant(), new(0, 8.91f, -z + .2f), 1.7f, Cream);
        Sign("ORBITAL     /     FLIGHT DECK", new(0, 7.63f, -z + .2f), .46f, Amber);
        yield return 8;

        // The observation gallery, compression ribs, approach markers and
        // solar cell rails share one instanced draw per paint.
        var trim = new Dictionary<Material, List<Transform3D>>();
        void Tile(Material m, Vector3 pos, Vector3 size)
        {
            if (!trim.TryGetValue(m, out var batch)) trim[m] = batch = new();
            batch.Add(new Transform3D(Basis.Identity.Scaled(size), pos));
        }
        var glass = Paint("193345", .65f, .22f);
        var cabin = Light("ffdb9a", .75f);
        var frost = Light("8fcce6", .64f);
        var white = Paint("ddd8c6", .23f, .43f);
        foreach (int s in new[] { -1, 1 })
        {
            // Segmented windows divide the original illuminated stripes
            // into occupied decks. The bus bars mark both wing surfaces.
            for (int i = 0; i < 16; i++)
            {
                float p = -z + (i + .5f) * z / 8;
                Tile(dark, new(s*(x+2.12f),4.5f,p), new(.12f,1.65f,.37f));
                Tile(dark, new(s*(x+2.12f),-4.5f,p), new(.12f,.84f,.77f));
                if (i%5 == 1) Tile(glass, new(s*(x+2.12f),4.5f,p+1.5f), new(.1f,1.2f,2.7f));
            }
            for (int j = -2; j <= 2; j++)
            {
                Tile(dark, new(s*(x+20),8,-6+j*4), new(36,.44f,.14f));
                Tile(white, new(s*(x+20),8.23f,-6+j*4), new(36,.035f,.038f));
            }
            for (int j = 0; j < 4; j++)
            {
                Tile(amber, new(s*(x-1.45f),h+2.35f-j*.37f,z+2.09f), new(2,.22f,.18f));
                Tile(dark, new(s*(x+.11f),2+j*3.3f,z+2.18f), new(1.4f,.36f,.16f));
            }
            Tile(dark, new(s*(x-.08f),8.9f,0), new(.15f,3.3f,2*z));
            Tile(dark, new(s*(x-.08f),5.62f,0), new(.15f,1.05f,2*z));
            for (int j = 0; j < 8; j++)
            {
                float p = -z + 3 + j*6;
                Tile(white, new(s*(x-.19f),9.3f,p-2.8f), new(.33f,8.4f,.51f));
                Tile(amber, new(s*(x-.37f),6.64f,p-2.8f), new(.05f,2.67f,.51f));
                Tile(glass, new(s*(x-.16f),8.9f,p), new(.08f,2.73f,4.76f));
                for (int k = -1; k <= 1; k++)
                {
                    Tile((j+k)%3 == 0 ? frost : cabin, new(s*(x-.213f),9.92f,p+k*1.51f), new(.045f,.16f,1.26f));
                    Tile(dark, new(s*(x-.214f),8.9f,p+k*1.51f+.74f), new(.08f,2.78f,.14f));
                }
                Tile(white, new(s*(x-.1f),11.58f,p), new(.18f,1.82f,5.32f));
                Tile(teal, new(s*(x-.21f),5.62f,p), new(.07f,.12f,3.55f));
            }
            for (int j = 0; j < 3; j++)
            {
                float at = s*(14+j*6);
                Tile(dark, new(at,8.6f,-z+.07f), new(5.75f,3.35f,.14f));
                Tile(white, new(at,8.6f,-z+.16f), new(5.5f,3.12f,.08f));
                Tile(amber, new(at,7.34f,-z+.22f), new(5.5f,.35f,.08f));
                Tile(dark, new(at,5.65f,-z+.08f), new(5.95f,.95f,.14f));
                Tile(lamp, new(at,5.65f,-z+.19f), new(3.9f,.2f,.12f));
            }
            Tile(white,new(s*1.92f,2.25f,-z+.1f),new(.11f,4.45f,.16f));
            Tile(glass,new(s*.72f,1.62f,-z+.09f),new(1.37f,3.1f,.03f));
            Tile(amber,new(s*.72f,1.16f,-z+.12f),new(1.37f,.095f,.025f));
            Tile(teal,new(s*.13f,1.81f,-z+.12f),new(.04f,.7f,.025f));
            Sign("SHIP EXIT     /     FIELD ACTIVE",new(s*(x-.29f),11.6f,15),.37f,Dark,-90*s);
            root.AddChild(new OmniLight3D { Position=new(s*3.6f,3.35f,-z+1.5f),
                LightColor=new Color("ffd19a"), LightEnergy=1.55f, OmniRange=6.2f,
                ShadowEnabled=false, DistanceFadeEnabled=true, DistanceFadeBegin=56, DistanceFadeLength=20 });
        }
        for (int j = -3; j <= 3; j++)
        {
            float p = j*6;
            Tile(dark, new(0,h-.14f,p+3), new(2*x,.26f,.54f));
            Tile(white, new(0,h-.28f,p+3), new(2*x,.04f,.26f));
            foreach (int lane in new[] {-18,0,18})
            {
                Tile(lamp, new(lane,h-.22f,p), new(.81f,.06f,4.64f));
                Tile(amber,new(lane,h-.22f,p+2.54f),new(1.4f,.06f,.19f));
            }
        }
        var cube = new Godot.BoxMesh();
        foreach (var (material, instances) in trim)
        {
            var mesh = new MultiMesh { TransformFormat=MultiMesh.TransformFormatEnum.Transform3D,
                Mesh=cube, InstanceCount=instances.Count };
            for (int i=0; i<instances.Count; i++) mesh.SetInstanceTransform(i,instances[i]);
            root.AddChild(new MultiMeshInstance3D { Multimesh=mesh, MaterialOverride=material,
                VisibilityRangeEnd=Near, CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        }
    }

    // Project in deck metres. Uniform paint width survives a change in hangar
    // dimensions and derivative filtering keeps seams quiet during final approach.
    private const string DeckCode = """
        shader_type spatial;
        uniform sampler2D swatch : repeat_enable, filter_linear_mipmap_anisotropic;
        uniform vec2 bounds;
        varying vec2 p;
        void vertex(){ p=VERTEX.xz; }
        void fragment(){
            vec2 footprint=fwidth(p);
            float aa=max(.003,max(footprint.x,footprint.y)*.55);
            vec2 gaps=abs(mod(p,vec2(2.,3.))-vec2(1.,1.5));
            float gap=min(gaps.x,gaps.y);
            float seam=(1.-smoothstep(.008,.014+aa,gap))*(1.-smoothstep(.03,.26,aa));
            vec3 grain=texture(swatch,p*.47).rgb;
            float stain=texture(swatch,p*.009).r;
            float dust=texture(swatch,p*.054).r;
            float burn=smoothstep(.57,.89,stain*.5+dust*.3+grain.r*.2);
            vec2 wall=bounds-abs(p);
            float contact=smoothstep(.0,1.38,min(wall.x,wall.y));
            float strip=abs(abs(p.x)-1.65);
            float walk=(1.-smoothstep(.045,.057+aa,strip)) * (1.-smoothstep(-13.,-11.,p.y));
            float dash=step(.67,fract(p.y/1.5));
            float service=1.-smoothstep(.07,.08+aa,abs(wall.x-2.3));
            float amber=max(service,walk);
            float step_light=(1.-smoothstep(.044,.06+aa,abs(strip-.24)))*dash*step(-p.y,23.)*step(p.y,-12.);
            float caution=(1.-smoothstep(.39,.42+aa,abs(wall.y-1.5)))*step(.5,fract((p.x+p.y)*.8))*step(0.,p.y);
            vec3 base=mix(vec3(.066,.086,.107),vec3(.135,.166,.183),stain);
            base*=.91+.16*dust+.09*(grain.r-.5);
            base*=1.-.32*burn;
            base=mix(base,vec3(.86,.44,.072),max(amber,caution)*(.95-.42*burn));
            base=mix(base,vec3(.27,.28,.27),grain.g*.5);
            ALBEDO=base*(.42+.58*contact)*(1.-.51*seam);
            METALLIC=.28;
            ROUGHNESS=clamp(.48+.18*dust+.16*burn+.17*seam,.39,.87);
            EMISSION=vec3(.15,.76,.82)*step_light;
        }
        """;

    /// <summary>Grey plate with seams every fourth part, light enough to only shade the paint.</summary>
    private static ImageTexture Grain()
    {
        const int n = 256;
        var rng = new System.Random(11);
        byte[] px = new byte[n * n];
        for (int y = 0; y < n; y++)
            for (int x = 0; x < n; x++)
                px[y * n + x] = (byte)(x % 64 < 1 || y % 64 < 1 ? 150 : 232 + rng.Next(18) - (x / 64 * 7 + y / 64 * 5) % 4 * 4);
        using var image = Image.CreateFromData(n, n, false, Image.Format.L8, px);
        image.GenerateMipmaps();
        return ImageTexture.CreateFromImage(image);
    }

    private const string FieldCode = """
        shader_type spatial;
        render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, blend_add;
        void fragment() {
            vec2 rim = min(UV, 1. - UV) * vec2(60., 14.);
            float glow = exp(-1.4 * min(rim.x, rim.y));
            float wave = .5 + .5 * sin(UV.y * 90. + TIME * 1.3);
            ALBEDO = vec3(.32, .82, .86) * (.018 + .012 * wave + .5 * glow);
        }
        """;
}
