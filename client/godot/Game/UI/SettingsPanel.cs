// Settings (docs/GDD.md "Display and settings"): display mode, UI scale,
// look sensitivity and volumes, kept in user://sa.cfg [settings] and applied at
// boot. The UI is laid out for 1920×1080 and the window scales it
// (project.godot stretch canvas_items/expand); UI scale multiplies on top.
using System;
using Godot;

namespace SpaceAdventure.Game.UI
{
    public sealed class Settings
    {
        internal static string ConfigPath { get; set; } = "user://sa.cfg";

        /// <summary>0 windowed, 1 windowed fullscreen (borderless), 2 exclusive fullscreen.</summary>
        public int DisplayMode = 1;
        public float UiScale = 1.0f;
        public float TextScale = 1f, EdgeInset, HudLift;
        public bool Compact, ObjectiveLeft;
        internal CombatOptions Combat = new();

        public void ResetInterface()
        {
            TextScale = UiScale = 1;
            EdgeInset = HudLift = 0;
            Compact = ObjectiveLeft = false;
        }
        public float MouseSensitivity = 1.0f;

        /// <summary>The volume sliders, 0-1: everything, then each bus under it (Sfx.BuildBuses).</summary>
        public float Master = 1f, Effects = 1f, Ambience = 1f, Interface = 1f;

        public static readonly string[] ModeNames = { "Windowed", "Borderless fullscreen", "Exclusive fullscreen" };

        public void Load()
        {
            try
            {
                var cf = new ConfigFile();
                if (cf.Load(ConfigPath) != Error.Ok || !cf.HasSection("settings")) return;
                DisplayMode = Math.Clamp(cf.GetValue("settings", "display_mode", 1).AsInt32(), 0, 2);
                float Read(string key,float fallback,float min,float max)
                {
                    float value = (float)cf.GetValue("settings", key, fallback).AsDouble();
                    return float.IsFinite(value) ? Mathf.Clamp(value,min,max) : fallback;
                }
                UiScale = Read("ui_scale",1,.75f,1.5f);
                TextScale = Read("text_scale",1,.9f,1.25f);
                EdgeInset = Read("hud_inset",0,0,1);
                HudLift = Read("hud_lift",0,0,1);
                Compact = cf.GetValue("settings","hud_compact",false).AsBool();
                ObjectiveLeft = cf.GetValue("settings","hud_left",false).AsBool();
                Combat.Load(cf);
                float Volume(string key) => Mathf.Clamp((float)cf.GetValue("settings", key, 1.0).AsDouble(), 0f, 1f);
                Master = Volume("volume_master");
                Effects = Volume("volume_effects");
                Ambience = Volume("volume_ambience");
                Interface = Volume("volume_interface");
                MouseSensitivity = Mathf.Clamp((float)cf.GetValue("settings", "mouse_sensitivity", 1.0).AsDouble(), 0.25f, 3f);
            }
            catch (Exception) { }
        }

        public void Save()
        {
            var cf = new ConfigFile();
            cf.Load(ConfigPath); // keep [panels] and [hotbar]
            cf.SetValue("settings", "display_mode", DisplayMode);
            cf.SetValue("settings", "ui_scale", (double)UiScale);
            cf.SetValue("settings", "text_scale", TextScale);
            cf.SetValue("settings", "hud_inset", EdgeInset);
            cf.SetValue("settings", "hud_lift", HudLift);
            cf.SetValue("settings", "hud_compact", Compact);
            cf.SetValue("settings", "hud_left", ObjectiveLeft);
            Combat.Save(cf);
            cf.SetValue("settings", "mouse_sensitivity", (double)MouseSensitivity);
            cf.SetValue("settings", "volume_master", (double)Master);
            cf.SetValue("settings", "volume_effects", (double)Effects);
            cf.SetValue("settings", "volume_ambience", (double)Ambience);
            cf.SetValue("settings", "volume_interface", (double)Interface);
            cf.Save(ConfigPath);
        }

        /// <summary>Change display mode only in a player session. The rig controls its own window.</summary>
        public void Apply(Window window)
        {
            window.Mode = DisplayMode switch
            {
                0 => Window.ModeEnum.Windowed,
                2 => Window.ModeEnum.ExclusiveFullscreen,
                _ => Window.ModeEnum.Fullscreen, // borderless at the desktop size
            };
        }

        public void ApplyVolume()
        {
            Sfx.SetVolume("Master", Master);
            Sfx.SetVolume(Sfx.Effects, Effects);
            Sfx.SetVolume(Sfx.Ambience, Ambience);
            Sfx.SetVolume(Sfx.Interface, Interface);
        }
    }

    /// <summary>The Esc menu's SETTINGS page.</summary>
    public sealed class SettingsView : MenuPage
    {
        private readonly Settings _settings;
        private readonly Action _apply;

        public SettingsView(Control root, Settings settings, Action apply)
            : base(root, "Settings", 1080, "G A M E    /    OPTIONS")
        {
            _settings = settings;
            _apply = apply;
        }

