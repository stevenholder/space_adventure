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
            : base(root, "Journal", 970, 0.13f, category: "F I E L D    /    MISSIONS")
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
            selected = contact == 0 ? _log.Tracked : null;
            listOffset = 0;
            SetTitle(contact == 0 ? "Journal" : label == "npc.quartermaster" ? "Vex • Missions" : "Oru • Missions");
            Show(true);
        }

        private byte[] Cmd(ushort op, string body) => Encode.Cmd(_nextSeq(), op, body);

        /// <summary>Bag + worn count of an item (Boot sets it); a fetch's bar shows what you carry.</summary>
        public Func<string, int> Carried;
        public Func<bool> OnHaven;
        public Func<string> HuntAction;
        public Func<string> PinName;
        public Action<string> TogglePin;

        private Button PinButton(string place)
        {
            bool pinned = PinName?.Invoke() == place;
            return FrontierPanel.Button(pinned ? "Unpin" : "Pin", pinned, () => { TogglePin?.Invoke(place); Rebuild(); });
        }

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

        private string selected;
        private int listOffset;

        protected override void Fill(VBoxContainer panel)
        {
            bool haven = OnHaven?.Invoke() == true;
            uint board = haven ? _contact : _boardNpc();
            string priority = _log.PriorityMission;
            var active = new List<string>();
            var available = new List<string>();
            foreach (var pair in _log.State)
                if (pair.Value.active) active.Add(pair.Key);
            if (board != 0)
                foreach (var row in _log.Offers)
                    if (row.type != "bounty" && !active.Contains(row.id)) available.Add(row.id);
            if (priority != null && !active.Contains(priority)) available.Insert(0,priority);
            if (!active.Contains(selected) && !available.Contains(selected))
                selected = available.Count > 0 ? available[0] : active.Count > 0 ? active[0] : null;

            var split = Styles.Row(18);
            panel.AddChild(split);
            var scroll = new ScrollContainer { CustomMinimumSize = new(272,520), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            split.AddChild(scroll);
            var list = Styles.Column(8);
            scroll.AddChild(Styles.Grow(list));
            void Group(string heading, List<string> ids)
            {
                list.AddChild(FrontierPanel.Heading($"{heading}   /   {ids.Count}"));
                foreach (string id in ids)
                {
                    var mission = _log.Offers.Find(o => o.id == id);
                    var name = id == priority ? "Priority bounty" : mission?.name ?? id;
                    var button = FrontierPanel.Button((haven && _log.Tracked == id ? "◆  " : "") + name,
                        id == selected, () => { selected = id; Rebuild(); });
                    button.Alignment = HorizontalAlignment.Left;
                    button.CustomMinimumSize = new(0,46);
                    button.ClipText = true;
                    _log.State.TryGetValue(id,out var history);
                    button.TooltipText = mission == null ? name : name + "\n" + BoardSub(mission,history);
                    list.AddChild(button);
                }
            }
            Group("Active",active);
            if (board != 0 || available.Count > 0) Group("Available",available);
            if (board == 0)
            {
                list.AddChild(Styles.Gap(12));
                list.AddChild(FrontierPanel.Heading("Find work"));
                var find = FrontierPanel.Label(haven ? $"Face Vex or Oru and press [{Binds.Name(Binds.Of("interact"))}] to see available missions." :
                    "Visit the dispatcher at the relay for work.",16,Styles.Dust);
                find.AutowrapMode = TextServer.AutowrapMode.WordSmart;
                list.AddChild(find);
                if (haven)
                {
                    void Place(string title,string place)
                    {
                        var row = Styles.Row(6);
                        row.AddChild(Styles.Grow(FrontierPanel.Label(title,16,Styles.Cream)));
                        row.AddChild(PinButton(place));
                        list.AddChild(row);
                    }
                    Place("Vex","Vex  /  Missions");
                    Place("Salvage Yard","Salvage Yard");
                    Place("Eastern herd","Eastern herd");
                }
            }
            int offset = listOffset;
            scroll.GetVScrollBar().ValueChanged += v => listOffset = (int)v;
            if (offset > 0) scroll.SetDeferred(ScrollContainer.PropertyName.ScrollVertical,offset);

            var pane = new PanelContainer();
            pane.AddThemeStyleboxOverride("panel",FrontierPanel.Surface("102938","35566a",20));
            split.AddChild(Styles.Grow(pane));
            var body = Styles.Column(14);
            pane.AddChild(body);
            void Paragraph(string text,Color color)
            {
                var label = FrontierPanel.Label(text,18,color);
                label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
                body.AddChild(label);
            }
            if (_log.ClaimNote != null) Paragraph(_log.ClaimNote,Styles.Danger);
            string mid = selected;
            if (mid == null)
            {
                body.AddChild(FrontierPanel.Heading(board == 0 ? "No active missions" : "No available missions"));
                Paragraph(board == 0 ? "Accept a mission from a dispatcher to see its objectives and rewards here." :
                    _log.Offers.Count == 0 ? "Checking the mission board…" : "Check back later for new work.",Styles.Dust);
                return;
            }
            bool current = active.Contains(mid);
            bool bounty = mid == priority && !current;
            _log.State.TryGetValue(mid,out var state);
            var offer = _log.Offers.Find(o => o.id == mid);
            string type = bounty ? "bounty" : offer?.type ?? "";
            var header = Styles.Row(10);
            string status = current ? haven && _log.Tracked == mid ? "TRACKED" : "ACTIVE" : "AVAILABLE";
            header.AddChild(Styles.Grow(FrontierPanel.Label($"{status}    /    {type.ToUpperInvariant()}",16,TypeColor(type))));
            if (offer != null) header.AddChild(FrontierPanel.Label($"{offer.reward:N0} CR",21,Styles.Amber));
            body.AddChild(header);
            body.AddChild(FrontierPanel.Label(bounty ? "Priority bounty" : offer?.name ?? mid,28,Styles.Cream));
            body.AddChild(FrontierPanel.Heading("Objective"));
            if (bounty) Paragraph($"A warlord was sighted at {_log.PriorityPoi}. The first party to claim the bounty gets the job.",Styles.Cream);
            else if (!string.IsNullOrEmpty(offer?.text)) Paragraph(offer.text,Styles.Cream);
            if (current && haven && mid == "mission.cull.wild" && offer != null && HuntAction != null)
                Paragraph(HuntSub(offer,state.count,HuntAction()),Styles.Dust);
            else if (type is "kill" or "scout") Paragraph("Payment is automatic when you finish the objective.",Styles.Dust);
            else if (type == "fetch" && haven) Paragraph("Bring the materials to Vex or Oru to collect your reward.",Styles.Dust);
            if (state != null && state.done > 0) Paragraph($"Completed and paid ×{state.done}",Styles.Good);
            if (current && offer != null && offer.count > 0)
            {
                int have = Progress(offer,state.count,Carried);
                body.AddChild(FrontierPanel.Heading($"Progress    /    {have} of {offer.count}"));
                var (rail, fill) = Styles.Bar(new Color(FrontierPanel.Cyan),8);
                Styles.SetFill(fill,Mathf.Clamp((float)have / offer.count,0f,1f));
                body.AddChild(rail);
            }
            body.AddChild(new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill });
            var actions = Styles.Row(8);
            actions.Alignment = BoxContainer.AlignmentMode.End;
            body.AddChild(actions);
            if (current)
            {

                if (_party.InParty && (offer == null || offer.type != "bounty"))
                    actions.AddChild(FrontierPanel.Button("Share", false, () => { _send(Cmd(Op.MissionShare, $"{{\"id\":\"{mid}\"}}")); Rebuild(); }));
                if (board != 0 && offer != null && offer.type == "fetch")
                    actions.AddChild(FrontierPanel.Button("Turn in", true, () => { _send(Cmd(Op.MissionTurnin, $"{{\"npc\":{board},\"id\":\"{mid}\"}}")); Rebuild(); }));
                if (haven)
                {
                    bool tracked = _log.Tracked == mid;
                    actions.AddChild(FrontierPanel.Button(tracked ? "Untrack" : "Track", tracked, () =>
                    {
                        _log.ToggleTracking(mid);
                        Rebuild();
                    }));
                }
                if (haven && board == 0)
                {
                    string place = mid switch
                    {
                        "mission.cull.wild" => "Eastern herd",
                        "mission.first_scrap" => Carried?.Invoke("mat.scrap") >= 10 ? "Vex  /  Missions" : "Salvage Yard",
                        "mission.scout.outpost" => "Old scrapyard",
                        "mission.scout.camp" => "Abandoned camp",
                        _ => null
                    };
                    if (place != null) actions.AddChild(PinButton(place));
                }
                actions.AddChild(FrontierPanel.Button("Abandon", false, () =>
                {
                    _send(Cmd(Op.MissionAbandon, $"{{\"id\":\"{mid}\"}}"));
                    if (_log.State.TryGetValue(mid, out var st)) { st.active = false; st.count = 0; }
                    Rebuild();
                }));

            }
            else
            {
                actions.AddChild(FrontierPanel.Button(bounty ? "Claim" : "Accept mission",true,() =>
                {
                    _log.OnAcceptSent(mid);
                    _send(Cmd(Op.MissionAccept, Newtonsoft.Json.JsonConvert.SerializeObject(new { id = mid })));
                    if (!bounty)
                    {
                        if (_log.State.TryGetValue(mid,out var existing)) existing.active = true;
                        else _log.State[mid] = new MissionStateRow { active = true };
                    }
                    Rebuild();
                }));
            }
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
