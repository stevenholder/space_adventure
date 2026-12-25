// The launcher's behaviour (docs/GDD.md "Launcher"): the update step, the
// account column's calls, the server line, PLAY, and the wait for the game.
// A port of what the Godot client's Boot did while it hosted the launcher,
// plus what being a separate process adds:
//
//   - PLAY starts game/<exe> beside this one with our arguments, the session
//     already in sa.cfg (SaCfg), SA_BUILD_VERSION and SA_UPDATE_MARKER in its
//     environment; the window hides and this process waits, hidden, until the
//     game exits (a Linux AppImage unmounts when its main process ends).
//   - While the game runs the feed is re-checked every SA_UPDATE_EVERY s
//     (300); a downloaded update writes its version into the marker file and
//     the game's HUD offers the restart.
//   - The game exits 64 (HandBack: SIGN OUT, a dead session): the window
//     comes back. 0: a downloaded update is applied, and we exit. Anything
//     else (a crash): the window comes back saying so (#208).
//   - A second launcher (Program, #201) exits at once and leaves
//     launcher.show: a visible window comes to the front; a hidden one
//     (the game running) ignores it.

using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Net.Http;
using System.Text;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Threading;
using Velopack;

namespace SpaceAdventure.Launch
{
    public sealed class Controller
    {
        /// <summary>The game's exit code for "back to the launcher" (SIGN OUT, a 401). 0 and 1 are the game's own.</summary>
        public const int HandBack = 64;

        /// <summary>Where releases are published (tools/release/downloads.sh; the site reads it too).</summary>
        private const string Downloads = "https://downloads.sunwarddivide.com";
        private const int CheckBudgetMs = 5000;
        private const int AccountBudgetMs = 5000;
        /// <summary>
        /// A download whose progress has not moved for this long is abandoned
        /// (Offline, PLAY lit). Velopack reports whole percents only: 120 s per
        /// percent of a ~250 MB full package is a ~20 KB/s floor; 30 s wrongly
        /// failed anything under ~80 KB/s.
        /// </summary>
        public static readonly TimeSpan StallLimit = TimeSpan.FromSeconds(120);

        /// <summary>
        /// A deploy publishes its release a few minutes after the server
        /// restarts, so a running game hears of it soon after.
        /// SA_UPDATE_EVERY (seconds) shortens it for a test.
        /// </summary>
        private static readonly double UpdateEvery =
            double.TryParse(Environment.GetEnvironmentVariable("SA_UPDATE_EVERY"), NumberStyles.Float, CultureInfo.InvariantCulture, out double e) ? e : 300;

        private static readonly HttpClient StatsHttp = new HttpClient { Timeout = TimeSpan.FromSeconds(3) };
        /// <summary>Sign in, register, logout; each call carries its own 5 s budget.</summary>
        private static readonly HttpClient AccountHttp = new HttpClient { Timeout = TimeSpan.FromSeconds(10) };

        private readonly IClassicDesktopStyleApplicationLifetime _desktop;
        private readonly string[] _args;
        private readonly string[] _gameArgs;
        private readonly string _serverUrl;
        private readonly string _cfg = SaCfg.DefaultPath();
        private readonly string _marker = Path.Combine(SaCfg.UserDir(), "update-ready");
        private readonly string _show = Path.Combine(SaCfg.UserDir(), Program.ShowFile);
        private readonly Launcher _launch = new Launcher();
        private readonly Login _login = new Login();
        private LauncherWindow _window;
        private DispatcherTimer _timer;
        private bool _autoplay;
        /// <summary>--autoplay was given: nobody is at the window, so a game that cannot start or crashes ends us (#208).</summary>
        private readonly bool _rig;
        /// <summary>Why the last PLAY did not lead to a running game (#208), shown in the window's status text; null when nothing went wrong.</summary>
        private (string Head, string Detail)? _gameLine;
        private DateTime _nextStats;
        private bool _statsBusy;

