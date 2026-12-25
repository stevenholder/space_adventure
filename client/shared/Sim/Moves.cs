// The moves of a body on foot beside walking: crouch, slide, roll and climb
// (docs/MOVES.md). The same rules in the same order as
// server/internal/sim/moves.go; t20 compares the two.

using System;

namespace SpaceAdventure.Sim
{
    public static class Move
    {
        public const byte None = 0, Crouch = 1, Slide = 2, Roll = 3, Climb = 4;

        public const double CrouchSpeed = 2.0, CrouchAimSpeed = 1.5;
        public const double SlideFrom = 6.0, SlideSpeed = 8.0, SlideEndSpeed = 3.0;
        public const double RollSpeed = 6.5;
        /// <summary>Less than this left after the colliders: something stopped the slide or roll.</summary>
        public const double Stopped = 1.5;
        public const byte SlideTicks = 18, RollTicks = 14, WaitTicks = 20, ClimbTicks = 14;
        /// <summary>The last of a climb's ticks go forward, those before them up.</summary>
        public const byte ClimbOver = 6;
        public const double ClimbMin = 0.5, ClimbMax = 1.3, ClimbReach = 0.6;

        /// <summary>The eye over the feet.</summary>
        public static double Eye(byte move) => move == Crouch ? 1.1 : Dashing(move) ? 0.8 : 1.7;

        /// <summary>A slide or a roll: it moves the body.</summary>
        public static bool Dashing(byte move) => move == Slide || move == Roll;

        /// <summary>No shot and no swing: a roll or a climb has the hands.</summary>
        public static bool HandsBusy(byte move) => move == Roll || move == Climb;

        /// <summary>Stands the body up; after a slide or a roll the wait starts.</summary>
        public static void End(ref State s)
        {
            if (Dashing(s.Move)) s.MoveWait = WaitTicks;
            s.Move = None;
            s.MoveTicks = 0;
        }

        /// <summary>This tick's move. wish: the direction asked for, any length; sprint and jump: what aim and load left of them.</summary>
        internal static void Begin(ref State s, int mask, int load, Vec3 wish, Vec3 up, Mode mode, bool sprint, bool jump, Collider[] cs)
        {
            if (!Dashing(s.Move) && s.MoveWait > 0) s.MoveWait--;
            if (load != Load.Free && load != Load.Over) { End(ref s); return; }
            if (s.Move == Climb)
            {
                if (s.MoveTicks > 0) return;
                End(ref s);
            }
            if (Dashing(s.Move))
            {
                if (s.MoveTicks > 0 && mode == Mode.Ground && !(s.Move == Slide && jump)) return;
                End(ref s);
            }
            bool crouch = (mask & Action.Crouch) != 0;
            if (mode == Mode.Ground && s.MoveWait == 0 && load == Load.Free)
            {
                if ((mask & Action.Roll) != 0)
                {
                    s.Move = Roll;
                    s.MoveTicks = RollTicks;
                    s.MoveTo = wish.Length > Rules.EpsDegen ? wish.Normalized() : s.Facing;
                    return;
                }
                Vec3 over = Step.Tangential(s.Vel, up);
                if (crouch && sprint && !jump && over.Length >= SlideFrom)
                {
                    s.Move = Slide;
                    s.MoveTicks = SlideTicks;
                    s.MoveTo = over.Normalized();
                    return;
                }
            }
            if (mode == Mode.Ground && jump && TryClimb(ref s, up, cs)) return;
            if (!crouch || (mode == Mode.Ground && jump)) s.Move = None;
            else if (mode != Mode.Air) s.Move = Crouch;   // in the air it keeps what it was
        }

        /// <summary>The velocity of a running slide or roll, one tick of it used.</summary>
        internal static void Dash(ref State s, Vec3 up)
        {
            s.MoveTo = Step.Tangential(s.MoveTo, up).Normalized();
            double speed = RollSpeed;
            if (s.Move == Slide)
            {
                double k = (double)(SlideTicks - s.MoveTicks) / (SlideTicks - 1);
                speed = SlideSpeed + (SlideEndSpeed - SlideSpeed) * k;
            }
            s.MoveTicks--;
            s.Vel = s.MoveTo * speed;
        }

        /// <summary>
        /// Begins a climb when a ledge is in front of a body on the ground: the
        /// highest box or tread top over the point ClimbReach ahead, between
        /// ClimbMin and ClimbMax over the feet and no steeper than the walk
        /// limit, with room for the chest sphere on the way up, across and there.
        /// </summary>
        private static bool TryClimb(ref State s, Vec3 up, Collider[] cs)
        {
            if (cs == null) return false;
            Vec3 at = s.Pos + s.Facing * ClimbReach;
            double high = 0;
            foreach (var c in cs)
            {
                if (!Collide.TopFace(c, at, up, out Vec3 n, out Vec3 top) || Vec3.Dot(n, up) < Math.Cos(TerrainField.MaxSlope)) continue;
                double h = Vec3.Dot(top - at, n) / Vec3.Dot(n, up);
                if (h >= ClimbMin && h <= ClimbMax && h > high && Collide.OverTop(c, at + up * h)) high = h;
            }
            if (high == 0) return false;
            Vec3 to = at + up * high;
            for (double h = 0; ; h += Collide.BodyRadius)
            {
                h = Math.Min(h, high);
                if (!Collide.RoomFor(s.Pos + up * h, up, cs)) return false;
                if (h == high) break;
            }
            if (!Collide.RoomFor((s.Pos + up * high + to) * 0.5, up, cs) || !Collide.RoomFor(to, up, cs)) return false;
            (s.Move, s.MoveTicks, s.MoveTo, s.Vel) = (Climb, ClimbTicks, to, Vec3.Zero);
            return true;
        }

        /// <summary>One tick of a running climb: up first, then forward; at its end the body stands on the ledge.</summary>
        internal static void Rise(ref State s, Vec3 up)
        {
            Vec3 left = s.MoveTo - s.Pos;
            if (s.MoveTicks > ClimbOver) s.Pos = s.Pos + up * (Vec3.Dot(left, up) / (s.MoveTicks - ClimbOver));
            else s.Pos = s.Pos + left * (1.0 / s.MoveTicks);
            (s.Vel, s.Grounded) = (Vec3.Zero, true);
            if (--s.MoveTicks == 0) End(ref s);
        }
    }
}
