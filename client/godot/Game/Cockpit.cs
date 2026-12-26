// The driver's controls of one drawn vehicle: the shared `vehicle.cockpit.v1`
// on the model's `cockpit` mount (docs/VEHICLES.md). Its wheel turns with the
// front wheels, the driver's hands hold the rim, and its screen shows speed,
// heading and the marked destination to whoever sits in that vehicle. A model
// without the mount is drawn as it is.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game
{
    /// <summary>What Boot knows and the vehicle does not: the driver's predicted speed and the compass's one marker.</summary>
    public struct DashFeed
    {
        /// <summary>m/s as the HUD shows it; NaN when we do not drive.</summary>
        public double Speed;
        /// <summary>The marker as the compass writes it; "" for none.</summary>
        public string Marker;
        /// <summary>Its bearing from the camera's facing, radians, right positive.</summary>
        public double Bearing;
        public Vector3 Facing;
    }

    public sealed class Cockpit
    {
        public const string Asset = "vehicle.cockpit.v1";
        private const double Refresh = 1 / 20.0;
        private static readonly Vector2I Pixels = new(1048, 448);   // the glass is 262 x 112 mm

        /// <summary>The vehicle's model these belong to.</summary>
        public readonly Node3D Model;

        private readonly StandardMaterial3D _glass;
        private readonly Color _tint;
        private Node3D _steer;
        private MeshInstance3D _screen;
        private Basis _rest;
        private WheelHands _hands;
        private SubViewport _view;
        private DashFace _face;
        private double _next, _speed;

        /// <summary>The accent of a make, by the last word of the vehicle's id.</summary>
        public static Color Tint(string def) => (def ?? "").Substring((def ?? "").LastIndexOf('.') + 1) switch
        {
            "rivet" => Color.FromHtml("#F2A516"),
            "lumen" => Color.FromHtml("#2CB4DC"),
            "switchback" => Color.FromHtml("#D8432B"),
            _ => Color.FromHtml("#F2701D"),
        };

        public Cockpit(Node3D model, string def, AssetRegistry assets)
        {
            Model = model;
            _tint = Tint(def);
            if (AssetRegistry.FindNode(model, "cockpit") is not Node3D mount) return;
            _glass = new StandardMaterial3D { AlbedoColor = new Color(0.012f, 0.016f, 0.022f), Roughness = 0.22f };
            assets.Attach(Asset, mount, holder =>
            {
                holder.Basis = Frame.ModelFlip.Inverse();   // the vehicle's own model is flipped already
                _steer = AssetRegistry.FindNode(holder, "steer");
                _screen = AssetRegistry.FindNode(holder, "screen") as MeshInstance3D;
                if (_steer != null) _rest = _steer.Basis;
                _screen?.SetSurfaceOverrideMaterial(0, _glass);
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(holder))
                    for (int i = 0; mi.Mesh != null && i < mi.Mesh.GetSurfaceCount(); i++)
                        if (mi.Mesh.SurfaceGetMaterial(i) is BaseMaterial3D m && m.ResourceName == "accent")
                            mi.SetSurfaceOverrideMaterial(i, AssetRegistry.Tinted(m, _tint, false));
            });
        }

        /// <summary>Whether this model has a wheel to hold.</summary>
        public bool Ready => _steer != null && GodotObject.IsInstanceValid(_steer);

        /// <summary>Whether its display is on: then the HUD leaves the speed to it.</summary>
        public bool Showing => _view != null;

        /// <summary>Once a frame, after the vehicle and its driver stand where they are drawn. `steer`: the front wheels' angle; `driver`: the body at the wheel, or null.</summary>
        public void Step(double steer, Node3D driver)
        {
            if (!Ready) return;
            // Left on the road is left at the wheel: about the axis that points at the driver.
            _steer.Basis = _rest * new Basis(Vector3.Back, (float)(steer * DashRules.WheelRatio));
            if (_hands != null && (driver == null || _hands.Body != driver)) { _hands.Release(); _hands = null; }
            if (driver != null) (_hands ??= new WheelHands(driver, _steer)).Keep();
        }

        /// <summary>The display, for the vehicle we sit in; any other's is dark glass. `top` is as fast as it goes, m/s.</summary>
        public void Show(EntityView vehicle, WheelMotion motion, DashFeed feed, bool ours, double top)
        {
            if (!Ready || _screen == null) return;
            if (!ours)
            {
                if (_view == null) return;
                _view.QueueFree();
                _view = null; _face = null;
                _glass.ShadingMode = BaseMaterial3D.ShadingModeEnum.PerPixel;
                _glass.AlbedoTexture = null;
                _glass.AlbedoColor = new Color(0.012f, 0.016f, 0.022f);
                return;
            }
            if (_view == null)
            {
                _face = new DashFace { Accent = _tint, Size = DashFace.Page };
                _view = new SubViewport
                {
                    Name = "dash", Size = Pixels, Size2DOverride = (Vector2I)DashFace.Page, Size2DOverrideStretch = true,
                    Disable3D = true, Msaa2D = Viewport.Msaa.Msaa4X, RenderTargetUpdateMode = SubViewport.UpdateMode.Once,
                };
                _view.AddChild(_face);
                _screen.AddChild(_view);
                _glass.ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded;
                _glass.AlbedoColor = Colors.White;
                _glass.AlbedoTexture = _view.GetTexture();
                _next = 0;
            }
            _speed = double.IsFinite(feed.Speed) ? feed.Speed : vehicle.Speed;
            if (Clock.Now < _next) return;
            _next = Clock.Now + Refresh;

            Transform3D hull = vehicle.Root.GlobalTransform;
            Sim.Vec3 at = Frame.Where(hull.Origin), nose = Frame.ToSim(hull.Basis.Z.Normalized());
            var (n, e, s, w) = Bearing.Cardinals(at, nose);
            var (name, metres) = DashRules.Split(feed.Marker);
            _face.Kmh = (int)Math.Round(_speed * 3.6);
            _face.Fraction = (float)Math.Clamp(_speed / top, 0, 1);
            _face.Gear = DashRules.Gear(motion.Speed);
            _face.North = n; _face.East = e; _face.South = s; _face.West = w;
            _face.Target = name; _face.Metres = metres;
            _face.TargetAt = DashRules.Wrap(feed.Bearing + Bearing.To(at, nose, at + Frame.ToSim(feed.Facing)));
            _face.Hull = vehicle.HealthFraction;
            _face.Grade = DashRules.Grade(Sim.Vec3.Dot(nose, at.Normalized()));
            _face.QueueRedraw();
            _view.RenderTargetUpdateMode = SubViewport.UpdateMode.Once;
        }

        /// <summary>Test and rig readout: how well the hands hold.</summary>
        public string Hands => _hands?.Describe() ?? "none";
    }

    /// <summary>
    /// Both hands of a seated body on a steering wheel. The fists, fingers and
    /// wrists are those of `sit_drive`, which was posed on an upright wheel;
    /// the solver (HandIk) carries them onto this one, wherever it is and
    /// however far it is turned.
    /// </summary>
    internal sealed class WheelHands
    {
        public readonly Node3D Body;
        private readonly Node3D _frame;
        private readonly Skeleton3D _skeleton;
        private readonly HandIk _ik;
        private readonly List<HandIk> _pieces = new();
        private readonly Node3D[] _rims = new Node3D[2];
        private int _scan;

        /// <summary>`stick`: the hands hold upright grips and not a rim. `rims`: where the two are looked for, if not on `steer`; they move by themselves then (Follow).</summary>
        public WheelHands(Node3D body, Node3D steer, string right = "grip", string left = "fore", bool stick = false, Node3D rims = null)
        {
            Body = body;
            (_rims[0], _rims[1]) = (AssetRegistry.FindNode(rims ?? steer, right), AssetRegistry.FindNode(rims ?? steer, left));
            foreach (Skeleton3D s in AssetRegistry.Descendants<Skeleton3D>(body)) { _skeleton = s; break; }
            AnimationPlayer player = null;
            foreach (AnimationPlayer p in AssetRegistry.Descendants<AnimationPlayer>(body)) { player = p; break; }
            if (_skeleton == null || player == null || !player.HasAnimation("sit_drive")) return;
            // A body's own frame has the nose along +Z and the wheel's has the
            // driver there: half a turn, and the hands' sockets with it.
            var half = new Basis(Vector3.Up, Mathf.Pi);
            _frame = new Node3D { Name = "hands", Basis = half };
            steer.AddChild(_frame);
            for (int s = 0; s < 2; s++)
                if (_rims[s] is Node3D rim)
                    _frame.AddChild(new Node3D { Name = s == 0 ? "grip" : "fore", Position = rims == null ? half.Inverse() * rim.Position : _frame.ToLocal(rim.GlobalPosition) });
            _ik = new HandIk { Name = "WheelIk", Straight = 1f };
            _skeleton.AddChild(_ik);
            if (_ik.Reference(body, player.GetAnimation("sit_drive"), _frame))
            {
                for (int s = 0; stick && s < 2; s++)
                {
                    int side = s == 0 ? 1 : -1;
                    _ik.Grab[s] = OnStick(side, _frame.GetNode<Node3D>(s == 0 ? "grip" : "fore").Position);
                    // The thumb closes over the inner side and does not stand off behind.
                    _ik.LayThumb(s, new Vector3(side * 5.2f, 4.4f, -0.1f), new Vector3(side * 3.4f, 3.0f, 5.5f));
                }
                return;
            }
            _ik.QueueFree();
            _ik = null;
        }

        /// <summary>
        /// The clip's fist lies slantwise over a rim, thumb and knuckles 40
        /// degrees inwards, and what it holds passes 2.6 cm before the hand's
        /// mount. On an upright grip the forearm is rolled back by that much
        /// and the hollow of the fist brought onto the grip. `side` 1 is the
        /// right hand; the frame's own +X is to the left.
        /// </summary>
        private static Transform3D OnStick(int side, Vector3 grip)
        {
            var turn = new Basis(Vector3.Back, side * Mathf.DegToRad(40));
            var hollow = new Vector3(side * -0.005f, 0.018f, 0.026f);
            return new Transform3D(turn, grip - turn * hollow);
        }

        /// <summary>Once a frame, for two grips that move apart: stick and throttle. Each hand leans with its own.</summary>
        public void Follow()
        {
            if (_ik == null || _rims[0] == null || _rims[1] == null) return;
            for (int s = 0; s < 2; s++)
            {
                Transform3D at = _frame.GlobalTransform.AffineInverse() * _rims[s].GlobalTransform;
                Transform3D hold = OnStick(s == 0 ? 1 : -1, Vector3.Zero);
                var lean = at.Basis.Orthonormalized() * new Basis(Vector3.Up, Mathf.Pi);   // the frame is half a turn from the model
                _ik.Grab[s] = new Transform3D(lean, at.Origin) * hold;
            }
        }

        /// <summary>Once a frame: a glove put on at the wheel holds it too.</summary>
        public void Keep()
        {
            if (_ik == null || _scan++ % 30 != 0 || !GodotObject.IsInstanceValid(_skeleton)) return;
            foreach (Skeleton3D other in AssetRegistry.Descendants<Skeleton3D>(_skeleton.GetParent()))
            {
                if (other == _skeleton) continue;
                bool has = false;
                foreach (Node c in other.GetChildren()) has |= c is HandIk h && h.Source == _ik;
                if (has) continue;
                var piece = new HandIk { Name = "WheelIk", Source = _ik };
                other.AddChild(piece);
                _pieces.Add(piece);
            }
        }

        public void Release()
        {
            foreach (HandIk p in _pieces) if (GodotObject.IsInstanceValid(p)) p.QueueFree();
            if (_ik != null && GodotObject.IsInstanceValid(_ik)) _ik.QueueFree();
            if (_frame != null && GodotObject.IsInstanceValid(_frame)) _frame.QueueFree();
        }

        public string Describe() => _ik == null || !GodotObject.IsInstanceValid(_ik) ? "no solver"
            : FormattableString.Invariant($"beyond reach {_ik.Short * 100:0.0} cm, wrists {_ik.WristBend(0):0}/{_ik.WristBend(1):0} deg, {_ik.AnatomyText()}");
    }

    /// <summary>What every display draws with: its colours and its lettering.</summary>
    internal abstract partial class InstrumentFace : Control
    {
        protected static readonly Color Back = new(0.018f, 0.026f, 0.036f), Line = new(0.17f, 0.21f, 0.25f), Dim = new(0.50f, 0.56f, 0.60f), Ink = new(0.95f, 0.96f, 0.93f);
        protected static Font Face => Styles.Display ?? ThemeDB.FallbackFont;

        /// <summary>Text with its capitals centred on `mid`; `align` -1 starts at x, 0 is centred on it, 1 ends there.</summary>
        protected void Say(string text, float x, float mid, int size, Color c, int align = 0, float room = 0)
        {
            float w = Face.GetStringSize(text, HorizontalAlignment.Left, -1, size).X;
            if (room > 0 && w > room) { size = (int)(size * room / w); w = room; }
            DrawString(Face, new Vector2(x - (align < 0 ? 0 : align > 0 ? w : w / 2), mid + size * 0.35f), text, HorizontalAlignment.Left, -1, size, c);
        }
    }

    /// <summary>The dashboard's one page. Big things only: it is read at arm's length through a steering wheel.</summary>
    internal sealed partial class DashFace : InstrumentFace
    {
        public static readonly Vector2 Page = new(655, 280);

        public Color Accent;
        public int Kmh, Grade;
        public float Fraction, Hull = 1;
        public char Gear = 'N';
        public double North, East, South, West, TargetAt;
        public string Target = "", Metres = "";


        public override void _Draw()
        {
            DrawRect(new Rect2(Vector2.Zero, Page), Back);

            // The heading: a tape under a fixed mark.
            const float mid = 327.5f, half = 215, seen = Mathf.Pi / 2.6f;
            DrawLine(new Vector2(mid - half, 61), new Vector2(mid + half, 61), Line, 2);
            if (double.IsFinite(North))
            {
                for (int d = 0; d < 360; d += 15)
                {
                    float off = (float)DashRules.Wrap(North + d * Math.PI / 180);
                    if (Mathf.Abs(off) > seen) continue;
                    float x = mid + off / seen * half;
                    if (d % 45 != 0) DrawLine(new Vector2(x, 48), new Vector2(x, 60), Dim, 2.5f);
                }
                void Point(string name, double bearing, int size)
                {
                    float off = (float)DashRules.Wrap(bearing);
                    if (Mathf.Abs(off) > seen || Mathf.Abs(off) < 0.30f) return;
                    Say(name, mid + off / seen * half, 38, size, name == "N" ? Accent : Ink);
                }
                Point("N", North, 34); Point("E", East, 34); Point("S", South, 34); Point("W", West, 34);
                double q = Math.PI / 4;
                Point("NE", North + q, 25); Point("SE", East + q, 25); Point("SW", South + q, 25); Point("NW", West + q, 25);
                DrawRect(new Rect2(mid - 47, 8, 94, 46), Accent);
                Say(DashRules.Heading(North).ToString("000"), mid, 31, 42, Back);
            }
            DrawColoredPolygon(new[] { new Vector2(mid - 9, 54), new Vector2(mid + 9, 54), new Vector2(mid, 66) }, Accent);

            // Speed, and how much of the most it is.
            Say(Kmh.ToString(), 212, 142, 146, Ink, 1);
            Say("KM/H", 226, 182, 32, Dim, -1);
            Say(Gear.ToString(), 247, 122, 62, Gear == 'R' ? Styles.Danger : Gear == 'D' ? Accent : Dim);
            const int cells = 16;
            for (int i = 0; i < cells; i++)
                DrawRect(new Rect2(26 + i * 17.4f, 222, 13.4f, 30), i < Mathf.RoundToInt(Fraction * cells) ? (i >= cells - 3 ? Styles.Danger : Accent) : Line);

            // The marked destination: which way, and how far.
            DrawLine(new Vector2(326, 84), new Vector2(326, 256), Line, 2);
            var hub = new Vector2(394, 136);
            bool aim = Target != "" && double.IsFinite(TargetAt);
            DrawArc(hub, 45, 0, Mathf.Tau, 48, aim ? Dim : Line, 3, true);
            if (aim)
            {
                Vector2 At(float x, float y) => hub + new Vector2(x, y).Rotated((float)TargetAt);
                DrawColoredPolygon(new[] { At(0, -36), At(23, 25), At(0, 12) }, Accent);
                DrawColoredPolygon(new[] { At(0, -36), At(0, 12), At(-23, 25) }, Accent.Lightened(0.35f));
                Say(Metres == "" ? "-" : Metres.ToUpperInvariant(), 456, 119, 50, Ink, -1, 180);
                Say(Target.ToUpperInvariant(), 456, 161, 29, Dim, -1, 180);
            }
            else
            {
                Say("NO PIN", 456, 122, 40, Dim, -1);
                Say("SET ONE ON THE MAP", 456, 158, 24, Dim, -1, 180);
            }

            // Hull and grade.
            Color hull = Hull > 0.5f ? Styles.Good : Hull > 0.25f ? Styles.Amber : Styles.Danger;
            Say("HULL", 346, 216, 27, Dim, -1);
            Say(Mathf.CeilToInt(Hull * 100) + "%", 490, 216, 32, Ink, 1);
            DrawRect(new Rect2(346, 236, 144, 16), Line);
            DrawRect(new Rect2(346, 236, 144 * Hull, 16), hull);
            Say("GRADE", 512, 216, 27, Dim, -1);
            Say(Grade.ToString("+0;-0;0") + "°", 632, 216, 32, Ink, 1);
            var foot = new Vector2(572, 246);
            Vector2 slope = Vector2.Right.Rotated(-Mathf.DegToRad(Mathf.Clamp(Grade, -40, 40)));
            DrawLine(foot - Vector2.Right * 60, foot + Vector2.Right * 60, Line, 3);
            DrawLine(foot - slope * 46, foot + slope * 46, Accent, 5, true);
        }
    }
}
