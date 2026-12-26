// The camp and the range, drawn.
//
// The `colliders` message goes into the predictor; this draws the shapes the
// predictor walks into, so a wall you cannot pass is a wall you can see. The
// server owns those shapes (zone files in server/data/haven/zones/), which is why
// they are not entities and never spawned.
//
// Visual only. The authoritative shape is the `colliders` message and nothing
// here feeds back into the sim — if a model and its collider ever disagree,
// the collider wins and the model is the bug.
//
// Positions and rotations cross from the Sim verbatim (Frame.cs): the Sim's
// frame IS Godot's, so a collider's quaternion is its basis, and the mirror
// the Unity build had to absorb no longer exists.

using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>
    /// Builds the visuals for the static colliders the server sends, and
    /// rebuilds them if a later `colliders` message replaces the set.
    /// </summary>
    public sealed class Structures
    {
        // Flush painted markings on the flattened relay terrain. No new collision.
        private static void LandingPad(Node3D pad)
        {
            var paint = new StandardMaterial3D { AlbedoColor = new Color("ffae19"),
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded };
            for (int i = 0; i < 32; i++)
            {
                float angle = i * Mathf.Tau / 32;
                pad.AddChild(new MeshInstance3D {
                    Mesh = new Godot.BoxMesh { Size = new(.65f,.014f, i % 8 == 0 ? .55f : .18f) },
                    Position = new(3.85f*Mathf.Sin(angle),.024f,3.85f*Mathf.Cos(angle)),
                    Rotation = new(0,angle,0), MaterialOverride = paint });
            }
            pad.AddChild(new Label3D { Position = new(0,.045f,0), Text = "01",
                RotationDegrees = new(-90,0,0), FontSize = 96, PixelSize = .029f,
                Modulate = paint.AlbedoColor, OutlineSize = 0 });
        }

        private readonly Node _parent;
        private readonly Material _material;
        private readonly AssetRegistry _assets;
        private Node3D _root;
        private Node3D _propRoot;
        internal Node Props => _propRoot;
        private CityKit _city;
        /// <summary>What the map of a city shows.</summary>
        internal Vector3[] Streets = System.Array.Empty<Vector3>(), Buildings = System.Array.Empty<Vector3>();
        /// <summary>The flags of the frontier's towns, null elsewhere.</summary>
        internal KitFlags Flags { get; private set; }
        /// <summary>What moves in the launch yard of a home (KitTown.Part).</summary>
        internal IReadOnlyList<KitTown.Part> Parts { get; private set; } = System.Array.Empty<KitTown.Part>();
        internal ReclaimCrane Crane { get; private set; }
        internal KilnConveyor Conveyor { get; private set; }
        internal BreakwaterHoist Hoist { get; private set; }

        public Structures(Node parent, Material material, AssetRegistry assets)
        {
            _parent = parent;
            _material = material;
            _assets = assets;
        }

        public void Build(Sim.Collider[] colliders)
        {
            _root?.QueueFree();
            _root = new Node3D { Name = "structures" };
            _parent.AddChild(_root);
            if (colliders == null) return;

            // BOX colliders get no visual here — zone layouts derive both the
            // colliders and the kit-piece props from one source (server
            // defs/layout.go), so the props message carries every wall's real
            // model. Spheres (cover posts) keep their path: no kit piece
            // replaces them yet.
            foreach (Sim.Collider c in colliders)
            {
                if (c.Kind == Sim.ColliderKind.Sphere) AddSphere(c);
            }
        }

        /// <summary>
        /// POI masts, harvested from the props (asset struct.mast.*): world
        /// position + whether the builder was Scrapyard. The compass gates
        /// discovery on these (GDD "Silhouette and the horizon").
        /// </summary>
        public readonly List<(Vector3 pos, bool scrap)> Masts = new List<(Vector3, bool)>();

        /// <summary>
        /// Zone dressing: barrels, a generator, a comms dish, bones. Authored
        /// in the zone files and composed to world space by the SERVER through
        /// the same transform the colliders go through. No collider of their
        /// own. Walk straight through a barrel.
        /// </summary>
        public IEnumerable<int> BuildProps(Prop[] props, bool preload)
        {
            _propRoot?.QueueFree();
            _propRoot = new Node3D { Name = "props" };
            _parent.AddChild(_propRoot);
            Masts.Clear();
            Flags = null;
            Parts = System.Array.Empty<KitTown.Part>();
            Hoist=null;
            Conveyor=null;
            Crane=null;
            if (props == null) yield break;

            bool haven = System.Array.Exists(props, part => part.Asset=="haven.port" || part.Asset.StartsWith("struct.reed."));
            bool dry = haven && OS.IsDebugBuild() && System.Array.Exists(OS.GetCmdlineUserArgs(), arg => arg == "-sluiceDry");
            // The frontier's towns come by the thousand.
            Prop[] town = System.Array.FindAll(props, p => !haven && KitTown.Has(p.Asset) && _assets.Has(p.Asset));
            if (town.Length > 0)
            {
                var stands = new KitTown(_assets);
                Flags = stands.Flags;
                Parts = stands.Parts;
                foreach (int step in stands.Build(_propRoot, town)) yield return step;
                props = System.Array.FindAll(props, p => !KitTown.Has(p.Asset));
            }


            var port = haven && _assets.Has("struct.haven.gateway") ? new HavenPort() : null;
            // The capitals and outposts of the other planets come by the hundred.
            Prop[] city = System.Array.FindAll(props, p => CityKit.Has(p.Asset) && _assets.Has(p.Asset));
            System.Predicate<string> building = a => !CityKit.Flat(a) && !CityKit.Small(a);
            Streets = System.Array.ConvertAll(System.Array.FindAll(city, p => CityKit.Flat(p.Asset)), p => new Vector3(p.PosX, p.PosY, p.PosZ));
            Buildings = System.Array.ConvertAll(System.Array.FindAll(city, p => building(p.Asset)), p => new Vector3(p.PosX, p.PosY, p.PosZ));
            if (city.Length > 0)
                foreach (int step in (_city ??= new CityKit()).Build(_propRoot, city, _assets, preload)) yield return step;
            for (int i = 0; i < props.Length; i++)
            {
                yield return 42 + 23 * i / props.Length;
                Prop p = props[i];
                if (dry && p.Asset.StartsWith("struct.reed.jets")) continue;
                if (CityKit.Has(p.Asset) && _assets.Has(p.Asset)) continue;
                float s = p.Scale <= 0f ? 1f : p.Scale;
                var q = new Quat(p.QuatX, p.QuatY, p.QuatZ, p.QuatW);
                var node = new Node3D
                {
                    Name = p.Asset.Replace('.', '_'),
                    Transform = new Transform3D(Frame.BasisOf(q).Scaled(new Vector3(s, s, s)),
                                                Frame.ToGodot(new Vec3(p.PosX, p.PosY, p.PosZ))),
                };
                _propRoot.AddChild(node);

                // No box fallback here, unlike walls. A wall you cannot see is
                // a wall you walk into; a barrel you cannot see is just not
                // there yet, and a grey cube standing in for it would be more
                // distracting than the gap.
                if (port != null && (p.Asset == "haven.departures" || p.Asset.StartsWith("haven.field.") || p.Asset.StartsWith("haven.breakwater.") ||
                    p.Asset.StartsWith("haven.reclaim.") || p.Asset.StartsWith("haven.port.") || p.Asset.StartsWith("haven.kiln.") || p.Asset.StartsWith("haven.canopy.")))
                {
                    string model = p.Asset == "haven.departures" ? "field.departures" : p.Asset["haven.".Length..];
                    if (preload)
                        foreach (bool _ in _assets.PrepareModel("struct."+model)) yield return -1;
                    port.Place(_assets,node,model,p.Asset);
                    if (model=="reclaim.bridge") Crane = new ReclaimCrane(node,_assets,port);
                    else if (model=="kiln.incline") Conveyor = new KilnConveyor(node);
                    else (Hoist ??= new BreakwaterHoist()).Bind(model,node);
                    continue;
                }
                if (port != null && HavenPort.Model(p.Asset,node.Position) is string key && _assets.Has("struct.haven."+key))
                {
                    if (preload)
                    {
                        if (key=="gateway")
                            foreach(bool _ in _assets.PrepareModel("struct.haven.apron")) yield return -1;
                        foreach(bool _ in _assets.PrepareModel("struct.haven."+key)) yield return -1;
                    }
                    port.Place(_assets,node,key,p.Asset);
                    if (key=="beacon") Masts.Add((node.Position,false));
                    continue;
                }
                if (p.Asset.StartsWith("haven."))
                {
                    Haven.Build(node,p.Asset);
                    continue;
                }
                if (p.Asset == "station.landing")
                {
                    LandingPad(node);
                    continue;
                }
                if (preload)
                    foreach (bool _ in _assets.PrepareModel(p.Asset)) yield return -1;
                if((haven && KitTown.Has(p.Asset)) || p.Asset.StartsWith("struct.reed.") || p.Asset.StartsWith("struct.sluice.") || p.Asset.StartsWith("struct.lantern."))
                {
                    float reach=p.Asset.StartsWith("struct.reed.") ? 510 : 95;
                    _assets.Attach(p.Asset,node,model => {
                        foreach(var child in model.FindChildren("*","GeometryInstance3D",true,false))
                            if(child is GeometryInstance3D geometry) geometry.VisibilityRangeEnd=reach;
                    });
                }
                else _assets.Attach(p.Asset, node, null);

                if (p.Asset.StartsWith("struct.mast."))
                    Masts.Add((node.Position, p.Asset.EndsWith(".scrap")));
            }
            // Logged like the colliders beside them, so a headless run says
            // whether the zone dressing arrived at all.
            GD.Print($"props: {props.Length}");
        }

        /// <summary>
        /// struct.post is a unit-RADIUS sphere centred on the origin, so it
        /// takes the collider's centre directly and a uniform scale. Only
        /// Half.X carries the radius (Sim.Collider: "for a sphere only X is
        /// used").
        /// </summary>
        private void AddSphere(Sim.Collider c)
        {
            float r = (float)c.Half.X;
            Node3D node = Mount("struct.post", c);
            node.Transform = new Transform3D(Basis.Identity.Scaled(new Vector3(r, r, r)), Frame.ToGodot(c.Center));
        }

        /// <summary>
        /// A holder carrying the box fallback, with the real model attached
        /// over it when it loads. Scale and rotation live on the holder, so
        /// the swap costs nothing -- the .glb arrives as a child and inherits
        /// the transform already set here.
        /// </summary>
        private Node3D Mount(string assetId, Sim.Collider c)
        {
            var node = new Node3D { Name = assetId.Replace('.', '_') };
            _root.AddChild(node);
            ArrayMesh fallback = c.Kind == Sim.ColliderKind.Sphere ? Models.Post() : Models.Wall();
            MeshInstance3D box = BoxMesh.Attach(node, "model", fallback, _material, 0);
            _assets.Attach(assetId, node, _ => box?.QueueFree());
            return node;
        }
    }
}
