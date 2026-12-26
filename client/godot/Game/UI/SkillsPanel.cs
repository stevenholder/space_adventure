using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public sealed class SkillsView : ModalView
    {
        private readonly SkillSheet _sheet;
        private readonly Character _character;

        public SkillsView(Control root, SkillSheet sheet, Character character)
            : base(root, "Skills & unlocks", 1260, .09f, category: "C H A R A C T E R    /    PROGRESSION")
        {
            _sheet = sheet;
            _character = character;
        }

        internal static string Pct(double bonus) => $"{bonus * 100:0.#}%";

        /// <summary>What a level buys, in the GDD roster's words.</summary>
        internal static string EfficacyText(string kind, double bonus) => kind switch
        {
            "reload_speed" => $"−{Pct(bonus)} reload time",
            "craft_speed" => $"−{Pct(bonus)} crafting time",
            "sprint_mult" => $"+{Pct(bonus)} sprint speed",
            "drive_mult" => $"+{Pct(bonus)} rover acceleration",
            "flight_mult" => $"+{Pct(bonus)} ship thrust",
            "loot_extra_roll" => $"+{Pct(bonus)} extra loot roll",
            "buy_discount" => $"−{Pct(bonus)} buy prices",
            "discovery_range" => $"+{Pct(bonus)} discovery range",
            // Phase 12
            "gather_speed" => $"−{Pct(bonus)} channel time",
            "craft_extra" => $"+{Pct(bonus)} bonus craft output",
            _ => "",
        };

        internal static string SynergyText(SynergyDef sy, double bonus) => sy.What switch
        {
            "loot_extra_roll" => $"+{Pct(bonus)} loot rolls" + (sy.Where == "poi" ? " in discovered POIs" : ""),
            "sell_bonus" => $"+{Pct(bonus)} sell prices",
            "gather_speed" => $"−{Pct(bonus)} drill time",
            "craft_speed" => $"−{Pct(bonus)} crafting time",
            _ => $"+{Pct(bonus)} {sy.What}",
        };

        internal System.Action<RecipeDef> OpenRecipe;
        private string selected = "construction";
        private int focus;
        private string tracked;
        private int target;
        internal System.Action OnTrack;
        internal System.Action RefreshTab;
        internal void FillTab(VBoxContainer body) => Fill(body);
        private void RefreshSelection()
        {
            if (Open) Rebuild();
            else RefreshTab?.Invoke();
        }

        internal void Untrack() => tracked = null;
        internal FrontierHud.SurfaceGoal? Goal()
        {
            if (tracked == null) return null;
            var sk = _character.Defs.Skills?.Find(s => s.Id == tracked);
            if (sk == null) return null;
            int need = (int)SkillCurve.PointsForLevel(target);
            int have = (int)System.Math.Min(need,_sheet.XP.GetValueOrDefault(tracked));
            return new($"{sk.Name}   /   Level {target}",
                have >= need ? "Goal reached. Choose your next unlock." : GoalHint(sk),
                $"[{Binds.Name(Binds.Of("skills"))}] Skills    /    {need-have:N0} XP remaining",have,need,"S K I L L S");
        }
        private static readonly Color Paper = new(FrontierPanel.White), Ice = new(FrontierPanel.Cyan);

        private static Label Copy(VBoxContainer column, string text, Color color, int size = 17)
        {
            var label = FrontierPanel.Label(text,size,color);
            label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            column.AddChild(label);
            return label;
        }

        private static VBoxContainer Column(HBoxContainer parent, int width)
        {
            var col = Styles.Column(8);
            col.CustomMinimumSize = new(width,0);
            parent.AddChild(col);
            return col;
        }

        private void SelectSkill(string id)
        {
            selected = id;
            focus = 0;
            RefreshSelection();
        }

        internal void ShowBranch(string id)
        {
            selected = id;
            focus = 0;
            RefreshSelection();
        }

        private string Training(SkillDef sk) => sk.Specialization?.Activity switch
        {
            "weapon" => $"Hit NPCs with {string.Join(" or ",sk.Specialization.Items.Select(id => _character.Defs.ItemName(id)))}. Earn 1 XP per damage point.",
            "industry" => $"Make items from the list below. Each batch earns the listed XP in {sk.Name} and its core skill.",
            _ => "Train by " + CharacterView.SkillTraining(sk.Id)
        };

        private string GoalHint(SkillDef sk)
        {
            if (sk.Specialization?.Activity != "industry") return Training(sk);
            var recipe = _character.Defs.Recipes.FirstOrDefault(r =>
                sk.Specialization.Items.Contains(Proficiency.Product(r)) && CraftRules.Qualified(r,_sheet.Level));
            return recipe == null ? $"Check {sk.Name} training recipes in Skills." :
                $"{recipe.Name}  /  {WorkshopPlan.Where(recipe)}  (+{recipe.XP} XP)";
        }

        private void TrainingRecipes(VBoxContainer right, SpecializationDef spec, long remaining)
        {
            bool gun = spec.Activity == "weapon";
            right.AddChild(FrontierPanel.Heading(gun ? "Find the weapon" : "Training recipes"));
            Copy(right,gun ? "Craft or trade for this weapon. Select it to see the recipe." :
                "See batches needed (×) or the required skill. Choose a recipe to open the Handbook.",Styles.Dust,16);
            var recipes = _character.Defs.Recipes.Where(r => spec.Items.Contains(Proficiency.Product(r)))
                .OrderBy(r => !CraftRules.Qualified(r,_sheet.Level)).ThenBy(r => r.Level).ThenBy(r => r.Name);
            var scroll = new ScrollContainer { CustomMinimumSize = new(415,174), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            right.AddChild(scroll);
            var rows = Styles.Column(5);
            scroll.AddChild(Styles.Grow(rows));
            foreach (var r in recipes)
            {
                string gate = r.Rank > 0 && _sheet.Level(r.Specialist) < r.Rank ?
                    $"{CraftRules.SkillName(_character.Defs,r.Specialist)} {r.Rank}" :
                    r.Level > _sheet.Level(r.Skill) ? $"{CraftRules.SkillName(_character.Defs,r.Skill)} {r.Level}" : "";
                string runs = remaining > 0 && r.XP > 0 ? $"{(remaining+r.XP-1)/r.XP:N0}×" : "";
                string info = gun ? gate : $"{r.XP} XP   {(gate == "" ? runs : gate)}";
                var b = FrontierPanel.Button($"{r.Name}   {info}",false,() => OpenRecipe?.Invoke(r));
                b.Alignment = HorizontalAlignment.Left;
                b.ClipText = true;
                b.TooltipText = $"{r.Name}   {WorkshopPlan.Where(r)}   {info}";
                if (!gun && remaining > 0 && r.XP > 0)
                    b.TooltipText += $"\n{(remaining+r.XP-1)/r.XP:N0} batches to reach this rank.";
                rows.AddChild(b);
            }
        }

        protected override void Fill(VBoxContainer body)
        {
            var defs = _character.Defs;
            if (defs.Skills == null || defs.Skills.Count == 0 || !_sheet.Loaded)
            {
                Line(body,"Loading progression…",Styles.Dust);
                return;
            }
            var sk = defs.Skills.Find(s => s.Id == selected) ?? defs.Skills[0];
            selected = sk.Id;
            int level = _sheet.Level(selected);
            long xp = _sheet.XP.GetValueOrDefault(selected);
            long floor = SkillCurve.PointsForLevel(level);
            long next = SkillCurve.PointsForLevel(level + 1);
            bool max = level == SkillCurve.MaxLevel;
            var tree = Proficiency.Tree(defs,selected);
            int auto = Proficiency.Focus(tree,level);
            var chosen = tree.Find(n => n.Level == focus) ?? tree.Find(n => n.Level == auto);

            var layout = Styles.Row(24);
            body.AddChild(layout);
            var list = Column(layout,244);
            list.AddThemeConstantOverride("separation",4);
            void Group(string name, params string[] ids)
            {
                list.AddChild(FrontierPanel.Heading(name));
                foreach (var id in ids)
                {
                    var skill = defs.Skills.Find(s => s.Id == id);
                    if (skill == null) continue;
                    var b = FrontierPanel.Button("  " + skill.Name,selected == id,() => SelectSkill(id));
                    b.Alignment = HorizontalAlignment.Left;
                    var badge = FrontierPanel.Label(_sheet.Level(id).ToString("00"),16,
                        selected == id ? new Color("081925") : Ice);
                    badge.SetAnchorsPreset(Control.LayoutPreset.FullRect);
                    badge.OffsetRight = -14;
                    badge.HorizontalAlignment = HorizontalAlignment.Right;
                    badge.MouseFilter = Control.MouseFilterEnum.Ignore;
                    b.AddChild(badge);
                    list.AddChild(b);
                }
            }
            var spec = sk.Specialization;
            if (defs.Skills.Exists(s => s.Specialization != null))
                list.AddChild(FrontierPanel.Button(spec == null ? "Specializations  →" : "←  Core skills",false,() => ShowBranch(spec == null ? "rifles" : "construction")));
            if (spec != null)
            {
                string[] Family(string activity) => defs.Skills.Where(s => s.Specialization?.Activity == activity).Select(s => s.Id).ToArray();
                Group("Weapon proficiency",Family("weapon"));
                Group("Industrial",Family("industry"));
                Copy(list,"Train any combination. Each branch advances independently.",Styles.Dust,16);
            }
            else
            {
                Group("Industry","construction","engineering","smithing","chemistry");
                Group("Fieldwork","mining","salvaging","scavenging","commerce");
                Group("Combat & travel","marksmanship","athletics","recon","driving","piloting");
            }

            var middle = Column(layout,490);
            var title = Styles.Row(8);
            middle.AddChild(title);
            title.AddChild(Styles.Grow(FrontierPanel.Label(sk.Name,29,Paper)));
            title.AddChild(FrontierPanel.Label($"LEVEL   {level} / 99",18,Styles.Amber));
            var (bar,fill) = Styles.Bar(Styles.Shield,9);
            Styles.SetFill(fill,max ? 1 : (float)(xp-floor)/(next-floor));
            middle.AddChild(bar);
            Copy(middle,max ? $"{xp:N0} XP   /   Maximum level" :
                $"{xp:N0} XP total     •     {next-xp:N0} XP to level {level+1}",Styles.Dust);
            middle.AddChild(FrontierPanel.Heading("Unlock tree"));
            var path = Styles.Column(0);
            middle.AddChild(path);
            foreach (var node in tree)
            {
                bool earned = node.Level <= level;
                bool active = node == chosen;
                bool upcoming = !earned && node.Level == auto;
                var row = Styles.Row(0);
                row.CustomMinimumSize = new(490,55);
                path.AddChild(row);
                var rank = FrontierPanel.Label($"LV {node.Level:00}",16,active ? Styles.Amber : earned ? Ice : Styles.Dust);
                rank.CustomMinimumSize = new(56,0);
                row.AddChild(rank);
                row.AddChild(new SkillBranch {
                    First = node == tree[0], Last = node == tree[^1], Earned = earned, Active = active,
                    CustomMinimumSize = new(46,55), MouseFilter = Control.MouseFilterEnum.Ignore
                });
                string text = node.Level == 1 && !node.Unlock ? "Base proficiency" : node.Unlock || node.Level == 99 ? node.Summary : Proficiency.Gain(defs,selected,node.Level);
                var button = FrontierPanel.Button("  " + text,active,() => { focus = node.Level; RefreshSelection(); });
                button.Alignment = HorizontalAlignment.Left;
                button.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
                button.CustomMinimumSize = new(384,43);
                button.ClipText = true;
                button.TooltipText = $"{node.Cost:N0} total XP  •  {text}";
                var state = FrontierPanel.Label(earned ? "OPEN" : upcoming ? "NEXT" : node.Unlock ? "LOCKED" : "GOAL",15,
                    active ? new Color("081925") : earned ? Ice : Styles.Dust);
                state.SetAnchorsPreset(Control.LayoutPreset.FullRect);
                state.OffsetRight = -12;
                state.HorizontalAlignment = HorizontalAlignment.Right;
                state.MouseFilter = Control.MouseFilterEnum.Ignore;
                button.AddChild(state);
                row.AddChild(button);
            }
            Copy(middle,"Choose a level to preview its rewards.",Styles.Dust,16);

            var right = Column(layout,415);
            right.AddChild(FrontierPanel.Heading("Current proficiency"));
            if (spec != null)
            {
                var current = spec.At(level);
                Copy(right,current.Name + "   /   " + Proficiency.Effect(spec,current),Ice,20);
                Copy(middle,spec.Activity == "weapon" ?
                    "Repairs permanently reduce maximum durability by the listed amount, at least 1 point. Rank never changes damage, aim or reload speed. PvP hits grant no XP." :
                    "The active rank reduces the time left after core skill bonuses. Only one rank applies per recipe. Materials, output and gear stats stay the same.",Paper);
                Copy(middle,"Ranks unlock automatically. The last rank gives the full benefit.",Styles.Dust,16);
            }
            else Copy(right,level == 1 ? "Base proficiency" : Proficiency.Gain(defs,selected,level),Ice,21);
            if (selected == "construction")
                Copy(right,$"{Proficiency.WorkshopLimit(level)} orders at each table type. Bench and forge queues run separately.",Paper);
            if (selected == "marksmanship")
                Copy(right,"The same hit deals the same damage at every level. Your reload improves by 0.1% per level after the first.",Paper);
            if (selected == "recon") Copy(right,$"{_sheet.Discovered.Count} locations discovered",Paper);
            Copy(right,Training(sk),Styles.Dust);
            foreach (var sy in defs.Synergies ?? new())
            {
                if (sy.Source != selected && sy.Target != selected) continue;
                string partner = sy.Source == selected ? sy.Target : sy.Source;
                string link = sy.Source == selected ? "Helps " : "From ";
                right.AddChild(FrontierPanel.Button(link + CraftRules.SkillName(defs,partner) + "  /  " +
                    SynergyText(sy,_sheet.SynergyBonus(sy)),false,() => SelectSkill(partner)));
            }
            right.AddChild(Styles.Gap(5));
            right.AddChild(FrontierPanel.Heading($"Level {chosen.Level}   /   " +
                (chosen.Level <= level ? "Unlocked" : $"{chosen.Cost-xp:N0} XP remaining")));
            if (spec != null)
                Copy(right,chosen.Reward,Styles.Amber,18);
            else if (chosen.Level > 1)
                Copy(right,Proficiency.Gain(defs,selected,chosen.Level) + " at this level",Styles.Amber,18);
            if (chosen.Level > level && (tracked != selected || target != chosen.Level))
                right.AddChild(FrontierPanel.Button($"Track level {chosen.Level} on HUD",true,() => {
                    tracked = selected;
                    target = chosen.Level;
                    OnTrack?.Invoke();
                    RefreshSelection();
                }));
            if (tracked != null)
                right.AddChild(FrontierPanel.Button($"Unpin   /   {CraftRules.SkillName(defs,tracked)} {target}",false,() => { Untrack(); RefreshSelection(); }));
            if (spec != null)
            {
                foreach (var recipe in chosen.Recipes)
                {
                    right.AddChild(FrontierPanel.Button("Plan " + recipe.Name + "  →",false,() => OpenRecipe?.Invoke(recipe)));
                    Copy(right,$"{WorkshopPlan.Where(recipe)}   /   {CraftRules.Requirements(defs,recipe)}",Ice,15);
                    Copy(right,defs.Item(Proficiency.Product(recipe))?.Desc + " Anyone can use it.",Paper,16);
                }
                TrainingRecipes(right,spec,chosen.Cost-xp);
                return;
            }
            if (chosen.Capacity > 0)
                Copy(right,$"Queue up to {chosen.Capacity} unfinished orders at the workbench and {chosen.Capacity} at the forge. This unlocks automatically.",Paper);
            if (selected == "marksmanship")
            {
                double seconds = _character.PrimaryWeapon?.ReloadTime ?? 0;
                if (seconds > 0)
                    Copy(right,$"Equipped weapon   /   {seconds * _sheet.ReloadFactor(defs):0.###} s now, {seconds * (1 - (chosen.Level - 1) * sk.Efficacy.PerLevel):0.###} s at level {chosen.Level}.",Paper);
            }
            if (chosen.Level > level && selected == "construction" && level == 1)
            {
                var bench = RecipeTree.RecipeFor(defs,"structure.bench");
                var chest = RecipeTree.RecipeFor(defs,"structure.chest");
                if (bench != null && chest != null)
                {
                    Copy(right,$"Train now   /   Workbench +{bench.XP} XP   •   Chest +{chest.XP} XP",Paper);
                    right.AddChild(FrontierPanel.Button("Plan a Workbench",false,() => OpenRecipe?.Invoke(bench)));
                }
            }
            if (chosen.Recipes.Count != 0 || chosen.Sources.Count != 0)
            {
                if (chosen.Recipes.Count != 0) Copy(right,"Select a recipe to plan it in the Handbook.",Styles.Dust,16);
                var scroll = new ScrollContainer { CustomMinimumSize = new(415,chosen.Recipes.Count + chosen.Sources.Count <= 2 ? 112 : 226), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
                right.AddChild(scroll);
                var rewards = Styles.Column(6);
                scroll.AddChild(Styles.Grow(rewards));
                foreach (var r in chosen.Recipes)
                {
                    var b = FrontierPanel.Button($"{r.Name}   /   {r.XP:N0} XP",false,() => OpenRecipe?.Invoke(r));
                    b.Alignment = HorizontalAlignment.Left;
                    b.TooltipText = WorkshopPlan.Where(r) + "   /   " + CraftRules.Requirements(defs,r);
                    if (r.Rank > 0) b.Text = $"{r.Name}   /   {CraftRules.SkillName(defs,r.Specialist)} {r.Rank}";
                    rewards.AddChild(b);
                }
                foreach (var source in chosen.Sources)
                    Copy(rewards,$"{source.Name}  /  {source.XP} XP per tool use\n{defs.ItemName(source.Tool)}" +
                        (source.Tool == "tool.drill.mk2" ? " required" : " recommended"),Paper);
            }
            else if (chosen.Capacity == 0)
                Copy(right,"Proficiency grows each level. This checkpoint shows your total bonus.",Styles.Dust);
        }
    }

    // The rail and branches inherit the row height when UI scaling changes.
    internal partial class SkillBranch : Control
    {
        internal bool First, Last, Earned, Active;
        public override void _Draw()
        {
            var center = new Vector2(15,Size.Y/2);
            var line = new Color("426072");
            var ink = Active ? Styles.Amber : Earned ? Styles.Shield : line;
            if (!First) DrawLine(new(15,0),center,Earned ? Styles.Shield : line,3);
            if (!Last) DrawLine(center,new(15,Size.Y),line,3);
            DrawLine(center,new(Size.X,center.Y),ink,2);
            DrawCircle(center,Active ? 11 : 8,new Color("081925"));
            DrawArc(center,Active ? 11 : 8,0,Mathf.Tau,32,ink,2,true);
            if (Active || Earned) DrawCircle(center,5,ink);
        }
    }


    /// <summary>XP drip at the right edge; LEVEL UP banner across the middle.</summary>
    public sealed class SkillsFeed
    {
        private const float DripSeconds = 2.2f;
        private const float BannerSeconds = 3.0f;
        private const int DripSlots = 5;

        private readonly Label[] _drips = new Label[DripSlots];
        private readonly PanelContainer _bannerBox;
        private readonly Label _bannerSub;

        public SkillsFeed(Control root)
        {
            var column = Styles.Column(2);
            column.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(column, Control.LayoutPreset.BottomRight, 28, 120); // above the ammo/credits box
            for (int i = 0; i < DripSlots; i++)
            {
                var l = Styles.Display_("", 14, Styles.Shield);
                l.HorizontalAlignment = HorizontalAlignment.Right;
                l.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
                l.Visible = false;
                column.AddChild(l);
                _drips[i] = l;
            }
            root.AddChild(column);

            _bannerBox = Styles.Panel(Styles.SkewRight);
            _bannerBox.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.PinAt(_bannerBox, 0.5f, 0.26f);
            Styles.SetPadding(_bannerBox, 14, 6, 14, 8);
            _bannerBox.Visible = false;
            var banner = Styles.Display_("LEVEL UP", 28, Styles.Amber);
            Styles.LetterSpacing(banner, 2);
            banner.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            _bannerSub = Styles.Display_("", 15, Styles.Cream);
            _bannerSub.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            Styles.Body(_bannerBox).AddChild(banner);
            Styles.Body(_bannerBox).AddChild(_bannerSub);
            root.AddChild(_bannerBox);
        }

        public void Tick(SkillSheet sheet, Defs defs, float now)
        {
            while (sheet.Drips.Count > 0 && now - sheet.Drips[0].At > DripSeconds) sheet.Drips.RemoveAt(0);
            int start = Mathf.Max(0, sheet.Drips.Count - DripSlots);
            for (int i = 0; i < DripSlots; i++)
            {
                int idx = start + i;
                var l = _drips[i];
                if (idx >= sheet.Drips.Count) { l.Visible = false; continue; }
                var d = sheet.Drips[idx];
                string name = defs.Skills?.Find(s => s.Id == d.Skill)?.Name ?? d.Skill;
                l.Text = $"+{d.XP} {name}";
                l.Visible = true;
                l.Modulate = new Color(1, 1, 1, 1f - Mathf.Clamp((now - d.At) / DripSeconds, 0f, 1f));
            }

            bool shout = now - sheet.LevelUpAt < BannerSeconds;
            _bannerBox.Visible = shout;
            if (shout)
            {
                string name = defs.Skills?.Find(s => s.Id == sheet.LevelUpSkill)?.Name ?? sheet.LevelUpSkill;
                _bannerSub.Text = $"{name.ToUpperInvariant()}  {sheet.LevelUpLevel}";
            }
        }
    }
}