        /// <summary>Set once installed: the feed this run keeps watching.</summary>
        private UpdateManager _mgr;
        /// <summary>An update downloaded while the game ran, applied when it exits.</summary>
        private UpdateInfo _ready;
        private Process _game;

        public Controller(IClassicDesktopStyleApplicationLifetime desktop, string[] args)
        {
            _desktop = desktop;
            _args = args;
            _gameArgs = Program.GameArgs(args);
            _serverUrl = Program.ServerUrl(args);
            _autoplay = _rig = Array.IndexOf(args, "--autoplay") >= 0;
        }

        public void Start()
        {
            Log.Open(LogFile());
            Log.Line($"launcher: start, server {_serverUrl}, game {GameExe()}");
            if (Program.Unguarded != null) Log.Line($"launcher: no single-launcher lock ({Program.Unguarded}), running unguarded");
            TryDelete(_marker); // a marker from a run that ended without applying is stale
            TryDelete(_show);
            _window = new LauncherWindow(Play, () => Exit(0),
                (email, pw) => _ = SignIn(email, pw, false),
                (email, pw) => _ = SignIn(email, pw, true),
                SignOut);
            _window.SetServer("SERVER · …");
            LoadLogin();
            Redraw();
            _window.Show();
            Program.WindowUp = true;
            _timer = new DispatcherTimer(TimeSpan.FromMilliseconds(100), DispatcherPriority.Normal, (_, _) => Tick());
            _timer.Start();
            _ = UpdateStep();
        }

        /// <summary>
        /// The account column from sa.cfg: a session and email are signed in
        /// with no request. An email without a session is the game's 401
        /// hand-back (it keeps the email for exactly this): SIGNED OUT · sign
        /// in again, once, then the email goes too.
        /// </summary>
        private void LoadLogin()
        {
            string session = SaCfg.Read(_cfg, "session"), email = SaCfg.Read(_cfg, "email");
            _login.SignOut();
            if (session != "" && email != "") _login.Remembered(email);
            else if (email != "")
            {
                _login.Refused();
                SaCfg.Write(_cfg, null, "email");
            }
        }

        private void Redraw()
        {
            _window.Set(_launch, BuildLabel(_mgr));
            _window.SetLogin(_login);
            _window.SetGame(_gameLine);
        }

        /// <summary>The window's frame: the models onto the view, the server poll, the rig's PLAY.</summary>
        private void Tick()
        {
            if (!_window.IsVisible) return;
            if (Program.TakeSignal(_show))
            {
                if (_window.WindowState == Avalonia.Controls.WindowState.Minimized) _window.WindowState = Avalonia.Controls.WindowState.Normal;
                _window.Activate();
                Log.Line("launcher: a second launcher started, window to the front");
            }
            Redraw();
            // Rig: --autoplay presses PLAY the first time both gates open,
            // so the launcher → game path runs with nobody at the window.
            if (_autoplay && _window.PlayEnabled) { _autoplay = false; Play(); return; }
            if (_statsBusy || DateTime.UtcNow < _nextStats) return;
            _nextStats = DateTime.UtcNow.AddSeconds(10);
            _ = PollStats();
        }

        // ---- the update (GDD "Launcher": the six-state table) ---------------

