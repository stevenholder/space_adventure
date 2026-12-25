using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    // x 0..14, z 0..12. Keep the L-shaped training aisle clear from
    // the arrivals pressure door to the motor and east to fabrication.
    private void SalvageBay()
    {
        foreach (float x in new[] { 5.8f, 10.2f })
        {
            Place("column", x, 0, 3.8f);
            Block(x, 2, 3.8f, .7f, 4, 1.56f);
        }
        foreach (string part in new[] { "rail", "winch", "tray" })
            Place(part, 8, 0, 3.8f);
        MotorSalvage(Place("motor", 8, 1.49f, 3.8f, 12));
        BuildModules();
        Block(8, 1.4f, 3.8f, 3.65f, 2.8f, 2);
        // Caution stripe ends before the main twin route lines.
        foreach (float x in new[] { 5.14f, 10.86f })
            Part(x, .01f, 3.81f, .071f, .014f, 2.72f, Yellow);
        for (int i = 0; i < 26; i++)
            Part(5.26f + i*.218f, .01f, 5.13f, .1f, .013f, .248f, Yellow, yaw: -32);
        Part(8, .01f, 2.44f, 5.8f, .014f, .069f, Yellow);

        // Service shutter and the marked, non-traversable rear wall.
        Part(8, 2.1f, .24f, 5.25f, 4.2f, .25f, Black);
        for (int i = 0; i < 17; i++)
            Part(8, .15f + i*.229f, .38f, 4.88f, .213f, .084f, Navy);
        foreach (float x in new[] { 5.53f, 10.47f })
        {
            Part(x, 2, .45f, .158f, 4, .19f, Steel);
            for (int i = 0; i < 3; i++)
                Part(x, 1.1f + i*.88f, .55f, .045f, .59f, .025f, Light, glow: true);
        }
        Block(8, 2, .34f, 5.25f, 4, .48f);
        Part(8, 3.84f, .48f, 5.27f, .29f, .21f, Steel);
        Sign("02", 8, 2.87f, .44f, 0, .8f, Cream);
        Sign("SALVAGE", 8, 2.33f, .44f, 0, .215f, Yellow);
        Place("manifold", 4.64f, 0, .74f);
        Block(4.34f, 1.8f, .74f, 2.51f, 3.6f, .78f);

        // Work lights, case storage and cable returns flank the crane.
        Rack(1.65f, false);
        Rack(11.97f, true);
        Bench(1.2f, 6.27f, true);
        Bench(3.4f, 10.91f, false);
        Place("manifold", 12.24f, 0, 11.52f, 180);
        Block(12.15f, 1.77f, 11.58f, 2.46f, 3.54f, .9f);
        Place("case", 11.62f, 0, 9.91f, -16);
        Place("case", 11.62f, .777f, 9.91f, -16);
        Block(11.62f, .78f, 9.91f, 1.41f, 1.56f, 1.21f);
        Place("spool", 12.87f, 0, 9.74f, -65);
        Block(12.87f, .46f, 9.74f, 1.1f, .92f, 1.12f);

        Place("portal", 14, 0, 6, -90);
        Sign("03   FABRICATION", 13.53f, 3.89f, 6, -90, .363f, Light);
        Sign("02   SALVAGE", 14.47f, 3.89f, 6, 90, .41f, Light);
        Part(10.2f, 2.72f, 4.21f, 1.29f, .42f, .127f, Black);
        Sign("03   →", 10.2f, 2.72f, 4.287f, 0, .248f, Light);
        foreach (float z in new[] { 4.34f, 8f }) Place("rib", 0, 0, z, 90);
        foreach (float x in new[] { 1.65f, 5.38f, 10.64f, 13.43f }) Place("rib", x, 0, 0);
        foreach (float z in new[] { 2, 10 })
        {
            Place("liner", 14, 0, z, -90);
            Block(13.77f, 2.5f, z, .4f, 5, 3);
        }
        AddChild(new ReflectionProbe {
            Position = new(7, 2.5f, 6), Size = new(14, 5.35f, 12),
            OriginOffset = new(0, -.4f, 1), BoxProjection = true, Intensity = .85f,
            AmbientMode = ReflectionProbe.AmbientModeEnum.Environment, CullMask = 1,
            EnableShadows = true, UpdateMode = ReflectionProbe.UpdateModeEnum.Once });
        AddChild(new SpotLight3D {
            Position = new(8, 3.43f, 4.12f), RotationDegrees = new(-84, 0, 0),
            LightColor = Light, LightEnergy = 3.3f, SpotRange = 5.2f, SpotAngle = 49,
            ShadowEnabled = true, ShadowBlur = 2, LightCullMask = 1 });
    }

    private void Rack(float x, bool right)
    {
        Place("rack", x, 0, 1.06f);
        Block(x, 1.71f, 1.06f, 3.07f, 3.42f, 1.23f);
        for (int level = 0; level < 3; level++)
        foreach (int side in new[] { -1, 1 })
        {
            if (level == 1 && (right || side == 1)) continue; // interactive shelf items
            if (level == 2 && side == (right ? -1 : 1)) continue;
            bool cable = (level == 1 && side == (right ? 1 : -1));
            Place(cable ? "spool" : "case", x + side*.69f, .23f + level*1.015f, 1.06f);
        }
        Part(x, 3.32f, 1.67f, 2.86f, .31f, .07f, Navy);
        Sign(right ? "R 02   /   RETURNS" : "R 01   /   SPARES", x, 3.32f, 1.715f, 0, .18f, Light);
    }

    private void Bench(float x, float z, bool side)
    {
        foreach (string part in new[] { "bench", "tools" })
            Place(part, x, 0, z, side ? 90 : 180);
        Block(x, 1.38f, z, side ? 1.15f : 2.84f, 2.76f, side ? 2.84f : 1.15f);
        AddChild(new OmniLight3D {
            Position = new(x + (side ? .32f : 0), 2.34f, z - (side ? 0 : .32f)),
            OmniRange = 2.55f, LightColor = Light, LightEnergy = 1.17f, LightCullMask = 1 });
    }
}
