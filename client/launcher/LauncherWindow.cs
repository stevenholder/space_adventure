// The launcher window (docs/GDD.md "Launcher"): 560×360, not resizable,
// centred, the game's palette and display font. A port of the Godot client's
// LauncherView, element for element: the header and build label, the account
// column on the left (Phase 16), the update line, bar, server line, PLAY and
// QUIT on the right. Built in code; the controller drives it through Set,
// SetLogin and SetServer, as Boot drove the old view.

using System;
using Avalonia;
using Avalonia.Controls;
using Avalonia.Input;
using Avalonia.Layout;
using Avalonia.Media;

namespace SpaceAdventure.Launch
{
    public sealed class LauncherWindow : Window
    {
        public const int W = 560, H = 360;

        // The game's palette (client/godot/Game/UI/Styles.cs, GDD table).
        public static readonly Color Ink = Color.Parse("#10131A");
        public static readonly Color Slate = Color.Parse("#1B2029");
        public static readonly Color Steel = Color.Parse("#2A3140");
        public static readonly Color Cream = Color.Parse("#E8E2D0");
        public static readonly Color Dust = Color.Parse("#9AA08E");
        public static readonly Color Amber = Color.Parse("#FFAE19");
        public static readonly Color Danger = Color.Parse("#FF4A3D");
        public static readonly Color Good = Color.Parse("#7FD18A");

        /// <summary>Staatliches, linked from client/godot/fonts.</summary>
        public static readonly FontFamily Display = new FontFamily("avares://SpaceAdventure/Assets/Fonts#Staatliches");

        private readonly TextBlock _build, _line, _server, _loginLine, _game;
        private readonly Border _bar;
        private readonly ColumnDefinition _fillCol, _restCol;
        private readonly Btn _play, _signIn, _create, _signOut;
        private readonly TextBox _email, _password;
        private readonly Control _form;
        private bool _loginAllowed; // PLAY's second gate: dark until SetLogin says signed in
        private bool _updateAllowed;
        private Login.State? _lastLogin;

