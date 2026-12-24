using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private void FabricationBay()
    {
        // The twin route stripes run east along z=6. Keep the clamp handles
        // inside the bench collision, clear of the player's working position.
        foreach (string part in new[] { "cabinet", "bridge" })
            Place(part, 20, 0, 3.8f);
        Place("carriage", 20, 0, 3.8f);
        fabricator = new BasicBench { Assets = WorkshopAssets ?? new AssetRegistry(null), Position = new(19.87f,1.245f,4.28f) };
        AddChild(fabricator);
        foreach (float x in new[] { 17.833f, 22.167f })
            Place("clamp", x, 1.227f, 4.449f);
        Place("pegboard", 18.837f, 2.164f, 3.337f);
        Place("bins", 18.843f, 1.248f, 3.576f);
        Place("rotor", 19.798f, 1.25f, 4.18f).Visible = Link == null;
        Place("recipe", 21.337f, 1.23f, 3.8f);
        Sign("POCKET PULSER", 21.337f, 1.756f, 4.114f, 0, .113f, Light);
        Sign("03   FABRICATION", 20, 4.135f, 4.273f, 0, .422f, Navy);
        foreach (float x in new[] { 17.79f, 18.01f, 21.99f, 22.21f })
            Part(x, 4.135f, 4.273f, .123f, .49f, .028f, Orange, -23);
        Block(20, 2.21f, 3.81f, 5.46f, 4.42f, 1.77f);
        foreach (float x in new[] { 17.833f, 22.167f })
            Block(x, 1.22f, 4.8f, .4f, .67f, .41f);
        // Back of the freestanding machine, visible from the service aisle.
        foreach (float x in new[] { 18.06f, 21.94f })
            Place("harness", x, 0, 2.78f, 180);
        Block(20, 2, 2.75f, 4.66f, 4, .56f);
        Sign("03   /   SERVICE", 20, 2.42f, 3.024f, 180, .26f, Cream);

        // Supply wall opposite the print head.
        foreach (float x in new[] { 16.11f, 17.63f, 22.37f, 23.89f })
        {
            Place("locker", x, 0, 11.16f, 180);
            Block(x, 1.8f, 11.16f, 1.48f, 3.6f, 1.23f);
        }
        foreach (string part in new[] { "bench", "tools" })
            Place(part, 20, 0, 11, 180);
        Block(20, 1.38f, 11, 2.84f, 2.76f, 1.15f);
        Part(20, 3.26f, 11.74f, 2.82f, .56f, .18f, Navy);
        Sign("TOOL   STORE", 20, 3.26f, 11.637f, 180, .29f, Light);
        foreach (float x in new[] { 15.25f, 18.45f, 21.55f, 24.75f })
        {
            Place("liner", x, 0, 0);
            Place("rib", x, 0, 12, 180);
        }
        Block(20, 2.5f, .25f, 12, 5, .46f);
        foreach (float x in new[] { 14.52f, 17, 23, 25.48f })
            Place("rib", x, 0, 0);
        foreach (float z in new[] { 2.13f, 9.87f })
        {
            Place("liner", 14, 0, z, 90);
            Place("liner", 26, 0, z, -90);
            foreach (float x in new[] { 14.35f, 25.65f })
                Block(x, 2.5f, z, .34f, 5, 3);
        }
        Place("harness", 14.51f, 0, 2.04f, 90);
        Place("harness", 25.49f, 0, 9.96f, -90);
        Place("portal", 26, 0, 6, -90);
        Sign("04   RANGE", 25.53f, 3.89f, 6, -90, .431f, Light);
        Sign("03   FABRICATION", 26.47f, 3.89f, 6, 90, .363f, Light);
        Block(14.63f, 2, 2.04f, .38f, 4, .7f);
        Block(25.37f, 2, 9.96f, .38f, 4, .7f);
        foreach (float x in new[] { 18.82f, 21.18f })
            AddChild(new SpotLight3D {
                Position = new(x, 3.45f, 4.25f), RotationDegrees = new(-70, 0, 0),
                LightColor = new Color("ffd09a"), LightEnergy = 2.07f, LightSpecular = .28f, SpotRange = 4.4f,
                SpotAngle = 52, ShadowEnabled = true, ShadowBlur = 2, LightCullMask = 1 });
        AddChild(new OmniLight3D {
            Position = new(21.34f, 2, 4.35f), OmniRange = 1.36f,
            LightColor = Teal, LightEnergy = .34f, LightSpecular = .04f, LightCullMask = 1 });
        AddChild(new ReflectionProbe {
            Position = new(20, 2.5f, 6), Size = new(12, 5.3f, 12),
            BoxProjection = true, Intensity = 1, CullMask = 1,
            AmbientMode = ReflectionProbe.AmbientModeEnum.Environment,
            EnableShadows = true, UpdateMode = ReflectionProbe.UpdateModeEnum.Once });
    }
}
