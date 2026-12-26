using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

internal sealed class CraftingHandbook
{
    private readonly Character player;
    private readonly SkillSheet skills;
    private readonly Func<string,BenchOrder> table;
    private readonly Action<RecipeDef,int> openHand;
    private readonly Func<bool> delivering;
    private Defs Data => player.Defs;
    private string selected = "structure.fieldbench", query = "", category = "Start";
    private int batches = 1;
    private readonly Stack<(string item,int runs)> history = new();
    private string pinned;
    private int goal;
    private static readonly string[] Starter = {
        "structure.fieldbench", "structure.kiln", "tool.drill.crude", "ammo.cell",
        "structure.bench", "structure.chest", "structure.forge", "weapon.sidearm"
    };

    internal CraftingHandbook(Character player, SkillSheet skills, Func<string,BenchOrder> table,
        Action<RecipeDef,int> openHand, Func<bool> delivering)
    {
        this.player = player;
        this.skills = skills;
        this.table = table;
        this.openHand = openHand;
        this.delivering = delivering;
    }

    private RecipeDef Recipe(string id) => Data.Recipes.Find(r => Output(r) == id);
    private static string Output(RecipeDef r) => !string.IsNullOrEmpty(r.Output.Vehicle)
        ? r.Output.Vehicle : Defs.DisplayId(r.Output.Item, r.Output.Skin);
    private string Name(string id) => Recipe(id)?.Name ?? Data.ItemName(id);
    private int Held(string id) => player.Inventory?.Where(s => s.Display == id).Sum(s => s.IsInstance ? 1 : s.qty) ?? 0;
    private WorkshopPlan Plan(string id, int target) => new(Data,id,Recipe(id),target,Held,table);
    internal Icons Icons;
    private static string Area(string id) => WorkshopPlan.Area(id);
    private string Skill(string id, int level) => $"{CraftRules.SkillName(Data,id)} {skills.Level(id)} / {level}";
    private string SourceName(string id) => id == "mat.hide" ? "Wildlife" : Data.Node(WorkshopPlan.Source(id))?.Name ?? "Gather";

    private RecipeDef MissingSpecialist(WorkshopPlan plan) =>
        plan.Steps.Find(step => step.recipe.Rank > 0 && skills.Level(step.recipe.Specialist) < step.recipe.Rank).recipe;

    private string Advice(string id, WorkshopPlan p)
    {
        if (p.Have >= p.Target) return id switch
        {
            "structure.fieldbench" => "Place your bench, then make a Kiln there",
            "structure.kiln" => "Place the Kiln, then make Cell Powder",
            "structure.bench" => "Place it, then build storage and a Forge",
            "ammo.cell" => "Cells ready • Build a Workbench or load your weapon",
            _ when Data.Item(id)?.Kind == "structure" => "Select it in your bag and choose Place",
            _ => "Target reached • Choose another project"
        };
        if (p.Collect != null) return "Take " + p.Collect + " when ready";
        if (MissingSpecialist(p) is { } locked)
            return $"Trade for {locked.Name} or train {CraftRules.SkillName(Data,locked.Specialist)} to {locked.Rank}.";
        if (p.SourceItem is string raw)
        {
            if (raw == "mat.scrap" && delivering() && player.Count(raw) < 10 + p.Gather[raw])
                return player.Count(raw) < 10 ? "Gather 10 Scrap at the Salvage Yard for Vex" : "Deliver 10 Scrap to Vex or Oru first";
            if (raw == "mat.ore.copper" && skills.Level("mining") < 10)
                return "Mine Iron to reach Mining 10 for Copper";
            return $"Get {p.Gather[raw]} {Name(raw)} • {WorkshopUI.Source(Data,raw)}";
        }
        var r = p.Next;
        if (r == null) return "Check your bag";
        if (skills.Level(r.Skill) < r.Level)
            return $"Train {CraftRules.SkillName(Data,r.Skill)} to {r.Level} • " + (r.Skill switch
            {
                "construction" => "Build chests",
                "engineering" => "Make Frames",
                "chemistry" => "Make Cell Powder",
                "smithing" => "Smelt Iron",
                _ => "Try lower-level recipes"
            });
        return $"Make {r.Name} ×{p.Runs * r.Output.Qty} • {WorkshopPlan.Where(r)}";
    }