        public LauncherWindow(Action onPlay, Action onQuit,
                              Action<string, string> onSignIn,
                              Action<string, string> onCreate,
                              Action onSignOut)
        {
            Title = "Space Adventure";
            Width = W;
            Height = H;
            CanResize = false;
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            Background = new SolidColorBrush(Ink);
            TextFieldTheme(this);

            var page = new Grid { RowDefinitions = new RowDefinitions("Auto,10,Auto,10,*"), Margin = new Thickness(18) };
            Content = page;

            // Header: the name, the build label right-aligned.
            var header = new Grid { ColumnDefinitions = new ColumnDefinitions("*,Auto") };
            header.Children.Add(Text("SPACE ADVENTURE", 28, Amber));
            _build = Text("", 12, Dust);
            _build.VerticalAlignment = VerticalAlignment.Center;
            Grid.SetColumn(_build, 1);
            header.Children.Add(_build);
            page.Children.Add(header);
            var rule = new Border { Height = 2, Background = new SolidColorBrush(Steel) }; // an ink rule vanishes on the ink page
            Grid.SetRow(rule, 2);
            page.Children.Add(rule);

            var columns = new Grid { ColumnDefinitions = new ColumnDefinitions("4*,16,6*") };
            Grid.SetRow(columns, 4);
            page.Children.Add(columns);

            // The account column (Phase 16): a fixed frame, so its contents
            // never widen it and the status column stays where Phase 15 put it.
            var account = new Border
            {
                Background = new SolidColorBrush(Slate),
                BorderBrush = new SolidColorBrush(Steel),
                BorderThickness = new Thickness(2),
                Padding = new Thickness(10),
                ClipToBounds = true,
            };
            columns.Children.Add(account);
            var col = new StackPanel { Spacing = 6 };
            account.Child = col;
            col.Children.Add(Text("ACCOUNT", 15, Cream));

            var form = new StackPanel { Spacing = 6 };
            _form = form;
            col.Children.Add(form);
            _email = Field("EMAIL", false);
            _password = Field("PASSWORD", true);
            form.Children.Add(_email);
            form.Children.Add(_password);
            void SignIn() => onSignIn?.Invoke((_email.Text ?? "").Trim(), _password.Text ?? "");
            void Submit(object s, KeyEventArgs e) { if (e.Key == Key.Enter && _signIn.Enabled) SignIn(); }
            _email.KeyDown += Submit;
            _password.KeyDown += Submit;
            var buttons = new Grid { ColumnDefinitions = new ColumnDefinitions("Auto,6,*") };
            _signIn = Btn.Primary("SIGN IN", 12, SignIn);
            _signIn.Height = 26;
            buttons.Children.Add(_signIn);
            _create = Btn.Secondary("CREATE ACCOUNT", () => onCreate?.Invoke((_email.Text ?? "").Trim(), _password.Text ?? ""));
            Grid.SetColumn(_create, 2);
            buttons.Children.Add(_create);
            form.Children.Add(buttons);

            _loginLine = Text("", 13, Dust);
            _loginLine.TextWrapping = TextWrapping.Wrap;
            col.Children.Add(_loginLine);

            _signOut = Btn.Secondary("SIGN OUT", () => onSignOut?.Invoke());
            _signOut.HorizontalAlignment = HorizontalAlignment.Left;
            _signOut.IsVisible = false;
            col.Children.Add(_signOut);

            // The status column: the line, the bar, the server line at the
            // top; PLAY and QUIT at the bottom.
            var status = new DockPanel();
            Grid.SetColumn(status, 2);
            columns.Children.Add(status);

            var quit = Btn.Primary("QUIT", 12, onQuit, danger: true);
            quit.Width = 72;
            quit.Height = 24;
            quit.HorizontalAlignment = HorizontalAlignment.Right;
            quit.Margin = new Thickness(0, 8, 0, 0);
            DockPanel.SetDock(quit, Dock.Bottom);
            status.Children.Add(quit);
            _play = Btn.Primary("PLAY", 22, onPlay);
            _play.Height = 48;
            DockPanel.SetDock(_play, Dock.Bottom);
            status.Children.Add(_play);

            var top = new StackPanel { Spacing = 8 };
            DockPanel.SetDock(top, Dock.Top);
            status.Children.Add(top);
            _line = Text("", 15, Cream);
            _line.TextWrapping = TextWrapping.Wrap;
            var lineBox = new Border { MinHeight = 40, Child = _line };
            _line.VerticalAlignment = VerticalAlignment.Bottom;
            top.Children.Add(lineBox);
            // The bar: a steel trough with an ink edge; the amber fill covers
            // it from the left, as the game's Styles.Bar does.
            var fill = new Grid { ColumnDefinitions = new ColumnDefinitions("0*,1*") };
            _fillCol = fill.ColumnDefinitions[0];
            _restCol = fill.ColumnDefinitions[1];
            fill.Children.Add(new Border { Background = new SolidColorBrush(Amber) });
            _bar = new Border
            {
                Height = 14,
                Background = new SolidColorBrush(Steel),
                BorderBrush = new SolidColorBrush(Ink),
                BorderThickness = new Thickness(2),
            };
            var trough = new Panel { Height = 14 };
            trough.Children.Add(_bar);
            trough.Children.Add(fill);
            _barRoot = trough;
            top.Children.Add(trough);
            top.Children.Add(new Control { Height = 4 });
            _server = Text("", 13, Dust);
            top.Children.Add(_server);
            // #208: why the last PLAY did not lead to a running game.
            _game = Text("", 12, Danger);
            _game.TextWrapping = TextWrapping.Wrap;
            _game.Inlines = new Avalonia.Controls.Documents.InlineCollection();
            _game.IsVisible = false;
            top.Children.Add(_game);
            status.Children.Add(new Control()); // the fill between the top and PLAY

            Closing += (_, e) => { if (!_closingAllowed) { e.Cancel = true; onQuit?.Invoke(); } };
        }

        private readonly Panel _barRoot;
        private bool _closingAllowed;

        /// <summary>The controller ends the app: the window's own close goes through QUIT.</summary>
        public void CloseForGood()
        {
            _closingAllowed = true;
            Close();
        }

        public void Set(Launcher model, string buildLabel)
        {
            if (_build.Text != buildLabel) _build.Text = buildLabel;
            string line = model.Line;
            if (_line.Text != line) _line.Text = line;
            float f = model.Fraction;
            _barRoot.Opacity = f < 0 ? 0 : 1; // keeps its room either way
            float shown = Math.Clamp(f, 0f, 1f);
            _fillCol.Width = new GridLength(shown, GridUnitType.Star);
            _restCol.Width = new GridLength(1 - shown, GridUnitType.Star);
            _updateAllowed = model.PlayEnabled;
            _play.Enabled = _updateAllowed && _loginAllowed;
        }

