using System;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

// A shopping list for a target quantity in the bag. Spend both inventory and
// batch leftovers once across the whole project. Never assume a bonus roll.
internal sealed class WorkshopPlan
{
    internal static string Area(string id) => id switch
    {
        "mat.scrap" => "Salvage Yard",
        "mat.sulfur" or "mat.silica" => "South Common",
        "mat.ice" or "mat.resin" => "Beyond the east gate",
        "mat.hide" => "Western herd",
        _ => "West mine"
    };
    internal static bool StarterRecipe(RecipeDef r) => r.Level <= 1 &&
        !(r.Station == "forge" && r.Output.Item is "mat.ingot.copper" or "mat.wiring" or "mat.focus");

    internal static string Source(string item) => item switch
    {
        "mat.scrap" => "node.wreck",
        "mat.hide" => "",
        _ when item.StartsWith("mat.") => "node." + item.Substring(4),
        _ => ""
    };

    internal static string Where(RecipeDef r) => r.Station switch
    {
        "hand" => "Craft by hand",
        "bench" when StarterRecipe(r) => "Field Workbench or Workbench",
        "forge" when StarterRecipe(r) => "Kiln or Forge",
        "bench" => "Workbench",
        "forge" => "Forge",
        "assembler" => "Assembler",
        "dock" => "Dock",
        _ => r.Station
    };

    internal readonly Dictionary<string,int> Gather = new();
    internal readonly List<(RecipeDef recipe,int runs)> Steps = new();
    internal readonly int Target, Have;
    internal string SourceItem;
    internal RecipeDef Next;
    internal int Runs;
    internal string Collect;

    internal WorkshopPlan(Defs defs, string item, RecipeDef recipe, int target,
        Func<string,int> held, Func<string,BenchOrder> table = null)
    {
        Target = target;
        Have = held(item);
        var stock = new Dictionary<string,int>();
        var waiting = new Dictionary<string,int>();
        foreach (string station in new[] { "bench", "forge" })
        {
            if (table?.Invoke(station) is not { } tray) continue;
            foreach (var order in tray.All())
            {
                var row = defs.Recipes.Find(r => r.Id == order.Recipe);
                if (row != null) waiting[row.Id] = waiting.GetValueOrDefault(row.Id) + order.Units * row.Output.Qty;
            }
        }

        void Need(string id, RecipeDef row, int count)
        {
            if (!stock.TryGetValue(id, out int left)) left = held(id);
            stock[id] = Math.Max(0, left - count);
            count -= left;
            if (count <= 0) return;
            if (row == null)
            {
                Gather[id] = Gather.GetValueOrDefault(id) + count;
                if (Next == null && Collect == null) SourceItem ??= id;
                return;
            }
            int queued = Math.Min(count, waiting.GetValueOrDefault(row.Id));
            if (queued > 0)
            {
                waiting[row.Id] -= queued;
                if (Next == null && SourceItem == null) Collect ??= row.Name + " at the " + row.Station;
                count -= queued;
                if (count == 0) return;
            }
            int size = Math.Max(1, row.Output.Qty);
            int runs = (count + size - 1) / size;
            stock[id] = runs * size - count;
            foreach (var part in row.Inputs)
                Need(part.Item, RecipeTree.RecipeFor(defs, part.Item), part.Qty * runs);
            Steps.Add((row, runs));
            if (Next == null && SourceItem == null && Collect == null) { Next = row; Runs = runs; }
        }
        Need(item, recipe, target);
    }
}
