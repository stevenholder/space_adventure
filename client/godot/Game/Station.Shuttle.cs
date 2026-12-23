using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private void ShuttleDock()
    {
        // The ship runs parallel to the starboard wall. Its docking seal meets
        // the end of the four metre transfer passage at x=44.
        Place("fuselage", 47.77f, 0, 18);
        Place("livery", 47.77f, 0, 18);
        Place("pylon", 47.77f, 0, 11.68f);
        foreach (float x in new[] { 42.77f, 52.77f })
            Place("nacelle", x, 0, 11.68f);
        AddChild(new OmniLight3D {
            Position = new(42.4f, 4.1f, 25.5f), OmniRange = 11,
            LightColor = new Color("b5dcff"), LightEnergy = .57f, LightSpecular = .16f, OmniAttenuation = .52f });

        Place("portal", 40, 0, 18, -90);
        Sign("05   BOARD", 39.53f, 3.89f, 18, -90, .422f, Light);
        Sign("SHUTTLE   DOCK", 40.47f, 3.89f, 18, 90, .351f, Light);
        Place("collar", 41.14f, 0, 18, -90);
        Place("collar", 43.08f, 0, 18, -90);
        Place("liner", 42, 0, 16, 180);
        Place("liner", 42, 0, 20);
        Place("tunnel", 42, 0, 16.19f);
        Place("tunnel", 42, 0, 19.81f, 180);
        foreach (float z in new[] { 16.29f, 19.71f })
            Block(42, 2.36f, z, 4, 4.72f, .58f);
        Place("hatch", 43.7f, 0, 18, -90);
        Block(43.64f, 2.3f, 18, .95f, 4.6f, 3.87f);
        Sign("COLONY   /   01", 43.355f, 3.52f, 18, -90, .232f, Light);
        foreach (float z in new[] { 16.38f, 19.62f })
        {
            Place("reader", 38.54f, 0, z, -90);
            Block(38.54f, .83f, z, .79f, 1.66f, .83f);
            Sign("PASS", 38.122f, 1.411f, z, -90, .118f, Teal);
        }

        // Departure board above the baggage staging area. Leave the central
        // dashed shortcut and the turn from the range unobstructed.
        foreach (float x in new[] { 21.86f, 24.93f, 28, 31.07f })
        {
            Place("liner", x, 0, 12);
            Block(x, 2.5f, 12.23f, 3, 5, .46f);
        }
        Place("board", 27.5f, 2.94f, 12.86f);
        Sign("05    DEPARTURES", 26.89f, 3.74f, 13.123f, 0, .36f, Light);
        Sign("STATION", 25.83f, 2.566f, 13.128f, 0, .174f, Cream);
        Sign("COLONY   01", 29.13f, 2.566f, 13.128f, 0, .174f, Cream);
        Sign("BOARD   →", 29.238f, 2.096f, 13.128f, 0, .248f, Teal);
        Block(27.5f, 2.94f, 12.86f, 5.87f, 2.52f, .59f);
        Place("trolley", 27.46f, 0, 14.16f);
        Place("case", 27.05f, .452f, 14.16f);
        Place("suitcase", 28.19f, .452f, 14.16f, -7);
        Block(27.54f, .96f, 14.16f, 2.87f, 1.92f, 1.27f);
        Place("suitcase", 31.54f, 0, 13.35f, 24);
        Block(31.54f, .72f, 13.35f, .81f, 1.44f, .68f);
        foreach (float x in new[] { 23.07f, 32.91f })
        {
            Place("planter", x, 0, 13.24f, 90);
            Block(x, .52f, 13.24f, 2.51f, 1.04f, 1.28f);
            for (int i = -2; i <= 2; i++)
                Place("foliage", x + i*.421f, .93f, 13.24f, i*67);
        }
        foreach (float x in new[] { 24.35f, 28, 32, 36, 39.55f })
            Place("rib", x, 0, 24, 180);
        foreach (float z in new[] { 14, 22 })
        {
            Place("liner", 20, 0, z, 90);
            Block(20.24f, 2.5f, z, .47f, 5, 3);
        }
        Place("liner", 22, 0, 24, 180);
        Block(22, 2.5f, 23.77f, 3, 5, .46f);
        Place("suitcase", 32.42f, 0, 21.91f, -22);
        Block(32.42f, .72f, 21.91f, .81f, 1.44f, .68f);
        AddChild(new ReflectionProbe {
            Position = new(31.95f, 2.5f, 18), Size = new(24.1f, 5.35f, 12),
            OriginOffset = new(1.5f, -.35f, 0), BoxProjection = true, Intensity = .91f,
            AmbientMode = ReflectionProbe.AmbientModeEnum.Environment, CullMask = 1,
            EnableShadows = true, UpdateMode = ReflectionProbe.UpdateModeEnum.Once });
    }
}