        /// <summary>Draws the account column per the GDD table; PLAY's sign-in gate.</summary>
        public void SetLogin(Login model)
        {
            Login.State st = model.Now;
            bool signedIn = st == Login.State.SignedIn;
            bool busy = st == Login.State.Busy;

            _form.IsVisible = !signedIn;
            _signOut.IsVisible = signedIn;
            _email.IsReadOnly = busy;
            _password.IsReadOnly = busy;
            _signIn.Enabled = !busy;
            _create.Enabled = !busy;
            // Cleared on entering Failed or SignedIn, not on every redraw:
            // a retype after a failure must survive the next SetLogin.
            if (st != _lastLogin && (st is Login.State.Failed or Login.State.SignedIn))
                _password.Text = "";
            _lastLogin = st;

            string line = model.Line;
            if (_loginLine.Text != line) _loginLine.Text = line;
            _loginLine.Foreground = new SolidColorBrush(st == Login.State.Failed ? Danger : Dust);

            _loginAllowed = model.PlayAllowed;
            _play.Enabled = _updateAllowed && _loginAllowed;
        }

        public void SetServer(string line)
        {
            if (_server.Text == line) return;
            _server.Text = line;
            _server.Foreground = new SolidColorBrush(line.Contains("ONLINE") ? Good : Danger);
        }

        /// <summary>
        /// The line under the server line: the game could not start or stopped
        /// (#208); null hides it. The detail is in the body font: Staatliches
        /// sets everything in capitals, and a library name or a path is case-sensitive.
        /// </summary>
        public void SetGame((string Head, string Detail)? line)
        {
            _game.IsVisible = line != null;
            if (line == _shownGame) return;
            _shownGame = line;
            _game.Inlines.Clear();
            if (line is not { } l) return;
            _game.Inlines.Add(new Avalonia.Controls.Documents.Run(l.Head));
            if (string.IsNullOrEmpty(l.Detail)) return;
            _game.Inlines.Add(new Avalonia.Controls.Documents.Run(" · "));
            _game.Inlines.Add(new Avalonia.Controls.Documents.Run(l.Detail) { FontFamily = FontFamily.Default, FontSize = 11 });
        }

        private (string, string)? _shownGame;

        /// <summary>Both gates open: what a click on PLAY would do (the shot rig and --autoplay read it).</summary>
        public bool PlayEnabled => _play.Enabled;
        public void FocusPlay() => _play.Focus();

        private static TextBlock Text(string text, double size, Color color) => new TextBlock
        {
            Text = text,
            FontFamily = Display,
            FontSize = size,
            Foreground = new SolidColorBrush(color),
            VerticalAlignment = VerticalAlignment.Center,
        };

        private static TextBox Field(string placeholder, bool secret)
        {
            var f = new TextBox
            {
                PlaceholderText = placeholder,
                Height = 28,
                MinHeight = 28,
                FontSize = 14,
                Padding = new Thickness(8, 4),
                VerticalContentAlignment = VerticalAlignment.Center,
                CornerRadius = new CornerRadius(3),
                BorderThickness = new Thickness(0),
            };
            if (secret) f.PasswordChar = '•';
            return f;
        }

        /// <summary>The fields look like the game's (Godot's dark LineEdit) in every state, focus included.</summary>
        private static void TextFieldTheme(Window w)
        {
            var bg = new SolidColorBrush(Color.Parse("#14171D"));
            var fg = new SolidColorBrush(Cream);
            var hint = new SolidColorBrush(Color.Parse("#99E0E0E0")); // Godot's LineEdit placeholder: the font colour at 60 %
            foreach (string k in new[] { "TextControlBackground", "TextControlBackgroundPointerOver", "TextControlBackgroundFocused", "TextControlBackgroundDisabled" })
                w.Resources[k] = bg;
            foreach (string k in new[] { "TextControlForeground", "TextControlForegroundPointerOver", "TextControlForegroundFocused", "TextControlForegroundDisabled" })
                w.Resources[k] = fg;
            foreach (string k in new[] { "TextControlPlaceholderForeground", "TextControlPlaceholderForegroundPointerOver", "TextControlPlaceholderForegroundFocused", "TextControlPlaceholderForegroundDisabled" })
                w.Resources[k] = hint;
            w.Resources["TextControlPlaceholderOpacity"] = 1.0;
            foreach (string k in new[] { "TextControlBorderBrush", "TextControlBorderBrushPointerOver", "TextControlBorderBrushFocused", "TextControlBorderBrushDisabled" })
                w.Resources[k] = Brushes.Transparent;
            w.Resources["TextControlSelectionHighlightColor"] = new SolidColorBrush(Steel);
        }
    }

