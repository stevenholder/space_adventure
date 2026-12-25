// The moves of a body on foot beside walking: crouch, slide and roll
// (docs/MOVES.md). The same rules in the same order as
// server/internal/sim/moves.go; t20 compares the two.

using System;

namespace SpaceAdventure.Sim
{
    public static class Move
    {
        public const byte None = 0, Crouch = 1, Slide = 2, Roll = 3;

        public const double CrouchSpeed = 2.0, CrouchAimSpeed = 1.5;
        public const double SlideFrom = 6.0, SlideSpeed = 8.0, SlideEndSpeed = 3.0;
        public const double RollSpeed = 6.5;
        /// <summary>Less than this left after the colliders: something stopped the slide or roll.</summary>
        public const double Stopped = 1.5;
        public const byte SlideTicks = 18, RollTicks = 14, WaitTicks = 20;

        /// <summary>The eye over the feet.</summary>
        public static double Eye(byte move) => move == Crouch ? 1.1 : move == None ? 1.7 : 0.8;

        /// <summary>A slide or a roll: it moves the body.</summary>
        public static bool Dashing(byte move) => move == Slide || move == Roll;

        /// <summary>Stands the body up; after a slide or a roll the wait starts.</summary>
        public static void End(ref State s)
        {
            if (Dashing(s.Move)) s.MoveWait = WaitTicks;
            s.Move = None;
            s.MoveTicks = 0;
        }

        /// <summary>This tick's move. wish: the direction asked for, any length; sprint and jump: what aim and load left of them.</summary>
        internal static void Begin(ref State s, int mask, int load, Vec3 wish, Vec3 up, Mode mode, bool sprint, bool jump)
        {
            if (!Dashing(s.Move) && s.MoveWait > 0) s.MoveWait--;
            if (load != Load.Free && load != Load.Over) { End(ref s); return; }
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
    }
}
