// Pure simulation core — movement + terrain sampling.
//
// NO UnityEngine. This assembly is declared "noEngineReferences" in
// Sim.asmdef and is compiled headless by headless/Sim/Sim.csproj, because the
// conformance diff against the Go server has to run in CI with no Editor.
//
// Mirrors the retired TypeScript client's sim/types.ts field-for-field
// (git history; ROADMAP U18). Keeping it a
// transliteration rather than a rewrite is what makes a disagreement with Go
// traceable to one line in one file.
//
// EVERYTHING IS double. TypeScript numbers are f64 and the Go sim is float64;
// the conformance bar is 1e-10 m. A float here would blow it by orders of
// magnitude, and it would do so silently on the third decimal place of a
// position that still looks plausible.

using System;

namespace SpaceAdventure.Sim
{
    /// <summary>
    /// A 3-vector. Deliberately NOT UnityEngine.Vector3: that type is f32, and
    /// its Normalize and Slerp are not specified to the bit and have changed
    /// between engine versions.
    /// </summary>
    public readonly struct Vec3 : IEquatable<Vec3>
    {
        public readonly double X, Y, Z;

        public Vec3(double x, double y, double z) { X = x; Y = y; Z = z; }

        public static readonly Vec3 Zero = new Vec3(0, 0, 0);

        public static Vec3 operator +(Vec3 a, Vec3 b) => new Vec3(a.X + b.X, a.Y + b.Y, a.Z + b.Z);
        public static Vec3 operator -(Vec3 a, Vec3 b) => new Vec3(a.X - b.X, a.Y - b.Y, a.Z - b.Z);
        public static Vec3 operator -(Vec3 a) => new Vec3(-a.X, -a.Y, -a.Z);
        public static Vec3 operator *(Vec3 a, double s) => new Vec3(a.X * s, a.Y * s, a.Z * s);
        public static Vec3 operator *(double s, Vec3 a) => a * s;

        public static double Dot(Vec3 a, Vec3 b) => a.X * b.X + a.Y * b.Y + a.Z * b.Z;

        public static Vec3 Cross(Vec3 a, Vec3 b) => new Vec3(
            a.Y * b.Z - a.Z * b.Y,
            a.Z * b.X - a.X * b.Z,
            a.X * b.Y - a.Y * b.X);

        /// <summary>
        /// Sqrt(dot), NOT a hypot. Go's Vec.Len is math.Sqrt(a.Dot(a)) and C40
        /// is measured against Go, so this matches Go rather than TypeScript's
        /// Math.hypot. The two differ in the last ulp; C5 has held at 3.93e-13
        /// across that difference, well under the 1e-10 bar, but there is no
        /// reason to import the discrepancy when Go is the reference.
        /// </summary>
        public double Length => Math.Sqrt(Dot(this, this));

        /// <summary>
        /// Degenerate-length threshold. Matches terrain.Normalize in Go and
        /// vec.norm in TypeScript exactly. Not an arbitrary epsilon: a
        /// different cutoff here changes which near-zero vectors collapse, and
        /// that shows up as a divergent trajectory several hundred ticks later.
        /// </summary>
        public const double NormEps = 1e-12;

        /// <summary>
        /// Unit vector, or Zero for a degenerate input. Returning Zero rather
        /// than NaN matches the Go and TypeScript sims: a NaN here does not
        /// stop, it propagates into a position that then gets persisted.
        /// </summary>
        public Vec3 Normalized()
        {
            double len = Length;
            return len < NormEps ? Zero : this * (1.0 / len);
        }

        /// <summary>Component of this vector perpendicular to unit vector n.</summary>
        public Vec3 RejectFrom(Vec3 n) => this - n * Dot(this, n);

        public bool Equals(Vec3 o) => X == o.X && Y == o.Y && Z == o.Z;
        public override bool Equals(object o) => o is Vec3 v && Equals(v);
        public override int GetHashCode() => (X, Y, Z).GetHashCode();
        public override string ToString() => $"({X:R}, {Y:R}, {Z:R})";
    }

    /// <summary>action_mask bits (PROTOCOL.md constants).</summary>
    public static class Action
    {
        public const int Sprint = 0x0001;
        public const int Jump = 0x0002;
        /// <summary>Phase 28: aiming down sights (on foot: half walk speed, sprint ignored).</summary>
        public const int Aim = 0x0008;
        /// <summary>Crouch is a level; Roll is set in one input for each press (Moves.cs).</summary>
        public const int Crouch = 0x0040, Roll = 0x0080;
    }

    /// <summary>One `input` command (PROTOCOL 0x0003). Latest wins.</summary>
    public struct Input
    {
        /// <summary>Wish direction in the body tangent frame, each in [-1, 1].</summary>
        public double MoveX, MoveY;

        /// <summary>Absolute world-space unit direction the eyes point along.</summary>
        public Vec3 LookDir;

        public int ActionMask;

        /// <summary>
        /// The zone's static colliders for this tick (integrator steps 8-9).
        /// NOT part of the 25-byte wire payload: it is threaded through Input
        /// because it is state the step already has. Null or empty is a
        /// documented no-op, and that no-op is load-bearing — see Collide.
        /// </summary>
        public Collider[] Colliders;

        /// <summary>
        /// Sprint-speed multiplier (Phase 11 Athletics). Not on the wire,
        /// threaded like Colliders; the caller supplies the same number the
        /// server does. 0 (unset) reads as 1.0 — fresh players and every
        /// pre-Phase-11 caller are unchanged.
        /// </summary>
        public double SprintMult;

        /// <summary>
        /// Phase 30 encumbrance (Load.Free / Over / Pinned). Not on the wire:
        /// the server's `gear` event tells the owner, and both sims read it.
        /// </summary>
        public int Load;
    }

    /// <summary>Phase 30 load states (server sim.LoadFree / LoadOver / LoadPinned).</summary>
    public static class Load
    {
        public const int Free = 0;
        /// <summary>Over capacity: no sprint, speed × Rules.OverMult.</summary>
        public const int Over = 1;
        /// <summary>Over 1.5 × capacity: no movement, no jump.</summary>
        public const int Pinned = 2;
        /// <summary>Phase 31: downed. Crawl at Rules.CrawlSpeed; no sprint, jump or aim.</summary>
        public const int Downed = 3;
        /// <summary>Drags somebody (docs/MOVES.md): Rules.DragSpeed, no sprint, jump, aim or move.</summary>
        public const int Drag = 4;
    }

    /// <summary>Simulated body state.</summary>
    public struct State
    {
        /// <summary>World-space Cartesian; the planet centre is the origin.</summary>
        public Vec3 Pos;
        public Vec3 Vel;

        /// <summary>Body facing: unit vector, tangent to the surface.</summary>
        public Vec3 Facing;
        public bool Grounded;

        /// <summary>The move beside walking (Moves.cs), the ticks left of a slide or roll and before the next, and its direction.</summary>
        public byte Move, MoveTicks, MoveWait;
        public Vec3 MoveTo;

        /// <summary>How deep the feet are under water, 0 over it: what the last step found. Not carried.</summary>
        public double Water;

        /// <summary>In water that carries the body, or nearly.</summary>
        public readonly bool Swims => Water > Sim.Water.SwimDepth && Move != Sim.Move.Climb;
    }

    /// <summary>Decoded `terrain` message (PROTOCOL 0x000A). f64 internally.</summary>
    public sealed class Terrain
    {
        public int FaceGrid;
        public double RadiusMin;
        public double RadiusMax;

        /// <summary>radii[face*G*G + row*G + col], metres from the planet centre.</summary>
        public double[] Radii;
    }
}
