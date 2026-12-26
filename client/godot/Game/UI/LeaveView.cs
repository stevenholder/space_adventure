using System;
using Godot;

namespace SpaceAdventure.Game.UI
{
    /// <summary>What leaving now would cost, how long it still does, and the choice.</summary>
    public sealed class LeaveView : MenuPage
    {
        private Action _go;
        private Label _what, _when;
        private Button _leave;

        public LeaveView(Control root) : base(root, "Leave the fight?", 520, "S U N W A R D    /    D I V I D E") => Back = () => Show(false);

        public void Ask(Action go, LeaveCost cost, double left)
        {
            _go = go;
            Show(true);
            Set(cost, left);
        }

        public void Set(LeaveCost cost, double left)
        {
            (string title, string what, string when) = Words(cost, left);
            if (_what.Text != what) { SetTitle(title); _what.Text = what; _leave.Text = cost == LeaveCost.None ? "Leave" : "Leave anyway"; }
            if (_when.Text == when) return;
            _when.Text = when;
            _when.AddThemeColorOverride("font_color", new Color(cost == LeaveCost.None ? "8fe0a8" : FrontierPanel.Gold));
        }

        internal static (string Title, string What, string When) Words(LeaveCost cost, double left) => cost switch
        {
            LeaveCost.Body => ("Leave the fight?",
                "If you leave now, your body stays here for 10 seconds without you. It can be hurt, killed and looted.",
                $"Safe to leave in {Math.Max(1, (int)Math.Ceiling(left))} s, if nothing hits you"),
            LeaveCost.Bag => ("Leave while you are down?",
                "If you leave now, you die here: your bag drops for anybody to take, and your gear wears.",
                "Somebody may still revive you"),
            _ => ("Leave the game?", "The fight is over. Your character leaves with you.", "Safe to leave"),
        };

        protected override void Fill(VBoxContainer body)
        {
            Label Text(int size, Color color)
            {
                var l = FrontierPanel.Label("", size, color);
                l.AutowrapMode = TextServer.AutowrapMode.WordSmart;
                l.CustomMinimumSize = new(460, 0);
                body.AddChild(l);
                return l;
            }
            Button Row(string text, bool primary, Action press)
            {
                var b = FrontierPanel.Button(text, primary, press);
                b.CustomMinimumSize = new(0, 54);
                b.AddThemeFontSizeOverride("font_size", 19);
                body.AddChild(b);
                return b;
            }
            body.AddChild(Styles.Gap(4));
            _what = Text(18, new Color(FrontierPanel.White));
            _when = Text(17, new Color(FrontierPanel.Gold));
            body.AddChild(Styles.Gap(8));
            Row("Stay in the game", true, () => Show(false));
            _leave = Row("Leave anyway", false, () => { Show(false); _go(); });
            _leave.AddThemeColorOverride("font_color", new Color("ffac99"));
        }
    }
}
