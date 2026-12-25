// Everything static that is solid, by place: a planet with woods and cities has too
// many to step against all of them. The server's is server/internal/sim/solids.go;
// what comes back is in the order of the list there too, so a body ends in the same
// place.

using System;
using System.Collections.Generic;

namespace SpaceAdventure.Sim
{
    public sealed class Solids
    {
        private const double Cell = 48;
        private readonly Collider[] _list;
        private readonly double[] _r; // of a sphere around each
        private readonly Dictionary<(int, int, int), List<int>> _cells = new();
        private double _large; // the largest of _r

        public int Count => _list.Length;

        private static (int, int, int) Key(Vec3 p) => ((int)Math.Floor(p.X / Cell), (int)Math.Floor(p.Y / Cell), (int)Math.Floor(p.Z / Cell));

        public Solids(Collider[] list)
        {
            _list = list;
            _r = new double[list.Length];
            for (int i = 0; i < list.Length; i++)
            {
                Vec3 h = list[i].Half;
                _r[i] = list[i].Kind == ColliderKind.Sphere ? h.X : h.Length;
                _large = Math.Max(_large, _r[i]);
                var key = Key(list[i].Center);
                if (!_cells.TryGetValue(key, out List<int> cell)) _cells[key] = cell = new List<int>();
                cell.Add(i);
            }
        }

        /// <summary>What is within reach of pos, in the order of the list.</summary>
        public Collider[] Near(Vec3 pos, double reach)
        {
            double far = reach + _large;
            var lo = Key(pos - new Vec3(far, far, far));
            var hi = Key(pos + new Vec3(far, far, far));
            var hit = new List<int>();
            for (int x = lo.Item1; x <= hi.Item1; x++)
            for (int y = lo.Item2; y <= hi.Item2; y++)
            for (int z = lo.Item3; z <= hi.Item3; z++)
            {
                if (!_cells.TryGetValue((x, y, z), out List<int> cell)) continue;
                foreach (int i in cell)
                    if ((_list[i].Center - pos).Length < reach + _r[i]) hit.Add(i);
            }
            hit.Sort();
            var near = new Collider[hit.Count];
            for (int i = 0; i < near.Length; i++) near[i] = _list[hit[i]];
            return near;
        }
    }
}
