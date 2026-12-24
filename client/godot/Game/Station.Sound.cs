using Godot;

namespace SpaceAdventure.Game;

// What the training station sounds like. The server's frames drive it, as
// they drive the picture: a sound here means the server agreed. Null Sound
// (reviews and captures) is a silent station.
public partial class Station
{
    public Sfx Sound;
    /// <summary>Moves the master volume a step (0 = just say it) and returns it, 0-1.</summary>
    public System.Func<int, float> Volume;

    private static readonly Vector3 MotorAt = new(8, 1.49f, 3.8f), BenchTop = new(20, 1.2f, 3.8f),
        GateAt = new(20, 1.6f, 18), HatchAt = new(43.6f, 2, 18), ShuttleAt = new(47.8f, 1.5f, 18);
    private Node air, idling, work, engine;
    private float strode;
    private bool landed;

    private void StartSound()
    {
        if (Sound == null || Check || Capture != null) { Sound = null; return; }
        Sound.Inside = true;
        air = Sound.Loop("amb.station", this, fadeIn: 2);
        idling = Sound.Loop("amb.shuttle", this, ShuttleAt, 2);
    }

    public override void _ExitTree()
    {
        if (Sound != null) Sound.Inside = false;
    }

    /// <summary>A step every 0.8 m of deck actually covered: none against a wall.</summary>
    private void Footsteps(Vector3 from)
    {
        if (Sound == null) return;
        strode += walker.Position.DistanceTo(from);
        if (strode < .8f) return;
        strode = 0;
        Sound.Play("step.deck");
    }

    /// <summary>A server frame, after its fields are read. `reset` replays saved state: nothing just happened.</summary>
    private void HearState(string previous, string oldBusy, int oldLoaded, int oldReserve, int oldHits, bool reset)
    {
        if (Sound == null) return;
        if (busy != oldBusy)
        {
            Sfx.Stop(work); // may have ended and freed itself already
            work = busy switch {
                "gather" => Sound.PlayAt("work.salvage", MotorAt, parent: this),
                "craft" => Sound.Loop("work.fabricate", this, BenchTop, .2f),
                _ => null
            };
            if (busy == "reload" && recipe != null)
                Sound.Reload(trainee.Defs.Item(recipe.Output.Item)?.Weapon?.ReloadTime ?? 2);
        }
        if (reset || previous == null) return;

        // The shot that qualifies arrives with the step already changed, and
        // qualifying on a reload empties the magazine without a shot.
        if (previous == "range" && oldLoaded > loaded && oldBusy != "reload") Sound.OwnShot("weapon.sidearm");
        for (int lane = 0; lane < 3; lane++)
            if ((hits & ~oldHits & 1 << lane) != 0)
                Sound.PlayAt("target.hit", new(28.25f + 3.75f*lane, 2, -14.7f), parent: this);
        if (oldBusy == "" && reserve > oldReserve && previous == "range") Sound.Play("gun.ammo");

        if (step == previous) return;
        if (step == "range") Sound.Play("gun.rack");
        if (step == "qualified") Sound.Play("ui.complete");
        else if (step is "equip" or "range" || step == "bench" && previous == "salvage") Sound.Play("ui.objective");
        else if (step == "bench") Sound.Play("ui.error"); // walked off, the bench stopped
    }

    private void HearDescent()
    {
        if (Sound == null) return;
        Sfx.Stop(air, .8f);
        Sfx.Stop(idling, .8f);
        Sfx.Stop(work);
        Sound.Inside = false;
        Sound.Play("shuttle.launch");
        engine = Sound.Loop("shuttle.engine", this, fadeIn: 1.8f);
    }

    /// <summary>The drive works hardest in the thick air half way down, then throttles back for the pad.</summary>
    private void HearFlight(float t)
    {
        if (engine is AudioStreamPlayer drive)
            drive.PitchScale = .86f + .22f*Mathf.Sin(Mathf.Pi*t) - .10f*t;
        if (shown < 100 || landed) return;
        landed = true;
        Sfx.Stop(engine, .3f);
        engine = null; // it frees itself when the fade ends, before the scene does
        Sound?.Play("shuttle.land"); // on the game's own node: it outlives this scene
    }
}
