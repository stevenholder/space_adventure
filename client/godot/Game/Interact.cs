// Looking at things, and the shop that opens when you press E.
//
// The candidate rule is the SERVER's rule, copied from GDD "Interaction" and
// server/internal/server/cmd.go: within interact_dist of the eye, inside the
// look cone, and among those the largest dot product wins — the thing you are
// most directly looking at, not the nearest. Nearest picks the wrong target
// when two NPCs stand together.
//
// It is duplicated here on purpose, and only to decide what the PROMPT says.
// The server re-checks range and cone on every cmd and refuses with
// out_of_range, so this copy can never grant anything; the worst a drift
// between the two can do is offer a prompt that then gets refused. Sending a
// cmd the server would reject is not an exploit, it is a wasted round trip.

using System;
using System.Collections.Generic;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;
using Godot;
using Newtonsoft.Json;

namespace SpaceAdventure.Game
{
    /// <summary>A stock row; Phase 29: `skin` sells the base item in that look.</summary>
    internal class StockEntry
    {
        public string item { get; set; }
        public int price { get; set; }
        public string skin { get; set; } = "";
        /// <summary>Phase 33: units one character may buy per UTC day (0 = no cap).</summary>
        public int daily { get; set; }
        public string Display => Defs.DisplayId(item, skin);
    }
    /// <summary>A buyback row: the sold stack or instance, plus what the shop paid.</summary>
    internal class BuybackEntry : ItemStack { public int price { get; set; } }
    internal class ShopStock
    {
        public StockEntry[] stock { get; set; }
        public BuybackEntry[] buyback { get; set; }
        /// <summary>Phase 33: what today's caps leave this character, item → units (capped rows only).</summary>
        public System.Collections.Generic.Dictionary<string, int> daily_left { get; set; }
    }

    /// <summary>
    /// A bag slot: a stack {item, qty} or, Phase 29, one instance of a unique
    /// item (uid != 0) with its quality, durability, maker and skin.
    /// </summary>
    public class ItemStack
    {
        public string item;
        public int qty;
        public long uid;
        public int quality;
        public int dur;
        public int dur_max;
        public string maker = "";
        public string skin = "";
        /// <summary>Phase 33: a tiered material's grade 1-5; 0 (absent) reads as 1. Same item, other grade = other stack.</summary>
        public int grade;
        /// <summary>Phase 32: a weapon's fitted attachments (each an instance carrying its `slot`), and the ammo type it loads ("" = its def's).</summary>
        public System.Collections.Generic.List<ItemStack> mods;
        public string slot = "";
        public string ammo = "";
        /// <summary>Loop defaults (2026-12-20): a weapon's shots or swings since its last durability point (50 shots / 10 swings a point); kept on the instance by the server, absent = 0.</summary>
        public int uses;

        /// <summary>One unique item, not a stack.</summary>
        [JsonIgnore] public bool IsInstance => uid != 0;
        /// <summary>The id it renders and is looked up by: item, or item.skin (Defs.DisplayId).</summary>
        [JsonIgnore] public string Display => Defs.DisplayId(item, skin);
    }

    /// <summary>
    /// Reads an `equipped` value: the Phase 29 object, or a bare item id (an
    /// older body, the rig's canned wallet) as {item, qty 1}.
    /// </summary>
    public sealed class StackOrIdConverter : JsonConverter
    {
        public override bool CanConvert(Type t) => t == typeof(ItemStack);
        public override bool CanWrite => false;
        public override void WriteJson(JsonWriter w, object v, JsonSerializer s) => throw new NotSupportedException();
        public override object ReadJson(JsonReader r, Type t, object existing, JsonSerializer s)
        {
            if (r.TokenType == JsonToken.Null) return null;
            if (r.TokenType == JsonToken.String) return new ItemStack { item = (string)r.Value ?? "", qty = 1 };
            var st = new ItemStack();
            s.Populate(r, st);
            return st;
        }
    }

    public class WalletResult
    {
        public int credits = -1;
        public ItemStack[] inventory;
        [JsonProperty(ItemConverterType = typeof(StackOrIdConverter))]
        public System.Collections.Generic.Dictionary<string, ItemStack> equipped;
    }
    public class AmmoResult { public int magazine; public int reserve; public double reload_time; public string ammo = ""; } // Phase 32: effective reload_time, loaded type

