using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private Node3D leftLeaf, rightLeaf;
    private float gateTravel;
    private readonly Label3D[] gatePads = new Label3D[2];

    private void SkipGate()
    {
        Place("portal", 20, 0, 18, -90);
        Sign("SKIP   TUTORIAL", 19.53f, 3.89f, 18, -90, .391f, Light);
        Sign("01   ARRIVALS", 20.47f, 3.89f, 18, 90, .4f, Light);
        foreach (float z in new[] { 14, 22 })
        {
            Place("liner", 20, 0, z, -90);
            Block(19.77f, 2.5f, z, .44f, 5, 3);
        }
        Sign("05", 19.59f, 2.77f, 14.19f, -90, 1.06f, Navy);
        Sign("SHUTTLE   DOCK", 19.59f, 2.02f, 14.19f, -90, .237f, Navy);
        foreach (int s in new[] { -1, 1 })
        {
            float yaw = s*90;
            float z = 18 - s*1.97f;
            Place("pad", 20 + s*.56f, 1.56f, z, yaw);
            gatePads[s < 0 ? 0 : 1] = Sign("E", 20 + s*.783f, 1.645f, z, yaw, .233f, Teal);
            Block(20 + s*.57f, 1.56f, z, .44f, .86f, .5f);
            Part(20 + s*.456f, 3.325f, 18, .035f, .067f, 2.35f, Teal, glow:true);
            AddChild(new OmniLight3D {
                Position = new(20 + s*1.31f, 2.23f, 18), OmniRange = 3.7f,
                LightColor = Teal, LightEnergy = .52f, LightSpecular = .16f });
        }

        leftLeaf = Place("leaf", 20, 0, 18, -90);
        rightLeaf = Place("leaf", 20, 0, 18, 90);
        skip = new StaticBody3D { Position = new(20,1.62f,18) };
        AddChild(skip);
        skip.AddChild(new CollisionShape3D {
            Shape = new BoxShape3D { Size = new(.28f,3.3f,3) } });
    }

    private void SetGateTravel(float progress)
    {
        gateTravel = progress;
        float offset = 1.54f * Mathf.SmoothStep(0, 1, progress);
        leftLeaf.Position = new(20, 0, 18 - offset);
        rightLeaf.Position = new(20, 0, 18 + offset);
        // Hold the barrier until the doorway is clear.
        skip.CollisionLayer = progress >= 1 ? 0u : 1u;
        if (progress == 0 || progress >= 1)
            foreach (var pad in gatePads) pad.Text = progress == 0 ? "E" : "✓";
    }

    private void GateKey(Key key)
    {
        if (key == Key.Escape) confirm = false;
        if (!AtGate || bypass) return;
        if (key == Key.E) confirm = true;
        if (key == Key.Enter && confirm)
        {
            confirm = false;
            bypass = true;
        }
    }
}
