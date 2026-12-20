// Phase 33 (GDD "The production chain"): material grades, the client half.
// A tiered item's stacks carry a grade 1-5 (absent = 1); two stacks of one
// item at different grades are two stacks, and every grid that draws stacks
// shows which is which. The rules are engine-free so -selftest pins them.
//
// Bodies: every stack move (shop_sell, chest_put/take, deliver, drop) names
// the grade of the very stack the player clicked, so the server moves THAT
// stack and not "lowest first". A grade of 0 (an ungraded item, or a grade-1
// stack the server sent without one) leaves the field out — the bytes the
// pre-Phase-33 panels sent, so t14's trace does not move.

using System;
using System.Collections.Generic;
using Newtonsoft.Json;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public static class GradeRules
    {
        public const int MaxGrade = 5;

        /// <summary>The grade a stack shows: 1-5 for a graded item (0 reads as 1), 0 for anything ungraded.</summary>
        public static int Of(Defs defs, ItemStack st)
        {
            if (st == null || st.IsInstance) return 0;
            if (defs?.Item(st.item)?.Graded != true) return 0;
            return Math.Clamp(st.grade <= 0 ? 1 : st.grade, 1, MaxGrade);
        }

        /// <summary>What two stacks merge on: item, skin and grade (0 and 1 are the same grade).</summary>
        public static string Key(ItemStack st) =>
            st == null ? "" : $"{st.item}|{st.skin}|{Math.Max(1, st.grade)}";

        /// <summary>
        /// Folds stacks of the same item AND grade together (instances stay
        /// one each), keeping first-seen order. A grade-3 iron never lands on
        /// the grade-1 pile.
        /// </summary>
        public static List<ItemStack> Merge(IEnumerable<ItemStack> stacks)
        {
            var list = new List<ItemStack>();
            var at = new Dictionary<string, ItemStack>();
            if (stacks == null) return list;
            foreach (ItemStack st in stacks)
            {
                if (st == null || string.IsNullOrEmpty(st.item)) continue;
                if (st.IsInstance) { list.Add(st); continue; }
                string k = Key(st);
                if (at.TryGetValue(k, out ItemStack have)) { have.qty += st.qty; continue; }
                var copy = new ItemStack { item = st.item, qty = st.qty, skin = st.skin, grade = st.grade };
                at[k] = copy;
                list.Add(copy);
            }
            return list;
        }

        /// <summary>The cell badge: "G3"; "" when ungraded.</summary>
        public static string Badge(int grade) => grade <= 0 ? "" : $"G{grade}";

        /// <summary>The tooltip line: "Grade 3 of 5  ·  refined".</summary>
        public static string TipLine(int grade, string tier) =>
            grade <= 0 ? "" : $"Grade {grade} of {MaxGrade}" + (string.IsNullOrEmpty(tier) ? "" : $"  ·  {tier}");

        /// <summary>
        /// The bag as the panels draw it (Character.BagShown), keeping each
        /// stack's grade: a worn instance is on the doll, a stackable worn
        /// item shows one less per slot wearing it.
        /// </summary>
        public static List<ItemStack> BagShown(Character c)
        {
            var shown = new List<ItemStack>();
            if (c?.Inventory == null) return shown;
            foreach (ItemStack st in c.Inventory)
            {
                if (st.IsInstance) { if (c.SlotHolding(st) == "") shown.Add(st); continue; }
                int qty = st.qty;
                foreach (var kv in c.EquippedInst) if (!kv.Value.IsInstance && kv.Value.item == st.item) qty--;
                if (qty > 0) shown.Add(new ItemStack { item = st.item, qty = qty, skin = st.skin, grade = st.grade });
            }
            return shown;
        }

        /// <summary>
        /// A stack-move body: {structure?, item, qty, grade?, side?} in that
        /// order; grade only when &gt; 0, side only when set. `structure` 0
        /// is left out (drop has none).
        /// </summary>
        public static string MoveBody(uint structure, string item, int qty, int grade, string side = "", bool withStructure = true)
        {
            var o = new Dictionary<string, object>();
            if (withStructure) o["structure"] = structure;
            o["item"] = item ?? "";
            o["qty"] = qty;
            if (grade > 0) o["grade"] = grade;
            if (!string.IsNullOrEmpty(side)) o["side"] = side;
            return JsonConvert.SerializeObject(o);
        }

        /// <summary>`drop` for a bag slot, grade-aware (Character.DropCmd's stack half plus the grade).</summary>
        public static byte[] DropCmd(ushort seq, ItemStack st, int qty)
        {
            if (st.IsInstance || st.grade <= 0) return Character.DropCmd(seq, st, qty);
            return Encode.Cmd(seq, Op.Drop, MoveBody(0, st.item, qty, st.grade, "", false));
        }

        /// <summary>How many of an item the bag holds, any grade.</summary>
        public static int Held(IEnumerable<ItemStack> inv, string item)
        {
            int n = 0;
            if (inv == null) return 0;
            foreach (ItemStack s in inv) if (s != null && s.item == item) n += s.IsInstance ? 1 : s.qty;
            return n;
        }
    }
}
