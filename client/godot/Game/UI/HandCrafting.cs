using System;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

public sealed partial class CraftList
{
    private string _query = "";

    internal void Workshop(VBoxContainer body, Action<string,int> guide)
    {
        var data = _character.Defs;
        var controls = Styles.Row(8);
        body.AddChild(controls);
        var search = new LineEdit { Text=_query,PlaceholderText="Find a recipe or ingredient",MaxLength=60 };
        WorkshopUI.Search(search);
        controls.AddChild(Styles.Grow(search));
        var tabs = Styles.Row(8);
        controls.AddChild(tabs);
        var split = Styles.Row(14);
        body.AddChild(split);
        var list = Styles.Column(6);
        list.CustomMinimumSize = new(408,0);
        split.AddChild(list);
        var totals = WorkshopUI.Text(list,"",WorkshopUI.Ice);
        var scroll = new ScrollContainer { CustomMinimumSize=new(408,598),HorizontalScrollMode=ScrollContainer.ScrollMode.Disabled };
        list.AddChild(scroll);
        var names = Styles.Column(5);
        scroll.AddChild(Styles.Grow(names));
        var detail = WorkshopUI.Card(split,16);
        void Clear(Control container)
        {
            foreach (Node child in container.GetChildren()) { container.RemoveChild(child); child.QueueFree(); }
        }
        void Draw(bool reset = false)
        {
            int position = reset ? 0 : scroll.ScrollVertical;
            Clear(tabs); Clear(names); Clear(detail);
            void Toggle(string label,bool active,System.Action change) =>
                tabs.AddChild(FrontierPanel.Button(label,active,()=> { change(); Draw(true); }));
            Toggle("By hand",!ShowAll,()=>ShowAll=false);
            Toggle("All stations",ShowAll,()=>ShowAll=true);
            Toggle("Ready only",_readyOnly,()=>_readyOnly=!_readyOnly);
            WorkshopUI.Text(tabs,"   Spend grade",WorkshopUI.Soft,17);
            Toggle("Lowest",Pick!="high",()=>Pick="low");
            Toggle("Highest",Pick=="high",()=>Pick="high");

            var recipes = data.Recipes.Where(r=>ShowAll || CraftRules.StationOf(r)=="hand")
                .Where(r=> (r.Name+" "+WorkshopPlan.Where(r)+" "+string.Join(" ",r.Inputs.Select(i=>data.ItemName(i.Item))))
                    .Contains(_query.Trim(),StringComparison.OrdinalIgnoreCase)).ToList();
            bool Ready(RecipeDef r) => Verdict(r).Ok;
            var rows = CraftRules.Ranked(recipes.OrderByDescending(r=>r.Output.Item=="structure.fieldbench").ToList(),
                Ready,r=>CraftRules.Qualified(r,_skills.Level));
            int ready = rows.Count(Ready);
            totals.Text = $"{ready} ready   /   {rows.Count} recipes" + (ShowAll ? "   ·   at their station" : "   ·   by hand");
            if (_readyOnly) rows.RemoveAll(r=>!Ready(r));
            var recipe = rows.Find(r=>r.Id==_selection) ?? rows.FirstOrDefault();
            if (recipe == null)
            {
                WorkshopUI.Text(detail,"No matching recipes",WorkshopUI.Paper,24);
                WorkshopUI.Text(detail,"Clear the search and Ready only filter to see missing materials and unlocks.",WorkshopUI.Soft,19,true);
                detail.AddChild(FrontierPanel.Button("Show recipes",true,()=> { _readyOnly=false; _query=search.Text=""; Draw(true); }));
                return;
            }
            _selection = recipe.Id;
            foreach (var r in rows)
            {
                var entry = WorkshopUI.Entry(r.Name,WorkshopUI.Status(Verdict(r)),r==recipe,()=> {
                    _selection=r.Id; Draw();
                },_icons?.Get(Proficiency.Product(r)));
                names.AddChild(entry);
            }
            scroll.SetDeferred(ScrollContainer.PropertyName.ScrollVertical,position);

            var check = Verdict(recipe);
            int qty = QtyOf(recipe.Id);
            bool hand = CraftRules.StationOf(recipe)=="hand";
            string output = string.IsNullOrEmpty(recipe.Output.Vehicle) ?
                Defs.DisplayId(recipe.Output.Item,recipe.Output.Skin) : recipe.Output.Vehicle;
            var header = Styles.Row(14);
            detail.AddChild(header);
            header.AddChild(new ItemSlot { Defs=data, Icons=_icons, Item=output, Qty=qty*recipe.Output.Qty, CellSize=78, Static=true, Locker=true });
            var title = Styles.Column(4);
            header.AddChild(Styles.Grow(title));
            WorkshopUI.Text(title,recipe.Name,WorkshopUI.Paper,26,true);
            WorkshopUI.Text(title,CraftRules.Requirements(data,recipe),WorkshopUI.Ice,18,true);
            var summary = Styles.Row(8);
            detail.AddChild(summary);
            WorkshopUI.Tile(summary,"Output",$"× {recipe.Output.Qty*qty}",WorkshopUI.Good);
            WorkshopUI.Tile(summary,"Base time",CraftRules.Seconds(recipe.Seconds*qty));
            WorkshopUI.Tile(summary,"Skill XP",$"+{recipe.XP*qty}",WorkshopUI.Gold);
            WorkshopUI.Tile(summary,"Made at",WorkshopPlan.Where(recipe),WorkshopUI.Ice);
            var desc = data.Vehicle(recipe.Output.Vehicle)?.Desc ?? data.Item(recipe.Output.Item)?.Desc;
            if (!string.IsNullOrEmpty(desc)) WorkshopUI.Text(detail,desc,WorkshopUI.Soft,18,true).MaxLinesVisible=2;
            detail.AddChild(FrontierPanel.Heading("Materials    /    Have vs need"));
            var materials = new ScrollContainer { CustomMinimumSize=new(0,182),HorizontalScrollMode=ScrollContainer.ScrollMode.Disabled,
                SizeFlagsVertical=Control.SizeFlags.ExpandFill };
            detail.AddChild(materials);
            var lines = Styles.Column(8);
            materials.AddChild(Styles.Grow(lines));
            foreach (var need in check.Inputs.OrderByDescending(n=>n.Short))
            {
                var ingredient = RecipeTree.RecipeFor(data,need.Item);
                int size = Math.Max(1,ingredient?.Output.Qty ?? 1);
                WorkshopUI.Ingredient(lines,data,_icons,need,()=>guide(need.Item,(need.Want+size-1)/size));
            }
            string note = !check.Ok ? check.MissingMaterials ? "Open a material guide or pin the project in the handbook." : check.Reason :
                !hand ? "Ingredients ready. Visit " + WorkshopPlan.Where(recipe) + " to produce this." :
                CraftRules.WeightNote(data,recipe,qty,_character.Gear.Kg,_character.Gear.Cap);
            WorkshopUI.Text(detail,note.Length==0 ? "Ready to craft by hand" : note,check.Ok ? WorkshopUI.Good : WorkshopUI.Gold,18,true);

            var actions = Styles.Row(8);
            detail.AddChild(actions);
            void Quantity(string label,int n)
            {
                var btn = FrontierPanel.Button(label,false,()=> {
                    SetQty(recipe.Id,n);
                    if (!Ready(recipe)) _readyOnly=false;
                    Draw();
                });
                btn.Disabled = n<1 || n>CraftRules.MaxQty || n==qty;
                actions.AddChild(btn);
            }
            Quantity("−",qty-1);
            WorkshopUI.Text(actions,qty==1 ? "1 batch" : $"{qty} batches");
            Quantity("+",qty+1);
            Quantity("Max",Math.Min(CraftRules.MaxQty,recipe.Inputs.Select(i=>Held(i.Item)/Math.Max(1,i.Qty)).DefaultIfEmpty(1).Min()));
            actions.AddChild(Styles.Grow(new Control()));
            if (OnTree != null) actions.AddChild(FrontierPanel.Button("Recipe tree",false,()=>OnTree(recipe)));
            actions.AddChild(FrontierPanel.Button("Handbook",!hand,()=>guide(output,qty)));
            if (hand)
            {
                var make = FrontierPanel.Button($"Craft × {qty*recipe.Output.Qty}",true,()=>Press(0,recipe.Id,out _));
                make.Disabled = !check.Ok;
                actions.AddChild(make);
            }
        }
        search.TextChanged += text=> { _query=text; Draw(true); };
        Draw();
    }
}