    /// <summary>Look-at targeting, the E prompt, and the shop panel.</summary>
    public sealed class Interaction
    {
        /// <summary>GDD "Interaction": interact_dist.</summary>
        private const float InteractDist = 3.0f;

        /// <summary>cos(interact_cone), interact_cone = 20 degrees half-angle.</summary>
        private static readonly float ConeCosMin = Mathf.Cos(20f * Mathf.Pi / 180f);

        private const float EyeHeight = 1.7f;

        private readonly EntityViews _views;

        private readonly Character _character;

        private uint _shopNpc;
        private StockEntry[] _stock;
        private string _status = "";

        // Phase 8: the UI Toolkit shop view reads state from here and builds
        // the SAME cmd bytes the IMGUI panel did (t14 stays byte-identical).
        internal StockEntry[] Stock => _stock;
        /// <summary>The NPC the open shop belongs to (0 when none), for the walk-away close.</summary>
        public uint ShopNpc => _shopNpc;
        internal BuybackEntry[] Buyback => _buyback;
        private BuybackEntry[] _buyback;

        /// <summary>Phase 13: re-buy the newest sale of item at what the shop paid.</summary>
        public byte[] BuybackCmd(ushort seq, string item)
        {
            _status = "buying back...";
            return Encode.Cmd(seq, Op.ShopBuyback, $"{{\"npc\":{_shopNpc},\"item\":\"{item}\"}}");
        }

        /// <summary>Phase 29: re-buy that very row — an instance by uid, a stack by item.</summary>
        internal byte[] BuybackCmd(ushort seq, BuybackEntry e)
        {
            if (e == null || !e.IsInstance) return BuybackCmd(seq, e?.item ?? "");
            _status = "buying back...";
            return Encode.Cmd(seq, Op.ShopBuyback, $"{{\"npc\":{_shopNpc},\"uid\":{e.uid}}}");
        }
        public string Status => _status;

        /// <summary>Phase 33: units left today per capped stock row (shop_list's daily_left, updated by each buy).</summary>
        internal readonly System.Collections.Generic.Dictionary<string, int> DailyLeft = new System.Collections.Generic.Dictionary<string, int>();

        /// <summary>Phase 12: sell qty of item at the open shop (mirror of BuyCmd).</summary>
        /// <summary>A unique item sells as its first unworn instance (by uid), so the worn one stays.</summary>
        public byte[] SellCmd(ushort seq, string item, int qty) =>
            SellCmd(seq, _character.Unworn(item) ?? new ItemStack { item = item }, qty);

        /// <summary>Phase 29: sell that very bag slot — an instance by uid, a stack by item and qty.</summary>
        public byte[] SellCmd(ushort seq, ItemStack st, int qty)
        {
            _status = "selling...";
            if (st.IsInstance)
                return Encode.Cmd(seq, Op.ShopSell, $"{{\"npc\":{_shopNpc},\"uid\":{st.uid}}}");
            // Phase 33: a graded stack sells that grade (absent = lowest first).
            string grade = st.grade > 0 ? $",\"grade\":{st.grade}" : "";
            return Encode.Cmd(seq, Op.ShopSell,
                $"{{\"npc\":{_shopNpc},\"item\":\"{st.item}\",\"qty\":{qty}{grade}}}");
        }

        /// <summary>Buys qty (default one); Phase 29: a stock row's skin buys the base item in that look.</summary>
        public byte[] BuyCmd(ushort seq, string item, int price, string skin = "", int qty = 1)
        {
            _lastBought = item;
            _lastSkin = skin ?? "";
            _status = "buying...";
            string sk = string.IsNullOrEmpty(skin) ? "" : $",\"skin\":\"{skin}\"";
            return Encode.Cmd(seq, Op.ShopBuy,
                $"{{\"npc\":{_shopNpc},\"item\":\"{item}\",\"qty\":{Math.Max(1, qty)}{sk}}}");
        }

        public Interaction(EntityViews views, Character character)
        {
            _views = views;
            _character = character;
        }

        /// <summary>The entity the player is looking at, or 0.</summary>
        public uint Target { get; private set; }

        /// <summary>The current target's EntityType, 0 when none.</summary>
        public ushort TargetType { get; private set; }

