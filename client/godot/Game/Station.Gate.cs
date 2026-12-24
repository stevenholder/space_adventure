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
            gatePads[s < 0 ? 0 : 1] = Sign(UseKey, 20 + s*.783f, 1.645f, z, yaw, .233f, Teal);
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
        UpdateGatePads();
    }

    private void UpdateGatePads()
    {
        string text = gateTravel > 0 || bypass ? "✓" : confirm ? "ENTER" : UseKey;
        foreach (var pad in gatePads)
        {
            if (pad.Text == text) continue;
            pad.Text = text;
            pad.PixelSize = .233f / (pad.FontSize * Mathf.Max(1f,text.Length * .65f));
        }
    }

    // Loopback smoke test: traverse the real collider and send normal key events.
    private int gateCheckPhase;
    private void CheckSkipRoute(double delta)
    {
        void Press(Key key)
        {
            foreach (bool down in new[] { true, false })
                Godot.Input.ParseInputEvent(new InputEventKey { Keycode=key, PhysicalKeycode=key, Pressed=down });
            Godot.Input.FlushBufferedEvents();
        }

        if (boarding) return;
        if (step == "skipped" && gateTravel < 1)
        {
            if (skip.CollisionLayer == 0) Fail("gate unlocked before leaves cleared");
            return;
        }
        var target = new Vector3(step == "skipped" ? 39 : 18,0,18);
        var diff = target - walker.Position;
        if (diff.Length() > .01f)
        {
            Walk(diff.LimitLength(Speed * (float)delta));
            nextAction = .35;
            return;
        }
        if ((nextAction -= delta) > 0) return;
        nextAction = .35;
        var use = UI.Binds.Of("interact");
        switch (gateCheckPhase++)
        {
            case 0:
                if (!CanSkip || gatePads[0].Text != UseKey || !walker.TestMove(walker.GlobalTransform,Vector3.Right*4))
                    Fail("pad binding or initial collision");
                Press(use);
                break;
            case 1:
                if (!confirm || gatePads[0].Text != "ENTER") Fail("missing gate confirmation");
                Press(Key.Escape);
                break;
            case 2:
                if (confirm || bypass || MenuOpen()) Fail("cancel opened gate or menu");
                Press(use);
                break;
            case 3:
                if (!confirm) Fail("cannot retry");
                Press(Key.Enter);
                break;
            case 4:
                if (!AtDock || skip.CollisionLayer != 0) { Fail("could not reach dock"); return; }
                GD.Print("SKIP PASS: cancel, confirm, gate crossing and dock");
                Press(use);
                break;
            case 5:
                if (!boardConfirm) Fail("missing boarding confirmation");
                Press(Key.Enter);
                break;
            default: Fail("boarding stalled"); break;
        }
    }

    // The live and standalone stations share the same keypad and confirmation.
    private bool GateKey(Key key)
    {
        if (!AtGate || bypass || (Link != null && !CanSkip)) return false;
        if (key == Key.Escape) { confirm = false; return true; }
        if (confirm && key is Key.Enter or Key.KpEnter)
        {
            confirm = false;
            if (Link == null) bypass = true;
            else SendStation("skip");
            return true;
        }
        var interact = UI.Binds.Of("interact");
        // Keep the old E keypad usable with the default controls.
        if (key != interact && !(key == Key.E && interact == Key.F && UI.Binds.Of("hotbar7") == Key.E)) return false;
        confirm = true;
        Sound?.Play("ui.click");
        return true;
    }
}
