namespace SpaceAdventure.Game.UI
{
    // Display only. Never add a speculative yield to the server's inventory.
    internal static class SalvageFeedback
    {
        public static string Progress(int scrap, int parts, bool drill, bool paid)
        {
            if (drill && paid) return "";
            if (drill) return scrap >= 10 ? "First Scrap ready · see Vex" : $"First Scrap · {scrap}/10";
            // Already sorted materials count toward the initial tool, not a turn-in.
            int need = 4 + 3 * System.Math.Max(0, 2 - parts);
            return scrap >= need ? "Drill materials ready" : $"Drill scrap · {scrap}/{need}";
        }

        public static string Recovery(string code, string fallback) => code switch
        {
            "moved" => "Moved · stand still and retry",
            "cancel" => "Cancelled · interact again to retry",
            "hit" => "Hit · find cover before retrying",
            "out_of_range" => "Too far · move closer",
            "no_space" => "Bag full · store an item first",
            "depleted" => "Depleted · wait or find another node",
            _ => fallback
        };
    }
}
