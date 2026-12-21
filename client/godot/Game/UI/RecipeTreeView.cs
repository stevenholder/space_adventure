// Phase 33: the recipe tree panel. TREE on any craft row (the backpack's
// CRAFT tab, a station, a machine's picker) opens it on that recipe: the
// output on top, the first thing in the way in red, then one column per
// input, each its subtree down to the raws. Every node says have/need (the
// bag, any grade, each unit counted once across the tree), its tier and the
// station that makes it. Pure RecipeTree (Craft.cs) does the arithmetic.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public sealed class RecipeTreeView : ModalView
    {
        private readonly Character _character;
        private readonly SkillSheet _skills;

        /// <summary>The recipe on show, and how many runs of it.</summary>
        public RecipeDef Recipe { get; private set; }
        public int Qty = 1;
        /// <summary>The last tree drawn (the rig reads it back).</summary>
        public RecipeTree.Node Tree { get; private set; }

        public RecipeTreeView(Control root, Character character, SkillSheet skills)
            : base(root, "Recipe tree", 1240, 0.06f, 0.335f)
        {
            _character = character;
            _skills = skills;
        }

        public void ShowFor(RecipeDef r, int qty = 1)
        {
            Recipe = r;
            Qty = Math.Max(1, qty);
            Show(r != null);
        }

        private int Held(string item) => GradeRules.Held(_character.Inventory, item);

        protected override void Fill(VBoxContainer body)
        {
            Defs defs = _character.Defs;
            if (Recipe == null) { Line(body, "no recipe", Styles.Dust); return; }
            Tree = RecipeTree.Build(defs, Recipe, Qty, Held);
            SetTitle($"Recipe tree  ·  {Recipe.Name}");

            var head = Styles.Row(10);
            head.AddChild(Styles.Display_($"{Recipe.Name}  ×{Tree.Need}".ToUpperInvariant(), 18, Styles.Rarity(defs.ItemRarity(Tree.Item))));
            string skill = CraftRules.SkillOf(Recipe);
            bool locked = _skills != null && _skills.Level(skill) < Recipe.Level;
            head.AddChild(Styles.Display_($"{CraftRules.TierOf(Recipe)}  ·  {CraftRules.MadeAt(defs, Recipe)}", 13, Styles.Shield));
            head.AddChild(Styles.Grow(new Control()));
            head.AddChild(Styles.Display_(CraftRules.SkillLabel(CraftRules.SkillName(defs, skill), Recipe.Level), 13, locked ? Styles.Danger : Styles.Amber));
            body.AddChild(head);

            string missing = RecipeTree.MissingPath(defs, Tree);
            var miss = Styles.Display_(missing == "" ? "you carry everything this needs" : missing, 13, missing == "" ? Styles.Good : Styles.Danger);
            miss.AutowrapMode = TextServer.AutowrapMode.Word;
            miss.CustomMinimumSize = new Vector2(1180, 0);
            body.AddChild(miss);
            body.AddChild(Styles.Gap(6));

            var cols = Styles.Row(10);
            int n = Math.Max(1, Tree.Inputs.Count);
            float colW = (1190f - 10f * (n - 1)) / n;
            foreach (RecipeTree.Node input in Tree.Inputs)
            {
                var col = Styles.Column(2);
                col.CustomMinimumSize = new Vector2(colW, 0);
                col.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
                foreach (RecipeTree.Node node in RecipeTree.Flatten(input)) col.AddChild(NodeRow(defs, node, colW));
                var wrap = new PanelContainer();
                var sb = new StyleBoxFlat { BgColor = new Color(Styles.Steel, 0.6f), BorderColor = input.Short ? Styles.Danger : Styles.Good,
                    ContentMarginLeft = 6, ContentMarginRight = 6, ContentMarginTop = 6, ContentMarginBottom = 6 };
                sb.SetBorderWidthAll(2);
                wrap.AddThemeStyleboxOverride("panel", sb);
                wrap.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
                wrap.AddChild(col);
                cols.AddChild(wrap);
            }
            body.AddChild(cols);
            body.AddChild(Styles.Gap(6));
            Line(body, "have / need from your bag, any grade  ·  a node you hold enough of is not expanded  ·  raws are gathered or bought", Styles.Dust, 11);
        }

        /// <summary>One node: indent, a dot, have/need, the name; under it the tier and where it is made.</summary>
        private static Control NodeRow(Defs defs, RecipeTree.Node node, float width)
        {
            int indent = Math.Max(0, node.Depth - 1) * 14;
            var row = Styles.Row(6);
            row.AddChild(new Control { CustomMinimumSize = new Vector2(indent, 0), MouseFilter = Control.MouseFilterEnum.Ignore });
            Color c = node.Short ? Styles.Danger : Styles.Good;
            var dot = new ColorRect { Color = c, CustomMinimumSize = new Vector2(7, 7), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter, MouseFilter = Control.MouseFilterEnum.Ignore };
            row.AddChild(dot);
            var text = Styles.Column(0);
            var top = Styles.Row(6);
            top.AddChild(Styles.Display_($"{node.Have}/{node.Need}", 13, c));
            var name = Styles.Display_(node.Name, 13, node.Depth <= 1 ? Styles.Cream : new Color(Styles.Cream, 0.9f));
            name.ClipText = true;
            name.CustomMinimumSize = new Vector2(Math.Max(40, width - indent - 70), 0);
            top.AddChild(name);
            text.AddChild(top);
            string where = node.Raw ? "raw  ·  gathered" : $"{node.Tier}  ·  {CraftRules.StationName(defs, node.Station)}";
            text.AddChild(Styles.Display_(where, 10, node.Raw ? Styles.Amber : Styles.Dust));
            row.AddChild(text);
            return row;
        }
    }
}
