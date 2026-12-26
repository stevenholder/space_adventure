// Combat feedback (GDD "UI style guide", "Combat feedback"): damage numbers
// at the hit's world point rising 0.8 m over 0.6 s, amber for kills; a
// 120 ms four-tick hit marker at the reticle for YOUR landed shots; a 500 ms
// danger arc at the screen edge in the attacker's direction when the hit is
// on YOU. A headshot (Phase 28) draws the ticks larger and in a warm red-orange
// (a kill stays amber, larger if it was a headshot). Phase 30: a hit armor
// STOPPED (pen below class) draws small steel-blue ticks and the word under the
// reticle; one that went through armor says PEN. The single loudest Borderlands signature, and the whole reason
// shots need to feel landed.

using System.Collections.Generic;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game.UI
{
    public sealed class CombatFeed
    {
        private const double NumberSeconds = 0.6;
        private const float NumberRiseMeters = 0.8f;
        private const double MarkerSeconds = 0.12;
        private const double IncomingSeconds = 0.5;

        private sealed class Popup
        {
            public Label Label;
            public Vector3 WorldPos;
            public double BornAt;
            public float Stagger;
        }

        private readonly Control _root;
        internal CombatOptions Options = new();
        private readonly List<Popup> _popups = new();
        private readonly ColorRect[] _markerTicks = new ColorRect[4];
        private readonly ColorRect[] _incoming = new ColorRect[8];
        private double _markerUntil;
        private bool _markerKill, _markerHead, _markerStopped;
        private Label _markerWord;
        private static readonly Color HeadshotColor = Color.FromHtml("#FF6A2B");
        private readonly double[] _incomingUntil = new double[8];

        public CombatFeed(Control root)
        {
            _root = root;

            // The four hit-marker ticks around screen center, hidden until a
            // shot lands. Diagonal offsets; rotation gives the X shape.
            for (int i = 0; i < 4; i++)
            {
                var t = new ColorRect
                {
                    Size = new Vector2(12, 3), Color = Styles.Cream, PivotOffset = new Vector2(6, 1.5f),
                    Rotation = Mathf.DegToRad(i % 2 == 0 ? 45 : -45), Visible = false,
                    MouseFilter = Control.MouseFilterEnum.Ignore,
                };
                _root.AddChild(t);
                _markerTicks[i] = t;
            }

            // 16 px with a dark outline (gap fix 2026-12-20): at 13 px with no
            // outline STOPPED vanished on bright sand and sky in the field.
            _markerWord = Styles.Display_("", 16, Styles.Shield);
            _markerWord.AddThemeConstantOverride("outline_size", 5);
            _markerWord.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0, 0.85f));
            _markerWord.MouseFilter = Control.MouseFilterEnum.Ignore;
            _markerWord.Visible = false;
            _root.AddChild(_markerWord);

            // Eight incoming-damage sectors hugging the screen edge.
            for (int i = 0; i < 8; i++)
            {
                var arc = new ColorRect
                {
                    Size = new Vector2(90, 8), Color = Styles.Danger, PivotOffset = new Vector2(45, 4),
                    Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore,
                };
                _root.AddChild(arc);
                _incoming[i] = arc;
            }
        }

        /// <summary>A landed hit somewhere in the world: pop the number.</summary>
        public void Damage(Vector3 worldPoint, int amount, bool kill, bool stopped = false)
        {
            if (!Options.Numbers) return;
            var l = Styles.Display_(amount.ToString(), kill ? 26 : stopped ? 15 : 18, kill ? Styles.Amber : stopped ? Styles.Shield : Styles.Cream);
            l.AddThemeConstantOverride("outline_size",4);
            l.AddThemeColorOverride("font_outline_color",Styles.Ink);
            _root.AddChild(l);
            // Volley legibility: stagger siblings horizontally a touch.
            _popups.Add(new Popup { Label = l, WorldPos = worldPoint, BornAt = Clock.Now, Stagger = (_popups.Count % 3 - 1) * 14 });
        }

        /// <summary>Your shot landed (kill turns the marker amber; a headshot is larger and red-orange).</summary>
        public void HitMarker(bool kill, bool headshot = false, bool armored = false, bool stopped = false)
        {
            // A headshot holds a little longer so it reads in a stream of body
            // hits; so does armor's word (Phase 30), or nobody reads it.
            _markerUntil = Clock.Now + (headshot || armored ? MarkerSeconds * 1.5 : MarkerSeconds);
            _markerKill = kill;
            _markerHead = headshot;
            _markerStopped = stopped;
            _markerWord.Text = !armored ? "" : stopped ? "STOPPED" : "PEN";
            _markerWord.AddThemeColorOverride("font_color", stopped ? Styles.Shield : Styles.Cream);
            OnMarker?.Invoke(headshot, armored, stopped);
        }

        /// <summary>The rig's ear on every marker (headshot, armored, stopped); null in play.</summary>
        public System.Action<bool, bool, bool> OnMarker;

        /// <summary>The rig: keep the CURRENT marker (the last real hit's) on screen that long.</summary>
        public void HoldMarker(double seconds) => _markerUntil = Clock.Now + seconds;

        /// <summary>True while a marker is drawn.</summary>
        public bool MarkerHeld => Options.Markers && Clock.Now < _markerUntil;

        /// <summary>The word under the reticle ("STOPPED", "PEN", "" for an unarmored hit); the rig and the selftest read it.</summary>
        public string MarkerWord => _markerWord?.Text ?? "";

        /// <summary>You were hit from `bearingRad` (egocentric, + = right).</summary>
        public void Incoming(double bearingRad)
        {
            if (double.IsNaN(bearingRad)) return;
            // Eight sectors: 0 = ahead, going clockwise (right first).
            int sector = (int)System.Math.Round(bearingRad / (System.Math.PI / 4));
            sector = ((sector % 8) + 8) % 8;
            _incomingUntil[sector] = Clock.Now + IncomingSeconds;
        }

        /// <summary>Per-frame: project, drift, fade, expire.</summary>
        public void Tick(Camera3D cam)
        {
            double now = Clock.Now;
            Vector2 screen = _root.Size;

            for (int i = _popups.Count - 1; i >= 0; i--)
            {
                var p = _popups[i];
                double age = now - p.BornAt;
                if (!Options.Numbers || age > NumberSeconds)
                {
                    p.Label.QueueFree();
                    _popups.RemoveAt(i);
                    continue;
                }
                float k = (float)(age / NumberSeconds);
                Vec3 at = Frame.ToSim(p.WorldPos);
                Vector3 world = Options.ReducedMotion ? Frame.Draw(at) : Frame.Draw(at + at.Normalized() * (NumberRiseMeters * k));
                if (cam.IsPositionBehind(world)) { p.Label.Visible = false; continue; }
                Vector2 sp = cam.UnprojectPosition(world);
                p.Label.Visible = true;
                p.Label.Position = new Vector2(sp.X + p.Stagger, sp.Y);
                p.Label.Modulate = new Color(1, 1, 1, 1f - k * k);
            }

            // Hit marker: four ticks in an X, gap in the middle.
            bool marker = now < _markerUntil;
            float cx = screen.X * 0.5f, cy = screen.Y * 0.5f;
            for (int i = 0; i < 4; i++)
            {
                var t = _markerTicks[i];
                t.Visible = Options.Markers && marker;
                if (!t.Visible) continue;
                t.Color = _markerKill ? Styles.Amber : _markerHead ? HeadshotColor : _markerStopped ? Styles.Shield : Styles.Cream;
                float len = _markerHead ? 16 : _markerStopped ? 9 : 12, thick = _markerHead ? 4 : 3, off = _markerHead ? 14 : 11;
                // In alternate palettes a kill closes the ticks into a diamond.
                // A headshot still uses the larger size, including on a kill.
                bool diamond=Options.Palette!=0 && _markerKill;
                if (Options.Palette!=0 && (_markerHead || _markerKill))
                    t.Color=FactionMark.Tint(Stance.Enemy,Options.Palette);
                if (diamond)
                {
                    off=_markerHead ? 9 : 7;
                    len=off*2*Mathf.Sqrt(2)+1;
                }
                t.Rotation=Mathf.DegToRad((diamond ? i is 0 or 3 : i%2==0) ? 45 : -45);
                t.Size = new Vector2(len, thick);
                t.PivotOffset = new Vector2(len / 2, thick / 2);
                float dx = (i % 2 == 0 ? 1 : -1) * off;
                float dy = (i < 2 ? -1 : 1) * off;
                t.Position = new Vector2(cx + dx - len / 2, cy + dy - thick / 2);
            }

            _markerWord.Visible = Options.Armor && marker && _markerWord.Text != "";
            if (_markerWord.Visible) _markerWord.Position = new Vector2(cx - _markerWord.Size.X / 2, cy + 26);

            // Incoming arcs: sector 0 top-center, clockwise.
            for (int i = 0; i < 8; i++)
            {
                var arc = _incoming[i];
                bool on = Options.Incoming && now < _incomingUntil[i];
                arc.Visible = on;
                if (!on) continue;
                arc.Color = Options.Palette==0 ? Styles.Danger : FactionMark.Tint(Stance.Enemy,Options.Palette);
                double ang = i * System.Math.PI / 4; // 0 ahead, + clockwise
                float px = cx + (float)System.Math.Sin(ang) * (cx - 70);
                float py = cy - (float)System.Math.Cos(ang) * (cy - 40);
                arc.Position = new Vector2(px - 45, py - 4);
                arc.Rotation = (float)ang;
            }
        }
    }
}
