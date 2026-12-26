// What one place says of a thing, turned into what the next place says of it
// (docs/SOLAR-SYSTEM.md "A border that turns"; the server's sim/crossing.go).
// The host that hands us over worked it out: `transfer` brings it.

using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public readonly struct Crossing
    {
        public readonly Quat Turn;
        public readonly Vec3 Offset, Spin, Middle; // rad/s, and the planet's middle in the new place

        public Crossing(Quat turn, Vec3 offset, Vec3 spin, Vec3 middle) { Turn = turn; Offset = offset; Spin = spin; Middle = middle; }

        public Vec3 Pos(Vec3 p) => Quat.Rotate(Turn, p) + Offset;

        /// <summary>The velocity v of what is at pos of the new place.</summary>
        public Vec3 Vel(Vec3 v, Vec3 pos) => Quat.Rotate(Turn, v) + Vec3.Cross(Spin, pos - Middle);
    }
}
