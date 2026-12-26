using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public sealed class HudView
    {
        private readonly Control _root;
        private readonly FrontierHud _field = new();
        private readonly Label _version;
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

            root.AddChild(_field);
            _field.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            _version = Styles.Display_("", 12, Styles.Dust);
            Styles.Pin(_version, Control.LayoutPreset.TopRight, 14, 10);
            _version.HorizontalAlignment = HorizontalAlignment.Right;
            root.AddChild(_version);

            // ---- Phase 12 channel bar, under the crosshair -------------------
            _channel = WorkBar.Create(root);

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
        internal bool ReviewMiningBar { get; set; }
        private bool _lowered;
        public void SetChannel(float frac, string label)
        {
            bool lower = frac >= 0 && label == "drilling" && ReviewMiningBar;
            if (_lowered != lower)
            {
                _lowered = lower;
                float y = lower ? .715f : .5f;
                _channel.AnchorTop = _channel.AnchorBottom = y;
                _channel.OffsetTop = lower ? -12 : 30;
                _channel.OffsetBottom = lower ? 12 : 54;
            }
            WorkBar.Set(_channel, frac, label);
        }

        /// <summary>
        /// Screen-projected health bars above the wounded, pooled by entity id.
        /// </summary>
        public void UpdateHealthBars(Camera3D cam, EntityViews views, bool visible)
        {
            _field.Sides.Clear();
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
                    Vector3 above = world + Frame.Up(world) * (head + 0.25f);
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
                    Stance? side = Side?.Invoke(v);
                    bar.fill.Color = side is { } s ? FactionMark.Tint(s) : FactionMark.Palette!=0 ? Styles.Cream :
                        new Color(0.85f, 0.15f, 0.12f).Lerp(new Color(0.30f, 0.85f, 0.30f), frac);
                    if (side is { } mark) _field.Sides.Add((bar.box.Position + new Vector2(-9, height * .5f + 1), mark));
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
        /// Construction progress and active hunt targets share the health bars'
        /// distance and occlusion limits. Remove stale labels on the same frame.
        /// </summary>
        public void UpdateWorldLabels(Camera3D cam, EntityViews views, bool visible, bool hunting, bool services, uint target, string note = "", uint self = 0, IEnumerable<(string Port, Vector3 Foot, bool Focused)> kiosks = null)
        {
            _field.Services.Clear();
            _staleSites.Clear();
            foreach (var id in _siteLabels.Keys) _staleSites.Add(id);

            if (cam != null && views != null && visible)
            {
                if (services && kiosks != null)
                    foreach (var (port, foot, focused) in kiosks)
                    {
                        float distance = cam.GlobalPosition.DistanceTo(foot);
                        Vector3 anchor = foot + Frame.Up(foot) * 2.9f;
                        if (distance > 18 || cam.IsPositionBehind(anchor)) continue;
                        Vector2 point = cam.UnprojectPosition(anchor);
                        if (focused || _root.GetRect().HasPoint(point))
                            _field.Services.Add(new(point, new(FrontierHud.Glyph.Ship, port, 2.9f, 18, true, "Vehicles"), distance, focused, focused ? note ?? "" : ""));
                    }
                foreach (EntityView v in views.All)
                {
                    if (v.Root == null || !v.Root.Visible && v.CorpseSource == 0) continue;
                    if (services && v.Id != self)
                    {
                        bool focused = v.Id == target;
                        var pos = v.Root.GlobalPosition;
                        float distance = cam.GlobalPosition.DistanceTo(pos);
                        if (FrontierHud.IconFor(views.Defs, v, focused) is { } icon && (focused || distance < icon.Range))
                        {
                            float top = icon.Top;
                            var up = Frame.Up(pos);
                            var anchor = pos + up * top;
                            // Occluded raises its endpoint by one metre. Test the body below the icon.
                            if (!cam.IsPositionBehind(anchor) && (focused && distance < 3.5f || !Sfx.Occluded(cam.GlobalPosition, pos + up*(top-1.35f), Colliders, Terrain)))
                            {
                                var point = cam.UnprojectPosition(anchor);
                                if (focused || _root.GetRect().HasPoint(point))
                                    _field.Services.Add(new(point, icon, distance, focused, focused ? note ?? "" : ""));
                            }
                        }
                    }
                    bool pest = hunting && Haven.PestTarget(v);
                    if (!pest && (v.Type != EntityType.Structure || !DeliverRules.IsSite(v.Def))) continue;
                    Vector3 world = v.Root.GlobalPosition;
                    float height = pest ? views.Defs.Npc(v.Label).Height + .25f : SiteLabelHeight;
                    Vector3 above = world + Frame.Up(world) * height;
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
                    string text = pest ? "BLOB ▼" : DeliverRules.Label(views.Defs, v.Def, v.SitePct);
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

        public float RootHeight => _root.Size.Y;
        public void SetCrosshair(float gap,float alpha,float dt) => _field.Aim(gap,alpha,dt);

        public void SetDeath(double respawnIn)
        {
            _death.Visible = respawnIn >= 0;
            if (respawnIn >= 0) _deathLine.Text = respawnIn > 0.05 ? $"RESPAWNING IN {System.Math.Ceiling(respawnIn):0}" : "RESPAWNING…";
        }

        internal void SetWar(FrontierHud.WarView war) => _field.War = war;
        /// <summary>The icons over what one can use, after UpdateWorldLabels has laid them out.</summary>
        internal List<FrontierHud.Service> Services => _field.Services;
        /// <summary>Whether a body is a friend, an enemy or neither; null for one that takes no side.</summary>
        internal System.Func<EntityView, Stance?> Side;
        internal void SetLayout(Settings settings) => _field.LayoutOptions=settings;
        public void SetPanelOpen(bool open) => _field.PanelOpen = open;
        public void SetVitals(int health, int maxHealth) => _field.Health=(health,maxHealth);
        public void SetAmmo(int mag,int reserve,bool armed,string item,int capacity) =>
            _field.Ammo=(mag,reserve,armed,item,capacity);
        internal void SetGoal(FrontierHud.SurfaceGoal goal) => _field.SurfaceTask = goal;
        public void SetBanner(string text,bool priority) => _field.Notice=(text,priority);
        public void SetFlight(string line) => _field.Flight=line;
        public void SetInstruments(bool on,bool driver,bool pilot,bool enginesOff)
        {
            _field.Instruments=on;
            _field.Driver=driver;
            _field.Pilot=pilot;
            _field.EnginesOff=enginesOff;
        }
        public void SetVersion(string text)
        {
            if (_version.Text != text) _version.Text=text;
            _field.QueueRedraw();
        }
        public void SetCarry(double kg,double cap,int load) => _field.Carry=(kg,cap,load);
        public void SetCredits(long credits) => _field.Credits=credits;
        public void SetMarkers(List<(string name,double bearingRad)> markers,
            (double north,double east,double south,double west) cardinal) =>
            _field.Navigate(markers,cardinal.north);
    }
}
