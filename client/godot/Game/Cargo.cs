// The two cargo ships of the home leg as they are seen (docs/INTERPLANETARY.md
// "The two cargo ships of the home leg"): doors, gear, engines, and for members of
// the faction what is in the hold. Where a ship is and whether it stands is the
// server's; nothing here is ever sent back.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private readonly LotBook _lots = new();

    /// <summary>Per frame, after the ships have their places.</summary>
    private void CargoFrame(float dt)
    {
        foreach (EntityView v in _views.All)
        {
            if (v.PublicKind != CargoBody.Kind || v.Model == null || v.Root == null) continue;
            Vec3 at = Frame.Where(v.Root.GlobalPosition);
            // The berth is on the side its station is on; low over the ground the gear is out.
            StationDef near = _here?.Stations.OrderBy(s => (s.Deck.Pos - at).Length).FirstOrDefault();
            Vector3 berth = near == null ? Vector3.Zero : v.Root.GlobalBasis.Inverse() * (Frame.Draw(near.Deck.Pos) - v.Root.GlobalPosition);
            bool low = _here?.Space != true && at.Length < _terrain.Datum + 160;
            CargoBody.Of(v, _assets, _sfx).Tend(dt, v.EnginesOff, low, berth.X < 0, _lots);
        }
    }
}

/// <summary>What moves on a cargo ship's model. A child of its entity's root.</summary>
internal sealed partial class CargoBody : Node3D
{
    internal const string Kind = "freight";
    private const string Id = "cargo-body", End = ".end";

    /// <summary>A node `part.x` of a model, how it lies at rest, and where `part.x.end` says it goes.</summary>
    internal sealed class Part
    {
        internal Node3D Node;
        internal Transform3D Rest, Moved;
        internal string Name;

        internal void Set(float t) => Node.Transform = Rest.InterpolateWith(Moved, Mathf.SmoothStep(0, 1, t));
    }

    private readonly List<ShaderMaterial> _flames = new();
    private readonly List<OmniLight3D> _lamps = new();
    private readonly Dictionary<string, Node3D> _drawn = new();
    private List<Part> _doors, _left, _right, _gear;
    private AssetRegistry _assets;
    private Node3D _near, _far;
    private string _mover = "";
    private char _side;
    private Sfx _sfx;
    private Node _hum;
    private float _open = -1, _down = -1, _power;
    private bool _stood, _seen;
    private int _turn = -1;

    internal static CargoBody Of(EntityView v, AssetRegistry assets, Sfx sfx)
    {
        if (v.Root.GetNodeOrNull<CargoBody>(Id) is CargoBody old) return old;
        var body = new CargoBody { Name = Id, _assets = assets, _sfx = sfx, _mover = CargoHold.Mover(v.Label), _side = CargoHold.SideOf(v.Label) };
        v.Root.AddChild(body);
        body._near = v.Model;
        assets.Attach(v.Label + ".lod1", v.Root, far => { body._far = far; far.Visible = false; });
        List<Part> all = Parts(v.Model).Concat(Parts(body._far)).ToList();
        List<Part> Named(string name) => all.Where(p => p.Name.StartsWith(name)).ToList();
        (body._doors, body._left, body._right, body._gear) = (Named("part.door"), Named("part.hatch.l"), Named("part.hatch.r"), Named("part.gear"));
        for (int i = 0; AssetRegistry.FindNode(v.Model, $"engine.{i}") is Node3D at; i++) body.Engine(at);
        for (int i = 1; AssetRegistry.FindNode(v.Model, $"lamp.hold.{i}") is Node3D at; i++)
            at.AddChild(new OmniLight3D { LightColor = new Color("fff1dc"), OmniRange = 15, LightEnergy = 1.1f, ShadowEnabled = false, DistanceFadeEnabled = true, DistanceFadeBegin = 60, DistanceFadeLength = 20 });
        return body;
    }

    /// <summary>Every moving part that says where it goes.</summary>
    internal static List<Part> Parts(Node model)
    {
        var parts = new List<Part>();
        foreach (Node3D end in AssetRegistry.Descendants<Node3D>(model).Where(n => Plain(n).StartsWith("part.") && Plain(n).EndsWith(End)))
        {
            string name = Plain(end)[..^End.Length];
            if (AssetRegistry.FindNode(model, name) is Node3D node && node.GetParent() == end.GetParent())
                parts.Add(new Part { Node = node, Name = name, Rest = node.Transform, Moved = end.Transform });
        }
        return parts;
    }

    /// <summary>A node's name as the model has it: Godot allows no dots, and its import writes them as underscores.</summary>
    private static string Plain(Node n) => ((string)n.Name).Replace('_', '.');

