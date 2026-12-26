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
            : base(root, "Recipe tree", 1340, 0.08f, 0.5f, category:"W O R K S H O P    /    PLANNING")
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
            head.AddChild(FrontierPanel.Label($"{Recipe.Name}  ×{Tree.Need}".ToUpperInvariant(), 18, Styles.Rarity(defs.ItemRarity(Tree.Item))));
            bool locked = _skills != null && !CraftRules.Qualified(Recipe,_skills.Level);
            head.AddChild(FrontierPanel.Label($"{CraftRules.TierOf(Recipe)}  ·  {CraftRules.MadeAt(defs, Recipe)}", 18, Styles.Shield));
            head.AddChild(Styles.Grow(new Control()));
            head.AddChild(FrontierPanel.Label(CraftRules.Requirements(defs,Recipe), 18, locked ? Styles.Danger : Styles.Amber));
            body.AddChild(head);

            string missing = RecipeTree.MissingPath(defs, Tree);
            var miss = FrontierPanel.Label(missing == "" ? "you carry everything this needs" : missing, 18, missing == "" ? Styles.Good : Styles.Danger);
            miss.AutowrapMode = TextServer.AutowrapMode.Word;
            miss.CustomMinimumSize = new Vector2(1180, 0);
            body.AddChild(miss);
            body.AddChild(Styles.Gap(6));

            var scroll = new ScrollContainer { CustomMinimumSize=new(0,600) };
            var cols = new GridContainer { Columns = Math.Clamp(Tree.Inputs.Count,1,3) };
            cols.AddThemeConstantOverride("h_separation",10);
            cols.AddThemeConstantOverride("v_separation",10);
            float colW = 1260f / cols.Columns - 26;
            foreach (RecipeTree.Node input in Tree.Inputs)
            {
                var col = Styles.Column(2);
                col.CustomMinimumSize = new Vector2(colW, 0);
                col.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
                foreach (RecipeTree.Node node in RecipeTree.Flatten(input)) col.AddChild(NodeRow(defs, node, colW));
                var wrap = new PanelContainer();
                var sb = new StyleBoxFlat { BgColor = new Color("132638"), BorderColor = new Color(input.Short ? "a85e52" : "519b89"),
                    ContentMarginLeft = 6, ContentMarginRight = 6, ContentMarginTop = 6, ContentMarginBottom = 6 };
                sb.SetBorderWidthAll(2);
                wrap.AddThemeStyleboxOverride("panel", sb);
                wrap.SizeFlagsVertical = Control.SizeFlags.ShrinkBegin;
                wrap.AddChild(col);
                cols.AddChild(wrap);
            }
            scroll.AddChild(cols);
            body.AddChild(scroll);
            body.AddChild(Styles.Gap(6));
            WorkshopUI.Text(body,"Have / need counts all grades. Gather raw materials on Haven or buy them from players.    Esc    Back",WorkshopUI.Soft);
        }

        /// <summary>One node: indent, a dot, have/need, the name; under it the tier and where it is made.</summary>
        private static Control NodeRow(Defs defs, RecipeTree.Node node, float width)
        {
            int indent = Math.Max(0, node.Depth - 1) * 14;
            var row = Styles.Row(6);
            row.AddChild(new Control { CustomMinimumSize = new Vector2(indent, 0), MouseFilter = Control.MouseFilterEnum.Ignore });
            Color c = new Color(node.Short ? WorkshopUI.Short : WorkshopUI.Good);
            var dot = new ColorRect { Color = c, CustomMinimumSize = new Vector2(7, 7), SizeFlagsVertical = Control.SizeFlags.ShrinkCenter, MouseFilter = Control.MouseFilterEnum.Ignore };
            row.AddChild(dot);
            var text = Styles.Column(0);
            var top = Styles.Row(6);
            top.AddChild(FrontierPanel.Label($"{node.Have}/{node.Need}", 18, c));
            var name = FrontierPanel.Label(node.Name, 18, node.Depth <= 1 ? Styles.Cream : new Color(Styles.Cream, 0.9f));
            name.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            name.CustomMinimumSize = new Vector2(Math.Max(40, width - indent - 116), 0);
            top.AddChild(name);
            text.AddChild(top);
            string where = node.Raw ? WorkshopUI.Source(defs,node.Item) : $"{node.Tier}  ·  {CraftRules.StationName(defs, node.Station)}";
            WorkshopUI.Text(text,where,node.Raw ? WorkshopUI.Gold : WorkshopUI.Soft,17,true);
            row.AddChild(Styles.Grow(text));
            return row;
        }
    }
}
