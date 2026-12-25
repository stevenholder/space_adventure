// Phase 31: soft death on the HUD. Three dumb pieces Boot.Phase31 feeds each
// frame: the local downed screen (greyed world, bleed bar, who is working on
// you, the give-up hold), the safe/contested tag under the build label (with
// a centre flash on crossing the border), and screen-projected name plates
// for party members and downed bodies (there were no name plates before).

using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game.UI
{
    public sealed class DownedView
    {
        private readonly ColorRect _shade;
        private readonly Control _box;
        private readonly Control _bleed;
        private readonly Label _actor, _hint;
        private readonly Control _giveUp;
        private readonly Label _rule;
        private readonly PanelContainer _secPanel;
        private readonly Label _sec;
        private readonly Label _secFlash;
        private readonly Control _plateLayer;
        private readonly Dictionary<uint, Label> _plates = new Dictionary<uint, Label>();
        private readonly List<uint> _stale = new List<uint>();
        private int _safe = -1;
        private double _flashAt = -99;

        /// <summary>How long the border flash stays up, seconds.</summary>
        public const double FlashSeconds = 2.5;

        // Grey the world and darken it towards a red rim. Reads the screen, so
        // it greys the HUD drawn under it too: the downed screen is the HUD.
        // ponytail: one full-screen canvas shader, no post-process pass.
        private const string ShadeShader = @"shader_type canvas_item;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear;
void fragment() {
    vec3 c = texture(screen_tex, SCREEN_UV).rgb;
    float g = dot(c, vec3(0.299, 0.587, 0.114));
    vec2 d = SCREEN_UV - vec2(0.5);
    float rim = smoothstep(0.25, 0.75, length(d) * 1.4);
    vec3 o = mix(vec3(g), c, 0.15) * 0.55;
    o = mix(o, vec3(0.35, 0.02, 0.02), rim * 0.6);
    COLOR = vec4(o, 1.0);
}";

        public DownedView(Control root)
        {
            _plateLayer = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
            _plateLayer.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            root.AddChild(_plateLayer);

            _shade = new ColorRect { MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false, Color = new Color(0, 0, 0, 0.5f) };
            _shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            _shade.Material = new ShaderMaterial { Shader = new Shader { Code = ShadeShader } };
            root.AddChild(_shade);

            var col = Styles.Column(10);
            col.MouseFilter = Control.MouseFilterEnum.Ignore;
            col.SetAnchorsPreset(Control.LayoutPreset.Center);
            col.GrowHorizontal = Control.GrowDirection.Both;
            col.GrowVertical = Control.GrowDirection.Both;
            var title = Styles.Display_("YOU ARE DOWN", 48, Styles.Cream);
            title.HorizontalAlignment = HorizontalAlignment.Center;
            col.AddChild(title);
            _bleed = Styles.Progress(1f, Styles.Danger, "", 460f);
            _bleed.CustomMinimumSize = new Vector2(460, 22);
            _bleed.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            col.AddChild(_bleed);
            _actor = Styles.Display_("", 20, Styles.Good);
            _actor.HorizontalAlignment = HorizontalAlignment.Center;
            col.AddChild(_actor);
            col.AddChild(Styles.Gap(18));
            _giveUp = Styles.Progress(0f, Styles.Dust, "", 260f);
            _giveUp.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            col.AddChild(_giveUp);
            _rule = Styles.Display_("", 15, Styles.Cream); // what a death here keeps and drops (DeathRule)
            _rule.HorizontalAlignment = HorizontalAlignment.Center;
            col.AddChild(_rule);
            _hint = Styles.Display_("", 13, Styles.Dust);
            _hint.HorizontalAlignment = HorizontalAlignment.Center;
            col.AddChild(_hint);
            _box = col;
            _box.Visible = false;
            root.AddChild(_box);

            _secPanel = Styles.Panel(Styles.SkewRight);
            _secPanel.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(_secPanel, Control.LayoutPreset.TopRight, 14, 30);
            _sec = Styles.Display_("", 15, Styles.Dust);
            _sec.HorizontalAlignment = HorizontalAlignment.Right;
            Styles.Body(_secPanel).AddChild(_sec);
            _secPanel.Visible = false;
            root.AddChild(_secPanel);

            _secFlash = Styles.Display_("", 30, Styles.Cream);
            _secFlash.HorizontalAlignment = HorizontalAlignment.Center;
            Styles.Pin(_secFlash, Control.LayoutPreset.CenterTop, 0, 140, 900);
            _secFlash.Visible = false;
            root.AddChild(_secFlash);
        }

        /// <summary>The local downed screen; on = false hides it all.</summary>
        public void SetDowned(bool on, float bleedFrac, double bleedSecs, string actorLine, bool hostileActor, float giveUpFrac, string giveUpKey, string rule = "", bool still = false)
        {
            _shade.Visible = on;
            _box.Visible = on;
            if (!on) return;
            SetBar(_bleed, bleedFrac, $"BLEEDING OUT  ·  {System.Math.Ceiling(System.Math.Max(0, bleedSecs)):0} S");
            _actor.Text = actorLine ?? "";
            _actor.AddThemeColorOverride("font_color", hostileActor ? Styles.Danger : Styles.Good);
            SetBar(_giveUp, giveUpFrac, giveUpFrac > 0 ? "GIVING UP…" : $"HOLD {giveUpKey} TO GIVE UP");
            _rule.Text = rule ?? "";
            _hint.Text = (still ? "TOO WEAK TO CRAWL" : "CRAWL WITH WASD") + "  ·  ANYONE NEARBY CAN REVIVE YOU OR DRAG YOU";
        }

        /// <summary>The security tag; a change of side flashes the centre line.</summary>
        public void SetSecurity(bool known, bool safe, double now)
        {
            _secPanel.Visible = known;
            if (!known) { _secFlash.Visible = false; return; }
            int s = safe ? 1 : 0;
            if (_safe >= 0 && s != _safe) _flashAt = now;
            _safe = s;
            Color c = safe ? Styles.Good : Styles.Danger;
            _sec.Text = safe ? "SAFE ZONE" : "CONTESTED  ·  PVP";
            _sec.AddThemeColorOverride("font_color", c);
            double age = now - _flashAt;
            // The tag pulses with the flash, then settles.
            float pulse = age < FlashSeconds ? 0.5f + 0.5f * Mathf.Cos((float)age * 12f) : 0f;
            _secPanel.Modulate = new Color(1, 1, 1, 1).Lerp(new Color(1.6f, 1.6f, 1.6f, 1), pulse);
            _secFlash.Visible = age < FlashSeconds;
            if (_secFlash.Visible)
            {
                _secFlash.Text = safe ? "ENTERING SAFE ZONE" : "ENTERING CONTESTED SPACE  ·  PLAYERS CAN HURT YOU";
                _secFlash.AddThemeColorOverride("font_color", c);
                _secFlash.Modulate = new Color(1, 1, 1, Mathf.Clamp((float)(FlashSeconds - age) / 0.6f, 0f, 1f));
            }
        }

        /// <summary>The death-rule line the downed screen shows now (the rig logs it).</summary>
        public string RuleText => _box.Visible ? _rule.Text : "";

        /// <summary>Text the security tag reads now (the rig logs it).</summary>
        public string SecurityText => _secPanel.Visible ? _sec.Text : "";

        /// <summary>Name plates over the given bodies, pooled by id; anything not given goes.</summary>
        public void SetPlates(Camera3D cam, IEnumerable<(uint id, Vector3 world, string text, Color color)> plates)
        {
            _stale.Clear();
            _stale.AddRange(_plates.Keys);
            if (cam != null)
                foreach (var (id, world, text, color) in plates)
                {
                    if (cam.IsPositionBehind(world)) continue;
                    float depth = cam.GlobalPosition.DistanceTo(world);
                    if (!_plates.TryGetValue(id, out Label l))
                    {
                        l = Styles.Display_("", 14, color);
                        l.HorizontalAlignment = HorizontalAlignment.Center;
                        l.MouseFilter = Control.MouseFilterEnum.Ignore;
                        l.AddThemeConstantOverride("outline_size", 4);
                        l.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0, 0.8f));
                        _plateLayer.AddChild(l);
                        _plates[id] = l;
                    }
                    _stale.Remove(id);
                    l.Text = text;
                    l.AddThemeColorOverride("font_color", color);
                    l.AddThemeFontSizeOverride("font_size", (int)Mathf.Clamp(260f / Mathf.Max(depth, 1f), 11f, 18f));
                    l.ResetSize();
                    Vector2 at = cam.UnprojectPosition(world);
                    l.Position = new Vector2(at.X - l.Size.X * 0.5f, at.Y - l.Size.Y);
                }
            foreach (uint id in _stale)
            {
                _plates[id].QueueFree();
                _plates.Remove(id);
            }
        }

        public int PlateCount => _plates.Count;

        private static void SetBar(Control bar, float frac, string text)
        {
            foreach (Node n in bar.GetChildren())
            {
                if (n is ColorRect fill) Styles.SetFill(fill, Mathf.Clamp(frac, 0f, 1f));
                if (n is Label l) l.Text = text;
            }
        }
    }
}