        private enum SectionId { Interface, Combat, General }
        private SectionId page;
        protected override void Fill(VBoxContainer body)
        {
            var tabs=Styles.Row(8);
            body.AddChild(tabs);
            void Tab(string title,SectionId id) => tabs.AddChild(FrontierPanel.Button(title,page==id,
                ()=>{ SaveChanges(); page=id; Rebuild(); }));
            Tab("Accessibility & HUD",SectionId.Interface);
            Tab("Combat & motion",SectionId.Combat);
            Tab("Display, mouse & audio",SectionId.General);
            var cards = Styles.Row(14);
            body.AddChild(cards);
            string Percent(float v) => $"{v * 100:0}%";
            if (page==SectionId.Combat) CombatPage(cards,body);
            else if (page==SectionId.Interface)
            {
                var reading=Section(cards,"Readability");
                Slider(reading,"Interface scale",_settings.UiScale,.75f,1.5f,v=>_settings.UiScale=v,Percent);
                Slider(reading,"Text size",_settings.TextScale,.9f,1.25f,v=>_settings.TextScale=v,Percent);
                GameUI.Text(reading,"Larger panels fit to your screen. Increase text size separately for easier reading.",GameUI.Soft,18,true);
                reading.AddChild(Styles.Gap(6));
                var sample=GameUI.Card(reading,14,GameUI.Ice);
                GameUI.Text(sample,"TEXT PREVIEW",GameUI.Ice,16);
                GameUI.Text(sample,"Salvage Run",GameUI.Paper,26);
                GameUI.Text(sample,"Collect 4 more Scrap at the Salvage Yard.",GameUI.Paper,18,true);
                GameUI.Text(sample,"Reward   150 CR",GameUI.Gold,17);

                var hud=Section(cards,"HUD layout");
                void Choice(string a,string b,bool first,Action<bool> set)
                {
                    var row=Styles.Row(6);
                    hud.AddChild(row);
                    void Pick(bool on) { set(on); Changed(); }
                    row.AddChild(Styles.Grow(FrontierPanel.Button(a,first,()=>Pick(true))));
                    row.AddChild(Styles.Grow(FrontierPanel.Button(b,!first,()=>Pick(false))));
                }
                Choice("Compact","Expanded",_settings.Compact,v=>_settings.Compact=v);
                GameUI.Text(hud,_settings.Compact ? "Keep vitals, ammo and the next step. Hide extra hints and routine stats." :
                    "Show credits, carried weight, key hints and extra objective guidance.",GameUI.Soft,18,true);
                GameUI.Text(hud,"Objective position",GameUI.Paper,18);
                Choice("Left","Right",_settings.ObjectiveLeft,v=>_settings.ObjectiveLeft=v);
                Slider(hud,"Move side panels inward",_settings.EdgeInset,0,1,v=>_settings.EdgeInset=v,Percent);
                Slider(hud,"Raise bottom HUD & quick slots",_settings.HudLift,0,1,v=>_settings.HudLift=v,Percent);
                body.AddChild(FrontierPanel.Button("Reset interface & HUD",false,()=>{ _settings.ResetInterface(); Changed(); }));
            }
            else
            {
                General(cards,Percent);
            }
            body.AddChild(FrontierPanel.Label("Changes apply immediately and save automatically.",16,Styles.Dust));
        }

