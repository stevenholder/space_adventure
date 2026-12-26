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
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        public JournalView(Control root, MissionLog log, PartyState party,
            Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Journal", 1190, 0.12f, category: "F I E L D    /    MISSIONS")
        {
            _log = log;
            _party = party;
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

        private string selected;
        private int listOffset;

        protected override void Fill(VBoxContainer panel)
        {
            uint board = _contact;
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
            var scroll = new ScrollContainer { CustomMinimumSize = new(374,596), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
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
                    _log.State.TryGetValue(id,out var history);
                    string badge = history?.active == true && mission?.count > 0 ?
                        $"{Progress(mission,history.count,Carried)} / {mission.count}" :
                        mission == null ? "Bounty" : $"{mission.reward:N0} CR";
                    var button = GameUI.Entry((_log.Tracked == id ? "◆  " : "") + name,badge,
                        id == selected, () => { selected = id; Rebuild(); });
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
                var find = FrontierPanel.Label($"Face Vex or Oru and press [{Binds.Name(Binds.Of("interact"))}] to see available missions.",16,Styles.Dust);
                find.AutowrapMode = TextServer.AutowrapMode.WordSmart;
                list.AddChild(find);
                void Place(string title,string place)
                {
                    var row = Styles.Row(6);
                    row.AddChild(Styles.Grow(FrontierPanel.Label(title,16,Styles.Cream)));
                    row.AddChild(PinButton(place));
                    list.AddChild(row);
                }
                Place("Vex","Vex  /  Missions");
                Place("Salvage Yard","Salvage Yard");
                Place("Western herd","Western herd");
            }
            int offset = listOffset;
            scroll.GetVScrollBar().ValueChanged += v => listOffset = (int)v;
            if (offset > 0) scroll.SetDeferred(ScrollContainer.PropertyName.ScrollVertical,offset);

            var body = GameUI.Card(split,18);
            body.AddThemeConstantOverride("separation",12);
            void Paragraph(string text,Color color)
            {
                var label = FrontierPanel.Label(text,19,color);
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
            string type = bounty ? "bounty" : offer?.type ?? "mission";
            string status = current ? _log.Tracked == mid ? "TRACKED" : "ACTIVE" : "AVAILABLE";
            GameUI.Text(body,bounty ? "Priority bounty" : offer?.name ?? mid,GameUI.Paper,28,true);
            var facts = Styles.Row(10);
            body.AddChild(facts);
            GameUI.Tile(facts,"Status",status,GameUI.Ice);
            GameUI.Tile(facts,"Objective",type switch { "fetch"=>"Deliver", "kill"=>"Hunt", "scout"=>"Explore", _=>type },GameUI.Paper);
            if (offer != null) GameUI.Tile(facts,"Reward",$"{offer.reward:N0} CR",GameUI.Gold);
            body.AddChild(FrontierPanel.Heading("Objective"));
            if (bounty) Paragraph($"A warlord was sighted at {_log.PriorityPoi}. The first party to claim the bounty gets the job.",Styles.Cream);
            else if (!string.IsNullOrEmpty(offer?.text)) Paragraph(offer.text,Styles.Cream);
            if (current && mid == "mission.cull.wild" && offer != null && HuntAction != null)
                Paragraph(HuntSub(offer,state.count,HuntAction()),Styles.Dust);
            else if (type is "kill" or "scout") Paragraph("Payment is automatic when you finish the objective.",Styles.Dust);
            else if (type == "fetch" && !current) Paragraph("Bring the materials to Vex or Oru to collect your reward.",Styles.Dust);
            if (state != null && state.done > 0) Paragraph($"Completed and paid ×{state.done}",Styles.Good);
            int wait = current || state == null ? 0 : state.WaitMinutes(offer,DateTimeOffset.UtcNow.ToUnixTimeMilliseconds());
            if (wait > 0) Paragraph($"You can take this again in {wait} min.",Styles.Dust);
            if (current && offer != null && offer.count > 0)
            {
                int have = Progress(offer,state.count,Carried);
                body.AddChild(FrontierPanel.Heading($"Progress    /    {have} of {offer.count}"));
                var (rail, fill) = Styles.Bar(new Color(FrontierPanel.Cyan),8);
                Styles.SetFill(fill,Mathf.Clamp((float)have / offer.count,0f,1f));
                body.AddChild(rail);
                if (type=="fetch")
                {
                    int need=Math.Max(0,offer.count-have);
                    string advice = need==0 ? board!=0 ? "Ready to turn in here." : "Return to Vex or Oru to turn in." :
                        $"Collect {need} more" + (mid=="mission.scout.outpost" ? " Scrap at the old scrapyard." :
                        offer.item=="mat.scrap" ? " Scrap at the Salvage Yard." : " for delivery.");
                    GameUI.Text(body,advice,need==0 ? GameUI.Good : GameUI.Gold,19,true);
                }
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
                {
                    var deliver = FrontierPanel.Button("Turn in", true, () => { _send(Cmd(Op.MissionTurnin, $"{{\"npc\":{board},\"id\":\"{mid}\"}}")); Rebuild(); });
                    deliver.Disabled = Carried != null && Progress(offer,state.count,Carried)<offer.count;
                    actions.AddChild(deliver);
                }
                bool tracked = _log.Tracked == mid;
                actions.AddChild(FrontierPanel.Button(tracked ? "Untrack" : "Track on HUD", !tracked, () =>
                {
                    _log.ToggleTracking(mid);
                    Rebuild();
                }));
                if (board == 0)
                {
                    string place = mid switch
                    {
                        "mission.cull.wild" => "Western herd",
                        "mission.first_scrap" => Carried?.Invoke("mat.scrap") >= 10 ? "Vex  /  Missions" : "Salvage Yard",
                        "mission.scout.outpost" => Carried?.Invoke("mat.scrap") >= 10 ? "Vex  /  Missions" : "Old scrapyard",
                        "mission.scout.camp" => "Abandoned camp",
                        _ => null
                    };
                    if (place != null) actions.AddChild(PinButton(place));
                }
                var abandon = FrontierPanel.Button("Abandon", false, () =>
                {
                    _send(Cmd(Op.MissionAbandon, $"{{\"id\":\"{mid}\"}}"));
                    if (_log.State.TryGetValue(mid, out var st)) { st.active = false; st.count = 0; }
                    Rebuild();
                });
                abandon.AddThemeColorOverride("font_color",new Color(GameUI.Short));
                actions.AddChild(abandon);
            }
            else
            {
                var accept = FrontierPanel.Button(bounty ? "Claim" : "Accept mission",true,() =>
                {
                    _log.OnAcceptSent(mid);
                    _send(Cmd(Op.MissionAccept, Newtonsoft.Json.JsonConvert.SerializeObject(new { id = mid })));
                    if (!bounty)
                    {
                        if (_log.State.TryGetValue(mid,out var existing)) existing.active = true;
                        else _log.State[mid] = new MissionStateRow { active = true };
                    }
                    Rebuild();
                });
                accept.Disabled=wait>0;
                actions.AddChild(accept);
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
