// Phase 5 — stepShip, mirrored from server/internal/sim/flight.go
// line-for-line (GDD flight model + Phase 5 space regime and landing).
// C34 diffs the two at ≤ 1e-6 over ≥ 1000 ticks, so any change lands in
// both files or the gate goes red.
//
// No UnityEngine, project math types only (CONVENTIONS.md).

using System;

namespace SpaceAdventure.Sim
{
    /// <summary>GDD flight + Phase 5 rule tables.</summary>
    public static class FlightRules
    {
        public const double Accel = 12.0;
        public const double AccelBoost = 24.0;
        public const double Vmax = 40.0;
        public const double VmaxBoost = 80.0;
        public const double Damp = 0.5;
        public const double AngvelMax = 4.0;
        public const double AngvelMaxRoll = 2.0;
        public const double AngvelTau = 0.15;

        public const double SpaceHeight = 110.0; // above the datum

        /// <summary>How far from the planet's middle space begins: over the highest mountains of a world file.</summary>
        public static double SpaceLine(TerrainField t) => t.Fine != null ? t.Fine.High + 40 : t.Datum + SpaceHeight;

        public const double SpaceHyst = 10.0;
        public const double LandSpeedMax = 8.0;
        public const double BounceK = 0.3;
        public const double LandGrip = 3.0;
        public const double Assist = 1.5;   // 1/s: how fast running engines stop a drift nobody asked for
        public const double SinkLand = 5.0; // m/s: on touching down under power, below LandSpeedMax
        public const double SinkEase = 0.8; // 1/s: and how much more per metre over the ground
        public const double RightRate = 2.0; // 1/s: how fast a landed ship with its engine off comes upright
    }

    /// <summary>Pilot input for one tick (PROTOCOL mode 1).</summary>
    public struct FlightInput
    {
        public double Thrust, Lift, Roll, YawRate, PitchRate;
        /// <summary>The engines are switched off: nothing answers, and in atmosphere it falls.</summary>
        public bool Off;
        public bool Boost;
        /// <summary>The pilot wants the cruise drive on: a level, not a press.</summary>
        public bool Cruise;
        /// <summary>Piloting efficacy (Phase 11), 0 = 1.0 identity.</summary>
        public double EffMult;
    }

    /// <summary>The ship's mirrored state: wire triplet + carried ω/regime.</summary>
    public struct ShipSimState
    {
        public Vec3 Pos;
        public Vec3 Vel;
        public Quat Quat;
        public Vec3 Omega; // ship frame, about local +X/+Y/+Z
        public bool Grounded;
        public bool Space;
        /// <summary>Ticks the cruise drive has charged, not on the wire; and whether it runs. Never both.</summary>
        public int Charge;
        public bool Cruising;
    }