    private void Engine(Node3D at)
    {
        ShaderMaterial paint = HavenCoast.Paint(EngineGlow.Glow);
        _flames.Add(paint);
        // Not under the model's node: that one is hidden from afar, the flame is not.
        var nozzle = new Node3D();
        AddChild(nozzle);
        nozzle.GlobalTransform = at.GlobalTransform;
        nozzle.AddChild(new MeshInstance3D
        {
            Mesh = new QuadMesh { Size = new(6, 6) }, MaterialOverride = paint,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, CustomAabb = new Aabb(-Vector3.One * 60, Vector3.One * 120),
        });
        var lamp = new OmniLight3D { LightColor = new Color("8fdcff"), OmniRange = 26, LightEnergy = 0, ShadowEnabled = false };
        nozzle.AddChild(lamp);
        _lamps.Add(lamp);
    }

    /// <summary>`stands`: at its berth, open. `low`: near the ground. `left`: its station is on its left.</summary>
    internal void Tend(float dt, bool stands, bool low, bool left, LotBook lots)
    {
        // Three seconds to shut: the server waits as long before it moves (cargoShut).
        float open = stands ? 1 : 0, down = low ? 1 : 0, want = stands ? 0 : 1;
        open = _seen ? Mathf.MoveToward(_open, open, dt / 3) : open;
        down = _seen ? Mathf.MoveToward(_down, down, dt / 3) : down;
        _power = _seen ? Mathf.MoveToward(_power, want, dt * .3f) : want;
        if (open != _open)
        {
            _open = open;
            foreach (Part p in _doors) p.Set(open);
            foreach (Part p in left ? _left : _right) p.Set(open);
        }
        if (down != _down)
        {
            _down = down;
            foreach (Part p in _gear) p.Set(1 - down); // modelled down
        }
        foreach (ShaderMaterial f in _flames) f.SetShaderParameter("light", _power);
        foreach (OmniLight3D l in _lamps) l.LightEnergy = _power * 4;
        if (_power > 0 && !IsInstanceValid(_hum)) _hum = _sfx.Loop("shuttle.engine", this, new Vector3(0, 3, -14), 5f);
        if (_power <= 0 && _hum != null) { Sfx.Stop(_hum, 1.5f); _hum = null; }
        if (_seen && stands != _stood) _sfx.PlayAt("shuttle.hatch", ToGlobal(new Vector3(0, 3, _mover == "lift" ? -20 : 0)), 3);
        (_stood, _seen) = (stands, true);
        if (_turn != lots.Turn) Load(lots);
        if (_far != null && GetViewport()?.GetCamera3D() is Camera3D eye)
        {
            bool far = Afar(_mover, GlobalPosition.DistanceTo(eye.GlobalPosition), _far.Visible);
            (_near.Visible, _far.Visible) = (!far, far);
        }
    }

    /// <summary>Whether a ship so far off is drawn with few triangles; `now`: it is already, and stays so until one is a good deal nearer.</summary>
    internal static bool Afar(string mover, float away, bool now) => away > (mover == "lift" ? 130 : 240) * (now ? .9f : 1);

    /// <summary>The hold as the last message has it: whoever is told nothing sees it empty.</summary>
    private void Load(LotBook lots)
    {
        _turn = lots.Turn;
        var aboard = lots.At(_mover).Where(l => CargoHold.IsOf(l, _side)).ToDictionary(l => l.Id);
        foreach (string id in _drawn.Keys.Where(id => !aboard.ContainsKey(id)).ToArray())
        {
            _drawn[id].QueueFree();
            _drawn.Remove(id);
        }
        foreach (LotRow l in aboard.Values)
        {
            if (_drawn.ContainsKey(l.Id) || !CargoHold.Place(_mover, l.Slot, out double x, out double z)) continue;
            // A heavy piece lies along the lift, and across the freighter.
            bool across = l.Serial != "" && _mover == "carrier";
            var pallet = new Node3D { Position = new Vector3((float)x, 0, (float)z), RotationDegrees = new Vector3(0, across ? 90 : 0, 0) };
            AddChild(pallet);
            _drawn[l.Id] = pallet;
            LotPallet.Build(pallet, l, _assets);
        }
    }

    /// <summary>-selftest: a part goes from its rest to its end and back, and only one that has an end is moved.</summary>
    internal static void Checks(System.Action<string, bool> check)
    {
        var model = new Node3D();
        void Add(string name, Vector3 at) => model.AddChild(new Node3D { Name = name, Position = at });
        Add("part_door_1", new(1, 0, 0));
        Add("part_door_1_end", new(1, 6, 0));
        Add("part_hatch_l_1", Vector3.Zero);
        List<Part> parts = Parts(model);
        check("cargo: a part with an end is found, one without is left alone", parts.Count == 1 && parts[0].Name == "part.door.1");
        parts.FirstOrDefault()?.Set(1);
        bool there = model.GetNode<Node3D>("part_door_1").Position.IsEqualApprox(new(1, 6, 0));
        parts.FirstOrDefault()?.Set(0);
        check("cargo: it goes to its end and back", there && model.GetNode<Node3D>("part_door_1").Position.IsEqualApprox(new(1, 0, 0)));
        model.Free();
    }
}

