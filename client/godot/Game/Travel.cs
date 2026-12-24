// The game's half of a crossing between two hosts of the server mesh
// (docs/SERVER-MESH.md "Wire"): only with -mesh, a development switch, which
// asks for it with ?mesh=1. Without it nothing here runs.
//
// The pilot flies on through all of it. The prediction keeps its inputs, the
// planet is drawn where it is from either side, and the ship and its pilot
// only change their ids.
//
// ponytail: every place has the same origin today, and the simulation wants
// its planet at zero (server.NewSpace), so an offset other than zero is
// reported and not applied. A second planet needs both.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private readonly bool _mesh = Flag("-mesh");
    private PlaceDef _here;           // where we are; null until defs, and on a world that is alone
    private PlaceDef _ahead;          // the place of the latest approach
    private bool _groundCame;         // this join sent a terrain: we are on a planet
    private bool _standIn;            // the planet drawn is a smooth ball: its terrain was never sent
    private float _fogDensity = -1;   // the planet's own, at the ground
    private readonly Dictionary<ushort, byte[]> _placed = new(); // the frames the scenery was built from
    private readonly Queue<Net.Frame> _aheadFrames = new();
    private IEnumerator<int> _aheadWork;
    private bool _placing;            // the frame in hand is a planet's, wherever we are

    private string TravelUrl(string url) => _mesh ? url + (url.Contains('?') ? "&" : "?") + "mesh=1" : url;

    /// <summary>Looks at a frame before the game does. True: it was for here.</summary>
    private bool TravelFrame(Net.Frame frame)
    {
        switch (frame.Type)
        {
            case Msg.HelloAck:
                // A full join, perhaps on another host in the middle of a
                // connection: nothing drawn from the last one has a true id.
                _views.Arrive(new Dictionary<uint, uint>());
                _views.Gently = false;
                _timeline.Clear();
                _predictor.Reset();
                _rover.Reset();
                _ship.Reset();
                _seat = 0;
                _seatVehicle = 0;
                _groundCame = false;
                _aheadFrames.Clear();
                _aheadWork = null;
                return false;
            case Msg.Terrain:
                _groundCame = true;
                _standIn = false;
                _fogDensity = -1;
                _placed[frame.Type] = frame.Bytes;
                return false;
            case Msg.Colliders:
            case Msg.Props:
                // Open space has none, and the planet keeps its own.
                if (_here?.Space == true && !_placing) return true;
                _placed[frame.Type] = frame.Bytes;
                return false;
            case Msg.Transfer:
                OnTransfer(Decode.Transfer(frame.Reader));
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

    /// <summary>After `defs` of a full join: where we are.</summary>
    private void TravelDefs(Defs defs)
    {
        List<PlaceDef> places = defs.Places;
        if (places == null) return;
        SetPlace(places.Find(p => _groundCame ? p.Id == defs.Planet?.Id : p.Space));
        if (_groundCame || _terrain != null) return;
        // Signed in out here: until its terrain comes, the planet is a ball.
        _standIn = true;
        double radius = places.Find(p => !p.Space)?.Radius ?? TerrainField.PlanetRadius;
        _terrain = new TerrainField(Enumerable.Repeat(radius, Face.Count * TerrainField.FaceGrid * TerrainField.FaceGrid).ToArray());
        _sfx.Terrain = _terrain;
        _hudView.Terrain = _terrain;
        LoadStage(BuildWorld());
    }

    private void SetPlace(PlaceDef place)
    {
        _here = place;
        _ship.Walls = WallsOf(place, _character.Defs.Places);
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
                _ahead = null; // what is being built is drawn where it is: it may stay
                break;
            case Transfer.Hold:
                _net.Held = true;
                break;
            case Transfer.Refused:
                _net.Held = false;
                TravelNotice(t.Reason switch
                {
                    "full" => $"{to?.Name ?? t.Place} is full",
                    "downed" => "Somebody aboard is down",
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
        if (t.Offset.Any(v => v != 0)) GD.PushError($"travel: an offset of {string.Join(",", t.Offset)} is not supported");
        if (!t.Ids.TryGetValue(_net.EntityId, out uint self)) throw new WireException("transfer: an arrival without us");
        _net.Rename(self);
        _views.Arrive(t.Ids);
        _views.Gently = true;
        // Our seat goes along, so the next row does not look like a new seat
        // and the prediction keeps its inputs.
        _seatVehicle = t.Ids.TryGetValue(_seatVehicle, out uint ship) ? ship : 0;
        _timeline.Clear(); // the other host counts its own ticks
        _downedIds.Clear();
        _partyState.OnUpdate("{}"); // ponytail: a party ends at the border until it is durable
        CloseAllPanels();
        SetPlace(to);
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
        if (!_mesh || !_worldBuilt) return;
        if (_aheadWork != null)
        {
            if (!_aheadWork.MoveNext()) _aheadWork = null;
        }
        else if (_aheadFrames.TryDequeue(out Net.Frame next)) _aheadWork = Place(next).GetEnumerator();

        // A planet's fog and its blue sky are its air. From space the one
        // would hide the planet and the other the stars.
        if (_environment?.Environment is not { FogEnabled: true } env) return;
        if (_fogDensity < 0) _fogDensity = env.FogDensity;
        float air = AirAt(_camera.GlobalPosition.Length());
        if (_fogDensity * air == env.FogDensity) return;
        env.FogDensity = _fogDensity * air;
        (env.Sky?.SkyMaterial as ShaderMaterial)?.SetShaderParameter("air", air);
    }

    /// <summary>How much of the air is left this far from the centre: all of it at 190 m, none at 400.</summary>
    internal static float AirAt(float r) => 1 - Mathf.SmoothStep(190f, 400f, r);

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
        if (frame.Type != Msg.Terrain)
        {
            _placing = true;
            try { HandleFrame(frame); }
            finally { _placing = false; }
            yield break;
        }
        TerrainMsg t = Decode.Terrain(frame.Reader);
        _terrain = TerrainField.FromWire(t.Radii, t.RadiusMin, t.RadiusMax);
        _standIn = false;
        _sfx.Terrain = _terrain;
        _hudView.Terrain = _terrain;
        foreach (int step in BuildWorld()) yield return step;
        if (_character.Defs.Planet?.Id != "haven") yield break;
        _fogDensity = -1;
        foreach (int step in HavenCoast.Install(_planet, _terrain, _environment.Environment, _sun, _net.WorldSeed)) yield return step;
    }

    // ---- the rig --------------------------------------------------------------
    //
    // -rigTravel <seconds>: walk to our own ship, fly out into space, on for
    // that long, and back to the planet; quit 0 when both borders were crossed.
    // -rigTravelShots <dir>: a picture on the way at each stage.

    private Vec3? _rigCourse; // where the nose goes; null = the player flies

    private void RigPilot(ref FlightInput inp)
    {
        if (_rigCourse is not Vec3 course || !_ship.Ready) return;
        ShipSimState s = _ship.State;
        Vec3 d = Quat.Rotate(new Quat(-s.Quat.X, -s.Quat.Y, -s.Quat.Z, s.Quat.W), course.Normalized());
        inp.YawRate = Math.Clamp(3 * Math.Atan2(d.X, d.Z), -2, 2);
        inp.PitchRate = Math.Clamp(-3 * Math.Atan2(d.Y, d.Z), -2, 2);
        inp.Thrust = d.Z > 0.95 ? 1 : 0;
        inp.Boost = true;
    }

    private async System.Threading.Tasks.Task RigTravel(double outside)
    {
        double jump = 0, worst = 0;
        ulong before = 0;
        Vec3 last = default;
        bool seen = false;
        string shots = Arg("-rigTravelShots");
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
                Vec3 at = _ship.Smooth.Pos;
                double off = (at - last).Length - FlightRules.VmaxBoost * took;
                if (seen && off > jump && at.Length > 200) // sitting down is one, on the pad
                {
                    jump = off;
                    if (off > 1) GD.Print($"travel: jump {off:F1} m, {last.Length:F0} to {at.Length:F0} m from the centre, frame {took * 1000:F0} ms, {_ship.PendingCount} inputs waiting, held {_net.Held}");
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
            string me = _views.LabelOf(_net.EntityId);
            EntityView ship = null;
            await Until(() => (ship = _views.All.Where(v => v.Type == EntityType.Ship && v.Owner == me && v.Root != null)
                .OrderByDescending(v => v.Id).FirstOrDefault()) != null, 10);
            if (ship == null) { Fail("no ship of ours"); return; }
            await ApproachTo(ship.Root.GlobalPosition, 5f);
            _net.Send(Encode.Board(ship.Id, 1));
            if (!await Until(() => Piloting && _ship.Ready, 5)) { Fail("could not board"); return; }
            _rigCourse = _ship.State.Pos;
            if (!await Until(() => _ship.State.Pos.Length > 700, 40)) { Fail("no flight"); return; }
            Shot("1-leaving");
            if (!await Until(() => _here?.Space == true, 40)) { Fail("not in space"); return; }
        }
        else if (!await Until(() => Piloting && _ship.Ready, 10)) { Fail("not in our ship"); return; }
        Shot("2-arrived");
        _rigCourse = _ship.State.Pos;
        double jumpOut = jump, worstOut = worst;
        await Until(() => false, outside);
        GD.Print($"travel: out: jump {jumpOut:F2} m, worst frame {worstOut * 1000:F0} ms, at {_ship.State.Pos.Length:F0} m, {_views.Count} views");
        jump = worst = 0;
        if (_rigStay) { Shot("3-space"); GD.Print("travel: PASS out"); GetTree().Quit(0); return; }
        _rigCourse = _ship.State.Pos * -1;
        await Until(() => false, 3);
        Shot("3-space");
        if (!await Until(() => { _rigCourse = _ship.State.Pos * -1; return _here?.Space == false; }, 90)) { Fail("not back"); return; }
        Shot("4-back");
        if (!await Until(() => { _rigCourse = _ship.State.Pos * -1; return _ship.State.Pos.Length < 450; }, 40)) { Fail("no approach"); return; }
        Shot("5-near");
        GD.Print($"travel: back: jump {jump:F2} m, worst frame {worst * 1000:F0} ms, at {_ship.State.Pos.Length:F0} m, {_views.Count} views, terrain {(_standIn ? "missing" : "there")}");
        GD.Print("travel: PASS");
        GetTree().Quit(0);
    }

    private readonly bool _rigStay = Flag("-rigTravelStay"); // ends in space, for a sign-in there

    private static void TravelChecks(Action<string, bool> Check)
    {
        var haven = new PlaceDef { Id = "haven", Radius = 150, Leave = 1500, Enter = 1400 };
        var space = new PlaceDef { Id = "space" };
        var places = new List<PlaceDef> { haven, space };
        ShipSimState At(double r, double v) => new ShipSimState { Pos = new Vec3(0, r, 0), Vel = new Vec3(5, v, 0), Quat = Quat.Identity };
        ShipSimState s = At(1610, 40);
        WallsOf(haven, places)[0].Hold(ref s);
        Check("travel: leaving, a ship stops 100 m past the border and slides", Math.Abs(s.Pos.Y - 1600) < 1e-9 && s.Vel.Y == 0 && s.Vel.X == 5);
        s = At(1290, -40);
        WallsOf(space, places)[0].Hold(ref s);
        Check("travel: entering, the same from outside", Math.Abs(s.Pos.Y - 1300) < 1e-9 && s.Vel.Y == 0 && s.Vel.X == 5);
        s = At(1290, 40);
        WallsOf(haven, places)[0].Hold(ref s);
        Check("travel: no wall before it", s.Pos.Y == 1290 && s.Vel.Y == 40);
        Check("travel: a world of its own has none", WallsOf(null, places).Length == 0);
        Check("travel: the air ends below the border", AirAt(150) == 1 && AirAt(1400) == 0);
    }
}
