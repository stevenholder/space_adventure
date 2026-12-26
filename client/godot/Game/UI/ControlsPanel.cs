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

        /// <summary>Every rebindable action, in the order the page lists them. The pilot's own begin with ship_, the hotbar slots with hotbar.</summary>
        public static readonly (string Id, string Label, Key Default)[] Table =
        {
            ("forward", "move forward", Key.W),
            ("back", "move back", Key.S),
            ("left", "strafe left", Key.A),
            ("right", "strafe right", Key.D),
            ("sprint", "sprint", Key.Shift),
            ("jump", "jump", Key.Space),
            ("crouch", "crouch (hold) / slide while sprinting", Key.Ctrl), // docs/MOVES.md
            ("roll", "roll", Key.C),
            ("interact", "interact / hold", Key.F),
            ("lock", "lock your vehicle / hold: by itself", Key.L), // #338
            ("store", "store your vehicle, on a pad (hold)", Key.O), // #518
            ("reload", "reload", Key.R),
            ("swap", "swap gun / melee", Key.Tab),
            ("emote", "gestures", Key.H), // #496
            ("lamp", "flashlight / headlights", Key.Y), // docs/SOLAR-SYSTEM.md
            ("map", "map", Key.M),
            ("bags", "backpack / character", Key.B),
            ("journal", "journal", Key.J),
            ("party", "party", Key.P),
            ("skills", "skills", Key.K),
            ("execute", "execute / give up (hold)", Key.G), // Phase 31
            ("grab", "drag a downed player / let go", Key.V), // #496
            ("gunsmith", "gunsmith", Key.N), // Phase 32
            ("ship_forward", "thrust forward", Key.W), // #467
            ("ship_back", "thrust back", Key.S),
            ("ship_left", "yaw left", Key.A),
            ("ship_right", "yaw right", Key.D),
            ("ship_roll_left", "roll left", Key.Q),
            ("ship_roll_right", "roll right", Key.E),
            ("ship_up", "up", Key.Space),
            ("ship_down", "down", Key.Shift),
            ("ship_boost", "boost", Key.Ctrl),
            ("ship_cruise", "cruise drive", Key.R),
            ("ship_power", "engines on / off", Key.I),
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

        /// <summary>What a way of the mouse turns in a ship.</summary>
        public enum Turn { Yaw, Pitch, Roll, Nothing }
        public static (Turn Axis, bool Flip) MouseX = (Turn.Yaw, false), MouseY = (Turn.Pitch, false);

        /// <summary>Whether both may be wanted at once, so that they need a key each: a pilot's keys and those on foot never are.</summary>
        private static bool Clash(string a, string b)
        {
            static int Place(string id) => id.StartsWith("ship_") ? 1 : id is "interact" or "lock" or "store" or "map" or "bags" or "journal" or "party" or "skills" ? 2 : 0;
            return a != b && (Place(a) == Place(b) || Place(a) == 2 || Place(b) == 2);
        }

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

        /// <summary>
        /// Binds <paramref name="id"/> to <paramref name="k"/>; whatever else held <paramref name="k"/> takes the
        /// vacated key (a swap, never two actions on one key at the same time). Where that key is
        /// taken for it (a map key wanted for the ship, against W), nothing changes and the action in the way is returned.
        /// </summary>
        public static string Set(string id, Key k)
        {
            Key old = Keys[id];
            var movers = Array.FindAll(Table, row => Clash(id, row.Id) && Keys[row.Id] == k);
            foreach (var m in movers)
                if (old != Key.None && Array.Exists(Table, row => row.Id != id && Clash(m.Id, row.Id) && Keys[row.Id] == old)) return m.Id;
            foreach (var m in movers) Keys[m.Id] = old;
            Keys[id] = k;
            Hotbar = HotbarKeys();
            return null;
        }

        public static void Reset()
        {
            foreach (var (id, _, def) in Table) Keys[id] = def;
            (MouseX, MouseY) = ((Turn.Yaw, false), (Turn.Pitch, false));
            Hotbar = HotbarKeys();
        }

        /// <summary>What the key prints on this keyboard ("W", "Shift", "Space"); the physical key as a fallback.</summary>
        public static string Name(Key k)
        {
            if (k == Key.None) return "—";
            // The HUD asks for a dozen in every frame; they change only with the keyboard's layout.
            int layout = Headless ? -1 : DisplayServer.KeyboardGetCurrentLayout();
            if (layout != _layout) { _layout = layout; Printed.Clear(); }
            return Printed.TryGetValue(k, out string name) ? name : Printed[k] = Print(k);
        }

        private static int _layout = -2;
        private static readonly bool Headless = DisplayServer.GetName() == "headless";
        private static readonly Dictionary<Key, string> Printed = new();

        private static string Print(Key k)
        {
            Key shown = Key.None;
            // The headless display server has no keyboard: the call logs an
            // ERROR line (it does not throw), and godot-cli fails a run on one.
            if (!Headless)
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
                if (cf.Load(ConfigPath) != Error.Ok) return;
                (Turn, bool) Way(string name, Turn was) =>
                    (Enum.TryParse(cf.GetValue("ship", name, was.ToString()).AsString(), out Turn t) ? t : was, cf.GetValue("ship", name + "_flip", false).AsBool());
                (MouseX, MouseY) = (Way("mouse_x", Turn.Yaw), Way("mouse_y", Turn.Pitch));
                if (!cf.HasSection("keys")) return;
                foreach (var (id, _, def) in Table)
                {
                    var k = (Key)cf.GetValue("keys", id, (long)def).AsInt64();
                    if (Enum.IsDefined(typeof(Key), k) && k != Key.None && k != Key.Escape) Keys[id] = k;
                }
                // Keys saved before the ship had its own: whatever is in use stays, the new action waits for a key.
                foreach (var (id, _, _) in Table)
                    if ((id.StartsWith("ship_") || id == "store") && Array.Exists(Table, row => Clash(id, row.Id) && Keys[row.Id] == Keys[id])) Keys[id] = Key.None;
                Hotbar = HotbarKeys();
            }
            catch (Exception) { Reset(); }
        }

        public static void Save()
        {
            var cf = new ConfigFile();
            cf.Load(ConfigPath); // keep [settings], [panels], [hotbar]
            foreach (var (id, _, _) in Table) cf.SetValue("keys", id, (long)Keys[id]);
            foreach (var (name, way) in new[] { ("mouse_x", MouseX), ("mouse_y", MouseY) })
            {
                cf.SetValue("ship", name, way.Axis.ToString());
                cf.SetValue("ship", name + "_flip", way.Flip);
            }
            cf.Save(ConfigPath);
        }
    }

    /// <summary>The Esc menu's CONTROLS page: action, key; click the key, press a new one.</summary>
    public sealed class ControlsView : MenuPage
    {
        /// <summary>The action waiting for a key press, or null.</summary>
        public string Listening { get; private set; }

        private string tab = ""; // on foot, or what the rows of the page begin with
        private string feedback;
        public ControlsView(Control root) : base(root, "Key bindings", 1120, "G A M E    /    CONTROLS") { }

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
                var was = Array.ConvertAll(Binds.Table, row => Binds.Of(row.Id));
                string taken = Binds.Set(Listening, physical);
                Binds.Save();
                if (taken != null)
                {
                    feedback = $"{Binds.Name(physical)} is {Label(taken)}, on foot and in a ship. Change that one first.";
                    Rebuild();
                    return;
                }
                int moved = Array.FindIndex(Binds.Table, row => row.Id != Listening && Binds.Of(row.Id) != was[Array.IndexOf(Binds.Table, row)]);
                var other = moved < 0 ? default : Binds.Table[moved];
                feedback = other.Id == null ? $"Assigned {Binds.Name(physical)}." :
                    $"Assigned {Binds.Name(physical)}. {Title(other.Label)} moved to {Binds.Name(old)}.";
            }
            Listening = null;
            Rebuild();
        }

        /// <summary>What a click on a key button does (the rig calls it directly).</summary>
        public void Listen(string id)
        {
            tab = Tab(id);
            Listening = id;
            feedback = null;
            Rebuild();
        }

        public override void Show(bool on)
        {
            Listening = feedback = null;
            tab = Showing;
            base.Show(on);
        }

        /// <summary>The page it opens on: the ship's while flying one.</summary>
        public string Showing = "";
        private static string Tab(string id) => id.StartsWith("hotbar") ? "hotbar" : id.StartsWith("ship_") ? "ship_" : "";
        private static string Label(string id) => Array.Find(Binds.Table, row => row.Id == id).Label;
        private static string Title(string text) => char.ToUpperInvariant(text[0]) + text.Substring(1);

        protected override void Fill(VBoxContainer body)
        {
            var tabs = Styles.Row(8);
            body.AddChild(tabs);
            bool quick = tab == "hotbar", ship = tab == "ship_";
            void Page(string title, string rows)
            {
                tabs.AddChild(FrontierPanel.Button(title, tab == rows, () =>
                {
                    tab = rows;
                    Listening = feedback = null;
                    Rebuild();
                }));
            }
            Page("On foot & driving", "");
            Page("Ship", "ship_");
            Page("Quick slots", "hotbar");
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
            var left = Section(cards,quick ? "Slots 1 – 5" : ship ? "Thrust & turning" : "Movement & interaction");
            var right = Section(cards,quick ? "Slots 6 – 10" : ship ? "Engines & mouse" : "Equipment & menus");
            left.AddThemeConstantOverride("separation",6);
            right.AddThemeConstantOverride("separation",6);
            foreach (var (id, label, def) in Binds.Table)
            {
                if (Tab(id) != tab) continue;
                bool first = quick ? int.Parse(id.Substring(6)) <= 5 :
 ship ? id is not ("ship_boost" or "ship_cruise" or "ship_power") :
                    id is "forward" or "back" or "left" or "right" or "jump" or "sprint" or "crouch" or "roll" or "interact" or "execute" or "lock" or "store";
                var row = Styles.Row(10);
                (first ? left : right).AddChild(row);
                bool waiting = Listening == id;
                var key = Binds.Of(id);
                var name = FrontierPanel.Label(id switch {
                    "forward"=>"Move forward / accelerate", "back"=>"Move back / reverse",
                    "left"=>"Strafe / steer left", "right"=>"Strafe / steer right",
                    "interact"=>"Interact / exit vehicle", _=>Title(label)
                },18,waiting ? Styles.Amber : Styles.Cream);
                name.AutowrapMode=TextServer.AutowrapMode.WordSmart;
                name.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
                row.AddChild(Styles.Grow(name));
                var button = FrontierPanel.Button(waiting ? "Press a key" : Binds.Name(key),waiting,() => Listen(id));
                button.CustomMinimumSize = new(132,40);
                button.TooltipText = $"Default key   /   {Binds.Name(def)}";
                if (!waiting && key != def) button.AddThemeColorOverride("font_color",new Color(FrontierPanel.Cyan));
                row.AddChild(button);
            }
            if (ship)
            {
                Mouse(right, "Mouse left / right", () => Binds.MouseX, way => Binds.MouseX = way);
                Mouse(right, "Mouse up / down", () => Binds.MouseY, way => Binds.MouseY = way);
            }
            body.AddChild(Styles.Gap(3));
            body.AddChild(FrontierPanel.Label("Fixed controls     Enter   Chat     •     Esc   Menu     •     F3   Debug     •     Mouse   Fire / Aim",15,Styles.Dust));
        }

        /// <summary>A way of the mouse: a click goes to the next axis, another turns it round.</summary>
        private void Mouse(VBoxContainer column, string title, Func<(Binds.Turn Axis, bool Flip)> now, Action<(Binds.Turn, bool)> set)
        {
            var row = Styles.Row(10);
            column.AddChild(row);
            var name = FrontierPanel.Label(title, 17, Styles.Cream);
            name.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            row.AddChild(Styles.Grow(name));
            void Button(string text, bool on, string tip, Func<(Binds.Turn, bool)> next)
            {
                var button = FrontierPanel.Button(text, on, () => { set(next()); Binds.Save(); Listening = feedback = null; Rebuild(); });
                button.CustomMinimumSize = new(104, 40);
                button.TooltipText = tip;
                row.AddChild(button);
            }
            Button(now().Axis.ToString(), false, "Click for the next axis: yaw, pitch, roll or nothing", () => ((Binds.Turn)(((int)now().Axis + 1) % 4), now().Flip));
            Button(now().Flip ? "Inverted" : "Normal", now().Flip, "Turn this axis round", () => (now().Axis, !now().Flip));
        }
    }
}