        /// <summary>
        /// Overrides the cone prompt when set (seated exit hint, seat_result
        /// refusals). Owned by Boot; cleared by Boot when it stops applying.
        /// </summary>
        public string Notice = "";

        /// <summary>board_dist (GDD "Seats and occupancy").</summary>
        private const float BoardDist = 8f;

        /// <summary>What a press would do, in words: for the rig's reports. The player sees the icon over the thing (FrontierHud.Services).</summary>
        public string Prompt { get; private set; } = "";

        /// <summary>The line under the focused icon's name: only what the icon cannot say (a refusal, a hold, whose it is). Often empty.</summary>
        public string Note { get; private set; } = "";

        /// <summary>Feet to feet, to loot (loot_pickup_radius) and to a bank or a dropped bag (interact_dist): the server's, less the slack of a predicted step.</summary>
        internal const float LootReach = 2.4f, LowReach = 2.9f;

        /// <summary>
        /// Degrees from the look to a thing low on the ground, 0 anywhere on it:
        /// a body lies a metre to the side of its position, and the bank is a
        /// box whose lid is at the knee. The server asks only for reach there.
        /// </summary>
        internal static float OffAim(Vector3 eye, Vector3 look, Vector3 feet, Vector3 up, float top, float radius)
        {
            float best = 180f;
            for (int i = 0; i <= 4; i++)
            {
                Vector3 to = feet + up * (top * i / 4f) - eye;
                float d = Mathf.Max(to.Length(), 1e-3f);
                float off = Mathf.RadToDeg(look.AngleTo(to / d) - Mathf.Asin(Mathf.Min(1f, radius / d)));
                best = Mathf.Min(best, Mathf.Max(0f, off));
            }
            return best;
        }

        private const float ConeDeg = 20f;

        public bool ShopOpen => _stock != null;

        public void CloseShop()
        {
            _stock = null;
            _shopNpc = 0;
            _status = "";
        }

