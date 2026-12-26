using System;
using System.Collections.Generic;
using System.Linq;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

// The tree shows the server's real gates. A proficiency checkpoint describes
// the cumulative benefit at that level, never a new requirement to use gear.
internal static class Proficiency
{
    internal static readonly int[] CapacityLevels = { 15, 30, 50, 75, 99 };
    internal static int WorkshopLimit(int level) => 5 + CapacityLevels.Count(n => n <= level);

    internal sealed class Milestone
    {
        internal int Level;
        internal readonly List<RecipeDef> Recipes = new();
        internal readonly List<NodeDef> Sources = new();
        internal int Capacity;
        internal long Cost => SkillCurve.PointsForLevel(Level);
        internal bool Unlock => Recipes.Count + Sources.Count + Capacity > 0;
        internal string Summary
        {
            get
            {
                if (Capacity > 0) return $"Workshop queue   /   {Capacity} orders";
                int count = Recipes.Count + Sources.Count;
                if (count == 0) return Level == 99 ? "Maximum proficiency" : "Proficiency";
                string first = Recipes.FirstOrDefault()?.Name ?? Sources[0].Name;
                return count == 1 ? first : $"{first}   +{count-1}";
            }
        }
    }

    internal static List<Milestone> Tree(Defs defs, string skill)
    {
        var byLevel = new SortedDictionary<int,Milestone>();
        Milestone At(int level)
        {
            if (!byLevel.TryGetValue(level, out var node))
                byLevel[level] = node = new Milestone { Level = level };
            return node;
        }
        At(1);
        foreach (var r in defs.Recipes ?? new())
            if (r.Skill == skill) At(r.Level).Recipes.Add(r);
        foreach (var source in defs.Nodes ?? new())
            if (source.Skill == skill) At(source.Level).Sources.Add(source);
        foreach (int level in CapacityLevels)
        {
            var node = At(level);
            if (skill == "construction") node.Capacity = WorkshopLimit(level);
        }
        if (!byLevel.Keys.Any(level => level > 1 && level < 15)) At(5);
        return byLevel.Values.ToList();
    }

    internal static int Focus(List<Milestone> tree, int level) =>
        (tree.Find(n => n.Level > level && n.Unlock) ?? tree.Find(n => n.Level > level) ?? tree[^1]).Level;

    internal static string Gain(Defs defs, string skill, int level)
    {
        var efficacy = defs.Skills?.Find(s => s.Id == skill)?.Efficacy;
        if (efficacy == null) return "";
        return SkillsView.EfficacyText(efficacy.Kind, (level - 1) * efficacy.PerLevel);
    }
}
