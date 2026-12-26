// The only place Sim math meets Godot math.
//
// The Sim is right-handed, Y-up, local +Z forward (Step.OrientationQuat).
// So is Godot. The conversion is the identity, and every rotation, position
// and axis crosses this boundary unchanged — the Unity client negated Z here
// and then had to rebuild every rotation from two converted axes; none of
// that survives.
//
// The one flip that remains is not a handedness flip: glTF models face −Z
// (art/README.md, and glTF's own convention), the Sim faces +Z. So a loaded
// model is parented under one node carrying ModelFlip, in AssetRegistry and
// nowhere else. Box models in Models.cs are authored +Z-forward and need none.
//
// Where things are drawn is another matter. Godot counts in 32 bits: 300 km
// from its zero that is steps of 3 cm, and a cockpit shakes. So the picture has
// an Origin of its own that follows us in open space (docs/SERVER-MESH.md
// "Cruise and the borders"). Two kinds of Vector3 come of it:
//   - drawn: what GlobalPosition says. Draw and Where convert.
//   - a place's own: inside the scenery node (terrain, buildings, station), on
//     the map, and every direction. ToGodot and ToSim convert.
// Near the middle of a planet that is the origin, and in its own place the two are the same.

using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public static class Frame
    {
        public static Vector3 ToGodot(Vec3 v) => new Vector3((float)v.X, (float)v.Y, (float)v.Z);

        public static Vec3 ToSim(Vector3 v) => new Vec3(v.X, v.Y, v.Z);

        /// <summary>The point of the place that is drawn at zero. Boot.MoveOrigin alone sets it, with all that is drawn.</summary>
        public static Vec3 Origin;

        /// <summary>The servers' time in this frame, Unix seconds (SkyClock).</summary>
        public static double Time;

        // The picture has the axes of the planet that is drawn, always: its
        // ground, its houses and its shaders never see it turn. In its own place
        // those are the place's axes. In open space they are not, and there
        // every position, direction and attitude goes through these.

        /// <summary>From the place's axes to the picture's. Boot.TurnFrame alone sets these two.</summary>
        public static Quat Turn = Quat.Identity;

        /// <summary>The middle of the planet that is drawn, as the place counts.</summary>
        public static Vec3 Home;

        /// <summary>Where a point of the place is drawn.</summary>
        public static Vector3 Draw(Vec3 pos) => ToGodot(Quat.Rotate(Turn, pos - Origin));

        /// <summary>The point of the place that is drawn here.</summary>
        public static Vec3 Where(Vector3 drawn) => Quat.Rotate(Turn.Back, ToSim(drawn)) + Origin;

        /// <summary>A direction of the place, or a velocity, as it is drawn.</summary>
        public static Vector3 Way(Vec3 v) => ToGodot(Quat.Rotate(Turn, v));

        /// <summary>A drawn direction as the place says it.</summary>
        public static Vec3 Sense(Vector3 drawn) => Quat.Rotate(Turn.Back, ToSim(drawn));

        /// <summary>An attitude in the place as it is drawn.</summary>
        public static Basis Lies(Quat q) => BasisOf(Turn * q);

        /// <summary>A drawn attitude as the place says it.</summary>
        public static Quat Attitude(Basis drawn)
        {
            Quaternion q = drawn.GetRotationQuaternion();
            return Turn.Back * new Quat(q.X, q.Y, q.Z, q.W);
        }

        /// <summary>A point of the place as the drawn planet counts: from its middle, along its axes. In its own place the same.</summary>
        public static Vec3 Native(Vec3 pos) => Quat.Rotate(Turn, pos - Home);

        /// <summary>Which way is up at a drawn point: away from the middle of the place.</summary>
        public static Vector3 Up(Vector3 drawn) => Way(Where(drawn).Normalized());

        /// <summary>A drawn node in the place's own coordinates, for the map and what is told apart by its site.</summary>
        public static Vector3 Site(Node3D node) => ToGodot(Where(node.GlobalPosition));

        /// <summary>The middles of the planets, as the place counts: its own at zero, and from open space all of them.</summary>
        public static Vec3[] Middles = { Vec3.Zero };

        /// <summary>So far from a planet's middle the origin stays there: it, its stations and their shaders never see it move.</summary>
        public const double Still = 8000;

        /// <summary>How far we get from the origin before it follows: steps of a quarter millimetre.</summary>
        public const double Follow = 2000;

        /// <summary>The origin for someone at eye. Whole metres, so that moving it rounds nothing.</summary>
        public static Vec3 OriginFor(Vec3 eye)
        {
            foreach (Vec3 m in Middles)
                if ((eye - m).Length < ((Origin - m).Length > 0 ? Still - 500 : Still)) return m;
            return (eye - Origin).Length < Follow ? Origin
                : new Vec3(System.Math.Round(eye.X), System.Math.Round(eye.Y), System.Math.Round(eye.Z));
        }

        /// <summary>A Sim quaternion (x, y, z, w) as a Godot basis, verbatim.</summary>
        public static Basis BasisOf(Quat q) =>
            new Basis(new Quaternion((float)q.X, (float)q.Y, (float)q.Z, (float)q.W));

        /// <summary>
        /// The render frame of a body standing at `pos` facing `facing`:
        /// right = up × facing, up = normalize(pos), forward = facing. The
        /// same frame Step.OrientationQuat builds, so a player and an NPC are
        /// oriented by one rule. Never Basis.LookingAt for an entity — that
        /// yields −Z-forward and fights the model flip.
        /// </summary>
        public static Basis OrientationBasis(Vec3 pos, Vec3 facing)
        {
            Vec3 up = pos.Normalized();
            return BasisOf(Quat.FromBasis(Vec3.Cross(up, facing), up, facing));
        }

        /// <summary>180° about Y: a −Z-forward glTF model into the +Z-forward Sim frame.</summary>
        public static readonly Basis ModelFlip = new Basis(Vector3.Up, Mathf.Pi);
    }
}
