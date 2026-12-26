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
            var list = Styles.Column(8);
            list.CustomMinimumSize = new(250, 0);
            split.AddChild(list);
            void Group(string heading, List<GarageRow> of)
            {
                if (of.Count == 0) return;
                list.AddChild(FrontierPanel.Heading($"{heading}   /   {of.Count}"));
                foreach (GarageRow r in of)
                {
                    var b = FrontierPanel.Button(r.Name, r == shown, () => { _selected = r.Id; Status = ""; Refresh(); });
                    b.Alignment = HorizontalAlignment.Left;
                    b.CustomMinimumSize = new(0, 46);
                    b.ClipText = true;
                    b.TooltipText = $"{r.Name}\n{r.Where}";
                    list.AddChild(b);
                    list.AddChild(FrontierPanel.Label("  " + r.Where, 15, r.Alarm ? Styles.Danger : Styles.Dust));
                }
            }
            bool Near(GarageRow r) => port != null ? r.AtPort : r.Here;
            Group(port != null ? "At this port" : "Here", rows.FindAll(Near));
            Group("Elsewhere", rows.FindAll(r => !Near(r)));

            var pane = new PanelContainer();
            pane.AddThemeStyleboxOverride("panel", FrontierPanel.Surface("102938", "35566a", 20));
            split.AddChild(Styles.Grow(pane));
            var body = Styles.Column(12);
            pane.AddChild(body);
            body.AddChild(new TextureRect
            {
                Texture = _icons.Get(shown.Def?.Id), CustomMinimumSize = new(0, 230),
                ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
            });
            body.AddChild(Wrapped(shown.Name, 28, Styles.Cream));
            if (!string.IsNullOrEmpty(shown.Def?.Desc)) body.AddChild(Wrapped(shown.Def.Desc, 18, Styles.Dust));
            body.AddChild(FrontierPanel.Heading("Status"));
            void Fact(string name, string value, Color color)
            {
                if (string.IsNullOrEmpty(value)) return;
                var row = Styles.Row(10);
                var label = FrontierPanel.Label(name, 17, Styles.Dust);
                label.CustomMinimumSize = new(80, 0);
                row.AddChild(label);
                row.AddChild(Styles.Grow(Wrapped(value, 17, color)));
                body.AddChild(row);
            }
            Fact("Where", shown.Where, Styles.Cream);
            Fact("Lock", shown.Lock, shown.Alarm ? Styles.Danger : Styles.Cream);
            Fact("Hold", !(shown.Def?.Cargo > 0) ? "none" : shown.Here ? $"{shown.Kg:0} / {shown.Def.Cargo:0} kg" : $"takes {shown.Def.Cargo:0} kg", Styles.Cream);
            Fact("Seats", shown.Def?.Seats.Count.ToString(), Styles.Cream);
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
