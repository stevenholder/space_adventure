// FIRST STEPS (playtest 2026-12-20; staged in loop polish 2): a new
// character spawns with 0 CR, an empty bag and nothing on screen that says
// what to do. This card walks the first three hours as four short stages --
// gear up, first fight, a base that works, contested ground -- ticking each
// line off from what the character really has (bag, worn, skill XP, placed
// structures, mission completions) or has been SEEN to do by the server's
// replies (a hold loaded, a machine linked, a bank deposit; remembered per
// character in user://first_steps.cfg). It shows the current stage only and
// hides itself once the last stage is done.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>What the path reads: real state, gathered by Boot each frame.</summary>
    public sealed class LoopState
    {
        public Func<string, int> Count = _ => 0;      // bag + worn of an item id
        public Func<string, long> Xp = _ => 0;        // a skill's XP
        public Func<string, bool> MissionDone = _ => false;
        public long Credits;
        public DrillGuide? Guide;
        public bool WearsArmor, Weapon, Repaired, Machine, Linked, HoldLoaded, ChestFilled;
        public bool OwnsBench, OwnsChest, CraftedArmor, OwnsAttachment, Fitted, InParty, Banked;
    }

    public static class FirstStepsRules
    {
        public readonly struct Step
        {
            public readonly string Text;
            public readonly bool Done;
            public Step(string text, bool done) { Text = text; Done = done; }
        }

        public readonly struct Stage
        {
            public readonly string Title;
            public readonly List<Step> Steps;
            public Stage(string title, List<Step> steps) { Title = title; Steps = steps; }
            public bool Done => Steps.TrueForAll(s => s.Done);
        }

        /// <summary>A later line done implies the earlier ones (a veteran sees nothing to do).</summary>
        private static bool[] Chain(params bool[] d)
        {
            for (int i = d.Length - 2; i >= 0; i--) d[i] |= d[i + 1];
            return d;
        }

        /// <summary>
        /// The four stages, in order. Inside a stage a later line done ticks
        /// the earlier ones; the card shows the first stage with a line left.
        /// Stage 2 puts the repair after the fight: a repair needs wear.
        /// </summary>
        public static List<Stage> Compute(LoopState s, Func<string, string> key)
        {
            bool drill = s.Count("tool.drill.crude") + s.Count("tool.drill") + s.Count("tool.drill.mk2") > 0;
            bool paid = s.MissionDone("mission.first_scrap") || s.Credits >= 150;
            var guide = s.Guide;
            bool[] a = Chain(guide?.Ready ?? (s.Count("mat.scrap") >= 10), guide?.Equipped ?? drill, s.Xp("mining") > 0 && (guide?.Equipped ?? true), paid, s.WearsArmor);
            // Keep the equip action visible after crafting even if the player mined by hand.
            if (guide is { Owned: true, Equipped: false } && !paid && !s.WearsArmor)
            {
                a[0] = true;
                a[1] = false;
            }
            bool steel = s.Count("mat.steel") + s.Count("mat.plate.steel") > 0 || s.Xp("smithing") >= 50;
            bool[] b = Chain(steel, s.Weapon, s.MissionDone("mission.cull.wild"), s.Repaired);
            bool[] c = Chain(s.OwnsBench, s.OwnsChest, s.HoldLoaded && s.ChestFilled, s.Machine, s.Linked, s.CraftedArmor);
            return new List<Stage>
            {
                new Stage("STAGE 1 OF 4  ·  GEAR UP", new List<Step>
                {
                    new Step(guide is { Scrap: > 0, Owned: false } g && !a[0]
                        ? $"Pull {g.Scrap} more scrap west of the pad · face wreck, {key("interact")}"
                        : $"Pull 10 scrap off the wreck west of the pad  ·  look at it, {key("interact")}", a[0]),
                    new Step(guide is { Owned: true, Equipped: false } && !a[1]
                        ? $"Equip drill as TOOL ({key("bags")}, BAG) · right-click"
                        : guide is { Ready: true, Parts: > 0 } next && !a[1]
                            ? $"Make Sorted Parts ×{next.Parts} ({key("bags")}, CRAFT) · save {next.Reserve} scrap"
                            : $"Craft a Crude Drill ({key("bags")}, CRAFT) and wear it as TOOL", a[1]),
                    new Step("Drill iron ore and carbon east and north-west of the pad", a[2]),
                    new Step($"Get paid: First Scrap at Quartermaster Vex ({key("journal")}), sell spare ore", a[3]),
                    new Step("Buy a Scout piece from Vex and wear it (gloves 120, helmet 210 CR)", a[4]),
                }),
                new Stage("STAGE 2 OF 4  ·  FIRST FIGHT", new List<Step>
                {
                    new Step("Smelt ingots, then steel  ·  the forge north of the pad", b[0]),
                    new Step("Get a Pocket Pulser: Vex sells one (200 CR), or build it (workbench TREE)", b[1]),
                    new Step($"Pest control ({key("journal")} at Vex): 4 green blobs ~100 m east, past the safe line", b[2]),
                    new Step("Repair what the fight wore down  ·  workbench REPAIR, starter gear takes scrap", b[3]),
                }),
                new Stage("STAGE 3 OF 4  ·  A BASE THAT WORKS", new List<Step>
                {
                    new Step($"Workbench: make a frame + panel at the relay bench, carry them home, craft it there ({key("bags")}, CRAFT; 25 kg) and place it", c[0]),
                    new Step("Make a Chest at your bench and place it beside it", c[1]),
                    new Step($"Haul: fill the spawn rover's shared hold (hold {key("interact")}), drive home, unload into your chest", c[2]),
                    new Step("Make a Smelter (Construction 2 + a machine core) and place it within 6 m of two chests", c[3]),
                    new Step("Link a chest in and a chest out, queue ingots, walk away", c[4]),
                    new Step("Craft an armor piece from its ingots (Scout Gloves: plating + padding)", c[5]),
                }),
                new Stage("STAGE 4 OF 4  ·  CONTESTED GROUND", new List<Step>
                {
                    new Step("Bank what you value at a Bank Terminal: it is never lost", s.Banked),
                    new Step(s.OwnsAttachment
                        ? $"Fit your attachment in the gunsmith ({key("gunsmith")})"
                        : "Craft an Extended Magazine (bench, Engineering 3) for your gun", s.Fitted),
                    new Step($"Bring a friend ({key("party")}): the outpost and camp raiders fight as a pack", s.InParty),
                    new Step("Thin the herd: 5 raiders, crafted rifle + Raider armor (Dispatcher Oru)", s.MissionDone("mission.cull")),
                }),
            };
        }

        /// <summary>The first stage with a line left; -1 when all are done.</summary>
        public static int CurrentStage(List<Stage> stages) => stages.FindIndex(st => !st.Done);

        /// <summary>The first line not done; -1 when all are.</summary>
        public static int Current(List<Step> steps) => steps.FindIndex(s => !s.Done);

        /// <summary>
        /// An armor piece this character made, in the bag OR worn. Playtest 2026-12-20:
        /// wearing the crafted Scout Boots unticked stage 3's last line, because only the bag was read.
        /// </summary>
        public static bool MadeArmor(IEnumerable<ItemStack> bag, IEnumerable<ItemStack> worn, Func<string, ItemDef> def, string me)
        {
            foreach (var stacks in new[] { bag, worn })
                foreach (ItemStack st in stacks ?? Array.Empty<ItemStack>())
                    if (st != null && st.IsInstance && st.maker != "" && st.maker == me && def(st.item)?.Armor != null) return true;
            return false;
        }

        /// <summary>A repair costs 3 % of max for good: an instance whose max is under its quality's full max was repaired.</summary>
        public static bool WasRepaired(int durMaxDef, int quality, int durMax) =>
            durMax > 0 && durMax < WeaponFold.ScaleByQuality(durMaxDef > 0 ? durMaxDef : 100, quality);
    }

    /// <summary>The one-shot milestones the server's replies showed, per character (user://first_steps.cfg).</summary>
    public sealed class FirstStepsMemory
    {
        private const string Path = "user://first_steps.cfg";
        private readonly ConfigFile _cfg = new ConfigFile();
        private string _who = "?";

        public FirstStepsMemory() { _cfg.Load(Path); }

        public void For(string who) => _who = string.IsNullOrEmpty(who) ? "?" : who;

        /// <summary>Remembers flag when `now` holds; returns whether it is (or ever was) set.</summary>
        public bool Note(string flag, bool now)
        {
            if (_cfg.HasSectionKey(_who, flag)) return true;
            if (!now) return false;
            _cfg.SetValue(_who, flag, true);
            _cfg.Save(Path);
            return true;
        }
    }

    /// <summary>The card, top right under the security tag.</summary>
    public sealed class FirstStepsView
    {
        private readonly PanelContainer _panel;
        private readonly Label _title, _action, _key, _summary, _foot;
        private string _last = "";

        public FirstStepsView(Control root)
        {
            _panel = Styles.Panel(Styles.SkewNone);
            _panel.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(_panel, Control.LayoutPreset.TopRight, 16, 84, 372);
            var body = Styles.Body(_panel);
            body.AddThemeConstantOverride("separation", 5);

            Label Line(int size, Color color, bool display = true)
            {
                var label = Styles.Display_("", size, color);
                if (!display) label.RemoveThemeFontOverride("font");
                // Seed the content width before the first container pass. Otherwise
                // wrapping at zero width can leave the initial panel thousands of pixels tall.
                label.Size = new Vector2(344, 0);
                label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
                body.AddChild(label);
                return label;
            }

            _title = Line(15, Styles.Amber);
            _action = Line(18, Styles.Cream, false);
            _key = Line(16, Styles.Ink);
            _key.HorizontalAlignment = HorizontalAlignment.Center;
            _key.AddThemeStyleboxOverride("normal", new StyleBoxFlat {
                BgColor = Styles.Amber, ContentMarginTop = 2, ContentMarginBottom = 2
            });
            _summary = Line(14, Styles.Cream);
            _foot = Line(13, Styles.Dust);
            _panel.MinimumSizeChanged += () => _panel.Size = new Vector2(372, 0);
            _panel.Visible = false;
            root.AddChild(_panel);
        }

        public bool Visible => _panel.Visible;

        /// <summary>The stage and line shown (the playtest log reads it).</summary>
        public string Shown { get; private set; } = "";

        // Optional hint for the current objective only. The steps retain
        // their own full instructions, including context-specific controls.
        private static string KeyHint(int stage, int step, string journalKey)
        {
            string Key(string id) => Binds.Name(Binds.Of(id));
            return (stage, step) switch
            {
                (0, 0) => $"[ {Key("interact")} ]   Pull scrap",
                (0, 1) => $"[ {Key("bags")} ]   Backpack",
                (0, 2) => $"[ {Key("interact")} ]   Gather",
                (0, 3) or (1, 2) => $"[ {journalKey} ]   Journal",
                (0, 4) => $"[ {Key("interact")} ]   Shop at Vex",
                (2, 2) => $"Hold [ {Key("interact")} ]   Rover cargo",
                (3, 2) => $"[ {Key("party")} ]   Party",
                _ => ""
            };
        }

        public void Set(List<FirstStepsRules.Stage> stages, bool hide, string journalKey)
        {
            int si = FirstStepsRules.CurrentStage(stages);
            _panel.Visible = !hide && si >= 0;
            if (si < 0) Shown = "done";
            if (!_panel.Visible) return;
            var steps = stages[si].Steps;
            int cur = FirstStepsRules.Current(steps);
            string hint = KeyHint(si, cur, journalKey);
            string giveUp = Binds.Name(Binds.Of("execute"));
            string sig = $"{si}:{cur}:{hint}:{journalKey}:{giveUp}:" + string.Join("|", steps.ConvertAll(s => s.Text + s.Done));
            if (sig == _last) return;
            _last = sig;
            Shown = $"{stages[si].Title} / {steps[cur].Text}";
            _title.Text = $"FIRST STEPS   /   {stages[si].Title}   /   {cur + 1} of {steps.Count}";
            _action.Text = steps[cur].Text;
            _key.Visible = hint.Length > 0;
            _key.Text = hint;

            var other = new List<string>();
            for (int i = 0; i < steps.Count; i++)
            {
                if (i == cur) continue;
                other.Add((steps[i].Done ? "+  " : $"{i + 1}.  ") + steps[i].Text);
            }
            _summary.Text = string.Join("\n", other);
            _foot.Text = si switch
            {
                0 => $"{journalKey} at Vex for paid work (10 scrap = 180 CR), or sell to him",
                1 => $"Downed? Hold {giveUp} to give up. Worn gear stays, your bag drops.",
                2 => "Over weight? Load the rover or a chest to lighten your bag.",
                _ => "Contested ground: other players can hurt you here. Your bag drops on death."
            };
        }

        internal static void SelfCheck(Action<string, bool> check)
        {
            var root = new Control();
            try
            {
                var card = new FirstStepsView(root);
                var first = FirstStepsRules.Compute(new LoopState(), id => Binds.Name(Binds.Of(id)));
                card.Set(first, false, "J");
                check("FIRST STEPS active action and bound key",
                    card.Visible && card._action.Text == first[0].Steps[0].Text &&
                    card._key.Text.Contains(Binds.Name(Binds.Of("interact"))) &&
                    card._summary.Text.Contains(first[0].Steps[4].Text));
                card.Set(first, true, "J");
                check("FIRST STEPS hidden for modal", !card.Visible);
                first[0].Steps[0] = new FirstStepsRules.Step(first[0].Steps[0].Text, true);
                card.Set(first, false, "J");
                check("FIRST STEPS backpack hint covers crafting and equipping",
                    card._key.Text == $"[ {Binds.Name(Binds.Of("bags"))} ]   Backpack");
                for (int i = 1; i < 3; i++)
                    first[0].Steps[i] = new FirstStepsRules.Step(first[0].Steps[i].Text, true);
                card.Set(first, false, "PageDown");
                check("FIRST STEPS restored current action and long key",
                    card.Visible && card._key.Text.Contains("PageDown") &&
                    card._action.Text == first[0].Steps[3].Text);
                card.Set(new List<FirstStepsRules.Stage>(), false, "J");
                check("FIRST STEPS hidden after completion", !card.Visible && card.Shown == "done");
            }
            finally { root.Free(); }
        }
    }
}