        /// <summary>
        /// Picks the look-at target. `eye` and `look` are in world (Sim) space.
        /// </summary>
        public void Update(Vector3 eye, Vector3 look, float eyeHeight = FpsController.EyeHeight)
        {
            Target = 0;
            Prompt = Note = "";
            float best = ConeCosMin;

            TargetType = 0;
            Seat = 0;
            Kiosk = null;
            foreach (var (port, foot) in Kiosks?.Invoke() ?? Array.Empty<(PortDef, Vector3)>())
            {
                if (foot.DistanceTo(eye - Frame.Up(eye) * eyeHeight) > PortRules.Kiosk - .1f) continue;
                float off = OffAim(eye, look, foot, Frame.Up(foot), 2.4f, .9f);
                if (off > ConeDeg) continue;
                best = Mathf.Cos(Mathf.DegToRad(off)); // a ship behind it is as near the look, and farther away
                Kiosk = port;
                Prompt = $"{InteractKey}  ·  {port.Name}: your vehicles";
                Note = "Take out or store a vehicle";
            }
            foreach (EntityView v in _views.All)
            {
                if (Busy?.Invoke(v.Id) == true) continue;
                // A body's loot is there as soon as it falls; its own model waits for the fall to end.
                if (v.Root == null || !v.Root.Visible && v.CorpseSource == 0) continue;
                if (v.Type != EntityType.Npc && v.Type != EntityType.Loot &&
                    v.Type != EntityType.Vehicle && v.Type != EntityType.Ship &&
                    v.Type != EntityType.Player && v.Type != EntityType.Node &&
                    v.Type != EntityType.Structure) continue;
                if (v.Type == EntityType.Player && v.Id == _selfId) continue;
                // Passing civilians must never take focus from a vendor or terminal.
                if (v.Type == EntityType.Npc && v.Label?.StartsWith("npc.haven.") == true) continue;

                // A corpse is not a conversation. This used to be implied by
                // activeSelf -- a dead body was switched off, so it fell out of
                // the loop for free -- and stopped being implied the moment
                // bodies started staying up to play a death animation. Then a
                // dead grunt lying on top of the loot it dropped won the cone
                // test against the crate, and the prompt offered to talk to it
                // instead of picking the loot up.
                if (v.Dead) continue;
                if (v.PublicKind == CargoBody.Kind) continue; // nobody boards those
                if (v.Type == EntityType.Ship && _character.Defs.Vehicle(v.Label) is { Crew: > 0 } cabin)
                {
                    LookForSeat(v, cabin, eye, look, ref best);
                    continue;
                }
                // Phase 31: a downed body lies on the ground; its prompt is Boot's (revive / execute).
                string downed = DownedPrompt?.Invoke(v);
                // GDD "Interaction": no verb, nothing to do there (a grunt, a guard, a herd).
                if (v.Type == EntityType.Npc && downed == null && !HasVerb(v.Label)) continue;

                // Aim at the target's EYE, not its feet. The server does the
                // same, and against a 1.8 m body at 2 m the difference is most
                // of the cone.
                Vector3 targetPos = v.Root.GlobalPosition;
                // A node is a metre of rock and the bench a slab at 0.9 m:
                // aim at those, not 1.7 m over them, and an NPC at its own
                // eye (server cmd.go aimHeight).
                bool bank = v.Type == EntityType.Npc && v.Label == "npc.bank", bag = v.Type == EntityType.Structure && v.Def == "bag.body";
                bool low = downed != null || v.Type == EntityType.Loot || bank || bag;
                if (low && downed == null && targetPos.DistanceTo(eye - Frame.Up(eye) * eyeHeight) > (v.Type == EntityType.Loot ? LootReach : LowReach)) continue;
                float aim = downed != null || v.Type == EntityType.Loot ? 0.3f
                    : v.Type == EntityType.Node || v.Type == EntityType.Structure ? 0.6f
                    : v.Type == EntityType.Npc && UI.CraftRules.StationOfNpc(_character.Defs, v.Label) != "" ? 0.9f
                    : v.Type == EntityType.Npc ? _character.Defs.Npc(v.Label).EyeHeight
                    : EyeHeight;
                Vector3 targetEye = targetPos + Frame.Up(targetPos) * aim;
                Vector3 to = targetEye - eye;
                float d = to.Length();
                // A vehicle is boarded from board_dist (GDD, 8 m), not
                // conversation range — the server measures the same 8 m.
                // ponytail: 2 m of ground from a standing eye is ~2.5 m to a body's middle; the server measures 2 m.
                float maxDist = downed != null ? DownedDist
                    : v.Type == EntityType.Vehicle || v.Type == EntityType.Ship
                    ? BoardDist : InteractDist;
                if ((d > maxDist && (!low || downed != null)) || d < 1e-4f) continue;

                float dot = look.Dot(to / d);
                if (low)
                {
                    float off = OffAim(eye, look, targetPos, Frame.Up(targetPos), bank ? 1.1f : .4f, downed != null || v.CorpseSource != 0 ? .8f : bank ? .5f : .35f);
                    if (off > ConeDeg) continue;
                    // On it counts half as far off as its middle is, so what you look straight at still wins.
                    dot = Mathf.Cos(Mathf.DegToRad(Mathf.Min(ConeDeg, off + .5f * Mathf.RadToDeg(look.AngleTo(to / d)))));
                }
                if (dot < best) continue;

                best = dot;
                Kiosk = null;
                Target = v.Id;
                TargetType = v.Type;
                Prompt = downed ?? v.Type switch
                {
                    EntityType.Loot when v.CorpseSource != 0 => $"{InteractKey}  ·  loot body",
                    EntityType.Loot => $"{InteractKey}  ·  pick up {_character.Defs.ItemName(v.Label)}",
                    EntityType.Vehicle or EntityType.Ship when Sight != null => VehicleRules.Prompt(InteractKey, Sight(v)) + VehicleRules.LockHint(UI.Binds.Name(UI.Binds.Of("lock")), Sight(v)),
                    EntityType.Player => $"{InteractKey}  ·  invite {v.Label} to party",
                    EntityType.Node => NodePrompt(v),
                    EntityType.Npc when v.Label is "npc.quartermaster" or "npc.dispatcher" =>
                        $"{InteractKey}  ·  View missions with {Nice(v.Label)}",
                    EntityType.Npc when v.Label == "npc.nera" => $"{InteractKey}  ·  Trade with Nera",
                    EntityType.Npc when v.Label == "npc.mira" => $"{InteractKey}  ·  Trade with Mira",
                    EntityType.Structure => StructurePrompt(InteractKey, _character.Defs, v.Def, v.Label, IsMine(v), v.SitePct, yours: v.Label != "" && v.Label == _views.LabelOf(_selfId)),
                    _ => $"{InteractKey}  ·  {Verb(v.Label)} {Nice(v.Label)}",
                };
                Note = downed ?? v.Type switch
                {
                    EntityType.Vehicle or EntityType.Ship when Sight != null => Bare(Prompt),
                    EntityType.Player => "Invite to party",
                    EntityType.Node => NodeNote(v),
                    EntityType.Structure => StructureNote(_character.Defs, v.Def, v.Label, IsMine(v), v.SitePct, v.Label != "" && v.Label == _views.LabelOf(_selfId)),
                    _ => "",
                };
            }
        }

