// The planet whose ground comes as a file (WorldFiles.cs, Land.cs): fetching it,
// standing it up, and keeping what is solid near us at hand.

using System.Collections.Generic;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private const double NearReach = 95, NearStep = 25; // metres: what is solid within the one, asked again after the other

    private WorldFile _file;     // of the terrain that comes next, then of the planet that is drawn
    private bool _fileFresh;     // no terrain has used it yet
    private Land _land;          // null on a planet that is one mesh
    private Vec3 _nearAt;

    private IEnumerable<int> Fetch(PackName name)
    {
        if (name == null) throw new WireException("pack: no such file");
        Task<WorldFile> work = WorldFiles.Get(name, _serverUrl, SolidProps);
        while (!work.IsCompleted)
        {
            if (!LoadingSurface && DisplayServer.GetName() == "headless") System.Threading.Thread.Sleep(5);
            yield return -1;
        }
        _file = work.Result;
        _fileFresh = true;
        GD.Print($"world file: {name.Place} {name.Sha[..12]}, {_file.Solids.Count} solids");
    }

    /// <summary>The ground of a terrain message: with the world file that came before it, if one did.</summary>
    private TerrainField Ground(TerrainMsg t)
    {
        TerrainField outline = TerrainField.FromWire(t.Radii, t.RadiusMin, t.RadiusMax);
        if (!_fileFresh) { _file = null; return outline; }
        _fileFresh = false;
        return new TerrainField(outline, _file.Pack.Ground);
    }

    // After BuildWorld made the planet's node.
    private void StandLand()
    {
        _land = null;
        if (_file == null || DisplayServer.GetName() == "headless") return;
        _planet.AddChild(_land = new Land(_file.Pack, _assets));
    }

    /// <summary>The planet's props come with its file.</summary>
    private IEnumerable<int> Fill()
    {
        foreach (int step in _structures.BuildProps(_file.Pack.Props, LoadingSurface)) yield return step;
        _propColliders = System.Array.Empty<Sim.Collider>(); // they are among the file's solids
    }

    /// <summary>Per frame: the pieces of the land for where the camera is, and the solids around us.</summary>
    private void LandFrame()
    {
        if (_file == null || !_worldBuilt || _fileFresh) return;
        Vec3 eye = Frame.Where(_camera.GlobalPosition) - (InSpace ? MiddleOf(_drawn) : Vec3.Zero);
        _land?.Look(eye);
        if (InSpace) return;
        Vec3 body = _seat != 0 && Piloting ? _ship.State.Pos : _predictor.State.Pos;
        if (_seat != 0 && !Piloting) body = eye;
        if ((body - _nearAt).Length < NearStep) return;
        _nearAt = body;
        UseColliders(_file.Solids.Near(body, NearReach));
    }
}
