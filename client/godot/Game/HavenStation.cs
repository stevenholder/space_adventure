using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

internal static class HavenStation
{
    // The silhouette stays up while the detail loads. No seam between LODs.
    public static IEnumerable<int> Build(StationDef def, Node parent, AssetRegistry assets, PortDef port = null)
    {
        var root = new Node3D { Name = "HavenStation", Transform = new Transform3D(
            new Basis(Frame.ToGodot(def.Deck.East), Frame.ToGodot(def.Deck.Up), Frame.ToGodot(def.Deck.North)),
            new((float)def.Pos[0], (float)def.Pos[1], (float)def.Pos[2])) };
        // A faction's station has the inside of Haven's in a hull of its own (docs/WORLDS.md).
        string kit = PlaceNames.Kit(def.Faction), line = PlaceNames.LineOf(def);
        parent.AddChild(root);
        // Two ways lead out through the rear: the wall round them comes with their piece.
        bool links = System.Array.Exists(def.Pieces, p => p.Name == "links");
        float x = (float)def.Half[0], z = (float)def.Half[1], h = (float)def.Height;
        var paint = new HavenPort();
        yield return 1;

        IEnumerable<int> Place(string key, Vector3 at = default, float yaw = 0)
        {
            string id = key == "hull" && def.Model != "" ? def.Model : key == "hull" && kit != "" ? $"struct.{kit}.station" : "struct.orbital." + key;
            if (!assets.Has(id)) yield break;
            foreach (bool _ in assets.PrepareModel(id)) yield return -1;
            assets.Attach(id, root, node =>
            {
                node.Position = at;
                node.RotationDegrees = new(0, yaw, 0);
                if (key != "hull") paint.Finish(node, false);
                foreach (var mesh in AssetRegistry.Descendants<MeshInstance3D>(node))
                {
                    if (key != "hull")
                    {
                        mesh.VisibilityRangeEnd = key is "leaf" or "skin" or "plant" ? 950 : 420;
                        continue;
                    }
                    // Haven's local marine fog otherwise erases the entire station from below.
                    for (int i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
                        if (mesh.GetActiveMaterial(i) is BaseMaterial3D mat) mat.DisableFog = true;
                }
            });
            yield return 1;
        }
        void Sign(string text, Vector3 at, float size, string tint = "fff0cf", float pitch = 0, float yaw = 0)
        {
            root.AddChild(new Label3D {
                Text = text, Position = at, FontSize = 112, PixelSize = size / 112,
                RotationDegrees = new(pitch, yaw, 0), OutlineSize = 0,
                Modulate = new Color(tint), VisibilityRangeEnd = 420,
            });
        }

        void Times(Vector3 at, float size, int end, float yaw = 0) // Shuttle.cs writes them
        {
            Sign("NO SERVICE", at, size, "ffc35c", yaw: yaw);
            Node board = root.GetChild(root.GetChildCount() - 1);
            board.AddToGroup(Boot.FerryBoards);
            if (line != null) board.SetMeta(Boot.FerryLine, line);
            board.SetMeta(Boot.FerryEnd, end);
        }

        foreach (int step in Place("hull")) yield return step;
        if (root.GetChildCount() == 0)
        {
            // A stripped install can still fly and land against the server geometry.
            foreach (double[] b in def.Solids)
            {
                root.AddChild(new MeshInstance3D {
                    Mesh = new Godot.BoxMesh { Size = new((float)b[3]*2, (float)b[4]*2, (float)b[5]*2) },
                    Position = new((float)b[0], (float)b[1], (float)b[2]),
                });
                yield return 1;
            }
            root.AddChild(new MeshInstance3D {
                Mesh = new Godot.BoxMesh { Size = new(2*x,1.5f,2*z) }, Position = new(0,-.75f,0),
            });
            yield break;
        }
        if (kit == "")
        {
            foreach (int step in Place("skin")) yield return step;
            foreach (int step in Place("plant")) yield return step;
            foreach (int side in new[] { -1, 1 })
                foreach (int end in new[] { -1, 1 })
                    foreach (int step in Place("leaf", new(side*82, 7, -5+end*5), end > 0 ? 0 : 180)) yield return step;
        }
        Sign(def.Name.ToUpperInvariant(), new(0,17,24.88f), 2.55f);
        root.AddChild(new MeshInstance3D {
            Mesh = new QuadMesh { Size = new(2*x,h) }, Position = new(0,h/2,z),
            MaterialOverride = new ShaderMaterial { Shader = Look.Shader(FieldCode) },
            VisibilityRangeEnd = 420, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        foreach (int i in new[] { -1, 0, 1 })
            foreach (int k in new[] { -1, 1 })
                root.AddChild(new OmniLight3D {
                    Position = new(i*18, h-2.5f, k*11), OmniRange = 26, LightEnergy = 2.85f,
                    LightColor = new Color("ffeccf"), OmniAttenuation = .8f, ShadowEnabled = false,
                    DistanceFadeEnabled = true, DistanceFadeBegin = 250, DistanceFadeLength = 80,
                });
        yield return 1;

        foreach (int step in Annexes(def, root, assets)) yield return step;

        foreach (int step in Place("lanes")) yield return step;
        for (int i = 0; i < def.Pads.Length; i++)
        {
            Vector3 center = new((float)def.Pads[i][0], 0, (float)def.Pads[i][1]);
            // One with a lift has the lift's marks (Boot.Hangar.cs), its number beside them.
            bool lift = port != null && System.Array.Exists(port.Pads, p => p.No == i + 1);
            if (!lift) foreach (int step in Place("pad", center)) yield return step;
            Sign($"{i+1:00}", center + new Vector3(0,.045f,lift ? 6.1f : 4.6f), 2.1f, "fff3cf", -90);
        }
        for (int i = -20; i <= 20; i += 8)
        {
            foreach (int step in Place("rib", new(0,0,i))) yield return step;
            foreach (int side in new[] { -1, 1 })
                foreach (int step in Place("bay", new(side*x,0,i), -90*side)) yield return step;
        }
        foreach (int side in new[] { -1, 1 })
        {
            foreach (int i in new[] { -12, -4, 12 })
                foreach (int step in Place("shutter", new(side*x,0,i), -90*side)) yield return step;
            Sign(side < 0 ? "01" : "03", new(side*(x-.05f),3.95f,4), 4.65f, "1b4055", yaw: -90*side);
            Sign(kit == "" ? "HAVEN" : def.Faction.ToUpperInvariant(), new(side*(x-.05f),3.95f,20), 1.46f, "1b4055", yaw: -90*side);
            foreach (int i in new[] { -10, -2, 14 })
                foreach (int step in Place("reel", new(side*x,0,i), -90*side)) yield return step;
            for (int i = links ? 26 : 10; i <= 26; i += 8)
                foreach (int step in Place("bay", new(side*i,0,-z))) yield return step;
        }
        if (!links) foreach (int step in Place("coast", new(0,0,-z))) yield return step;
        foreach (int step in Place("arrival", new(0,0,-z))) yield return step;
        // The shuttle's own pad, and when it leaves (Shuttle.cs writes it).
        Sign(kit == "" ? "HAVEN PORT SHUTTLE" : "SHUTTLE TO THE GROUND", new(0,8.22f,-z+.86f), .5f);
        Times(new(0,7.66f,-z+.86f), .5f, 1);
        // The public board of the hall: the shuttle at both its ends, and nothing about freight.
        foreach (double[] b in def.Boards)
        {
            var at = new Vector3((float)b[0], (float)b[1], (float)b[2]);
            float yaw = (float)b[3], wide = (float)b[4], big = wide / 16;
            Sign("PORT SHUTTLE", at + Vector3.Up * big * 1.05f, big, yaw: yaw);
            Vector3 aside = new Vector3(wide / 4, 0, 0).Rotated(Vector3.Up, Mathf.DegToRad(yaw));
            foreach (int end in new[] { 1, 0 })
            {
                Vector3 half = at + (end == 1 ? -aside : aside);
                Sign(end == 1 ? "FROM THIS STATION" : "FROM THE GROUND", half - Vector3.Up * big * .15f, big * .55f, "9fd8de", yaw: yaw);
                Times(half - Vector3.Up * big * .95f, big * .55f, end, yaw);
            }
        }
        Sign("ARRIVALS", new(0,6,-z+.86f), 1.6f);
        Sign(def.Name.ToUpperInvariant(), new(0,10,-z+.6f), Mathf.Min(1.22f, 15.2f / def.Name.Length));
        yield return 1;
    }

    private const float Far = 420; // from here a piece is its lod1, and its lamps are out

    /// <summary>What stands beside the hangar: the pieces of the station's row in system.json, each at rest, and its lamps.</summary>
    private static IEnumerable<int> Annexes(StationDef def, Node3D root, AssetRegistry assets)
    {
        foreach (StationPiece piece in def.Pieces)
        {
            bool two = assets.Has(piece.Asset + ".lod1");
            foreach (string id in two ? new[] { piece.Asset, piece.Asset + ".lod1" } : new[] { piece.Asset })
            {
                foreach (bool _ in assets.PrepareModel(id)) yield return -1;
                assets.Attach(id, root, node =>
                {
                    node.Position = new((float)piece.At[0], (float)piece.At[1], (float)piece.At[2]);
                    node.RotationDegrees = new(0, (float)piece.Yaw, 0);
                    node.SetMeta(PartName, piece.Name);
                    foreach (var mesh in AssetRegistry.Descendants<MeshInstance3D>(node))
                    {
                        if (id != piece.Asset) mesh.VisibilityRangeBegin = Far;
                        else if (two) mesh.VisibilityRangeEnd = Far;
                        // Haven's local marine fog otherwise erases it from below, as the hull.
                        for (int i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
                            if (mesh.GetActiveMaterial(i) is BaseMaterial3D mat) mat.DisableFog = true;
                    }
                });
                yield return 1;
            }
        }
        foreach (double[] l in def.Lights)
            root.AddChild(new OmniLight3D {
                Position = new((float)l[0], (float)l[1], (float)l[2]), OmniRange = (float)l[3], LightEnergy = (float)l[4],
                LightColor = new Color("ffeccf"), OmniAttenuation = .8f, ShadowEnabled = false,
                DistanceFadeEnabled = true, DistanceFadeBegin = 250, DistanceFadeLength = 80,
            });
    }

    private const string PartName = "part";

    /// <summary>What is drawn of the pieces with that name in a built station, near and far, each standing at rest.</summary>
    public static IEnumerable<Node3D> Part(Node station, string name)
    {
        foreach (Node child in station.GetChildren())
            if (child is Node3D part && part.HasMeta(PartName) && (string)part.GetMeta(PartName) == name) yield return part;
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
