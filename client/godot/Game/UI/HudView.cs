// The permanent HUD cluster in Scrapyard Comic (GDD "UI style guide":
// health bottom-left with shield above, ammo/credits bottom-right, the
// compass strip top-center), plus crosshair, event log, F3 debug overlay,
// and health bars over the wounded.

using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public sealed class HudView
    {
        private readonly Control _root;
        private readonly ColorRect _healthFill;
        private readonly ColorRect _shieldFill;
        private readonly Label _healthNum;
        private readonly Label _ammoMag;
        private readonly Label _ammoReserve;
        private readonly Label _credits;
        private readonly Label _carry; // Phase 30: kg / capacity, red and named when over
        private readonly ColorRect[] _cross = new ColorRect[4];
        private float _crossGap = -1f;
        private const float CrossTick = 6f, CrossThick = 2f;
        private readonly Panel _compass;
        private const float CompassWidth = 440f;
        private readonly Label _flight;
        private readonly Label _version;
        private readonly Label _banner;
        private readonly List<Label> _markers = new List<Label>();
        private readonly Label[] _log;
        private readonly Label _debug;
        private readonly PanelContainer _debugPanel;
        private readonly Control _healthBarLayer;
        private readonly ColorRect _death;
        private readonly Label _deathLine;
        private readonly Dictionary<uint, (Panel box, ColorRect fill)> _healthBars = new();
        private readonly List<uint> _staleBars = new();
        // Bars only for what you could plausibly shoot: 45 m, inside the pulse
        // rifle's 120 m max_range (+10 = 130), so the smaller one wins.
        private const float HealthBarRange = 45f;
        // Set by Boot alongside Sfx's copies; bars hide behind walls and hills.
        public SpaceAdventure.Sim.Collider[] Colliders;
        public SpaceAdventure.Sim.TerrainField Terrain;

        public HudView(Control root)
        {
            _root = root;

            // ---- bottom-left: health + shield --------------------------------
            var vitals = Styles.Panel(Styles.SkewLeft);
            vitals.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(vitals, Control.LayoutPreset.BottomLeft, 24, 24, 240);
            var vbody = Styles.Body(vitals);
            vbody.AddThemeConstantOverride("separation", 4);
            var (shieldBar, shieldFill) = Styles.Bar(Styles.Shield, 8);
            _shieldFill = shieldFill;
            vbody.AddChild(shieldBar);
            var (healthBar, healthFill) = Styles.Bar(Styles.Danger, 20);
            _healthFill = healthFill;
            _healthNum = Styles.Display_("100", 16, Styles.Cream);
            _healthNum.Position = new Vector2(8, -2);
            healthBar.AddChild(_healthNum);
            vbody.AddChild(healthBar);
            root.AddChild(vitals);

            // ---- bottom-right: ammo + credits --------------------------------
            var supply = Styles.Panel(Styles.SkewRight);
            supply.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(supply, Control.LayoutPreset.BottomRight, 24, 24);
            var sbody = Styles.Body(supply);
            _credits = Styles.Display_("0 CR", 16, Styles.Amber);
            _credits.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
            sbody.AddChild(_credits);
            _carry = Styles.Display_("", 13, Styles.Dust);
            _carry.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
            sbody.AddChild(_carry);
            var ammoRow = Styles.Row(6);
            ammoRow.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
            _ammoMag = Styles.Display_("--", 30, Styles.Cream);
            _ammoMag.VerticalAlignment = VerticalAlignment.Bottom;
            _ammoReserve = Styles.Display_("/ --", 16, Styles.Dust);
            _ammoReserve.VerticalAlignment = VerticalAlignment.Bottom;
            ammoRow.AddChild(_ammoMag);
            ammoRow.AddChild(_ammoReserve);
            sbody.AddChild(ammoRow);
            root.AddChild(supply);

            // ---- top-center: the compass strip -------------------------------
            var bg = Styles.Slate; bg.A = Styles.PanelOpacity;
            _compass = Styles.Box(bg, Styles.Ink, 3);
            _compass.CustomMinimumSize = new Vector2(CompassWidth, 36);
            _compass.ClipContents = true;
            Styles.Pin(_compass, Control.LayoutPreset.CenterTop, 0, 16, CompassWidth);
            // Center tick: where you look.
            _compass.AddChild(new ColorRect
            {
                Color = Styles.Amber, Position = new Vector2(CompassWidth / 2 - 1, 0),
                Size = new Vector2(2, 5), MouseFilter = Control.MouseFilterEnum.Ignore,
            });
            root.AddChild(_compass);

            // ---- flight readout, under the compass while seated --------------
            // ---- top-right: which build this is ------------------------------
            _version = Styles.Display_("", 12, Styles.Dust);
            Styles.Pin(_version, Control.LayoutPreset.TopRight, 14, 10);
            _version.HorizontalAlignment = HorizontalAlignment.Right;
            root.AddChild(_version);

            _flight = Styles.Display_("", 14, Styles.Cream);
            Styles.Pin(_flight, Control.LayoutPreset.CenterTop, 0, 52);
            _flight.Visible = false;
            root.AddChild(_flight);

            // ---- mission/party banner, below the flight line -----------------
            _banner = Styles.Display_("", 15, Styles.Amber);
            Styles.Pin(_banner, Control.LayoutPreset.CenterTop, 0, 76);
            _banner.Visible = false;
            root.AddChild(_banner);

            // ---- crosshair ---------------------------------------------------
            // Four ticks (up, right, down, left) on the screen centre. Closed
            // (gap 0) they are the old 12 px plus -- melee and empty hands; a
            // gun opens them to its predicted cone (Phase 28, SetCrosshair).
            for (int i = 0; i < 4; i++)
            {
                var bar = new ColorRect { Color = Styles.Cream, MouseFilter = Control.MouseFilterEnum.Ignore };
                bar.AnchorLeft = bar.AnchorRight = 0.5f;
                bar.AnchorTop = bar.AnchorBottom = 0.5f;
                root.AddChild(bar);
                _cross[i] = bar;
            }
            PlaceCrosshair(0f);

            // ---- Phase 12 channel bar, under the crosshair -------------------
            _channel = Styles.Progress(0f, Styles.Amber, "", 260f); // Phase 22: wide enough for "MAKING STEEL PLATE 2/4"
            Styles.Pin(_channel, Control.LayoutPreset.Center, 0, 34);
            _channel.Visible = false;
            root.AddChild(_channel);

            // ---- health bars over the wounded (screen-projected) -------------
            _healthBarLayer = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
            _healthBarLayer.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            root.AddChild(_healthBarLayer);

            // ---- event log, top-left -----------------------------------------
            var logBox = Styles.Column(0);
            logBox.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(logBox, Control.LayoutPreset.TopLeft, 16, 160);
            _log = new Label[6];
            for (int i = 0; i < _log.Length; i++)
            {
                _log[i] = Styles.Display_("", 12, Styles.Dust);
                logBox.AddChild(_log[i]);
            }
            root.AddChild(logBox);

            // ---- death overlay: the whole screen, over everything ------------
            _death = new ColorRect { Color = new Color(0.30f, 0.02f, 0.02f, 0.55f), MouseFilter = Control.MouseFilterEnum.Ignore, Visible = false };
            _death.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            var deathBox = Styles.Column(6);
            deathBox.MouseFilter = Control.MouseFilterEnum.Ignore;
            deathBox.SetAnchorsPreset(Control.LayoutPreset.Center);
            deathBox.GrowHorizontal = Control.GrowDirection.Both;
            deathBox.GrowVertical = Control.GrowDirection.Both;
            var deathTitle = Styles.Display_("YOU DIED", 48, Styles.Cream);
            deathTitle.HorizontalAlignment = HorizontalAlignment.Center;
            _deathLine = Styles.Display_("", 20, Styles.Amber);
            _deathLine.HorizontalAlignment = HorizontalAlignment.Center;
            deathBox.AddChild(deathTitle);
            deathBox.AddChild(_deathLine);
            _death.AddChild(deathBox);
            root.AddChild(_death);

            // ---- F3 debug overlay --------------------------------------------
            _debugPanel = Styles.Panel(Styles.SkewNone);
            _debugPanel.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(_debugPanel, Control.LayoutPreset.TopLeft, 16, 16);
            _debugPanel.Visible = false;
            _debug = Styles.Display_("", 12, Styles.Cream);
            Styles.Body(_debugPanel).AddChild(_debug);
            root.AddChild(_debugPanel);
        }

        /// <summary>The last few event lines; extra slots go blank.</summary>
        public void SetLog(IReadOnlyList<string> lines)
        {
            for (int i = 0; i < _log.Length; i++)
                _log[i].Text = i < lines.Count ? lines[i] : "";
        }

        /// <summary>F3 diagnostics; null hides the panel.</summary>
        public void SetDebug(string text)
        {
            _debugPanel.Visible = !string.IsNullOrEmpty(text);
            _debug.Text = text ?? "";
        }

        private Control _channel;

        /// <summary>
        /// Phase 12: the gather channel. frac in [0,1] fills the bar with the
        /// verb over it; a negative frac hides it.
        /// </summary>
        public void SetChannel(float frac, string label)
        {
            if (_channel == null) return;
            _channel.Visible = frac >= 0f;
            if (frac < 0f) return;
            foreach (Node n in _channel.GetChildren())
            {
                if (n is ColorRect fill) Styles.SetFill(fill, Mathf.Clamp(frac, 0f, 1f));
                if (n is Label l) l.Text = label;
            }
        }

        /// <summary>
        /// Screen-projected health bars above the wounded, pooled by entity id.
        /// </summary>
        public void UpdateHealthBars(Camera3D cam, EntityViews views, bool visible)
        {
            _staleBars.Clear();
            foreach (var id in _healthBars.Keys) _staleBars.Add(id);

            if (cam != null && views != null && visible)
            {
                foreach (EntityView v in views.All)
                {
                    if (!v.ShowHealthBar || v.Root == null) continue;
                    Vector3 world = v.Root.GlobalPosition;
                    // A quarter metre over the head: 2.05 m on a standing person.
                    float head = v.Type == EntityType.Npc ? views.Defs.Npc(v.Label).Height : 1.8f;
                    Vector3 above = world + world.Normalized() * (head + 0.25f);
                    if (cam.IsPositionBehind(above)) continue;
                    Vector2 screen = cam.UnprojectPosition(above);
                    float depth = cam.GlobalPosition.DistanceTo(above);
                    if (depth > HealthBarRange) continue;
                    if (Sfx.Occluded(cam.GlobalPosition, above, Colliders, Terrain)) continue;

                    // Sized by eye on a 1280x720 shot: 900/26/90 and 5 px tall read as a
                    // hairline at 9 m and vanished at 13 m.
                    float width = Mathf.Clamp(1400f / depth, 40f, 120f);
                    const float height = 8f;

                    if (!_healthBars.TryGetValue(v.Id, out var bar))
                    {
                        var box = new Panel { MouseFilter = Control.MouseFilterEnum.Ignore };
                        // A hairline border: a black box on the space sky was invisible, so a
                        // low bar read as a floating sliver of fill.
                        var style = new StyleBoxFlat { BgColor = new Color(0f, 0f, 0f, 0.65f), BorderColor = new Color(1f, 1f, 1f, 0.35f) };
                        style.SetBorderWidthAll(1);
                        box.AddThemeStyleboxOverride("panel", style);
                        var fill = new ColorRect { Position = new Vector2(1, 1), MouseFilter = Control.MouseFilterEnum.Ignore };
                        box.AddChild(fill);
                        _healthBarLayer.AddChild(box);
                        bar = (box, fill);
                        _healthBars[v.Id] = bar;
                    }
                    _staleBars.Remove(v.Id);

                    bar.box.Position = new Vector2(screen.X - width * 0.5f, screen.Y - 1);
                    bar.box.Size = new Vector2(width + 2, height + 2);
                    float frac = v.HealthFraction;
                    bar.fill.Size = new Vector2(width * frac, height);
                    bar.fill.Color = new Color(0.85f, 0.15f, 0.12f).Lerp(new Color(0.30f, 0.85f, 0.30f), frac);
                }
            }

            foreach (uint id in _staleBars)
            {
                _healthBars[id].box.QueueFree();
                _healthBars.Remove(id);
            }
        }

        private readonly Dictionary<uint, Label> _siteLabels = new();
        private readonly List<uint> _staleSites = new();

        /// <summary>Where a site's label floats: over the gantry (≤ 2.5 m, art contract).</summary>
        public const float SiteLabelHeight = 3.0f;

        /// <summary>
        /// Phase 24: `DOCK 43 %` over each building site, on the health bars'
        /// layer and by their rules (pooled by id, 45 m, hidden behind walls
        /// and hills). No overhead nametags exist (Phase 23); this is the
        /// ghost's. Gone the frame the site is (despawned or became the dock).
        /// </summary>
        public void UpdateSiteLabels(Camera3D cam, EntityViews views, bool visible)
        {
            _staleSites.Clear();
            foreach (var id in _siteLabels.Keys) _staleSites.Add(id);

            if (cam != null && views != null && visible)
            {
                foreach (EntityView v in views.All)
                {
                    if (v.Type != EntityType.Structure || v.Root == null || !v.Root.Visible || !DeliverRules.IsSite(v.Def)) continue;
                    Vector3 world = v.Root.GlobalPosition;
                    Vector3 above = world + world.Normalized() * SiteLabelHeight;
                    if (cam.IsPositionBehind(above)) continue;
                    float depth = cam.GlobalPosition.DistanceTo(above);
                    if (depth > HealthBarRange) continue;
                    if (Sfx.Occluded(cam.GlobalPosition, above, Colliders, Terrain)) continue;
                    Vector2 screen = cam.UnprojectPosition(above);

                    if (!_siteLabels.TryGetValue(v.Id, out var label))
                    {
                        label = Styles.Display_("", 16, Styles.Amber);
                        label.MouseFilter = Control.MouseFilterEnum.Ignore;
                        label.HorizontalAlignment = HorizontalAlignment.Center;
                        label.AddThemeColorOverride("font_outline_color", Styles.Ink);
                        label.AddThemeConstantOverride("outline_size", 6);
                        _healthBarLayer.AddChild(label);
                        _siteLabels[v.Id] = label;
                    }
                    _staleSites.Remove(v.Id);
                    string text = DeliverRules.Label(views.Defs, v.Def, v.SitePct);
                    if (label.Text != text) label.Text = text;
                    Vector2 size = label.GetCombinedMinimumSize();
                    label.Size = size;
                    label.Position = new Vector2(screen.X - size.X * 0.5f, screen.Y - size.Y);
                }
            }

            foreach (uint id in _staleSites)
            {
                _siteLabels[id].QueueFree();
                _siteLabels.Remove(id);
            }
        }

        /// <summary>The site labels drawn now, id → text (the rig reports them).</summary>
        public IEnumerable<(uint id, string text)> SiteLabels()
        {
            foreach (var kv in _siteLabels) yield return (kv.Key, kv.Value.Text);
        }

        /// <summary>The death screen; negative hides it, otherwise seconds to respawn.</summary>
        /// <summary>
        /// Phase 28: the crosshair's ticks `gapPx` (UI pixels) from the centre,
        /// eased so a shot's bloom opens them over a few frames rather than
        /// in one; `alpha` fades them (0 while aimed down the sights).
        /// </summary>
        public void SetCrosshair(float gapPx, float alpha, float dt)
        {
            float g = _crossGap < 0f ? gapPx : Mathf.Lerp(_crossGap, gapPx, 1f - Mathf.Exp(-25f * dt));
            if (Mathf.Abs(g - _crossGap) > 0.01f) PlaceCrosshair(g);
            foreach (var bar in _cross)
            {
                bar.Modulate = new Color(1, 1, 1, alpha);
                bar.Visible = alpha > 0.01f;
            }
        }

        private void PlaceCrosshair(float gap)
        {
            _crossGap = gap;
            for (int i = 0; i < 4; i++)
            {
                bool vertical = i % 2 == 0;            // 0 up, 1 right, 2 down, 3 left
                float sign = i < 2 ? -1f : 1f;         // up/left are negative screen offsets
                float near = gap, far = gap + CrossTick;
                var bar = _cross[i];
                if (vertical)
                {
                    bar.OffsetLeft = -CrossThick / 2; bar.OffsetRight = CrossThick / 2;
                    bar.OffsetTop = sign < 0 ? -far : near; bar.OffsetBottom = sign < 0 ? -near : far;
                }
                else
                {
                    float s = i == 1 ? 1f : -1f;       // right is +x
                    bar.OffsetTop = -CrossThick / 2; bar.OffsetBottom = CrossThick / 2;
                    bar.OffsetLeft = s < 0 ? -far : near; bar.OffsetRight = s < 0 ? -near : far;
                }
            }
        }

        /// <summary>Screen height in UI pixels, for the cone-to-pixels rule.</summary>
        public float RootHeight => _root.Size.Y;

        public void SetDeath(double respawnIn)
        {
            _death.Visible = respawnIn >= 0;
            if (respawnIn >= 0) _deathLine.Text = respawnIn > 0.05 ? $"RESPAWNING IN {System.Math.Ceiling(respawnIn):0}" : "RESPAWNING…";
        }

        public void SetVitals(int health, int maxHealth)
        {
            float f = maxHealth > 0 ? Mathf.Clamp((float)health / maxHealth, 0f, 1f) : 0f;
            Styles.SetFill(_healthFill, f);
            _healthNum.Text = health.ToString();
            // No shield stat exists yet; the bar reads full as a placeholder
            // and becomes real when a shield item does.
            Styles.SetFill(_shieldFill, 1f);
        }

        public void SetAmmo(int mag, int reserve, bool armed)
        {
            _ammoMag.Text = armed ? mag.ToString() : "--";
            _ammoReserve.Text = armed ? $"/ {reserve}" : "";
        }

        /// <summary>Mission/party banner under the compass; null hides it.</summary>
        public void SetBanner(string text, bool priority)
        {
            _banner.Visible = !string.IsNullOrEmpty(text);
            _banner.Text = text ?? "";
            _banner.AddThemeColorOverride("font_color", priority ? Styles.Amber : Styles.Good);
        }

        /// <summary>Flight readout; null hides it (on foot).</summary>
        public void SetFlight(string line)
        {
            _flight.Visible = !string.IsNullOrEmpty(line);
            _flight.Text = line ?? "";
        }

        public void SetVersion(string text)
        {
            if (_version.Text != text) _version.Text = text;
        }

        /// <summary>Phase 30: carried kg / capacity; over capacity reads OVERLOADED, past 1.5 × PINNED, in red.</summary>
        public void SetCarry(double kg, double cap, int load)
        {
            string text = load switch
            {
                1 => $"OVERLOADED  {kg:0.#} / {cap:0.#} KG  ·  NO SPRINT  ·  load a rover's hold or a chest",
                2 => $"PINNED  {kg:0.#} / {cap:0.#} KG  ·  CANNOT MOVE  ·  drop or bank something",
                _ => $"{kg:0.#} / {cap:0.#} KG",
            };
            if (_carry.Text != text) _carry.Text = text;
            _carry.AddThemeColorOverride("font_color", load == 0 ? Styles.Dust : Styles.Danger);
        }

        public void SetCredits(long credits) =>
            _credits.Text = credits < 0 ? "— CR" : $"{credits} CR"; // −1 = not fetched yet

        // Separate heading and destination lanes. Pool labels across frames.
        public void SetMarkers(List<(string name, double bearingRad)> markers,
            (double north, double east, double south, double west) cardinal)
        {
            const double half = System.Math.PI / 2;
            int used = 0;
            float X(double angle) => CompassWidth * 0.5f + (CompassWidth / 2 - 14) *
                (float)System.Math.Clamp(angle / half, -1, 1);

            Label Next(string text, int size, Color color)
            {
                if (used == _markers.Count)
                {
                    var label = Styles.Display_("", size, color);
                    _compass.AddChild(label);
                    _markers.Add(label);
                }
                var l = _markers[used];
                l.Text = text;
                l.AddThemeFontSizeOverride("font_size", size);
                l.AddThemeColorOverride("font_color", color);
                l.ResetSize();
                l.Visible = true;
                return l;
            }

            void Tick(string name, double angle)
            {
                if (!(System.Math.Abs(angle) <= half)) return;
                var l = Next(name, 14, Styles.Amber);
                l.Position = new Vector2(X(angle) - l.Size.X / 2, 3);
                used++;
            }
            Tick("N", cardinal.north);
            Tick("E", cardinal.east);
            Tick("S", cardinal.south);
            Tick("W", cardinal.west);

            // Keep the nearest-to-centre name at a collision. Turning reveals
            // the next label. Never place half a name beyond a clipped edge.
            int first = used;
            markers.Sort((a, b) => System.Math.Abs(a.bearingRad).CompareTo(System.Math.Abs(b.bearingRad)));
            foreach (var (name, angle) in markers)
            {
                if (!double.IsFinite(angle)) continue;
                var l = Next(name, 13, System.Math.Abs(angle) > half ? Styles.Dust : Styles.Cream);
                if (l.Size.X > CompassWidth - 12) continue;
                float left = Mathf.Clamp(X(angle) - l.Size.X / 2, 6, CompassWidth - 6 - l.Size.X);
                bool overlaps = false;
                for (int i = first; i < used; i++)
                {
                    var prior = _markers[i];
                    if (left < prior.Position.X + prior.Size.X + 6 && left + l.Size.X + 6 > prior.Position.X)
                    {
                        overlaps = true;
                        break;
                    }
                }
                if (overlaps) continue;
                l.Position = new Vector2(left, 17);
                used++;
            }
            for (int i = used; i < _markers.Count; i++) _markers[i].Visible = false;
        }
    }
}
