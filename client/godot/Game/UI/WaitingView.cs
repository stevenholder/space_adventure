using System;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>
    /// The screen of a player who waits in the login line
    /// (docs/PLAYER-LIMITS.md "What the player sees"): what is full, the place
    /// in the line, the expected wait and the way back. The character stands
    /// beside it, on the select's stage.
    /// </summary>
    public sealed class WaitingView
    {
        private readonly CanvasLayer _layer;
        private readonly Label _title, _place, _of, _wait, _note;

        /// <summary>Boot sets it: back to the characters, or out of the game.</summary>
        public WaitingView(Node parent, string name, string back, System.Action onBack)
        {
            _layer = new CanvasLayer { Name = "Waiting", Layer = 210 };   // over the start-up picture
            parent.AddChild(_layer);
            var column = new ColorRect { Color = Color.FromHtml("#0D1926"), MouseFilter = Control.MouseFilterEnum.Stop };
            column.AnchorBottom = 1;
            column.AnchorRight = CharactersView.ListShare;
            _layer.AddChild(column);
            var edge = new ColorRect { Color = Color.FromHtml("#385064"), MouseFilter = Control.MouseFilterEnum.Ignore };
            edge.AnchorLeft = edge.AnchorRight = edge.AnchorBottom = 1;
            edge.OffsetLeft = -2;
            column.AddChild(edge);
            var margin = new MarginContainer();
            margin.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            foreach (string side in new[] { "left", "right" }) margin.AddThemeConstantOverride("margin_" + side, 64);
            foreach (string side in new[] { "top", "bottom" }) margin.AddThemeConstantOverride("margin_" + side, 44);
            column.AddChild(margin);
            var page = Styles.Column(14);
            margin.AddChild(page);

            var brand = Styles.Display_("SUNWARD DIVIDE", 22, Styles.Amber);
            Styles.LetterSpacing(brand, 5);
            page.AddChild(brand);
            _title = Line(page, 54, Styles.Cream);
            var rule = Styles.Rule();
            rule.Color = Styles.Steel;
            rule.CustomMinimumSize = new Vector2(0, 3);
            page.AddChild(rule);
            page.AddChild(Styles.Grow(new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore }));
            var who = Line(page, 26, Styles.Dust);
            who.Text = name;
            who.Visible = name != "";
            _place = Line(page, 132, Styles.Amber);
            _of = Line(page, 32, Styles.Cream);
            _wait = Line(page, 26, Styles.Dust);
            page.AddChild(Styles.Grow(new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore }));
            _note = Line(page, 20, Styles.Dust);
            page.AddChild(Styles.Gap(6));
            page.AddChild(CharactersView.Secondary(back, 22, 60, onBack));
        }

        private static Label Line(Control page, int size, Color color)
        {
            var l = Styles.Display_("", size, color);
            l.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            page.AddChild(l);
            return l;
        }

        /// <summary>Where the player stands; connected false while the line is being reached again.</summary>
        public void Set(Queue q, bool connected)
        {
            Txt(_title, q.For == Queue.Game ? "THE GAME IS FULL" : $"{PlaceName(q.Place).ToUpperInvariant()} IS FULL");
            Txt(_place, Nth(q.Position));
            Txt(_of, q.Of > 1 ? $"IN LINE, OF {q.Of}" : "IN LINE");
            Txt(_wait, connected ? Wait(q.Seconds) : "Connection lost. Trying to get back to your place…");
            Txt(_note, "You go in by yourself when it is your turn. If your connection drops, your place is kept for a minute.");
        }

        /// <summary>No room in the line either, or nobody to ask: tried again by itself.</summary>
        public void Refused()
        {
            Txt(_title, "CAN'T JOIN RIGHT NOW");
            Txt(_place, "");
            Txt(_of, "The game is too full to wait in line, or this place is restarting.");
            Txt(_wait, "Trying again every few seconds…");
            Txt(_note, "");
        }

        public void Free() => _layer.QueueFree();

        internal static string Wait(int seconds) => seconds switch
        {
            <= 0 => "",
            < 60 => "Less than a minute to go",
            < 90 => "About a minute to go",
            < 5400 => $"About {Math.Round(seconds / 60.0)} minutes to go",
            _ => $"About {Math.Round(seconds / 3600.0)} hours to go",
        };

        internal static string Nth(int n) => n + (n / 10 % 10 == 1 ? "th" : (n % 10) switch { 1 => "st", 2 => "nd", 3 => "rd", _ => "th" });

        /// <summary>The data with the places' names comes only with the world.</summary>
        internal static string PlaceName(string id) => id switch
        {
            "conflict" => "Contested Frontier",
            "space" => "Open space",
            null or "" => "This place",
            _ => char.ToUpperInvariant(id[0]) + id[1..],
        };

        private static void Txt(Label l, string s)
        {
            if (l.Text != s) l.Text = s;
            if (l.Visible != (s != "")) l.Visible = s != "";
        }
    }
}