    public static class Flight
    {
        /// <summary>One fixed-dt ship tick — the exact step order of flight.go.</summary>
        public static void Apply(ref ShipSimState s, FlightInput inp, TerrainField t, double dt, Collider[] colliders = null,
                                 Collide.HullSphere[] hull = null, CruiseZone[] zones = null)
        {
            double thrust = SanitiseAxis(inp.Thrust), lift = SanitiseAxis(inp.Lift);
            double roll = SanitiseAxis(inp.Roll);
            double yawRate = ClampRate(inp.YawRate);
            double pitchRate = ClampRate(inp.PitchRate);
            if (inp.Off) thrust = lift = roll = yawRate = pitchRate = 0;
            if (s.Cruising) // slow to turn
            {
                yawRate = Math.Max(-CruiseRules.Turn, Math.Min(CruiseRules.Turn, yawRate));
                pitchRate = Math.Max(-CruiseRules.Turn, Math.Min(CruiseRules.Turn, pitchRate));
            }

            Vec3 pos = s.Pos, vel = s.Vel;
            Quat q = s.Quat;
            Vec3 up = pos.Normalized();
            t = t.At(pos).ForWheels(); // a deck's floor, or the planet with the water that carries it

            // 1. Rotation — first-order toward the target, ship frame.
            var wt = new Vec3(pitchRate, yawRate, roll * FlightRules.AngvelMaxRoll);
            double k = Math.Exp(-dt / FlightRules.AngvelTau);
            var w = new Vec3(
                wt.X + (s.Omega.X - wt.X) * k,
                wt.Y + (s.Omega.Y - wt.Y) * k,
                wt.Z + (s.Omega.Z - wt.Z) * k);
            double ang = w.Length * dt;
            if (ang > 1e-12)
                q = QuatNormalize(QuatMul(q, QuatAxisAngle(w * (1 / w.Length), ang)));

            // Over a deck always, on a planet once it is down and nobody turns it.
            if (thrust == 0 && lift == 0 && (t.Deck != null || (s.Grounded && wt.X == 0 && wt.Y == 0 && wt.Z == 0))) q = Righted(q, up, 1 - Math.Exp(-FlightRules.RightRate * dt));

            Vec3 fwd = Quat.Rotate(q, new Vec3(0, 0, 1)), top = Quat.Rotate(q, new Vec3(0, 1, 0));

            // 1a. The cruise drive: whether it charges, runs or is off.
            double room = CruiseZone.Room(zones, pos, fwd);
            if (!inp.Cruise || inp.Off || !s.Space || thrust < 0 || room <= 0) { s.Charge = 0; s.Cruising = false; }
            else if (!s.Cruising && ++s.Charge >= CruiseRules.Charge) { s.Charge = 0; s.Cruising = true; }

            // 2. Translation — thrust along ship forward, lift along its top; running engines stop any other drift (flight.go).
            double em = inp.EffMult <= 0 ? 1 : inp.EffMult;
            double accel = FlightRules.Accel * em, cap = FlightRules.Vmax;
            if (inp.Boost) { accel = FlightRules.AccelBoost * em; cap = FlightRules.VmaxBoost; }
            double factor = thrust < 0 ? 0.5 * thrust : thrust;
            // Out of cruise it slows down over some ticks, not in one.
            double before = vel.Length;
            bool fast = s.Cruising || before > CruiseRules.Fast;
            if (before > CruiseRules.Fast) cap = Math.Max(cap, before * Math.Exp(-dt / CruiseRules.Drop));
            if (s.Cruising)
            {
                double v = Math.Max(0, Vec3.Dot(vel, fwd));
                double allowed = Math.Min(CruiseRules.Vmax, FlightRules.VmaxBoost + room / CruiseRules.Ease);
                if (v > allowed) v = Math.Max(allowed, v * Math.Exp(-dt / CruiseRules.Drop)); // no faster than out of cruise: the edge appears as the nose turns
                else v += (allowed - v) * (1 - Math.Exp(-dt / CruiseRules.Up));
                vel = fwd * v;
            }
            else
            {
                vel = vel + fwd * (accel * factor * dt) + top * (accel * lift * dt);
                if (!inp.Off)
                {
                    double stop = 1 - Math.Exp(-FlightRules.Assist * dt);
                    Vec3 ahead = fwd * Vec3.Dot(vel, fwd), rise = top * Vec3.Dot(vel, top);
                    vel -= (vel - ahead - rise) * stop;
                    if (lift == 0) vel -= rise * stop;
                    if (thrust == 0 && !s.Space) vel -= ahead * stop;
                }
                else if (!s.Space) vel *= Math.Exp(-FlightRules.Damp * dt);
                double l = vel.Length;
                if (l > cap) vel *= cap / l;
            }

            // 3. Gravity — airborne, in atmosphere, engines off. With them on and no thrust it sinks no faster than it can still land from there.
            if (!s.Grounded && !s.Space)
            {
                if (inp.Off) vel -= up * (Rules.Gravity * dt);
                else if (thrust == 0)
                {
                    double most = FlightRules.SinkLand + FlightRules.SinkEase * Math.Max(0, pos.Length - t.SampleRadius(up)), vr = Vec3.Dot(vel, up);
                    if (vr < -most) vel -= up * (vr + most);
                }
            }

            // Grounded grip (GDD "Landing").
            if (s.Grounded) vel = Gripped(vel, up, dt);

            // 4. Integrate + origin-point contact with the landing rules.
            Vec3 from = pos;
            pos += vel * dt;
            double floor = 0;
            bool onFloor = false, lain = false;
            // 4a: the hull out of anything solid, but not at cruise speed (flight.go 4a).
            if (colliders != null && !fast)
            {
                Vec3 was = pos;
                Collide.ResolveHull(ref pos, ref vel, q, hull, colliders);
                Vec3 push = pos - was;
                double pushed = push.Length;
                // 4b: its hull lies on something. It comes upright and slides to a stop, until it stands on it (flight.go).
                if (thrust == 0 && lift == 0 && pushed > 0 && Vec3.Dot(push, up) >= pushed * Math.Cos(TerrainField.MaxSlope))
                {
                    lain = true;
                    if (wt.X == 0 && wt.Y == 0 && wt.Z == 0) q = Righted(q, up, 1 - Math.Exp(-FlightRules.RightRate * dt));
                    vel = Gripped(vel, up, dt);
                    if ((vel - up * Vec3.Dot(vel, up)).Length < 1e-9) pos = from + up * Vec3.Dot(pos - from, up); // stopped: a push out of what leans is no step aside
                }
                onFloor = Wheels.ShipFloor(from, pos, colliders, out floor);
            }
            Vec3 dir = pos.Normalized();
            double r = t.SampleRadius(dir);
            if (onFloor && floor > r) r = floor; // the top of a box carries it as the ground does
            if (pos.Length < r)
            {
                pos = dir * r;
                double vr = Vec3.Dot(vel, dir);
                if (vr < 0)
                {
                    if (-vr <= FlightRules.LandSpeedMax)
                    {
                        vel -= dir * vr;
                        s.Grounded = r == floor || t.WaterDepth(dir) <= Water.WheelDraught; // on deeper water it floats and has not landed; a pad over it is a floor
                    }
                    else
                    {
                        vel -= dir * (vr * (1 + FlightRules.BounceK));
                        s.Grounded = false;
                    }
                }
            }
            if (pos.Length > r + Rules.GroundSnap) s.Grounded = false;
            else if (lain && onFloor && Vec3.Dot(Quat.Rotate(q, new Vec3(0, 1, 0)), up) > 0.9999) s.Grounded = true; // upright, and its hull holds the middle this little over the floor

            // Space regime, hysteresis on the radius.
            if (t.Deck != null) s.Space = false; // over a deck it flies as over a planet, and lands
            else if (pos.Length >= FlightRules.SpaceLine(t) + FlightRules.SpaceHyst / 2) s.Space = true;
            else if (pos.Length <= FlightRules.SpaceLine(t) - FlightRules.SpaceHyst / 2) s.Space = false;

            s.Pos = pos;
            s.Vel = vel;
            s.Quat = q;
            s.Omega = w;
        }

