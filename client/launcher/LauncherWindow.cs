// Sunward Divide. The controller retains account, update and process ownership.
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
        public const int W = 1024, H = 576;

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
            Title = "Sunward Divide";
            using (var icon = Avalonia.Platform.AssetLoader.Open(new Uri("avares://SpaceAdventure/icon.ico")))
                Icon = new WindowIcon(icon);
            Width = W;
            Height = H;
            CanResize = false;
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            Background = new SolidColorBrush(Ink);
            TextFieldTheme(this);

            var canvas = new Grid { Width = W, Height = H };
            Content = new Viewbox { Child = canvas, Stretch = Stretch.Uniform };
            using var stream = Avalonia.Platform.AssetLoader.Open(new Uri("avares://SpaceAdventure/Dawn.png"));
            var art = new Avalonia.Media.Imaging.Bitmap(stream);
            Closed += (_, _) => art.Dispose();
            canvas.Children.Add(new Image { Source = art, Stretch = Stretch.UniformToFill });
            var fade = new LinearGradientBrush { StartPoint = new RelativePoint(0,0,RelativeUnit.Relative),
                EndPoint = new RelativePoint(1,0,RelativeUnit.Relative) };
            fade.GradientStops.Add(new GradientStop(Color.Parse("#FA061426"),0));
            fade.GradientStops.Add(new GradientStop(Color.Parse("#EA08192C"),.29));
            fade.GradientStops.Add(new GradientStop(Color.Parse("#0008192C"),.58));
            canvas.Children.Add(new Border { Background = fade });
            var page = new Grid { Margin = new Thickness(44,42,0,0), Width = 304, Height = 445,
                VerticalAlignment = VerticalAlignment.Top, HorizontalAlignment = HorizontalAlignment.Left,
                RowDefinitions = new RowDefinitions("86,*,Auto") };
            canvas.Children.Add(page);
            page.Children.Add(Wordmark());

            var account = new StackPanel { Spacing = 12, VerticalAlignment = VerticalAlignment.Center };
            Grid.SetRow(account,1);
            page.Children.Add(account);
            _loginLine = Text("",15,Cream);
            _loginLine.FontFamily = FontFamily.Default;
            _loginLine.TextTrimming = TextTrimming.CharacterEllipsis;
            account.Children.Add(_loginLine);
            var form = new StackPanel { Spacing = 12 };
            _form = form;
            account.Children.Add(form);
            _email = Field("Email address",false);
            _password = Field("Password",true);
            form.Children.Add(_email);
            form.Children.Add(_password);
            void SignIn() => onSignIn?.Invoke((_email.Text ?? "").Trim(), _password.Text ?? "");
            void Submit(object s, KeyEventArgs e)
            {
                if (e.Key != Key.Enter || !_signIn.Enabled) return;
                e.Handled = true;
                SignIn();
            }
            _email.KeyDown += Submit;
            _password.KeyDown += Submit;
            _signIn = Btn.Primary("SIGN IN",22,SignIn);
            _signIn.Height = 46;
            form.Children.Add(_signIn);
            _create = Btn.Secondary("CREATE ACCOUNT", () => onCreate?.Invoke((_email.Text ?? "").Trim(), _password.Text ?? ""));
            form.Children.Add(_create);
            _play = Btn.Primary("PLAY",32,onPlay);
            _play.Height = 64;
            account.Children.Add(_play);
            _signOut = Btn.Secondary("SIGN OUT",() => onSignOut?.Invoke());
            _signOut.IsVisible = false;
            account.Children.Add(_signOut);

            var status = new StackPanel { Spacing = 7 };
            Grid.SetRow(status,2);
            page.Children.Add(status);
            // #208: why the last PLAY did not lead to a running game. Nearest
            // PLAY, above the update line; the block grows upwards.
            _game = Text("",15,Danger);
            _game.TextWrapping = TextWrapping.Wrap;
            _game.Inlines = new Avalonia.Controls.Documents.InlineCollection();
            _game.IsVisible = false;
            status.Children.Add(_game);
            _line = Text("",16,Cream);
            _line.TextWrapping = TextWrapping.Wrap;
            status.Children.Add(_line);
            var fill = new Grid { ColumnDefinitions = new ColumnDefinitions("0*,1*"), Height = 5,
                Background = new SolidColorBrush(Steel) };
            _fillCol = fill.ColumnDefinitions[0];
            _restCol = fill.ColumnDefinitions[1];
            _bar = new Border { Background = new SolidColorBrush(Amber) };
            fill.Children.Add(_bar);
            _barRoot = fill;
            status.Children.Add(fill);

            var footer = new Grid { Background = new SolidColorBrush(Color.Parse("#EF061323")),
                ColumnDefinitions = new ColumnDefinitions("44,*,Auto,26,86,30"),
                VerticalAlignment = VerticalAlignment.Bottom, Height = 60 };
            canvas.Children.Add(footer);
            void Footer(Control control,int column)
            {
                Grid.SetColumn(control,column);
                footer.Children.Add(control);
            }
            _server = Text("",17,Good);
            Footer(_server,1);
            _build = Text("",15,Color.Parse("#BCC9D9"));
            Footer(_build,2);
            Footer(Btn.Secondary("QUIT",() => onQuit?.Invoke()),4);

            Closing += (_, e) => { if (!_closingAllowed) { e.Cancel = true; onQuit?.Invoke(); } };
        }

        private readonly Panel _barRoot;

        // The broken orbital ring, star and cut lettering are independent of the key art.
        private static Control Wordmark()
        {
            var panel = new Canvas { Width = 304, Height = 76 };
            void Shape(string path, Color color, double x, double y)
            {
                var glyph = new Avalonia.Controls.Shapes.Path { Data = Geometry.Parse(path),
                    Fill = new SolidColorBrush(color) };
                Canvas.SetLeft(glyph,x);
                Canvas.SetTop(glyph,y);
                panel.Children.Add(glyph);
            }
            var ivory = Color.Parse("#F4EFDD");
            Shape("M 10,59 A 35,35 0 0 1 60,10 L 56,14 A 29,29 0 0 0 14,55 L 27,46 4,72 Z M 66,17 A 35,35 0 0 1 16,66 L 20,62 A 29,29 0 0 0 62,21 L 49,30 72,4 Z",ivory,0,0);
            Shape("M 38,25 L 41,35 51,38 41,41 38,51 35,41 25,38 35,35 Z",Amber,0,0);
            string[] letters = {
                "M 27,0 H 5 L 0,5 V 12 L 5,16 H 21 V 21 H 0 V 27 H 23 L 28,22 V 14 L 23,10 H 7 V 6 H 27 Z",
                "M 0,0 H 7 V 19 L 9,21 H 19 L 21,19 V 0 H 28 V 21 L 22,27 H 6 L 0,21 Z",
                "M 0,27 V 0 H 7 L 21,17 V 0 H 28 V 27 H 21 L 7,10 V 27 Z",
                "M 0,0 H 7 L 11,17 16,6 H 20 L 25,17 29,0 H 36 L 29,27 H 23 L 18,16 13,27 H 7 Z",
                "M 0,27 L 12,0 H 20 L 32,27 H 24 L 22,22 H 10 L 8,27 Z M 12,16 H 20 L 16,7 Z",
                "M 0,27 V 0 H 23 L 28,5 V 14 L 23,18 30,27 H 21 L 14,18 H 7 V 27 Z M 7,6 V 12 H 21 V 6 Z",
                "M 0,0 H 21 L 28,7 V 20 L 21,27 H 0 Z M 7,6 V 21 H 18 L 21,18 V 9 L 18,6 Z"
            };
            int[] positions = {86,117,148,179,215,250,283};
            for (int i=0;i<letters.Length;i++) Shape(letters[i],ivory,positions[i],12);
            var divide = Text("D I V I D E",19,Amber);
            divide.LetterSpacing = 12;
            divide.FontFamily = FontFamily.Default;
            divide.FontWeight = FontWeight.Bold;
            Canvas.SetLeft(divide,86);
            Canvas.SetTop(divide,44);
            panel.Children.Add(divide);
            return panel;
        }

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
            _play.IsVisible = signedIn;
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

            string line = signedIn && !string.IsNullOrWhiteSpace(model.Email) ? model.Email : model.Line;
            if (_loginLine.Text != line) _loginLine.Text = line;
            _loginLine.Foreground = new SolidColorBrush(st == Login.State.Failed ? Color.Parse("#FF9587") : Cream);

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
        /// The line above the update line: the game could not start or stopped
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
            _game.Inlines.Add(new Avalonia.Controls.Documents.Run(l.Detail) { FontFamily = FontFamily.Default, FontSize = 13 });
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
                Height = 42,
                MinHeight = 42,
                FontSize = 14,
                Padding = new Thickness(8, 4),
                VerticalContentAlignment = VerticalAlignment.Center,
                CornerRadius = new CornerRadius(3),
                BorderThickness = new Thickness(1),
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
                w.Resources[k] = new SolidColorBrush(k.Contains("Focused") ? Amber : Color.Parse("#51657A"));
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
            var b = new Btn(text, 17, LauncherWindow.Steel, LauncherWindow.Cream, 1.25f, Scale(LauncherWindow.Steel, 0.8f), onPressed);
            b.Padding = new Thickness(6, 2);
            b.Height = 39;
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
