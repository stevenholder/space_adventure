// The station over Haven, as far as it stands: the hangar the server simulates
// (server/data/haven/system.json), dressed with the arrivals kit. Everything
// solid is drawn from the same boxes that stop a ship.
//
// ponytail: a plain dock. Its outside is boxes and light until the visual
// track draws one; ids and measures come from the data either way.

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
        StandardMaterial3D hull = Paint(Hull), dark = Paint(Dark), floor = Paint("56626c", .1f, .8f), amber = Paint(Amber, .1f), panel = Paint("1a2c5c", .7f, .25f);
        StandardMaterial3D lamp = Light(Cream, 2.2f), edge = Light(Amber, 2.4f), teal = Light(Teal, 1.6f);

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
        Sign(def.Name.ToUpperInvariant(), new(0, h + 2.6f, z + 2.1f), 3.4f, Cream, 0, 2500);

        // ---- inside --------------------------------------------------------------
        for (int i = -1; i <= 1; i++)
        {
            Box(new(i * 18, h - .1f, 0), new(1.1f, .2f, 2 * z - 4), lamp, Near);
            Box(new(i * 18 + 9, h - .5f, 0), new(.6f, 1, 2 * z), dark, Near);
            foreach (int k in new[] { -1, 1 })
                root.AddChild(new OmniLight3D
                {
                    Position = new(i * 18, h - 2.5f, k * 11), OmniRange = 26, LightEnergy = 3.2f, LightColor = new Color("ffeccf"),
                    OmniAttenuation = .8f, ShadowEnabled = false, DistanceFadeEnabled = true, DistanceFadeBegin = 250, DistanceFadeLength = 80,
                });
        }
        foreach (int s in new[] { -1, 1 })
        {
            Box(new(s * (x - .06f), 6.2f, 0), new(.12f, .35f, 2 * z), teal, Near);
            Box(new(0, .012f, s * (z - .6f)), new(2 * x, .02f, .25f), amber, Near);
        }
        Box(new(0, 6.2f, -z + .06f), new(2 * x, .35f, .12f), teal, Near);
        // The field that holds the air in, and people: ships pass it.
        var field = Box(new(0, h / 2, z), new(2 * x, h, .02f), new ShaderMaterial { Shader = new Shader { Code = FieldCode } }, Near);
        field.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        yield return 4;

        foreach (string part in new[] { "struct.haven.pad", "struct.lounge.liner", "struct.lounge.portal", "struct.lounge.seat", "struct.lounge.planter", "struct.lounge.foliage" })
        {
            if (!assets.Has(part)) continue;
            foreach (bool _ in assets.PrepareModel(part)) yield return -1;
        }
        void Put(string part, float px, float py, float pz, float yaw = 0) => assets.Attach(part, root, node =>
        {
            node.Position = new(px, py, pz);
            node.RotationDegrees = new(0, yaw, 0);
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(node)) g.VisibilityRangeEnd = Near;
        });
        for (int i = 0; i < def.Pads.Length; i++)
        {
            float px = (float)def.Pads[i][0], pz = (float)def.Pads[i][1];
            Put("struct.haven.pad", px, -.08f, pz);
            Sign($"{i + 1:00}", new(px, .06f, pz + 5.2f), 1.1f, Amber);
            ((Node3D)root.GetChild(root.GetChildCount() - 1)).RotationDegrees = new(-90, 0, 0);
            yield return 5;
        }
        for (float at = -x + 1.5f; at < x; at += 3)
        {
            if (Mathf.Abs(at) > 3) Put("struct.lounge.liner", at, 0, -z);
            yield return 6;
        }
        for (float at = -z + 1.5f; at < z; at += 3)
        {
            Put("struct.lounge.liner", -x, 0, at, 90);
            Put("struct.lounge.liner", x, 0, at, -90);
            yield return 7;
        }
        Put("struct.lounge.portal", 0, 0, -z + .1f);
        Box(new(0, 2.2f, -z + .02f), new(4, 4.4f, .1f), dark, Near);
        Sign("ARRIVALS", new(0, 3.89f, -z + .65f), .42f, Cream);
        Sign(def.Name.ToUpperInvariant(), new(0, 8.6f, -z + .2f), 1.7f, Cream);
        yield return 8;
    }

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