        /// <summary>The seat looked at, in one with a crew of its own.</summary>
        public ushort Seat { get; private set; }

        /// <summary>The shuttle has no one spot to look at: from inside, each free seat is one.</summary>
        private void LookForSeat(EntityView v, VehicleDef def, Vector3 eye, Vector3 look, ref float best)
        {
            var taken = _views.SeatedIn(v.Id);
            for (int seat = def.Crew + 1; seat <= def.Seats.Count; seat++)
            {
                if (taken.ContainsKey(seat)) continue;
                Vector3 to = v.Root.GlobalTransform * (Frame.ToGodot(def.Eye(seat)) + Vector3.Down * .45f) - eye;
                float d = to.Length();
                if (d > 2.6f || d < 1e-4f || look.Dot(to / d) is var dot && dot < Mathf.Max(best, .82f)) continue; // nothing else is in there: a wide cone
                best = dot;
                Target = v.Id;
                TargetType = v.Type;
                Seat = (ushort)seat;
                Prompt = VehicleRules.Prompt(InteractKey, Sight(v));
                Note = Bare(Prompt);
            }
        }

        /// <summary>The line without its leading key: the icon says a press does it.</summary>
        private string Bare(string line)
        {
            string key = InteractKey + "  ·  ";
            if (line.StartsWith(key)) line = line[key.Length..];
            return line.Length > 0 ? char.ToUpperInvariant(line[0]) + line[1..] : line;
        }

        private readonly Dictionary<string, bool> _verbs = new();   // by label: who somebody is does not change
        private bool HasVerb(string label)
        {
            if (_verbs.TryGetValue(label ?? "", out bool has)) return has;
            has = Boot.WarService(label) != null || !string.IsNullOrWhiteSpace(_character.Defs.Npc(label).Verb)
                || UI.FrontierHud.ServiceFor(_character.Defs, new EntityView { Type = EntityType.Npc, Label = label }) != null;
            if (_character.Defs.Npcs?.Count > 0) _verbs[label ?? ""] = has;   // not before the defs are here
            return has;
        }

        private string NodeNote(EntityView v)
        {
            var nd = _character.Defs.Node(v.Label);
            if (v.Depleted) return "Depleted  ·  " + RespawnText(nd?.Respawn ?? 0, v.DepletedAt, Clock.Now, _character.Defs.TimeScale);
            return nd != null && nd.Id == "node.ore.copper" && !_character.Defs.ToolSatisfies(_character.Worn("tool"), nd.Tool)
                ? $"Needs {_character.Defs.ItemName(nd.Tool)}" : "";
        }

        /// <summary>Whose it is, how far a site has come, and what holding the key does to your own.</summary>
        public static string StructureNote(Defs defs, string item, string owner, bool mine, int pct = 0, bool yours = false)
        {
            string line = UI.DeliverRules.IsSite(item) ? $"{UI.DeliverRules.PctOf(pct)} %" : "";
            string more = mine ? defs?.Item(item ?? "")?.Demolish == true ? "Hold to demolish" : "Hold to pick up"
                : yours ? "Yours" : string.IsNullOrEmpty(owner) ? "" : owner + "'s";
            return line != "" && more != "" ? line + "  ·  " + more : line + more;
        }

        /// <summary>Whose a vehicle is and who sits in it (Boot.Vehicles sets this).</summary>
        public Func<EntityView, VehicleSight> Sight;