    internal void SelectRecipe(RecipeDef recipe)
    {
        SelectItem(Output(recipe));
    }

    internal void SelectItem(string item,int runs = 1)
    {
        history.Clear();
        selected = item;
        query = "";
        category = "All";
        batches = Math.Clamp(runs,1,100);
    }

    internal void Placed(string id)
    {
        if (pinned != id || goal != 1) return;
        pinned = id switch
        {
            "structure.fieldbench" => "structure.kiln",
            "structure.kiln" => "ammo.cell",
            _ => null
        };
        if (pinned == null) return;
        selected = pinned;
        batches = 1;
        goal = Recipe(pinned).Output.Qty;
    }

    internal System.Action OnTrack;
    internal void Untrack() { pinned = null; NodeId = ""; }
    internal bool Tracking => pinned != null;
    internal string NodeId { get; private set; }
    internal FrontierHud.SurfaceGoal Goal()
    {
        var p = Plan(pinned, goal);
        NodeId = p.SourceItem == null || MissingSpecialist(p) != null ? "" : WorkshopPlan.Source(p.SourceItem);
        return new(Name(pinned), Advice(pinned,p), NodeId != "" ? $"[{Binds.Name(Binds.Of("map"))}] Local map   /   {Area(p.SourceItem)} on Haven" : $"[{Binds.Name(Binds.Of("bags"))}] Backpack   /   Handbook", Math.Min(p.Have,goal),goal,"C R A F T I N G");
    }