/// <summary>A lot as it is seen: up to six sealed crates on a pallet, or one covered heavy piece on its cradle.</summary>
internal static class LotPallet
{
    private const string Kinds = "struct.freight.lot.", Heavy = "struct.freight.heavy", Cradle = "struct.home.cradle";
    private const float Few = 30, Gone = 300; // from how far with few triangles, and from how far not at all
    private static readonly Dictionary<(string, int), ArrayMesh> Made = new();

    internal static void Build(Node3D at, LotRow lot, AssetRegistry assets)
    {
        if (lot.Serial == "") { Stand(at, Kinds + lot.Class, (int)lot.Qty, 0, assets); return; }
        Stand(at, Cradle, 0, 0, assets);
        Stand(at, Heavy, 0, .75f, assets);
    }

    private static void Stand(Node3D at, string asset, int crates, float up, AssetRegistry assets)
    {
        bool two = assets.Has(asset + ".lod1");
        foreach (bool far in two ? new[] { false, true } : new[] { false })
            if (Mesh(asset + (far ? ".lod1" : ""), crates, assets) is ArrayMesh mesh)
                at.AddChild(new MeshInstance3D
                {
                    Mesh = mesh, Position = new Vector3(0, up, 0),
                    VisibilityRangeBegin = far ? Few : 0, VisibilityRangeEnd = far || !two ? Gone : Few,
                });
    }

    /// <summary>One mesh of a model with so many of its crates (part.crate.1 to 6): lots that are alike share it, and are drawn together.</summary>
    internal static ArrayMesh Mesh(string asset, int crates, AssetRegistry assets)
    {
        if (Made.TryGetValue((asset, crates), out ArrayMesh made)) return made;
        var stage = new Node3D();
        assets.Attach(asset, stage, _ => { });
        var skins = new Dictionary<Material, SurfaceTool>();
        foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(stage))
        {
            Transform3D pose = Transform3D.Identity;
            int crate = 0;
            for (Node n = mi; n != stage; n = n.GetParent())
            {
                if (n is Node3D by) pose = by.Transform * pose;
                if (((string)n.Name).StartsWith("part_crate_")) crate = ((string)n.Name)["part_crate_".Length..].ToInt();
            }
            if (crate > crates) continue;
            for (int i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
            {
                Material skin = mi.GetActiveMaterial(i);
                if (!skins.TryGetValue(skin, out SurfaceTool tool)) skins[skin] = tool = new SurfaceTool();
                tool.AppendFrom(mi.Mesh, i, pose);
            }
        }
        foreach (var (skin, tool) in skins)
        {
            tool.SetMaterial(skin);
            made = tool.Commit(made);
        }
        stage.Free();
        return Made[(asset, crates)] = made;
    }

    /// <summary>-selftest: every lot has its model, near and far, and a crate less is less to draw.</summary>
    internal static void Checks(System.Action<string, bool> check)
    {
        var assets = new AssetRegistry(null);
        int Faces(string asset, int crates) => Mesh(asset, crates, assets)?.GetFaces().Length / 3 ?? 0;
        foreach (string kind in new[] { "ammo", "armor", "weapon" })
        {
            int[] near = Enumerable.Range(0, 7).Select(n => Faces(Kinds + kind, n)).ToArray();
            int far = Faces(Kinds + kind + ".lod1", 6);
            Aabb box = Mesh(Kinds + kind, 6, assets)?.GetAabb() ?? default;
            check($"cargo: a lot of {kind} has one crate more for each it holds ({string.Join(" ", near)} triangles, {far} far off)",
                near[0] > 0 && Enumerable.Range(1, 6).All(n => near[n] - near[n - 1] == near[1] - near[0] && near[n] > near[n - 1]) && far > 0 && far < near[6] / 2);
            check($"cargo: a lot of {kind} lies along X and fits a rack", box.Position.Y > -.01f && box.End.Y is > 1.1f and < 1.5f && box.Size.X is > 2.3f and < 2.41f && box.Size.Z < 1.15f);
        }
        check("cargo: a heavy piece has its model near and far, and its cradle", Faces(Heavy, 0) > Faces(Heavy + ".lod1", 0) && Faces(Heavy + ".lod1", 0) > 0 && Faces(Cradle, 0) > 0);
        check("cargo: a ship goes to few triangles at a distance, and back only when one is nearer", CargoBody.Afar("lift", 131, false) && CargoBody.Afar("lift", 120, true)
            && !CargoBody.Afar("lift", 120, false) && !CargoBody.Afar("lift", 116, true) && !CargoBody.Afar("carrier", 200, false));
    }
}