    /// <summary>
    /// A style-guide button drawn by hand (the game's Styles.Button and the
    /// launcher's Secondary): a flat face with a 2 px ink edge, display-font
    /// text, tinted on hover and press, steel with dust text when disabled.
    /// </summary>
    public sealed class Btn : Border
    {
        private readonly TextBlock _label;
        private readonly Color _face, _text;
        private readonly float _hover;
        private readonly Color _offFace;
        private bool _enabled = true, _over, _down;
        private readonly Action _onPressed;

        private Btn(string text, double size, Color face, Color textColor, float hover, Color offFace, Action onPressed)
        {
            _face = face;
            _text = textColor;
            _hover = hover;
            _offFace = offFace;
            _onPressed = onPressed;
            BorderBrush = new SolidColorBrush(LauncherWindow.Ink);
            BorderThickness = new Thickness(2);
            Padding = new Thickness(8, 2);
            Cursor = new Cursor(StandardCursorType.Hand);
            _label = new TextBlock
            {
                Text = text,
                FontFamily = LauncherWindow.Display,
                FontSize = size,
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
            };
            Child = _label;
            PointerEntered += (_, _) => { _over = true; Paint(); };
            PointerExited += (_, _) => { _over = false; _down = false; Paint(); };
            PointerPressed += (_, e) => { if (e.GetCurrentPoint(this).Properties.IsLeftButtonPressed) { _down = true; Paint(); } };
            PointerReleased += (_, _) =>
            {
                bool click = _down && _over && _enabled;
                _down = false;
                Paint();
                if (click) _onPressed?.Invoke();
            };
            // Keyboard: a tab stop, Enter or Space presses it, and focus shows
            // as a double outline (cream edge, outer ring) per UI_DESIGN_SYSTEM.
            Focusable = true;
            KeyDown += (_, e) =>
            {
                if (e.Key is not (Key.Enter or Key.Space) || !_enabled) return;
                e.Handled = true;
                _onPressed?.Invoke();
            };
            GotFocus += (_, _) => Paint();
            LostFocus += (_, _) => Paint();
            Paint();
        }

        /// <summary>Amber (or danger) face, ink text; disabled is steel with dust text.</summary>
        public static Btn Primary(string text, double size, Action onPressed, bool danger = false) =>
            new Btn(text, size, danger ? LauncherWindow.Danger : LauncherWindow.Amber, LauncherWindow.Ink, 1.08f, LauncherWindow.Steel, onPressed);

        /// <summary>A small steel button beside the amber primary (CREATE ACCOUNT, SIGN OUT).</summary>
        public static Btn Secondary(string text, Action onPressed)
        {
            var b = new Btn(text, 11, LauncherWindow.Steel, LauncherWindow.Cream, 1.25f, Scale(LauncherWindow.Steel, 0.8f), onPressed);
            b.Padding = new Thickness(6, 2);
            b.Height = 26;
            return b;
        }

        public bool Enabled
        {
            get => _enabled;
            set { if (_enabled == value) return; _enabled = value; Focusable = value; Paint(); }
        }

        private void Paint()
        {
            Color face = !_enabled ? _offFace : _down && _over ? Scale(_face, 0.85f) : _over ? Scale(_face, _hover) : _face;
            Background = new SolidColorBrush(face);
            _label.Foreground = new SolidColorBrush(_enabled ? _text : LauncherWindow.Dust);
            BorderBrush = new SolidColorBrush(IsFocused ? LauncherWindow.Cream : LauncherWindow.Ink);
            BoxShadow = IsFocused ? new BoxShadows(new BoxShadow { Spread = 2, Color = LauncherWindow.Amber }) : default;
        }

        private static Color Scale(Color c, float k) => Color.FromRgb(
            (byte)Math.Min(255, c.R * k), (byte)Math.Min(255, c.G * k), (byte)Math.Min(255, c.B * k));
    }
}