        /// <summary>The ports' kiosks of this place, their feet (Boot.Hangar.cs), and the one we look at from close by.</summary>
        public Func<System.Collections.Generic.IEnumerable<(PortDef Port, Vector3 Foot)>> Kiosks;
        public PortDef Kiosk { get; private set; }
        /// <summary>Nothing can be done with that one just now: it is on a lift.</summary>
        public Func<uint, bool> Busy;

        /// <summary>Phase 31: a downed body's prompt (non-null = it is downed; Boot.Phase31 sets this).</summary>
        public Func<EntityView, string> DownedPrompt;

        /// <summary>Phase 31: eye to a downed body's middle, for the server's 2 m.</summary>
        public const float DownedDist = 2.5f;

        /// <summary>
        /// Phase 23: is this structure mine? The wire carries the owner's
        /// NAME (the server keys on the token); a name match is enough for a
        /// prompt -- the server refuses anyone else's pick_up with not_yours.
        /// </summary>
        public bool IsMine(EntityView v) =>
            v != null && v.Type == EntityType.Structure && v.Label != "" && v.Def != "bag.body" && // Phase 31: a bag is looted, never picked up
            _views.LabelOf(_selfId) == v.Label;

        /// <summary>
        /// Phase 23: `F  ·  use workbench (Kade's)`, `F  ·  open chest (Kade's)`;
        /// my own: `F  ·  use workbench  ·  hold to pick up`. Verb and name
        /// come from the structure's item def. Phase 24: a site reads
        /// `F  ·  deliver to dock site  ·  43 %` (pct = its snapshot health),
        /// and a `demolish` structure of mine `...  ·  hold to demolish`.
        /// </summary>
        /// <remarks><c>yours</c>: a structure under your name that you cannot pick up
        /// (your own dropped bag) reads `F  ·  loot your dropped bag`, not
        /// `(Name's)` (playtest 2026-12-20).</remarks>
        public static string StructurePrompt(string key, Defs defs, string item, string owner, bool mine, int pct = 0, bool yours = false)
        {
            ItemDef it = defs?.Item(item ?? "");
            string verb = (it?.Verb ?? "").Trim().ToLowerInvariant();
            if (verb == "") verb = string.IsNullOrEmpty(it?.Station) ? "open" : "use";
            if (verb == "deliver") verb = "deliver to";
            string name = string.IsNullOrEmpty(it?.Name) ? (item ?? "") : it.Name.ToLowerInvariant();
            string line = $"{key}  ·  {verb} {(yours && !mine ? "your " : "")}{name}";
            if (UI.DeliverRules.IsSite(item)) line += $"  ·  {UI.DeliverRules.PctOf(pct)} %";
            if (mine) return line + (it?.Demolish == true ? "  ·  hold to demolish" : "  ·  hold to pick up");
            return string.IsNullOrEmpty(owner) || yours ? line : $"{line} ({owner}'s)";
        }

        /// <summary>Own entity id, so the cone never offers self-invites.</summary>
        public uint _selfId;

        /// <summary>The interact key's label, as the prompt reads it.</summary>
        public string InteractKey = "F";

        private string Nice(string def)
        {
            if (string.IsNullOrEmpty(def)) return "them";
            if (_character.Defs.Npcs != null && _character.Defs.Npcs.TryGetValue(def, out var n) && !string.IsNullOrEmpty(n.Name)) return n.Name;
            return def switch
            {
                "npc.quartermaster" => "Quartermaster Vex",
                "npc.dispatcher" => "Dispatcher Oru",
                _ => def,
            };
        }

        /// <summary>The NPC's own verb from defs ("talk to", "use"), lower-cased.</summary>
        private string Verb(string def)
        {
            string v = _character.Defs.Npcs != null && _character.Defs.Npcs.TryGetValue(def ?? "", out var n) ? n.Verb : "";
            v = (v ?? "").Trim().ToLowerInvariant();
            return v == "" || v == "talk" ? "talk to" : v;
        }

