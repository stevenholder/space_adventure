// The cases of freight on a vehicle's bed: what the event `load` says is in its hold (docs/PROTOCOL.md),
// one case for each, up to as many as the bed has places. A model with a bed has a node `load`: the middle
// of the bed's front edge, on its floor. One without shows none.

using Godot;

namespace SpaceAdventure.Game
{
    internal sealed class VehicleLoad
    {
        // A case is 0.60 m long, 0.40 m wide and 0.36 m from one to the next (art/tools/bpy/freight.py).
        private const int Across = 6, Rows = 4, High = 4;
        private const float Wide = .41f, Long = .61f, Step = .36f;
        internal const int Places = Across * Rows * High;

        /// <summary>The model it lies on.</summary>
        internal readonly Node3D Model;
        private readonly Node3D _bed;
        private readonly AssetRegistry _assets;
        private readonly MultiMesh[] _kinds = new MultiMesh[2];
        private (int Supply, int Raw) _shown;

        internal VehicleLoad(Node3D model, AssetRegistry assets)
        {
            (Model, _assets) = (model, assets);
            _bed = AssetRegistry.FindNode(model, "load") as Node3D;
        }

        /// <summary>How many of each are drawn: what there is, or its share of the places.</summary>
        internal static (int Supply, int Raw) Drawn(int supply, int raw)
        {
            int all = supply + raw;
            if (all <= Places) return (supply, raw);
            int first = Mathf.Clamp(Mathf.RoundToInt((float)Places * supply / all), supply > 0 ? 1 : 0, raw > 0 ? Places - 1 : Places);
            return (first, Places - first);
        }

        /// <summary>The i-th place to be filled, from the bed's front: two high all the way back, and then two more on top.</summary>
        internal static Vector3 Place(int i)
        {
            int half = Places / 2, top = i / half, n = i % half;
            int row = n / (Across * 2), column = n / 2 % Across, layer = top * 2 + n % 2;
            return new Vector3((column - (Across - 1) / 2f) * Wide, layer * Step, (row + .5f) * Long);
        }

        internal void Show((int Supply, int Raw) load)
        {
            if (_bed == null || load == _shown) return;
            _shown = load;
            (int supply, int raw) = Drawn(load.Supply, load.Raw);
            Fill(0, "freight.supply.load", 0, supply);
            Fill(1, "freight.raw.load", supply, raw);
        }

        private void Fill(int kind, string asset, int from, int count)
        {
            if (_kinds[kind] == null)
            {
                if (count == 0) return;
                _assets.Mesh(asset, mesh =>
                {
                    var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = Places, VisibleInstanceCount = 0 };
                    _kinds[kind] = many;
                    _bed.AddChild(new MultiMeshInstance3D { Multimesh = many, VisibilityRangeEnd = 400, VisibilityRangeEndMargin = 10 });
                });
                if (_kinds[kind] == null) return;
            }
            // Every other one the other way round: no two beside each other show the same side.
            for (int i = 0; i < count; i++)
                _kinds[kind].SetInstanceTransform(i, new Transform3D(new Basis(Vector3.Up, (from + i) * 7 % 3 == 0 ? Mathf.Pi : 0), Place(from + i)));
            _kinds[kind].VisibleInstanceCount = count;
        }
    }
}
