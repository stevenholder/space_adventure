// Phase 28 gunplay, the client's half: the predicted cone of fire the hip
// crosshair draws (a mirror of server/internal/sim/gunplay.go, which owns the
// real one) and the view recoil (the client's own rule: it turns the view,
// and the view is what `fire` sends). Docs: GDD "Weapons" -> "Cone of fire",
// ROADMAP Phase 28 "Recoil (client)".
//
// No engine: SimDump --selftest checks both.

using System;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    /// <summary>
    /// The local shooter's bloom, in degrees above spread_base. Same rule as
    /// the server's Bloom, in continuous time: the server rounds the grace to
    /// whole 20 Hz ticks, and so does this, so the drawn cone opens and closes
    /// when the real one does.
    /// </summary>
    public sealed class ConeOfFire
    {
        public const double Grace = 1.25;        // fire_intervals the bloom holds after a shot
        public const double MovingSpeed = 1.0;   // m/s horizontal: moving
        public const double StanceMoving = 1.5, StanceAirborne = 2.0, StanceCrouched = 0.8;
        private const double TickHz = 20;

        private double _bloom;
        private double _last = double.NegativeInfinity;

        public double Bloom => _bloom;

        /// <summary>A weapon switch: the server resets its bloom too.</summary>
        public void Reset() { _bloom = 0; _last = double.NegativeInfinity; }

        /// <summary>aiming × spread_ads (else × spread_hip, Phase 32), then airborne × 2, or else moving × 1.5, or else crouched × 0.8.</summary>
        public static double Stance(WeaponDef w, bool aiming, bool moving, bool airborne, bool crouched = false)
        {
            double m = 1;
            if (aiming) m *= w.SpreadAds > 0 ? w.SpreadAds : 0.25;
            else if (w.SpreadHip > 0) m *= w.SpreadHip; // Phase 32: a laser tightens, a scope widens the hip cone
            if (airborne) m *= StanceAirborne;
            else if (moving) m *= StanceMoving;
            else if (crouched) m *= StanceCrouched;
            return m;
        }

        /// <summary>The bloom decayed to `now`: spread_decay deg/s, only past the grace.</summary>
        public double BloomAt(WeaponDef w, double now)
        {
            if (_bloom <= 0 || double.IsNegativeInfinity(_last)) return _bloom;
            double grace = Math.Ceiling(Grace * w.FireInterval * TickHz - 1e-9) / TickHz;
            double over = now - _last - grace;
            return over > 0 ? Math.Max(0, _bloom - w.SpreadDecay * over) : _bloom;
        }

        /// <summary>The cone half-angle (deg) a shot fired at `now` would be drawn from.</summary>
        public double Next(WeaponDef w, double now, double stance) =>
            Math.Clamp(w.SpreadBase + BloomAt(w, now), w.SpreadBase, Math.Max(w.SpreadBase, w.SpreadMax)) * stance;

        /// <summary>One local shot: returns its cone, then blooms by spread_per_shot (capped at max − base).</summary>
        public double Shot(WeaponDef w, double now, double stance)
        {
            double cone = Next(w, now, stance);
            _bloom = Math.Min(BloomAt(w, now) + w.SpreadPerShot, Math.Max(0, w.SpreadMax - w.SpreadBase));
            _last = now;
            return cone;
        }

        /// <summary>Pixels from screen centre to the cone's edge: tan(cone)·H / (2·tan(fov/2)), fov vertical.</summary>
        public static double GapPixels(double coneDeg, double fovDeg, double screenH) =>
            Math.Tan(coneDeg * Math.PI / 180) * screenH / (2 * Math.Tan(fovDeg * Math.PI / 360));
    }

    /// <summary>
    /// View recoil, in degrees (pitch + = up, yaw + = right). Each Kick turns
    /// the view over ApplySeconds on a smoothstep, so no frame steps more
    /// than its share of the impulse. What the kicks turned is OWED; the
    /// player pulling against it (down, or against the side drift) pays it
    /// off; SettleDelay after the last shot (or the trigger's release, if the
    /// trigger was held longer -- Hold) the rest settles back at
    /// recoil_recover deg/s. So recovery returns the view to where the burst
    /// began at most, never below it.
    /// </summary>
    public sealed class ViewRecoil
    {
        public const double ApplySeconds = 0.06;
        /// <summary>The last fraction of a degree settles slower, so recovery lands instead of stopping dead.</summary>
        private const double SoftLanding = 0.25, SoftFloor = 0.2;

        private struct Impulse { public double Up, Side, Start, Done; }
        private readonly List<Impulse> _live = new List<Impulse>();
        private double _last = double.NegativeInfinity, _settle = 0.12, _recover;

        /// <summary>What the kicks have turned and the player has not pulled back.</summary>
        public double OwedPitch { get; private set; }
        public double OwedYaw { get; private set; }

        /// <summary>
        /// The settle wait after the last shot or the trigger's release:
        /// 1.5 × fire_interval, within 0.12..0.25 s. A held trigger keeps the
        /// burst open whatever the cadence (Hold), so this only has to read
        /// "stopped shooting" -- capped, or a DMR's 0.45 s cadence held the view
        /// up for 0.7 s after the last shot and a 6° climb never came back in a second.
        /// </summary>
        public static double SettleDelay(double fireInterval) => Math.Clamp(1.5 * fireInterval, 0.12, 0.25);

        /// <summary>
        /// The trigger is still held this frame: an open burst stays open (no
        /// recovery between shots however slowly the frame rate or the 20 Hz
        /// input lets them out). A trigger held with no burst open does nothing.
        /// </summary>
        public void Hold(double now) { if (!BurstOver(now)) _last = Math.Max(_last, now); }

        /// <summary>No shot within the settle delay: the next one opens a new burst.</summary>
        public bool BurstOver(double now) => now - _last >= _settle;

        /// <summary>
        /// One shot's kick: recoil_v (× recoil_first on a burst's first
        /// shot), side = recoil_h × (0.6·bias + 0.4·u) where bias (±0.5..1,
        /// re-rolled per burst) drifts the burst one way and u ∈ [−1, 1] is
        /// this shot's own; × recoil_ads aimed.
        /// </summary>
        public static (double up, double side) ShotKick(WeaponDef w, bool first, bool aiming, double bias, double u)
        {
            double ads = aiming ? w.RecoilAds : 1;
            double up = w.RecoilV * (first ? w.RecoilFirst : 1) * ads;
            double side = w.RecoilH * Math.Clamp(0.6 * bias + 0.4 * u, -1, 1) * ads;
            return (up, side);
        }

        public void Kick(double now, double up, double side, double settleDelay, double recoverDegPerSec)
        {
            _live.Add(new Impulse { Up = up, Side = side, Start = now });
            _last = now;
            _settle = settleDelay;
            _recover = recoverDegPerSec;
        }

        /// <summary>
        /// The player's own look this frame (deg). Against what is owed it
        /// pays it off, never past zero; with it, it changes nothing.
        /// </summary>
        public void Player(double dPitch, double dYaw)
        {
            if (OwedPitch > 0 && dPitch < 0) OwedPitch = Math.Max(0, OwedPitch + dPitch);
            if (OwedYaw > 0 && dYaw < 0) OwedYaw = Math.Max(0, OwedYaw + dYaw);
            else if (OwedYaw < 0 && dYaw > 0) OwedYaw = Math.Min(0, OwedYaw + dYaw);
        }

        /// <summary>The pitch clamp ate `lost` degrees of an upward kick: it was never turned, so it is not owed.</summary>
        public void Clamped(double lost) { if (lost > 0) OwedPitch = Math.Max(0, OwedPitch - lost); }

        /// <summary>This frame's turn (deg) to add to the view: the live kicks' progress, then any recovery.</summary>
        public (double pitch, double yaw) Step(double now, double dt)
        {
            double p = 0, y = 0;
            for (int i = _live.Count - 1; i >= 0; i--)
            {
                Impulse k = _live[i];
                double x = Math.Clamp((now - k.Start) / ApplySeconds, 0, 1);
                double s = x * x * (3 - 2 * x);
                double d = s - k.Done;
                p += k.Up * d; y += k.Side * d;
                k.Done = s;
                if (x >= 1) _live.RemoveAt(i); else _live[i] = k;
            }
            OwedPitch += p; OwedYaw += y;
            if (_live.Count == 0 && BurstOver(now) && dt > 0 && _recover > 0)
            {
                double owed = Math.Sqrt(OwedPitch * OwedPitch + OwedYaw * OwedYaw);
                if (owed > 1e-9)
                {
                    double rate = _recover * Math.Clamp(owed / SoftLanding, SoftFloor, 1);
                    double back = Math.Min(owed, rate * dt) / owed;
                    double bp = OwedPitch * back, by = OwedYaw * back;
                    OwedPitch -= bp; OwedYaw -= by;
                    p -= bp; y -= by;
                    if (Math.Abs(OwedPitch) < 1e-6 && Math.Abs(OwedYaw) < 1e-6) { OwedPitch = 0; OwedYaw = 0; }
                }
            }
            return (p, y);
        }

        /// <summary>Drop everything (death, a seat): nothing owed, nothing live.</summary>
        public void Clear() { _live.Clear(); OwedPitch = 0; OwedYaw = 0; }
    }
}