        /// <summary>
        /// Phase 12: the node's verb from its skill, with the reason it will
        /// refuse shown up front — a bar that never starts needs no round trip
        /// to explain itself. The server re-checks all of it.
        /// </summary>
        private string NodePrompt(EntityView v)
        {
            var nd = _character.Defs.Node(v.Label);
            string verb = nd?.Skill == "salvaging" ? "cut" : "drill";
            if (v.Depleted) return $"{Nice(nd?.Name ?? v.Label)}  ·  depleted  ·  {RespawnText(nd?.Respawn ?? 0, v.DepletedAt, Clock.Now, _character.Defs.TimeScale)}";
            if (nd != null && !_character.Defs.ToolSatisfies(_character.Worn("tool"), nd.Tool))
            {
                // Phase 22: every node but copper gives to bare hands, slower.
                if (nd.Id != "node.ore.copper")
                    return $"{InteractKey}  ·  {(nd.Skill == "salvaging" ? "pull at" : "dig at")} {nd.Name?.ToLowerInvariant() ?? v.Label} by hand";
                return $"{InteractKey}  ·  {verb}  ·  needs {_character.Defs.ItemName(nd.Tool)}";
            }
            return $"{InteractKey}  ·  {verb} {nd?.Name?.ToLowerInvariant() ?? v.Label}";
        }

        /// <summary>
        /// Playtest 2026-12-20: "depleted" alone left a new player standing at
        /// the spawn's one wreck not knowing whether to wait. Seen going empty:
        /// a countdown; otherwise the def's bound. <paramref name="scale"/> is
        /// the server's time scale (defs constants.time_scale; the server runs
        /// a node's respawn at respawn x scale).
        /// </summary>
        public static string RespawnText(double respawn, double depletedAt, double now, double scale = 1)
        {
            if (scale > 0) respawn *= scale;
            if (respawn <= 0) return "grows back soon";
            if (depletedAt < 0) return respawn >= 90 ? $"back within {System.Math.Ceiling(respawn / 60):0} min" : $"back within {respawn:0} s";
            double left = System.Math.Max(0, respawn - (now - depletedAt));
            return left < 1 ? "back any moment" : left >= 60 ? $"back in {(int)left / 60}:{(int)left % 60:00}" : $"back in {left:0} s";
        }

        /// <summary>Opens the shop on the current target. Returns the cmd to send, or null.</summary>
        public byte[] OpenShop(ushort seq)
        {
            if (Target == 0) return null;
            _shopNpc = Target;
            _status = "asking...";
            return Encode.Cmd(seq, Op.ShopList, $"{{\"npc\":{Target}}}");
        }

        /// <summary>
        /// Asks what we are carrying. Sent alongside shop_list so the panel
        /// knows the wallet before the first purchase — otherwise every item
        /// looks affordable until one is refused.
        /// </summary>
        public static byte[] InventoryCmd(ushort seq) => Encode.Cmd(seq, Op.Inventory, "{}");

        /// <summary>Feeds a cmd_result back in. Returns a follow-up cmd, or null.</summary>
        public byte[] OnCmdResult(CmdResult r, Func<ushort> nextSeq)
        {
            if (!r.Ok)
            {
                _status = Explain(r.Body);
                if (r.Opcode == Op.ShopBuy && (r.Body ?? "").Contains("daily_limit")) DailyLeft[_lastBought] = 0;
                return null;
            }

            switch (r.Opcode)
            {
                case Op.ShopList:
                {
                    var listed = JsonConvert.DeserializeObject<ShopStock>(r.Body);
                    _stock = listed?.stock;
                    _buyback = listed?.buyback;
                    DailyLeft.Clear();
                    if (listed?.daily_left != null) foreach (var kv in listed.daily_left) DailyLeft[kv.Key] = kv.Value;
                    _status = _stock == null || _stock.Length == 0 ? "nothing for sale" : "";
                    return null;
                }

                case Op.ShopSell:
                case Op.ShopBuyback:
                    // The wallet is in the reply; the buyback list is not, so
                    // ask for the shop again and the tab redraws from it.
                    _character.OnWallet(r.Body);
                    _status = r.Opcode == Op.ShopSell ? "sold" : "bought back";
                    return ShopOpen ? Encode.Cmd(nextSeq(), Op.ShopList, $"{{\"npc\":{_shopNpc}}}") : null;

                case Op.ShopBuy:
                {
                    // The instance the purchase made is the uid that was not in the bag before.
                    var had = new System.Collections.Generic.HashSet<long>();
                    if (_character.Inventory != null) foreach (var st in _character.Inventory) if (st.IsInstance) had.Add(st.uid);
                    _character.OnWallet(r.Body);
                    _status = $"bought {_character.Defs.ItemName(Defs.DisplayId(_lastBought, _lastSkin))}";
                    // Phase 33: a capped row's reply says what today leaves.
                    int? left = DailyLeftOf(r.Body);
                    if (left.HasValue) { DailyLeft[_lastBought] = left.Value; _status += $"  ·  {left.Value} left today"; }

                    // Equip only what CAN be equipped. Auto-equipping whatever
                    // was just bought sent ammunition to the primary slot and
                    // the server answered wrong_slot, so a perfectly good
                    // purchase reported an error.
                    //
                    // Equipping at all is worth doing: buying a rifle that
                    // leaves your hands empty reads as a shop that failed.
                    string slot = _character.Defs.SlotOf(_lastBought);
                    if (string.IsNullOrEmpty(slot)) return null;
                    // Through Character, so the accepted result updates what
                    // the client believes it is holding.
                    if (_character.Inventory != null)
                        foreach (var st in _character.Inventory)
                            if (st.IsInstance && st.item == _lastBought && !had.Contains(st.uid))
                                return _character.EquipCmd(nextSeq(), slot, st);
                    return _character.EquipCmd(nextSeq(), slot, _lastBought);
                }

                case Op.Inventory:
                    _character.OnWallet(r.Body);
                    return null;

                case Op.Equip:
                    _status = "equipped";
                    return null;

                default:
                    return null;
            }
        }

