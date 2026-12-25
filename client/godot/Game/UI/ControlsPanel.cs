// Key binds: one table of game actions and the PHYSICAL key each reads
// (InputState is physical throughout, so WASD is WASD on any layout), kept
// in user://sa.cfg [keys]. The Esc menu's CONTROLS page lists them and
// rebinds on a click + a key press. Enter (chat), Esc (menu), F3 (debug)
// and the mouse buttons (fire / aim) are fixed and not in the table.
using System;
using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game.UI
{
    public static class Binds
    {
        private static string ConfigPath => Settings.ConfigPath;

        /// <summary>Every rebindable action, in the order the page lists them. The last ten are the hotbar slots.</summary>
        public static readonly (string Id, string Label, Key Default)[] Table =
        {
            ("forward", "move forward", Key.W),
            ("back", "move back", Key.S),
            ("left", "strafe left", Key.A),
            ("right", "strafe right", Key.D),
            ("sprint", "sprint", Key.Shift),
            ("jump", "jump", Key.Space),
            ("interact", "interact / hold", Key.F),
            ("lock", "lock your vehicle / hold: by itself", Key.L), // #338
            ("reload", "reload / cruise drive (pilot)", Key.R),
            ("swap", "swap gun / melee", Key.Tab),
            ("map", "map", Key.M),
            ("bags", "backpack / character", Key.B),
            ("journal", "journal", Key.J),
            ("party", "party", Key.P),
            ("skills", "skills", Key.K),
            ("execute", "execute / give up (hold)", Key.G), // Phase 31
            ("gunsmith", "gunsmith", Key.N), // Phase 32
            ("hotbar1", "hotbar 1", Key.Key1),
            ("hotbar2", "hotbar 2", Key.Key2),
            ("hotbar3", "hotbar 3", Key.Key3),
            ("hotbar4", "hotbar 4", Key.Key4),
            ("hotbar5", "hotbar 5", Key.Key5),
            ("hotbar6", "hotbar 6", Key.Q),
            ("hotbar7", "hotbar 7", Key.E),
            ("hotbar8", "hotbar 8", Key.T),
            ("hotbar9", "hotbar 9", Key.Z),
            ("hotbar10", "hotbar 10", Key.X),
        };

        private static readonly Dictionary<string, Key> Keys = Defaults();

        /// <summary>The ten hotbar keys in slot order (Hotbar.SlotFor indexes this).</summary>
        public static Key[] Hotbar { get; private set; } = HotbarKeys();

        private static Dictionary<string, Key> Defaults()
        {
            var d = new Dictionary<string, Key>();
            foreach (var (id, _, def) in Table) d[id] = def;
            return d;
        }

        private static Key[] HotbarKeys()
        {
            var ks = new Key[Game.UI.Hotbar.Row];
            for (int i = 0; i < ks.Length; i++) ks[i] = Keys[$"hotbar{i + 1}"];
            return ks;
        }

        public static Key Of(string id) => Keys[id];

        /// <summary>Binds <paramref name="id"/> to <paramref name="k"/>; whatever else held <paramref name="k"/> takes the vacated key (a swap, never two actions on one key).</summary>
        public static void Set(string id, Key k)
        {
            Key old = Keys[id];
            foreach (var (other, _, _) in Table)
                if (other != id && Keys[other] == k) Keys[other] = old;
            Keys[id] = k;
            Hotbar = HotbarKeys();
        }

        public static void Reset()
        {
            foreach (var (id, _, def) in Table) Keys[id] = def;
            Hotbar = HotbarKeys();
        }

        /// <summary>What the key prints on this keyboard ("W", "Shift", "Space"); the physical key as a fallback.</summary>
        public static string Name(Key k)
        {
            Key shown = Key.None;
            // The headless display server has no keyboard: the call logs an
            // ERROR line (it does not throw), and godot-cli fails a run on one.
            if (DisplayServer.GetName() != "headless")
                try { shown = DisplayServer.KeyboardGetKeycodeFromPhysical(k); } catch (Exception) { }
            if (shown == Key.None) shown = k;
            string s = OS.GetKeycodeString(shown);
            return string.IsNullOrEmpty(s) ? k.ToString() : s;
        }

        public static void Load()
        {
            try
            {
                var cf = new ConfigFile();
                if (cf.Load(ConfigPath) != Error.Ok || !cf.HasSection("keys")) return;
                foreach (var (id, _, def) in Table)
                {
                    var k = (Key)cf.GetValue("keys", id, (long)def).AsInt64();
                    if (Enum.IsDefined(typeof(Key), k) && k != Key.None && k != Key.Escape) Keys[id] = k;
                }
                Hotbar = HotbarKeys();
            }
            catch (Exception) { Reset(); }
        }

        public static void Save()
        {
            var cf = new ConfigFile();
            cf.Load(ConfigPath); // keep [settings], [panels], [hotbar]
            foreach (var (id, _, _) in Table) cf.SetValue("keys", id, (long)Keys[id]);
            cf.Save(ConfigPath);
        }
    }

    /// <summary>The Esc menu's CONTROLS page: action, key; click the key, press a new one.</summary>
    public sealed class ControlsView : MenuPage
    {
        /// <summary>The action waiting for a key press, or null.</summary>
        public string Listening { get; private set; }

        private bool quick;
        private string feedback;
        public ControlsView(Control root) : base(root, "Key bindings", 946, "G A M E    /    CONTROLS") { }

        /// <summary>Boot._Input hands every key here while a bind is listening. Esc cancels; anything else binds.</summary>
        public void Capture(Key physical)
        {
            if (Listening == null) return;
            if (physical is Key.None or Key.Enter or Key.KpEnter or Key.F3)
            {
                feedback = "That key is reserved. Choose another key or press Esc to cancel.";
                Rebuild();
                return;
            }
            feedback = null;
            if (physical != Key.Escape)
            {
                var old = Binds.Of(Listening);
                var other = Array.Find(Binds.Table, row => row.Id != Listening && Binds.Of(row.Id) == physical);
                Binds.Set(Listening, physical);
                Binds.Save();
                feedback = other.Id == null ? $"Assigned {Binds.Name(physical)}." :
                    $"Assigned {Binds.Name(physical)}. {Title(other.Label)} moved to {Binds.Name(old)}.";
            }
            Listening = null;
            Rebuild();
        }

        /// <summary>What a click on a key button does (the rig calls it directly).</summary>
        public void Listen(string id)
        {
            quick = id.StartsWith("hotbar");
            Listening = id;
            feedback = null;
            Rebuild();
        }

        public override void Show(bool on)
        {
            Listening = feedback = null;
            quick = false;
            base.Show(on);
        }

        private static string Title(string text) => char.ToUpperInvariant(text[0]) + text.Substring(1);

        protected override void Fill(VBoxContainer body)
        {
            var tabs = Styles.Row(8);
            body.AddChild(tabs);
            void Tab(string title, bool hotbar)
            {
                tabs.AddChild(FrontierPanel.Button(title, quick == hotbar, () =>
                {
                    quick = hotbar;
                    Listening = feedback = null;
                    Rebuild();
                }));
            }
            Tab("Gameplay", false);
            Tab("Quick slots", true);
            tabs.AddChild(Styles.Grow(new Control()));
            tabs.AddChild(FrontierPanel.Button("Reset all bindings", false, () =>
            {
                Listening = null;
                Binds.Reset();
                Binds.Save();
                feedback = "Default bindings restored.";
                Rebuild();
            }));
            string hint = feedback ?? (Listening != null ? "Press a new key or Esc to cancel." :
                "Select a key to change it. Choosing an assigned key swaps the two bindings.");
            body.AddChild(FrontierPanel.Label(hint,16, Listening != null ? Styles.Amber : Styles.Dust));
            var cards = Styles.Row(14);
            body.AddChild(cards);
            var left = Section(cards,quick ? "Slots 1 – 5" : "Movement & interaction");
            var right = Section(cards,quick ? "Slots 6 – 10" : "Equipment & menus");
            left.AddThemeConstantOverride("separation",6);
            right.AddThemeConstantOverride("separation",6);
            foreach (var (id, label, def) in Binds.Table)
            {
                if (quick != id.StartsWith("hotbar")) continue;
                bool first = quick ? int.Parse(id.Substring(6)) <= 5 :
                    id is "forward" or "back" or "left" or "right" or "jump" or "sprint" or "interact" or "execute" or "lock";
                var row = Styles.Row(10);
                (first ? left : right).AddChild(row);
                bool waiting = Listening == id;
                var key = Binds.Of(id);
                var name = FrontierPanel.Label(Title(label),17,waiting ? Styles.Amber : Styles.Cream);
                name.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
                row.AddChild(Styles.Grow(name));
                var button = FrontierPanel.Button(waiting ? "Press a key" : Binds.Name(key),waiting,() => Listen(id));
                button.CustomMinimumSize = new(132,40);
                button.TooltipText = $"Default key   /   {Binds.Name(def)}";
                if (!waiting && key != def) button.AddThemeColorOverride("font_color",new Color(FrontierPanel.Cyan));
                row.AddChild(button);
            }
            body.AddChild(Styles.Gap(3));
            body.AddChild(FrontierPanel.Label("Fixed controls     Enter   Chat     •     Esc   Menu     •     F3   Debug     •     Mouse   Fire / Aim",15,Styles.Dust));
        }
    }
}
