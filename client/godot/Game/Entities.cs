using System;
// Remote entity views, and the render clock they are drawn on.
//
// THE RULE THIS FILE OWES THE SERVER: remotes are drawn at
// `serverClock - interp_delay`, on a clock synchronised to the server's. NOT
// at a fixed offset behind whenever a packet happened to arrive locally.
//
// The server rewinds every shot by exactly interp_delay plus the one-way trip
// (GDD "Lag compensation"), so it is reconstructing this render point. Render
// on local arrival instead and the client sits a whole one-way trip further
// into the past than the server rewinds to — a player then misses every
// moving target, and no server-side test can see it.
//
// So: SnapshotTimeline (shared/Core/Timeline.cs, engine-free so SimDump can
// verify it headless) estimates the server's tick from arrivals, and views
// here interpolate between the two snapshots bracketing that render point.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>One entity as the client draws it.</summary>
    public sealed class EntityView
    {
        public uint Id;
        public ushort Type;
        public string Label;
        /// <summary>Phase 23: a structure's item id (Label is then its owner's name); "" otherwise.</summary>
        public string Def = "";
        /// <summary>Loop polish 2: an owned rover's or ship's owner name (spawn `def\0name`); "" = nobody's.</summary>
        public string Owner = "";
        /// <summary>A public one's kind, `shared` or `loaner` (spawn `def\0\0kind`); "" = not public.</summary>
        public string PublicKind = "";
        public bool IsVehicle => Type is EntityType.Vehicle or EntityType.Ship;
        public Node3D Root;
        internal BasicBench Bench;
        public ushort Health;
        public bool Dead;
        public string EquippedItem = "";
        /// <summary>Screenshot rig only (-uiDie): play the death without the server's say-so.</summary>
        public bool RigDead;
        public uint CorpseSource;
        /// <summary>
        /// Phase 31 downed (arms pass 4): set each frame by Boot.Arms from the
        /// downed set. The body plays downed_idle / crawl instead of the held
        /// death, its weapon is put away (the hold IK eases off with it), and
        /// it plays `revive` when the flag clears.
        /// </summary>
        public bool Downed;
        /// <summary>A ship whose cruise drive runs, or charges.</summary>
        public bool Cruising, Charging;
        /// <summary>A ship whose engines do not run.</summary>
        public bool EnginesOff;

        /// <summary>Set once the model loads, null for anything without clips.</summary>
        public CharacterAnim Anim;
        internal HavenLook Look;
        internal HavenMotion Motion;

        /// <summary>The loaded body, once it arrives; null while it is boxes.</summary>
        public Node3D Model;

        /// <summary>What is currently in this body's hand, and which item it is.</summary>
        public Node3D Held;
        /// <summary>How its hands hold that: null for a creature, an empty hand, or in the first frames.</summary>
        public ThirdPersonHold Grip => Held != null && GodotObject.IsInstanceValid(Held) ? Held.GetChildren().OfType<AlignToForearm>().FirstOrDefault()?.Tp : null;
        public string HeldItem = "";
        /// <summary>What it holds while it works, instead of its weapon ("": nothing); null: it does not work.</summary>
        public string Tool;
        public double WorkUntil;
        /// <summary>When it next reaches for the station it works at; -1: it does not.</summary>
        public double ReachAt = -1;
        /// <summary>What belongs in its hand now.</summary>
        public string InHand => Tool ?? EquippedItem ?? "";
        /// <summary>When the weapon in the hand is down and the next one comes up (docs/MOVES.md "Weapon swap"); -1: no swap.</summary>
        public double SwapAt = -1;
        /// <summary>Frames the weapon has been in the hand: it is posed on the third, and hidden until then.</summary>
        public int HeldFrames;

        /// <summary>Armor by slot: what the wire says is worn, and what is drawn.</summary>
        public readonly Dictionary<string, string> Worn = new Dictionary<string, string>();
        public readonly Dictionary<string, Node3D> WornNodes = new Dictionary<string, Node3D>();
        public readonly Dictionary<string, string> WornDrawn = new Dictionary<string, string>();

        /// <summary>Reads its model, once it first comes into range (EntityViews.Range); null when that is done.</summary>
        internal System.Action Read;
        /// <summary>Out of range: hidden and still.</summary>
        internal bool Far;
        /// <summary>Nobody sees it move.</summary>
        internal bool Still;
        internal Transform3D Stands;    // where Render last put it: what has not moved is left alone
        internal bool Placed, Hid;      // Hid: too near the camera to be drawn
        internal float Grown = 1;       // a node's scale
        internal OneBody One;    // all of it as one mesh, for the distance and for its shadow
        internal int Thin = -1; // what was last left out of it for the distance
        internal float Owed, OwedWay;   // seconds and metres its clip is behind
        internal bool Due = true;       // it makes a step this frame
        internal BoneMirror[] Mirrors = System.Array.Empty<BoneMirror>();
        internal readonly List<SkeletonModifier3D> Idle = new(); // the finer points of its pose, off for the distance

        /// <summary>When this body was first seen dead, for the death fade.</summary>
        public double DiedAt = -1;

        /// <summary>Occupancy from the snapshot; nonzero = seated, not drawn.</summary>
        public uint ParentId;
        public ushort Seat;
        /// <summary>The local player's own view: only ever drawn seated, headless.</summary>
        public bool IsSelf;
        /// <summary>The model whose head PlaceSeated already hid (a body swap brings a new, visible one).</summary>
        public Node3D HeadHiddenOn;

        /// <summary>Phase 12: the tint last applied, so it is set once per change.</summary>
        public bool DepletedDrawn;
        internal Node3D SpentOre;
        /// <summary>When this client saw the node go depleted (Clock.Now); -1 = it was depleted when first seen.</summary>
        public double DepletedAt = -1;

        /// <summary>Phase 24: how many of a site ghost's parts are drawn solid (-1 = not drawn yet).</summary>
        public int GhostDrawn = -1;
        /// <summary>Phase 24: a site's completion, 0..100 (its snapshot health).</summary>
        public int SitePct => UI.DeliverRules.PctOf(Health);

        /// <summary>
        /// Where this body was drawn last frame, and how fast it is therefore
        /// moving. Speed comes from the drawn positions rather than from the
        /// wire because the drawn positions are what the animation has to
        /// agree with -- see CharacterAnim.
        /// </summary>
        public Vector3 LastDrawn;
        /// <summary>Its velocity as drawn (world space), smoothed as Speed is: the legs run this way.</summary>
        public Vector3 Move;
        public bool HasLastDrawn;
        /// <summary>Metres walked since the last footstep sound.</summary>
        public float StepDist;
        public float Speed;

        /// <summary>A vehicle's wheels, of the model that is up; null until one is.</summary>
        internal VehicleWheels Wheels;
        internal VehicleLoad Load;
        /// <summary>Its driver's controls, of the model that is up; null until one is.</summary>
        internal Cockpit Cockpit;
        /// <summary>Its motor and tyres.</summary>
        internal VehicleSound Motor;

        /// <summary>
        /// The most health this entity has ever been seen with. Entities spawn
        /// and respawn at full, so the high-water mark IS the maximum.
        /// </summary>
        public ushort MaxHealth;

        public float HealthFraction => MaxHealth == 0 ? 1f : Mathf.Clamp((float)Health / MaxHealth, 0f, 1f);

        /// <summary>Health bars are for the wounded; a full bar is noise. A node's health is yields, not wounds.</summary>
        public bool ShowHealthBar => !IsSelf && Type != EntityType.Node && Type != EntityType.Structure && !Dead && MaxHealth > 0 && Health > 0 && Health < MaxHealth;

        /// <summary>Phase 12: a node with no yields left (snapshot health 0).</summary>
        public bool Depleted => Type == EntityType.Node && Health == 0;
    }

    /// <summary>
    /// Builds and updates the nodes for everything the server tells us about.
    /// Owns no networking and no input — it is handed decoded rows.
    /// </summary>
    public sealed partial class EntityViews
    {
        private readonly Dictionary<uint, EntityView> _views = new Dictionary<uint, EntityView>();
        private readonly Dictionary<uint, string> _pendingLabels = new Dictionary<uint, string>();
        private readonly Dictionary<uint, uint> _corpseSources = new();
        private readonly Dictionary<uint, ushort> _pendingTypes = new Dictionary<uint, ushort>();
        // Equipment that arrived before the view existed. A view is created on
        // the first SNAPSHOT row, but the join replay sends `equipped` and
        // `worn` right after the spawn, before any snapshot -- so without this
        // every peer's weapon and every NPC's armor would be dropped at join.
        private readonly Dictionary<uint, string> _pendingEquipped = new Dictionary<uint, string>();
        private readonly Dictionary<uint, Dictionary<string, string>> _pendingWorn = new Dictionary<uint, Dictionary<string, string>>();
        private readonly Node _parent;
        private readonly Material _material;
        private readonly AssetRegistry _assets;

        /// <summary>
        /// The server's tables, which carry the `asset` id for every entity.
        /// Set when the `defs` message lands — entities can spawn before that,
        /// and those simply keep their box model.
        /// </summary>
        public Defs Defs { get; set; } = Defs.Empty;

        public EntityViews(Node parent, Material material, AssetRegistry assets)
        {
            _parent = parent;
            _material = material;
            _assets = assets;
        }

        public IEnumerable<EntityView> All => _views.Values;

        private readonly Dictionary<string, BenchOrder> orders = new();
        internal BenchOrder OrderAt(string station) => station != null && orders.TryGetValue(station, out var order) ? order : null;
        internal void ShowOrder(string station, BenchOrder order)
        {
            if (OrderAt(station) == order) return;
            orders[station] = order;
            foreach (var view in All) ShowBench(view);
        }

        /// <summary>A table shows the order it works on, and moves to the next when that one is done.</summary>
        internal void ShowBench(EntityView view)
        {
            if (view.Bench == null) return;
            var order = OrderAt(view.Bench.Station);
            view.Bench.Present(order?.Current,Defs,_assets);
            view.Bench.Tally(order == null ? 0 : Mathf.Max(0,order.Working-1), order?.Stored ?? 0);
        }

        /// <summary>How many entities are currently drawn, for framestats.</summary>
        public int Count => _views.Count;

        /// <summary>
        /// Everything currently drawn, for the map. Positions come from the
        /// view nodes rather than from the snapshot, so the map shows what is
        /// on screen rather than a second opinion about it.
        /// </summary>
        public IEnumerable<MapMarker> Markers()
        {
            foreach (EntityView v in _views.Values)
            {
                if (v.Root == null || !v.Root.Visible || v.IsSelf || Mine?.Invoke(v.Id) == true) continue;
                // Those who ride are one mark, and none in a truck: the war's map draws that itself.
                if (v.Type == EntityType.Npc && v.ParentId != 0 && (v.Seat != 1 || _views.TryGetValue(v.ParentId, out var ride) && ride.Label.StartsWith("vehicle.truck"))) continue;
                yield return new MapMarker(Frame.Site(v.Root), v.Type, MapLabel(v), MapIcon(v), v.Depleted || v.Dead);
            }
        }

        /// <summary>Our own vehicles: Boot marks those, seen or not.</summary>
        public Func<uint, bool> Mine;

        /// <summary>Whether a body of a faction is a friend or an enemy (Boot.War.cs); null for one that takes no side.</summary>
        internal Func<EntityView, Stance?> Side;
        /// <summary>On a planet with factions its townspeople are nobody's: Boot.War.cs.</summary>
        internal bool MapCivil;

        /// <summary>Who sits in a vehicle, name by seat.</summary>
        public Dictionary<int, string> SeatedIn(uint vehicle)
        {
            var seated = new Dictionary<int, string>();
            foreach (EntityView v in _views.Values)
                if (v.ParentId == vehicle && v.Seat != 0) seated[v.Seat] = v.Label;
            return seated;
        }

        /// <summary>The glyph a thing gets on the map (Map.cs draws these).</summary>
        private string MapIcon(EntityView v) => v.Type switch
        {
            EntityType.Npc when Side?.Invoke(v) is { } side => side switch { Stance.Enemy => "hostile", Stance.Friend => "friendly", _ => "neutral" },
            EntityType.Player => "player",
            EntityType.Npc => v.Label switch
            {
                "npc.quartermaster" => "board",
                "npc.mira" or "npc.nera" => "shop",
                "npc.dispatcher" => "board",
                "npc.workbench" => "bench",
                "npc.forge" => "bench",
                // Playtest 2026-12-20: the bank, the guards and the spawn's
                // traders drew as red hostile triangles.
                "npc.bank" or "npc.recruit" or "npc.veteran" => "shop",
                "npc.guard" => "friendly",
                string label when label.StartsWith("npc.haven.") => MapCivil ? "civil" : "friendly",
                _ => "hostile",
            },
            EntityType.Node => v.Label.Contains("copper") ? "copper" : v.Label.Contains("wreck") ? "wreck" : "iron",
            EntityType.Loot => "loot",
            EntityType.Vehicle => "rover",
            EntityType.Ship => "ship",
            EntityType.Target => "target",
            EntityType.Structure => v.Def == "bag.body" ? "bag" : v.Def == "structure.chest" ? "" : "bench",
            _ => "",
        };

        /// <summary>
        /// What to write beside a marker. Only things worth walking to get a
        /// name: labelling thirty identical grunts hides the one thing you
        /// opened the map to find.
        /// </summary>
        private static string MapLabel(EntityView v) => v.Type switch
        {
            EntityType.Player => v.Label,
            EntityType.Npc => v.Label switch { "npc.quartermaster" => "Quartermaster", "npc.mira" => "Shopkeeper Mira", "npc.nera" => "Market keeper Nera", "npc.dispatcher" => "Dispatcher", "npc.workbench" => "Workbench", "npc.forge" => "Forge", "npc.bank" => "Bank", _ => "" },
            EntityType.Structure when v.Def == "bag.body" => string.IsNullOrEmpty(v.Label) ? "Bag" : $"{v.Label}'s bag",
            EntityType.Node => v.Label.Contains("copper") ? "Copper" : "",
            _ => "",
        };

        /// <summary>Footsteps for every walking body (set by Boot).</summary>
        public Sfx Sfx;

        public bool TryGet(uint id, out EntityView view) => _views.TryGetValue(id, out view);

        /// <summary>
        /// The name a spawn gave this id. Our own body is predicted and never
        /// gets a view (Render skips it), so the self name lives only in the
        /// pending map the spawn filled; Phase 23's "mine" check needs it.
        /// </summary>
        public string LabelOf(uint id) =>
            _views.TryGetValue(id, out var v) && v.Label != "" ? v.Label
            : _pendingLabels.TryGetValue(id, out var l) ? l : "";

        /// <summary>A `hit` event named this body as the victim: flinch.</summary>
        public void OnHit(uint victim)
        {
            if (!_views.TryGetValue(victim, out var v)) return;
            EndEmote(v);
            v.Anim?.Hit(Clock.Now);
        }

        private string ModelFor(uint id, ushort type, string label, string def)
        {
            if (type == EntityType.Loot && !string.IsNullOrEmpty(def)) return AssetFor(EntityType.Npc, def);
            if (type==EntityType.Node && label=="node.wreck" && _assets.Has("struct.reclaim.engine"))
                return "struct.reclaim.engine";
            if (type==EntityType.Npc)
            {
                if(label=="npc.quartermaster") return "char.player";
                if(label=="npc.dispatcher") return "char.player.f";
            }
            if (type == EntityType.Player && _pendingBodies.TryGetValue(id, out string body))
            {
                if (_assets.Has(BodyBuild.PlayerId(body))) return BodyBuild.PlayerId(body);
                GD.Print($"entities: body {body} not in the manifest, drawing {AssetFor(type,label)}");
            }
            return AssetFor(type, type == EntityType.Structure ? def : label);
        }

        public IEnumerable<string> ArrivalModels(uint id)
        {
            if (!_pendingTypes.TryGetValue(id, out ushort type) || _views.ContainsKey(id)) yield break;
            _pendingLabels.TryGetValue(id, out string label);
            _pendingDefs.TryGetValue(id, out string def);
            yield return ModelFor(id,type,label,def);
            if (_pendingEquipped.TryGetValue(id,out string item) && !string.IsNullOrEmpty(item))
                yield return Defs.ItemAsset(item);
            if (_pendingWorn.TryGetValue(id,out var worn))
                foreach (string piece in worn.Values)
                    if (!string.IsNullOrEmpty(piece)) yield return WornAsset(Defs,piece);
        }

        // Match Render's creation rule, spread over multiple frames behind the shuttle.
        public void PrepareArrival(uint id)
        {
            if (_pendingTypes.ContainsKey(id) && !_views.ContainsKey(id))
                _views[id] = Create(id);
        }

        public void OnAttack(uint attacker)
        {
            if (!_views.TryGetValue(attacker, out var v)) return;
            if (v.SwapAt >= 0) Take(v);   // an NPC does not wait for its swap
            v.Anim?.Attack(Clock.Now, Defs.SwingClip(v.EquippedItem ?? ""));
        }

        /// <summary>A body does something its rows do not say (`act`).</summary>
        public void OnAct(uint id, ActEvent act)
        {
            if (!_views.TryGetValue(id, out var v)) return;
            EndEmote(v);
            switch (act.Kind)
            {
                case ActEvent.Emote: Work(v, "emote:" + act.Detail, 0); break;
                case ActEvent.Reload: v.Grip?.Reload(act.Ticks / (double)Rules.TickHz); break;
                case ActEvent.Throw: v.Anim?.Act("act_throw"); break;
                case ActEvent.Use: v.Anim?.Act("act_use"); break;
                case ActEvent.Reach: v.Anim?.Act("act_reach"); break;
                case ActEvent.Work: Work(v, act.Detail, act.Ticks / (double)Rules.TickHz); break;
                case ActEvent.Stop: Work(v, "", 0); break;
            }
        }

        /// <summary>A gesture ends when the body goes, is hit, or does anything else.</summary>
        private void EndEmote(EntityView v)
        {
            if (v.Anim != null && v.Anim.Work.StartsWith("emote_")) Work(v, "", 0);
        }

        /// <summary>A body kneels by somebody who is down, to revive or to kill them, or (0) nobody does any more.</summary>
        public void OnTend(uint downed, uint actor)
        {
            if (_tends.Remove(downed, out uint before) && before != actor && _views.TryGetValue(before, out var v)) Work(v, "", 0);
            if (actor == 0) return;
            _tends[downed] = actor;
            if (before != actor && _views.TryGetValue(actor, out v)) Work(v, "tend", 60);
        }
        /// <summary>Who drags whom (docs/MOVES.md): the `drag` events.</summary>
        private readonly Dictionary<uint, uint> _drags = new Dictionary<uint, uint>();

        /// <summary>A body takes hold of another, or (0) lets go.</summary>
        public void OnDrag(uint dragger, uint held)
        {
            if (held == 0) _drags.Remove(dragger);
            else _drags[dragger] = held;
        }

        /// <summary>A new connection is told of every hold again.</summary>
        public void NoDrags() => _drags.Clear();

        /// <summary>Whom a body drags, 0 for nobody, and who drags it.</summary>
        public uint DraggedBy(uint dragger) => _drags.TryGetValue(dragger, out uint held) ? held : 0;
        public uint DraggerOf(uint held)
        {
            foreach (var kv in _drags) if (kv.Value == held) return kv.Key;
            return 0;
        }

        private readonly Dictionary<uint, uint> _tends = new Dictionary<uint, uint>();

        /// <summary>
        /// What a body is at (`act` kind 4, or "tend"), for so long; "" ends it.
        /// It puts its weapon away for it: `gather` takes a pry bar and strikes,
        /// `gather:&lt;tool&gt;` holds that tool to the work, `craft:station` keeps
        /// reaching for it, `emote:&lt;id&gt;` shows that gesture, the rest kneel.
        /// </summary>
        private void Work(EntityView v, string what, double seconds)
        {
            if (v.Anim == null) return;
            string clip = what switch
            {
                "" or "craft:station" => "",
                "gather" => "work_swing",
                _ when what.StartsWith("gather:") => "",
                _ when what.StartsWith("emote:") => "emote_" + what[6..],
                _ => "work_kneel",
            };
            bool emote = clip.StartsWith("emote_");
            if (emote && v.Anim.LengthOf(clip) <= 0) return;   // a gesture from a later version
            // The stop says when; this is for one that never comes. A gesture that plays once ends by itself, the others when the body moves.
            v.WorkUntil = !emote ? Clock.Now + seconds + 1 : CharacterAnim.OneShot(clip) ? Clock.Now + v.Anim.LengthOf(clip) : double.MaxValue;
            v.Tool = what == "" ? null : what == "gather" ? PryBar : what.StartsWith("gather:") ? what[7..] : "";
            v.ReachAt = what == "craft:station" ? Clock.Now + ViewModel.SwapDown : -1;
            v.Anim.Work = clip;
            Equip(v);
        }
        private const string PryBar = "prop.prybar";

        /// <summary>Records what a `spawn` said, for the row that follows it.</summary>
        public void OnSpawn(Spawn spawn)
        {
            _pendingTypes[spawn.EntityId] = spawn.EntityType;
            string data = spawn.DataUtf8;
            if (spawn.EntityType == EntityType.Player)
            {
                // Phase 16: `name` or `name\0body` (GDD "Characters").
                var (name, body) = SplitPlayerData(data);
                _pendingLabels[spawn.EntityId] = name;
                if (body != null) _pendingBodies[spawn.EntityId] = body;
                else _pendingBodies.Remove(spawn.EntityId);
            }
            else if (spawn.EntityType == EntityType.Loot && data.Split('\0') is [var itemId, var mob, var source] && uint.TryParse(source, out uint npc))
            {
                _pendingLabels[spawn.EntityId] = itemId;
                _pendingDefs[spawn.EntityId] = mob;
                _corpseSources[spawn.EntityId] = npc;
            }
            else if (spawn.EntityType == EntityType.Structure)
            {
                // Phase 23: `item id\0owner name` -- the item draws it, the owner labels it.
                var (item, owner) = SplitStructureData(data);
                _pendingDefs[spawn.EntityId] = item;
                _pendingLabels[spawn.EntityId] = owner;
            }
            else if (spawn.EntityType == EntityType.Vehicle || spawn.EntityType == EntityType.Ship)
            {
                var (def, owner) = SplitStructureData(data); // `vehicle.rover\0Kade`, nobody's bare, a public one `def\0\0kind`
                _pendingLabels[spawn.EntityId] = def;
                _pendingOwners[spawn.EntityId] = owner;
                // It only changed hands: it stays as it is drawn, with whoever sits in it.
                if (_leaving.Remove(spawn.EntityId) && _views.TryGetValue(spawn.EntityId, out var v))
                {
                    if (v.Label == def && v.Type == spawn.EntityType) NameOwner(v, owner);
                    else Forget(spawn.EntityId, viewOnly: true);
                }
            }
            else _pendingLabels[spawn.EntityId] = data;
        }

        private static void NameOwner(EntityView v, string owner)
        {
            var (name, kind) = SplitStructureData(owner);
            v.Owner = name;
            v.PublicKind = kind;
        }

        /// <summary>
        /// Vehicles that were despawned since the last frame. A new owner is
        /// told as `despawn` and `spawn` of the same id, one after the other,
        /// and a hull must not blink out round its crew for that.
        /// </summary>
        private readonly HashSet<uint> _leaving = new HashSet<uint>();

        /// <summary>Vehicles' owner names, for the view that follows the spawn.</summary>
        private readonly Dictionary<uint, string> _pendingOwners = new Dictionary<uint, string>();

        /// <summary>A structure spawn's data: the item id, and the owner's name after the first NUL ("" when absent).</summary>
        public static (string item, string owner) SplitStructureData(string data)
        {
            var (item, owner) = SplitPlayerData(data);
            return (item, owner ?? "");
        }

        /// <summary>Structures' item ids, for the row that follows the spawn.</summary>
        private readonly Dictionary<uint, string> _pendingDefs = new Dictionary<uint, string>();

        /// <summary>A player spawn's data: the name, and the body id after the first NUL (null when absent).</summary>
        public static (string name, string body) SplitPlayerData(string data)
        {
            data ??= "";
            int nul = data.IndexOf('\0');
            if (nul < 0) return (data, null);
            string body = data.Substring(nul + 1);
            return (data.Substring(0, nul), body == "" ? null : body);
        }

        /// <summary>Spawned players' bodies (only the non-default ones), for the row that follows.</summary>
        private readonly Dictionary<uint, string> _pendingBodies = new Dictionary<uint, string>();

        /// <summary>
        /// A crossing (Travel.cs): what came along gets its new id and stays as
        /// it is drawn, everything else is another world's and goes.
        /// </summary>
        public void Arrive(IReadOnlyDictionary<uint, uint> ids)
        {
            foreach (uint id in new HashSet<uint>(_pendingTypes.Keys.Concat(_views.Keys)))
                if (!ids.ContainsKey(id) || _leaving.Contains(id)) Forget(id);
            _leaving.Clear();
            void Rekey<T>(Dictionary<uint, T> of)
            {
                var moved = of.ToList();
                of.Clear();
                foreach (var kv in moved)
                    if (ids.TryGetValue(kv.Key, out uint now)) of[now] = kv.Value;
            }
            Rekey(_views);
            Rekey(_pendingTypes);
            Rekey(_pendingLabels);
            Rekey(_corpseSources);
            Rekey(_pendingDefs);
            Rekey(_pendingOwners);
            Rekey(_pendingBodies);
            Rekey(_pendingEquipped);
            Rekey(_pendingWorn);
            _parking.Clear(); // they are under the old ids; what is read by now stays read
            foreach (var kv in _views)
            {
                kv.Value.Id = kv.Key;
                if (ids.TryGetValue(kv.Value.ParentId, out uint parent)) kv.Value.ParentId = parent;
            }
        }

        /// <summary>
        /// After a crossing a planet's people and things all come at once, far
        /// below, while the ship is flying: one every so often then, its
        /// models read in the background first. Players are at once, and ships
        /// as soon as their file is read (MayPark).
        /// </summary>
        public bool Gently;
        private const double GentlyEvery = 0.2;
        private uint _making;
        private double _nextMake;
        private IEnumerator<bool> _reading;

        /// <summary>Vehicles whose file is being read, by entity.</summary>
        private readonly Dictionary<uint, IEnumerator<bool>> _parking = new();

        /// <summary>
        /// A vehicle comes into view while one flies or drives, and the shuttle's
        /// file alone takes 100 ms to read (#410): never within a frame.
        /// </summary>
        private bool MayPark(uint id)
        {
            if (!_parking.TryGetValue(id, out var reading))
                _parking[id] = reading = ArrivalModels(id).SelectMany(m => _assets.PrepareModel(m)).GetEnumerator();
            if (reading.MoveNext()) return false;
            _parking.Remove(id);
            return true;
        }

        private bool MayMake(uint id)
        {
            ushort type = _pendingTypes[id];
            if (type == EntityType.Ship || type == EntityType.Vehicle && !Gently) return MayPark(id);
            if (!Gently || type == EntityType.Player) return true;
            if (_making != 0 && !_pendingTypes.ContainsKey(_making)) _making = 0; // gone meanwhile
            if (_making == 0 && Clock.Now >= _nextMake)
            {
                _making = id;
                _reading = ArrivalModels(id).SelectMany(m => _assets.PrepareModel(m)).GetEnumerator();
            }
            if (_making != id || _reading.MoveNext()) return false;
            _making = 0;
            _nextMake = Clock.Now + GentlyEvery;
            return true;
        }

        public void OnDespawn(uint id)
        {
            if (_views.TryGetValue(id, out var v) && v.IsVehicle) _leaving.Add(id);
            else Forget(id);
        }

        private void Forget(uint id, bool viewOnly = false)
        {
            if (_views.TryGetValue(id, out var v))
            {
                v.Root.QueueFree();
                _views.Remove(id);
            }
            if (viewOnly) return;
            _pendingOwners.Remove(id);
            _pendingTypes.Remove(id);
            _pendingLabels.Remove(id);
            _corpseSources.Remove(id);
            _pendingDefs.Remove(id);
            _pendingBodies.Remove(id);
            _pendingEquipped.Remove(id);
            _pendingWorn.Remove(id);
            _drags.Remove(id);
            _loads.Remove(id);
            _parking.Remove(id);
        }

        /// <summary>The cases of freight in each vehicle's hold, for those that have any; may come before the vehicle is drawn.</summary>
        private readonly Dictionary<uint, (int Supply, int Raw)> _loads = new();
        public void OnLoad(uint id, LoadEvent load) => _loads[id] = (load.Supply, load.Raw);

        /// <summary>Records a `worn` event ("slot=item") so a body can show its armor.</summary>
        public void OnWorn(uint id, string slot, string item)
        {
            if (!_views.TryGetValue(id, out var v))
            {
                if (!_pendingWorn.TryGetValue(id, out var pending)) _pendingWorn[id] = pending = new Dictionary<string, string>();
                pending[slot] = item ?? "";
                return;
            }
            v.Worn[slot] = item ?? "";
            Dress(v);
        }

        /// <summary>
        /// Hangs each worn slot's model on the body's skeleton, taking down
        /// whatever that slot showed before. Called from the worn event and
        /// from the model load, because either can arrive first.
        /// </summary>
        private void Dress(EntityView view)
        {
            view.One?.Undo();
            Dress(_assets, item => WornAsset(Defs, item), view.Model, view.Worn, view.WornDrawn, view.WornNodes);
            view.Look?.Finish(view);
        }

        /// <summary>
        /// A worn item's model id. Armor is an item (items.json names its
        /// asset); hair is not -- the `hair` slot's `hair.<style>` IS the
        /// manifest id (GDD "Faces and hair"), and `hair.none` has no file.
        /// A `skin`/`suit` slot's palette id (Phase 21) passes through as
        /// itself too: Dress tints with it instead of hanging anything.
        /// </summary>
        public static string WornAsset(Defs defs, string item) =>
            item != null && (item.StartsWith("hair.", StringComparison.Ordinal) || Palette.IsPaletteId(item)) ? item : defs.ItemAsset(item);

        /// <summary>
        /// The one dressing rule, shared with the local body (ViewModel).
        /// `asset` maps an item id to its model id (the local body is handed
        /// asset ids already and passes identity).
        /// </summary>
        public static void Dress(AssetRegistry assets, Func<string, string> asset, Node3D model, Dictionary<string, string> worn,
                                 Dictionary<string, string> drawn, Dictionary<string, Node3D> nodes, bool local = false,
                                 Func<string, bool> keep = null, uint layers = 0, Material material = null)
        {
            if (model == null) return;
            Skeleton3D skeleton = null;
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(model)) { skeleton = sk; break; }
            if (skeleton == null) return;
            string wearer = model.HasMeta("asset") ? (string)model.GetMeta("asset") : null;
            bool changed = false;
            foreach (var kv in worn)
            {
                drawn.TryGetValue(kv.Key, out string was);
                if (was == kv.Value) continue;
                // Phase 21: `skin` and `suit` are palette ids, not pieces:
                // they tint the body's own surfaces (an unknown id: no-op).
                if (Palette.IsTintSlot(kv.Key))
                {
                    drawn[kv.Key] = kv.Value;
                    assets.TintSlot(model, kv.Key, kv.Value);
                    continue;
                }
                changed = true;
                if (nodes.TryGetValue(kv.Key, out Node3D old)) { old.QueueFree(); nodes.Remove(kv.Key); }
                drawn[kv.Key] = kv.Value;
                if (string.IsNullOrEmpty(kv.Value)) continue;
                string cloth = asset(kv.Value), id = Piece(cloth, kv.Key, wearer);
                if (keep != null && !keep(id)) continue;   // recorded in `drawn`, not hung (first-person arms)
                // A piece built for this wearer's body ("armor.suit.scout@npc.grunt",
                // armor.py BODIES) when there is one; the player-build piece otherwise.
                if (wearer != null && assets.Has(id + "@" + wearer)) id = id + "@" + wearer;
                Node3D piece = assets.AttachSkinned(id, skeleton);
                if (piece == null) continue;
                if (kv.Key == "under") assets.Clothe(piece, cloth);
                if (model.HasMeta("build") && kv.Key is "chest" or "legs" or "back" or "feet" or "under")
                    BodyBuild.Parse((string)model.GetMeta("build")).Fit(piece, model);
                nodes[kv.Key] = piece;
                // The local body (GDD "First-person body, in the world")
                // draws what is worn on the chest, back, legs and feet
                // near-cut, casting nothing; helmet, hair (C165) and gloves
                // are shadows-only. Armor parts are meshes named
                // "<bone>__<part>" (armor.py): a suit's forearm and hand
                // parts (vambraces) are shadows-only too -- the first-person
                // arms carry the ones the eye sees -- while its plates and
                // pauldrons draw and dissolve near the eye.
                if (local)
                    foreach (GeometryInstance3D g in new List<GeometryInstance3D>(AssetRegistry.Descendants<GeometryInstance3D>(piece)))
                    {
                        string n = g.Name.ToString();
                        if (kv.Key == "under" ? n.StartsWith("torso") || n.StartsWith("legs") || n.StartsWith("feet")
                            : LocalDrawn(kv.Key) && !n.StartsWith("lowerarm") && !n.StartsWith("hand")) ViewModel.NearCutOverride(g, cap: n == "torso__under");
                        else g.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
                    }
                if (material != null) ViewModel.FpOverride(piece);
                if (layers != 0)
                {
                    AssetRegistry.SetLayers(piece, layers);
                    foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(piece))
                        g.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                }
            }
            if (changed) Cover(assets, asset, model, skeleton, drawn, nodes);
        }

        /// <summary>
        /// The model a worn item hangs. An undersuit's is one garment per player
        /// body ("undersuit@char.player") that takes its cloth from the item's own
        /// model; a body without one (NPCs) hangs nothing.
        /// </summary>
        private static string Piece(string asset, string slot, string wearer) => slot == "under" ? "undersuit@" + wearer : asset;

        /// <summary>The worn slots the local body draws (near-cut); the rest are shadows-only.</summary>
        public static bool LocalDrawn(string slot) => slot == "chest" || slot == "back" || slot == "legs" || slot == "feet";

        /// <summary>A worn piece that covers the arms ("arms/…" in its manifest `covers`).</summary>
        public static bool CoversArms(AssetRegistry assets, string asset) =>
            assets.OnArms(asset) || Array.Exists(assets.Covers(asset), c => c.StartsWith("arms/"));

        /// <summary>
        /// WoW's rule: the body is not drawn under what it wears. A worn
        /// piece's manifest row says which of the wearer's surfaces it covers
        /// ("body/suit"); those surfaces get a collapse shader. Recomputed
        /// from the whole worn set on every change, so taking a piece off
        /// uncovers exactly what nothing else still covers.
        /// </summary>
        private static void Cover(AssetRegistry assets, Func<string, string> asset, Node3D model, Skeleton3D skeleton,
                                  Dictionary<string, string> drawn, Dictionary<string, Node3D> nodes)
        {
            string wearer = model.HasMeta("asset") ? (string)model.GetMeta("asset") : null;
            if (wearer == null) return;
            var covered = new HashSet<string>();
            bool boots = false, sleeves = false;
            foreach (var (slot, item) in drawn)
                if (!string.IsNullOrEmpty(item))
                    foreach (string c in assets.Covers(Piece(asset(item), slot, wearer)))
                    {
                        covered.Add(c);
                        if (slot == "under") sleeves = true; else boots |= c == "legs/boot";
                    }
            // A boot covers the undersuit's sock as it covers the bare foot.
            if (nodes.TryGetValue("under", out Node3D under))
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(under))
                    if (mi.Name.ToString().StartsWith("feet__under")) mi.Visible = !boots;
            foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(model))
            {
                string[] names = assets.Surfaces(wearer, mi.Name);
                if (names == null || mi.Mesh == null) continue;
                if (mi.Name == "arms") Sleeve(mi, Array.IndexOf(names, "skin"), skeleton, sleeves);
                for (int i = 0; i < mi.Mesh.GetSurfaceCount() && i < names.Length; i++)
                {
                    // Remember what the surface drew with before it was ever
                    // hidden, and put exactly that back: null would fall back
                    // to the importer's material, not the shared one (or the
                    // first-person one) the registry and the view model set.
                    string key = "sa_base_" + i;
                    // Setting a meta to null DELETES it (imported pbr surfaces
                    // have no override), so "none" is stored as false.
                    if (!mi.HasMeta(key))
                    {
                        Material had = mi.GetSurfaceOverrideMaterial(i);
                        mi.SetMeta(key, had != null ? (Variant)had : false);
                    }
                    Variant v = mi.GetMeta(key);
                    var baseMat = v.VariantType == Variant.Type.Object ? v.As<Material>() : null;
                    mi.SetSurfaceOverrideMaterial(i, covered.Contains(mi.Name + "/" + names[i]) ? Hidden : baseMat);
                }
            }
        }

        /// <summary>
        /// Skin runs from the shoulder to the fingertips in one surface, so a
        /// sleeve cannot cover it whole: while an undersuit is worn the arm above
        /// the cuff (2 cm short of the wrist) is left out of the mesh.
        /// </summary>
        private static void Sleeve(MeshInstance3D mi, int skin, Skeleton3D sk, bool on)
        {
            const string key = "sa_bare_arms";
            if (skin < 0 || on == mi.HasMeta(key)) return;
            if (!on) { mi.Mesh = mi.GetMeta(key).As<Mesh>(); mi.RemoveMeta(key); return; }
            if (mi.Mesh is not ArrayMesh src) return;
            ArrayMesh sleeved = AssetRegistry.Cut(src, "sleeve", () => Sleeved(src, skin, sk));
            if (sleeved == null) return;
            mi.SetMeta(key, src);
            mi.Mesh = sleeved;
        }

        private static ArrayMesh Sleeved(ArrayMesh src, int skin, Skeleton3D sk)
        {
            var wrist = new Vector3[2]; var along = new Vector3[2];
            foreach (string finger in new[] { "middle_01_l", "middle_01_r" })
            {
                int m = Bone(sk, finger), h = m < 0 ? -1 : sk.GetBoneParent(m), e = h < 0 ? -1 : sk.GetBoneParent(h);
                if (e < 0) return null;
                Vector3 w = sk.GetBoneGlobalRest(h).Origin;
                int side = w.X > 0 ? 1 : 0;
                wrist[side] = w;
                along[side] = (w - sk.GetBoneGlobalRest(e).Origin).Normalized();
            }
            var cut = new ArrayMesh();
            for (int i = 0; i < src.GetSurfaceCount(); i++)
            {
                var a = src.SurfaceGetArrays(i);
                if (i == skin)
                {
                    var at = a[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    int[] ix = a[(int)Mesh.ArrayType.Index].AsInt32Array();
                    float Past(Vector3 p) { int s = p.X > 0 ? 1 : 0; return (p - wrist[s]).Dot(along[s]) + .02f; }
                    bool Hand(Vector3 p) => Past(p) > 0;
                    var left = new List<int>();
                    for (int t = 0; t + 2 < ix.Length; t += 3)
                        if (Hand(at[ix[t]]) || Hand(at[ix[t + 1]]) || Hand(at[ix[t + 2]])) left.AddRange(ix[t..(t + 3)]);
                    if (left.Count == 0) return null;
                    a[(int)Mesh.ArrayType.Index] = left.ToArray();
                    // A long triangle's far corner is up the forearm, outside the sleeve: down to the cuff with it, and in.
                    for (int v = 0; v < at.Length; v++)
                        if (Past(at[v]) is < 0 and var up)
                        {
                            int s = at[v].X > 0 ? 1 : 0;
                            Vector3 axis = wrist[s] + along[s] * (up - .02f);
                            at[v] = wrist[s] - along[s] * .02f + (at[v] - axis).LimitLength(.016f);
                        }
                    a[(int)Mesh.ArrayType.Vertex] = at;
                }
                cut.AddSurfaceFromArrays(src.SurfaceGetPrimitiveType(i), a);
                cut.SurfaceSetMaterial(i, src.SurfaceGetMaterial(i));
                cut.SurfaceSetName(i, src.SurfaceGetName(i));
                AssetRegistry.Keep(cut, i, a);
            }
            return cut;
        }

        /// <summary>Collapses a surface off-screen: cheaper than transparency, and casts no shadow.</summary>
        private static readonly ShaderMaterial Hidden = new ShaderMaterial
        {
            Shader = new Shader { Code = "shader_type spatial; void vertex() { POSITION = vec4(2.0, 2.0, 2.0, 1.0); }" },
        };

        /// <summary>Records an `equipped` event so a body can show its weapon.</summary>
        public void OnEquipped(uint id, string item)
        {
            if (!_views.TryGetValue(id, out var v)) { _pendingEquipped[id] = item; return; }
            EndEmote(v);
            v.EquippedItem = item;
            Equip(v);
        }

        /// <summary>
        /// Puts the equipped weapon in a body's right hand. Which model to
        /// hold is the SERVER's answer: items.json gives weapon.pulse an
        /// `asset`, exactly as entity defs do. Called from both the equip
        /// event and the model load because either can arrive first.
        /// A body that holds something lowers it first; Carry puts the next one there.
        /// </summary>
        private void Equip(EntityView view)
        {
            if (view.Model == null) return;
            bool same = view.HeldItem == view.InHand;
            if (view.Held != null && view.Anim != null && (same || view.Held.IsVisibleInTree()))
            {
                view.Anim.Armed = same && view.HeldItem != PryBar;
                view.SwapAt = same ? -1 : view.SwapAt >= 0 ? view.SwapAt : Clock.Now + ViewModel.SwapDown;
            }
            else if (!same) Take(view);
        }

        /// <summary>Every frame: the next weapon once the old one is down, and whether the one in the hand shows.</summary>
        private void Carry(EntityView view, bool show)
        {
            if (view.Tool != null && Clock.Now > view.WorkUntil) Work(view, "", 0);
            if (!show || view.Dead || view.Speed > CharacterAnim.WalkAt || view.Anim?.Move is { } m && m != Sim.Move.None) EndEmote(view);
            if (view.ReachAt >= 0 && Clock.Now >= view.ReachAt)
            {
                view.ReachAt = Clock.Now + 1.1;
                view.Anim?.Act("act_reach");
            }
            if (view.SwapAt >= 0 && Clock.Now >= view.SwapAt) Take(view);
            if (view.Held != null) view.Held.Visible = show && ++view.HeldFrames > 3;
        }

        /// <summary>How an item is held: a tool like a pistol, held to the work.</summary>
        private string HoldOf(string item) => item == PryBar ? "_melee" : item.StartsWith("tool.") ? "_pistol" : Defs.HoldSuffix(item);

        /// <summary>The weapon it should hold, in its hand now.</summary>
        private void Take(EntityView view)
        {
            view.SwapAt = -1;
            if (view.Held != null) { view.Held.QueueFree(); view.Held = null; }
            string item = view.HeldItem = view.InHand;
            if (view.Anim != null) { view.Anim.Armed = false; view.Anim.Class = HoldOf(item); }
            if (item == "") return;

            string asset = item == PryBar ? item : Defs.ItemAsset(item);
            if (string.IsNullOrEmpty(asset)) return;

            Hold(_assets, view.Model, asset, blade: item == PryBar || Defs.Item(item)?.Melee != null, holdClass: HoldOf(item), held: weapon =>
            {
                if (view.HeldItem != item) { weapon.QueueFree(); return; }   // another one since: this model took its time
                view.Held = weapon;
                view.HeldFrames = 0;
                weapon.Visible = false;
                // The bar lies along its own X; a fist holds a blade along Z. Its chisel end strikes.
                if (item == PryBar && AssetRegistry.FindNode(weapon, "grip") is Node3D end) end.Basis = new Basis(Vector3.Forward, Vector3.Up, Vector3.Right);
                if (view.Anim != null) view.Anim.Armed = item != PryBar;
            });
        }

        /// <summary>
        /// Hangs `asset` in `model`'s right hand, barrel down the forearm,
        /// grip in the palm. Shared with the character panel's doll.
        /// </summary>
        /// `holdClass` is the item's hold suffix (Defs.HoldSuffix: "", "_pistol",
        /// "_melee", "_melee2h"); null guesses it from the weapon's nodes.
        public static void Hold(AssetRegistry assets, Node3D model, string asset, Action<Node3D> held, bool blade = false, string holdClass = null)
        {
            Node3D hand = AssetRegistry.FindNode(model, "hand.r");
            if (hand == null) return;

            assets.Attach(asset, hand, weapon =>
            {
                held?.Invoke(weapon);

                // Point the barrel down the forearm -- two frames from now.
                // The mount is a BoneAttachment3D, and it is not posed until
                // the skeleton has updated; aligned at attach time the barrel
                // landed wherever the unposed mount happened to be (up, once).
                weapon.AddChild(new AlignToForearm { Weapon = weapon, Hand = hand, Model = model, Blade = blade, HoldClass = AlignToForearm.HoldOf(holdClass) });

                // Undo the body's scale: `hand.r` lives inside the model, under
                // the wrapper that fits the character to 1.8 m, and a child
                // inherits that. The mount's POSITION should scale with the
                // body; only the weapon's own size should not.
                float s = hand.GlobalBasis.Scale.X;
                if (s > 1e-4f) weapon.Scale = Vector3.One / s;
                // A held weapon casts no shadow: under a low sun its sights and
                // rail threw long thin wedges back along the receiver, which
                // read as broken geometry. It still receives the body's shadow.
                foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(weapon))
                    g.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                // Line the weapon's `grip` node up with the hand rather than
                // its origin (art/README.md puts `grip` where the hand holds
                // it; the model's origin is its centre). In WORLD space: the
                // holder has just been counter-scaled, so its local offset is
                // in neither the hand's units nor the weapon's.
                Node3D grip = AssetRegistry.FindNode(weapon, "grip");
                if (grip != null)
                    weapon.GlobalPosition += hand.GlobalPosition - grip.GlobalPosition;
            });
        }

        /// <summary>
        /// The right fist's blade frame, world: (blade, knuckles). The blade
        /// leaves the thumb side along the knuckle row (index_01 - pinky_01,
        /// square to the knuckles), the edge faces the knuckles (middle_01 -
        /// hand). art/tools/bpy/human.py blade_frame authors every melee clip
        /// against exactly this; null without those bones.
        /// </summary>
        internal static (Vector3 blade, Vector3 edge)? BladeFrame(Node3D model)
        {
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(model))
            {
                // The hand is the middle finger's parent: Godot renames the
                // `hand_r` bone itself (it clashes with the `hand.r` mount).
                int m = Bone(sk, "middle_01_r"), i = Bone(sk, "index_01_r"), p = Bone(sk, "pinky_01_r");
                int h = m < 0 ? -1 : sk.GetBoneParent(m);
                if (h < 0 || i < 0 || p < 0) continue;
                Vector3 P(int b) => sk.GlobalTransform * sk.GetBoneGlobalPose(b).Origin;
                Vector3 k = (P(m) - P(h)).Normalized();
                Vector3 row = P(i) - P(p);
                Vector3 a = (row - k * row.Dot(k)).Normalized();
                if (a.LengthSquared() < 0.5f || k.LengthSquared() < 0.5f) return null;
                return (a, k);
            }
            return null;
        }

        /// <summary>
        /// A bone by name, or -1. A second instance of a model (the doll, the
        /// FP arms) gets its bones suffixed `_2` by the importer.
        /// </summary>
        internal static int Bone(Skeleton3D sk, string name)
        {
            for (int b = 0; b < sk.GetBoneCount(); b++)
            {
                string n = sk.GetBoneName(b);
                if (n == name || n.StartsWith(name + "_") && n.Substring(name.Length + 1).All(c => char.IsDigit(c) || c == '_')) return b;
            }
            return -1;
        }

        /// <summary>The right elbow in world space: the forearm bone's origin, or null without a skeleton.</summary>
        internal static Vector3? ElbowOf(Node3D model)
        {
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(model))
                for (int i = 0; i < sk.GetBoneCount(); i++)
                    if (sk.GetBoneName(i) is var n && (n.StartsWith("forearm.r") || n.StartsWith("forearm_r") || n.StartsWith("lowerarm_r")))
                        return sk.GlobalTransform * sk.GetBoneGlobalPose(i).Origin;
            return null;
        }

        /// <summary>
        /// Our own body stands where we do, whole, for a camera outside it (an
        /// emote). Every frame after Render, which hides it again; false: it is
        /// not there yet, or its gesture is over.
        /// </summary>
        public bool ShowSelf(uint id, Vec3 pos, Vec3 facing)
        {
            if (!_views.TryGetValue(id, out var me))
            {
                if (!_pendingTypes.ContainsKey(id)) return false;
                _views[id] = me = Create(id);
            }
            if (me.Root == null || me.Model == null || me.Anim == null) return true;
            Place(me.Root, pos, facing);
            me.Root.Visible = me.Model.Visible = true;
            if (AssetRegistry.FindNode(me.Model, "head") is GeometryInstance3D head) head.Visible = true;
            me.HeadHiddenOn = null;
            foreach (string slot in HeadSlots) if (me.WornNodes.TryGetValue(slot, out Node3D piece)) piece.Visible = true;
            DriveLocal(me, 0f, false, false);
            return true;
        }

        /// <summary>Whether a body shows a gesture now.</summary>
        public bool Emotes(uint id) => _views.TryGetValue(id, out var v) && v.Anim != null && v.Anim.Work.StartsWith("emote_");

        /// <summary>
        /// Places every entity at the interpolated pose, skipping
        /// <paramref name="selfId"/> — the local body is predicted, never
        /// interpolated, or it would lag its own input by interp_delay.
        /// </summary>
        public void Render(SnapshotTimeline timeline, uint selfId, Camera3D eye = null)
        {
            Vector3 from = eye?.GlobalPosition ?? Vector3.Zero, ahead = eye != null ? -eye.GlobalBasis.Z : Vector3.Zero;
            _seen = eye == null ? -1 : Mathf.Cos(Mathf.Min(Mathf.Pi, SeenAngle(eye) + Mathf.DegToRad(12)));
            float zoom = eye == null ? 1 : Mathf.Clamp(Mathf.Tan(Mathf.DegToRad(37.5f)) / Mathf.Tan(Mathf.DegToRad(eye.Fov / 2)), 1, 3);
            foreach (uint gone in _leaving) Forget(gone);
            _leaving.Clear();
            _seated.Clear();
            double now = Clock.Now;
            float dt = (float)Clock.Dt;
            foreach (var kv in timeline.Interpolate(now))
            {
                uint id = kv.Key;
                // Our own body is predicted, never drawn from snapshots --
                // except seated, where it sits in the seat like anyone else's
                // (headless, under our camera: PlaceSeated).
                if (id == selfId && kv.Value.ParentId == 0)
                {
                    if (_views.TryGetValue(id, out var me))
                    {
                        if (me.Root != null) me.Root.Visible = false;
                        me.ParentId = 0; // else we would still sit where we got out (SeatedIn)
                        me.Seat = 0;
                    }
                    continue;
                }

                if (!_views.TryGetValue(id, out var view))
                {
                    // Rows are drawn interp_delay behind, so a despawned id
                    // stays in the buffer ~100 ms after OnDespawn forgot it.
                    // Recreating it then made a typeless view -- the loot-crate
                    // fallback -- that nothing ever despawned again: crates
                    // left where every grenade burst, round landed or player
                    // left. A spawn always precedes an entity's rows, so no
                    // known type means it is already gone.
                    if (!_pendingTypes.ContainsKey(id)) continue;
                    if (!MayMake(id)) continue;
                    view = Create(id);
                    _views[id] = view;
                }

                // Seated bodies are posed in their seat by PlaceSeated, once
                // the vehicles have moved this frame (playtest 2026-10-02: the
                // old rule drew no seated body at all, after one that drew it
                // standing on the roof).
                view.ParentId = kv.Value.ParentId;
                view.Seat = kv.Value.Seat;
                view.IsSelf = id == selfId;
                if (kv.Value.ParentId != 0)
                {
                    view.Health = kv.Value.Health;
                    view.Dead = kv.Value.Dead;
                    view.Read?.Invoke();
                    view.Read = null;
                    view.Far = view.Still = view.Placed = false;
                    view.Root.ProcessMode = Node.ProcessModeEnum.Inherit;
                    if (view.Anim != null) view.Anim.ByHand = false;
                    view.One?.Near();
                    _seated.Add(view);
                    continue;
                }

                view.Health = kv.Value.Health;
                if (kv.Value.Health > view.MaxHealth) view.MaxHealth = kv.Value.Health;
                view.Dead = kv.Value.Dead;
                view.Cruising = view.Type == EntityType.Ship && (kv.Value.Activity & EntityFlags.Cruising) != 0;
                view.EnginesOff = view.Type == EntityType.Ship && kv.Value.EnginesOff;
                view.Charging = view.Type == EntityType.Ship && (kv.Value.Activity & EntityFlags.Charging) != 0;
                // A ship pitches and rolls, a rover leans with the ground: as the
                // server says. Stood upright, a ship with its nose straight up
                // has no heading, and spins round its passengers (#352).
                if (view.Type is EntityType.Ship or EntityType.Vehicle)
                    view.Root.GlobalTransform = new Transform3D(Frame.Lies(kv.Value.Rot), Frame.Draw(kv.Value.Pos));
                else if (Standing(kv.Value.Pos, DragFacing(id, kv.Value, timeline)) is not { } stand) { Place(view.Root, kv.Value.Pos, Vec3.Zero); view.Placed = false; view.Grown = 1; }
                else if (!view.Placed || stand != view.Stands)
                {
                    // Each of the thirty things a person wears is told when they move.
                    view.Root.GlobalTransform = view.Stands = stand;
                    view.Placed = true;
                    view.Grown = 1;
                }
                if (eye == null) { view.Read?.Invoke(); view.Read = null; }
                else if (!InRange(view, from, ahead, zoom, dt)) continue;
                if (view.CorpseSource != 0)
                {
                    // Let the victim finish falling before revealing the stationary loot model.
                    view.Root.Visible = !_views.TryGetValue(view.CorpseSource, out var victim)
                        || !victim.Dead || !victim.Root.Visible || victim.Root.Position.DistanceTo(view.Root.Position) > 1;
                    continue;
                }
                if (view.Type == EntityType.Structure && UI.DeliverRules.IsSite(view.Def)) DrawGhost(view);
                if (view.Type == EntityType.Node)
                {
                    // GDD "Nodes": depleted draws the same model at 0.6 in the
                    // depleted tint; a node never dies, so this is the whole rule.
                    bool dep = view.Depleted;
                    float grown = dep ? 0.6f : 1f;
                    if (grown != view.Grown) view.Root.Scale = Vector3.One * (view.Grown = grown);
                    if (dep != view.DepletedDrawn)
                    {
                        // Seen going empty: the prompt counts the respawn down from here.
                        view.DepletedAt = dep && view.Root.Visible ? Clock.Now : -1;
                        view.DepletedDrawn = dep;
                        foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(view.Root))
                            g.Transparency = dep ? 0.45f : 0f;
                        if (view.Label == "node.ore.copper" && view.Model != null && _assets.Has("review.spent.0"))
                        {
                            if (dep && view.SpentOre == null)
                                _assets.Attach("review.spent.0", view.Root, m =>
                                {
                                    view.SpentOre = m;
                                    m.Scale = Vector3.One / .6f;
                                });
                            if (view.SpentOre != null)
                            {
                                view.Model.Visible = !dep;
                                view.SpentOre.Visible = dep;
                                foreach (var g in AssetRegistry.Descendants<GeometryInstance3D>(view.SpentOre))
                                    g.Transparency = 0;
                            }
                        }
                    }
                    continue;
                }

                // Speed as DRAWN, smoothed. A snapshot arrives every few
                // frames and the pose between them is interpolated, so the
                // raw per-frame delta is spiky enough to flicker a body
                // between idle and walk while it moves steadily.
                Vector3 drawn = view.Root.GlobalPosition;
                float distance = view.HasLastDrawn ? drawn.DistanceTo(view.LastDrawn) : 0;
                if (view.HasLastDrawn && dt > 1e-5f)
                {
                    float instant = distance / dt;
                    if (view.Type == EntityType.Player)   // over the ground: a jump straight up is no walk
                    {
                        Vector3 way = drawn - view.LastDrawn, up = view.Root.GlobalBasis.Y.Normalized();
                        instant = (way - up * way.Dot(up)).Length() / dt;
                    }
                    view.Speed = Mathf.Lerp(view.Speed, instant, 0.25f);
                    view.Move = view.Move.Lerp((drawn - view.LastDrawn) / dt, 0.25f);
                }
                view.LastDrawn = drawn;
                view.HasLastDrawn = true;
                bool downed = view.Downed && !view.Dead && view.Anim != null && view.Anim.HasDownedClips;
                if (view.Anim != null)
                {
                    if (view.Type == EntityType.Player)
                    {
                        view.Anim.Move = kv.Value.Move;
                        (view.Anim.Incap, view.Anim.Held, view.Anim.Dragging) = (kv.Value.Incap, kv.Value.Held, _drags.ContainsKey(id));
                        view.Anim.Air(kv.Value.Air ? view.Move.Dot(view.Root.GlobalBasis.Y) : null);
                    }
                    view.Anim.Pitch = Mathf.RadToDeg(kv.Value.Pitch);
                    float was = view.Anim.Water;
                    view.Anim.Water = Sfx?.Terrain is { } ground ? (float)ground.Under(Frame.Where(drawn)) : 0f;
                    if (was is >= 0f and <= .2f && view.Anim.Water > Sim.Water.DashDepth) Sfx.SplashAt(drawn);
                }
                bool swims = view.Anim?.Swims == true;
                if (view.Motion != null && !view.Dead && !view.RigDead && !downed && !swims)
                {
                    view.OwedWay += distance;
                    if (eye == null || view.Due && !view.Still)
                    {
                        view.Motion.Advance(view.OwedWay, view.Speed, eye == null ? dt : view.Owed, kv.Value.Activity);
                        view.Owed = view.OwedWay = 0;
                    }
                    else if (view.Still) view.Owed = view.OwedWay = 0;
                }
                else view.Anim?.Drive(view.Speed, view.Dead || (view.RigDead && !downed), downed, view.Move);
                Carry(view, !downed && !swims && !_drags.ContainsKey(id));
                if (view.Anim != null && !view.Dead && view.Speed > 0.5f && Sfx != null && !(view.Type == EntityType.Player && kv.Value.Move > Sim.Move.Crouch))
                {
                    view.StepDist += view.Speed * dt;
                    if (view.StepDist > (view.Speed > CharacterAnim.SprintAt ? 1.0f : 0.75f))
                    {
                        view.StepDist = 0;
                        if (view.Anim.Water > .1f) Sfx.WadeAt(drawn, swims);
                        else Sfx.StepAt(drawn, (int)(view.Id + (uint)(drawn.X * 10)));
                    }
                }

                // Dying is allowed to take as long as the death clip, and not
                // one second longer: the server does not despawn a dead NPC
                // promptly, and a body left up indefinitely is a corpse
                // standing in the camp forever.
                if (kv.Value.Dead && view.DiedAt < 0) view.DiedAt = now;
                if (!kv.Value.Dead) view.DiedAt = -1;

                float linger = view.Anim?.DeathLength ?? 0f;
                bool stillDying = view.DiedAt >= 0 && now - view.DiedAt < linger;
                view.Root.Visible = !kv.Value.Dead || stillDying;
            }
        }

        /// <summary>
        /// How far off each kind is drawn, m: a planet's towns hold hundreds of
        /// people, and all of them are sent. At 500 m a person is three pixels
        /// tall. 0: at any distance.
        /// </summary>
        internal static float Range(ushort type) => type switch
        {
            EntityType.Npc or EntityType.Player => 500,
            EntityType.Node => 400,
            EntityType.Loot => 250,
            _ => 0,
        };

        /// <summary>Reads one model of those in range at the arrival; false when there are none left.</summary>
        internal bool ReadNear(Snapshot snapshot, Camera3D eye)
        {
            foreach (var row in snapshot.Entities)
            {
                if (row.ParentId != 0 || !_views.TryGetValue(row.Id, out var view) || view.Read == null) continue;
                Vector3 at = Frame.Draw(new Vec3(row.PosX, row.PosY, row.PosZ));
                if (at.DistanceTo(eye.GlobalPosition) > Range(view.Type)) continue;
                System.Action read = view.Read;
                view.Read = null;
                read();
                return true;
            }
            return false;
        }

        /// <summary>
        /// A dressed person is some forty things to draw. Each is left out from
        /// where it is under two pixels, and casts no shadow from where that is small.
        /// </summary>
        private static void Thin(EntityView view, float d, float zoom)
        {
            int step = d < 25 ? 0 : d < 50 ? 1 : d < 90 ? 2 : 3;
            int look = Mathf.RoundToInt(zoom * 2);
            int now = step + look * 10 + view.WornNodes.Count * 200 + (view.Held != null ? 100 : 0); // again when it puts something on
            if (now == view.Thin) return;
            view.Thin = now;
            view.Mirrors = AssetRegistry.Descendants<BoneMirror>(view.Root).ToArray();
            // From 50 m nobody sees how a wrist turns or how a hand lies on a rifle.
            foreach (SkeletonModifier3D m in view.Idle) if (GodotObject.IsInstanceValid(m)) m.Active = true;
            view.Idle.Clear();
            if (step >= 2)
                foreach (SkeletonModifier3D m in AssetRegistry.Descendants<SkeletonModifier3D>(view.Root))
                    if (m.Active && m is ArmTwist or HandIk or ThirdPersonHold) { m.Active = false; view.Idle.Add(m); }
            foreach (MeshInstance3D part in AssetRegistry.Descendants<MeshInstance3D>(view.Root))
            {
                if (part.Mesh == null || view.One?.Whole(part) == true) continue;
                Vector3 box = part.Mesh.GetAabb().Size;
                float size = box[(int)box.MaxAxisIndex()] * part.Scale.X;
                if (!part.HasMeta(OwnShadow)) part.SetMeta(OwnShadow, (int)part.CastShadow);
                part.VisibilityRangeEnd = Mathf.Max(25, size * 450) * look / 2;
                part.CastShadow = view.One is { Casts: true } one && one.Has(part) ? GeometryInstance3D.ShadowCastingSetting.Off : step == 0 || step < 3 && size >= .15f * step
                    ? (GeometryInstance3D.ShadowCastingSetting)(int)part.GetMeta(OwnShadow) : GeometryInstance3D.ShadowCastingSetting.Off;
            }
        }

        private static readonly StringName OwnShadow = "sa_shadow"; // how a part casts by itself
        private static ulong _readAt;
        private static float _seen; // the cosine of how far off the middle of the view somebody may stand and still be seen, with room for a step

        /// <summary>From the middle of the view to its corner.</summary>
        private static float SeenAngle(Camera3D eye)
        {
            Vector2 size = eye.GetViewport()?.GetVisibleRect().Size ?? new Vector2(16, 9);
            float high = Mathf.Tan(Mathf.DegToRad(eye.Fov / 2)), wide = high * size.X / Mathf.Max(1, size.Y);
            return Mathf.Atan(Mathf.Sqrt(high * high + wide * wide));
        }

        /// <summary>
        /// Reads a view's model the first time it is in range, and hides and
        /// stops it out of range. Someone behind the eye keeps still, and
        /// someone far off moves in fewer steps. False: nothing more to draw.
        /// </summary>
        private static bool InRange(EntityView view, Vector3 from, Vector3 ahead, float zoom, float dt)
        {
            float range = Range(view.Type) * zoom;
            Vector3 to = view.Root.GlobalPosition - from;
            float d = to.Length();
            bool far = range > 0 && d > (view.Far ? range : range * 1.1f);
            if (far != view.Far || (far && view.Root.Visible))
            {
                view.Far = far;
                view.Root.Visible = !far;
                view.HasLastDrawn = false;
            }
            if (!far && view.Read != null)
            {
                // One a frame: a town comes into sight all at once.
                if (Engine.GetProcessFrames() == _readAt) return false;
                _readAt = Engine.GetProcessFrames();
                System.Action read = view.Read;
                view.Read = null;
                read();
            }
            if (view.Type is not (EntityType.Npc or EntityType.Player)) return !far;
            bool still = view.Still = far || (d > 12 && to.Dot(ahead) < d * _seen);
            var mode = still ? Node.ProcessModeEnum.Disabled : Node.ProcessModeEnum.Inherit;
            if (view.Root.ProcessMode != mode) view.Root.ProcessMode = mode;
            if (!far && view.Model != null)
            {
                OneBody.Step(view, d / zoom, d / zoom < 90 ? 0 : 3);
                Thin(view, d / zoom, zoom);
            }
            if (still) return !far;
            view.Owed += dt;
            float near = d / zoom, every = near < 25 ? 0 : near < 70 ? 1 / 31f : near < 160 ? 1 / 16f : 1 / 9f;
            bool was = view.Due;
            view.Due = view.Owed >= every;
            foreach (BoneMirror m in view.Mirrors) m.Due = view.Due || was; // its clothes may be a frame later
            if (view.Anim != null)
            {
                view.Anim.ByHand = every > 0 && view.Motion == null;
                if (every > 0 && view.Due && view.Motion == null) view.Anim.Advance(view.Owed);
            }
            if (view.Due && view.Motion == null) view.Owed = 0;
            return !far;
        }

        /// <summary>The way a body is drawn to face: to the one it drags, whose shoulders are in its hands, wherever its eyes are.</summary>
        private Vec3 DragFacing(uint id, in Pose pose, SnapshotTimeline timeline)
        {
            if (!_drags.TryGetValue(id, out uint held) || !timeline.TryPose(held, out Pose body)) return pose.Facing;
            Vec3 to = (body.Pos - pose.Pos).RejectFrom(pose.Pos.Normalized());
            return to.Length > 0.2 ? to : pose.Facing;
        }

        private readonly List<EntityView> _seated = new List<EntityView>();

        /// <summary>A ghost part's alpha.</summary>
        public const float GhostAlpha = 0.35f;

        /// <summary>
        /// Phase 24: a building site draws its building as a GHOST. Every
        /// mesh goes see-through except the parts already "built": the
        /// prop's top-level `pad`, `gantry`, `beacon` turn solid by thirds
        /// of the site's pct (DeliverRules.SolidParts). A mesh under none of
        /// them stays a ghost until the site becomes the building; a mesh
        /// named `ink`/`outline` (an inverted-hull outline) stays as drawn.
        /// Translucent material COPIES (GhostMaterials): the shared materials
        /// are never touched, so the real dock beside a site draws normally.
        /// Set once per change of the solid count.
        /// </summary>
        public static int DrawGhost(EntityView view)
        {
            if (view?.Model == null) return 0;
            int solid = UI.DeliverRules.SolidParts(view.SitePct);
            if (solid == view.GhostDrawn) return 0;
            view.GhostDrawn = solid;
            int ghosts = 0;
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(view.Model))
            {
                var (part, ink) = GhostPart(g, view.Model);
                bool see = !ink && (part < 0 || part >= solid);
                if (g is MeshInstance3D mi) GhostMaterials(mi, see);
                if (see) ghosts++;
            }
            return ghosts;
        }

        private static readonly Dictionary<Material, Material> GhostCopies = new Dictionary<Material, Material>();

        /// <summary>
        /// One mesh as a ghost or as built. A ghost surface draws a cached
        /// translucent COPY of its material (alpha × GhostAlpha, emission off:
        /// the beacon's lamp lights when its third is built, not while it is a
        /// ghost); built puts back the surface's own override (remembered in
        /// `sa_ghost_src_i`, false = none). Copies, never the source changed
        /// in place: the materials are shared with every other dock and prop.
        /// Per-instance GeometryInstance3D.Transparency was tried first and
        /// draws OPAQUE under gl_compatibility (the p24 ghost shot).
        /// </summary>
        public static void GhostMaterials(MeshInstance3D mi, bool ghost)
        {
            if (mi.Mesh == null) return;
            for (int i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
            {
                string key = "sa_ghost_src_" + i;
                if (!mi.HasMeta(key))
                {
                    Material own = mi.GetSurfaceOverrideMaterial(i);
                    mi.SetMeta(key, own != null ? (Variant)own : false);
                }
                Variant v = mi.GetMeta(key);
                Material src = v.VariantType == Variant.Type.Object ? v.As<Material>() : null;
                if (!ghost) { mi.SetSurfaceOverrideMaterial(i, src); continue; }
                Material active = src ?? mi.Mesh.SurfaceGetMaterial(i);
                Material copy = GhostOf(active);
                if (copy != null) mi.SetSurfaceOverrideMaterial(i, copy);
            }
        }

        /// <summary>The translucent copy of a material (cached); null for one with no albedo to fade.</summary>
        public static Material GhostOf(Material src)
        {
            if (src is not BaseMaterial3D bm) return null;
            if (GhostCopies.TryGetValue(bm, out Material m)) return m;
            var dup = (BaseMaterial3D)bm.Duplicate();
            dup.Transparency = BaseMaterial3D.TransparencyEnum.Alpha;
            Color c = bm.AlbedoColor;
            dup.AlbedoColor = new Color(c.R, c.G, c.B, c.A * GhostAlpha);
            dup.EmissionEnabled = false;
            dup.CullMode = BaseMaterial3D.CullModeEnum.Disabled;
            dup.SetMeta("sa_ghost", true);
            GhostCopies[bm] = dup;
            return dup;
        }

        /// <summary>Which of DeliverRules.Parts a mesh sits under (-1: none), and whether it is an outline.</summary>
        public static (int part, bool ink) GhostPart(Node n, Node model)
        {
            int part = -1;
            bool ink = false;
            for (Node at = n; at != null && at != model; at = at.GetParent())
            {
                string key = AssetRegistry.NameKey(at.Name);
                if (key.StartsWith("ink") || key.Contains("outline")) ink = true;
                if (part < 0) part = PartIndex(key);
            }
            return (part, ink);
        }

        /// <summary>`pad` / `pad001` / `Pad` → 0, `gantry` → 1, `beacon` → 2; else -1.</summary>
        public static int PartIndex(string key)
        {
            for (int i = 0; i < UI.DeliverRules.Parts.Length; i++)
            {
                string p = UI.DeliverRules.Parts[i];
                if (key == p) return i;
                if (key.StartsWith(p) && key.Length > p.Length && char.IsDigit(key[p.Length])) return i;
            }
            return -1;
        }

        /// <summary>
        /// How far a seated body's eye sits under a standing one (art
        /// tools/bpy/human.py SIT_DROP): the sit clips drop the whole body
        /// this much, and the seat's eye mount is where the seated eye goes.
        /// </summary>
        internal const float SitDrop = 0.45f;

        /// <summary>
        /// A remote body whose standing axis (feet to head, 1.8 m) comes
        /// closer than this to the camera is not drawn, so the view never
        /// shows the inside of a mesh (playtest 2026-12-20: a reviver's camera
        /// at 0.8 m over a body). Bodies touching (2 x 0.35 m) stay drawn.
        /// </summary>
        public const float NearHide = 0.6f;
        public const float BodyAxis = 1.8f;

        /// <summary>The near-hide rule: the camera within NearHide of the segment feet..feet+up*BodyAxis.</summary>
        public static bool TooNearCamera(Vector3 cam, Vector3 feet, Vector3 up)
        {
            float t = Mathf.Clamp((cam - feet).Dot(up), 0f, BodyAxis);
            return cam.DistanceTo(feet + up * t) < NearHide;
        }

        /// <summary>Everything drawn moved by this much (Boot.MoveOrigin), and nobody walked.</summary>
        public void Moved(Vector3 by)
        {
            foreach (EntityView v in _views.Values) v.LastDrawn += by;
        }

        /// <summary>Hides (shows again) the model of every on-foot remote player or NPC by TooNearCamera. Call once the camera is placed.</summary>
        public void HideNearCamera(Vector3 cam, uint selfId)
        {
            foreach (EntityView v in _views.Values)
            {
                if (v.Id == selfId || v.Model == null || v.Root == null || (v.Type != EntityType.Player && v.Type != EntityType.Npc)) continue;
                // Nobody further off than a few steps is asked twice.
                if (!v.Hid && v.Placed && v.Stands.Origin.DistanceSquaredTo(cam) > 16) continue;
                bool hide = v.Hid = v.ParentId == 0 && v.Root.Visible
                    && TooNearCamera(cam, v.Root.GlobalPosition, v.Root.GlobalBasis.Y.Normalized());
                if (v.Model.Visible == hide) v.Model.Visible = !hide;
            }
        }

        /// <summary>
        /// Puts every seated body (Render's list) in its seat: its eye on the
        /// seat's eye mount, facing the vehicle's way, playing `sit_drive`
        /// at a wheel or a stick, `sit_armed` with a gun in hand, `sit` else.
        /// Call after the vehicles are placed for the frame -- Boot moves the
        /// one you drive itself -- or a seated body trails its seat by a
        /// frame at speed. Your own seated body drops its head (the camera
        /// is in it) and gives way to the first-person arms when armed.
        /// </summary>
        public void PlaceSeated()
        {
            foreach (EntityView view in _seated)
            {
                if (view.Root == null) continue;
                if (!_views.TryGetValue(view.ParentId, out var veh) || veh.Model == null) { view.Root.Visible = false; continue; }
                bool rover = veh.Type == EntityType.Vehicle;
                string mountName = rover ? (view.Seat == 1 ? "seat.driver" : "seat.passenger.0")
                                         : (view.Seat == 1 ? "seat.pilot" : view.Seat == 2 ? "seat.passenger.0" : "seat.passenger.1");
                Node3D mount = AssetRegistry.FindNode(veh.Model, mountName);
                VehicleDef.SeatDef seat = null;
                if (mount == null && Defs.Vehicle(veh.Label) is VehicleDef row && view.Seat <= row.Seats.Count) seat = row.Seats[view.Seat - 1];
                if (mount == null && seat == null) { view.Root.Visible = false; continue; }

                string clip = view.Seat == 1 ? "sit_drive" : view.Held != null && rover ? "sit_armed" : "sit";
                // Our own gunner sees the first-person arms instead.
                bool show = !(view.IsSelf && clip == "sit_armed");
                view.Root.Visible = show && !view.Dead;
                if (!view.Root.Visible) continue;

                Basis b = veh.Root.GlobalBasis.Orthonormalized();
                view.Root.GlobalTransform = seat != null ? veh.Root.GlobalTransform * InSeat(seat)
                    : new Transform3D(b, mount.GlobalPosition - b.Y * (FpsController.EyeHeight - SitDrop));
                view.Anim?.Sit(clip);
                Carry(view, clip == "sit_armed");
                if (view.IsSelf) HideOwnHead(view);
            }
        }

        /// <summary>Further than this from the eye a vehicle is drawn as the simulation has it, m.</summary>
        private const float StanceDist = 120;

        /// <summary>
        /// Stands the axles of every ground vehicle near eye on the decks and ramps
        /// under them (VehicleStance), but not the one we drive: Boot does that one.
        /// Call between Render and PlaceSeated.
        /// </summary>
        public void StandVehicles(Vector3 eye, uint driven, TerrainField ground, Sim.Collider[][] solid)
        {
            foreach (EntityView view in _views.Values)
                if (view.Type == EntityType.Vehicle && view.Id != driven && view.Root is { Visible: true } root && root.GlobalPosition.DistanceSquaredTo(eye) < StanceDist * StanceDist)
                {
                    root.GlobalTransform = Stood(view, Frame.Where(root.GlobalPosition), Frame.Attitude(root.GlobalBasis), ground, solid);
                }
        }

        /// <summary>Where the vehicle that is at pos, q is drawn.</summary>
        internal static Transform3D Stood(EntityView view, Vec3 pos, Quat q, TerrainField ground, Sim.Collider[][] solid)
        {
            if (view.Type == EntityType.Vehicle && view.Wheels is VehicleWheels w && w.Model == view.Model && ground != null)
                (pos, q) = w.Stance.Stand(pos, q, w.Front, w.Rear, ground, solid, Clock.Dt);
            return new Transform3D(Frame.Lies(q), Frame.Draw(pos));
        }

        /// <summary>What the dashboard of the vehicle we sit in shows beyond the vehicle itself; Boot fills it.</summary>
        public DashFeed Dash = new DashFeed { Speed = double.NaN, Marker = "" };

        /// <summary>What plays the vehicles' motors; null is silence.</summary>
        public Sfx Sound;

        /// <summary>Rolls and steers every vehicle's wheels, works its cockpit and runs its motor. Like PlaceSeated, and after it: when the vehicles and their drivers are placed for the frame.</summary>
        public void TurnWheels()
        {
            foreach (EntityView view in _views.Values)
            {
                if (view.Type != EntityType.Vehicle || view.Model == null || view.Root == null) continue;
                if (view.Wheels?.Model != view.Model) view.Wheels = new VehicleWheels(view.Model);
                view.Wheels.Step(view.Root.GlobalTransform, Clock.Dt);
                if (view.Load?.Model != view.Model) view.Load = new VehicleLoad(view.Model, _assets);
                view.Load.Show(_loads.GetValueOrDefault(view.Id));
                if (view.Cockpit?.Model != view.Model) view.Cockpit = new Cockpit(view.Model, view.Label, _assets);
                Node3D driver = null;
                bool ours = false, driven = false;
                foreach (EntityView body in _seated)
                {
                    if (body.ParentId != view.Id) continue;
                    ours |= body.IsSelf;
                    driven |= body.Seat == 1;
                    if (body.Seat == 1 && body.Root != null && body.Root.Visible) driver = body.Model;
                }
                (view.Motor ??= new VehicleSound(view.Label)).Step(Sound, view.Root, view.Wheels.Motion.Speed, driven, ours, Clock.Dt);
                if (!view.Cockpit.Ready) continue;
                view.Cockpit.Step(view.Wheels.Motion.Steer, driver);
                view.Cockpit.Show(view, view.Wheels.Motion, Dash, ours, Defs?.Vehicle(view.Label)?.Drive.Vmax ?? Sim.DriveRules.VmaxDrive);
            }
        }

        /// <summary>Where a body sits that has its eye at the seat's, in the vehicle's frame.</summary>
        internal static Transform3D InSeat(VehicleDef.SeatDef seat) => new(
            new Basis(Vector3.Up, Mathf.DegToRad((float)seat.Yaw)),
            new Vector3((float)seat.Eye[0], (float)seat.Eye[1] - (FpsController.EyeHeight - SitDrop), (float)seat.Eye[2]));

        /// <summary>
        /// The camera sits inside our own seated head, so the head mesh and
        /// whatever rides it -- the helmet and the hair -- must not draw
        /// (playtest 2026-10-06: the visor's inside and the hair filled the
        /// view at the wheel). Every frame: a Dress re-hangs a piece visible,
        /// and a body swap brings a new head.
        /// </summary>
        private static void HideOwnHead(EntityView view)
        {
            if (view.Model != null && view.HeadHiddenOn != view.Model)
            {
                view.HeadHiddenOn = view.Model;
                if (AssetRegistry.FindNode(view.Model, "head") is GeometryInstance3D head) head.Visible = false;
            }
            foreach (string slot in HeadSlots)
                if (view.WornNodes.TryGetValue(slot, out Node3D piece) && piece.Visible)
                {
                    piece.Visible = false;
                    GD.Print($"seated: hid own {slot} ({view.WornDrawn.GetValueOrDefault(slot)})");
                }
        }

        /// <summary>The worn slots that ride the head bone: the helmet and the hair.</summary>
        private static readonly string[] HeadSlots = { "head", "hair" };

        /// <summary>
        /// Stands a body at `pos` facing `facing`, upright along its own
        /// local up. On a sphere "upright" is a different direction at every
        /// point, so a body oriented by yaw alone lies down as soon as it
        /// walks any distance. Same frame as Step.OrientationQuat.
        /// </summary>
        public static void Place(Node3D root, Vec3 pos, Vec3 facing)
        {
            if (Standing(pos, facing) is { } stand) root.GlobalTransform = stand;
            else root.GlobalPosition = Frame.Draw(pos);
        }

        /// <summary>Where Place puts a body, null when it faces nowhere.</summary>
        private static Transform3D? Standing(Vec3 pos, Vec3 facing)
        {
            Vec3 up = pos.Normalized();
            Vec3 fwd = facing.RejectFrom(up);
            return fwd.Length > 1e-8 && up.Length > 1e-8
                ? new Transform3D(Frame.OrientationBasis(Quat.Rotate(Frame.Turn, up), Quat.Rotate(Frame.Turn, fwd.Normalized())), Frame.Draw(pos)) : null;
        }

        /// <summary>
        /// Screenshot rig only: a purely LOCAL body, never present in any
        /// snapshot, so Render never touches it. Same Create path as a real
        /// spawn — same model, same health-bar rules.
        /// </summary>
        public EntityView SpawnLocalDemo(uint id, ushort type, string label, Vec3 pos, Vec3 fwd)
        {
            OnSpawn(new Spawn { EntityId = id, EntityType = type, Data = WireReader.Utf8.GetBytes(label) });
            var view = Create(id);
            _views[id] = view;
            Place(view.Root, pos, fwd);
            return view;
        }

        /// <summary>
        /// Screenshot rig only (-uiThird): dress a local demo body with model
        /// ids directly (-rigWorn gives asset ids, not items).
        /// </summary>
        public void RigDress(uint id, string slot, string asset)
        {
            if (!_views.TryGetValue(id, out var v)) return;
            v.Worn[slot] = asset ?? "";
            if (v.Model != null) Dress(_assets, a => a, v.Model, v.Worn, v.WornDrawn, v.WornNodes);
        }

        /// <summary>Screenshot rig only (-uiThird): one frame of a local demo body's motion, as Render drives a remote's.</summary>
        public void DriveLocal(EntityView view, float speed, bool dead, bool downed, Vector3 move = default)
        {
            view.Speed = speed;
            bool d = downed && !dead && view.Anim != null && view.Anim.HasDownedClips;
            view.Anim?.Drive(speed, dead, d, move);
            Carry(view, !d && view.Anim?.Swims != true);
        }

        private EntityView Create(uint id)
        {
            _pendingTypes.TryGetValue(id, out ushort type);
            _pendingLabels.TryGetValue(id, out string label);
            _pendingDefs.TryGetValue(id, out string def);

            var root = new Node3D { Name = $"entity-{id}" };
            _parent.AddChild(root);

            // Box models, built once per archetype and shared. Their origin is
            // between the feet and their proportions come from the hitbox the
            // server resolves against. This is the FALLBACK, not the art: it
            // goes up first and comes down when the real model attaches, so a
            // missing .glb is never an error — worst case, an entity is boxes.
            _corpseSources.TryGetValue(id, out uint source);
            MeshInstance3D box = source != 0 ? null : BoxMesh.Attach(root, "model", MeshFor(type, label), _material, 0);

            _pendingOwners.TryGetValue(id, out string vowner);
            var view = new EntityView { Id = id, Type = type, CorpseSource = source, Label = label ?? "", Def = def ?? "", Root = root };
            NameOwner(view, vowner);
            if (_pendingEquipped.TryGetValue(id, out string held)) { view.EquippedItem = held; _pendingEquipped.Remove(id); }
            if (_pendingWorn.TryGetValue(id, out var wornEarly))
            {
                foreach (var kv in wornEarly) view.Worn[kv.Key] = kv.Value;
                _pendingWorn.Remove(id);
            }

            string station = type == EntityType.Npc ? UI.CraftRules.StationOfNpc(Defs,label)
                : type == EntityType.Structure ? UI.CraftRules.StationOfStructure(Defs,def) : "";
            if (station is "bench" or "forge")
            {
                bool forge = station == "forge";
                view.Bench = new BasicBench { Position = new(0,.9f,0), Assets = _assets,
                    Forge = forge, RaisedBed = type == EntityType.Npc };
                root.AddChild(view.Bench);
                view.Bench.Done = () => ShowBench(view);
                ShowBench(view);
            }
            string asset = ModelFor(id,type,label,def);   // a bench or forge: the cabinet the working head is bolted to
            view.Read = () => _assets.Attach(asset, root, model =>
            {
                box?.QueueFree();
                view.Anim = CharacterAnim.For(model);
                if (view.Anim != null) view.Anim.Armed = view.Held != null;
                view.Model = model;
                if (view.CorpseSource != 0)
                {
                    if (view.Anim != null) view.Anim.RestInDeathPose();
                    else model.RotateX(-Mathf.Pi / 2);
                    return;
                }
                if (asset=="struct.reclaim.engine")
                    model.RotationDegrees = new(0, 148 + 32*(id%3), 0);
                if(type==EntityType.Npc)
                {
                    view.Look=HavenLook.For(label);
                    view.Look?.Prepare(view,_assets);
                }
                // The equip event usually beats the model here, so the weapon
                // is mounted once the thing to mount it ON exists.
                Equip(view);
                Dress(view);
            });
            if (Range(type) == 0) { view.Read(); view.Read = null; }

            return view;
        }

        /// <summary>
        /// The model for an entity. `def` is the archetype id from `spawn`,
        /// which is what tells a shopkeeper from a grunt — both are
        /// EntityTypeNPC on the wire.
        /// </summary>
        private static ArrayMesh MeshFor(ushort type, string def) => type switch
        {
            EntityType.Player => Models.Player(),
            EntityType.Target => Models.Target(),
            EntityType.Loot => Models.Loot(),
            EntityType.Projectile => Models.Projectile(),
            EntityType.Npc => def switch
            {
                "npc.grunt" => Models.Grunt(),
                "npc.gunner" => Models.Gunner(),
                _ => Models.Shopkeeper(),
            },
            _ => Models.Loot(),
        };

        /// <summary>
        /// The art/manifest.json model id for an entity, from the SERVER's own
        /// tables. NPCs go through the archetype because one entity def serves
        /// every NPC on the wire. Loot is the one id named here: the server has
        /// no entity_def for it (nothing to say about a crate), so what a
        /// dropped crate looks like is a client-side question.
        /// </summary>
        private string AssetFor(ushort type, string def) => type switch
        {
            EntityType.Player => Defs.EntityAsset("player"),
            EntityType.Target => Defs.EntityAsset("target"),
            EntityType.Npc => Fallback(Defs.NpcAsset(def), Defs.EntityAsset("npc")),
            EntityType.Vehicle => Fallback(Defs.Vehicle(def)?.Asset, Defs.EntityAsset("vehicle")),
            EntityType.Ship => Fallback(Defs.Vehicle(def)?.Asset, Defs.EntityAsset("ship")),
            EntityType.Loot => "prop.loot.crate",
            EntityType.Node => Defs.NodeAsset(def),
            EntityType.Projectile => Defs.ItemAsset(def ?? ""),   // a thrown charge flies as its item; a round stays a box
            EntityType.Structure => Defs.ItemAsset(def ?? ""),    // Phase 23: a placed bench/forge/chest is drawn as its item
            _ => "",
        };

        private static string Fallback(string first, string second) =>
            string.IsNullOrEmpty(first) ? second : first;
    }

    /// <summary>
    /// A mark on the map: where, what kind, a name (rarely), and the glyph
    /// the map draws — "shop", "board", "bench", "hostile", "iron", "copper",
    /// "wreck", "loot", "rover", "ship", "player", "spawn", "poi", "target".
    /// </summary>
    public readonly struct MapMarker
    {
        public readonly Vector3 Pos;
        public readonly ushort Type;
        public readonly string Label;
        public readonly string Icon;
        public readonly bool Dim;
        public MapMarker(Vector3 pos, ushort type, string label, string icon = "", bool dim = false)
        { Pos = pos; Type = type; Label = label; Icon = icon; Dim = dim; }
    }

    /// <summary>
    /// Seats a held weapon in a body's hand. Two ways (Phase 27 task 6):
    ///
    /// THIRD PERSON, a body with hold empties (the eight human.py bodies:
    /// `hold.<rifle|pistol|melee|melee2h>.<r|l>`, each the weapon's `grip` /
    /// `fore` frame as that hand holds it, art/tools/bpy/human.py's contact
    /// grip): the weapon's `grip` goes ON the right hand's empty, position and
    /// turn, so the fingers close where the art closed them. The right arm
    /// stays the clip's. The left hand goes onto `fore` by HandIk (rifle,
    /// smg, dmr, pistol, two-handers; not a one-handed blade), both hands'
    /// fingers take the class's hold grip, and the support hand eases in on
    /// equip, out on unequip, for a death and for a two-hander swing it
    /// cannot reach (ThirdPersonHold).
    ///
    /// OTHERWISE (a creature-style body without the empties, an old asset,
    /// and the first-person arms' blade, which are the first-person code's):
    /// the old rule -- the barrel turned along the forearm, or from the right
    /// hand toward the left, a blade on the fist's blade frame.
    /// </summary>
    public sealed partial class AlignToForearm : Node
    {
        public Node3D Weapon, Hand, Model;
        /// <summary>A hand weapon: rides the fist's blade frame (EntityViews.BladeFrame) every frame, so a swing clip swings it.</summary>
        public bool Blade;
        /// <summary>The body's hold for this weapon ("rifle", "pistol", "melee", "melee2h"); null: guessed from the weapon's nodes.</summary>
        public string HoldClass;
        private int _frames;
        private Node3D _left;

        // Third person, by the hold empties.
        private bool _decided, _byHold;
        private Node3D _holdR, _holdL, _grip, _fore;
        private Transform3D _gripInv;   // the weapon's frame from its grip's (grip^-1 in weapon space)
        private ThirdPersonHold _tp;

        /// <summary>Defs.HoldSuffix ("", "_pistol", "_melee", "_melee2h", "_smg"...) as a hold empty's class; null for null.</summary>
        public static string HoldOf(string suffix) => suffix switch
        {
            null => null,
            "_pistol" => "pistol",
            "_melee" => "melee",
            "_melee2h" => "melee2h",
            _ => "rifle",   // long guns share the rifle's grip and fore-end (human.py FP_GUN)
        };

        /// <summary>The clip-name suffix of a hold class (for its fp_idle grip fingers).</summary>
        internal static string SuffixOf(string hold) => hold switch
        {
            "pistol" => "_pistol",
            "melee" => "_melee",
            "melee2h" => "_melee2h",
            _ => "",
        };

        /// <summary>
        /// The support hand on a pistol: the UAL pistol clips aim two-handed,
        /// but their left hand lands about 8 cm off the sidearm's `fore` (the
        /// palm cupping the firing fist), measured with -uiHands -uiHandsIk 0;
        /// so it is IK'd like a rifle's.
        /// </summary>
        internal const bool PistolLeftIk = true;

        public override void _Process(double delta)
        {
            if (++_frames < 3) return;
            if (!IsInstanceValid(Weapon) || !IsInstanceValid(Model)) { QueueFree(); return; }
            if (!_decided) Decide();
            if (_byHold) { SeatInHold(); return; }
            Legacy();
        }

        public override void _ExitTree()
        {
            // The weapon is going (unequip, a swap, the body freed): the
            // support hand eases back to the clip on its own (ThirdPersonHold).
            if (_tp != null && IsInstanceValid(_tp)) _tp.Release();
        }

        /// <summary>Once the mounts are posed: which rule this body gets.</summary>
        private void Decide()
        {
            _decided = true;
            _grip = AssetRegistry.FindNode(Weapon, "grip");
            _fore = AssetRegistry.FindNode(Weapon, "fore");
            // The first-person arms live under the camera: theirs is the first-person code's rule.
            for (Node n = Model; n != null; n = n.GetParent())
                if (n is Camera3D) return;
            if (_grip == null || HandsLog.Legacy) return;
            string hold = HoldClass ?? Guess();
            _holdR = AssetRegistry.FindNode(Model, $"hold.{hold}.r");
            if (_holdR == null) return;
            bool left = _fore != null && (hold == "rifle" || hold == "melee2h" || (hold == "pistol" && PistolLeftIk));
            _holdL = left ? AssetRegistry.FindNode(Model, $"hold.{hold}.l") : null;
            _byHold = true;
            // The weapon's own frame seen from its grip, at world scale 1
            // (Hold counter-scaled the holder): weapon = grip_world * this.
            Transform3D g = Weapon.GlobalTransform.AffineInverse() * _grip.GlobalTransform;
            g.Basis = g.Basis.Orthonormalized();
            _gripInv = g.AffineInverse();
            SeatInHold();
            _tp = ThirdPersonHold.Rig(Model, Weapon, _holdR, _holdL, _grip, _fore, _gripInv, hold);
            HandsLog.Note(this);
        }

        /// <summary>A weapon's hold class from its nodes, for callers that did not say (the local body, the doll).</summary>
        private string Guess()
        {
            if (Blade) return _fore != null ? "melee2h" : "melee";
            if (_fore == null) return "rifle";
            return _fore.GlobalPosition.DistanceTo(_grip.GlobalPosition) < 0.15f ? "pistol" : "rifle";
        }

        /// <summary>The weapon's grip frame on the right hand's hold empty (rigid under the hand, so it then rides the bone).</summary>
        private void SeatInHold()
        {
            if (!IsInstanceValid(_holdR)) return;
            Transform3D h = _holdR.GlobalTransform;
            h.Basis = h.Basis.Orthonormalized();
            Weapon.GlobalTransform = h * _gripInv;
            if (HandsLog.On) HandsLog.Sample(this);
        }

        /// <summary>For the rig's hand log: (gap right hold -> grip, gap left hold -> fore or -1), metres, as drawn.</summary>
        internal (float r, float l) Gaps()
        {
            float r = IsInstanceValid(_holdR) && IsInstanceValid(_grip) ? _holdR.GlobalPosition.DistanceTo(_grip.GlobalPosition) : -1f;
            float l = _holdL != null && IsInstanceValid(_holdL) && IsInstanceValid(_fore) ? _holdL.GlobalPosition.DistanceTo(_fore.GlobalPosition) : -1f;
            return (r, l);
        }

        internal ThirdPersonHold Tp => _tp;
        internal string Hold => _tp?.HoldName ?? HoldClass ?? "?";

        /// <summary>
        /// The pre-Phase-27 rule. Every frame: the barrel (grip -> muzzle)
        /// runs from the right hand toward the LEFT hand (`hand.l`, the
        /// fore-end) when the body has one -- a two-handed hold whatever the
        /// clip does -- or along the forearm (elbow -> wrist) when it does
        /// not. Then the weapon's top is rolled to the wearer's up and its
        /// grip seated in the hand.
        /// </summary>
        private void Legacy()
        {
            Node3D grip = AssetRegistry.FindNode(Weapon, "grip");
            Node3D muzzle = AssetRegistry.FindNode(Weapon, "muzzle");
            if (grip == null || muzzle == null) { QueueFree(); return; }
            if (_frames == 3) _left = AssetRegistry.FindNode(Model, "hand.l");
            if (Blade)
            {
                var f = EntityViews.BladeFrame(Model);
                if (!f.HasValue) { QueueFree(); return; }
                (Vector3 a, Vector3 e) = f.Value;
                // grip -> muzzle onto the blade, then roll the weapon's top
                // (+Y, the edge) onto the knuckles; grip into the fist.
                Vector3 now = (muzzle.GlobalPosition - grip.GlobalPosition).Normalized();
                Vector3 ax = now.Cross(a);
                if (ax.LengthSquared() > 1e-8f)
                    Weapon.GlobalBasis = new Basis(ax.Normalized(), now.AngleTo(a)) * Weapon.GlobalBasis;
                else if (now.Dot(a) < 0)
                    Weapon.GlobalBasis = new Basis(e, Mathf.Pi) * Weapon.GlobalBasis;
                Vector3 top = Weapon.GlobalBasis.Y.Normalized();
                top = (top - a * top.Dot(a)).Normalized();
                if (top.LengthSquared() > 0.5f)
                    Weapon.GlobalBasis = new Basis(a, top.SignedAngleTo(e, a)) * Weapon.GlobalBasis;
                Weapon.GlobalPosition += Hand.GlobalPosition - grip.GlobalPosition;
                return;
            }
            Vector3 arm;
            // Two contact points when the gun has a `fore` and the body a left
            // hand: grip -> fore runs to hand.r -> hand.l, so the rifle sits in
            // BOTH hands, not just pointed between them.
            Node3D fore = _left != null ? AssetRegistry.FindNode(Weapon, "fore") : null;
            // A pistol's `fore` (the support palm under the fist) is too close
            // to the grip to steer the barrel: it rides the forearm instead.
            bool pistol = fore != null && (fore.GlobalPosition - grip.GlobalPosition).Length() < 0.15f;
            if (pistol) fore = null;
            if (fore != null)
            {
                Vector3 hands = _left.GlobalPosition - Hand.GlobalPosition;
                Vector3 gun = fore.GlobalPosition - grip.GlobalPosition;
                if (hands.LengthSquared() < 1e-6f || gun.LengthSquared() < 1e-6f) return;
                // Turn the gun's grip->fore onto the hands' line; the barrel
                // follows at whatever angle it makes with that line.
                Vector3 hn = hands.Normalized(), gn = gun.Normalized();
                Vector3 ax = gn.Cross(hn);
                if (ax.LengthSquared() > 1e-8f)
                    Weapon.GlobalBasis = new Basis(ax.Normalized(), gn.AngleTo(hn)) * Weapon.GlobalBasis;
                // Roll about that line so the gun's top faces the wearer's up.
                Vector3 up0 = Model.GlobalBasis.Y.Normalized();
                Vector3 want0 = (up0 - hn * up0.Dot(hn)).Normalized();
                Vector3 have0 = Weapon.GlobalBasis.Y.Normalized();
                have0 = (have0 - hn * have0.Dot(hn)).Normalized();
                if (want0.LengthSquared() > 0.5f && have0.LengthSquared() > 0.5f)
                    Weapon.GlobalBasis = new Basis(hn, have0.SignedAngleTo(want0, hn)) * Weapon.GlobalBasis;
                Weapon.GlobalPosition += Hand.GlobalPosition - grip.GlobalPosition;
                return;
            }
            else if (_left != null && !pistol)
                arm = _left.GlobalPosition - Hand.GlobalPosition;
            else
            {
                Vector3? elbow = EntityViews.ElbowOf(Model);
                if (!elbow.HasValue) { QueueFree(); return; }
                arm = Hand.GlobalPosition - elbow.Value;
            }
            if (arm.LengthSquared() < 1e-6f) return;
            arm = arm.Normalized();
            Vector3 barrel = (muzzle.GlobalPosition - grip.GlobalPosition).Normalized();
            Vector3 axis = barrel.Cross(arm);
            if (axis.LengthSquared() > 1e-8f)
                Weapon.GlobalBasis = new Basis(axis.Normalized(), barrel.AngleTo(arm)) * Weapon.GlobalBasis;
            else if (barrel.Dot(arm) < 0)
                Weapon.GlobalBasis = new Basis(Hand.GlobalBasis.Y.Normalized(), Mathf.Pi) * Weapon.GlobalBasis;
            Vector3 up = Model.GlobalBasis.Y.Normalized();
            Vector3 want = (up - arm * up.Dot(arm)).Normalized();
            Vector3 have = Weapon.GlobalBasis.Y.Normalized();
            have = (have - arm * have.Dot(arm)).Normalized();
            if (want.LengthSquared() > 0.5f && have.LengthSquared() > 0.5f)
                Weapon.GlobalBasis = new Basis(arm, have.SignedAngleTo(want, arm)) * Weapon.GlobalBasis;
            Weapon.GlobalPosition += Hand.GlobalPosition - grip.GlobalPosition;
            if (_left == null) QueueFree();   // one-handed (old bodies): once is enough
        }
    }

    /// <summary>
    /// A third-person body's hands on its weapon (Phase 27 task 6), as two
    /// skeleton modifiers that run after the AnimationPlayer: this one, then
    /// a HandIk.
    ///
    /// This one poses a stand-in of the weapon (`ik_weapon`, carrying copies
    /// of its `grip` and `fore`) from the clip's hands as this frame leaves
    /// them: the grip where the clip puts the right hand's hold empty; for a
    /// two-handed hold (long guns, two-handers) the grip -> fore-end line
    /// along the clip's right -> left hold empties and the top between the
    /// two hands' tops, so the weapon points where the clip's two hands
    /// point it (the static rifle and two-hander uppers were authored for
    /// the old palm grip, and the right empty's frame alone tipped the rifle
    /// 40 degrees down); for a pistol or a one-handed blade, the right
    /// empty's frame as it is. HandIk then puts BOTH hold empties on the
    /// stand-in's sockets, position and turn, fingers in the class's grip
    /// (fp_idle's), so the hands hold it as the art solved them; the right
    /// arm moves only by the wrist turn (and the pull below). The real
    /// weapon rides the right hand's bone attachment and lands on the
    /// stand-in. A support arm too short for the clip's fore-end draws the
    /// weapon toward that shoulder (as first person does, HandIk.Short).
    ///
    /// Weights ease (EaseTime): in on equip, out on unequip, for a death,
    /// and for a two-hander swing the support hand cannot reach. The real
    /// weapon is not read inside the solve: it rides an attachment that
    /// moves only after the modifiers, so it is a frame behind.
    /// </summary>
    public sealed partial class ThirdPersonHold : SkeletonModifier3D
    {
        /// <summary>Seconds to ease the hands fully on or off (task: at least 0.15 s).</summary>
        public const float EaseTime = 0.2f;
        /// <summary>A swing whose fore-end is further than this past the support arm's reach eases that hand off.</summary>
        public const float ReachSlack = 0.03f;
        /// <summary>The most the weapon is drawn in so a short support arm reaches the fore-end.</summary>
        public const float MaxPull = 0.08f;
        /// <summary>The support arm keeps this much slack once the weapon is drawn in.</summary>
        private const float Slack = 0.01f;

        public string HoldName = "";
        /// <summary>The rig's `-uiHandsIk 0`: the hands stay the clip's (to measure the clip).</summary>
        public bool ForceOff;

        private Node3D _weapon, _proxy, _proxyGrip, _proxyFore;
        private HandIk _ik;
        private int _handR = -1, _handL = -1, _shoulderL = -1, _chest = -1, _upperR = -1, _upperL = -1;
        private Transform3D _boneToHoldR, _boneToHoldL;   // the hold empties in their hand bones' frames
        private Transform3D _gripInv, _foreInv;           // the weapon's frame from its grip's / fore-end's
        private bool _left, _twoHand, _released;
        private float _w, _wL;
        private float _pull;
        private string _offFor;            // a clip the support hand gave up on (a swing out of reach)
        private readonly List<HandIk> _pieces = new List<HandIk>();
        private int _scan;
        private AnimationPlayer _player;
        private ReloadPath _reload;        // the first person's: the gun turns, the support hand fetches a magazine
        private double _reloadFrom, _reloadLen;

        /// <summary>The body reloads its gun, for this long.</summary>
        public void Reload(double seconds)
        {
            if (_reload != null && seconds > 0) (_reloadFrom, _reloadLen) = (Clock.Now, seconds);
        }

        /// <summary>The reload's progress 0..1, or -1.</summary>
        internal float ReloadU
        {
            get
            {
                double u = _reloadLen > 0 ? (Clock.Now - _reloadFrom) / _reloadLen : 1;
                return u < 1 ? (float)u : -1f;
            }
        }

        /// <summary>Whether the support hand is IK'd at all.</summary>
        public bool HasLeft => _left;
        /// <summary>The support hand's weight now (0 clip .. 1 on `fore`).</summary>
        public float WeightL => _wL;
        /// <summary>HandIk's last reach (m past the worse arm's length, negative = slack).</summary>
        public float Short => _ik != null && IsInstanceValid(_ik) ? _ik.Short : 0f;
        /// <summary>The last solve's wrist bends (degrees, right / left; -1 unknown).</summary>
        public (float r, float l) Wrists => _ik != null && IsInstanceValid(_ik) ? (_ik.WristBend(0), _ik.WristBend(1)) : (-1f, -1f);
        /// <summary>The last solve's flex/deviation/roll per hand (HandIk.AnatomyText).</summary>
        public string Anat => _ik != null && IsInstanceValid(_ik) ? _ik.AnatomyText() : "-,-";
        public float Pull => _pull;

        private static BoneAttachment3D AttachmentOf(Node n, Skeleton3D sk)
        {
            for (; n != null && n != sk; n = n.GetParent())
                if (n is BoneAttachment3D a) return a;
            return null;
        }

        /// <summary>
        /// Builds the modifiers under `model`'s skeleton for `weapon` held by
        /// `holdR` (and `holdL` on the support side, or null for one hand).
        /// Null when the body has no skeleton, no hand bone or no hold clip.
        /// </summary>
        public static ThirdPersonHold Rig(Node3D model, Node3D weapon, Node3D holdR, Node3D holdL, Node3D grip, Node3D fore, Transform3D gripInv, string hold)
        {
            Skeleton3D sk = null;
            foreach (Skeleton3D s in AssetRegistry.Descendants<Skeleton3D>(model)) { sk = s; break; }
            if (sk == null) return null;
            BoneAttachment3D attR = AttachmentOf(holdR, sk);
            if (attR == null || attR.BoneIdx < 0) return null;
            AnimationPlayer player = null;
            foreach (AnimationPlayer p in AssetRegistry.Descendants<AnimationPlayer>(model)) { player = p; break; }
            // The hold clip: the fingers the hold empties were solved with.
            Animation clip = null;
            if (player != null)
            {
                string name = CharacterAnim.Clip(player, "fp_idle", AlignToForearm.SuffixOf(hold));
                if (player.HasAnimation(name)) clip = player.GetAnimation(name);
            }
            if (clip == null) return null;

            // A previous weapon's rig still easing out goes now: two solves would fight.
            foreach (Node c in sk.GetChildren())
                if (c is ThirdPersonHold old && old._released) old.Remove();

            // On the weapon from the first frame: it comes up in both hands, whatever the clip before did with them.
            var tp = new ThirdPersonHold { _w = 1f, _wL = 1f, Name = "TpHold", HoldName = hold, _weapon = weapon, _gripInv = gripInv, _handR = attR.BoneIdx, _player = player };
            tp._boneToHoldR = attR.GlobalTransform.AffineInverse() * holdR.GlobalTransform;   // rigid: both under the hand bone

            // The stand-in weapon: its grip and fore-end where the real ones are, nothing drawn.
            tp._proxy = new Node3D { Name = "ik_weapon" };
            sk.AddChild(tp._proxy);
            tp._proxy.GlobalTransform = Ortho(holdR.GlobalTransform) * gripInv;
            Transform3D wInv = weapon.GlobalTransform.AffineInverse();
            tp._proxyGrip = new Node3D { Name = "grip", Transform = Ortho(wInv * grip.GlobalTransform) };
            tp._proxy.AddChild(tp._proxyGrip);
            if (fore != null)
            {
                tp._proxyFore = new Node3D { Name = "fore", Transform = Ortho(wInv * fore.GlobalTransform) };
                tp._proxy.AddChild(tp._proxyFore);
                tp._foreInv = tp._proxyFore.Transform.AffineInverse();
                if (hold == "rifle" || hold == "pistol")
                {
                    Vector3? At(string node) => AssetRegistry.FindNode(weapon, node) is Node3D n ? wInv * n.GlobalPosition : null;
                    Vector3 sight = At("sight") ?? tp._proxyGrip.Position;
                    tp._reload = ReloadPath.For(hold == "pistol", tp._proxyGrip.Position, tp._proxyFore.Transform, (At("front") ?? sight + Vector3.Back) - sight, At("mag"));
                }
            }

            BoneAttachment3D attL = holdL != null ? AttachmentOf(holdL, sk) : null;
            tp._left = attL != null && attL.BoneIdx >= 0 && fore != null;
            if (tp._left)
            {
                tp._handL = attL.BoneIdx;
                tp._boneToHoldL = attL.GlobalTransform.AffineInverse() * holdL.GlobalTransform;
                int low = sk.GetBoneParent(tp._handL);
                tp._shoulderL = low >= 0 ? sk.GetBoneParent(low) : -1;
                tp._twoHand = hold == "rifle" || hold == "melee2h";
            }

            tp._chest = BoneMirror.Find(sk, "spine_03");
            tp._upperR = BoneMirror.Find(sk, "upperarm_r");
            tp._upperL = BoneMirror.Find(sk, "upperarm_l");
            sk.AddChild(tp);
            // Pose anatomy pass: guns take the elbow the arm wants (HandIk.Straight:
            // the least wrist and forearm roll), not only the clip's -- the UAL
            // pistol clips' elbows rolled the support forearm past 80.
            // Arms pass 4: the two-hander too -- on the clip's elbow its support
            // wrist stood 43 radial at the ready (the limit is 15).
            tp._ik = new HandIk { Name = "TpHandIk", Straight = hold == "rifle" || hold == "pistol" || hold == "melee2h" ? 1f : 0f };
            sk.AddChild(tp._ik);
            // HandIk takes `hold` for the empties' names (`hold.<hold>.<r|l>`);
            // for a one-handed blade there is no left empty and it falls back
            // to the palm mount: the left arm is never weighted then.
            if (!tp._ik.Reference(model, clip, tp._proxy, hold) || tp._ik.MountOf(0) == null)
            {
                tp._ik.QueueFree(); tp._ik = null; tp._left = false;
            }
            else { tp._ik.WeightR = 0f; tp._ik.WeightL = 0f; }
            tp.ScanPieces(sk);
            return tp;
        }

        private static Transform3D Ortho(Transform3D t) => new Transform3D(t.Basis.Orthonormalized(), t.Origin);

        /// <summary>The shortest turn taking `from` onto `to`, scaled by `k` (0 none .. 1 all).</summary>
        private static Basis Turn(Vector3 from, Vector3 to, float k = 1f)
        {
            Vector3 f = from.Normalized(), t = to.Normalized(), ax = f.Cross(t);
            if (ax.LengthSquared() < 1e-12f) return Basis.Identity;
            return new Basis(ax.Normalized(), f.AngleTo(t) * k);
        }

        /// <summary>A worn piece's skeleton (armor, beside the body's) repeats the solve, or a glove stays on the clip's hand.</summary>
        private void ScanPieces(Skeleton3D sk)
        {
            if (_ik == null || sk.GetParent() == null) return;
            foreach (Skeleton3D other in AssetRegistry.Descendants<Skeleton3D>(sk.GetParent()))
            {
                if (other == sk) continue;
                bool has = false;
                foreach (Node c in other.GetChildren())
                    if (c is HandIk h && h.Source == _ik) { has = true; break; }
                if (has) continue;
                var piece = new HandIk { Name = "TpHandIk", Source = _ik };
                other.AddChild(piece);
                _pieces.Add(piece);
            }
        }

        /// <summary>The weapon is gone: ease the hands back to the clip, then remove the rig.</summary>
        public void Release() => _released = true;

        private void Remove()
        {
            if (_ik != null && IsInstanceValid(_ik)) _ik.QueueFree();
            foreach (HandIk p in _pieces) if (IsInstanceValid(p)) p.QueueFree();
            if (_proxy != null && IsInstanceValid(_proxy)) _proxy.QueueFree();
            _ik = null;
            QueueFree();
        }

        /// <summary>The left hand off the weapon for a throw or a reach (ActLayer), in the weapon's frame; null: it stays on.</summary>
        private Transform3D? Reaching(Skeleton3D sk, Transform3D weapon)
        {
            if (_chest < 0 || !sk.HasMeta(ActLayer.WeightMeta) || !sk.HasMeta(ActLayer.HandMeta) || (float)sk.GetMeta(ActLayer.WeightMeta) is not (float k and > 0f)) return null;
            Transform3D hand = sk.GlobalTransform * sk.GetBoneGlobalPose(_chest) * (Transform3D)sk.GetMeta(ActLayer.HandMeta) * _boneToHoldL;
            return _proxyFore.Transform.InterpolateWith(weapon.AffineInverse() * Ortho(hand), k);
        }

        private static float Smooth(float x) => x * x * (3f - 2f * x);   // no kink at either end

        public override void _ProcessModificationWithDelta(double delta)
        {
            Skeleton3D sk = GetSkeleton();
            if (sk == null || _ik == null || !IsInstanceValid(_ik) || _handR >= sk.GetBoneCount() || _handL >= sk.GetBoneCount()) return;
            if (!_released && (_weapon == null || !IsInstanceValid(_weapon))) _released = true;

            // Weights.
            string clip = _player != null && IsInstanceValid(_player) ? _player.AssignedAnimation : "";
            bool dying = clip == "die";
            // Seated at a wheel or with the gun put away (PlaceSeated hides it): the clip's hands.
            bool away = !_released && !_weapon.IsVisibleInTree();
            if (_offFor != null && clip != _offFor) _offFor = null;
            // A two-hander's swing moves both hands; the left one keeps to the
            // haft unless the clip carries the haft out of its reach.
            if (_left && clip.StartsWith("attack") && _wL > 0.5f && _ik.Short > ReachSlack + _pull) _offFor = clip;
            float step = (float)delta / EaseTime;
            bool off = _released || dying || away || ForceOff;
            _w = Mathf.MoveToward(_w, off ? 0f : 1f, step);
            _wL = Mathf.MoveToward(_wL, _left && !off && _offFor == null ? 1f : 0f, step);
            float eR = Smooth(_w), eL = Smooth(_wL);

            // The stand-in, from this frame's clip.
            Transform3D hr = Ortho(sk.GlobalTransform * sk.GetBoneGlobalPose(_handR) * _boneToHoldR);
            Transform3D w = hr * _gripInv;
            if (_left && _proxyFore != null)
            {
                Transform3D hl = Ortho(sk.GlobalTransform * sk.GetBoneGlobalPose(_handL) * _boneToHoldL);
                if (_twoHand)
                {
                    // Grip -> fore-end along the clip's right -> left empties,
                    // the top between the two hands' tops; by the support weight,
                    // so a death or a let-go swing leaves the right hand's frame.
                    Vector3 have = w.Basis * (_proxyFore.Position - _proxyGrip.Position);
                    Vector3 want = hl.Origin - hr.Origin;
                    Basis b = Turn(have, want, eL) * w.Basis;
                    Vector3 axis = (b * (_proxyFore.Position - _proxyGrip.Position)).Normalized();
                    Vector3 upL = (hl * _foreInv).Basis.Y;
                    Vector3 upW = (b.Y + upL).Normalized();
                    Vector3 have2 = b.Y - axis * b.Y.Dot(axis), want2 = upW - axis * upW.Dot(axis);
                    if (have2.LengthSquared() > 1e-6f && want2.LengthSquared() > 1e-6f)
                        b = new Basis(axis, have2.SignedAngleTo(want2, axis) * eL) * b;
                    w.Basis = b.Orthonormalized();
                    w.Origin = hr.Origin - w.Basis * _proxyGrip.Position;
                }
                if (_shoulderL >= 0 && eL > 0f && _pull > 0f)
                {
                    Vector3 sh = sk.GlobalTransform * sk.GetBoneGlobalPose(_shoulderL).Origin;
                    Vector3 dir = sh - w * _proxyFore.Position;
                    if (dir.LengthSquared() > 1e-6f) w.Origin += dir.Normalized() * _pull * eL;
                }
            }
            // Aimed up or down: the spine has its share (BodyTurn), the gun tips the rest of the way about the shoulders.
            if (eR > 0f && _upperR >= 0 && _upperL >= 0 && sk.HasMeta(BodyTurn.GunMeta) && (float)sk.GetMeta(BodyTurn.GunMeta) is float up && up != 0f)
            {
                Vector3 pivot = sk.GlobalTransform * ((sk.GetBoneGlobalPose(_upperR).Origin + sk.GetBoneGlobalPose(_upperL).Origin) / 2f);
                var tip = new Basis(sk.GlobalBasis.X.Normalized(), Mathf.DegToRad(up * eR));
                w = new Transform3D(tip * w.Basis, pivot + tip * (w.Origin - pivot));
            }
            float ru = off ? -1f : ReloadU;
            if (ru >= 0f)
            {
                // The curve is the first person's, in the camera's frame; the body's own is the same: right, up, back.
                _reload.Gun(ru, out Vector3 move, out Basis turn);
                Basis body = sk.GlobalBasis.Orthonormalized();
                turn = body * turn * body.Inverse();
                Vector3 g = w * _proxyGrip.Position;
                w = new Transform3D(turn * w.Basis, g + body * move + turn * (w.Origin - g));
            }
            _ik.Grab[1] = ru >= 0f ? _reload.Hand(ru) : _left && !off ? Reaching(sk, w) : null;
            if (_proxy != null && IsInstanceValid(_proxy)) _proxy.GlobalTransform = w;

            _ik.WeightR = eR;
            _ik.WeightL = eL;
            if (_left && _offFor == null && eL >= 1f && _ik.Grab[1] == null) _pull = Mathf.Clamp(_pull + 0.5f * (_ik.Short + Slack), 0f, MaxPull);

            if (++_scan % 30 == 0) ScanPieces(sk);
            if (_released && _w <= 0f && _wL <= 0f) Remove();
        }
    }

    /// <summary>
    /// The rig's hand log (`-uiHands`, read here so Rig.cs needs no flag):
    /// for every third-person body holding by its hold empties within
    /// HandsLog.Range of the camera (and the local body), the gap from the
    /// right hold empty to the weapon's `grip` and from the left hold empty
    /// to its `fore`, as drawn, split idle / moving, printed as min / mean /
    /// max every Period seconds with the clip, the gait rate and the speed.
    /// `-uiHandsIk 0` turns the support-hand IK off (to measure the clip's
    /// own left hand).
    /// </summary>
    internal static class HandsLog
    {
        public static readonly bool On = Array.IndexOf(OS.GetCmdlineUserArgs(), "-uiHands") >= 0;
        public static readonly bool IkOff = Arg("-uiHandsIk") == "0";
        /// <summary>`-uiHandsLegacy`: every body holds by the pre-task-6 rule (to compare).</summary>
        public static readonly bool Legacy = Array.IndexOf(OS.GetCmdlineUserArgs(), "-uiHandsLegacy") >= 0;
        private const float Range = 15f;
        private const double Period = 3.0;

        private static string Arg(string name)
        {
            string[] a = OS.GetCmdlineUserArgs();
            int i = Array.IndexOf(a, name);
            return i >= 0 && i + 1 < a.Length ? a[i + 1] : null;
        }

        private sealed class Acc
        {
            public int N; public float MinR = 9, MaxR, SumR, MinL = 9, MaxL, SumL, SumSpeed, SumRate; public int NL;
            public string Clips = "";
            public void Add(float r, float l, float speed, float rate, string clip)
            {
                N++; SumR += r; MinR = Mathf.Min(MinR, r); MaxR = Mathf.Max(MaxR, r);
                if (l >= 0) { NL++; SumL += l; MinL = Mathf.Min(MinL, l); MaxL = Mathf.Max(MaxL, l); }
                SumSpeed += speed; SumRate += rate;
                if (clip != "" && !Clips.Contains(clip)) Clips += (Clips == "" ? "" : "+") + clip;
            }
        }

        private sealed class Track
        {
            public Vector3 Last; public bool Has; public float Speed; public double Since = Clock.Now;
            public readonly Acc Idle = new Acc(), Moving = new Acc();
        }

        private static readonly Dictionary<AlignToForearm, Track> Tracks = new Dictionary<AlignToForearm, Track>();

        public static void Note(AlignToForearm a)
        {
            if (!On) return;
            GD.Print($"hands: {Name(a)} holds by {a.Hold} empties, support ik {(a.Tp == null ? "none" : a.Tp.HasLeft ? "on" : "off (one hand)")}");
        }

        private static string Name(AlignToForearm a)
        {
            string body = a.Model.HasMeta("asset") ? (string)a.Model.GetMeta("asset") : a.Model.Name;
            Node root = a.Model.GetParent();
            return $"{root?.Name}/{body}";
        }

        /// <summary>Degrees a weapon's barrel points over level: the holder of a model carries it muzzle to +Z.</summary>
        internal static float BarrelUp(Node3D weapon, Vector3 up) => Mathf.RadToDeg(Mathf.Asin(Mathf.Clamp(weapon.GlobalBasis.Z.Normalized().Dot(up), -1f, 1f)));

        public static void Sample(AlignToForearm a)
        {
            if (IkOff && a.Tp != null) a.Tp.ForceOff = true;
            Camera3D cam = a.GetViewport()?.GetCamera3D();
            Vector3 at = a.Model.GlobalPosition;
            bool local = a.Model.GetParent()?.Name == "LocalBody";
            if (!local && (cam == null || cam.GlobalPosition.DistanceTo(at) > Range)) return;
            if (!Tracks.TryGetValue(a, out Track t)) Tracks[a] = t = new Track();
            float dt = (float)Clock.Dt;
            if (t.Has && dt > 1e-5f) t.Speed = Mathf.Lerp(t.Speed, at.DistanceTo(t.Last) / dt, 0.25f);
            t.Last = at; t.Has = true;
            var (r, l) = a.Gaps();
            AnimationPlayer ap = null;
            foreach (AnimationPlayer p in AssetRegistry.Descendants<AnimationPlayer>(a.Model)) { ap = p; break; }
            (t.Speed > CharacterAnim.WalkAt ? t.Moving : t.Idle).Add(r, l, t.Speed, ap?.SpeedScale ?? 1f, ap?.AssignedAnimation ?? "");
            if (Clock.Now - t.Since < Period) return;
            t.Since = Clock.Now;
            foreach (var (phase, acc) in new[] { ("idle", t.Idle), ("moving", t.Moving) })
            {
                if (acc.N == 0) continue;
                string left = acc.NL > 0 ? $"L {acc.MinL * 100:F1}/{acc.SumL / acc.NL * 100:F1}/{acc.MaxL * 100:F1} cm" : "L none";
                GD.Print(FormattableString.Invariant(
                    $"hands: {Name(a)} {a.Hold} {phase} n={acc.N} R {acc.MinR * 100:F1}/{acc.SumR / acc.N * 100:F1}/{acc.MaxR * 100:F1} cm {left} ikL={a.Tp?.WeightL ?? 0:F2} short={a.Tp?.Short ?? 0:F3} pull={a.Tp?.Pull ?? 0:F3} wrist={a.Tp?.Wrists.r ?? -1:F0},{a.Tp?.Wrists.l ?? -1:F0} anat={a.Tp?.Anat ?? "-,-"} speed={acc.SumSpeed / acc.N:F2} rate={acc.SumRate / acc.N:F2} up={BarrelUp(a.Weapon, a.Model.GlobalBasis.Y.Normalized()):F0} clips={acc.Clips}"));
            }
            Tracks[a] = new Track { Last = t.Last, Has = true, Speed = t.Speed };
        }
    }
}
