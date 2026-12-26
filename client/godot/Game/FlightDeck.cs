// A shuttle's cockpit at work (docs/SHUTTLE.md "Instruments"): the crew's hands
// on yokes that move with the flight, a row of instruments for each of them, and
// a head-up display in front of each. The model brings `yoke.n`, `screen.n` and
// `hud.n`; one without them is drawn as it is. What the instruments say is
// reckoned in client/shared/Core/FlightDeckRules.cs.

using System;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    /// <summary>What the instruments show and one cannot see from where the shuttle is.</summary>
    internal struct FlightFeed
    {
        public FerryNote Note;
        public double Now;
        /// <summary>The planet's ground, null in space.</summary>
        public TerrainField Ground;
        public int Passengers;
        /// <summary>0..1: the engines' power, how far they are turned up, the gear out, the ramp down.</summary>
        public float Power, Upright, Gear, Ramp;
    }

    /// <summary>A quad of the model with a page drawn on it, while somebody is near.</summary>
    internal sealed class FlightDisplay
    {
        private readonly MeshInstance3D _quad;
        private readonly StandardMaterial3D _paint;
        private readonly bool _clear;
        public readonly FlightFace Face;
        private SubViewport _view;

        public FlightDisplay(MeshInstance3D quad, FlightFace face, bool clear)
        {
            (_quad, Face, _clear) = (quad, face, clear);
            _paint = clear
                ? new StandardMaterial3D
                {
                    ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                    BlendMode = BaseMaterial3D.BlendModeEnum.Add, AlbedoColor = Colors.Transparent, DisableFog = true,
                }
                : new StandardMaterial3D { AlbedoColor = Dark, Roughness = 0.22f };
            _quad.SetSurfaceOverrideMaterial(0, _paint);
            _quad.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            _quad.Visible = !clear;
        }

        private static readonly Color Dark = new(0.012f, 0.016f, 0.022f);

        public void Light(bool on)
        {
            if (on == (_view != null)) return;
            if (on)
            {
                Face.Size = Face.Page;
                _view = new SubViewport
                {
                    Name = "page", Size = (Vector2I)Face.Page, Disable3D = true, TransparentBg = _clear,
                    Msaa2D = Viewport.Msaa.Msaa4X, RenderTargetUpdateMode = SubViewport.UpdateMode.Once,
                };
                _view.AddChild(Face);
                _quad.AddChild(_view);
                _paint.AlbedoTexture = _view.GetTexture();
            }
            else
            {
                _view.RemoveChild(Face);
                _view.QueueFree();
                _view = null;
                _paint.AlbedoTexture = null;
            }
            _paint.AlbedoColor = on ? Colors.White : _clear ? Colors.Transparent : Dark;
            if (_clear) _quad.Visible = on;
            else _paint.ShadingMode = on ? BaseMaterial3D.ShadingModeEnum.Unshaded : BaseMaterial3D.ShadingModeEnum.PerPixel;
        }

        public void Draw()
        {
            Face.QueueRedraw();
            _view.RenderTargetUpdateMode = SubViewport.UpdateMode.Once;
        }
    }

    internal sealed class FlightDeck
    {
        private const double Refresh = 1 / 20.0;
        private const double Sea = 1.24;         // how far it stands under the datum (HavenCoast): it is what is under us, not its bed
        private const float On = 14, Off = 18;   // metres from the cockpit: nobody reads it from further away

        /// <summary>One of the crew's places.</summary>
        private sealed class Station
        {
            public Node3D Yoke, Body;
            public Transform3D Rest;
            public WheelHands Hands;
            public FlightDisplay Row, Glass;
        }

        private readonly Node3D _hull;
        private readonly Station[] _crew = { new(), new() };
        private Vec3 _last, _vel;
        private double _north, _turn, _then, _next;
        private bool _moved, _lit;

        public FlightDeck(Node3D hull, Node3D model, VehicleDef def)
        {
            _hull = hull;
            Color tint = Cockpit.Tint(def.Id);
            for (int n = 0; n < 2; n++)
            {
                Station s = _crew[n];
                if (AssetRegistry.FindNode(model, $"yoke.{n}") is Node3D yoke) (s.Yoke, s.Rest) = (yoke, yoke.Transform);
                if (AssetRegistry.FindNode(model, $"screen.{n}") is MeshInstance3D row) s.Row = new FlightDisplay(row, n == 0 ? new PilotFace { Accent = tint } : new CopilotFace { Accent = tint }, false);
                if (AssetRegistry.FindNode(model, $"hud.{n}") is not MeshInstance3D pane) continue;
                double[] eye = def.Seats[n].Eye;
                Vector3 at = hull.ToLocal(pane.ToGlobal(pane.GetAabb().GetCenter()));
                s.Glass = new FlightDisplay(pane, new HudFace { Away = at.DistanceTo(new Vector3((float)eye[0], (float)eye[1], (float)eye[2])) }, true);
            }
        }

        /// <summary>One of the crew sat down: 0 the pilot, 1 the copilot.</summary>
        public void Sit(int n, Node3D body) => _crew[n].Body = body;

        /// <summary>Test and rig readout: how well the hands hold.</summary>
        public string Hands => $"{_crew[0].Hands?.Describe() ?? "none"} | {_crew[1].Hands?.Describe() ?? "none"}";

        /// <summary>Once a frame, when the shuttle stands where it is drawn.</summary>
        public void Step(in FlightFeed feed)
        {
            Transform3D lies = _hull.GlobalTransform;
            Vec3 pos = Frame.Where(lies.Origin), nose = Frame.ToSim(lies.Basis.Z.Normalized()), top = Frame.ToSim(lies.Basis.Y.Normalized());
            Follow(pos, nose);

            (double turn, double pull) = FlightDeckRules.Yoke(_turn, Vec3.Dot(_vel, pos.Normalized()));
            foreach (Station s in _crew)
            {
                if (s.Yoke == null || !GodotObject.IsInstanceValid(s.Yoke)) continue;
                // Its own +Z points at whoever holds it, so to the right is backwards about it.
                s.Yoke.Transform = s.Rest * new Transform3D(new Basis(Vector3.Back, (float)-turn), Vector3.Back * (float)pull);
                if (s.Hands != null && (!GodotObject.IsInstanceValid(s.Body) || s.Hands.Body != s.Body)) { s.Hands.Release(); s.Hands = null; }
                if (s.Body == null || !GodotObject.IsInstanceValid(s.Body)) continue;
                int n = s == _crew[0] ? 0 : 1;
                (s.Hands ??= new WheelHands(s.Body, s.Yoke, $"grip.{n}", $"fore.{n}", stick: true)).Keep();
            }

            float far = _hull.GetViewport().GetCamera3D() is Camera3D eye ? eye.GlobalPosition.DistanceTo(lies * new Vector3(0, 2.6f, 4)) : float.MaxValue;
            bool lit = far < (_lit ? Off : On);
            if (lit != _lit)
            {
                _lit = lit;
                foreach (Station s in _crew) { s.Row?.Light(lit); s.Glass?.Light(lit); }
                _next = 0;
            }
            if (!lit || Clock.Now < _next) return;
            _next = Clock.Now + Refresh;

            FerryNote note = feed.Note;
            Vec3[] stops = note.Stops is { Length: 2 } two && two[0]?.Length == 3 && two[1]?.Length == 3
                ? new[] { new Vec3(two[0][0], two[0][1], two[0][2]), new Vec3(two[1][0], two[1][1], two[1][2]) } : null;
            int to = FlightDeckRules.Next(note, feed.Now, feed.Ground == null);
            double ground = feed.Ground == null ? double.NaN : Math.Max(feed.Ground.SampleRadius(pos.Normalized()), feed.Ground.Datum - Sea);
            FlightReading read = FlightDeckRules.Read(pos, _vel, nose, top, ground, stops, to);
            read.Turn = _turn;
            foreach (Station s in _crew)
                foreach (FlightDisplay d in new[] { s.Row, s.Glass })
                {
                    if (d == null) continue;
                    d.Face.Read = read;
                    d.Face.Feed = feed;
                    d.Face.From = to == 1 ? "HAVEN PORT" : note.Name.ToUpperInvariant();
                    d.Face.To = to == 0 ? "HAVEN PORT" : note.Name.ToUpperInvariant();
                    d.Face.Phase = FlightDeckRules.Phase(note, feed.Now, read.Climb);
                    d.Face.Left = FerryNote.Clocked(FlightDeckRules.Clock(note, feed.Now));
                    d.Face.Leg = stops == null ? 0 : (stops[1] - stops[0]).Length;
                    d.Draw();
                }
        }

        /// <summary>Its speed and turn, from where it is drawn: that is what one sees out of the window.</summary>
        private void Follow(Vec3 pos, Vec3 nose)
        {
            double dt = Clock.Now - _then, north = Bearing.Cardinals(pos, nose).north;
            if (dt < 1e-4) return;
            Vec3 vel = (pos - _last) * (1 / dt);
            // The first look, and a border crossed, are no flight.
            if (_moved && dt < 0.5 && vel.Length < 600)
            {
                double k = 1 - Math.Exp(-dt / 0.25);
                _vel += (vel - _vel) * k;
                double turn = DashRules.Wrap(_north - north) / dt;
                if (double.IsFinite(turn)) _turn += (turn - _turn) * k;
            }
            (_last, _north, _then, _moved) = (pos, north, Clock.Now, true);
        }
    }

    /// <summary>A page of the flight instruments. The rows are drawn two pixels to the millimetre, the head-up display three.</summary>
    internal abstract partial class FlightFace : InstrumentFace
    {
        public FlightReading Read;
        public FlightFeed Feed;
        public string From = "", To = "";
        /// <summary>What the flight is at in a word, and how long it still is.</summary>
        public string Phase = "", Left = "";
        public double Leg;
        public Color Accent;
        public abstract Vector2 Page { get; }

        protected static readonly Color Sky = new("2f86d0"), Soil = new("8d5426");
        protected static Vector2 Round(double angle, float r) => new((float)Math.Sin(angle) * r, -(float)Math.Cos(angle) * r);

        /// <summary>Where to, 432 wide from the left edge: a compass that turns, and the needle to the mark.</summary>
        protected void Way()
        {
            var hub = new Vector2(216, 208);
            const float r = 146;
            int heading = DashRules.Heading(Read.North);
            DrawArc(hub, r, 0, Mathf.Tau, 72, Line, 6, true);
            if (double.IsFinite(Read.North))
                for (int d = 0; d < 360; d += 15)
                {
                    double seen = Read.North + d * Math.PI / 180;
                    if (d % 90 != 0) DrawLine(hub + Round(seen, r - 4), hub + Round(seen, r - (d % 45 == 0 ? 26 : 16)), Dim, 4, true);
                    else { Vector2 at = hub + Round(seen, r - 26); Say("NESW".Substring(d / 90, 1), at.X, at.Y, 44, d == 0 ? Accent : Ink); }
                }
            if (double.IsFinite(Read.Aim) && Read.Range > 3)
            {
                Vector2 At(float x, float y) => hub + new Vector2(x, y).Rotated((float)Read.Aim);
                DrawColoredPolygon(new[] { At(0, -104), At(34, 40), At(0, 18) }, Accent);
                DrawColoredPolygon(new[] { At(0, -104), At(0, 18), At(-34, 40) }, Accent.Lightened(0.35f));
            }
            DrawColoredPolygon(new[] { hub + new Vector2(-14, -r - 22), hub + new Vector2(14, -r - 22), hub + new Vector2(0, -r + 4) }, Ink);
            Say(heading < 0 ? "---" : heading.ToString("000") + "°", 26, 412, 56, Ink, -1);
            Say(FlightDeckRules.Metres(Read.Range) + " M", 406, 412, 46, Ink, 1, 230);
            Say(To, 216, 462, 34, Dim, 0, 380);
        }

        /// <summary>The artificial horizon.</summary>
        protected void Horizon(Vector2 hub, float R)
        {
            const float perRad = 420;
            float bank = -(float)Read.Bank;
            float y = Mathf.Clamp((float)Read.Pitch * perRad, -R * 0.9f, R * 0.9f);
            DrawCircle(hub, R, Sky, true, -1, true);
            // The ground: the part of the disc below the line.
            var soil = new Vector2[33];
            float half = Mathf.Acos(-y / R * -1);   // from straight down to where the line meets the rim
            for (int i = 0; i < soil.Length; i++)
            {
                float a = Mathf.Lerp(-half, half, i / (soil.Length - 1f));
                soil[i] = hub + new Vector2(Mathf.Sin(a) * R, Mathf.Cos(a) * R).Rotated(bank);
            }
            DrawColoredPolygon(soil, Soil);
            Vector2 At(float px, float py) => hub + new Vector2(px, y + py).Rotated(bank);
            for (int d = -20; d <= 20; d += 5)
            {
                float py = -Mathf.DegToRad(d) * perRad, w = d == 0 ? 0 : d % 10 == 0 ? 60 : 32;
                if (w > 0 && Mathf.Abs(y + py) < R - 40) DrawLine(At(-w, py), At(w, py), Ink, 4, true);
            }
            float edge = Mathf.Sqrt(Mathf.Max(0, R * R - y * y));
            DrawLine(At(-edge, 0), At(edge, 0), Ink, 6, true);
            for (int d = -60; d <= 60; d += 15)
                DrawLine(hub + Round(Mathf.DegToRad(d), R - 4), hub + Round(Mathf.DegToRad(d), R - (d % 30 == 0 ? 34 : 22)), Ink, 5, true);
            Vector2 mark = hub + Round(Read.Bank, R - 38);
            DrawColoredPolygon(new[] { mark, mark + new Vector2(-14, 26).Rotated((float)Read.Bank), mark + new Vector2(14, 26).Rotated((float)Read.Bank) }, Accent);
            DrawLine(hub + new Vector2(-110, 0), hub + new Vector2(-36, 0), Styles.Amber, 12, true);
            DrawLine(hub + new Vector2(110, 0), hub + new Vector2(36, 0), Styles.Amber, 12, true);
            DrawCircle(hub, 9, Styles.Amber, true, -1, true);
            DrawArc(hub, R, 0, Mathf.Tau, 72, Line, 10, true);
        }
    }

    /// <summary>What both rows share. Five faces behind five bezels; the middles are the model's.</summary>
    internal abstract partial class RowFace : FlightFace
    {
        public override Vector2 Page => new(2272, 492);
        protected const float A = 216, B = 705, C = 1136, D = 1567, E = 2056, Mid = 246, R = 188;

        /// <summary>A dial from 7 to 5 o'clock, `at` 0..1 along it.</summary>
        protected void Dial(float x, double at, int marks, double red = 2)
        {
            const double from = -Math.PI * 0.75, span = Math.PI * 1.5;
            var hub = new Vector2(x, Mid);
            DrawArc(hub, R, (float)(from - Math.PI / 2), (float)(from + span - Math.PI / 2), 64, Line, 10, true);
            at = Math.Clamp(at, 0, 1);
            if (at > 0.002) DrawArc(hub, R, (float)(from - Math.PI / 2), (float)(from + span * at - Math.PI / 2), 64, at > red ? Styles.Danger : Accent, 10, true);
            for (int i = 0; i <= marks; i++)
            {
                double a = from + span * i / marks;
                DrawLine(hub + Round(a, R - 14), hub + Round(a, R - (i % 2 == 0 ? 42 : 28)), Dim, 5, true);
            }
            double needle = from + span * at;
            DrawLine(hub + Round(needle, R - 62), hub + Round(needle, R - 8), Ink, 9, true);
        }

        /// <summary>A lamp with its word, lit when `on`.</summary>
        protected void Lamp(float x, float y, string word, bool on, Color c)
        {
            DrawRect(new Rect2(x - 94, y - 28, 188, 56), on ? c : Line);
            Say(word, x, y, 38, on ? Back : Dim, 0, 172);
        }

        protected void Lamps(float y)
        {
            Lamp(E - 102, y, Feed.Gear is > 0 and < 1 ? "GEAR · ·" : "GEAR", Feed.Gear > 0, Feed.Gear < 1 ? Styles.Amber : Styles.Good);
            Lamp(E + 102, y, "RAMP", Feed.Ramp > 0, Styles.Amber);
        }
    }

    /// <summary>The pilot's: which way, how fast, how it lies, how high, and what comes next.</summary>
    internal sealed partial class PilotFace : RowFace
    {
        public override void _Draw()
        {
            DrawRect(new Rect2(Vector2.Zero, Page), Back);

            Way();

            // Speed. The line to the station flies far faster than the others.
            double most = Leg > 2000 ? 200 : 80;
            Dial(B, Read.Speed / most, 8);
            Say(Math.Round(Read.Speed).ToString("0"), B, Mid - 6, 130, Ink);
            Say("M/S", B, Mid + 78, 40, Dim);
            Say("SPEED", B, Mid + R - 24, 34, Dim);

            Horizon(new Vector2(C, Mid), R);

            // Height in figures, climb by the needle: level is straight up.
            Dial(D, 0.5 + Read.Climb / 40, 8);
            Say(FlightDeckRules.Metres(Read.Altitude), D, Mid - 22, 108, Ink, 0, 250);
            Say("ALT M", D, Mid + 46, 36, Dim);
            Say("GND " + FlightDeckRules.Metres(Read.Ground), D, Mid + 92, 40, Read.Ground < 30 ? Styles.Amber : Dim, 0, 220);
            Say("CLIMB " + Math.Round(Read.Climb).ToString("+0;-0;0"), D, Mid + R - 24, 34, Dim, 0, 220);

            // What comes next.
            DrawRect(new Rect2(E - 196, 26, 392, 72), Accent);
            Say(Phase, E, 62, 54, Back, 0, 370);
            Say(Left, E, 184, 140, Ink);
            Say((Feed.Note.State == FerryNote.Away ? "TO LANDING" : "TO DEPARTURE"), E, 276, 34, Dim);
            Lamps(346);
            Say(To, E, 430, 40, Ink, 0, 390);
        }
    }

    /// <summary>The copilot's: the route, the engines and the load.</summary>
    internal sealed partial class CopilotFace : RowFace
    {
        public override void _Draw()
        {
            DrawRect(new Rect2(Vector2.Zero, Page), Back);

            // The route, from the bottom up.
            float done = Leg > 1 && double.IsFinite(Read.Range) ? Mathf.Clamp(1 - (float)(Read.Range / Leg), 0, 1) : 0;
            const float x = 66, y0 = 404, y1 = 88;
            DrawLine(new Vector2(x, y0), new Vector2(x, y1), Line, 10);
            DrawLine(new Vector2(x, y0), new Vector2(x, Mathf.Lerp(y0, y1, done)), Accent, 10);
            DrawCircle(new Vector2(x, y0), 18, Dim, true, -1, true);
            DrawCircle(new Vector2(x, y1), 18, Ink, true, -1, true);
            Vector2 at = new(x, Mathf.Lerp(y0, y1, done));
            DrawColoredPolygon(new[] { at + new Vector2(0, -34), at + new Vector2(28, 22), at + new Vector2(-28, 22) }, Accent.Lightened(0.35f));
            Say(To, 112, y1, 40, Ink, -1, 300);
            Say(From, 112, y0, 36, Dim, -1, 300);
            Say(FlightDeckRules.Metres(Read.Range) + " M", 112, 216, 62, Ink, -1, 300);
            Say(Left, 112, 286, 52, Accent, -1);

            Dial(B, Feed.Power, 10);
            Say(Math.Round(Feed.Power * 100).ToString("0"), B, Mid - 6, 120, Ink);
            Say("%", B, Mid + 74, 44, Dim);
            Say("POWER", B, Mid + R - 24, 34, Dim);

            Horizon(new Vector2(C, Mid), R);

            // The engines from the side: flat in flight, upright to hover.
            var hub = new Vector2(D, Mid - 46);
            DrawArc(hub, R - 20, -Mathf.Pi / 2, 0, 24, Line, 8, true);
            float tilt = -Feed.Upright * Mathf.Pi / 2;
            Vector2 P(float px, float py) => hub + new Vector2(px, py).Rotated(tilt);
            DrawColoredPolygon(new[] { P(-104, -36), P(70, -36), P(116, -14), P(116, 14), P(70, 36), P(-104, 36) }, Dim);
            DrawColoredPolygon(new[] { P(-104, -28), P(-104, 28), P(-104 - 70 * Feed.Power, 0) }, Accent);
            Say(Math.Round(Feed.Upright * 90).ToString("0") + "°", D, Mid + 112, 64, Ink);
            Say(Feed.Upright > 0.95f ? "HOVER" : Feed.Upright < 0.05f ? "CRUISE" : "TURNING", D, Mid + R - 24, 34, Dim);

            // The load.
            Say("SEATS", E - 196, 56, 40, Dim, -1);
            Say("CARGO", E - 196, 142, 40, Dim, -1);
            for (int i = 0; i < 6; i++)
            {
                DrawRect(new Rect2(E - 46 + i * 41, 35, 32, 42), i < Feed.Passengers ? Styles.Good : Line);
                DrawRect(new Rect2(E - 46 + i * 41, 121, 32, 42), i < Feed.Note.Cases ? Accent : Line);
            }
            Say("GND", E - 196, 232, 40, Dim, -1);
            Say(FlightDeckRules.Metres(Read.Ground) + " M", E + 194, 232, 54, Ink, 1);
            Lamps(346);
            Say(Phase, E, 434, 44, Accent, 0, 390);
        }
    }

    /// <summary>Lines on clear glass, over what they mean when seen from the seat behind it.</summary>
    internal sealed partial class HudFace : FlightFace
    {
        /// <summary>Metres from the eye to the glass.</summary>
        public float Away = 0.88f;
        public override Vector2 Page => new(1200, 720);
        private static readonly Color Light = new(0.42f, 1f, 0.72f), Faint = new(0.20f, 0.52f, 0.36f), Mark = new(1f, 0.72f, 0.22f);

        public override void _Draw()
        {
            Vector2 hub = Page / 2;
            float perRad = 3000 * Away;   // three pixels to the millimetre

            // The horizon and the ladder, where they are outside.
            float bank = -(float)Read.Bank;
            Vector2 At(float px, double up) => hub + new Vector2(px, (float)Math.Tan(Read.Pitch - up) * perRad).Rotated(bank);
            for (int d = -20; d <= 20; d += 5)
            {
                double up = d * Math.PI / 180;
                Vector2 l = At(-250, up), r = At(250, up);
                float off = (l.Y + r.Y) / 2 - hub.Y;
                if (off < -190 || off > 250) continue;
                float gap = d == 0 ? 70 : 130;
                DrawLine(l, At(-gap, up), d == 0 ? Light : Faint, d == 0 ? 7 : 5, true);
                DrawLine(At(gap, up), r, d == 0 ? Light : Faint, d == 0 ? 7 : 5, true);
                if (d != 0) Say(Math.Abs(d).ToString(), r.X + 34, r.Y, 40, Faint);
            }
            DrawArc(hub, 17, 0, Mathf.Tau, 24, Light, 6, true);
            DrawLine(hub + new Vector2(-48, 0), hub + new Vector2(-17, 0), Light, 6, true);
            DrawLine(hub + new Vector2(48, 0), hub + new Vector2(17, 0), Light, 6, true);
            DrawLine(hub + new Vector2(0, -34), hub + new Vector2(0, -17), Light, 6, true);

            // The pad: a box on it, or an arrow at the edge towards it.
            if (double.IsFinite(Read.Aim) && Read.Range > 12)
            {
                const float wide = 330, high = 200;
                bool ahead = Math.Abs(Read.Aim) < 1.2;
                Vector2 to = ahead ? new Vector2((float)Math.Tan(Read.Aim) * perRad, (float)Math.Tan(Read.Pitch - Read.AimUp) * perRad).Rotated(bank) : new Vector2(Math.Sign(Read.Aim) * 9999, 0);
                bool seen = Mathf.Abs(to.X) < wide && Mathf.Abs(to.Y) < high;
                if (seen)
                {
                    Vector2 c = hub + to;
                    DrawPolyline(new[] { c + new Vector2(0, -34), c + new Vector2(34, 0), c + new Vector2(0, 34), c + new Vector2(-34, 0), c + new Vector2(0, -34) }, Mark, 7, true);
                    Say(FlightDeckRules.Metres(Read.Range), c.X, c.Y + 62, 44, Mark);
                }
                else
                {
                    Vector2 c = hub + to * Mathf.Min(wide / Mathf.Max(1, Mathf.Abs(to.X)), high / Mathf.Max(1, Mathf.Abs(to.Y))), on = to.Normalized(), across = on.Orthogonal() * 15;
                    DrawColoredPolygon(new[] { c + on * 28, c - on * 20 + across, c - on * 20 - across }, Mark);
                }
            }

            // Heading along the top.
            const float half = 330, reach = Mathf.Pi / 4;
            DrawLine(new Vector2(hub.X - half, 114), new Vector2(hub.X + half, 114), Faint, 4);
            if (double.IsFinite(Read.North))
            {
                for (int d = 0; d < 360; d += 10)
                {
                    float off = (float)DashRules.Wrap(Read.North + d * Math.PI / 180);
                    if (Mathf.Abs(off) > reach) continue;
                    float px = hub.X + off / reach * half;
                    DrawLine(new Vector2(px, d % 30 == 0 ? 92 : 101), new Vector2(px, 113), Light, 5);
                    if (d % 30 == 0 && Mathf.Abs(off) > 0.26f) Say(d % 90 == 0 ? "NESW".Substring(d / 90, 1) : (d / 10).ToString("00"), px, 58, 52, Light);
                }
                DrawRect(new Rect2(hub.X - 78, 8, 156, 78), Light, false, 5);
                Say(DashRules.Heading(Read.North).ToString("000"), hub.X, 47, 70, Light);
            }

            // Speed to the left, height to the right.
            Say(Math.Round(Read.Speed).ToString("0"), 208, hub.Y, 112, Light, 1, 190);
            DrawRect(new Rect2(8, hub.Y - 62, 214, 124), Light, false, 5);
            Say("M/S", 115, hub.Y + 96, 46, Light);
            Say(FlightDeckRules.Metres(Read.Altitude), 1178, hub.Y, 112, Light, 1, 190);
            DrawRect(new Rect2(978, hub.Y - 62, 214, 124), Light, false, 5);
            Say("ALT", 1085, hub.Y + 96, 46, Light);
            Say(Math.Round(Read.Climb).ToString("+0;-0;0"), 1085, hub.Y - 104, 62, Light);
            if (Read.Ground < 60) Say("GND " + FlightDeckRules.Metres(Read.Ground), 1085, hub.Y + 154, 52, Mark, 0, 210);

            Say(Phase, 20, 670, 62, Light, -1, 380);
            Say(To, hub.X, 670, 50, Light, 0, 370);
            Say(Left, 1180, 670, 80, Light, 1);
        }
    }
}
