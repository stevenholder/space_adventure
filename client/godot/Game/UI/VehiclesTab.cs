// All of the player's vehicles beside the backpack, to look at anywhere
// (docs/HANGARS.md "The VEHICLES tab"). Laid out like the missions. Taking out
// and storing work at a port's kiosk, whose F opens it.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>One of ours for the screen. Pin is null where it cannot be pinned.</summary>
    public sealed record GarageRow(string Id, string Name, string Where, string Lock, bool Here, bool Alarm, VehicleDef Def, Vector3? Pin)
    {
        /// <summary>We stand at a kiosk, and it is stored at that port or stands on its ground.</summary>
        public bool AtPort { get; init; }
        /// <summary>What is in its hold; known of those in our place.</summary>
        public double Kg { get; init; }
        /// <summary>The button.</summary>
        public PortOffer Offer { get; init; }
    }

    public sealed class VehiclesTab
    {
        private readonly Icons _icons;
        private string _selected;

        public Func<List<GarageRow>> Rows;
        public Func<string> PinName;
        public System.Action<GarageRow> TogglePin;
        public System.Action Refresh;
        /// <summary>The name of the port whose kiosk we stand at, null away from any.</summary>
        public Func<string> Kiosk = () => null;
        /// <summary>The button of a row was pressed.</summary>
        public System.Action<GarageRow> Ask;
        /// <summary>What came of it, or "".</summary>
        public string Status = "";

        public VehiclesTab(Icons icons) => _icons = icons;

        public void Fill(VBoxContainer panel)
        {
            List<GarageRow> rows = Rows();
            if (rows.Count == 0)
            {
                panel.AddChild(FrontierPanel.Heading("You own no vehicle"));
                panel.AddChild(Wrapped("A dock makes ships, rovers and buggies. Until you have one of your own, take the public rover or the shuttle.", 18, Styles.Dust));
                return;
            }
            GarageRow shown = rows.Find(r => r.Id == _selected) ?? rows.Find(r => r.AtPort) ?? rows.Find(r => r.Here) ?? rows[0];
            _selected = shown.Id;

            string port = Kiosk();
            if (port != null) panel.AddChild(FrontierPanel.Label(port.ToUpperInvariant() + "   •   KIOSK", 20, Styles.Amber));
            var split = Styles.Row(16);
            panel.AddChild(split);
            var fleet = new ScrollContainer { CustomMinimumSize=new(320,600),HorizontalScrollMode=ScrollContainer.ScrollMode.Disabled };
            split.AddChild(fleet);
            var list = Styles.Column(8);
            fleet.AddChild(Styles.Grow(list));
            void Group(string heading, List<GarageRow> of)
            {
                if (of.Count == 0) return;
                list.AddChild(FrontierPanel.Heading($"{heading}   /   {of.Count}"));
                foreach (GarageRow r in of)
                {
                    var b = GameUI.Entry(r.Name,r.Def?.Moves=="air" ? "Ship" : "Ground",r==shown,
                        () => { _selected = r.Id; Status = ""; Refresh(); });
                    b.TooltipText = $"{r.Name}\n{r.Where}";
                    list.AddChild(b);
                    list.AddChild(Wrapped(r.Where,17,r.Alarm ? Styles.Danger : Styles.Dust));
                }
            }
            bool Near(GarageRow r) => port != null ? r.AtPort : r.Here;
            Group(port != null ? "At this port" : "Here", rows.FindAll(Near));
            Group("Elsewhere", rows.FindAll(r => !Near(r)));

            var body = GameUI.Card(split,18);
            body.AddThemeConstantOverride("separation",12);
            body.AddChild(new TextureRect
            {
                Texture = _icons.Get(shown.Def?.Id ?? ""), CustomMinimumSize = new(0, 142),
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
            });
            body.AddChild(Wrapped(shown.Name, 28, Styles.Cream));
            if (!string.IsNullOrEmpty(shown.Def?.Desc)) body.AddChild(Wrapped(shown.Def.Desc, 18, Styles.Dust));
            var facts=Styles.Row(10);
            body.AddChild(facts);
            GameUI.Tile(facts,"Location",shown.Where,GameUI.Ice);
            GameUI.Tile(facts,"Access",shown.Lock,shown.Alarm ? GameUI.Short : GameUI.Paper);
            GameUI.Tile(facts,"Cargo",!(shown.Def?.Cargo>0) ? "No hold" : shown.Here ?
                $"{shown.Kg:0.#} / {shown.Def.Cargo:0} kg" : $"{shown.Def.Cargo:0} kg capacity",GameUI.Gold);
            GameUI.Tile(facts,"Seats",shown.Def?.Seats.Count.ToString() ?? "—");
            if (shown.Here && shown.Def?.Cargo>0)
            {
                var (rail,fill)=Styles.Bar(Styles.Shield,10);
                Styles.SetFill(fill,Mathf.Clamp((float)(shown.Kg/shown.Def.Cargo),0,1));
                body.AddChild(rail);
            }
            bool ship=shown.Def?.Moves=="air";
            body.AddChild(FrontierPanel.Heading(ship ? "Flight controls" : "Driving controls"));
            string KeyOf(string id) => Binds.Name(Binds.Of(id));
            void Keys(params (string action,string one,string two)[] bindings)
            {
                var row=Styles.Row(12);
                body.AddChild(row);
                foreach (var (action,one,two) in bindings)
                {
                    var combo=KeyOf(one)+(two==null ? "" : " / "+KeyOf(two));
                    GameUI.Text(row,combo,GameUI.Gold,18);
                    Styles.Grow(GameUI.Text(row,action,GameUI.Paper,18,true));
                }
            }
            if (ship)
            {
                Keys(("Thrust","ship_forward","ship_back"),("Yaw","ship_left","ship_right"),("Roll","ship_roll_left","ship_roll_right"),("Lift","ship_up","ship_down"));
                Keys(("Engines","ship_power",null),("Boost","ship_boost",null),("Cruise","ship_cruise",null),("Exit","interact",null));
            }
            else Keys(("Drive","forward","back"),("Steer","left","right"),("Lights","lamp",null),("Lock","lock",null),("Exit","interact",null));
            var actions = Styles.Row(8);
            body.AddChild(actions);
            PortOffer offer = shown.Offer;
            var ask = FrontierPanel.Button(offer.Text, offer.Ask is PortAsk.Fetch or PortAsk.Store, () => Ask(shown));
            ask.Disabled = offer.Ask == PortAsk.Nothing;
            ask.CustomMinimumSize = new(190, 50);
            actions.AddChild(ask);
            actions.AddChild(Styles.Grow(Wrapped(offer.Note, 17, Styles.Dust)));
            if (Status != "") body.AddChild(Wrapped(Status, 18, Styles.Amber));
            if (shown.Pin == null) return;
            bool pinned = PinName() == PinOf(shown);
            actions.AddChild(FrontierPanel.Button(pinned ? "Unpin" : "Pin on map", !pinned, () => { TogglePin(shown); Refresh(); }));
        }

        public static string PinOf(GarageRow r) => "Your " + r.Name;

        private static Label Wrapped(string text, int size, Color color)
        {
            var label = FrontierPanel.Label(text, size, color);
            label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            return label;
        }
    }
}
