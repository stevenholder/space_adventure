// What a ground vehicle sounds like while somebody drives it: its motor's
// loops (art/tools/sfx.py "motors"), turned faster and slower by MotorVoice,
// and its tyres. Each vehicle has its own motor: an electric drive in every
// buggy, engines and one electric drive in the two-seaters.

using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game
{
    public sealed class VehicleSound
    {
        private sealed record Motor(MotorKind Kind, string Run, string Idle = null);

        // An engine's gears are the shares of the top speed where each one ends.
        private static readonly double[] Four = { 0.26, 0.48, 0.74, 1.05 }, Three = { 0.32, 0.64, 1.05 }, Six = { 0.16, 0.30, 0.46, 0.66, 0.88, 1.18 };
        private static readonly Motor Plain = new(new MotorKind(0.35, 1.75), "motor.buggy");
        private static readonly Dictionary<string, Motor> Motors = new()
        {
            ["vehicle.buggy.neutral"] = Plain,
            ["vehicle.buggy.rivet"] = new(new MotorKind(0.40, 1.70), "motor.rivet"),
            ["vehicle.buggy.lumen"] = new(new MotorKind(0.40, 1.60), "motor.lumen"),
            ["vehicle.buggy.switchback"] = new(new MotorKind(0.35, 1.80), "motor.switchback"),
            ["vehicle.rover"] = new(new MotorKind(0.48, 1.30, Four), "motor.v4_run", "motor.v4_idle"),
            ["vehicle.utility.neutral"] = new(new MotorKind(0.46, 1.25, Four), "motor.v6_run", "motor.v6_idle"),
            ["vehicle.utility.rivet"] = new(new MotorKind(0.48, 1.20, Three), "motor.v8_run", "motor.v8_idle"),
            ["vehicle.utility.lumen"] = new(new MotorKind(0.40, 1.80), "motor.lumen_heavy"),
            ["vehicle.truck.neutral"] = new(new MotorKind(0.36, 0.92, Six), "motor.v8_run", "motor.v8_idle"),
            ["vehicle.utility.switchback"] = new(new MotorKind(0.48, 1.28, Four), "motor.f4_run", "motor.f4_idle"),
        };
        /// <summary>Every def with a motor of its own (self-test).</summary>
        internal static IEnumerable<string> Defs => Motors.Keys;

        private readonly Motor _motor;
        private readonly MotorVoice _voice;
        private Node _run, _idle, _tyres;
        private bool _on, _ours;

        public VehicleSound(string def)
        {
            _motor = Motors.GetValueOrDefault(def ?? "", Plain);
            _voice = new MotorVoice(_motor.Kind);
        }

        /// <summary>Once a frame. It runs while there is a driver; `ours` is heard from the seat, not from a place.</summary>
        public void Step(Sfx sfx, Node3D hull, double speed, bool driven, bool ours, double dt)
        {
            _voice.Step(speed, dt);
            if (sfx == null) return;
            if (_on && (!driven || ours != _ours)) Stop();
            if (driven && !_on)
            {
                _on = true;
                _ours = ours;
                Vector3? at = ours ? null : new Vector3(0, 0.8f, 0);
                _run = sfx.Motor(_motor.Run, hull, at);
                _idle = _motor.Idle == null ? null : sfx.Motor(_motor.Idle, hull, at);
                _tyres = sfx.Motor("motor.tyres", hull, at);
            }
            if (!_on) return;
            Sfx.Turn(_run, _voice.Run, _voice.Pitch, dt);
            Sfx.Turn(_idle, _voice.Idle, _voice.IdlePitch, dt);
            Sfx.Turn(_tyres, _voice.Tyres, 0.7 + 0.5 * System.Math.Min(1, System.Math.Abs(speed) / MotorVoice.Top), dt);
        }

        private void Stop()
        {
            _on = false;
            foreach (Node p in new[] { _run, _idle, _tyres }) Sfx.Stop(p, 0.35f);
            _run = _idle = _tyres = null;
        }
    }
}
