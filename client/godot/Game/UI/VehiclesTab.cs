// All of the player's vehicles beside the backpack, to look at anywhere
// (docs/HANGARS.md "The VEHICLES tab"). Laid out like the missions. Taking out
// and storing come with the kiosks.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>One of ours for the screen. Pin is null where it cannot be pinned.</summary>
    public sealed record GarageRow(string Id, string Name, string Where, string Lock, bool Here, bool Alarm, VehicleDef Def, Vector3? Pin);

    public sealed class VehiclesTab
    {
        private readonly Icons _icons;
        private string _selected;

        public Func<List<GarageRow>> Rows;
        public Func<string> PinName;
        public System.Action<GarageRow> TogglePin;
        public System.Action Refresh;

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
            GarageRow shown = rows.Find(r => r.Id == _selected) ?? rows.Find(r => r.Here) ?? rows[0];
            _selected = shown.Id;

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
                    var b = FrontierPanel.Button(r.Name, r == shown, () => { _selected = r.Id; Refresh(); });
                    b.Alignment = HorizontalAlignment.Left;
                    b.CustomMinimumSize = new(0, 46);
                    b.ClipText = true;
                    b.TooltipText = $"{r.Name}\n{r.Where}";
                    list.AddChild(b);
                    list.AddChild(FrontierPanel.Label("  " + r.Where, 15, r.Alarm ? Styles.Danger : Styles.Dust));
                }
            }
            Group("Here", rows.FindAll(r => r.Here));
            Group("Elsewhere", rows.FindAll(r => !r.Here));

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
            Fact("Hold", shown.Def?.Cargo > 0 ? $"takes {shown.Def.Cargo:0} kg" : "none", Styles.Cream);
            Fact("Seats", shown.Def?.Seats.Count.ToString(), Styles.Cream);
            if (shown.Pin == null) return;
            bool pinned = PinName() == PinOf(shown);
            var actions = Styles.Row(8);
            actions.Alignment = BoxContainer.AlignmentMode.End;
            actions.AddChild(FrontierPanel.Button(pinned ? "Unpin" : "Pin on map", !pinned, () => { TogglePin(shown); Refresh(); }));
            body.AddChild(actions);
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
