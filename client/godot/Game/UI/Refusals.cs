// Every server refusal code in words a player can act on (playtest
// 2026-12-20: the shop printed a raw JSON body for any code it did not
// know, and the HUD showed "daily limit" / "queue full" as bare codes).
// One table; each panel may word its own context first and falls back here.

namespace SpaceAdventure.Game.UI
{
    public static class Refusals
    {
        /// <summary>The player's words for a refusal code; never the raw code, never "".</summary>
        public static string Text(string code) => code switch
        {
            "no_tool" => "needs the right tool worn in TOOL",
            "wrong_station" => "not made here",
            "locked" => "your skill is too low for that",
            "depleted" => "depleted — it grows back",
            "busy" => "already working",
            "no_space" => "no room in the bag",
            "out_of_range" => "too far away",
            "missing_materials" => "you are missing materials",
            "missing_inputs" => "missing the repair material",
            "unsellable" => "no one buys that",
            "equipped" => "take it off first",
            "not_owned" => "you do not have that",
            "insufficient_credits" => "not enough credits",
            "cooldown" => "not ready yet",
            "unusable" => "cannot use that",
            "no_effect" => "no need",
            "no_buyback" => "nothing to buy back",
            "no_stock" => "not sold here",
            "dead" => "you are dead",
            "dragging" => "your hands are full — let go first",
            "swimming" => "not while you swim",
            "taken" => "somebody has hold of them",
            "downed" => "you are down — wait for a revive or give up",
            "safe_zone" => "not allowed in a safe zone",
            "daily_limit" => "daily limit reached — more after 00:00 UTC",
            "no_room" => "no flat ground here",
            "too_many" => "you have placed as many as you can (20)",
            "not_yours" => "that is not yours",
            "no_account" => "guests cannot place",
            "not_empty" => "empty it first",
            "not_found" => "it is gone",
            "not_wanted" => "the site does not need that",
            "full" => "already in full repair",
            "not_repairable" => "cannot be repaired",
            "too_heavy" => "too heavy for the hold",
            // Loop defaults (2026-12-20): a gather stops short of PINNED.
            "pinned" => "you can carry no more — unload into a chest or a rover hold",
            "queue_full" => "the queue is full",
            "not_ready" => "nothing is ready yet",
            "table_full" => "the table is full — take what is ready",
            "output_full" => "the output is full — take some out",
            "no_job" => "that job is gone",
            "no_target" => "nothing to link there",
            "bad_qty" => "not that many",
            "unknown_item" => "no such item",
            "unknown_recipe" => "no such recipe",
            "wrong_slot" => "that does not go in this slot",
            "try_again" => "the server was busy, try again",
            "not_downed" => "they're not down",
            "self" => "not yourself",
            "claimed" => "another party took it",
            "no_bounty" => "no bounty is posted",
            "no_ammo" => "no ammunition left to load",
            "not_enough" => "you do not carry enough of it yet",
            "not_a_board" => "stand at a mission board (Dispatcher Oru, Quartermaster Vex)",
            "not_a_fetch" => "no hand-in: kill and scout jobs pay the moment they are done",
            "not_active" => "you have not taken that mission",
            "already_active" => "you already have that one",
            "not_shareable" => "that cannot be shared",
            "no_party" => "you are not in a party",
            "party_full" => "the party is full",
            "already_member" => "already in a party",
            "inviter_gone" => "they left",
            "no_invite" => "no invite to answer",
            "not_gathering" => "you are not gathering anything",
            "wrong_target" => "not that",
            // Phase 32 mod / ammo ops (sim/attach.go).
            "no_slot" => "this weapon has no slot for that",
            "wrong_class" => "that does not fit this weapon",
            "occupied" => "something is fitted there already, take it off first",
            "empty" => "nothing is fitted there",
            "bag_full" => "no room in the bag for the part you take off",
            "wrong_ammo" => "this weapon does not take that ammunition",
            "refused" => "refused",
            "" or null => "refused",
            _ => code.Replace('_', ' '),
        };

        /// <summary>The code inside a refusal body ({"reason":"..."}), or "".</summary>
        public static string CodeOf(string body)
        {
            try { return (string)Newtonsoft.Json.Linq.JObject.Parse(string.IsNullOrEmpty(body) ? "{}" : body)["reason"] ?? ""; }
            catch (System.Exception e) when (e is Newtonsoft.Json.JsonException || e is System.InvalidCastException || e is System.ArgumentException) { return ""; }
        }
    }
}