        /// <summary>A tick of land_grip: what goes along the ground decays (flight.go gripped).</summary>
        private static Vec3 Gripped(Vec3 vel, Vec3 up, double dt)
        {
            double vr = Vec3.Dot(vel, up);
            Vec3 vt = vel - up * vr;
            vt *= Math.Exp(-FlightRules.LandGrip * dt);
            if (vt.Length < DriveRules.HoldSpeed) vt = Vec3.Zero;
            return vt + up * vr;
        }

        /// <summary>Turns q the part k of the way to standing upright (flight.go righted).</summary>
        private static Quat Righted(Quat q, Vec3 up, double k)
        {
            Vec3 top = Quat.Rotate(q, new Vec3(0, 1, 0));
            Vec3 axis = Vec3.Cross(top, up);
            double sin = axis.Length;
            if (sin < 1e-9)
            {
                if (Vec3.Dot(top, up) > 0) return q;
                return QuatNormalize(QuatMul(QuatAxisAngle(Quat.Rotate(q, new Vec3(0, 0, 1)), Math.PI * k), q)); // on its back: roll over
            }
            return QuatNormalize(QuatMul(QuatAxisAngle(axis * (1 / sin), Math.Atan2(sin, Vec3.Dot(top, up)) * k), q));
        }

        private static double ClampRate(double x)
        {
            if (double.IsNaN(x) || double.IsInfinity(x)) return 0;
            if (x > FlightRules.AngvelMax) return FlightRules.AngvelMax;
            if (x < -FlightRules.AngvelMax) return -FlightRules.AngvelMax;
            return x;
        }

        private static double SanitiseAxis(double x)
        {
            if (double.IsNaN(x) || double.IsInfinity(x)) return 0;
            if (x < -1) return -1;
            if (x > 1) return 1;
            return x;
        }

        // The same maths as flight.go's private copies, char-for-char.
        private static Quat QuatAxisAngle(Vec3 axis, double ang)
        {
            double half = ang / 2, s = Math.Sin(half);
            return new Quat(axis.X * s, axis.Y * s, axis.Z * s, Math.Cos(half));
        }

        private static Quat QuatMul(Quat a, Quat b) => new Quat(
            a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y,
            a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
            a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W,
            a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z);

        private static Quat QuatNormalize(Quat q)
        {
            double n = Math.Sqrt(q.X * q.X + q.Y * q.Y + q.Z * q.Z + q.W * q.W);
            if (n == 0) return Quat.Identity;
            return new Quat(q.X / n, q.Y / n, q.Z / n, q.W / n);
        }
    }
}
