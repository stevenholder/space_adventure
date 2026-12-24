// The journal (J) and the party panel (P), Scrapyard Comic like everything
// else. Dumb views over MissionLog/PartyState; every button hands finished
// cmd bytes to the send callback.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>The journal: active missions always; board offers when at one.</summary>
    public sealed class JournalView : ModalView
    {
        private readonly MissionLog _log;
        private readonly PartyState _party;
        private readonly Func<uint> _boardNpc; // nearest board's entity id, 0 = none
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        public JournalView(Control root, MissionLog log, PartyState party,
            Func<uint> boardNpc, Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Journal", 420)
        {
            _log = log;
            _party = party;
            _boardNpc = boardNpc;
            _nextSeq = nextSeq;
            _send = send;
        }

        private uint _contact;
        public void ShowMissions(uint contact, string label)
        {
            _contact = contact;
            SetTitle(contact == 0 ? "Journal" : label == "npc.quartermaster" ? "Vex • Missions" : "Oru • Missions");
            Show(true);
        }

        private byte[] Cmd(ushort op, string body) => Encode.Cmd(_nextSeq(), op, body);

        /// <summary>Bag + worn count of an item (Boot sets it); a fetch's bar shows what you carry.</summary>
        public Func<string, int> Carried;
        public Func<bool> OnHaven;
        public Func<string> HuntAction;

        internal static string HuntSub(MissionRow offer, int kills, string action) =>
            $"{action}\n{kills} / {offer.count} credited • {offer.reward} CR paid automatically at {offer.count} kills";

        /// <summary>
        /// Playtest 2026-12-20: the server counts a fetch only at turn-in, so
        /// the bar read 0 / 10 while the bag held 13. A fetch shows what is
        /// carried (capped at the ask); kill and scout show the server's count.
        /// </summary>
        public static int Progress(MissionRow offer, int serverCount, Func<string, int> carried) =>
            offer != null && offer.type == "fetch" && !string.IsNullOrEmpty(offer.item) && carried != null
                ? Math.Min(carried(offer.item), offer.count) : serverCount;

        /// <summary>
        /// A board card's second line. Playtest 2026-12-20: a kill job paid
        /// at the last kill and came straight back on the board with no sign
        /// of it, so walking to the giver to hand it in looked broken. Kill
        /// and scout jobs say they pay on the spot; one already done says so.
        /// </summary>
        public static string BoardSub(MissionRow o, MissionStateRow st)
        {
            string line = (string.IsNullOrEmpty(o.text) ? "" : o.text + "  ·  ") + $"{o.reward} cr";
            if (o.type is "kill" or "scout") line += "  ·  paid on the spot, no hand-in";
            if (st != null && st.done > 0) line += st.done == 1 ? "  ·  done, paid" : $"  ·  done ×{st.done}, paid";
            return line;
        }

        private static Color TypeColor(string type) => type switch
        {
            "kill" => Styles.Danger, "bounty" => Styles.Amber, "scout" => Styles.Shield, "fetch" => Styles.Good, _ => Styles.Dust,
        };

        private static string TypeGlyph(string type) => type switch
        {
            "kill" => "K", "bounty" => "B", "scout" => "S", "fetch" => "F", _ => "?",
        };

        protected override void Fill(VBoxContainer body)
        {
            bool haven = OnHaven?.Invoke() == true;
            uint board = haven ? _contact : _boardNpc();

            // Priority offer first — it is the shout.
            if (_log.PriorityMission != null)
            {
                string pid = _log.PriorityMission;
                body.AddChild(Styles.Card(Styles.Amber, Styles.Tile("!", Styles.Amber),
                    $"Warlord sighted at {_log.PriorityPoi.ToUpperInvariant()}", Styles.Amber, "priority bounty · first party to claim it",
                    Styles.Button("CLAIM", false, () =>
                    {
                        _log.OnAcceptSent(pid);
                        _send(Cmd(Op.MissionAccept, $"{{\"id\":\"{pid}\"}}"));
                        Rebuild();
                    })));
            }
            if (_log.ClaimNote != null) Line(body, _log.ClaimNote, Styles.Danger, 12);

            body.AddChild(Styles.Header("Active"));
            bool anyActive = false;
            foreach (var kv in _log.State)
            {
                if (!kv.Value.active) continue;
                anyActive = true;
                var offer = _log.Offers.Find(o => o.id == kv.Key);
                string name = offer?.name ?? kv.Key;
                string type = offer?.type ?? "";
                string mid = kv.Key;
                var trailing = new List<Control>();
                if (offer != null && offer.count > 0)
                {
                    int have = Progress(offer, kv.Value.count, Carried);
                    trailing.Add(Styles.Progress(Mathf.Clamp((float)have / offer.count, 0f, 1f), TypeColor(type), $"{have} / {offer.count}", 110));
                }
                if (_party.InParty && (offer == null || offer.type != "bounty"))
                    trailing.Add(Styles.Button("SHARE", false, () => { _send(Cmd(Op.MissionShare, $"{{\"id\":\"{mid}\"}}")); Rebuild(); }));
                if (board != 0 && offer != null && offer.type == "fetch")
                    trailing.Add(Styles.Button("TURN IN", false, () => { _send(Cmd(Op.MissionTurnin, $"{{\"npc\":{board},\"id\":\"{mid}\"}}")); Rebuild(); }));
                trailing.Add(Styles.Button("DROP", true, () =>
                {
                    _send(Cmd(Op.MissionAbandon, $"{{\"id\":\"{mid}\"}}"));
                    if (_log.State.TryGetValue(mid, out var st)) { st.active = false; st.count = 0; }
                    Rebuild();
                }));
                string sub = offer == null ? "" : (string.IsNullOrEmpty(offer.text) ? $"{offer.reward} cr" : $"{offer.text}  ·  {offer.reward} cr");
                if (haven && mid == "mission.cull.wild" && offer != null && HuntAction != null)
                    sub = HuntSub(offer, kv.Value.count, HuntAction());
                body.AddChild(Styles.Card(TypeColor(type), Styles.Tile(TypeGlyph(type), TypeColor(type)), name, Styles.Cream, sub, trailing.ToArray()));
            }
            if (!anyActive) Line(body, "no active missions", Styles.Dust);

            // The board's offers, when standing at one.
            body.AddChild(Styles.Gap(4));
            body.AddChild(Styles.Header(board == 0 && haven ? "Find work" : "Available missions"));
            if (board == 0)
            {
                Line(body, OnHaven?.Invoke() == true ? $"Face Vex or Oru and press [{Binds.Name(Binds.Of("interact"))}] for missions." :
                    "visit the dispatcher at the relay for work", Styles.Dust, 12);
                if (OnHaven?.Invoke() == true)
                {
                    Line(body, $"[{Binds.Name(Binds.Of("map"))}] Pin a destination and explore without a job.", Styles.Cream, 14);
                    Line(body, "West gate   /   Salvage wrecks or head northwest to the old scrapyard.", Styles.Dust, 13);
                    Line(body, "East gate   /   Mine ore or accept Pest Control at Vex or Oru before hunting.", Styles.Dust, 13);
                }
            }
            else if (_log.Offers.Count == 0)
            {
                Line(body, "asking the board…", Styles.Dust, 12);
            }
            else
            {
                if (haven)
                    Line(body, $"Accept a mission here. [{Binds.Name(Binds.Of("journal"))}] Track progress in your journal.", Styles.Cream, 13);
                foreach (var o in _log.Offers)
                {
                    bool active = _log.State.TryGetValue(o.id, out var st) && st.active;
                    if (active || o.type == "bounty") continue;
                    string mid = o.id;
                    body.AddChild(Styles.Card(TypeColor(o.type), Styles.Tile(TypeGlyph(o.type), TypeColor(o.type)), o.name, Styles.Cream,
                        BoardSub(o, st),
                        Styles.Button("ACCEPT", false, () =>
                        {
                            _log.OnAcceptSent(mid);
                            _send(Cmd(Op.MissionAccept, $"{{\"id\":\"{mid}\"}}"));
                            if (_log.State.TryGetValue(mid, out var st2)) st2.active = true;
                            else _log.State[mid] = new MissionStateRow { active = true };
                            Rebuild();
                        })));
                }
            }
            body.AddChild(Styles.Gap(4));
            if (board == 0) Line(body, $"[{Binds.Name(Binds.Of("journal"))}] Close journal", Styles.Dust, 12);
        }
    }

    /// <summary>The party panel: roster, pending invite, nearby players.</summary>
    public sealed class PartyView : ModalView
    {
        private readonly PartyState _party;
        private readonly Func<IEnumerable<PlaceDef>> _places;
        private readonly Func<List<(uint id, string name)>> _nearby;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        public PartyView(Control root, PartyState party, Func<IEnumerable<PlaceDef>> places,
            Func<List<(uint id, string name)>> nearby,
            Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Party", 340)
        {
            _party = party;
            _places = places;
            _nearby = nearby;
            _nextSeq = nextSeq;
            _send = send;
        }

        private byte[] Cmd(ushort op, string body) => Encode.Cmd(_nextSeq(), op, body);

        private static Control Face(string name, Color c) => Styles.Tile(string.IsNullOrEmpty(name) ? "?" : name.Substring(0, 1).ToUpperInvariant(), c, 36);

        protected override void Fill(VBoxContainer body)
        {
            if (_party.PendingFrom != 0)
            {
                body.AddChild(Styles.Card(Styles.Amber, Face(_party.PendingName, Styles.Amber), $"{_party.PendingName} invites you", Styles.Amber, "to their party",
                    Styles.Button("ACCEPT", false, () => { _send(Cmd(Op.PartyRespond, "{\"accept\":true}")); _party.PendingFrom = 0; Rebuild(); }),
                    Styles.Button("DECLINE", true, () => { _send(Cmd(Op.PartyRespond, "{\"accept\":false}")); _party.PendingFrom = 0; Rebuild(); })));
                body.AddChild(Styles.Gap(4));
            }
            body.AddChild(Styles.Header("Members"));
            if (_party.InParty)
            {
                foreach (var m in _party.Members)
                {
                    string where = PartyState.Where(m, _places());
                    Color c = m.away ? Styles.Dust : Styles.Shield;
                    body.AddChild(Styles.Card(c, Face(m.name, c), m.name, Styles.Cream, where == "" ? "in your party" : where));
                }
                body.AddChild(Styles.Gap(4));
                var leave = Styles.Button("LEAVE PARTY", true, () => { _send(Cmd(Op.PartyLeave, "{}")); Rebuild(); });
                leave.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
                body.AddChild(leave);
            }
            else
            {
                Line(body, "not in a party", Styles.Dust);
            }
            body.AddChild(Styles.Gap(4));
            body.AddChild(Styles.Header("Nearby"));
            var near = _nearby();
            if (near.Count == 0) Line(body, "nobody in sight", Styles.Dust, 12);
            foreach (var (id, name) in near)
            {
                uint pid = id;
                body.AddChild(Styles.Card(Styles.Dust, Face(name, Styles.Cream), name, Styles.Cream, "",
                    Styles.Button("INVITE", false, () => { _send(Cmd(Op.PartyInvite, $"{{\"target\":{pid}}}")); Rebuild(); })));
            }
            body.AddChild(Styles.Gap(4));
            Line(body, "P closes", Styles.Dust, 12);
        }
    }
}
