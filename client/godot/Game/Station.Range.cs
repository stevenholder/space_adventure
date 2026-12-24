using Godot;
using System.Linq;

namespace SpaceAdventure.Game;

public partial class Station
{
    private readonly MeshInstance3D[] targetOutlines = new MeshInstance3D[3];

    private void UpdateTargetOutlines()
    {
        for (int lane=0; lane<targetOutlines.Length; lane++)
            targetOutlines[lane].Visible = step == "range" && (hits & (1 << lane)) == 0;
    }

    private void Range()
    {
        Wall(26,-9,18,true); Wall(38,-9,18,true); Wall(32,-18,12);
        for (int i = 0; i < 6; i++)
        {
            Place("baffle", 26.16f, 0, -1.5f - i*3, 90);
            Place("baffle", 37.84f, 0, -1.5f - i*3, -90);
        }

        // Keep the three target faces visible from the middle of the route.
        // The continuous collision box also closes the gaps at the outer walls.
        Block(32, 1, -1.75f, 12, 2, .84f);
        var targets = new Node3D[3];
        for (int i = 0; i < 3; i++)
        {
            float x = 28.25f + 3.75f*i;
            Place("trap", 28 + 4*i, 0, -17.63f);
            targets[i] = Place("bullseye", x, 0, -14.8f);
            Place("carrier", x, 0, -14.8f);
            for (int j = 0; j < 4; j++)
                Place("track", x, 0, -2.95f - 4*j);
            Place("shelf", x, 0, -1.75f);
            Place("lintel", x, 0, -.43f);
            Sign($"LANE   0{i+1}", x, 4.13f, -.043f, 0, .376f, Navy);
            Sign(i == 1 ? "05   SHUTTLE   →" : $"0{i+1}", x, .55f, -1.386f, 0, i == 1 ? .175f : .315f, Light);
            foreach (int side in new[] { -1, 1 })
            {
                Part(x + side*1.47f, .009f, -8.38f, .062f, .014f, 12.4f, Cream);
                for (int mark = 0; mark < 5; mark++)
                    Part(x + side*1.32f, .011f, -3.4f - mark*2.5f, .24f, .014f, .067f, Yellow);
            }
            AddChild(new SpotLight3D {
                Position = new(x, 3.99f, -11.7f), RotationDegrees = new(-32, 0, 0),
                LightColor = new Color("ffead0"), LightEnergy = 5.3f, SpotRange = 6,
                SpotAngle = 32, LightSpecular = .1f, LightCullMask = 1 });
        }
        // Finish duplicating the three panels before adding their individual cues.
        for (int lane=0; lane<targets.Length; lane++)
        {
            var face = AssetRegistry.Descendants<MeshInstance3D>(targets[lane]).First();
            targetOutlines[lane] = InteractionOutline.Attach(face, .064f, outlineBounds: true);
        }
        UpdateTargetOutlines();
        foreach (float x in new[] { 26.51f, 30.125f, 33.875f, 37.49f })
        {
            Place("guard", x, 0, -1.14f);
            Block(x, .74f, -1.14f, .35f, 1.48f, 1.78f);
        }
        foreach (float x in new[] { 26.54f, 37.46f })
        {
            Part(x, 2.42f, -.43f, .251f, 2.47f, .355f, Navy);
            Part(x, 2.42f, -.242f, .09f, 1.6f, .044f, Yellow);
        }
        Place("pack", 30.94f, 1.08f, -1.75f, 8);
        Place("pack", 36.69f, 1.08f, -1.75f, -12);

        // Perimeter services leave the eastbound shuttle turn open at x=36.
        Place("dispenser", 39.05f, 0, 6, -90);
        Place("pack", 38.24f, 1.155f, 6, -90);
        Sign("PRACTICE", 38.305f, 2.55f, 6, -90, .176f, Teal);
        Sign("AMMO", 38.305f, 2.334f, 6, -90, .175f, Light);
        Block(38.82f, 1.58f, 6, 1.64f, 3.16f, 1.86f);
        foreach (float z in new[] { 1.85f, 10.15f })
        {
            Place("liner", 40, 0, z, -90);
            Block(39.78f, 2.5f, z, .46f, 5, 3);
        }
        foreach (float z in new[] { 3.62f, 8.38f })
        {
            Place("rib", 40, 0, z, -90);
            Place("locker", 39.16f, 0, z, -90);
            Block(39.16f, 1.8f, z, 1.27f, 3.6f, 1.49f);
        }
        Part(38.89f, 3.826f, 6, .86f, .658f, 4.1f, Navy);
        Part(38.44f, 4.168f, 6, .12f, .073f, 4.12f, Orange);
        foreach (float z in new[] { 4.92f, 7.08f })
            Part(38.93f, 4.52f, z, .18f, .946f, .16f, Steel);
        Sign("←   04   RANGE", 38.443f, 3.826f, 6, -90, .366f, Light);
        foreach (float z in new[] { 2.14f, 9.86f })
        {
            Place("liner", 26, 0, z, 90);
            Block(26.24f, 2.5f, z, .47f, 5, 3);
        }
        foreach (float x in new[] { 27.68f, 30.82f })
        {
            Place("liner", x, 0, 12, 180);
            Block(x, 2.5f, 11.76f, 3, 5, .46f);
        }
        Place("portal", 36, 0, 12);
        Sign("05   SHUTTLE", 36, 3.89f, 11.53f, 180, .414f, Light);
        Sign("04   RANGE", 36, 3.89f, 12.47f, 0, .431f, Light);


        AddChild(new ReflectionProbe {
            Position = new(33, 2.5f, 4), Size = new(14, 5.35f, 16),
            OriginOffset = new(-1, 0, -2), BoxProjection = true, Intensity = .86f,
            AmbientMode = ReflectionProbe.AmbientModeEnum.Environment, CullMask = 1,
            EnableShadows = true, UpdateMode = ReflectionProbe.UpdateModeEnum.Once });
    }
}
