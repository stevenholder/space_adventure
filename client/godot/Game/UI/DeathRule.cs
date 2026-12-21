// The downed screen's plain statement of what a death here costs, BEFORE
// giving up (playtest 2026-12-20). The server's rule (softdeath.go
// onPlayerDeath / drainDeaths, sim.StripBag): the body's spot at the moment
// of death decides; in a safe zone nothing drops (C235, crawling back in
// counts); in contested space every stack not worn drops as one bag anyone
// may loot. Worn gear is kept either way and takes the death's wear.

using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public static class DeathRule
    {
        /// <summary>The line itself: pure, the selftest checks it.</summary>
        public static string Text(bool safe, IReadOnlyList<string> worn, int bagStacks, double bagKg)
        {
            string keep = worn == null || worn.Count == 0 ? "you wear nothing" : $"you keep what you wear ({string.Join(", ", worn)})";
            if (safe) return $"GIVE UP: safe zone — nothing drops · {keep}";
            string drop = bagStacks <= 0 ? "your bag is empty, nothing drops"
                : $"your bag drops here ({bagStacks} item{(bagStacks == 1 ? "" : "s")}, {bagKg:0.#} kg) — anyone can loot it";
            return $"GIVE UP: {keep} · {drop}";
        }

        /// <summary>The line for this character, as sim.StripBag would split it now.</summary>
        public static string Of(Character c, bool safe)
        {
            var worn = new List<string>();
            var wornUid = new HashSet<long>();
            var wornItem = new HashSet<string>();
            foreach (ItemStack st in c.EquippedInst.Values)
            {
                if (st == null || string.IsNullOrEmpty(st.item)) continue;
                if (st.uid != 0) wornUid.Add(st.uid); else wornItem.Add(st.item);
                string name = c.Defs.Item(st.item)?.Name;
                worn.Add(string.IsNullOrEmpty(name) ? st.item : name);
            }
            int stacks = 0;
            double kg = 0;
            foreach (ItemStack st in c.Inventory ?? System.Array.Empty<ItemStack>())
            {
                if (st == null || (st.uid != 0 ? wornUid.Contains(st.uid) : wornItem.Contains(st.item)) || st.qty <= 0) continue;
                stacks++;
                kg += (c.Defs.Item(st.item)?.Weight ?? 0) * System.Math.Max(st.qty, 1);
                if (st.mods != null) foreach (ItemStack m in st.mods) kg += c.Defs.Item(m.item)?.Weight ?? 0;
            }
            return Text(safe, worn, stacks, kg);
        }
    }
}
