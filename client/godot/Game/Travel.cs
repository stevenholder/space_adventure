// The game's half of a crossing between two hosts of the server mesh
// (docs/SERVER-MESH.md "Wire"). It asks for crossings with ?mesh=1; a server
// that runs alone has nobody to hand it to and ignores that.
//
// The pilot flies on through all of it. The prediction keeps its inputs, the
// planet is drawn where it is from either side, and the ship and its pilot
// only change their ids.
//
// Every place counts from the middle of its own planet, open space from Haven's.
// So the ground that is drawn (_drawn, _drawnField) is not always the ground we
// are held by (_terrain): out in space it is a planet's some way off, or none.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private PlaceDef _here;           // where we are; null until defs, and on a world that is alone
    private PlaceDef _ahead;          // the place of the latest approach
    private bool _groundCame;         // this join sent a terrain: we are on a planet
    private bool _standIn;            // the planet drawn is a smooth ball: its terrain was never sent
    private float _fogDensity = -1;   // the planet's own, at the ground
    private readonly Dictionary<ushort, byte[]> _placed = new(); // the frames the scenery was built from
    private readonly Queue<Net.Frame> _aheadFrames = new();
    private IEnumerator<int> _aheadWork;
    private bool _placing;            // the frame in hand is a planet's, wherever we are

    private PlaceDef _drawn;            // the planet whose ground, people's houses and rocks stand in _scenery
    private TerrainField _drawnField;   // its ground
    private readonly List<(PlaceDef Place, StationDef Def, Node3D Node)> _stations = new(); // drawn: ships see them from far off
    private IEnumerator<int> _stationWork;
    private Sim.Collider[] _planetColliders = Array.Empty<Sim.Collider>();

    private StationDef _station => _here?.Stations.MinBy(s => (s.Deck.Pos - _ship.State.Pos).Length); // the one the rig flies to
    private bool InSpace => _here?.Space == true && !_groundCame;

    /// <summary>Where a place's middle is, as the place we are in counts.</summary>
    private Vec3 MiddleOf(PlaceDef place) =>
        place == null || _here == null || place == _here ? Vec3.Zero : Quat.Rotate(_here.Turn(Frame.Time).Back, place.Middle - _here.Middle);

    private readonly SkyClock _sky = new();

    private void OnClock(string json) => _sky.Tell(Newtonsoft.Json.Linq.JObject.Parse(json).Value<double>("at"), Clock.Now);

    /// <summary>
    /// The picture along the axes of the planet that is drawn (Frame.Turn): per
    /// frame, and at once when another planet is drawn or we are elsewhere. In
    /// open space that planet turns, so the ships move past it, not it past them.
    /// </summary>
    private void TurnFrame()
    {
        Frame.Time = _sky.At(Clock.Now);
        Quat to = _here == null || _drawn == null || _drawn == _here ? Quat.Identity : _drawn.Turn(Frame.Time).Back * _here.Turn(Frame.Time);
        Quat by = to * Frame.Turn.Back; // in the picture
        Frame.Turn = to;
        Frame.Home = MiddleOf(_drawn);
        // A frame's own turn is made by whatever is placed in it. Another planet's
        // axes are a leap: all that is drawn makes it, so nobody sees one.
        if (Math.Abs(by.W) < .99999)
        {
            var round = new Transform3D(Frame.BasisOf(by), Vector3.Zero);
            foreach (Node3D node in Loose()) node.Transform = round * node.Transform;
        }
        if (_drawn != _here) PlaceScenery(false);
    }

    /// <summary>What is drawn and is no part of the scenery.</summary>
    private IEnumerable<Node3D> Loose()
    {
        foreach (Node child in GetChildren())
            if (child is Node3D node && node != _scenery && node is not DirectionalLight3D && !_stations.Exists(s => s.Node == node)) yield return node;
    }

    private static TerrainField Ball(double radius) =>
        new(Enumerable.Repeat(radius, Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid).ToArray(), radius);

    private readonly TerrainField _noGround = Ball(TerrainField.HavenRadius); // what the server has in open space, out of reach

    /// <summary>What holds us up where we are: the planet's ground and the floors of its stations.</summary>
    private void UseGround()
    {
        TerrainField ground = InSpace ? _noGround : _drawnField;
        if (ground == null) return;
        _terrain = ground.WithDecks(_here == null ? Array.Empty<Deck>() : _here.Stations.Select(s => s.Deck));
        _sfx.Terrain = _terrain;
        _hudView.Terrain = _terrain;
        _predictor.Seed(_terrain, _colliders);
        _rover.Seed(_terrain);
        _ship.Seed(_terrain);
    }

    /// <summary>What stops us, our shots and our hearing: the planet's, which has its stations' among them, or in space the station's.</summary>
    private void UseColliders(Sim.Collider[] planet)
    {
        _planetColliders = planet;
        _colliders = !InSpace ? planet : _here.Stations.SelectMany(s =>
        {
            Deck deck = s.Deck;
            Quat level = Quat.FromBasis(deck.East, deck.Up, deck.North);
            return s.Solids.Select(b =>
            {
                Vec3 at = deck.At(b[0], b[1], b[2]);
                return new Sim.Collider
                {
                    Kind = Sim.ColliderKind.Box,
                    // By float, as the server's are on the wire.
                    Center = new Vec3((float)at.X, (float)at.Y, (float)at.Z),
                    Half = new Vec3((float)b[3], (float)b[4], (float)b[5]),
                    Rot = new Quat((float)level.X, (float)level.Y, (float)level.Z, (float)level.W),
                };
            });
        }).ToArray();
        _predictor.SetColliders(_colliders);
        _sfx.Colliders = _colliders;
        _hudView.Colliders = _colliders;
    }

    /// <summary>Puts the drawn planet and the stations where they are seen from the place we are in.</summary>
    private void PlaceScenery(bool exactly = true)
    {
        // From far off it swings about us as it turns. It has thousands of
        // parts to tell, so there it waits until a pixel could show it.
        Vector3 at = Frame.Draw(MiddleOf(_drawn));
        if (exactly || at.DistanceTo(_scenery.Position) > at.Length() * .0005f) _scenery.Position = at;
        foreach (var (place, _, node) in _stations)
            if (Frame.Draw(MiddleOf(place)) is var spot && spot != node.Position) node.Position = spot;
    }

    /// <summary>The stations worth drawing: those over the planet we see.</summary>
    private void DrawStations()
    {
        List<PlaceDef> places = _character.Defs?.Places;
        if (places == null) return;
        bool Wanted(PlaceDef p) => p == _drawn;
        foreach (var gone in _stations.Where(s => !Wanted(places.Find(p => p.Id == s.Place.Id))).ToArray())
        {
            gone.Node.QueueFree();
            _stations.Remove(gone);
        }
        var fresh = new List<(StationDef, Node3D)>();
        foreach (PlaceDef p in places.Where(Wanted))
            foreach (StationDef def in p.Stations)
            {
                if (_stations.Exists(s => s.Def.Id == def.Id)) continue;
                var node = new Node3D { Name = "Station " + def.Id };
                AddChild(node);
                _stations.Add((p, def, node));
                fresh.Add((def, node));
            }
        PlaceScenery();
        if (fresh.Count == 0) return;
        IEnumerator<int> before = _stationWork;
        IEnumerable<int> Work()
        {
            while (before?.MoveNext() == true) yield return before.Current;
            foreach (var (def, node) in fresh)
            {
                if (!IsInstanceValid(node)) continue;
                foreach (int step in HavenStation.Build(def, node, _assets, _character.Defs.Ports.Find(p => p.Id == def.Id)))
                {
                    yield return step;
                    if (!IsInstanceValid(node)) break;
                }
            }
        }
        _stationWork = Work().GetEnumerator();
    }

    private string TravelUrl(string url) => url + (url.Contains('?') ? "&" : "?") + "mesh=1&delta=1&queue=1&pack=1&war=1&freight=1";

    /// <summary>Looks at a frame before the game does. True: it was for here.</summary>
    private bool TravelFrame(Net.Frame frame)
    {
        switch (frame.Type)
        {
            case Msg.HelloAck:
                // A full join, perhaps on another host in the middle of a
                // connection: nothing drawn from the last one has a true id.
                _views.Arrive(new Dictionary<uint, uint>());
                _owned.Clear();
                ForgetLocks();
                ForgetPorts();
                _views.Gently = false;
                LeaveBerth();
                _timeline.Clear();
                _dragging = 0;
                _views.NoDrags();
                _predictor.Reset();
                _rover.Reset();
                _ship.Reset();
                _seat = 0;
                _seatVehicle = 0;
                _groundCame = false;
                _ahead = null;
                _aheadFrames.Clear();
                _aheadWork = null;
                return false;
            case Msg.Pack:
                _placed[frame.Type] = frame.Bytes;
                _landingWork = Fetch(PackName.Read(frame.Reader)).GetEnumerator(); // no frame after it counts before it is here
                return true;
            case Msg.Terrain:
                _groundCame = true;
                _standIn = false;
                _fogDensity = -1;
                _placed[frame.Type] = frame.Bytes;
                return false;
            case Msg.Colliders:
            case Msg.Props:
                // Open space has none, and the planet keeps its own.
                if (InSpace && !_placing) return true;
                _placed[frame.Type] = frame.Bytes;
                return false;
            case Msg.Transfer:
                OnTransfer(Decode.Transfer(frame.Reader));
                return true;
            case Msg.Queue:
                Queue queue = Decode.Queue(frame.Reader);
                if (queue.For == Queue.Arrival) AtTheBorder(queue);
                else _queue = queue.Position > 0 ? queue : null;
                return true;
            case Msg.PlaceData:
            {
                ushort type = Decode.PlaceData(frame.Reader, out _);
                byte[] inner = frame.Bytes[2..];
                if (_ahead?.Space != false) return true;
                if (!_standIn && _placed.TryGetValue(type, out byte[] have) && have.AsSpan().SequenceEqual(inner)) return true; // drawn already
                _aheadFrames.Enqueue(new Net.Frame(type, inner));
                return true;
            }
        }
        return false;
    }

    /// <summary>After `defs` of a full join: where we are. Also on a host that is alone, which has one place and no way out.</summary>
    private void TravelDefs(Defs defs)
    {
        List<PlaceDef> places = defs.Places;
        if (places == null) return;
        PlaceDef planet = places.Find(p => p.Id == defs.Planet?.Id);
        if (_groundCame || _drawn == null) _drawn = planet;
        else _drawn = places.Find(p => p.Id == _drawn.Id) ?? planet;
        SetPlace(_groundCame ? planet : places.Find(p => p.Space));
        UseGround(); // it came before the definitions
        UseColliders(_planetColliders);
        if (_groundCame || _drawnField != null) return;
        // Signed in out here: until its terrain comes, the planet is a ball.
        _standIn = true;
        _drawnField = Ball(_drawn?.Radius ?? TerrainField.HavenRadius);
        LoadStage(BuildWorld());
    }

    private SolarSystem _solar; // the sun and the planets, where a system came with the definitions
    private float _air = 1;     // how much of a planet's sky is over us

    private void SkyDefs(Defs defs)
    {
        _solar?.QueueFree();
        _solar = null;
        if (defs.Places == null || defs.Places.Count < 3) return;
        AddChild(_solar = new SolarSystem(defs.Places, _ui.Root));
    }

    private void SkyFrame()
    {
        if (_solar == null || !_worldBuilt) return;
        _solar.Chosen = _map.ChosenBody;
        _solar.Look(GetViewport().GetCamera3D(), _air, _planet, _sun, !ModalOpen && !_map.Open && !Flag("-uiNoMarkers"), _here, _drawn);
    }

    private void SetPlace(PlaceDef place)
    {
        _here = place;
        TurnFrame();
        Frame.Middles = place?.Space != true ? new[] { Vec3.Zero }
            : _character.Defs.Places.Where(p => !p.Space).Select(MiddleOf).ToArray();
        _ship.Walls = WallsOf(place, _character.Defs.Places);
        _ship.Zones = PlaceDef.CruiseZones(_character.Defs.Places, place);
        DrawStations();
        GD.Print($"travel: in {place?.Id ?? "a world of its own"}");
    }

    /// <summary>Where a ship that may not cross stops, seen from place.</summary>
    internal static TravelWall[] WallsOf(PlaceDef place, List<PlaceDef> places)
    {
        if (place == null || places == null) return Array.Empty<TravelWall>();
        if (!place.Space) return new[] { new TravelWall(Vec3.Zero, place.Leave + TravelWall.Past, true) };
        return places.Where(p => !p.Space).Select(p => new TravelWall(
            new Vec3(p.Origin[0] - place.Origin[0], p.Origin[1] - place.Origin[1], p.Origin[2] - place.Origin[2]),
            p.Enter - TravelWall.Past, false)).ToArray();
    }

    private void OnTransfer(Transfer t)
    {
        PlaceDef to = _character.Defs.Places?.Find(p => p.Id == t.Place);
        switch (t.Phase)
        {
            case Transfer.Approach:
                _ahead = to;
                break;
            case Transfer.Cancel:
                LeaveBerth();
                _ahead = null; // what is being built is drawn where it is: it may stay
                break;
            case Transfer.Hold:
                LeaveBerth();
                _net.Held = true;
                break;
            case Transfer.Refused:
                _net.Held = false;
                TravelNotice(t.Reason switch
                {
                    "full" => $"{to?.Name ?? t.Place} is full",
                    "downed" => "Somebody aboard is down",
                    PlaceDef.Yet => $"{to?.Name ?? t.Place} is not open yet",
                    PlaceDef.Hot => "Too hot to fly any closer",
                    "owner" => "The ship's owner is not aboard",
                    _ => $"No way through to {to?.Name ?? t.Place}",
                });
                break;
            case Transfer.Arrive:
                Arrive(t, to);
                break;
        }
        GD.Print($"travel: {t.Phase} {t.Place} {t.Reason}");
    }

    private void Arrive(Transfer t, PlaceDef to)
    {
        if (!t.Ids.TryGetValue(_net.EntityId, out uint self)) throw new WireException("transfer: an arrival without us");
        _net.Rename(self);
        _views.Arrive(t.Ids);
        _owned.Arrive(t.Ids, t.Place);
        _alarms.Arrive();
        _barred.Clear();
        ForgetPorts();
        _views.Gently = true;
        // Our seat goes along, so the next row does not look like a new seat
        // and the prediction keeps its inputs.
        _seatVehicle = t.Ids.TryGetValue(_seatVehicle, out uint ship) ? ship : 0;
        _timeline.Clear(); // the other host counts its own ticks
        _downedIds.Clear();
        _partyState.Arrive(t.Ids);
        CloseAllPanels();
        // The other place counts from elsewhere. Nothing that is drawn moves.
        PlaceDef globe = to?.Space == true ? _here : to; // one of the two is always open space
        var by = new Crossing(t.Turn == null ? Quat.Identity : new Quat(t.Turn[0], t.Turn[1], t.Turn[2], t.Turn[3]), SolarSystem.At(t.Offset),
            t.Spin == null ? Vec3.Zero : SolarSystem.At(t.Spin), to?.Space == true && globe != null ? globe.Middle - to.Middle : Vec3.Zero);
        Frame.Origin = by.Pos(Frame.Origin);
        _ship.Cross(by);
        _rodeAt = by.Pos(_rodeAt);
        _groundCame = to?.Space == false;
        SetPlace(to);
        UseGround();
        UseColliders(_planetColliders);
        _ahead = null;
        TravelNotice(to?.Name ?? t.Place);
        _net.Held = false;
        _net.Send(Encode.TransferReady(t.Id));
    }

    private void TravelNotice(string text)
    {
        _interact.Notice = text;
        _noticeUntil = Clock.Now + 4;
    }

    /// <summary>Per frame: a step of the place ahead, and air that ends.</summary>
    private void TravelFrame()
    {
        if (!_worldBuilt) return;
        if (_stationWork != null)
        {
            if (!_stationWork.MoveNext()) _stationWork = null;
        }
        else if (_aheadWork != null)
        {
            if (!_aheadWork.MoveNext()) _aheadWork = null;
        }
        else if (_aheadFrames.TryDequeue(out Net.Frame next)) _aheadWork = Place(next).GetEnumerator();

        // A planet's fog and its blue sky are its air. From space the one
        // would hide the planet and the other the stars.
        float air = AirAt((float)((Frame.Where(_camera.GlobalPosition) - MiddleOf(_drawn)).Length - _drawnField.Datum), _drawnField.Fine);
        _air = air; // also without fog: signed in out here, no planet has brought its own yet
        if (_environment?.Environment is not { FogEnabled: true } env) return;
        if (_fogDensity < 0) _fogDensity = env.FogDensity;
        if (_fogDensity * air == env.FogDensity) return;
        env.FogDensity = _fogDensity * air;
        (env.Sky?.SkyMaterial as ShaderMaterial)?.SetShaderParameter("air", air);
    }

    /// <summary>How much of the air is left this high over the datum: all of it at 40 m, none at 250. More where there are mountains.</summary>
    internal static float AirAt(float h, FineGround ground = null) =>
        ground == null ? 1 - Mathf.SmoothStep(40f, 250f, h) : 1 - Mathf.SmoothStep(300f, 1300f, h - (float)(ground.High - ground.Datum) * .5f); // over its mountains

    /// <summary>One frame of a planet not drawn before, a step at a time.</summary>
    private IEnumerable<int> Place(Net.Frame frame)
    {
        foreach (int step in PlaceSteps(frame)) yield return step;
        _placed[frame.Type] = frame.Bytes; // only now: a new join may cut it short
    }

    private IEnumerable<int> PlaceSteps(Net.Frame frame)
    {
        if (frame.Type == Msg.Props)
        {
            Prop[] props = Decode.Props(frame.Reader);
            foreach (int step in _structures.BuildProps(props, true)) yield return step;
            _propColliders = SolidProps(props);
            yield break;
        }
        if (frame.Type == Msg.Pack)
        {
            foreach (int step in Fetch(PackName.Read(frame.Reader))) yield return step;
            yield break;
        }
        if (frame.Type != Msg.Terrain)
        {
            _placing = true;
            try { HandleFrame(frame); }
            finally { _placing = false; }
            yield break;
        }
        TerrainMsg t = Decode.Terrain(frame.Reader);
        _drawnField = Ground(t);
        _drawn = _ahead ?? _drawn;
        _standIn = false;
        TurnFrame();
        DrawStations();
        foreach (int step in BuildWorld()) yield return step;
        _fogDensity = -1;
        foreach (int step in Dress()) yield return step;
    }

    /// <summary>The land, the water, the sky and what grows, by the planet that is drawn.</summary>
    private IEnumerable<int> Dress()
    {
        string id = _drawn?.Id ?? _character.Defs?.Planet?.Id ?? "haven";
        if (_drawnField.Fine != null)
        {
            WorldLook.Over(id, _environment.Environment, _sun);
            _planet.AddChild(new Node3D { Name = "TidalFlats" }); // Boot asks for it: the planet is dressed
            return System.Array.Empty<int>();
        }
        return id == "haven"
            ? HavenCoast.Install(_planet, _drawnField, _environment.Environment, _sun, _net.WorldSeed,
                HavenGrove.Create(_assets, _drawnField, _net.WorldSeed, _rocks.Colliders), _character.Defs.Security.Any(s=>s.Zone=="south00"), _assets)
            : WorldLook.Install(id, _planet, _drawnField, _environment.Environment, _sun, _net.WorldSeed, _character.Defs, _drawn, _assets);
    }

    // ---- the rig --------------------------------------------------------------
    //
    // -rigTravel <seconds>: walk to our own ship, fly out into space, on for
    // that long, and back to the planet; quit 0 when both borders were crossed.
    // -rigStation: up to the station over the port instead, land, walk, and quit there.
    // With -rigCruise <planet>: to that planet, over its border and to its station.
    // -rigTravelShots <dir>: a picture on the way at each stage.

    private Vec3? _rigCourse; // where the nose goes; null = the player flies

    private bool _rigHovers;  // with thrust and lift, the nose along the course all the time
    private Vec3? _rigSpeed;  // the velocity to have; the nose then only rests along the course

    private void RigPilot(ref FlightInput inp)
    {
        if (_rigCourse is not Vec3 course || !_ship.Ready) return;
        ShipSimState s = _ship.State;
        bool hold = false;
        if (_rigSpeed is Vec3 want) // thrust is along the nose: point it at what is missing
        {
            Vec3 missing = want - s.Vel;
            hold = missing.Length < 1;
            if (!hold && !_rigHovers) course = missing;
        }
        Vec3 d = Quat.Rotate(new Quat(-s.Quat.X, -s.Quat.Y, -s.Quat.Z, s.Quat.W), course.Normalized());
        inp.YawRate = Math.Clamp(3 * Math.Atan2(d.X, d.Z), -2, 2);
        inp.PitchRate = Math.Clamp(-3 * Math.Atan2(d.Y, d.Z), -2, 2);
        inp.Thrust = d.Z > 0.95 && !hold ? 1 : 0;
        inp.Boost = _rigSpeed == null || _rigSpeed.Value.Length > FlightRules.Vmax;
        if (!_rigHovers || _rigSpeed is not Vec3 goal) return;
        // As a player flies it: the nose where it looks, thrust and lift for the way.
        Vec3 off = goal - s.Vel;
        inp.PitchRate = Math.Clamp(-3 * Math.Atan2(d.Y, Math.Sqrt(d.X * d.X + d.Z * d.Z)), -1, 1);
        inp.YawRate = Math.Clamp(inp.YawRate, -1, 1);
        inp.Thrust = Math.Clamp(Vec3.Dot(off, Quat.Rotate(s.Quat, new Vec3(0, 0, 1))), -1, 1);
        inp.Lift = Math.Clamp(Vec3.Dot(off, Quat.Rotate(s.Quat, new Vec3(0, 1, 0))), -1, 1);
    }

    private async System.Threading.Tasks.Task RigTravel(double outside)
    {
        double jump = 0, worst = 0;
        ulong before = 0;
        Vec3 last = default;
        bool seen = false;
        string shots = Arg("-rigTravelShots");
        if (shots != null && Flag("-rigLarge")) { GetWindow().Borderless = true; GetWindow().Size = new Vector2I(1920, 1080); } // on a display smaller than that
        async System.Threading.Tasks.Task<bool> Until(Func<bool> done, double seconds)
        {
            for (double end = Clock.Now + seconds; Clock.Now < end;)
            {
                if (done()) return true;
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                // Wall time: the engine caps the delta it reports.
                ulong clock = Time.GetTicksUsec();
                double took = (clock - before) / 1e6;
                before = clock;
                if (_rigCourse == null || !_ship.Ready) { seen = false; continue; }
                // What the pilot sees: how far the drawn ship is from where its speed takes it.
                Vec3 at = _here.InSystem(_ship.Smooth.Pos, Frame.Time); // one count all the way
                double off = (at - last).Length - FlightRules.VmaxBoost * took;
                if (_ship.State.Vel.Length > CruiseRules.Fast) off = 0; // RigCruise measures that
                if (seen && off > jump && _ship.State.Pos.Length > _terrain.Datum + 50) // sitting down is one, on the pad
                {
                    jump = off;
                    if (off > 1) GD.Print($"travel: jump {off:F1} m, at {_ship.State.Pos.Length:F0} m from the centre, frame {took * 1000:F0} ms, {_ship.PendingCount} inputs waiting, held {_net.Held}");
                }
                if (seen) worst = Math.Max(worst, took);
                last = at;
                seen = true;
            }
            return done();
        }
        void Shot(string name)
        {
            if (shots != null) GetViewport().GetTexture().GetImage().SavePng($"{shots}/{name}.png");
        }
        bool Fail(string why)
        {
            GD.Print($"travel: FAIL {why}");
            GetTree().Quit(1);
            return false;
        }

        if (!await Until(() => _worldBuilt && _gotSnapshot && _here != null, 60)) { Fail("no world"); return; }
        if (!_here.Space)
        {
            if (await Until(() => _seat == 0 && OnDeck, 3)) // signed in on foot at the station
            {
                for (double end = Clock.Now + 3; Clock.Now < end;) await Until(() => false, .2);
                Shot("8-again");
                GD.Print($"travel: on foot at {_predictor.State.Pos.X:F1} {_predictor.State.Pos.Z:F1}, {_views.All.Count(v => v.Type == EntityType.Ship)} ship(s)");
                if (!await RigUndock(Until)) { Fail("did not get away"); return; }
            }
            else
            {
                EntityView ship = null;
                await Until(() => (ship = _views.All.Where(v => v.Type == EntityType.Ship && _owned.Mine(v.Id) && v.Root != null)
                    .OrderByDescending(v => v.Id).FirstOrDefault()) != null, 45); // with a window its model comes late
                if (ship == null) { Fail("no ship of ours"); return; }
                await ApproachTo(ship.Root.GlobalPosition, 5f);
                _net.Send(Encode.Board(ship.Id, 1));
                if (!await Until(() => Piloting && _ship.Ready, 5)) { Fail("could not board"); return; }
                _rigCourse = new Vec3(.5, 1, .6); // clear of the station overhead
                if (!await Until(() => _ship.State.Pos.Length > _terrain.Datum + 550, 40)) { Fail("no flight"); return; }
            }
            _rigCourse = _ship.State.Pos;
            Shot("1-leaving");
            if (Flag("-rigStation") && Arg("-rigCruise") == null)
            {
                if (!await RigDock(Until, Shot)) { Fail($"not at the station, at {_ship.State.Pos.X:F0} {_ship.State.Pos.Y:F0} {_ship.State.Pos.Z:F0} at {_ship.State.Vel.Length:F0} m/s, seat {_seat}"); return; }
                GD.Print("travel: PASS docked");
                GetTree().Quit(0);
                return;
            }
            if (!await Until(() => _here?.Space == true || _berth != null, 40)) { Fail("not in space"); return; }
            if (_berth != null) // space is full: wait here, and go when it is our turn
            {
                _rigSpeed = Vec3.Zero;
                await Until(() => false, 1.5);
                Shot("1-line");
                if (!await Until(() => _turnUntil > 0, 120)) { Fail("no turn"); return; }
                await Until(() => false, .5);
                Shot("1-turn");
                _rigSpeed = null;
                if (!await Until(() => { _rigCourse = _ship.State.Pos; return _here?.Space == true; }, 50)) { Fail("not in space after our turn"); return; }
            }
        }
        else if (!await Until(() => Piloting && _ship.Ready, 10)) { Fail("not in our ship"); return; }
        Shot("2-arrived");
        if (Arg("-rigCruise") is string target)
        {
            if (!await RigCruise(target, Until, Shot)) { Fail("no cruise"); return; }
            if (Flag("-rigStation")) // on over the border of that planet, and to its first station
            {
                PlaceDef there = _character.Defs.Places.Find(p => p.Id == target);
                if (!await Until(() => { _rigCourse = MiddleOf(there) - _ship.State.Pos; return _here == there; }, 90)) { Fail("not let in"); return; }
                Shot("4-in");
                await Until(() => !_standIn && _drawn == there && _aheadFrames.Count == 0 && _aheadWork == null, 20);
                Shot("5-planet");
                GD.Print($"travel: at {there.Id}, {_ship.State.Pos.Length:F0} m from its middle, terrain {(_standIn ? "missing" : "there")}, {_views.Count} views");
                if (!await RigDock(Until, Shot)) { Fail("not at its station"); return; }
            }
            GD.Print("travel: PASS cruised");
            GetTree().Quit(0);
            return;
        }
        if (Flag("-rigWatch")) { await RigWatch(Until, Shot); GetTree().Quit(0); return; }
        if (Flag("-rigSteady")) { await RigSteady(Until, Shot); GetTree().Quit(0); return; }
        _rigCourse = _ship.State.Pos;
        double jumpOut = jump, worstOut = worst;
        await Until(() => false, outside);
        GD.Print($"travel: out: jump {jumpOut:F2} m, worst frame {worstOut * 1000:F0} ms, at {_ship.State.Pos.Length:F0} m, {_views.Count} views");
        GD.Print($"travel: in sight: {string.Join(", ", _views.All.Select(v => v.IsVehicle ? $"{v.Label} {(_owned.Mine(v.Id) ? "ours" : v.PublicKind != "" ? v.PublicKind : v.Owner)}" : v.Id == _net.EntityId ? "self" : v.Label).OrderBy(s => s, StringComparer.Ordinal))}");
        jump = worst = 0;
        if (_rigStay) { Shot("3-space"); GD.Print("travel: PASS out"); GetTree().Quit(0); return; }
        _rigCourse = _ship.State.Pos * -1;
        await Until(() => false, 3);
        Shot("3-space");
        if (!await Until(() => { _rigCourse = _ship.State.Pos * -1; return _here?.Space == false; }, 90)) { Fail("not back"); return; }
        Shot("4-back");
        if (!await Until(() => { _rigCourse = _ship.State.Pos * -1; return _ship.State.Pos.Length < _terrain.Datum + 300; }, 40)) { Fail("no approach"); return; }
        Shot("5-near");
        GD.Print($"travel: back: jump {jump:F2} m, worst frame {worst * 1000:F0} ms, at {_ship.State.Pos.Length:F0} m, {_views.Count} views, terrain {(_standIn ? "missing" : "there")}");
        GD.Print("travel: PASS");
        GetTree().Quit(0);
    }

    private bool OnDeck => _terrain.At(_predictor.State.Pos).Deck != null;

    /// <summary>To the station: to its mouth, in, down, out of the seat and a walk.</summary>
    private async System.Threading.Tasks.Task<bool> RigDock(Func<Func<bool>, double, System.Threading.Tasks.Task<bool>> until, Action<string> shot)
    {
        Deck deck = _station.Deck;
        Vec3 Way(double x, double y, double z) => deck.At(x, y, z) - deck.Pos;
        double[] pad = _station.Pads[2]; // 1 is the shuttle's
        string Local(Vec3 p)
        {
            Vec3 d = p - deck.Pos;
            return $"{Vec3.Dot(d, Way(1, 0, 0)):F1} {Vec3.Dot(d, Way(0, 1, 0)):F1} {Vec3.Dot(d, Way(0, 0, 1)):F1}";
        }
        // To a point, no faster than it can stop there.
        async System.Threading.Tasks.Task<bool> To(Vec3 at, double near, double most, double seconds)
        {
            double began = Clock.Now;
            bool there = await until(() =>
            {
                Vec3 p = _ship.State.Pos, d = at - p;
                double length = d.Length;
                if (!_here.Space) // the planet may be in between: round it, at the height of its stations
                {
                    double high = deck.Pos.Length, along = Math.Clamp(-Vec3.Dot(p, d) / (length * length), 0, 1);
                    if ((p + d * along).Length < high - 250)
                    {
                        Vec3 up = p.Normalized(), round = d - up * Vec3.Dot(d, up);
                        d = (round.Normalized() + up * Math.Clamp((high - p.Length) / 200, -1, 1)).Normalized() * length;
                    }
                }
                _rigCourse = length > 800 ? d : Way(0, 0, -1); // nose first, as one flies
                _rigSpeed = d.Normalized() * Math.Min(most, 1 + Math.Sqrt(4 * d.Length));
                return length < near;
            }, seconds);
            GD.Print($"travel: {(there ? "there" : "NOT there")} after {Clock.Now - began:F0} s, {(at - _ship.State.Pos).Length:F0} m from it, {_ship.State.Pos.Length:F0} m from the middle, {_ship.State.Vel.Length:F0} m/s, in {_here?.Id}; from the deck {Local(_ship.State.Pos)}, to {Local(at)}, moving {Local(_ship.State.Vel + deck.Pos)}");
            return there;
        }
        // Out in front of the mouth first: the hangar has a floor and a back.
        // Stops, nose to the station.
        async System.Threading.Tasks.Task<bool> Face(Vec3 dir)
        {
            _rigSpeed = Vec3.Zero;
            _rigCourse = dir;
            return await until(() => _ship.State.Vel.Length < 1.5 && Vec3.Dot(Quat.Rotate(_ship.State.Quat, new Vec3(0, 0, 1)), dir.Normalized()) > .995, 25);
        }
        if (!await To(deck.At(90, 40, 330), 40, 78, _here.Space ? 90 : 330) || !await Face(deck.At(0, 5, 0) - _ship.State.Pos)) return false;
        shot("3-far");
        if (!await To(deck.At(pad[0], 6, 110), 6, 30, 60)) return false;
        if (!await Face(Way(0, 0, -1))) return false;
        shot("4-mouth");
        // The first place nobody's ship is on, as a player would look for one.
        IEnumerable<(EntityView View, double Off)> Ships(double x, double z) => _views.All.Where(v => v.IsVehicle && v.Root != null && !_owned.Mine(v.Id))
            .Select(v => (v, (double)v.Root.GlobalPosition.DistanceTo(Frame.Draw(deck.At(x, 1, z)))));
        pad = new[] { 2, 0, 4, 3 }.Select(i => _station.Pads[i]).FirstOrDefault(p => Ships(p[0], p[1]).All(o => o.Off > 9)) ?? pad;
        if (!await To(deck.At(pad[0], 5, 34), 3, 7, 60)) return false;
        shot("5-entering");
        // Through the field to over its place; hands off, so that it stops and rights itself; and down.
        _rigHovers = true;
        bool down = await until(() =>
        {
            Vec3 off = deck.At(pad[0], 0, pad[1]) - _ship.State.Pos, flat = off - deck.Up * Vec3.Dot(off, deck.Up);
            _rigCourse = flat; // it has thrust along its nose and lift, nothing sideways
            _rigSpeed = flat.Normalized() * Math.Min(6, .5 * flat.Length);
            return flat.Length < 2;
        }, 40);
        _rigCourse = _rigSpeed = null;
        down = down && await until(() => _ship.State.Vel.Length < .1 && Vec3.Dot(Quat.Rotate(_ship.State.Quat, new Vec3(0, 1, 0)), deck.Up) > .999, 10);
        if (down)
        {
            Vec3 nose = Quat.Rotate(_ship.State.Quat, new Vec3(0, 0, 1));
            (_rigCourse, _rigSpeed) = (nose, deck.Up * -3);
            down = await until(() => _ship.State.Grounded, 10);
            _rigCourse = _rigSpeed = null;
            down = down && await until(() => _ship.State.Grounded && _ship.State.Vel.Length < .05, 10);
        }
        _rigHovers = false;
        if (!down)
        {
            GD.Print($"travel: not landed: {Local(_ship.State.Pos)} from the deck, {_ship.State.Vel.Length:F2} m/s, {Local(deck.Pos + _ship.State.Vel)}, grounded {_ship.State.Grounded}, for {pad[0]} {pad[1]}; ships near: "
                + string.Join(", ", Ships(pad[0], pad[1]).Where(o => o.Off < 25).Select(o => $"{o.View.Def} of '{o.View.Owner}' {o.View.PublicKind} {o.Off:F0} m")));
            return false;
        }
        shot("6-landed");
        GD.Print($"travel: landed at {Local(_ship.State.Pos)} of the deck, for {pad[0]} {pad[1]}");
        _rigCourse = null;
        _rigSpeed = null;
        _net.Send(Encode.Disembark());
        if (!await until(() => _seat == 0 && OnDeck && _predictor.State.Grounded, 5)) return false;
        await ApproachTo(Frame.Draw(deck.At(_station.Arrive[0], 0, _station.Arrive[1])), 2f);
        double worst = 0;
        await until(() => { worst = Math.Max(worst, Math.Abs(Vec3.Dot(_predictor.State.Pos - deck.Pos, deck.Up))); return false; }, 1);
        shot("7-deck");
        _fps.FaceToward(Eye, Frame.Draw(deck.At(6, 3, 24)));
        await until(() => false, .5);
        shot("7-out");
        GD.Print($"travel: stands at {_predictor.State.Pos.X:F1} {_predictor.State.Pos.Z:F1}, {worst * 1000:F0} mm off the floor");
        return worst < .05 && _predictor.State.Grounded;
    }

    /// <summary>To our parked ship, in, and out of the mouth.</summary>
    private async System.Threading.Tasks.Task<bool> RigUndock(Func<Func<bool>, double, System.Threading.Tasks.Task<bool>> until)
    {
        EntityView ship = _views.All.FirstOrDefault(v => v.Type == EntityType.Ship && _owned.Mine(v.Id) && v.Root != null);
        if (ship == null) return false;
        await ApproachTo(ship.Root.GlobalPosition, 5f);
        _net.Send(Encode.Board(ship.Id, 1));
        if (!await until(() => Piloting && _ship.Ready, 5)) return false;
        Deck deck = _station.Deck;
        _rigCourse = deck.At(0, .55, 1) - deck.Pos;
        bool ok = await until(() =>
        {
            Vec3 p = _ship.State.Pos - deck.Pos;
            _rigCourse = deck.At(0, Vec3.Dot(p, deck.Up) > 5 ? 0 : .55, 1) - deck.Pos;
            return Vec3.Dot(p, deck.North) > 60;
        }, 30);
        if (!ok) return false;
        // Around the hangar, not through it.
        return await until(() => { _rigCourse = deck.At(1, 0, .2) - deck.Pos; return Vec3.Dot(_ship.State.Pos - deck.Pos, deck.East) > 150; }, 20);
    }

    /// <summary>
    /// How far the cockpit moves before the pilot's eye, which shall be not at
    /// all: at rest and at 40 m/s, wherever we signed in (-rigSteady). And how far
    /// a thing that floats out there, and the scenery, move when the origin does.
    /// </summary>
    /// <summary>How far the eye moves in the ship from one frame to the next, and the ship in the eye's picture, looking about included.</summary>
    private sealed class CockpitWatch
    {
        private readonly Boot _boot;
        private Vector3? _last, _lastEye;
        public double Worst, Turned;
        /// <summary>How far the hull turned in one frame beyond what a ship can, in degrees (#352).</summary>
        public double Spun;
        private Basis? _lastHull;
        private ulong _clock;
        public int Frames;
        public CockpitWatch(Boot boot) => _boot = boot;

        public void Frame()
        {
            if (!_boot._views.TryGet(_boot._seatVehicle, out EntityView ship) || ship.Root == null) { _last = _lastEye = null; _lastHull = null; return; }
            Vector3 seen = _boot._camera.GlobalTransform.AffineInverse() * ship.Root.GlobalPosition;
            Vector3 eye = ship.Root.GlobalTransform.AffineInverse() * _boot._camera.GlobalPosition;
            if (_last is Vector3 was && (seen - was).Length() is var turn && turn > Turned)
            {
                Turned = turn;
                if (turn > .1) GD.Print($"travel: the view turns {turn:F2} m in frame {Frames}, eye basis {_boot._camera.GlobalBasis.Z}, hull {ship.Root.GlobalBasis.Z}, cruising {ship.Cruising}, {(Where: _boot._ship.State.Vel.Length, Seat: _boot._seat)}");
            }
            if (_lastEye is Vector3 at) Worst = Math.Max(Worst, (eye - at).Length());
            ulong clock = Time.GetTicksUsec();
            Basis hull = ship.Root.GlobalBasis.Orthonormalized();
            if (_lastHull is Basis had)
            {
                double spun = Mathf.RadToDeg(new Quaternion(had).AngleTo(new Quaternion(hull)) - FlightRules.AngvelMax * (clock - _clock) / 1e6);
                if (spun > 5 && spun > Spun) GD.Print($"travel: the ship spins {spun:F0} degrees in frame {Frames}, nose {hull.Z}");
                Spun = Math.Max(Spun, spun);
            }
            _lastHull = hull;
            _clock = clock;
            _last = seen;
            _lastEye = eye;
            Frames++;
        }
    }

    /// <summary>In cruise to the border of a place: out of it by key on the way, and at the place's zone.</summary>
    private async System.Threading.Tasks.Task<bool> RigCruise(string id, Func<Func<bool>, double, System.Threading.Tasks.Task<bool>> until, Action<string> shot)
    {
        PlaceDef there = _character.Defs.Places.Find(p => p.Id == id);
        Vec3 at = SolarSystem.At(there.Origin);
        var watch = new CockpitWatch(this);
        double top = 0, start = Clock.Now, jump = 0, slowSince = double.MaxValue;
        Vec3 last = default;
        ulong clock = 0;
        bool seen = false, fastInside = false;
        bool Fly()
        {
            _rigCourse = at - _ship.State.Pos;
            watch.Frame();
            double speed = _ship.State.Vel.Length, now = Clock.Now;
            top = Math.Max(top, speed);
            fastInside |= _rigCourse.Value.Length < there.Enter + CruiseRules.Clear && speed > CruiseRules.Fast;
            slowSince = speed > CruiseRules.Fast ? double.MaxValue : Math.Min(slowSince, now);
            // Slow for a second: a correction shows as before, as a step beyond its speed.
            ulong ticks = Time.GetTicksUsec();
            Vec3 drawn = _ship.Smooth.Pos;
            if (seen && now - slowSince > 1) jump = Math.Max(jump, (drawn - last).Length - FlightRules.VmaxBoost * (ticks - clock) / 1e6);
            clock = ticks;
            last = drawn;
            seen = true;
            return false;
        }
        // The pilot's key, again and again until it takes: each time it says why not.
        var said = new List<string>();
        async System.Threading.Tasks.Task<bool> Press(double seconds)
        {
            for (double end = Clock.Now + seconds; !_cruiseOn && Clock.Now < end; await until(() => Fly() || _cruiseOn, 1))
            {
                _interact.Notice = "";
                CruiseKey(0);
                if (_interact.Notice != "" && !said.Contains(_interact.Notice)) { said.Add(_interact.Notice); shot($"cruise-0-{said.Count}"); }
            }
            return _cruiseOn;
        }
        _map.PressBody(id);
        _rigCourse = at - _ship.State.Pos;
        if (!await Press(60)) return false;
        GD.Print($"travel: before that it says: {string.Join(" | ", said)}");
        await until(Fly, 2.5);
        shot("cruise-1-charging");
        if (!await until(() => Fly() || _ship.State.Cruising, 10)) return false;
        GD.Print($"travel: cruise after {Clock.Now - start:F1} s");
        await until(Fly, 12);
        shot("cruise-2-fast");
        double fast = _ship.State.Vel.Length;
        CruiseKey(0);
        await until(Fly, 2);
        double slow = _ship.State.Vel.Length;
        await until(Fly, 1);
        shot("cruise-3-out");
        if (!await Press(5) || !await until(() => Fly() || _ship.State.Cruising, 20)) return false;
        // What the screen says is left, half a minute on, and what was.
        await until(Fly, 30);
        shot("cruise-4-far");
        double guess = _timeLeft, asked = Clock.Now;
        double Zone() => _rigCourse.Value.Length - there.Enter - CruiseRules.Clear;
        if (!await until(() => Fly() || Zone() < 9000, 400)) return false;
        shot("cruise-5-near");
        if (!await until(() => Fly() || Zone() < -300, 60)) return false;
        shot("cruise-6-there");
        await until(() => Fly() || _rigCourse.Value.Length < there.Enter + 20, 30);
        GD.Print($"travel: cruised to {id} in {Clock.Now - start:F0} s, top {top:F0} m/s; by key from {fast:F0} to {slow:F1} m/s in 2 s; {(fastInside ? "fast" : "slow")} in the zone; " +
            $"cockpit moves {watch.Worst * 1000:F2} mm in {watch.Frames} frames ({watch.Turned * 1000:F2} mm in the picture); slow, jump {jump:F2} m");
        GD.Print($"travel: said {guess:F0} s were left, it was {Clock.Now - asked:F0}; the key is {(_cruiseOn ? "still on" : "off")}");
        _rigCourse = _ship.State.Pos - at; // away from it, to see the mark at the edge of the screen
        await until(() => { watch.Frame(); return false; }, 5);
        shot("cruise-7-turned");
        return !_ship.State.Cruising && !_cruiseOn;
    }

    /// <summary>Stands still, nose to the nearest other ship that somebody flies: how its cruise drive looks from outside.</summary>
    private async System.Threading.Tasks.Task RigWatch(Func<Func<bool>, double, System.Threading.Tasks.Task<bool>> until, Action<string> shot)
    {
        EntityView other = null;
        bool Look()
        {
            Vec3 me = _ship.State.Pos;
            other = _views.All.Where(v => v.Type == EntityType.Ship && v.Root != null && v.Id != _seatVehicle && !string.IsNullOrEmpty(v.Owner))
                .OrderBy(v => (Frame.Where(v.Root.GlobalPosition) - me).Length).FirstOrDefault();
            _rigSpeed = Vec3.Zero;
            if (other != null) _rigCourse = Frame.Where(other.Root.GlobalPosition) - me;
            return false;
        }
        double Off() => (Frame.Where(other.Root.GlobalPosition) - _ship.State.Pos).Length;
        _rigCourse = new Vec3(1, -.2, .3); // first away from the station, where no ship cruises
        await until(() => false, 25);
        if (!await until(() => Look() || other?.Charging == true, 110)) { GD.Print("travel: FAIL nobody charges"); return; }
        GD.Print($"travel: at {Clock.Now:F0} s a ship charges {Off():F0} m from here");
        foreach (double wait in new[] { .7, 2.8 }) { await until(Look, wait); shot($"watch-{wait}"); }
        await until(() => Look() || other?.Cruising == true, 5);
        await until(Look, .1);
        GD.Print($"travel: it cruises, {Off():F0} m from here");
        shot("watch-leap");
        await until(Look, 1);
        shot("watch-after");
        GD.Print("travel: PASS watched");
    }

    private async System.Threading.Tasks.Task RigSteady(Func<Func<bool>, double, System.Threading.Tasks.Task<bool>> until, Action<string> shot)
    {
        var floats = new Node3D { Position = _camera.GlobalPosition };
        AddChild(floats);
        Vector3 left = floats.Position;
        Vec3 origin = Frame.Origin;
        int moves = 0;
        double slip = 0;
        foreach (bool moving in new[] { false, true })
        {
            _rigCourse = (SolarSystem.At(_character.Defs.Places.Find(p => p.Closed == PlaceDef.Hot).Origin) - _ship.State.Pos).Normalized();
            _rigSpeed = _rigCourse.Value * (moving ? 40 : 0);
            await until(() => (_ship.State.Vel - _rigSpeed.Value).Length < 1.5, 20);
            if (!moving) _rigCourse = _rigSpeed = null;
            await until(() => false, 1); // the nose comes to rest
            Vector3 low = Vector3.Inf, high = -Vector3.Inf;
            int frames = 0;
            await until(() =>
            {
                Vector3 seen = _camera.GlobalTransform.AffineInverse() * _views.All.First(v => v.Id == _seatVehicle).Root.GlobalPosition;
                low = low.Min(seen);
                high = high.Max(seen);
                if ((Frame.Origin - origin).Length > 0) { moves++; left += Frame.Way(origin - Frame.Origin); origin = Frame.Origin; }
                slip = Math.Max(slip, floats.Position.DistanceTo(left));
                frames++;
                return false;
            }, 5);
            GD.Print($"travel: cockpit {(moving ? "at 40 m/s" : "at rest")} moves {(high - low).Length() * 1000:F2} mm in {frames} frames, {_ship.State.Pos.Length:F0} m out, origin {Frame.Origin.Length:F0} m");
            shot(moving ? "steady-moving" : "steady-rest");
        }
        GD.Print($"travel: the origin moved {moves} times, and what stands still by {slip * 1000:F2} mm");
        floats.QueueFree();
    }

    private readonly bool _rigStay = Flag("-rigTravelStay"); // ends in space, for a sign-in there

    /// <summary>The picture round another point is the same picture (Frame.Origin).</summary>
    private static void OriginChecks(Action<string, bool> Check)
    {
        Vec3 was = Frame.Origin;
        Frame.Origin = Vec3.Zero;
        Vec3[] middles = Frame.Middles;
        Frame.Middles = new[] { Vec3.Zero, new Vec3(-48500, 32000, -138300) };
        Check("origin: near any planet it is that planet's middle", (Frame.OriginFor(new Vec3(-48500, 34500, -138300)) - Frame.Middles[1]).Length == 0);
        Check("origin: it stays at zero around Haven and its station", Frame.OriginFor(new Vec3(0, 7900, 0)).Length == 0);
        var far = new Vec3(188100.2, 179300.4, 149900.6);
        Frame.Origin = Frame.OriginFor(far);
        Check("origin: it comes along to the sun", Frame.Origin.Length > 290000 && Frame.Draw(far).Length() < 1);
        Check("origin: and waits while we are near it", (Frame.OriginFor(far + new Vec3(1500, 0, 0)) - Frame.Origin).Length == 0
            && (Frame.OriginFor(far + new Vec3(2500, 0, 0)) - Frame.Origin).Length > 2000);
        Check("origin: a point drawn 100 m away is itself to a tenth of a millimetre",
            (Frame.Where(Frame.Draw(far + new Vec3(100.123, 0, 0))) - far - new Vec3(100.123, 0, 0)).Length < 1e-4);
        Check("origin: up is still away from the middle", Frame.Up(Frame.Draw(far)).DistanceTo(Frame.ToGodot(far.Normalized())) < 1e-6);
        // A wall 10 m ahead, and one behind: seen from out there as from here.
        var wall = new Sim.Collider { Kind = Sim.ColliderKind.Box, Center = far + new Vec3(10, 0, 0), Half = new Vec3(1, 3, 3), Rot = Quat.Identity };
        var ball = new TerrainField(Enumerable.Repeat(150.0, Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid).ToArray(), 150);
        Vector3 eye = Frame.Draw(far);
        Check("origin: a wall stops a hand where it stands",
            Math.Abs(ViewModel.Blocked(eye, Vector3.Right, 20, new[] { wall }, ball) - 8.95) < .001
            && float.IsInfinity(ViewModel.Blocked(eye, Vector3.Left, 20, new[] { wall }, ball)));
        Check("origin: open space hides no sound", !Sfx.Occluded(eye, eye + Vector3.Left * 40, new[] { wall }, ball)
            && Sfx.Occluded(eye, eye + Vector3.Right * 40, new[] { wall }, ball));
        Frame.Origin = new Vec3(9000, 0, 0);
        Check("origin: it goes back to zero on the way home, and not to and fro",
            Frame.OriginFor(new Vec3(7600, 0, 0)).Length > 0 && Frame.OriginFor(new Vec3(7400, 0, 0)).Length == 0);
        Frame.Origin = was;
        Frame.Middles = middles;
    }

    /// <summary>A planet that turns, and what crosses its border (docs/SOLAR-SYSTEM.md).</summary>
    private static void TurnChecks(Action<string, bool> Check)
    {
        var clock = new SkyClock();
        clock.Tell(1000, 5);
        Check("clock: it runs on from what the servers said", Math.Abs(clock.At(8) - 1003) < 1e-9);
        clock.At(68); // as every frame asks
        clock.Tell(1063.3, 68);
        Check("clock: a small difference goes away and is no leap", Math.Abs(clock.At(68.01) - 1063.01) < .01 && Math.Abs(clock.At(98) - 1093.3) < .01);
        clock.Tell(5000, 100);
        Check("clock: a large one is another time", clock.At(100) == 5000);

        var globe = new PlaceDef { Id = "haven", Radius = 1500, Origin = new double[] { 300, -200, 90000 }, Day = new DayDef { Length = 5400, Pole = new[] { 0, .6, -.8 } } };
        double t = 1766700000 + 1234.5, w = 2 * Math.PI / 5400;
        Check("day: back where it was after one, and across from it after half", (globe.InSystem(new Vec3(0, 1500, 0), t) - globe.InSystem(new Vec3(0, 1500, 0), t + 5400)).Length < 1e-3
            && Math.Abs((globe.InSystem(new Vec3(1500, 0, 0), t) - globe.InSystem(new Vec3(1500, 0, 0), t + 2700)).Length - 3000) < 1e-3);
        var there = new Vec3(0, 2000, 1500);
        Vec3 pole = SolarSystem.At(globe.Day.Pole), moved = (globe.InSystem(there, t + .5) - globe.InSystem(there, t - .5)), rides = Vec3.Cross(pole * w, Quat.Rotate(globe.Turn(t), there));
        Check("day: by the right hand about the pole", (moved - rides).Length < 1e-4 && rides.Length > 1);

        // Out over the border as the server says it, and in the picture nothing has moved.
        var (origin, turn, home) = (Frame.Origin, Frame.Turn, Frame.Home);
        (Frame.Origin, Frame.Turn, Frame.Home) = (Vec3.Zero, Quat.Identity, Vec3.Zero);
        var tilt = new Quat(.5, -.5, .5, .5);
        var ship = new ShipPredictor();
        ship.Seed(Ball(1500));
        ship.Smooth.Stepped(there, tilt);
        var rest = new Vec3(3, 40, -7);
        Vector3 seen = Frame.Draw(there);
        Basis lay = Frame.Lies(ship.Smooth.Rot);
        var outward = new Crossing(globe.Turn(t), globe.Middle, pole * w, globe.Middle);
        ship.Smooth.Cross(outward);
        Vec3 at = outward.Pos(there), vel = outward.Vel(rest, at);
        (Frame.Origin, Frame.Turn, Frame.Home) = (outward.Pos(Frame.Origin), globe.Turn(t).Back, globe.Middle);
        Check("border: the ship is drawn where it was, as it lay", Frame.Draw(ship.Smooth.Pos).DistanceTo(seen) < 1e-3 && Frame.Lies(ship.Smooth.Rot).IsEqualApprox(lay));
        Check("border: and stands where the system has it", (at - globe.InSystem(there, t)).Length < 1e-6 && (Frame.Native(at) - there).Length < 1e-6);
        Vec3 later = globe.InSystem(there + rest * .001, t + .001);
        Check("border: with the speed it has out there, the ground's under it", ((later - at) * 1000 - vel).Length < .01);
        Check("turned: a point, a way and an attitude come back from the picture as they were",
            (Frame.Where(Frame.Draw(at + rest)) - at - rest).Length < 1e-3 && (Frame.Sense(Frame.Way(rest)) - rest).Length < 1e-4
            && Quat.Rotate(Frame.Attitude(Frame.Lies(tilt)), rest) is var held && (held - Quat.Rotate(tilt, rest)).Length < 1e-3);
        var inward = new Crossing(globe.Turn(t).Back, Quat.Rotate(globe.Turn(t).Back, globe.Middle * -1), pole * -w, Vec3.Zero);
        Vec3 again = inward.Pos(at);
        Check("border: back in, it is as if nobody had gone", (again - there).Length < 1e-6 && (inward.Vel(vel, again) - rest).Length < 1e-6);
        (Frame.Origin, Frame.Turn, Frame.Home) = (origin, turn, home);
    }

    private static void TravelChecks(Action<string, bool> Check)
    {
        var haven = new PlaceDef { Id = "haven", Radius = 1500, Leave = 2850, Enter = 2750 };
        var space = new PlaceDef { Id = "space" };
        var places = new List<PlaceDef> { haven, space };
        ShipSimState At(double r, double v) => new ShipSimState { Pos = new Vec3(0, r, 0), Vel = new Vec3(5, v, 0), Quat = Quat.Identity };
        ShipSimState s = At(2960, 40);
        WallsOf(haven, places)[0].Hold(ref s);
        Check("travel: leaving, a ship stops 100 m past the border and slides", Math.Abs(s.Pos.Y - 2950) < 1e-9 && s.Vel.Y == 0 && s.Vel.X == 5);
        s = At(2640, -40);
        WallsOf(space, places)[0].Hold(ref s);
        Check("travel: entering, the same from outside", Math.Abs(s.Pos.Y - 2650) < 1e-9 && s.Vel.Y == 0 && s.Vel.X == 5);
        s = At(2640, 40);
        WallsOf(haven, places)[0].Hold(ref s);
        Check("travel: no wall before it", s.Pos.Y == 2640 && s.Vel.Y == 40);
        Check("travel: a world of its own has none", WallsOf(null, places).Length == 0);
        var far = new PlaceDef { Id = "tidemark", Origin = new double[] { 0, 9000, 0 }, Radius = 1500, Enter = 2750, Closed = PlaceDef.Yet };
        places.Add(far);
        s = At(6400, 40);
        WallsOf(space, places)[1].Hold(ref s);
        Check("travel: a closed planet stops a ship at its border", Math.Abs(s.Pos.Y - 6350) < 1e-9 && s.Vel.Y == 0);
        Check("sky: what is farther is drawn farther, and inside the camera's reach",
            Enumerable.Range(1, 600).All(i => SolarSystem.Drawn(i * 500) > SolarSystem.Drawn(i * 500 - 500)) && SolarSystem.Drawn(1e9f) <= 9500);
        OriginChecks(Check);
        TurnChecks(Check);
        CruiseChecks(Check);
        Check("travel: the air ends below the border", AirAt(0) == 1 && AirAt(1250) == 0);
    }
}