        /// <summary>Phase 33: a shop_buy reply's daily_left, null when the row has no cap.</summary>
        internal static int? DailyLeftOf(string body)
        {
            try { return (int?)Newtonsoft.Json.Linq.JObject.Parse(string.IsNullOrEmpty(body) ? "{}" : body)["daily_left"]; }
            catch (JsonException) { return null; }
            catch (FormatException) { return null; }
            catch (InvalidCastException) { return null; }
            catch (ArgumentException) { return null; }
        }

        /// <summary>
        /// Stage 3 playthrough: the "×10" bulk buy on a stock row -- 10 for a
        /// stackable item the wallet and today's cap both cover, else 0 (no
        /// button). Before it, 40 energy cells were 40 clicks of BUY.
        /// </summary>
        internal static int BulkQty(int stackMax, int price, long credits, int dailyCap, int dailyLeft)
        {
            const int n = 10;
            if (stackMax < n || price <= 0) return 0;
            if (credits >= 0 && credits < (long)price * n) return 0;
            if (dailyCap > 0 && dailyLeft < n) return 0;
            return n;
        }

        /// <summary>Today's units left on a capped row (its cap when not yet told).</summary>
        internal int DailyLeftFor(StockEntry e) => e == null || e.daily <= 0 ? 0 : DailyLeft.TryGetValue(e.item, out int n) ? n : e.daily;

        /// <summary>Phase 33: the stock row's line under the price: "12 left today", "sold out today", "" uncapped.</summary>
        internal string DailyNote(StockEntry e)
        {
            if (e == null || e.daily <= 0) return "";
            int left = DailyLeft.TryGetValue(e.item, out int n) ? n : e.daily;
            return left <= 0 ? "sold out today" : $"{left} left today";
        }

        private string _lastBought = "";
        private string _lastSkin = "";

        /// <summary>
        /// The server's refusal reasons, in words a player can act on.
        /// "no_space" in particular is not obvious: weapon.pulse has
        /// stack_max 1, so every rifle bought takes a fresh slot out of 20.
        /// </summary>
        private static string Explain(string body) => body switch
        {
            var b when b.Contains("no_ammo") => "no ammunition left to load",
            var b when b.Contains("no_space") => "inventory full — 20 slots, and every gun or piece of gear takes one",
            var b when b.Contains("insufficient_credits") => "not enough credits",
            var b when b.Contains("wrong_slot") => "that does not go in this slot",
            var b when b.Contains("out_of_range") => "too far away",
            var b when b.Contains("not_owned") => "you do not have one",
            var b when b.Contains("unknown_item") => "no such item",
            var b when b.Contains("daily_limit") => "daily limit reached — this vendor sells more after 00:00 UTC",
            _ => UI.Refusals.Text(UI.Refusals.CodeOf(body)),
        };

    }
}
