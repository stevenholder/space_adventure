// One row of server/data/vehicles.json, as `defs` carries it
// (docs/VEHICLES.md): what a vehicle looks like, how it moves, where one sits
// and what it collides with. Positions are in the vehicle's frame, +Y up, +Z
// ahead.

using System.Collections.Generic;
using Newtonsoft.Json;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Net
{
    public sealed class VehicleDef
    {
        public sealed class SeatDef
        {
            [JsonProperty("pos")] public double[] Pos { get; set; }
            [JsonProperty("eye")] public double[] Eye { get; set; }
        }

        public sealed class BoxDef
        {
            [JsonProperty("center")] public double[] Center { get; set; }
            [JsonProperty("half")] public double[] Half { get; set; }
        }

        public sealed class SphereDef
        {
            [JsonProperty("at")] public double[] At { get; set; }
            [JsonProperty("r")] public double R { get; set; }
        }

        public sealed class HullDef
        {
            [JsonProperty("box")] public BoxDef Box { get; set; }
            [JsonProperty("spheres")] public List<SphereDef> Spheres { get; set; }
        }

        [JsonProperty("id")] public string Id { get; set; } = "";
        [JsonProperty("name")] public string Name { get; set; } = "";
        [JsonProperty("desc")] public string Desc { get; set; } = "";
        [JsonProperty("asset")] public string Asset { get; set; } = "";
        /// <summary>"ground" (Drive) or "air" (Flight).</summary>
        [JsonProperty("moves")] public string Moves { get; set; } = "";
        /// <summary>Seats[0] is wire seat 1, the controls.</summary>
        [JsonProperty("seats")] public List<SeatDef> Seats { get; set; } = new List<SeatDef>();
        [JsonProperty("hull")] public HullDef Hull { get; set; }
        /// <summary>The hold in kg, 0 for none.</summary>
        [JsonProperty("cargo")] public double Cargo { get; set; }
        /// <summary>Seconds to break in, 0 for no lock.</summary>
        [JsonProperty("lock")] public double Lock { get; set; }

        /// <summary>The eye of a wire seat (from 1); a standing one over the origin for a seat that is not there.</summary>
        public Vec3 Eye(int seat) =>
            seat >= 1 && seat <= Seats.Count ? V(Seats[seat - 1].Eye) : new Vec3(0, 1.6, 0);

        private Collide.HullSphere[] _spheres;

        /// <summary>What the vehicle is pushed out of solid things by, in the row's order.</summary>
        [JsonIgnore]
        public Collide.HullSphere[] Spheres
        {
            get
            {
                if (_spheres != null) return _spheres;
                List<SphereDef> s = Hull?.Spheres ?? new List<SphereDef>();
                var a = new Collide.HullSphere[s.Count];
                for (int i = 0; i < a.Length; i++) a[i] = new Collide.HullSphere(V(s[i].At), s[i].R);
                return _spheres = a;
            }
        }

        /// <summary>The hull box at pos, oriented by q; false for a row without one.</summary>
        public bool Collider(Vec3 pos, Quat q, out Sim.Collider c)
        {
            c = default;
            if (Hull?.Box == null) return false;
            c = Collide.VehicleCollider(V(Hull.Box.Center), V(Hull.Box.Half), pos, q);
            return true;
        }

        private static Vec3 V(double[] a) => a != null && a.Length == 3 ? new Vec3(a[0], a[1], a[2]) : Vec3.Zero;
    }
}