        private void CombatPage(HBoxContainer cards,VBoxContainer body)
        {
            var options=_settings.Combat;
            var sight=Section(cards,"Crosshair");
            var alerts=Section(cards,"Combat notifications");
            var sample=new SightSample { Options=options, CustomMinimumSize=new(0,88) };
            sight.AddChild(sample);
            void Select(string label,string[] names,int index,Action<int> pick)
            {
                var row=Styles.Row(8);
                sight.AddChild(row);
                row.AddChild(Styles.Grow(FrontierPanel.Label(label,18,Styles.Cream)));
                var list=new OptionButton { CustomMinimumSize=new(224,44), TooltipText=label, Theme=GameUI.Theme() };
                GameUI.FontSize(list,18);
                foreach (string name in names) list.AddItem(name);
                list.Selected=index;
                list.ItemSelected+=i=>{ pick((int)i); Changed(); };
                row.AddChild(list);
            }
            Select("Style",CombatOptions.Shapes,options.Shape,v=>options.Shape=v);
            Select("Color",CombatOptions.Colors,options.ColorIndex,v=>options.ColorIndex=v);
            Slider(sight,"Crosshair size",options.Size,.75f,1.5f,v=>{ options.Size=v; sample.QueueRedraw(); },v=>$"{v*100:0}%");
            GameUI.Text(sight,"Shot spread and aiming accuracy stay the same.",GameUI.Soft,17,true);
            sight.AddChild(FrontierPanel.Heading("Colorblind support"));
            Select("Team colors",CombatOptions.Palettes,options.Palette,v=>options.Palette=v);
            var legend=Styles.Row(8);
            sight.AddChild(legend);
            void Key(Stance side,string label)
            {
                legend.AddChild(new StanceSample { Side=side, CustomMinimumSize=new(26,30) });
                legend.AddChild(Styles.Grow(FrontierPanel.Label(label,17,FactionMark.Tint(side))));
            }
            Key(Stance.Friend,"Ally"); Key(Stance.Enemy,"Enemy"); Key(Stance.Neutral,"Neutral");
            GameUI.Text(sight,options.Palette==0 ? "Match these shapes on the map, compass and health bars." :
                "Shapes match the map, compass and health bars. A diamond confirms a kill.",GameUI.Soft,17,true);

            void Toggle(string label,bool enabled,Action<bool> set)
            {
                var row=Styles.Row(8);
                alerts.AddChild(row);
                var caption=GameUI.Text(row,label,GameUI.Paper,18,true);
                Styles.Grow(caption);
                var button=FrontierPanel.Button(enabled ? "On" : "Off",enabled,()=>{ set(!enabled); Changed(); });
                button.TooltipText=label;
                button.CustomMinimumSize=new(94,42);
                row.AddChild(button);
            }
            Toggle("Hit markers",options.Markers,v=>options.Markers=v);
            Toggle("Armor result text",options.Armor,v=>options.Armor=v);
            Toggle("Damage numbers",options.Numbers,v=>options.Numbers=v);
            Toggle("Incoming damage direction",options.Incoming,v=>options.Incoming=v);
            Toggle("Headshot sound",options.Chime,v=>options.Chime=v);
            Toggle("War updates",options.News,v=>options.News=v);
            alerts.AddChild(Styles.Gap(6));
            alerts.AddChild(FrontierPanel.Heading("Motion"));
            Toggle("Reduced motion",options.ReducedMotion,v=>options.ReducedMotion=v);
            GameUI.Text(alerts,"Reduces weapon bob while walking and keeps damage numbers still. Aim and recoil stay unchanged.",GameUI.Soft,17,true);
            body.AddChild(FrontierPanel.Button("Reset combat & motion",false,()=>{ _settings.Combat=new(); Changed(); }));
        }

        private void General(HBoxContainer cards,Func<float,string> Percent)
        {
            var display = Section(cards,"Display");
            var audio = Section(cards,"Audio");
            var modes = Settings.ModeNames;
            for (int i = 0; i < modes.Length; i++)
            {
                int mode = i;
                var button = FrontierPanel.Button(modes[i], _settings.DisplayMode == i, () =>
                {
                    _settings.DisplayMode = mode;
                    Changed();
                });
                button.CustomMinimumSize = new(0,44);
                display.AddChild(button);
            }
            display.AddChild(Styles.Gap(6));
            display.AddChild(FrontierPanel.Heading("Mouse"));
            Slider(display,"Look sensitivity",_settings.MouseSensitivity,.25f,3f,v => _settings.MouseSensitivity = v,v => $"{v:0.00}×");

            Slider(audio,"Master volume",_settings.Master,0,1,v => _settings.Master = v,Percent);
            audio.AddChild(Styles.Gap(10));
            audio.AddChild(FrontierPanel.Heading("Channels"));
            Slider(audio,"Sound effects",_settings.Effects,0,1,v => _settings.Effects = v,Percent);
            Slider(audio,"Ambience",_settings.Ambience,0,1,v => _settings.Ambience = v,Percent);
            Slider(audio,"Interface sounds",_settings.Interface,0,1,v => _settings.Interface = v,Percent);
        }

        private void Slider(VBoxContainer body, string name, float value, float min, float max, Action<float> set, Func<float,string> show)
        {
            var row = Styles.Row(10);
            row.AddChild(Styles.Grow(FrontierPanel.Label(name,18,Styles.Cream)));
            var val = FrontierPanel.Label(show(value),18,new Color(FrontierPanel.Cyan));
            row.AddChild(val);
            body.AddChild(row);
            var slider = new HSlider { MinValue = min, MaxValue = max, Step = .05, Value = value,
                CustomMinimumSize = new(0,30), Scrollable = false };
            StyleBoxFlat Rail(string color)
            {
                var rail = FrontierPanel.Surface(color,color,0);
                rail.ContentMarginTop = rail.ContentMarginBottom = 4;
                return rail;
            }
            slider.AddThemeStyleboxOverride("slider", Rail("304e61"));
            slider.AddThemeStyleboxOverride("grabber_area", Rail(FrontierPanel.Cyan));
            slider.AddThemeStyleboxOverride("grabber_area_highlight", Rail(FrontierPanel.Gold));
            slider.ValueChanged += v =>
            {
                set((float)v);
                val.Text = show((float)v);
                dirty = true;
                _apply();
            };
            slider.DragEnded += _ => SaveChanges();
            slider.FocusExited += SaveChanges;
            body.AddChild(slider);
        }

        private bool dirty;
        private void SaveChanges()
        {
            if (!dirty) return;
            _settings.Save();
            dirty = false;
        }

        public override void Show(bool on)
        {
            if (!on) SaveChanges();
            base.Show(on);
        }

        private void Changed() { dirty=false; _settings.Save(); _apply(); Rebuild(); }
    }
}
