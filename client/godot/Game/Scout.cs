// The single-seat ships as they are seen and flown (docs/SCOUT.md): canopy and
// ladder, gear, engines and lift vents, their sound, and the cockpit at work.
// When things move is client/shared/Core/ScoutRules.cs. A model without a part
// is drawn as it is.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        /// <summary>What we last flew with, for the stick and the throttle.</summary>
        private FlightInput _flown;
        /// <summary>Where the compass's one mark is; null without one.</summary>
        private Vec3? _markAt;

        /// <summary>Per frame, after the ships and who sits in them have their places.</summary>
        private void ScoutFrame(float dt)
        {
            foreach (EntityView v in _views.All)
            {
                if (v.Type != EntityType.Ship || v.PublicKind == "ferry" || v.Model == null || v.Root == null) continue;
                Vec3 at = Frame.Where(v.Root.GlobalPosition);
                TerrainField under = _terrain.At(at);
                bool ours = Piloting && v.Id == _seatVehicle && _ship.Ready;
                EntityView pilot = _views.All.FirstOrDefault(b => b.ParentId == v.Id && b.Seat == 1);
                var feed = new ScoutFeed
                {
                    Ours = ours, Pilot = pilot?.Root?.Visible == true ? pilot.Model : null, Taken = pilot != null || v.Id == _seatVehicle,
                    Asked = CanopyAsked(v), Cruising = ours ? _ship.State.Cruising : v.Cruising, Charging = ours ? _ship.State.Charge > 0 : v.Charging,
                    Up = under.Deck != null ? under.Deck.Up : at.Normalized(), Datum = _here?.Space == true ? double.NaN : _terrain.Datum,
                    Ground = _here?.Space == true && under.Deck == null ? double.NaN : at.Length - under.SampleRadius(at.Normalized()),
                    Hull = v.HealthFraction,
                };
                if (ours)
                {
                    (feed.Vel, feed.Flown) = (_ship.State.Vel, _flown);
                    if (_here?.Space == true && _solar.Target is { } goal) (feed.Mark, feed.MarkName) = (goal.At, goal.Name);
                    else if (_markAt is { } mark) (feed.Mark, feed.MarkName) = (mark, DashRules.Split(_views.Dash.Marker).Item1);
                }
                ScoutBody.Of(v, _sfx).Tend(dt, feed);
            }
        }

        /// <summary>
        /// The rig's flight: -rigScout &lt;dir&gt; walks to our own ship, gets in, flies a
        /// round over the port and sets it down again, with a picture at each step.
        /// With -rigScoutWatch it stays on the ground and pictures somebody else's instead. Quits 0 when it stood again.
        /// </summary>
        private async System.Threading.Tasks.Task RigScout(string dir)
        {
            if (Flag("-rigLarge")) { GetWindow().Borderless = true; GetWindow().Size = new Vector2I(1920, 1080); }
            async System.Threading.Tasks.Task<bool> Until(Func<bool> done, double seconds)
            {
                for (double end = Clock.Now + seconds; Clock.Now < end && !done();) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                return done();
            }
            EntityView ship = null;
            async System.Threading.Tasks.Task Shot(string name, double after = 0)
            {
                await Until(() => false, after);
                if (DisplayServer.GetName() != "headless") GetViewport().GetTexture().GetImage().SavePng($"{dir}/{name}.png");
                GD.Print($"scout: shot {name}, {ScoutBody.Of(ship, _sfx).Describe()}  '{_interact.Prompt}'");
            }
            void Quit(string fail) { GD.Print(fail == null ? "scout: PASS" : $"scout: FAIL {fail}"); GetTree().Quit(fail == null ? 0 : 1); }
            Vector3 Part(float x, float y, float z) => ship.Root.GlobalTransform * new Vector3(x, y, z);
            async System.Threading.Tasks.Task Look(Vector3 at) { _fps.FaceToward(Eye, at); await Until(() => false, .15); }
            bool watch = Flag("-rigScoutWatch");
            if (!await Until(() => _worldBuilt && _gotSnapshot && _startup == null && Eye.Length() > 1, 180)) { Quit("no world"); return; }
            if (!await Until(() => (ship = _views.All.FirstOrDefault(v => v.Type == EntityType.Ship && v.PublicKind == "" && v.Owner != "" && v.Model != null && _owned.Mine(v.Id) != watch)) != null, 60)) { Quit("no ship"); return; }
            // From the square through the middle gate of the port wall, then along the free side of the row.
            double r = _terrain.Datum;
            Deck.Tangent(new Vec3(0, 1, 0), out Vec3 east, out Vec3 zenith, out Vec3 north);
            Vector3 Ground(double x, double z) => Frame.Draw((east * x + zenith * Math.Sqrt(r * r - x * x - z * z) + north * z).Normalized() * r);
            foreach (var (x, z) in new[] { (0, 8), (0, 18), (0, 27), (-6, 30) }) await ApproachTo(Ground(x, z), 2f);
            await ApproachTo(Part(-7, 1.6f, 7), 1.5f);
            await Look(Part(0, 1.4f, 0));
            await Shot("01-berth", .5);
            if (watch)
            {
                for (int i = 0; i < 24; i++) { await Look(Part(0, 1.4f, 0)); await Shot($"w-{i:00}", 1.2); }
                Quit(null);
                return;
            }
            await ApproachTo(Part(1, 1.6f, 7), 1f);
            await ApproachTo(Part(3.4f, 1.6f, 2.8f), .8f);
            await Look(Part(0, 2, .8f));
            await Shot("02-open", 3);
            EnterVehicle(ship);
            if (!await Until(() => Piloting && _ship.Ready, 5)) { Quit("no seat"); return; }
            await Shot("03-seated", 3.5);
            Vec3 pad = _ship.State.Pos, up = pad.Normalized(), ahead = Quat.Rotate(_ship.State.Quat, new Vec3(0, 0, 1));
            double Height() => _ship.State.Pos.Length - pad.Length;
            _rigCourse = ahead;
            (_rigSpeed, _rigHovers) = (up * 7, true);
            if (!await Until(() => Height() > 9, 25)) { Quit("it does not climb"); return; }
            await Shot("04-climb");
            await Until(() => Height() > 80, 20);
            // Along at a height: what gravity takes is asked for again.
            async System.Threading.Tasks.Task Along(double speed, double seconds)
            {
                for (double end = Clock.Now + seconds; Clock.Now < end;)
                {
                    _rigSpeed = ahead * speed + up * Math.Clamp((110 - Height()) * .6, -8, 14);
                    await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                }
            }
            // The nose along the horizon, or down at the port, for as long as it takes to look.
            async System.Threading.Tasks.Task Level(Vec3 nose, string name)
            {
                (_rigSpeed, _rigCourse) = (null, nose);
                await Shot(name, 1.7);
                _rigCourse = ahead;
            }
            await Along(38, 4);
            await Level(ahead, "05-ahead");
            await Along(20, 2);
            await Level(ahead * -1 - up * .35, "06-port");
            await Along(-20, 3);
            await Shot("07-back");
            bool low = false;
            for (double end = Clock.Now + 90; Clock.Now < end && Height() > .3;) // to a point over the pad, and down on it
            {
                Vec3 off = pad - _ship.State.Pos, flat = off - up * Vec3.Dot(off, up);
                double high = Height();
                _rigSpeed = flat.Normalized() * Math.Min(12, 1.2 * Math.Sqrt(flat.Length)) * (flat.Length > .4 ? 1 : 0) - up * (flat.Length < 6 ? Math.Clamp(high / 6, 1.2, 6) : Math.Clamp((high - 60) * .6, -8, 5));
                if (high < 16 && !low) { low = true; await Shot("08-landing"); }
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            }
            (_rigCourse, _rigSpeed) = (null, null);
            if ((_ship.State.Pos - pad).Length > 8) { Quit($"down {(_ship.State.Pos - pad).Length:0} m from its berth"); return; }
            await Shot("09-down", 2.5);
            _net.Send(Encode.Disembark());
            if (!await Until(() => _seat == 0, 5)) { Quit("not out"); return; }
            await Look(Part(0, 2, .8f));
            await Shot("10-out", 3);
            Quit(null);
        }

        /// <summary>Somebody who may take the controls stands beside it: we, or its owner as far as we can see.</summary>
        private bool CanopyAsked(EntityView v)
        {
            const float near = 4.5f;
            Vector3 foot = v.Root.GlobalTransform * new Vector3(1.75f, 0, .9f);
            if (_seat == 0 && foot.DistanceTo(Frame.Draw(_predictor.State.Pos)) < near)
            {
                VehicleSight s = SightOf(v);
                if (s.Enter == 1 && !s.LockedOut) return true;
            }
            return _views.All.Any(p => p.Type == EntityType.Player && p.Id != _net.EntityId && p.ParentId == 0 && !p.Dead && p.Root != null
                && (v.Owner == "" || v.Owner == p.Label) && foot.DistanceTo(p.Root.GlobalPosition) < near);
        }
    }

    /// <summary>What Boot knows of a scout and the scout does not.</summary>
    internal struct ScoutFeed
    {
        public bool Ours, Taken, Asked, Cruising, Charging;
        /// <summary>Who sits at the controls, if they are drawn.</summary>
        public Node3D Pilot;
        /// <summary>Away from the ground; metres to what is under it, NaN with nothing there; the radius height is counted from, NaN in space.</summary>
        public Vec3 Up;
        public double Ground, Datum;
        public float Hull;
        // Only of the one we fly.
        public Vec3 Vel;
        public FlightInput Flown;
        public Vec3? Mark;
        public string MarkName;
    }

    /// <summary>What moves on a scout's model. A child of its entity's root, for as long as that model is there.</summary>
    internal sealed partial class ScoutBody : Node3D
    {
        private const string Id = "scout-body";
        private const double Refresh = 1 / 20.0;
        /// <summary>How far down the pilot looks, radians: the lower edge of the screens is 37 degrees under the eye, that of the view 30.</summary>
        internal const float Tilt = .14f;
        private Node3D _model, _stick, _throttle, _seat;
        private Transform3D _stickRest, _throttleRest;
        private AnimationPlayer _clips;
        private readonly List<(ShaderMaterial Paint, OmniLight3D Lamp)> _engines = new(), _lifts = new();
        private FlightDisplay _row, _glass;
        private WheelHands _hands;
        private Sfx _sfx;
        private Node _hum;
        private string _sound;
        private bool _seen, _gearOut = true, _open, _lit, _humOurs;
        private float _gear = -1, _canopy = -1, _power;
        private Vec3 _last, _vel;
        private double _next, _fore, _right, _push;

        internal static ScoutBody Of(EntityView v, Sfx sfx)
        {
            if (v.Root.GetNodeOrNull<ScoutBody>(Id) is { } old)
            {
                if (old._model == v.Model) return old;
                old.Name = "scout-body-gone";
                old.QueueFree();
            }
            var body = new ScoutBody { Name = Id, _sfx = sfx, _model = v.Model };
            v.Root.AddChild(body);
            body.Dress(v.Label);
            return body;
        }

        /// <summary>Whether this ship's own instruments are on: then the HUD leaves speed and height to them.</summary>
        internal static bool Showing(EntityView v) => v?.Root?.GetNodeOrNull<ScoutBody>(Id) is { _lit: true, _row: not null };

        /// <summary>The rig's: what stands how.</summary>
        internal string Describe() => $"gear {_gear:0.00}, canopy {_canopy:0.00}, power {_power:0.00}, hands {Hands}";

        /// <summary>Test and rig readout: how well the hands hold.</summary>
        internal string Hands => _hands?.Describe() ?? "none";

        private void Dress(string def)
        {
            Color tint = Cockpit.Tint(def);
            string maker = def.StartsWith("ship.scout") ? def["ship.scout".Length..] : "";
            _sound = _sfx.Has("shuttle.engine" + maker) ? "shuttle.engine" + maker : "shuttle.engine";
            _clips = AssetRegistry.Descendants<AnimationPlayer>(_model).FirstOrDefault();
            if (_clips != null) _clips.Active = false; // ShuttleBody.Pose
            _seat = AssetRegistry.FindNode(_model, "seat.pilot");
            if ((_stick = AssetRegistry.FindNode(_model, "stick")) != null) _stickRest = _stick.Transform;
            if ((_throttle = AssetRegistry.FindNode(_model, "throttle")) != null) _throttleRest = _throttle.Transform;
            if (AssetRegistry.FindNode(_model, "screen.0") is MeshInstance3D row) _row = new FlightDisplay(row, new ScoutFace { Accent = tint }, false);
            if (_seat != null && AssetRegistry.FindNode(_model, "hud.0") is MeshInstance3D pane)
                _glass = new FlightDisplay(pane, new HudFace { Away = pane.ToGlobal(pane.GetAabb().GetCenter()).DistanceTo(_seat.GlobalPosition) }, true);
            Flames("engine", 1.7f, 9, _engines);
            Flames("lift", .9f, 4, _lifts);
        }

        private void Flames(string name, float size, float reach, List<(ShaderMaterial, OmniLight3D)> to)
        {
            for (int i = 0; AssetRegistry.FindNode(_model, $"{name}.{i}") is Node3D at; i++)
            {
                ShaderMaterial paint = HavenCoast.Paint(EngineGlow.Glow);
                at.AddChild(new MeshInstance3D
                {
                    Mesh = new QuadMesh { Size = new(size, size) }, MaterialOverride = paint,
                    CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, CustomAabb = new Aabb(-Vector3.One * 40, Vector3.One * 80),
                });
                var lamp = new OmniLight3D { LightColor = new Color("8fdcff"), OmniRange = reach, LightEnergy = 0, ShadowEnabled = false };
                at.AddChild(lamp);
                to.Add((paint, lamp));
            }
        }

        internal void Tend(float dt, in ScoutFeed feed)
        {
            Transform3D lies = GlobalTransform;
            Vec3 pos = Frame.Where(lies.Origin);
            Follow(pos, dt, feed);
            double speed = _vel.Length, climb = Vec3.Dot(_vel, feed.Up);

            // Gear and canopy take their time, but not on the first look.
            _gearOut = ScoutRules.Gear(_gearOut, feed.Ground, climb, speed);
            bool open = ScoutRules.Canopy(feed.Ground, speed, feed.Taken, feed.Asked);
            float gear = Ease(_gear, _gearOut ? 0 : 1, dt / 1.8f), canopy = Ease(_canopy, open ? 1 : 0, dt / 1.5f);
            if (gear != _gear || canopy != _canopy) ShuttleBody.Pose(_clips, ("gear", _gear = gear), ("canopy", _canopy = canopy));
            if (_seen && open != _open) _sfx.PlayAt("shuttle.hatch", ToGlobal(new Vector3(0, 2, 1)), -8);
            _open = open;

            Fly(dt, feed, speed);
            Controls(dt, feed);
            Instruments(feed, pos, lies, speed, climb);
            _seen = true;
        }

        private float Ease(float now, float to, float step) => _seen ? Mathf.MoveToward(now, to, step) : to;

        /// <summary>How fast it goes: ours by what we fly, another's by where it is drawn.</summary>
        private void Follow(Vec3 pos, float dt, in ScoutFeed feed)
        {
            if (feed.Ours) _vel = feed.Vel;
            else if (dt > 1e-4)
            {
                Vec3 vel = (pos - _last) * (1.0 / dt);
                // The first look, and a border crossed, are no flight.
                if (_seen && vel.Length < 2500) _vel += (vel - _vel) * (1 - Math.Exp(-dt / 0.2));
            }
            _last = pos;
        }

        /// <summary>The light of engines and lift vents, and their sound: the maker's, a smaller craft's.</summary>
        private void Fly(float dt, in ScoutFeed feed, double speed)
        {
            bool aloft = feed.Ground > ScoutRules.Standing || !double.IsFinite(feed.Ground);
            float want = (float)(feed.Ours ? .22 + .78 * Math.Abs(feed.Flown.Thrust) * (feed.Flown.Boost ? 1 : .7) : ScoutRules.PowerSeen(feed.Taken, speed));
            _power = _seen ? Mathf.MoveToward(_power, want, dt * 1.6f) : want;
            float lift = feed.Taken && aloft && double.IsFinite(feed.Ground) ? 1 - Mathf.Max(0, _gear) : 0;
            foreach (var (paint, lamp) in _engines) { paint.SetShaderParameter("light", _power); lamp.LightEnergy = _power * 1.8f; }
            foreach (var (paint, lamp) in _lifts) { paint.SetShaderParameter("light", lift * .8f); lamp.LightEnergy = lift; }

            if (_hum != null && (!feed.Taken && _power <= 0 || _humOurs != feed.Ours)) { Sfx.Stop(_hum, .8f); _hum = null; }
            if (_hum == null && feed.Taken)
            {
                _humOurs = feed.Ours;
                _hum = _sfx.Motor(_sound, this, feed.Ours ? null : new Vector3(0, 1.8f, -3.5f));
                if (_seen) _sfx.PlayAt("shuttle.land", GlobalPosition, -12); // the drive comes up
            }
            Sfx.Turn(_hum, _power, 1.15 + .55 * _power, dt);
        }

        /// <summary>Stick and throttle go with what is flown, and the hands with them.</summary>
        private void Controls(float dt, in ScoutFeed feed)
        {
            if (_stick == null || _throttle == null || _seat == null) return;
            FlightInput f = feed.Ours ? feed.Flown : default;
            var (fore, right, push) = ScoutRules.Controls(f.Thrust, f.Roll, f.YawRate, f.PitchRate, f.Boost);
            double k = 1 - Math.Exp(-dt / 0.07);
            (_fore, _right, _push) = (_fore + (fore - _fore) * k, _right + (right - _right) * k, _push + (push - _push) * k);
            // In the file the nose is -Z: forward and right are both a turn backwards about the axis.
            _stick.Transform = _stickRest * new Transform3D(new Basis(Vector3.Right, (float)-_fore) * new Basis(Vector3.Back, (float)-_right), Vector3.Zero);
            _throttle.Transform = _throttleRest.Translated(new Vector3(0, 0, (float)(_push * -.07)));

            if (_hands != null && (feed.Pilot == null || _hands.Body != feed.Pilot)) { _hands.Release(); _hands = null; }
            if (feed.Pilot == null) return;
            _hands ??= new WheelHands(feed.Pilot, _seat, "grip.0", "fore.0", stick: true, rims: _model);
            _hands.Follow();
            _hands.Keep();
        }

        /// <summary>Screen and pane, on in the ship we fly; any other's are dark glass.</summary>
        private void Instruments(in ScoutFeed feed, Vec3 pos, Transform3D lies, double speed, double climb)
        {
            if (feed.Ours != _lit) { _lit = feed.Ours; _row?.Light(_lit); _glass?.Light(_lit); _next = 0; }
            if (!_lit || Clock.Now < _next) return;
            _next = Clock.Now + Refresh;
            Vec3 nose = Frame.ToSim(lies.Basis.Z.Normalized()), top = Frame.ToSim(lies.Basis.Y.Normalized());
            FlightReading read = FlightDeckRules.Read(pos, _vel, nose, top, double.NaN, null, 0);
            (read.Ground, read.Climb, read.Altitude) = (feed.Ground, climb, pos.Length - feed.Datum);
            if (feed.Mark is { } mark) FlightDeckRules.Toward(ref read, pos, nose, mark);
            foreach (FlightDisplay d in new[] { _row, _glass })
            {
                if (d == null) continue;
                d.Face.Read = read;
                d.Face.Feed = new FlightFeed { Power = Math.Abs((float)feed.Flown.Thrust) * (feed.Flown.Boost ? 1 : .65f), Gear = 1 - _gear };
                d.Face.To = (feed.MarkName ?? "").ToUpperInvariant();
                d.Face.Phase = ScoutRules.Phase(feed.Ground, climb, speed, feed.Cruising, feed.Charging);
                d.Face.Left = feed.Mark == null ? "" : ScoutRules.Eta(read.Range, speed);
                if (d.Face is ScoutFace own) own.Hull = feed.Hull;
                d.Draw();
            }
        }

        /// <summary>-selftest: all four makes load with every part this moves, the hands' places among them.</summary>
        internal static void Checks(Action<string, bool> check)
        {
            foreach (string asset in new[] { "ship.scout", "ship.scout.rivet", "ship.scout.lumen", "ship.scout.switchback" })
            {
                var stage = new Node3D();
                Node3D model = null;
                new AssetRegistry(new StandardMaterial3D()).Attach(asset, stage, m => model = m);
                string[] parts = { "seat.pilot", "stick", "grip.0", "throttle", "fore.0", "screen.0", "hud.0", "engine.0", "engine.1", "lift.0", "lift.1", "lift.2" };
                string missing = model == null ? "its model" : string.Join(" ", parts.Where(p => AssetRegistry.FindNode(model, p) == null));
                AnimationPlayer clips = model == null ? null : AssetRegistry.Descendants<AnimationPlayer>(model).FirstOrDefault();
                foreach (string clip in new[] { "canopy", "gear" })
                    if (clips?.HasAnimation(clip) != true) missing += " clip:" + clip;
                check($"scout: {asset} has its parts{(missing == "" ? "" : ", not " + missing)}", missing == "");
                stage.Free();
            }
        }
    }

    /// <summary>The scout's three instruments: the way, the horizon, and what the ship does.</summary>
    internal sealed partial class ScoutFace : FlightFace
    {
        public override Vector2 Page => new(1440, 480);
        public float Hull = 1;

        public override void _Draw()
        {
            DrawRect(new Rect2(Vector2.Zero, Page), Back);
            if (To != "") Way();
            else { Read.Aim = Read.Range = double.NaN; Way(); Say("NO MARK", 216, 462, 34, Dim); }
            Horizon(new Vector2(720, 240), 212);

            // Speed and thrust side by side, height under them.
            Dial(new Vector2(1126, 116), "M/S", Math.Round(Read.Speed).ToString("0"), Read.Speed / (Read.Speed > 90 ? 2000 : 80));
            Dial(new Vector2(1326, 116), "THRUST %", Math.Round(Feed.Power * 100).ToString("0"), Feed.Power);
            void Row(float y, string name, string value, Color c) { Say(name, 1034, y, 36, Dim, -1); Say(value, 1420, y, 58, c, 1, 270); }
            bool space = !double.IsFinite(Read.Altitude);
            Row(258, space ? "PHASE" : "ALT M", space ? Phase : FlightDeckRules.Metres(Read.Altitude), Ink);
            Row(320, "GROUND", FlightDeckRules.Metres(Read.Ground), Read.Ground < 30 ? Styles.Amber : Ink);
            Row(382, "CLIMB", (Math.Round(Read.Climb) + 0.0).ToString("+0;-0;0"), Ink);
            Color hull = Hull > 0.5f ? Styles.Good : Hull > 0.25f ? Styles.Amber : Styles.Danger;
            Say("HULL", 1050, 440, 34, Dim, -1);
            DrawRect(new Rect2(1124, 425, 140, 30), Line);
            DrawRect(new Rect2(1124, 425, 140 * Mathf.Clamp(Hull, 0, 1), 30), hull);
            DrawRect(new Rect2(1282, 415, 122, 50), Feed.Gear > 0 ? Feed.Gear < 1 ? Styles.Amber : Styles.Good : Line);
            Say("GEAR", 1343, 441, 36, Feed.Gear > 0 ? Back : Dim);
        }

        private void Dial(Vector2 hub, string name, string value, double at)
        {
            const double from = -Math.PI * 0.75, span = Math.PI * 1.5;
            const float r = 86;
            DrawArc(hub, r, (float)(from - Math.PI / 2), (float)(from + span - Math.PI / 2), 48, Line, 12, true);
            at = Math.Clamp(at, 0, 1);
            if (at > 0.002) DrawArc(hub, r, (float)(from - Math.PI / 2), (float)(from + span * at - Math.PI / 2), 48, Accent, 12, true);
            Say(value, hub.X, hub.Y - 4, 72, Ink, 0, 150);
            Say(name, hub.X, hub.Y + 74, 28, Dim, 0, 130);
        }
    }
}