    internal void Fill(VBoxContainer body)
    {
        var top = Styles.Row(6);
        body.AddChild(top);
        var search = new LineEdit { PlaceholderText = "Search items, ingredients, skills or stations", Text = query };
        WorkshopUI.Search(search);
        top.AddChild(Styles.Grow(search));
        var tabs = Styles.Row(5);
        body.AddChild(tabs);
        var split = Styles.Row(16);
        body.AddChild(split);
        var left = Styles.Column(4);
        var scroll = new ScrollContainer { CustomMinimumSize = new(391,614), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        split.AddChild(scroll);
        scroll.AddChild(Styles.Grow(left));
        var reading = new ScrollContainer { CustomMinimumSize = new(532,614), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        split.AddChild(Styles.Grow(reading));
        var detail = WorkshopUI.Card(reading);

        static void Clear(Control parent)
        {
            foreach (Godot.Node child in parent.GetChildren()) { parent.RemoveChild(child); child.QueueFree(); }
        }
        void Choose(string id,int runs = 1)
        {
            if (selected != null && selected != id) history.Push((selected,batches));
            selected = id;
            batches = Math.Clamp(runs,1,100);
            Draw();
        }
        void Draw()
        {
            reading.ScrollVertical = 0;
            Clear(tabs); Clear(left); Clear(detail);
            foreach (var tab in new[] { "Start","All","Ready ×1","Materials","Stations","Gear","Vehicles" })
                tabs.AddChild(FrontierPanel.Button(tab,category == tab,() => {
                    history.Clear();
                    search.Text = ""; query = ""; category = tab; selected = null; batches = 1; Draw(); scroll.ScrollVertical = 0;
                }));
            if (history.Count > 0)
                tabs.AddChild(FrontierPanel.Button("← Back",false,()=> { (selected,batches) = history.Pop(); Draw(); }));
            if (Tracking) tabs.AddChild(FrontierPanel.Button("My project",false,() => {
                search.Text = ""; query = ""; category = "All";
                selected = pinned; batches = goal / Math.Max(1,Recipe(pinned)?.Output.Qty ?? 1); Draw();
            }));
            CraftRules.Verdict Check(RecipeDef recipe) => CraftRules.Check(recipe,1,player.Count,skills.Level,id => CraftRules.SkillName(Data,id));
            var ids = Data.Recipes.Select(Output).Concat(Data.Items.Values.Where(i => i.Tier == "raw").Select(i => i.Id));
            bool Match(string id)
            {
                var r = Recipe(id);
                var item = Data.Item(id);
                if (query.Length > 0)
                {
                    var words = Name(id) + " " + (r == null ? SourceName(id) :
                        WorkshopPlan.Where(r) + " " + r.Skill + " " + string.Join(" ",r.Inputs.Select(i => Data.ItemName(i.Item))));
                    if (r != null)
                        foreach (var skill in Data.Skills ?? new())
                            if (skill.Specialization?.Items.Contains(Proficiency.Product(r)) == true)
                                words += " " + skill.Name;
                    return words.Contains(query,StringComparison.OrdinalIgnoreCase);
                }
                return category switch
                {
                    "Ready ×1" => r != null && Check(r).Ok,
                    "Materials" => item?.Tier is "raw" or "refined" or "part" or "component",
                    "Stations" => item?.Kind == "structure",
                    "Vehicles" => !string.IsNullOrEmpty(r?.Output.Vehicle),
                    "Gear" => item != null && item.Kind != "structure" && r?.Tier == "final",
                    _ => true
                };
            }
            var rows = category == "Start" && query == "" ? Starter.Where(i => Recipe(i) != null).ToList()
                : ids.Where(Match).OrderBy(Name).ToList();
            if (rows.Count == 0) WorkshopUI.Text(left,"No matches",WorkshopUI.Soft);
            if (selected == null || (Recipe(selected) == null && Data.Item(selected) == null)) selected = rows.FirstOrDefault();
            Button current = null;
            foreach (string id in rows)
            {
                string state = "Gather";
                if (Recipe(id) is {} recipe)
                {
                    var verdict = Check(recipe);
                    // The handbook allows larger goals than a single craft command.
                    if (id == selected && batches > 1 && (verdict.Ok || verdict.MissingMaterials))
                    {
                        int shortfall = recipe.Inputs.Sum(i=>Math.Max(0,i.Qty*batches-player.Count(i.Item)));
                        state = shortfall > 0 ? $"Missing {shortfall}" : "Ready";
                    }
                    else state = WorkshopUI.Status(verdict);
                }
                var entry = WorkshopUI.Entry(Name(id),state,selected == id,() => Choose(id),Icons?.Get(id));
                left.AddChild(entry);
                if (selected == id) current = entry;
            }
            if (current != null && scroll.IsInsideTree())
                Callable.From(() => {
                    if (GodotObject.IsInstanceValid(scroll) && scroll.IsInsideTree() &&
                        GodotObject.IsInstanceValid(current) && scroll.IsAncestorOf(current))
                        scroll.EnsureControlVisible(current);
                }).CallDeferred();
            void Line(string text, Color color)
            {
                var l = FrontierPanel.Label(text,19,color);
                l.AutowrapMode = TextServer.AutowrapMode.WordSmart;
                detail.AddChild(l);
            }
            void Link(string id, string prefix = "") =>
                detail.AddChild(FrontierPanel.Button(prefix + Name(id),false,() => Choose(id)));
            if (selected == null)
            {
                Line("Try a shorter name, a material such as Scrap or a skill such as Engineering.",Styles.Cream);
                return;
            }
            var row = Recipe(selected);
            int amount = batches * Math.Max(1,row?.Output.Qty ?? 1);
            var plan = Plan(selected,amount);
            var heading = Styles.Row(12);
            detail.AddChild(heading);
            if (Icons != null) heading.AddChild(new ItemSlot { Defs=Data,Icons=Icons,Static=true,Locker=true,CellSize=62,Item=selected,Qty=1 });
            Styles.Grow(WorkshopUI.Text(heading,Name(selected),WorkshopUI.Paper,25,true));
            var actions = Styles.Row(6);
            heading.AddChild(actions);
            actions.AddChild(FrontierPanel.Button("−",false,() => { batches = Math.Max(1,batches-1); Draw(); }));
            actions.AddChild(FrontierPanel.Label($"Goal {amount}  /  Bag {plan.Have}",16,Styles.Cream));
            actions.AddChild(FrontierPanel.Button("+",false,() => { batches = Math.Min(100,batches+1); Draw(); }));
            bool tracked = pinned == selected && goal == amount;
            actions.AddChild(FrontierPanel.Button(tracked ? "Unpin" : "Pin to HUD",true,() => {
                pinned = tracked ? null : selected;
                if (!tracked) OnTrack?.Invoke();
                goal = amount; NodeId = ""; Draw();
            }));
            var next = WorkshopUI.Card(detail,12,WorkshopUI.Gold);
            WorkshopUI.Text(next,"NEXT STEP    /    " + Advice(selected,plan),WorkshopUI.Gold,19,true);
            if (row != null)
            {
                var summary = Styles.Row(8);
                detail.AddChild(summary);
                WorkshopUI.Tile(summary,"Made at",WorkshopPlan.Where(row),WorkshopUI.Ice);
                WorkshopUI.Tile(summary,"Batches",batches.ToString());
                WorkshopUI.Tile(summary,"Base time",CraftRules.Seconds(row.Seconds*batches));
                WorkshopUI.Tile(summary,"Skill XP",$"+{row.XP*batches}",WorkshopUI.Good);
                detail.AddChild(FrontierPanel.Heading("Full recipe    /    Have vs need    •    Select Guide for sources"));
                foreach (var input in row.Inputs)
                {
                    var need = new CraftRules.Need { Item=input.Item,Have=player.Count(input.Item),Want=input.Qty*batches };
                    int size = Math.Max(1,Recipe(input.Item)?.Output.Qty ?? 1);
                    WorkshopUI.Ingredient(detail,Data,Icons,need,()=>Choose(input.Item,(need.Want+size-1)/size));
                }
                if (plan.Gather.Count > 0 && plan.Steps.Count > 1)
                {
                    detail.AddChild(FrontierPanel.Heading("Raw materials still needed for this goal"));
                    foreach (var (id,count) in plan.Gather)
                        detail.AddChild(FrontierPanel.Button($"{count} more {Name(id)}    /    {WorkshopUI.Source(Data,id)}",false,()=>Choose(id,Held(id)+count)));
                }
            }
            if (MissingSpecialist(plan) == null && plan.Next is { Station: "hand" } hand)
                detail.AddChild(FrontierPanel.Button($"Open hand crafting  /  {hand.Name}   × {Math.Min(plan.Runs,CraftRules.MaxQty)} batches",false,() => openHand(hand,plan.Runs)));
            if (selected == "structure.fieldbench")
                Line("Gather Scrap by hand at the red-striped wrecks in Haven Port’s Salvage Yard. Craft the bench, then select it in your bag and choose Place on flat ground beyond the south gate. Building requires an account.",Styles.Cream);
            if (selected == "structure.kiln")
                Line("Use your Field Workbench, queue the Kiln and take it when ready. Place it nearby. Refine Sulfur and Carbon here for your first Energy Cells.",Styles.Cream);
            if (row == null)
            {
                var node = Data.Node(WorkshopPlan.Source(selected));
                if (node != null)
                {
                    Line($"Haven Port  /  {Area(selected)}  /  {node.Name}  •  {Skill(node.Skill,node.Level)}",Styles.Shield);
                    Line(Data.ItemName(node.Tool) + (node.Tool == "tool.drill.mk2" ? " required." : " speeds up gathering. Bare hands work too."),Styles.Cream);
                    Line($"Pin this material to mark a nearby available source on the map. A depleted site refills in {node.Respawn:0} seconds.",Styles.Dust);
                    if (Recipe(node.Tool) != null) Link(node.Tool,"Tool  /  ");
                }
                else Line("Hunt wildlife near the western herd on Haven. Check the loot for Hide.",Styles.Cream);
            }
            else
            {
                Line($"{WorkshopPlan.Where(row)}  •  {Skill(row.Skill,row.Level)} (current / required)",Styles.Shield);
                Line($"Each batch makes {row.Output.Qty}. Ready ×1 filters for recipes you can make once at the listed station.",Styles.Dust);
                string product = Proficiency.Product(row);
                if (row.Rank > 0)
                {
                    Line($"To make   /   {Skill(row.Specialist,row.Rank)}   •   No skill required to use",skills.Level(row.Specialist) < row.Rank ? Styles.Amber : Styles.Shield);
                    Line(Data.Item(product)?.Desc ?? "",Styles.Cream);
                }
                if (Data.Vehicle(product) is { } vehicle)
                    Line(vehicle.Desc,Styles.Cream);
                var trade = Proficiency.Branch(Data,"industry",product);
                if (trade != null)
                    Line($"+{row.XP} {trade.Name} XP per batch   /   {Proficiency.Effect(trade.Specialization,trade.Specialization.At(skills.Level(trade.Id)))}",Styles.Shield);
                var weapon = Proficiency.Branch(Data,"weapon",product);
                if (weapon != null)
                    Line($"{weapon.Name}   /   Hit NPCs with this weapon to improve repairs.",Styles.Dust);
                if (selected == "ammo.cell")
                    Line("Refine Sulfur and Carbon into Cell Powder. Turn 3 Scrap into Sorted Parts by hand. Combine them by hand to make 30 cells.",Styles.Cream);
                if (row.Station is "bench" or "forge")
                    Line("Queue the order, then take it when ready. Haven Port’s Foundry has public stations.",Styles.Dust);
                if (skills.Level(row.Skill) < row.Level)
                    Line($"Locked until {CraftRules.SkillName(Data,row.Skill)} {row.Level}. Train by making lower-level items in this skill.",Styles.Amber);
                if (Data.Item(selected) is { Kind: "structure" } building)
                {
                    Line(building.Desc,Styles.Cream);
                    Line($"Carry weight  /  {building.Weight:0.#} kg each",Styles.Dust);
                }
                if (plan.Steps.Count > 1)
                {
                    detail.AddChild(FrontierPanel.Heading("Make in order   /   batches"));
                    foreach (var step in plan.Steps) Link(Output(step.recipe),$"{step.runs} ×   ");
                }
                string station = row.Station switch
                {
                    "bench" when WorkshopPlan.StarterRecipe(row) => "structure.fieldbench",
                    "forge" when WorkshopPlan.StarterRecipe(row) => "structure.kiln",
                    "bench" => "structure.bench",
                    "forge" => "structure.forge",
                    "assembler" => "structure.assembler",
                    "dock" => "site.dock",
                    _ => null
                };
                if (station != null) Link(station,"Build station  /  ");
                if (Data.Item(selected)?.Site is { } site)
                {
                    detail.AddChild(FrontierPanel.Heading("After placement   /   per site"));
                    foreach (var cost in site.Bill) Link(cost.Item,$"{cost.Qty} ×   ");
                }
            }
            if (Data.Item(selected) is { Kind: "structure" } tool && tool.Station is "bench" or "forge")
            {
                bool starter = selected is "structure.kiln" or "structure.fieldbench";
                detail.AddChild(FrontierPanel.Heading("Can make here"));
                foreach (var product in Data.Recipes.Where(r => r.Station == tool.Station && (!starter || WorkshopPlan.StarterRecipe(r))).OrderBy(r => r.Level))
                    Link(Output(product),$"{CraftRules.SkillName(Data,product.Skill)} {product.Level}   /   ");
            }
            if (MachineRules.IsMachine(Data,selected) || selected == "site.dock")
            {
                detail.AddChild(FrontierPanel.Heading("Can make here"));
                var products = selected == "site.dock" ? Data.Recipes.FindAll(r => r.Station == "dock") : MachineRules.Served(Data,selected);
                foreach (var product in products.OrderBy(r => r.Level))
                    Link(Output(product),$"{CraftRules.SkillName(Data,product.Skill)} {product.Level}   /   ");
            }
            var uses = Data.Recipes.Where(r => r.Inputs.Exists(i => i.Item == selected)).ToList();
            if (uses.Count > 0) detail.AddChild(FrontierPanel.Heading("Used in"));
            foreach (var use in uses) Link(Output(use));
        }
        search.TextChanged += text => {
            history.Clear();
            query = text.Trim(); category = "All"; selected = null; batches = 1; scroll.ScrollVertical = 0; Draw();
        };
        Draw();
    }
}