        /// <summary>
        /// An installed client (Setup.exe / AppImage) updates itself from the
        /// downloads address; deploy.yml publishes the feed. A loose build is
        /// not installed (DevBuild). The check gets 5 s; a timeout, a throw,
        /// a failed or stalled download is Offline and plays the installed
        /// build: an unreachable feed must never keep anyone out of the game.
        /// </summary>
        private async Task UpdateStep()
        {
            try
            {
                UpdateManager mgr = Manager();
                if (!mgr.IsInstalled)
                {
                    Log.Line("update: not installed, no update check");
                    _launch.NotInstalled();
                    return;
                }
                _mgr = mgr;
                Task<UpdateInfo> check = mgr.CheckForUpdatesAsync();
                if (await Task.WhenAny(check, Task.Delay(CheckBudgetMs)) != check)
                {
                    _ = check.ContinueWith(t => _ = t.Exception, TaskContinuationOptions.OnlyOnFaulted);
                    throw new TimeoutException($"no answer in {CheckBudgetMs / 1000} s");
                }
                if (await check is not { } found)
                {
                    Log.Line($"update: up to date ({mgr.CurrentVersion})");
                    _launch.Current(mgr.CurrentVersion?.ToString());
                    return;
                }
                Log.Line($"update: {mgr.CurrentVersion} -> {found.TargetFullRelease.Version}");
                UpdateInfo update = await SignedByUs(found);
                _launch.Found(update.TargetFullRelease.Version.ToString());
                await Download(mgr, update, p => Dispatcher.UIThread.Post(() => _launch.Progress(p)));
                _launch.Downloaded();
                await RestartInto(update);
            }
            catch (Exception e)
            {
                Log.Line($"update: skipped ({e.Message})");
                _launch.Failed(e.Message);
            }
        }

        // SA_UPDATE_SOURCE: a local dir or URL feed, for testing an update end to end.
        private static string TestFeed => Environment.GetEnvironmentVariable("SA_UPDATE_SOURCE") is { Length: > 0 } feed ? feed : null;

        private static UpdateManager Manager() => new UpdateManager(TestFeed ?? Downloads);

        /// <summary>What of an update may be downloaded (Signed.cs). Throws if we did not sign it.</summary>
        private static Task<UpdateInfo> SignedByUs(UpdateInfo update) =>
            Signed.Only(update, Signed.Channel, Signed.Beside(TestFeed ?? Downloads), Signed.Keys(TestFeed != null));

        /// <summary>RESTARTING… drawn, then Velopack swaps the files once we have exited and starts the new launcher with our arguments.</summary>
        private async Task RestartInto(UpdateInfo update)
        {
            Redraw();
            _window.Show();
            await Task.Delay(500); // let RESTARTING… draw
            Log.Line($"update: restarting into {update.TargetFullRelease.Version}");
            _mgr.WaitExitThenApplyUpdates(update.TargetFullRelease, silent: true, restart: true, _args);
            Exit(0);
        }

        private static Task Download(UpdateManager mgr, UpdateInfo update, Action<int> progress) =>
            Guarded((p, ct) => mgr.DownloadUpdatesAsync(update, p, ct), progress, StallLimit);

        /// <summary>
        /// The stall guard: runs a download and abandons it (cancelled, a
        /// TimeoutException) when its progress has not advanced for `stall`.
        /// Without it a stalled download left PLAY dark for good.
        /// </summary>
        public static async Task Guarded(Func<Action<int>, CancellationToken, Task> download, Action<int> progress, TimeSpan stall)
        {
            using var cts = new CancellationTokenSource();
            long moved = Environment.TickCount64;
            int seen = -1;
            Task run = download(p =>
            {
                if (Interlocked.Exchange(ref seen, p) != p) Interlocked.Exchange(ref moved, Environment.TickCount64);
                progress?.Invoke(p);
            }, cts.Token);
            int poll = (int)Math.Clamp(stall.TotalMilliseconds / 4, 10, 1000);
            while (true)
            {
                if (await Task.WhenAny(run, Task.Delay(poll)) == run) { await run; return; }
                if (Environment.TickCount64 - Interlocked.Read(ref moved) < stall.TotalMilliseconds) continue;
                cts.Cancel();
                _ = run.ContinueWith(t => _ = t.Exception, TaskContinuationOptions.OnlyOnFaulted);
                throw new TimeoutException($"download stalled: no progress in {stall.TotalSeconds:0} s");
            }
        }

        // ---- the server line -------------------------------------------------

