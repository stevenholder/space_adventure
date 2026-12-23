using Godot;
using System.Collections.Generic;

namespace SpaceAdventure.Game;

public partial class Station
{
    // Authoring coordinates and dimensions live in art/tools/bpy/arrivals.py.
    // Keep the GLBs outside res:// and the review collision independent of detail.
    private readonly Dictionary<string, Node3D> modules = new();

    private bool LoadLounge()
    {
        var registry = new AssetRegistry(null);
        foreach (string part in new[] { "window", "seat", "arm", "rib", "planter", "foliage", "portal", "liner", "deck", "motor" })
        {
            string id = "struct.lounge." + part;
            registry.Attach(id, this, node => modules.Add(part, node));
            if (!modules.ContainsKey(part))
            {
                GD.PushError($"Station asset missing: {id}. Check the art directory.");
                GetTree().Quit(1);
                return false;
            }
        }
        GD.Print($"Station: {modules.Count} Blender modules loaded");
        return true;
    }

    private void Place(string part, float x, float y, float z, float angle = 0)
    {
        var source = modules[part];
        // Reuse the first instance and share the imported mesh/material resources.
        Node3D node = source;
        if (source.HasMeta("placed"))
        {
            node = (Node3D)source.Duplicate();
            AddChild(node);
        }
        else source.SetMeta("placed", true);
        node.Position = new(x, y, z);
        node.RotationDegrees = new(0, angle, 0);
    }

    private void Lounge()
    {
        // Panoramic port bay and the forward observation window.
        Block(0, 2.5f, 18, .88f, 5, 12);
        Block(10, 2.5f, 24, 12, 5, .88f);
        var glass = new QuadMesh {
            Size = new(3.61f, 4.02f),
            Material = new ShaderMaterial { Shader = new Shader { Code = Glazing } }
        };
        void Pane(Vector3 position, float yaw) => AddChild(new MeshInstance3D {
            Mesh = glass, Position = position, RotationDegrees = new(0, yaw, 0),
            Layers = 2, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
        });
        for (int i = 0; i < 3; i++)
        {
            Place("window", 0, 0, 14 + i * 4, 90);
            Place("window", 6 + i * 4, 0, 24, 180);
            Pane(new(.19f, 2.64f, 14 + i * 4), 90);
            Pane(new(6 + i * 4, 2.64f, 23.81f), 180);
        }
        for (int i = 0; i <= 3; i++)
        {
            Place("rib", 0, 0, 12.4f + i * 3.73f, 90);
            Place("rib", 4.4f + i * 3.73f, 0, 24, 180);
        }

        foreach (int x in new[] { 5, 14, 26, 35 })
        {
            for (int i = -2; i <= 2; i++) Place("seat", x + i, 0, 23, 180);
            foreach (float end in new[] { -2.62f, 2.62f }) Place("arm", x + end, 0, 23, 180);
            Block(x, .64f, 23, 5.48f, 1.28f, 1.2f);
        }
        for (int i = -2; i <= 2; i++) Place("seat", 1, 0, 18 + i, 90);
        foreach (float end in new[] { 15.38f, 20.62f }) Place("arm", 1, 0, end, 90);
        Block(1, .64f, 18, 1.2f, 1.28f, 5.48f);
        foreach (int z in new[] { 14, 22 })
        {
            Place("planter", 1, 0, z, 90);
            Block(1, .5f, z, 1.26f, 1, 2.5f);
            for (int i = -2; i <= 2; i++) Place("foliage", 1, .93f, z + i * .425f, i * 71);
        }
        Place("portal", 8, 0, 12);
        Sign("02   SALVAGE", 8, 3.89f, 12.46f, 0, .43f, Light);
        Sign("01   ARRIVALS", 8, 3.89f, 11.53f, 180, .4f, Light);
        foreach (float x in new[] { 1.5f, 4.5f, 11.5f, 14.5f, 17.5f })
        {
            Place("liner", x, 0, 12);
            Block(x, 2.5f, 12.25f, 3, 5, .29f);
        }
        Sign("01", 4.27f, 2.85f, 12.4f, 0, 1.17f, Navy);
        Sign("ARRIVALS", 4.27f, 2.04f, 12.4f, 0, .235f, Navy);
        for (int i = 0; i < 3; i++)
            Part(5.14f + i * .17f, 2.8f, 12.38f, .096f, .66f, .025f, Orange, -24);
    }
}
