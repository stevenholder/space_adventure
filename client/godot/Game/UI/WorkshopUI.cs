using Godot;
using SpaceAdventure.Net;
using System;
using System.Linq;
using static SpaceAdventure.Game.UI.GameUI;

namespace SpaceAdventure.Game.UI;

internal static class WorkshopUI
{
    internal static string Source(Defs data,string id)
    {
        var recipe = RecipeTree.RecipeFor(data,id);
        if (recipe != null) return WorkshopPlan.Where(recipe);
        if (id == "mat.hide") return "Haven  /  Western herd";
        var node = data.Node(WorkshopPlan.Source(id));
        return node == null ? "Check player market" : $"{node.Name}  /  {WorkshopPlan.Area(id)}";
    }

    internal static string Status(CraftRules.Verdict v) => v.Ok ? "Ready" :
        v.MissingMaterials ? $"Missing {v.Inputs.Sum(i=>Math.Max(0,i.Want-i.Have))}" : "Locked";

    internal static void Ingredient(Control parent,Defs data,Icons icons,CraftRules.Need need,System.Action open = null)
    {
        var row = Styles.Row(12);
        parent.AddChild(row);
        row.AddChild(new ItemSlot { Defs=data,Icons=icons,Static=true,Locker=true,CellSize=44,Item=need.Item,Qty=1 });
        var name = Styles.Column(1);
        row.AddChild(Styles.Grow(name));
        Text(name,data.ItemName(need.Item),Paper,19,true);
        Text(name,Source(data,need.Item),Soft,16,true);
        Text(row,$"{need.Have} / {need.Want}",Paper,19);
        var state = Text(row,need.Short ? $"Need {need.Want-need.Have}" : "Enough",need.Short ? Short : Good);
        state.CustomMinimumSize = new(98,0);
        state.HorizontalAlignment = HorizontalAlignment.Right;
        if (open != null) row.AddChild(FrontierPanel.Button("Guide",false,open));
    }
}