        /// <summary>GET &lt;site&gt;/api/stats; any failure is UNREACHABLE. Never gates PLAY.</summary>
        private async Task PollStats()
        {
            _statsBusy = true;
            int? online = null;
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string body = await StatsHttp.GetStringAsync(site + "/api/stats");
                online = JsonNode.Parse(body)?["online"] is JsonValue v && v.TryGetValue(out int n) ? n : null;
            }
            catch (Exception e)
            {
                Log.Line($"launcher: stats unreachable ({e.Message})");
            }
            _statsBusy = false;
            _window.SetServer(Launcher.ServerLine(online));
        }

        // ---- the account column (GDD "Account column in the launcher") ------

        /// <summary>A request with the sa-client header (every mutating route wants it) and an optional bearer.</summary>
        private static HttpRequestMessage AccountRequest(HttpMethod method, string url, string json, string session)
        {
            var req = new HttpRequestMessage(method, url);
            if (json != null) req.Content = new StringContent(json, Encoding.UTF8, "application/json");
            if (method != HttpMethod.Get) req.Headers.Add("X-Requested-With", "sa-client");
            if (!string.IsNullOrEmpty(session)) req.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", session);
            return req;
        }

        /// <summary>
        /// SIGN IN / CREATE ACCOUNT: (register, then) game-login inside one
        /// 5 s budget; the session and email are kept in sa.cfg, the password
        /// never -- it lives in this call's arguments and is neither stored nor logged.
        /// </summary>
        private async Task SignIn(string email, string password, bool creating)
        {
            if (_login.Now == Login.State.Busy) return;
            _login.Submit(creating);
            Redraw();
            using var budget = new CancellationTokenSource(AccountBudgetMs);
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string body = new JsonObject { ["email"] = email, ["password"] = password }.ToJsonString();
                if (creating)
                {
                    using HttpRequestMessage reg = AccountRequest(HttpMethod.Post, site + "/api/register", body, null);
                    using HttpResponseMessage regResp = await AccountHttp.SendAsync(reg, budget.Token);
                    if (!regResp.IsSuccessStatusCode)
                    {
                        Log.Line($"launcher: register refused ({(int)regResp.StatusCode})");
                        _login.Fail((int)regResp.StatusCode);
                        return;
                    }
                }
                using HttpRequestMessage req = AccountRequest(HttpMethod.Post, site + "/api/game-login", body, null);
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
                if (!resp.IsSuccessStatusCode)
                {
                    Log.Line($"launcher: sign-in refused ({(int)resp.StatusCode})");
                    _login.Fail((int)resp.StatusCode);
                    return;
                }
                string text = await resp.Content.ReadAsStringAsync(budget.Token);
                string session = JsonNode.Parse(text)?["session"]?.GetValue<string>();
                if (string.IsNullOrEmpty(session)) throw new FormatException("no session in the game-login reply");
                SaCfg.Write(_cfg, new System.Collections.Generic.Dictionary<string, string> { ["session"] = session, ["email"] = email });
                _login.Ok(email);
                Log.Line("launcher: signed in");
            }
            catch (Exception e)
            {
                Log.Line($"launcher: sign-in unreachable ({e.GetType().Name})");
                _login.Fail(0);
            }
        }

        /// <summary>SIGN OUT: end the session on the server (best effort), forget it here (session, email, token).</summary>
        private void SignOut()
        {
            string session = SaCfg.Read(_cfg, "session");
            string site = Launcher.SiteUrl(_serverUrl);
            if (session != "" && site != null) _ = Logout(site, session);
            SaCfg.Write(_cfg, null, "session", "email", "token");
            _login.SignOut();
        }

        private static async Task Logout(string site, string session)
        {
            try
            {
                using var budget = new CancellationTokenSource(AccountBudgetMs);
                using HttpRequestMessage req = AccountRequest(HttpMethod.Post, site + "/api/logout", null, session);
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
            }
            catch (Exception)
            {
                // Best effort: the session is forgotten here either way.
            }
        }

        // ---- PLAY and the game -------------------------------------------------

        /// <summary>The Godot export, in game/ beside this exe (inside the AppImage when installed on Linux).</summary>
        public static string GameExe() => Path.Combine(AppContext.BaseDirectory, "game",
            OperatingSystem.IsWindows() ? "SpaceAdventure.exe" : "SpaceAdventure.x86_64");

        /// <summary>
        /// PLAY (update allows it AND signed in): the game starts with our
        /// arguments and the session already in sa.cfg; the window hides and
        /// this process waits for the game, re-checking the feed meanwhile.
        /// </summary>
        private void Play()
        {
            if (_game != null || !_launch.PlayEnabled || !_login.PlayAllowed) return;
            string exe = GameExe();
            if (!File.Exists(exe)) { CannotStart($"no game at {exe}", CannotStartLine("NOT INSTALLED", exe)); return; }
            // #208: without one of these the game dies before it can say why
            // where a player would see it (no libXrandr: a silent segfault).
            if (OperatingSystem.IsLinux() && MissingGameLibrary(LoadError) is string lib)
            {
                CannotStart($"missing system library {lib}, install it with your package manager", CannotStartLine("MISSING", $"{lib}, install it with your package manager"));
                return;
            }
            EnsureExecutable(exe);
            var psi = new ProcessStartInfo(exe) { UseShellExecute = false, WorkingDirectory = Path.GetDirectoryName(exe) };
            foreach (string a in _gameArgs) psi.ArgumentList.Add(a);
            string version = _mgr?.CurrentVersion?.ToString();
            if (version != null) psi.Environment["SA_BUILD_VERSION"] = version;
            else psi.Environment.Remove("SA_BUILD_VERSION");
            psi.Environment["SA_UPDATE_MARKER"] = _marker;
            try
            {
                _game = Process.Start(psi);
            }
            catch (Exception e)
            {
                CannotStart(e.Message, CannotStartLine(null, e.Message));
                return;
            }
            _gameLine = null;
            Log.Line($"launcher: play, game pid {_game.Id}");
            _window.Hide();
            _ = WaitForGame(_game);
            _ = WatchFeed(_game);
        }

        /// <summary>
        /// #208: the X11 libraries the game cannot start without (docs/RUNBOOK.md
        /// "Linux client host requirements"), in the order Godot's X11 driver
        /// loads them. GL is not checked: Godot says that one itself.
        /// </summary>
        public static readonly string[] GameX11 = { "libXcursor.so.1", "libXext.so.6", "libXrandr.so.2", "libXi.so.6" };

        /// <summary>
        /// The library missing for the first of GameX11 that does not load,
        /// else null. `loadError` is null when a library loads, else the
        /// loader's message, which names a missing dependency (libXcursor
        /// without libXrender) the way #202's start failure does. Fails open:
        /// any other exception starts the game.
        /// </summary>
        public static string MissingGameLibrary(Func<string, string> loadError)
        {
            try
            {
                foreach (string lib in GameX11)
                    if (loadError(lib) is string error)
                        return Program.MissingLibrary(error) is var named && named != "(unnamed)" ? named : lib;
            }
            catch (Exception) { /* unsure: let the game try */ }
            return null;
        }

        /// <summary>dlopen by name: null when it loads (the handle is kept, the game is about to load it anyway), else the loader's message.</summary>
        private static string LoadError(string lib)
        {
            try
            {
                System.Runtime.InteropServices.NativeLibrary.Load(lib);
                return null;
            }
            catch (DllNotFoundException e) { return e.Message; }
        }

        /// <summary>
        /// The window's line when PLAY cannot start the game: a head in the
        /// display font, and the detail (a library, a path: case matters) in
        /// the body font, which does not set everything in capitals.
        /// </summary>
        public static (string Head, string Detail) CannotStartLine(string why, string detail) =>
            (why == null ? "THE GAME CANNOT START" : $"THE GAME CANNOT START · {why}", detail);

        /// <summary>The window's line when the game ends with a code that is neither 0 nor HandBack.</summary>
        public static (string Head, string Detail) StoppedLine(int code) =>
            ($"THE GAME STOPPED UNEXPECTEDLY · EXIT {code}", $"its log: {Home(GameLog())}");

        /// <summary>Godot's own log (file logging is on by default for desktop exports), beside sa.cfg.</summary>
        public static string GameLog() => Path.Combine(SaCfg.UserDir(), "logs", "godot.log");

        /// <summary>A path under the home directory as ~/… (Linux) or %APPDATA%\… (Windows), to fit the window.</summary>
        private static string Home(string path)
        {
            bool win = OperatingSystem.IsWindows();
            string home = Environment.GetFolderPath(win ? Environment.SpecialFolder.ApplicationData : Environment.SpecialFolder.UserProfile);
            char sep = Path.DirectorySeparatorChar;
            return home.Length > 1 && path.StartsWith(home + sep, StringComparison.OrdinalIgnoreCase)
                ? (win ? "%APPDATA%" : "~") + path.Substring(home.Length) : path;
        }

        /// <summary>PLAY led nowhere: logged, said in the window; with --autoplay nobody is there to read it, so we end.</summary>
        private void CannotStart(string log, (string, string) line)
        {
            Log.Line($"launcher: the game cannot start: {log}", true);
            if (_rig) { Exit(1); return; }
            _gameLine = line;
            Redraw();
        }

        /// <summary>The artifact zip drops exec bits; a loose Linux build may have lost the game's. Inside an AppImage it is read-only and pack.sh set it.</summary>
        private static void EnsureExecutable(string exe)
        {
            if (OperatingSystem.IsWindows()) return;
            try
            {
                UnixFileMode mode = File.GetUnixFileMode(exe);
                if ((mode & UnixFileMode.UserExecute) == 0)
                    File.SetUnixFileMode(exe, mode | UnixFileMode.UserExecute | UnixFileMode.GroupExecute | UnixFileMode.OtherExecute);
            }
            catch (Exception e)
            {
                Log.Line($"launcher: could not mark the game executable ({e.Message})");
            }
        }

        public enum After { ShowWindow, ShowStopped, RestartIntoUpdate, ApplyAndExit, Exit }

        /// <summary>
        /// What the game's exit code means, given whether an update is
        /// downloaded and whether this is an --autoplay rig run. A crash (not
        /// 0, not 64) is the hand-back with a line saying so; a rig run has
        /// nobody at the window, so it ends instead, as a quit does.
        /// </summary>
        public static After AfterGame(int code, bool updateReady, bool rig) =>
            code == HandBack ? updateReady ? After.RestartIntoUpdate : After.ShowWindow
            : code == 0 || rig ? updateReady ? After.ApplyAndExit : After.Exit
            : updateReady ? After.RestartIntoUpdate : After.ShowStopped;

        private async Task WaitForGame(Process game)
        {
            await game.WaitForExitAsync();
            int code = game.ExitCode;
            game.Dispose();
            _game = null;
            After next = AfterGame(code, _ready != null, _rig);
            Log.Line($"launcher: game exited {code}: {next}", code != 0 && code != HandBack);
            if (code != 0 && code != HandBack) Log.Line($"launcher: the game stopped unexpectedly, its log: {GameLog()}", true);
            switch (next)
            {
                case After.ShowWindow:
                case After.ShowStopped:
                    _gameLine = next == After.ShowStopped ? StoppedLine(code) : null;
                    LoadLogin();
                    _nextStats = DateTime.MinValue;
                    TryDelete(_show); // a second start while the game ran is not a request now
                    Redraw();
                    _window.Show();
                    _window.Activate();
                    Log.Line($"launcher: window back ({_login.Line})");
                    break;
                case After.RestartIntoUpdate:
                    LoadLogin();
                    _launch.Found(_ready.TargetFullRelease.Version.ToString());
                    _launch.Downloaded();
                    await RestartInto(_ready);
                    break;
                case After.ApplyAndExit:
                    // The player chose to quit; the next launch is the new build.
                    try { _mgr.WaitExitThenApplyUpdates(_ready.TargetFullRelease, silent: true, restart: false); }
                    catch (Exception e) { Log.Line($"update: apply on exit failed ({e.Message})"); }
                    Exit(code); // 0, or a rig run's crashed game's code passed on
                    break;
                default:
                    Exit(code); // 0, or a rig run's crashed game's code passed on
                    break;
            }
        }

        /// <summary>
        /// While the game runs: a newer release is downloaded in the
        /// background and its version written to the marker, which the HUD
        /// reads ("UPDATE x READY"). Nobody is pulled out of a fight.
        /// </summary>
        private async Task WatchFeed(Process game)
        {
            while (true)
            {
                await Task.Delay(TimeSpan.FromSeconds(UpdateEvery));
                if (_game != game || game.HasExited) return;
                if (_mgr == null || _ready != null) continue;
                try
                {
                    if (await _mgr.CheckForUpdatesAsync() is not { } found) continue;
                    UpdateInfo update = await SignedByUs(found);
                    await Download(_mgr, update, null);
                    _ready = update;
                    File.WriteAllText(_marker, update.TargetFullRelease.Version.ToString());
                    Log.Line($"update: {_mgr.CurrentVersion} -> {update.TargetFullRelease.Version} ready, applies when the game exits");
                }
                catch (Exception e)
                {
                    Log.Line($"update: check failed ({e.Message})");
                }
            }
        }

        public static string LogFile() => Path.Combine(SaCfg.UserDir(), "launcher.log");

        private void Exit(int code)
        {
            _timer?.Stop();
            TryDelete(_marker);
            _window?.CloseForGood();
            _desktop.Shutdown(code);
        }

        private static void TryDelete(string path)
        {
            try { File.Delete(path); }
            catch (Exception) { /* not there, or not ours to delete: either way not stale for us */ }
        }

        /// <summary>
        /// The build label, top-right: the release number when installed
        /// (`v1.0.57`), `dev` otherwise, plus the commit the SDK stamps into
        /// the assembly.
        /// </summary>
        public static string BuildLabel(UpdateManager mgr) => mgr != null ? $"v{mgr.CurrentVersion}{Sha}" : $"dev{Sha}";

        /// <summary>" · abc1234" from the commit the SDK stamps into the assembly, or "".</summary>
        private static readonly string Sha = ((System.Reflection.AssemblyInformationalVersionAttribute)Attribute.GetCustomAttribute(
            typeof(Controller).Assembly, typeof(System.Reflection.AssemblyInformationalVersionAttribute)))?.InformationalVersion is { } info
            && info.IndexOf('+') is int plus and >= 0 && info.Length >= plus + 8 ? $" · {info.Substring(plus + 1, 7)}" : "";
    }

    /// <summary>The launcher's log: stdout and launcher.log beside sa.cfg (a Windows GUI exe has no console).</summary>
    public static class Log
    {
        private static string _file;

        public static bool IsOpen => _file != null;

        public static void Open(string file)
        {
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(file));
                File.WriteAllText(file, "");
                _file = file;
            }
            catch (Exception) { _file = null; }
        }

        /// <summary>A line to the log and stdout, or stderr when it is an error.</summary>
        public static void Line(string line, bool error = false)
        {
            (error ? Console.Error : Console.Out).WriteLine(line);
            if (_file == null) return;
            try { File.AppendAllText(_file, $"{DateTime.Now:HH:mm:ss} {line}\n"); }
            catch (Exception) { /* a log that cannot be written is not worth stopping for */ }
        }
    }
}
