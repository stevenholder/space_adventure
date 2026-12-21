using System;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    // Plan one drill from the server's recipes. No auto-craft or quantity changes.
    public readonly record struct DrillGuide(int Parts, int Scrap, int Reserve, bool Owned, bool Equipped)
    {
        public bool Ready => Scrap == 0;
        public string Next => Equipped ? "" : Owned ? "Bag · right-click drill to equip TOOL"
            : Scrap > 0 ? $"Gather {Scrap} more scrap for the drill"
            : Parts > 0 ? $"Sorted Parts ×{Parts} · keep {Reserve} scrap for drill"
            : "Craft Crude Drill ×1";

        public static DrillGuide? Plan(List<RecipeDef> recipes, Func<string,int> count, bool equipped)
        {
            var drill = recipes?.Find(r => r.Id == "recipe.tool.drill.crude");
            var parts = recipes?.Find(r => r.Id == "recipe.mat.parts");
            int reserve = drill?.Inputs?.Find(x => x.Item == "mat.scrap")?.Qty ?? 0;
            int need = drill?.Inputs?.Find(x => x.Item == "mat.parts")?.Qty ?? 0;
            int unit = parts?.Inputs?.Find(x => x.Item == "mat.scrap")?.Qty ?? 0;
            int batch = parts?.Output?.Qty ?? 0;
            if (reserve <= 0 || need <= 0 || unit <= 0 || batch <= 0) return null;
            bool owned = equipped || count("tool.drill.crude") + count("tool.drill") + count("tool.drill.mk2") > 0;
            int missing = Math.Max(0, need - count("mat.parts"));
            int batches = (missing + batch - 1) / batch;
            return new DrillGuide(batches, Math.Max(0, reserve + unit * batches - count("mat.scrap")), reserve, owned, equipped);
        }

        public static bool Worn(string id) => id is "tool.drill.crude" or "tool.drill" or "tool.drill.mk2";
    }
}