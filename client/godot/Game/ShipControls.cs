// What the pilot's keys and mouse ask of the ship (GDD "Input mapping"): the
// ship's own rows of the bindings table, and the axis each way of the mouse turns.

using System;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private const double KeyYaw = 1.2; // rad/s of the yaw keys
    private bool _enginesOff;          // the pilot's switch; they run again for whoever sits down next

    /// <summary>One tick of flying. `mouse`: radians per second, right and down positive.</summary>
    internal static FlightInput Stick(Func<Key, bool> held, Vector2 mouse)
    {
        double Of(string more, string less) => (held(Binds.Of(more)) ? 1 : 0) - (held(Binds.Of(less)) ? 1 : 0);
        var f = new FlightInput
        {
            Thrust = Of("ship_forward", "ship_back"), Lift = Of("ship_up", "ship_down"),
            Roll = Of("ship_roll_right", "ship_roll_left"), YawRate = KeyYaw * Of("ship_left", "ship_right"),
            Boost = held(Binds.Of("ship_boost")),
        };
        // A turn to the left is positive, a roll to the right, and the nose going down (GDD).
        void Turn((Binds.Turn Axis, bool Flip) way, double by)
        {
            if (way.Flip) by = -by;
            if (way.Axis == Binds.Turn.Yaw) f.YawRate -= by;
            else if (way.Axis == Binds.Turn.Pitch) f.PitchRate += by;
            else if (way.Axis == Binds.Turn.Roll) f.Roll += by / FlightRules.AngvelMaxRoll;
        }
        Turn(Binds.MouseX, mouse.X);
        Turn(Binds.MouseY, mouse.Y);
        return f;
    }

    /// <summary>The keys that are a press and no level: cruise drive and engines.</summary>
    private void ShipKeys()
    {
        _controlsView.Showing = Piloting ? "ship_" : "";
        if (!Piloting) { _enginesOff = false; return; }
        if (_input.Pressed(Binds.Of("ship_power")))
        {
            _enginesOff = !_enginesOff;
            _cruiseOn &= !_enginesOff;
            _sfx.PlayAt("shuttle.hatch", _camera.GlobalPosition, -10);
        }
        if (_input.Pressed(Binds.Of("ship_cruise")))
        {
            if (_enginesOff) TravelNotice($"Start the engines first ({Binds.Name(Binds.Of("ship_power"))})");
            else CruiseKey(_input.Held(Binds.Of("ship_back")) ? -1 : 0);
        }
    }

    /// <summary>The seat's hint for a pilot: what is not where it is on foot.</summary>
    private string PilotHint()
    {
        static string K(string id) => Binds.Name(Binds.Of(id));
        return Piloting ? $"  ·  {K("ship_up")} / {K("ship_down")}  up / down  ·  {K("ship_power")}  engines {(_enginesOff ? "on" : "off")}" : "";
    }

    private static void ShipControlChecks(Action<string, bool> check)
    {
        Binds.Reset();
        FlightInput Fly(Vector2 mouse, params Key[] down) => Stick(k => Array.IndexOf(down, k) >= 0, mouse);
        FlightInput f = Fly(default, Key.W, Key.A, Key.Q, Key.Space);
        check("ship: W thrusts, A yaws left, Q rolls left, Space lifts", f.Thrust == 1 && f.YawRate > 0 && f.Roll == -1 && f.Lift == 1 && f.PitchRate == 0 && !f.Boost);
        f = Fly(default, Key.S, Key.D, Key.E, Key.Shift, Key.Ctrl);
        check("ship: S, D, E and Shift are their opposites, Ctrl boosts", f.Thrust == -1 && f.YawRate < 0 && f.Roll == 1 && f.Lift == -1 && f.Boost);
        // What the ship does with it: how far its top leans to the right after a third of a second.
        var field = new TerrainField(Enumerable.Repeat(150.0, Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid).ToArray(), 150);
        double Leans(FlightInput input)
        {
            var s = new ShipSimState { Pos = new Vec3(0, 400, 0), Quat = Quat.Identity, Space = true };
            for (int i = 0; i < Rules.TickHz / 3; i++) Flight.Apply(ref s, input, field, Rules.DT);
            return FlightDeckRules.Read(s.Pos, default, Quat.Rotate(s.Quat, new Vec3(0, 0, 1)), Quat.Rotate(s.Quat, new Vec3(0, 1, 0)), double.NaN, null, 0).Bank;
        }
        check("ship: it leans left with Q and right with E", Leans(Fly(default, Key.Q)) < -.1 && Leans(Fly(default, Key.E)) > .1);
        check("ship: the stick goes the same way", ScoutRules.Controls(0, Fly(default, Key.Q).Roll, 0, 0, false).Right < 0 && ScoutRules.Controls(0, Fly(default, Key.E).Roll, 0, 0, false).Right > 0
            && ScoutRules.Controls(0, 0, Fly(default, Key.A).YawRate, 0, false).Right < 0);
        f = Fly(new(1, .5f));
        check("ship: mouse right turns right, mouse down puts the nose down", f.YawRate == -1 && f.PitchRate == .5 && f.Roll == 0);
        Binds.MouseX = (Binds.Turn.Roll, false);
        Binds.MouseY = (Binds.Turn.Pitch, true);
        f = Fly(new(1, .5f), Key.D);
        check("ship: it leans to the side the mouse goes", Leans(Fly(new(1, 0))) > .1 && Leans(Fly(new(-1, 0))) < -.1);
        check("ship: the mouse rolls instead, and pitch is turned round; the keys stay", f.Roll == .5 && f.YawRate == -KeyYaw && f.PitchRate == -.5);
        check("ship: a key for the ship may be one from on foot", Binds.Set("ship_power", Key.N) == null && Binds.Of("gunsmith") == Key.N && Binds.Of("ship_power") == Key.N);
        check("ship: two of its own swap", Binds.Set("ship_boost", Key.W) == null && Binds.Of("ship_forward") == Key.Ctrl);
        Binds.Reset();
        check("ship: a key that works everywhere swaps too", Binds.Set("ship_power", Key.M) == null && Binds.Of("map") == Key.I);
        check("ship: but not onto a key in use on foot", Binds.Set("ship_forward", Key.J) == "journal" && Binds.Of("ship_forward") == Key.W && Binds.Of("journal") == Key.J);
        Binds.Reset();
        check("ship: reset, the mouse too", Binds.MouseX == (Binds.Turn.Yaw, false) && Binds.MouseY == (Binds.Turn.Pitch, false) && Binds.Of("ship_power") == Key.I);
    }
}
