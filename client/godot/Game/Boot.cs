// The frame loop. Everything else is a subsystem; this is the file that makes
// them a game.
//
// Code-first, per client/CONVENTIONS.md: Boot.tscn is one Node carrying this
// script and nothing else. The whole hierarchy is built here at runtime, so
// the repo carries reviewable C# instead of scene files.

using System;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using Godot;
using Velopack;
using Velopack.Sources;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot : Node
    {
        // ---- config ---------------------------------------------------------

        /// <summary>
        /// User arguments are everything after `--` on the command line, so the
        /// flag names the Unity player took (-serverUrl, -token, -quitAfter …)
        /// work unchanged: `SpaceAdventure -- -serverUrl ws://…`.
        /// </summary>
        private static string Arg(string name)
        {
            string[] argv = OS.GetCmdlineUserArgs();
            for (int i = 0; i < argv.Length - 1; i++)
            {
                if (argv[i] == name) return argv[i + 1];
            }
            return null;
        }

        /// <summary>-rigWorn pieces waiting for the local body to attach.</summary>
        private readonly List<(string slot, string asset)> _rigWorn = new List<(string, string)>();
        private string _rigBody;   // -rigBody <asset>: applied once the registry has a body

        private static bool Flag(string name) => Array.IndexOf(OS.GetCmdlineUserArgs(), name) >= 0;

        /// <summary>
        /// Server URL. C45 requires this to come from config rather than being
        /// compiled in, so -serverUrl or the env var wins over the default.
        /// </summary>
        /// <summary>What the HUD says while there is no world to look at.</summary>
        private string LinkBanner() => _net == null ? "" : _net.State switch
        {
            LinkState.Failed => $"CONNECTION FAILED: {_serverUrl} — {_net.LastError}",
            LinkState.Reconnecting => $"RECONNECTING to {_serverUrl}… ({_net.LastError})",
            LinkState.Joined => "JOINED — loading the world…",
            _ => $"CONNECTING to {_serverUrl}…",
        };

        private static string ResolveServerUrl()
        {
            string url = Arg("-serverUrl");
            if (url != null) return url;
            string env = System.Environment.GetEnvironmentVariable("SA_SERVER_URL");
            if (!string.IsNullOrEmpty(env)) return env;
            // From the editor (and every godot-cli flow, which passes -serverUrl)
            // the default is the local stack. A double-clicked export has no
            // server on its localhost -- the first Windows launch sat on an
            // empty HUD -- so it goes to the public door.
            return OS.HasFeature("editor") ? "ws://127.0.0.1:18080/ws" : PublicServerUrl;
        }

        /// <summary>The public door (docs/RUNBOOK.md): Cloudflare → NPM → Traefik.</summary>
        private const string PublicServerUrl = "wss://game.stevenholder.info/ws";
        private string _serverUrl;

        private const string ConfigPath = "user://sa.cfg";

        /// <summary>
        /// The character token on disk (written at PLAY so Reconnect keeps
        /// working); -token overrides (the rigs use it). Phase 16: never
        /// minted here -- a token comes from the account's character list,
        /// so a config without one is "".
        /// </summary>
        private static string ResolveToken()
        {
            string arg = Arg("-token");
            if (arg != null) return arg;
            return Identity("token");
        }

        private static void SaveToken(string token) => SaveIdentity("token", token);

        /// <summary>`[identity] session` / `email` / `token`; a missing file or key is "".</summary>
        private static string Identity(string key)
        {
            var cf = new ConfigFile();
            cf.Load(ConfigPath); // a missing file is an empty config
            return (string)cf.GetValue("identity", key, "");
        }

        private static void SaveIdentity(string key, string value)
        {
            var cf = new ConfigFile();
            cf.Load(ConfigPath);
            cf.SetValue("identity", key, value);
            cf.Save(ConfigPath);
        }

        /// <summary>Signed out (or the session died): session, email and token all go.</summary>
        private static void ClearIdentity()
        {
            var cf = new ConfigFile();
            if (cf.Load(ConfigPath) != Error.Ok) return;
            foreach (string key in new[] { "session", "email", "token" })
                if (cf.HasSectionKey("identity", key)) cf.EraseSectionKey("identity", key);
            cf.Save(ConfigPath);
        }

        // ---- state ----------------------------------------------------------

        private NetClient _net;
        private Predictor _predictor;
        private FpsController _fps;
        private SnapshotTimeline _timeline;
        private readonly InputState _input = new InputState();

        private Camera3D _camera;
        private OmniLight3D _rigLight;
        private DirectionalLight3D _sun;
        private GameMenuView _gameMenu;

        /// <summary>The viewmodel's render layer (bit 2): the overlay camera draws only this.</summary>
        private const uint VmLayer = 1u << 1;

        private ViewModel _viewModel;
        private CombatFx _fx;
        private Sfx _sfx;
        private float _stepDist;
        private int _stepN;

        /// <summary>
        /// weapon.pulse fire_interval, from the GDD weapon table. The server
        /// is the authority either way and simply drops anything early.
        /// </summary>
        private const double FireIntervalSeconds = 0.15;
        private double _nextFireAt;
        // Phase 28 gunplay: the predicted cone the crosshair draws, the burst's
        // side bias (re-rolled each burst), the fire-ends-sprint hold, and the
        // local shot count (the rig's burst phase counts it).
        private readonly ConeOfFire _cone = new ConeOfFire();
        private string _coneWeapon = "";
        private double _recoilBias, _sprintHoldUntil;
        private readonly Random _recoilRng = new Random();
        private int _localShots;
        private bool _sprintPose;
        private const double FireEndsSprintFor = 0.25;

        private AssetRegistry _assets;
        private EntityViews _views;
        private Structures _structures;
        private Rocks _rocks;
        private WorldEnvironment _environment;

        // Phase 4/5 — seat occupancy, from our own snapshot row (the mode byte
        // is a declaration; occupancy is what the server says). Seat 1 drives.
        private uint _seatVehicle;
        private ushort _seat;
        private readonly RoverPredictor _rover = new RoverPredictor();
        private readonly ShipPredictor _ship = new ShipPredictor();

        // Mouse delta accumulated ACROSS the frames within one tick while
        // piloting — per-frame deltas consumed per-tick would drop most of
        // the motion.
        private Vector2 _mouseAccum;

        /// <summary>k_rate (GDD flight input map): mouse px/s → rad/s.</summary>
        private const float KRate = 0.0022f;

        // GDD "Rover seats" seat_eye column, sim frame, indexed by seat.
        private static readonly Vec3[] RoverSeatEye =
        {
            default,
            new Vec3(-0.35, 1.55, +0.10), // driver
            new Vec3(+0.35, 1.55, -0.40), // passenger
        };

        // GDD "Seats and occupancy" ship seat_eye column, sim frame.
        private static readonly Vec3[] ShipSeatEye =
        {
            default,
            new Vec3(0.00, 2.21, +1.90), // pilot
            new Vec3(+0.35, 2.21, +0.75),
            new Vec3(-0.35, 2.21, +0.75),
        };

        /// <summary>The seated vehicle's EntityType, 0 when on foot.</summary>
        private ushort SeatKind =>
            _seat != 0 && _views.TryGet(_seatVehicle, out var v) ? v.Type : (ushort)0;

        private bool Piloting => _seat == 1 && SeatKind == EntityType.Ship;

        /// <summary>
        /// On foot, or riding a rover's passenger seat: the open buggy has a
        /// gunner, the driver's hands are on the wheel, a ship's crew is
        /// inside a hull. Mirrors server.go fireLocked, which drops the rest.
        /// </summary>
        /// <summary>The melee table of the weapon in hand, null for a gun or empty hands.</summary>
        private MeleeDef Swung => _character.Defs.Item(_character.Held)?.Melee;

        private bool CanShoot => _seat == 0 || (_seat >= 2 && SeatKind == EntityType.Vehicle);
        private Hud _hud;
        private Character _character;
        private Interaction _interact;

        // The interface layer.
        private UiRoot _ui;
        private HudView _hudView;
        private CombatFeed _combatFeed;
        private ShopView _shopView;
        private BenchView _benchView; // Phase 12
        private ChestView _chestView; // Phase 23
        private DeliverView _deliverView; // Phase 24
        private Settings _settings;
        private SettingsView _settingsView;
        private ControlsView _controlsView;
        private Hotbar _hotbar; // Phase 13
        private HotbarView _hotbarView;
        private readonly ChatLog _chat = new ChatLog();
        private ChatView _chatView;
        private readonly List<(string name, Vector3 pos, double until)> _scanPings = new List<(string, Vector3, double)>();
        // Phase 12 gather channel as drawn: the bar runs from start to end.
        private double _channelStart = -1, _channelEnd = -1;
        private string _channelLabel = "";
        private BackpackView _bagsView;
        private CharacterView _sheetView;
        private Icons _icons;
        private PromptView _promptView;
        private readonly MissionLog _missionLog = new MissionLog();
        private readonly PartyState _partyState = new PartyState();
        private JournalView _journalView;
        private PartyView _partyView;
        private PartyFrames _partyFrames;
        private readonly SkillSheet _skills = new SkillSheet();
        private SkillsView _skillsView;
        private SkillsFeed _skillsFeed;
        private MapView _map;
        private readonly List<(string, int, int, bool, bool)> _framesScratch = new List<(string, int, int, bool, bool)>();

        private bool ModalOpen =>
            (_shopView?.Open ?? false) || (_bagsView?.Open ?? false) ||
            (_sheetView?.Open ?? false) ||
            (_journalView?.Open ?? false) || (_partyView?.Open ?? false) ||
            (_skillsView?.Open ?? false) || (_gameMenu?.Open ?? false) ||
            (_benchView?.Open ?? false) || (_settingsView?.Open ?? false) ||
            (_chestView?.Open ?? false) || (_deliverView?.Open ?? false) || (_controlsView?.Open ?? false) || Phase33Open || Phase32Open;

        private TerrainField _terrain;
        private Sim.Collider[] _colliders = Array.Empty<Sim.Collider>();
        private MeshInstance3D _planet;
        private double _noticeUntil;

        // One material for everything with geometry: terrain, bodies, props
        // and the viewmodel all carry their colour in the vertex stream.
        // Godot's standard material reads it; no custom shader needed.
        private StandardMaterial3D _material;

        private ushort _seq;

        /// <summary>
        /// cmd sequence, counted apart from the input seq. `cmd` correlates a
        /// request with its result; `input.seq` is what the shot rewind is
        /// computed from. Sharing one counter would make a shop purchase move
        /// where the next bullet lands.
        /// </summary>
        private ushort _cmdSeq;
        private ushort NextCmdSeq() => ++_cmdSeq;

        private double _tickAccumulator;
        private bool _worldBuilt;

        // Frame-budget evidence (C46): every 5 s, the window's average fps and
        // worst frame, in the log where `godot-cli run` can read them.
        private double _statWindowStart;
        private int _statFrames;
        private double _statWorstDt;

        private double _quitAfter = -1;
        private double _elapsed;

        /// <summary>Set once installed: the feed this session keeps watching.</summary>
        private UpdateManager _updates;
        /// <summary>An update downloaded mid-session, applied when the game closes.</summary>
        private VelopackAsset _updateReady;
        private double _nextUpdateCheck;
        private bool _updateChecking;

        /// <summary>
        /// A deploy publishes its release a few minutes after the server
        /// restarts; 12 checks an hour sits well under GitHub's 60/h anonymous
        /// limit. SA_UPDATE_EVERY (seconds) shortens it for a test.
        /// </summary>
        private static readonly double UpdateEvery =
            double.TryParse(System.Environment.GetEnvironmentVariable("SA_UPDATE_EVERY"), NumberStyles.Float, CultureInfo.InvariantCulture, out double e) ? e : 300;

        /// <summary>
        /// What build this is, top-right on the HUD and in a bug report:
        /// the release number when installed (`v1.0.57`), `dev` otherwise,
        /// plus the commit the SDK stamps into the assembly.
        /// </summary>
        private string BuildLabel => _updates != null ? $"v{_updates.CurrentVersion}{Sha}" : $"dev{Sha}";

        /// <summary>" · abc1234" from the commit the SDK stamps into the assembly, or "".</summary>
        private static readonly string Sha = ((System.Reflection.AssemblyInformationalVersionAttribute)Attribute.GetCustomAttribute(
            typeof(Boot).Assembly, typeof(System.Reflection.AssemblyInformationalVersionAttribute)))?.InformationalVersion is { } info
            && info.IndexOf('+') is int plus and >= 0 && info.Length >= plus + 8 ? $" · {info.Substring(plus + 1, 7)}" : "";

        /// <summary>
        /// An installed client (Setup.exe / AppImage) updates itself from the
        /// GitHub releases; deploy.yml publishes the feed. Source runs,
        /// godot-cli flows and loose exports are not installed (DevBuild).
        /// The check gets 5 s; a timeout, a throw or a failed download is
        /// Offline and plays the current build: an unreachable GitHub must
        /// never keep anyone out of the game. Drives `_launch`; true when
        /// an update was downloaded and the process is restarting into it.
        /// </summary>
        private async System.Threading.Tasks.Task<bool> UpdateStep()
        {
            try
            {
                // SA_UPDATE_SOURCE: a local dir or URL feed, for testing an update end to end.
                string feed = System.Environment.GetEnvironmentVariable("SA_UPDATE_SOURCE");
                var mgr = string.IsNullOrEmpty(feed)
                    ? new UpdateManager(new GithubSource(ReleasesRepo, null, true))
                    : new UpdateManager(feed);
                if (!mgr.IsInstalled)
                {
                    _launch.NotInstalled();
                    return false;
                }
                _updates = mgr;
                _nextUpdateCheck = Clock.Now + UpdateEvery;

                var check = mgr.CheckForUpdatesAsync();
                if (await System.Threading.Tasks.Task.WhenAny(check, System.Threading.Tasks.Task.Delay(CheckBudgetMs)) != check)
                {
                    _ = check.ContinueWith(t => _ = t.Exception, System.Threading.Tasks.TaskContinuationOptions.OnlyOnFaulted);
                    throw new TimeoutException($"no answer in {CheckBudgetMs / 1000} s");
                }
                if (await check is not { } update)
                {
                    _launch.Current(mgr.CurrentVersion?.ToString());
                    return false;
                }
                GD.Print($"update: {mgr.CurrentVersion} -> {update.TargetFullRelease.Version}");
                _launch.Found(update.TargetFullRelease.Version.ToString());
                await mgr.DownloadUpdatesAsync(update, p => _launch.Progress(p));
                _launch.Downloaded();
                await ToSignal(GetTree().CreateTimer(0.5), SceneTreeTimer.SignalName.Timeout); // let RESTARTING… draw
                // Not ApplyUpdatesAndRestart: that Environment.Exit()s under a
                // running engine. Hand the swap to Velopack and quit cleanly.
                mgr.WaitExitThenApplyUpdates(update.TargetFullRelease, silent: true, restart: true, OS.GetCmdlineArgs());
                GetTree().Quit(0);
                return true;
            }
            catch (Exception e)
            {
                GD.Print($"update: skipped ({e.Message})");
                _launch.Failed(e.Message);
                return false;
            }
        }

        private const int CheckBudgetMs = 5000;

        /// <summary>The rig and -play: update (if installed), then straight in, no launcher.</summary>
        private async System.Threading.Tasks.Task UpdateThenConnect()
        {
            if (await UpdateStep()) return;
            Connect(RigToken());
        }

        /// <summary>
        /// The token a run that skips the login connects with: -token, else
        /// the one on disk, else (a rig with no config -- the kind stack
        /// seats any token) a fresh one, not saved.
        /// </summary>
        private static string RigToken()
        {
            string token = ResolveToken();
            return token != "" ? token : Guid.NewGuid().ToString("N");
        }

        private void Connect(string token) => _net.Connect(_serverUrl, System.Environment.MachineName ?? "player", token);

        // ---- the launcher (GDD "Launcher (Phase 15)") ------------------------

        private readonly Launcher _launch = new Launcher();
        private LauncherView _launcherView;
        private bool _launcherUp;
        private double _nextStats;
        private bool _statsBusy;
        private static readonly System.Net.Http.HttpClient StatsHttp = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(3) };
        // Phase 16: the account column (GDD "Accounts, launcher login and characters").
        private readonly Login _login = new Login();
        private bool _playBusy;
        private ColorRect _curtain;
        /// <summary>Sign in, register, characters, logout; each call carries its own 5 s budget.</summary>
        private static readonly System.Net.Http.HttpClient AccountHttp = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
        private const int AccountBudgetMs = 5000;
        private Window.ContentScaleModeEnum _gameScaleMode;
        private Window.ContentScaleAspectEnum _gameScaleAspect;
        private Vector2I _gameScaleSize;
        /// <summary>OpenLauncherWindow kept the game's stretch (a rig select never opened the launcher).</summary>
        private bool _launcherWindowSaved;

        /// <summary>A player's launch: everything not rigged and not `-play`; `-uiLauncher` photographs it.</summary>
        private bool LauncherMode => Arg("-uiChars") == null &&
            ((!Rigged && !Flag("-play")) || Arg("-uiLauncher") != null || Arg("-uiPlayAfter") != null || Arg("-uiPlayReal") != null);

        /// <summary>The 560×360 window at 1:1 pixels; the game's stretch is kept to restore on PLAY.</summary>
        private void OpenLauncherWindow()
        {
            Window w = GetWindow();
            _launcherWindowSaved = true;
            _gameScaleMode = w.ContentScaleMode;
            _gameScaleAspect = w.ContentScaleAspect;
            _gameScaleSize = w.ContentScaleSize;
            w.ContentScaleMode = Window.ContentScaleModeEnum.Disabled;
            w.ContentScaleFactor = 1f;
            w.Mode = Window.ModeEnum.Windowed;
            w.Borderless = false; // created as a transparent borderless dot (project.godot)
            w.Transparent = false;
            w.TransparentBg = false;
            w.Unresizable = true;
            w.Title = "Space Adventure";
            w.Size = new Vector2I(LauncherView.Width, LauncherView.Height);
            w.MoveToCenter();
            GD.Print($"window: launcher {w.Size.X}x{w.Size.Y} at {w.Position.X},{w.Position.Y}");
        }

        /// <summary>
        /// The game's window: the project's canvas size clamped to the screen,
        /// centred, resizable. The OS window opens at the LAUNCHER's size
        /// (project.godot window_*_override, so the launcher never flashes a
        /// 1920x1080 frame first); rig and -play runs grow it here at boot and
        /// PLAY grows it after the launcher. A window that is not the launcher
        /// size is left alone: a CLI --resolution, or a display mode already
        /// applied.
        /// </summary>
        private void OpenGameWindow()
        {
            Window w = GetWindow();
            w.Borderless = false; // created as a transparent borderless dot (project.godot)
            w.Transparent = false;
            w.TransparentBg = false;
            w.Unresizable = false;
            // The boot dot, or the launcher's window: grow to the canvas. A
            // CLI --resolution (rig shots) is bigger than both and is kept.
            if (w.Size.X <= LauncherView.Width)
            {
                Rect2I usable = DisplayServer.ScreenGetUsableRect(w.CurrentScreen);
                var size = new Vector2I(Math.Min(w.ContentScaleSize.X, usable.Size.X), Math.Min(w.ContentScaleSize.Y, usable.Size.Y));
                // Position first, for where the grown window will sit, then
                // grow: the window expands in place instead of growing from
                // the launcher's corner and jumping to the centre afterwards.
                w.Position = usable.Position + (usable.Size - size) / 2;
                w.Size = size;
            }
            else w.MoveToCenter();
            GD.Print($"window: game {w.Size.X}x{w.Size.Y} at {w.Position.X},{w.Position.Y}");
        }

        /// <summary>The launcher's UI, over everything; the HUD stays hidden until PLAY.</summary>
        private void BuildLauncher()
        {
            var layer = new CanvasLayer { Name = "Launcher", Layer = 120 };
            AddChild(layer);
            var root = new Control { Name = "root", MouseFilter = Control.MouseFilterEnum.Ignore };
            root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            layer.AddChild(root);
            _launcherView = new LauncherView(root, Play, () => GetTree().Quit(0),
                (email, pw) => _ = SignIn(email, pw, false),
                (email, pw) => _ = SignIn(email, pw, true),
                SignOut);
            _launcherView.SetServer("SERVER · …");
            // The curtain: a black full-rect over everything while the window
            // changes shape between the launcher and the select. Without it the
            // launcher's canvas is seen rescaled into the half-grown window for
            // a frame or two, top-left, before the select appears.
            var curtainLayer = new CanvasLayer { Name = "Curtain", Layer = 200 };
            AddChild(curtainLayer);
            _curtain = new ColorRect { Name = "curtain", Color = Styles.Ink, Visible = false, MouseFilter = Control.MouseFilterEnum.Stop };
            _curtain.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            curtainLayer.AddChild(_curtain);
            string savedEmail = Identity("email");
            if (savedEmail != "" && Identity("session") != "") _login.Remembered(savedEmail);
            _launcherUp = true;
            _ui.Root.Visible = false;
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
        }

        /// <summary>The launcher's frame: the model onto the view, the server poll.</summary>
        private void LauncherFrame()
        {
            _launcherView.Set(_launch, BuildLabel);
            _launcherView.SetLogin(_login);
            // Rig: -uiPlayAfter <s> presses PLAY, so the restore-and-connect
            // path runs headless (`world ready` under -quitAfter is the proof).
            string playAfter = Arg("-uiPlayAfter");
            if (playAfter != null && _elapsed >= double.Parse(playAfter, CultureInfo.InvariantCulture)) { Play(); return; }
            // Rig: -uiPlayReal <s> presses PLAY with no rig bypass -- the real
            // session, the real character select.
            string playReal = Arg("-uiPlayReal");
            if (playReal != null && _elapsed >= double.Parse(playReal, CultureInfo.InvariantCulture)) { Play(); if (!_launcherUp) return; }
            if (Arg("-uiLauncher") != null || _statsBusy || Clock.Now < _nextStats) return;
            _nextStats = Clock.Now + 10;
            _ = PollStats();
        }

        /// <summary>GET &lt;site&gt;/api/stats; any failure is UNREACHABLE. Never gates PLAY.</summary>
        private async System.Threading.Tasks.Task PollStats()
        {
            _statsBusy = true;
            int? online = null;
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string body = await StatsHttp.GetStringAsync(site + "/api/stats");
                online = (int?)Newtonsoft.Json.Linq.JObject.Parse(body)["online"];
            }
            catch (Exception e)
            {
                GD.Print($"launcher: stats unreachable ({e.Message})");
            }
            _statsBusy = false;
            if (_launcherUp) _launcherView.SetServer(Launcher.ServerLine(online));
        }

        /// <summary>A POST with the sa-client header (every mutating route wants it) and an optional bearer.</summary>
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
        /// 5 s budget; the session and email are kept, the password never --
        /// it lives in this call's arguments and is neither stored nor logged.
        /// </summary>
        private async System.Threading.Tasks.Task SignIn(string email, string password, bool creating)
        {
            if (_login.Now == Login.State.Busy) return;
            _login.Submit(creating);
            using var budget = new System.Threading.CancellationTokenSource(AccountBudgetMs);
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string body = new Newtonsoft.Json.Linq.JObject { ["email"] = email, ["password"] = password }.ToString(Newtonsoft.Json.Formatting.None);
                if (creating)
                {
                    using HttpRequestMessage reg = AccountRequest(HttpMethod.Post, site + "/api/register", body, null);
                    using HttpResponseMessage regResp = await AccountHttp.SendAsync(reg, budget.Token);
                    if (!regResp.IsSuccessStatusCode)
                    {
                        GD.Print($"launcher: register refused ({(int)regResp.StatusCode})");
                        _login.Fail((int)regResp.StatusCode);
                        return;
                    }
                }
                using HttpRequestMessage req = AccountRequest(HttpMethod.Post, site + "/api/game-login", body, null);
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
                if (!resp.IsSuccessStatusCode)
                {
                    GD.Print($"launcher: sign-in refused ({(int)resp.StatusCode})");
                    _login.Fail((int)resp.StatusCode);
                    return;
                }
                string text = await resp.Content.ReadAsStringAsync(budget.Token);
                string session = (string)Newtonsoft.Json.Linq.JObject.Parse(text)["session"];
                if (string.IsNullOrEmpty(session)) throw new FormatException("no session in the game-login reply");
                SaveIdentity("session", session);
                SaveIdentity("email", email);
                _login.Ok(email);
                GD.Print("launcher: signed in");
            }
            catch (Exception e)
            {
                GD.Print($"launcher: sign-in unreachable ({e.GetType().Name})");
                _login.Fail(0);
            }
        }

        /// <summary>SIGN OUT: end the session on the server (best effort), forget it here.</summary>
        private void SignOut()
        {
            string session = Identity("session");
            string site = Launcher.SiteUrl(_serverUrl);
            if (session != "" && site != null) _ = Logout(site, session);
            ClearIdentity();
            _login.SignOut();
        }

        private static async System.Threading.Tasks.Task Logout(string site, string session)
        {
            try
            {
                using var budget = new System.Threading.CancellationTokenSource(AccountBudgetMs);
                using HttpRequestMessage req = AccountRequest(HttpMethod.Post, site + "/api/logout", null, session);
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
            }
            catch (Exception)
            {
                // Best effort: the session is forgotten here either way.
            }
        }

        /// <summary>
        /// PLAY: (signed in) the game window on the character select (GDD
        /// "Character select"); the world waits for a character. Rigs
        /// (-token, -uiPlayAfter) skip the login and the select.
        /// </summary>
        private void Play()
        {
            if (!_launcherUp || _playBusy || !_launch.PlayEnabled) return;
            if (Arg("-token") != null || Arg("-uiPlayAfter") != null) { EnterGame(RigToken()); return; }
            if (!_login.PlayAllowed) return;
            _ = PlayToSelect();
        }

        /// <summary>
        /// PLAY → select behind the curtain: the launcher hides and the curtain
        /// draws for one frame BEFORE the window changes shape, the select is
        /// built and given two frames to lay out and draw its stage, then the
        /// curtain lifts. Nothing in between is ever seen.
        /// </summary>
        private async System.Threading.Tasks.Task PlayToSelect()
        {
            _playBusy = true;
            _curtain.Visible = true;
            _launcherUp = false;
            _launcherView.Show(false);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            OpenGame();
            OpenSelect(fake: false);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            _curtain.Visible = false;
            _playBusy = false;
        }

        /// <summary>
        /// The game window after the launcher: the game's canvas stretch back,
        /// the saved display mode and UI scale, the launcher hidden. No connect.
        /// </summary>
        private void OpenGame()
        {
            _launcherUp = false;
            _launcherView?.Show(false);
            Window w = GetWindow();
            if (_launcherWindowSaved)
            {
                w.ContentScaleMode = _gameScaleMode;
                w.ContentScaleAspect = _gameScaleAspect;
                w.ContentScaleSize = _gameScaleSize;
            }
            OpenGameWindow();
            ApplySettings();
        }

        private void EnterGame(string token)
        {
            OpenGame();
            _ui.Root.Visible = true;
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
            Connect(token);
        }

        // ---- the character select (GDD "Character select", Phase 16) ----------

        private Characters _chars;
        private CharactersView _charsView;
        private CanvasLayer _charsLayer;
        private CharacterStage _stage;
        private string _stageBody, _stageHair, _stageSkin, _stageSuit;
        private bool _selectUp;
        private bool _createBusy;
        /// <summary>The session came from the select: a 1008 before the first snapshot returns there.</summary>
        private bool _selectBorn;
        private bool _gotSnapshot;

        /// <summary>The chosen character's body (row.Body), set at PLAY in the select.</summary>
        public string SelfBody { get; private set; } = "char.player";

        /// <summary>
        /// The select over the game canvas: its own layer above the HUD, the
        /// stage under Boot (main viewport, its own camera and light), the
        /// list loading. `fake` (-uiChars) leaves the model to the rig.
        /// </summary>
        private void OpenSelect(bool fake)
        {
            _ui.Root.Visible = false;
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
            _chars = new Characters();
            _charsLayer = new CanvasLayer { Name = "Characters", Layer = 110 };
            AddChild(_charsLayer);
            var root = new Control { Name = "root", MouseFilter = Control.MouseFilterEnum.Ignore };
            root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            _charsLayer.AddChild(root);
            // Positional, in the contract's order: play, new, create, cancel,
            // sign out, retry, select, name, female, vanguard, hair prev, hair next,
            // then Phase 18's edit, save, delete, confirm delete, keep.
            _charsView = new CharactersView(root,
                PlaySelected,
                () => _chars.NewCharacter(),
                () => _ = CreateCharacter(),
                () => _chars.Cancel(),
                SignOutFromSelect,
                () => _ = LoadCharacters(),
                i => _chars.Select(i),
                n => _chars.SetName(n),
                f => _chars.SetFemale(f),
                v => _chars.SetVanguard(v),
                () => _chars.PrevHair(),
                () => _chars.NextHair(),
                i => _chars.Edit(i),
                () => _ = SaveCharacter(),
                () => _chars.AskDelete(),
                () => _ = DeleteCharacter(),
                () => _chars.KeepIt(),
                () => _chars.PrevSkin(),
                () => _chars.NextSkin(),
                () => _chars.PrevSuit(),
                () => _chars.NextSuit());
            _charsView.Show(true);
            _stage = new CharacterStage(this, _assets);
            _charsView.OnStageDrag = dx => _stage?.Drag(dx);
            _charsView.OnExit = () => GetTree().Quit(0);
            _sun.Visible = false; // the world is not built; the Sun's shadow cascades only striped the stage
            _stageBody = _stageHair = _stageSkin = _stageSuit = null;
            _selectUp = true;
            GD.Print("select: open");
            if (!fake) _ = LoadCharacters();
        }

        /// <summary>The select's frame: the model onto the view, the stage turning, its body and hair following the model.</summary>
        private void SelectFrame(double dt)
        {
            _charsView.Set(_chars);
            string body = _chars.StageBody ?? "";   // "" = the empty stage (Loading, Failed)
            string hair = _chars.StageHair ?? "";
            string skin = _chars.StageSkin ?? "", suit = _chars.StageSuit ?? "";
            if (body != _stageBody || hair != _stageHair || skin != _stageSkin || suit != _stageSuit)
            {
                _stageBody = body;
                _stageHair = hair;
                _stageSkin = skin;
                _stageSuit = suit;
                _stage.Show(body == "" ? null : StageAsset(body), hair == "" ? null : hair, skin, suit);
            }
            _stage.Frame(dt);
            // Rig: -uiSelectPlay <s> presses PLAY in the select once a row is
            // selectable, so the select → world path runs headless.
            string selectPlay = Arg("-uiSelectPlay");
            if (selectPlay != null && _chars.CanPlay && _elapsed >= double.Parse(selectPlay, CultureInfo.InvariantCulture)) PlaySelected();
        }

        /// <summary>A body id the registry can draw: the `.f` asset falls back to its model's male body until it lands.</summary>
        private string StageAsset(string id)
        {
            if (_assets.Has(id)) return id;
            if (id.EndsWith(".f", StringComparison.Ordinal) && _assets.Has(id.Substring(0, id.Length - 2))) return id.Substring(0, id.Length - 2);
            return "char.player";
        }

        private void CloseSelect()
        {
            _selectUp = false;
            _sun.Visible = true;
            _stage?.Free();
            _stage = null;
            _charsView?.Show(false);
            _charsView = null;
            _charsLayer?.QueueFree();
            _charsLayer = null;
            _camera.Current = true;
        }

        /// <summary>The select gone, the launcher window back (a dead session, SIGN OUT).</summary>
        private void BackToLauncher()
        {
            if (_launcherView == null) { CloseSelect(); GetTree().Quit(0); return; } // a rig select has no launcher to return to
            _ = BackToLauncherCurtained();
        }

        private async System.Threading.Tasks.Task BackToLauncherCurtained()
        {
            _curtain.Visible = true;
            CloseSelect();
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            OpenLauncherWindow();
            _launcherView.Show(true);
            _launcherUp = true;
            _ui.Root.Visible = false;
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            _curtain.Visible = false;
        }

        /// <summary>A 401 anywhere in the select: both keys cleared, `SIGNED OUT · sign in again`.</summary>
        private void SessionRefused()
        {
            GD.Print("select: session refused, signed out");
            ClearIdentity();
            _login.Refused();
            BackToLauncher();
        }

        private void SignOutFromSelect()
        {
            SignOut();
            BackToLauncher();
        }

        /// <summary>GET /api/characters (RETRY, a vanished character): a fresh model in Loading, then the rows.</summary>
        private async System.Threading.Tasks.Task LoadCharacters()
        {
            var chars = _chars = new Characters();
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                using var budget = new System.Threading.CancellationTokenSource(AccountBudgetMs);
                using HttpRequestMessage req = AccountRequest(HttpMethod.Get, site + "/api/characters", null, Identity("session"));
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
                if (!_selectUp || chars != _chars) return;
                if ((int)resp.StatusCode == 401) { SessionRefused(); return; }
                if (!resp.IsSuccessStatusCode)
                {
                    GD.Print($"select: characters failed ({(int)resp.StatusCode})");
                    chars.Fail(LoadFailed);
                    return;
                }
                var rows = new List<CharacterRow>();
                foreach (Newtonsoft.Json.Linq.JToken r in Newtonsoft.Json.Linq.JArray.Parse(await resp.Content.ReadAsStringAsync(budget.Token)))
                    rows.Add(ParseRow(r));
                if (!_selectUp || chars != _chars) return;
                chars.Loaded(rows);
                GD.Print($"select: {rows.Count} characters");
            }
            catch (Exception e)
            {
                GD.Print($"select: characters unreachable ({e.GetType().Name})");
                if (_selectUp && chars == _chars) chars.Fail(LoadFailed);
            }
        }

        private const string LoadFailed = "COULD NOT LOAD CHARACTERS · retry";

        private static CharacterRow ParseRow(Newtonsoft.Json.Linq.JToken r) => new CharacterRow
        {
            Token = (string)r["token"] ?? "",
            Name = (string)r["name"] ?? "",
            Body = string.IsNullOrEmpty((string)r["body"]) ? "char.player" : (string)r["body"],
            Hair = string.IsNullOrEmpty((string)r["hair"]) ? "hair.none" : (string)r["hair"],   // an old server sends none
            Skin = string.IsNullOrEmpty((string)r["skin"]) ? Palette.DefaultSkin : (string)r["skin"],   // Phase 21; likewise
            Suit = string.IsNullOrEmpty((string)r["suit"]) ? Palette.DefaultSuit : (string)r["suit"],
            Credits = (long?)r["credits"] ?? 0,
            LastSeenMs = (long?)r["last_seen_ms"] ?? 0,
        };

        /// <summary>CREATE: POST /api/characters {name, body, hair, skin, suit}; 200 lists and selects it, 400/409 show the server's reason.</summary>
        private async System.Threading.Tasks.Task CreateCharacter()
        {
            if (_createBusy || !_chars.CanCreate) return;
            _createBusy = true;
            var chars = _chars;
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string json = new Newtonsoft.Json.Linq.JObject
                {
                    ["name"] = chars.Name,
                    ["body"] = Characters.BodyId(chars.Female, chars.Vanguard),
                    ["hair"] = chars.Hair,
                    ["skin"] = chars.Skin,
                    ["suit"] = chars.Suit,
                }.ToString(Newtonsoft.Json.Formatting.None);
                using var budget = new System.Threading.CancellationTokenSource(AccountBudgetMs);
                using HttpRequestMessage req = AccountRequest(HttpMethod.Post, site + "/api/characters", json, Identity("session"));
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
                string text = await resp.Content.ReadAsStringAsync(budget.Token);
                if (!_selectUp || chars != _chars) return;
                if ((int)resp.StatusCode == 401) { SessionRefused(); return; }
                if (!resp.IsSuccessStatusCode)
                {
                    GD.Print($"select: create refused ({(int)resp.StatusCode} {text.Trim()})");
                    chars.CreateFailed((int)resp.StatusCode, text.Trim());
                    return;
                }
                CharacterRow row = ParseRow(Newtonsoft.Json.Linq.JObject.Parse(text));
                chars.Created(row);
                GD.Print($"select: created {row.Name} ({row.Body}, {row.Hair}, {row.Skin}, {row.Suit})");
            }
            catch (Exception e)
            {
                GD.Print($"select: create unreachable ({e.GetType().Name})");
                if (_selectUp && chars == _chars) chars.CreateFailed(0, "");
            }
            finally
            {
                _createBusy = false;
            }
        }

        /// <summary>
        /// SAVE in edit mode: PATCH /api/characters/&lt;token&gt; with all of
        /// {name, hair, skin, suit} (renaming to its own name is allowed, so sending the
        /// unchanged one is harmless); 200 replaces the row, 400/404/409 show
        /// the server's reason under the form.
        /// </summary>
        private async System.Threading.Tasks.Task SaveCharacter()
        {
            if (_createBusy || !_chars.CanSave) return;
            _createBusy = true;
            var chars = _chars;
            CharacterRow editing = chars.Editing;
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string json = new Newtonsoft.Json.Linq.JObject
                {
                    ["name"] = chars.Name,
                    ["hair"] = chars.Hair,
                    ["skin"] = chars.Skin,
                    ["suit"] = chars.Suit,
                }.ToString(Newtonsoft.Json.Formatting.None);
                using var budget = new System.Threading.CancellationTokenSource(AccountBudgetMs);
                using HttpRequestMessage req = AccountRequest(HttpMethod.Patch, site + "/api/characters/" + Uri.EscapeDataString(editing.Token), json, Identity("session"));
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
                string text = await resp.Content.ReadAsStringAsync(budget.Token);
                if (!_selectUp || chars != _chars || chars.Editing != editing) return;
                if ((int)resp.StatusCode == 401) { SessionRefused(); return; }
                if (!resp.IsSuccessStatusCode)
                {
                    GD.Print($"select: save refused ({(int)resp.StatusCode} {text.Trim()})");
                    chars.CreateFailed((int)resp.StatusCode, text.Trim());
                    return;
                }
                CharacterRow row = ParseRow(Newtonsoft.Json.Linq.JObject.Parse(text));
                chars.Saved(row);
                GD.Print($"select: saved {row.Name} ({row.Hair}, {row.Skin}, {row.Suit})");
            }
            catch (Exception e)
            {
                GD.Print($"select: save unreachable ({e.GetType().Name})");
                if (_selectUp && chars == _chars && chars.Editing == editing) chars.CreateFailed(0, "");
            }
            finally
            {
                _createBusy = false;
            }
        }

        /// <summary>CONFIRM after DELETE: DELETE /api/characters/&lt;token&gt;; 200 removes the row.</summary>
        private async System.Threading.Tasks.Task DeleteCharacter()
        {
            if (_createBusy || _chars.Editing == null || !_chars.Deleting) return;
            _createBusy = true;
            var chars = _chars;
            CharacterRow editing = chars.Editing;
            try
            {
                string site = Launcher.SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                using var budget = new System.Threading.CancellationTokenSource(AccountBudgetMs);
                using HttpRequestMessage req = AccountRequest(HttpMethod.Delete, site + "/api/characters/" + Uri.EscapeDataString(editing.Token), null, Identity("session"));
                using HttpResponseMessage resp = await AccountHttp.SendAsync(req, budget.Token);
                string text = await resp.Content.ReadAsStringAsync(budget.Token);
                if (!_selectUp || chars != _chars || chars.Editing != editing) return;
                if ((int)resp.StatusCode == 401) { SessionRefused(); return; }
                if (!resp.IsSuccessStatusCode)
                {
                    GD.Print($"select: delete refused ({(int)resp.StatusCode} {text.Trim()})");
                    chars.CreateFailed((int)resp.StatusCode, text.Trim());
                    return;
                }
                chars.Deleted(editing.Token);
                GD.Print($"select: deleted {editing.Name}");
            }
            catch (Exception e)
            {
                GD.Print($"select: delete unreachable ({e.GetType().Name})");
                if (_selectUp && chars == _chars && chars.Editing == editing) chars.CreateFailed(0, "");
            }
            finally
            {
                _createBusy = false;
            }
        }

        /// <summary>PLAY in the select: the row's body on the local rig, its token saved, the stage gone, the connect.</summary>
        private void PlaySelected()
        {
            if (!_selectUp || !_chars.CanPlay) return;
            CharacterRow row = _chars.Rows[_chars.Selected];
            SelfBody = string.IsNullOrEmpty(row.Body) ? "char.player" : row.Body;
            _viewModel.SetBody(SelfBody);
            _character.Body = SelfBody;
            _character.Name = row.Name ?? "";
            SaveToken(row.Token); // Reconnect keeps working
            CloseSelect();
            _ui.Root.Visible = true;
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
            _selectBorn = true;
            _gotSnapshot = false;
            GD.Print($"select: play {row.Name} ({SelfBody})");
            Connect(row.Token);
        }

        /// <summary>
        /// GDD: a 1008 close before the first snapshot (the character went
        /// under you) returns to the select, reloaded. The pump would retry
        /// the dead token forever, so the client is replaced.
        /// </summary>
        private bool CharacterRefused()
        {
            if (!_selectBorn || _gotSnapshot || _net.LastCloseCode != 1008) return false;
            GD.Print("select: the server refused the character (1008), back to the select");
            _selectBorn = false;
            _net.Dispose();
            _net = new NetClient();
            OpenSelect(fake: false);
            return true;
        }

        // ---- select rig (-uiShot … -uiChars <state>) ----------------------------

        /// <summary>-uiChars &lt;state&gt;: the select in a named state with fake rows, no network.</summary>
        private void FakeChars(string state)
        {
            OpenSelect(fake: true);
            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var rows = new List<CharacterRow>
            {
                new CharacterRow { Token = "fake-kade", Name = "Kade", Body = "char.ubc.f", Hair = "hair.long", Credits = 1240, LastSeenMs = now - 2 * 3_600_000L },
                new CharacterRow { Token = "fake-tam", Name = "Tam", Body = "char.player", Hair = "hair.buzzed", Credits = 300, LastSeenMs = now - 3 * 86_400_000L },
                new CharacterRow { Token = "fake-vex", Name = "Vex", Body = "char.player.f", Hair = "hair.buns", Credits = 5, LastSeenMs = now },
            };
            switch (state)
            {
                case "select":
                    _chars.Loaded(rows);
                    // -uiCharsSelect <n>: pre-select fake row n (0 Kade, 1 Tam, 2 Vex)
                    _chars.Select(int.Parse(Arg("-uiCharsSelect") ?? "0", CultureInfo.InvariantCulture));
                    break;
                case "create":
                    _chars.Loaded(rows);
                    _chars.NewCharacter();
                    _chars.SetName("Ka");
                    _chars.SetFemale(true);
                    _chars.SetVanguard(true);
                    _chars.SetHair(Arg("-uiHair") ?? "hair.buns");   // -uiHair <id>: the form's hair for a shot
                    _chars.SetSkin(Arg("-uiSkin"));   // -uiSkin / -uiSuit <id>: its colours (Phase 21)
                    _chars.SetSuit(Arg("-uiSuit"));
                    break;
                case "edit":   // Phase 18: the form in edit mode on fake row 0
                    _chars.Loaded(rows);
                    _chars.Edit(0);
                    if (Arg("-uiSkin") is string es) _chars.SetSkin(es);
                    if (Arg("-uiSuit") is string eu) _chars.SetSuit(eu);
                    break;
                case "delete": // Phase 18: the inline DELETE confirm
                    _chars.Loaded(rows);
                    _chars.Edit(0);
                    _chars.AskDelete();
                    break;
                case "empty": _chars.Loaded(new List<CharacterRow>()); break;
                case "loading": break;
                case "failed": _chars.Fail(LoadFailed); break;
                default: GD.PushError($"-uiChars: unknown state {state}"); break;
            }
            GD.Print($"select: faked {_chars.Now}");
        }

        /// <summary>
        /// Mid-session: a newer release is downloaded in the background and
        /// the HUD asks for a restart. Nobody is pulled out of a fight -- it
        /// applies when the game closes (_ExitTree), and a player who
        /// never closes gets it at the next launch anyway.
        /// </summary>
        private async System.Threading.Tasks.Task CheckForUpdateInSession()
        {
            _updateChecking = true;
            try
            {
                if (await _updates.CheckForUpdatesAsync() is { } update)
                {
                    await _updates.DownloadUpdatesAsync(update);
                    _updateReady = update.TargetFullRelease;
                    GD.Print($"update: {_updates.CurrentVersion} -> {_updateReady.Version} ready, applies on exit");
                }
            }
            catch (Exception e)
            {
                GD.Print($"update: check failed ({e.Message})");
            }
            _updateChecking = false;
        }

        private const string ReleasesRepo = "https://github.com/stevenholder/space_adventure";

        // ---- lifecycle ------------------------------------------------------

        public override void _Ready()
        {
            // Velopack's install/update hooks arrive as process args; Godot
            // hands them through untouched. A no-op for anything not installed.
            VelopackApp.Build().SetArgs(OS.GetCmdlineArgs()).Run();

            string q = Arg("-quitAfter");
            if (q != null) _quitAfter = double.Parse(q, CultureInfo.InvariantCulture);

            GD.Print($"boot: godot {Engine.GetVersionInfo()["string"]} " +
                     $"dotnet {RuntimeInformation.FrameworkDescription} " +
                     $"display {DisplayServer.GetName()} window {DisplayServer.WindowGetSize().X}x{DisplayServer.WindowGetSize().Y} at {DisplayServer.WindowGetPosition().X},{DisplayServer.WindowGetPosition().Y}");

            if (Flag("-station"))
            {
                SetProcess(false);
                SetProcessInput(false);
                SetProcessUnhandledInput(false);
                if (DisplayServer.GetName() != "headless") OpenGameWindow();
                AddChild(new Station {
                    StartAtGate = Flag("-skipGate"), StartInShuttle = Flag("-shuttle"), StartInRange = Flag("-range"),
                    StartInFabrication = Flag("-fabrication"), StartInSalvage = Flag("-salvage"),
                    Check = Flag("-stationCheck"), Capture = Arg("-stationCapture") });
                return;
            }

            if (Flag("-selftest"))
            {
                GetTree().Quit(SelfTest());
                SetProcess(false); // Quit lands after this frame; no HUD was built for RunFrame to draw
                return;
            }

            // A player's launch opens the launcher window first (GDD
            // "Launcher"): sized and unscaled before anything else draws.
            // Rig: -uiDot leaves the window exactly as the engine created it
            // (what a Velopack hook run shows), for a screen capture.
            bool launcher = LauncherMode;
            if (Flag("-uiDot")) { /* stay the dot; -quitAfter ends the run */ }
            else if (launcher) OpenLauncherWindow();
            else OpenGameWindow();

            _material = new StandardMaterial3D
            {
                VertexColorUseAsAlbedo = true,
                Roughness = 1f,
                Metallic = 0f,
                SpecularMode = BaseMaterial3D.SpecularModeEnum.Disabled,
            };

            // Far enough that the whole planet reads as a planet from any
            // altitude a flight reaches (C36) — the world is ~380 m across
            // and the scripted orbits sit within ~1500 m.
            _camera = new Camera3D { Name = "Eye", Near = 0.05f, Far = 6000f, Fov = 60f };
            AddChild(_camera);
            _camera.Current = true;

            // The rig is drawn by the main camera, not a SubViewport overlay:
            // under gl_compatibility nothing in a transparent SubViewport
            // received any light (the rig rendered as an unlit black slab),
            // so the Unity-style camera stack is gone. ponytail: the rig can
            // clip into a wall closer than ~1.2 m; a depth-cleared overlay
            // pass is the upgrade if that ever reads badly on a real display.

            // The sun. Direction is what the Unity build had (Euler 35, −140
            // there), carried into the Sim frame as a vector.
            _sun = new DirectionalLight3D { Name = "Sun", LightEnergy = 1.0f, ShadowEnabled = true };
            _sun.LightCullMask &= ~VmLayer; // the rig has its own light
            AddChild(_sun);
            _sun.LookAtFromPosition(Vector3.Zero, new Vector3(-0.527f, -0.574f, 0.627f), Vector3.Up);

            // A light that follows the eye and reaches ONLY the rig (cull
            // mask). Ambient is low now that the sky is space, so a weapon
            // lit by the sun alone is a black cutout whenever you face away
            // from it. An omni, not a directional: a second DirectionalLight3D
            // never lit anything under gl_compatibility.
            _rigLight = new OmniLight3D { Name = "RigLight", LightEnergy = 2.5f, OmniRange = 3f, LightCullMask = VmLayer, ShadowEnabled = false };
            AddChild(_rigLight);

            // Until the sky lands with the world seed: black, with the same
            // faint ambient the space sky carries, so a face turned from the
            // sun is dim rather than a cutout.
            _environment = new WorldEnvironment
            {
                Name = "Environment",
                Environment = new Godot.Environment
                {
                    BackgroundMode = Godot.Environment.BGMode.Color,
                    BackgroundColor = Colors.Black,
                    AmbientLightSource = Godot.Environment.AmbientSource.Color,
                    AmbientLightColor = new Color(0.17f, 0.18f, 0.24f),
                    AmbientLightEnergy = 1f,
                },
            };
            AddChild(_environment);

            _fps = new FpsController(_camera, _input);
            _predictor = new Predictor();
            _timeline = new SnapshotTimeline();
            _assets = new AssetRegistry(_material);
            _views = new EntityViews(this, _material, _assets);
            _structures = new Structures(this, _material, _assets);
            _rocks = new Rocks(this, _assets);
            _viewModel = new ViewModel(_camera, _material, VmLayer, this, _assets);
            _viewModel.ArmsVisible = false; // until the world is up
            _fx = new CombatFx(this);
            _sfx = new Sfx(this) { Ear = () => _camera.GlobalPosition };
            _views.Sfx = _sfx;
            _hud = new Hud();
            _character = new Character();
            _interact = new Interaction(_views, _character);

            _ui = new UiRoot(this);
            _hudView = new HudView(_ui.Root);
            _combatFeed = new CombatFeed(_ui.Root);
            _map = new MapView(_ui.Root);
            _icons = new Icons(_assets.Root);
            _shopView = new ShopView(_ui.Root, _character, _interact, _icons, NextCmdSeq, b => _net.Send(b));
            _benchView = new BenchView(_ui.Root, _character, _skills, _icons, NextCmdSeq, b => _net.Send(b));
            _chestView = new ChestView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b));
            _deliverView = new DeliverView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b));
            _hotbar = new Hotbar();
            _hotbar.Load();
            _hotbarView = new HotbarView(_ui.Root, _hotbar, _character, _icons);
            _chatView = new ChatView(_ui.Root, SendChat) { Closed = () => _chat.Open = false };
            _bagsView = new BackpackView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b), _interact, _skills);
            _sheetView = new CharacterView(_ui.Root, _character, _skills, _icons, _assets, NextCmdSeq, b => _net.Send(b));
            _sheetView.SelfLabel = () => _views.LabelOf(_net.EntityId);
            _promptView = new PromptView(_ui.Root);
            _journalView = new JournalView(_ui.Root, _missionLog, _partyState, NearestBoard, NextCmdSeq, b => _net.Send(b));
            _journalView.Carried = _character.Count;
            _partyView = new PartyView(_ui.Root, _partyState, NearbyPlayers, NextCmdSeq, b => _net.Send(b));
            _partyFrames = new PartyFrames(_ui.Root);
            _skillsView = new SkillsView(_ui.Root, _skills, _character);
            _skillsFeed = new SkillsFeed(_ui.Root);
            Phase31Init(); // Boot.Phase31.cs: the downed screen, security tag, plates, the cone's downed prompt
            Phase33Init(); // Boot.Phase33.cs: the machine panel, the recipe tree
            Phase32Init(); // Boot.Phase32.cs: the gunsmith, fitted attachments on every gun
            _settings = new Settings();
            _settings.Load();
            _settingsView = new SettingsView(_ui.Root, _settings, ApplySettings);
            Binds.Load();
            _controlsView = new ControlsView(_ui.Root);
            _gameMenu = new GameMenuView(_ui.Root, () => GetTree().Quit(0), () => _settingsView.Show(true), LeaveToSelect, CanLeaveToSelect, () => _controlsView.Show(true));
            // The rig fixes its own window (--resolution, headless shots), so
            // the saved display mode is for a player's session only.
            // The launcher holds them back until PLAY.
            if (launcher) _fps.Sensitivity = FpsController.BaseSensitivity * _settings.MouseSensitivity;
            else if (!Rigged) ApplySettings();
            else GetTree().Root.ContentScaleFactor = _settings.UiScale;

            // -dumpNodes <asset id>: print the imported node tree and clips,
            // then quit. Pins the node-name and animation import rules.
            // -dumpSfx <dir>: write every synthesized sound as a .wav, then quit.
            string sfxDir = Arg("-dumpSfx");
            if (sfxDir != null)
            {
                foreach (var (name, wav) in new Sfx(this).All()) wav.SaveToWav($"{sfxDir}/{name}.wav");
                GD.Print($"sfx: wrote {new Sfx(this).All().Length} sounds to {sfxDir}");
                GetTree().Quit(0);
                return;
            }
            string dump = Arg("-dumpNodes");
            if (dump != null)
            {
                GD.Print(_assets.Describe(dump));
                GetTree().Quit(0);
                return;
            }

            _net = new NetClient();
            _serverUrl = ResolveServerUrl();
            string fake = Arg("-uiLauncher");
            string fakeChars = Arg("-uiChars");
            if (fakeChars != null) FakeChars(fakeChars);
            else if (launcher)
            {
                BuildLauncher();
                string fakeLogin = Arg("-uiLogin");
                if (fake != null) FakeLauncher(fake);
                if (fakeLogin != null) FakeLogin(fakeLogin);
                if (fake == null && fakeLogin == null) _ = UpdateStep(); // a faked state is never overwritten by the real check
            }
            else
            {
                _ = UpdateThenConnect();
                Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
            }

            // -uiShot <path>: save a screenshot once the world settles, the
            // review artifact for C60 (test/out/ui/) and the only eyes a
            // headless agent has.
            string shot = Arg("-uiShot");
            if (shot != null && (fake != null || fakeChars != null || Arg("-uiPlayReal") != null)) _ = SaveLauncherShot(shot);
            else if (shot != null) _ = SaveUiShot(shot);
        }

        public override void _ExitTree()
        {
            // Quitting with an update downloaded: hand it to Velopack, which
            // waits for this process to exit and swaps the files. No restart --
            // the player chose to quit; the next launch is the new build.
            if (_updates != null && _updateReady != null)
            {
                try { _updates.WaitExitThenApplyUpdates(_updateReady, silent: true, restart: false); }
                catch (Exception e) { GD.Print($"update: apply on exit failed ({e.Message})"); }
            }
            _net?.Dispose();
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
        }

        /// <summary>A bind waiting for its key takes the next press before the GUI or the game sees it.</summary>
        public override void _Input(InputEvent e)
        {
            if (_controlsView?.Listening != null && e is InputEventKey k && k.Pressed && !k.Echo)
            {
                _controlsView.Capture(k.PhysicalKeycode);
                GetViewport().SetInputAsHandled();
            }
        }

        public override void _UnhandledInput(InputEvent e) => _input.Feed(e);

        public override void _Process(double delta)
        {
            if (_updates != null && _updateReady == null && !_updateChecking && Clock.Now > _nextUpdateCheck)
            {
                _nextUpdateCheck = Clock.Now + UpdateEvery;
                _ = CheckForUpdateInSession();
            }
            // Godot .NET reports an unhandled exception and keeps running, which
            // is the same lie Unity's batchmode told: a headless run would log
            // the error and still exit 0. Under -quitAfter the exit code is the
            // verdict, so the first exception ends the run with a non-zero one.
            try
            {
                Clock.Dt = delta;
                if (_selectUp)
                {
                    _elapsed += delta;
                    if (_quitAfter >= 0 && _elapsed >= _quitAfter) GetTree().Quit(0);
                    else SelectFrame(delta);
                    return;
                }
                if (_launcherUp)
                {
                    _elapsed += delta;
                    if (_quitAfter >= 0 && _elapsed >= _quitAfter) GetTree().Quit(0);
                    else LauncherFrame();
                    return;
                }
                RunFrame(delta);
            }
            catch (Exception ex)
            {
                GD.PushError($"unhandled: {ex}");
                if (_quitAfter >= 0) GetTree().Quit(1);
                else throw;
            }
            finally
            {
                _input.EndFrame();
            }
        }

        // ---- the frame ------------------------------------------------------

        private void RunFrame(double delta)
        {
            _elapsed += delta;
            if (_quitAfter >= 0 && _elapsed >= _quitAfter)
            {
                GD.Print($"boot: quitting after {_elapsed:F1}s");
                GetTree().Quit(0);
                return;
            }

            DrainNetwork();
            if (CharacterRefused()) return;
            if (!_worldBuilt)
            {
                // No world yet: the only thing worth drawing is why.
                _hudView.SetBanner(LinkBanner(), true);
                return;
            }

            // The chat line, while open, swallows every game key (one gate:
            // InputState.Muted); Enter with nothing else open raises it.
            // The LineEdit owns Enter/Escape while it has focus.
            _input.Muted = _chat.Open;
            if (!_chat.Open && !ModalOpen && !_map.Open && (_input.Pressed(Key.Enter) || _input.Pressed(Key.KpEnter)))
            {
                _chat.Open = true;
                _chatView.SetOpen(true);
            }

            // Escape: close whatever is open; with nothing open, the game
            // menu (WoW's rule). The menu itself frees the cursor, so the
            // old "Esc frees the cursor" latch is gone.
            if (_input.Pressed(Key.Escape))
            {
                if (ModalOpen || _map.Open) CloseAllPanels();
                else _gameMenu.Show(true);
            }
            if (_input.Pressed(Key.F3)) _hud.DebugOpen = !_hud.DebugOpen;
            if (_input.Pressed(Binds.Of("map"))) _map.Toggle();
            // R reloads when a gun is worn; the server would refuse otherwise,
            // and a refusal for pressing R with empty hands is noise.
            // Tab swaps the hand between the gun and the melee weapon (when
            // both are worn). The server answers with `equipped`; flipping
            // here too means the swap shows on the frame the key went down.
            if (_input.Pressed(Binds.Of("swap")) && _character.Primary != "" && _character.Melee != "")
            {
                _character.WieldMelee = !_character.WieldMelee;
                _net.Send(Character.WieldCmd(NextCmdSeq(), _character.WieldMelee));
            }
            if (_input.Pressed(Binds.Of("reload")) && !_selfDowned && _character.Held == _character.Primary && _character.Defs.Item(_character.Primary)?.Weapon != null)
            {
                _net.Send(Character.ReloadCmd(NextCmdSeq()));
                // Cosmetic and local, like the muzzle flash: the arms time
                // themselves to the weapon's reload_time.
                double rt = Phase32ReloadPressed(); // Phase 32: the folded reload_time, shots held until it ends
                _viewModel.Reload(rt > 0 ? rt : 2.0);
                _sfx.Reload(rt > 0 ? rt : 2.0);
            }
            // Phase 13: 1–5 Q E T Z X fire the hotbar; Shift picks the second
            // row (Shift is also sprint — a hotkey while sprinting fires the
            // shift row, which is what a modifier means).
            _hotbarView.Shift = (Hotbar.ShiftRow && _input.Held(Binds.Of("sprint"))) || _rigShift;
            foreach (Key k in Hotbar.Keys)
                if (_input.Pressed(k)) FireHotbar(Hotbar.SlotFor(k, _hotbarView.Shift));
            if (_input.Pressed(Binds.Of("bags"))) OpenPanel(_bagsView, _sheetView);
            if (_input.Pressed(Binds.Of("sheet"))) OpenPanel(_sheetView, _bagsView);
            if (_input.Pressed(Binds.Of("journal")))
            {
                bool open = !_journalView.Open;
                _journalView.Show(open);
                if (open)
                {
                    _partyView.Show(false);
                    uint board = NearestBoard();
                    if (board != 0)
                        _net.Send(Encode.Cmd(NextCmdSeq(), Op.MissionList, $"{{\"npc\":{board}}}"));
                }
            }
            if (_input.Pressed(Binds.Of("party")))
            {
                bool open = !_partyView.Open;
                _partyView.Show(open);
                if (open) _journalView.Show(false);
            }
            if (_input.Pressed(Binds.Of("skills"))) ToggleSkills();
            if (_input.Pressed(Binds.Of("gunsmith"))) ToggleGunsmith(); // Phase 32

            // The map and the panels want the pointer. Movement keeps working
            // under either.
            bool wantsCursor = _map.Open || ModalOpen;
            if (wantsCursor && Godot.Input.MouseMode == Godot.Input.MouseModeEnum.Captured)
                Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
            else if (!wantsCursor && Godot.Input.MouseMode != Godot.Input.MouseModeEnum.Captured)
                Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
            // The pilot's mouse steers the ship, never the view (GDD:
            // hull-fixed camera). Accumulate the raw delta for SendTick.
            bool captured = Godot.Input.MouseMode == Godot.Input.MouseModeEnum.Captured;
            bool piloting = Piloting;
            _fps.MouseLookEnabled = captured && !piloting;
            if (piloting && captured) _mouseAccum += _input.MouseDelta;

            State state = _predictor.State;
            // Seated, the local up comes from the vehicle — the body predictor
            // is reset and its position stale.
            Vec3 upPos = state.Pos;
            if (_seat != 0)
            {
                if (SeatKind == EntityType.Ship && _ship.Ready) upPos = _ship.State.Pos;
                else if (_rover.Ready) upPos = _rover.State.Pos;
            }
            _fps.RecoilEnabled = _seat == 0;
            LocalInput li = _fps.Sample(upPos.Normalized(), state.Facing);
            RigInput(ref li);
            GunplayInput(ref li, captured);
            if (li.FirePressed && _seat == 0) _fps.Recoil.Hold(Clock.Now);   // a held trigger keeps the burst open

            // Fixed 20 Hz input, matching the server's tick. Sending at frame
            // rate would put several inputs in one tick, and the server keeps
            // only the last: the rest of the movement silently never happens.
            _tickAccumulator += delta;
            while (_tickAccumulator >= Rules.DT)
            {
                _tickAccumulator -= Rules.DT;
                SendTick(li);
            }
            // Draw poses between the last two predicted ticks (Smoothing.cs).
            double alpha = _tickAccumulator / Rules.DT;
            _predictor.Smooth.Advance(alpha, delta);
            _rover.Smooth.Advance(alpha, delta);
            _ship.Smooth.Advance(alpha, delta);

            // Look-at targeting, then E. The shop swallows E so closing it
            // does not immediately reopen it on the same key press.
            if (_seat == 0)
            {
                Vector3 eye = Frame.ToGodot(state.Pos);
                eye += eye.Normalized() * FpsController.EyeHeight;
                _interact._selfId = _net.EntityId;
                _interact.Update(eye, Frame.ToGodot(li.Look));
            }
            // An NPC's panel closes when you walk away from the NPC (GDD
            // `ui_close_dist`): the shop and the bench are somebody's counter.
            if (_interact.ShopOpen && OutOfCounterRange(_interact.ShopNpc)) { _interact.CloseShop(); _shopView.Show(false); }
            if (_benchView.Open && _benchView.Bench != 0 && OutOfCounterRange(_benchView.Bench)) _benchView.Show(false);
            else if (_chestView.Open && _chestView.Chest != 0 && OutOfCounterRange(_chestView.Chest, _chestView.HoldCap > 0 ? HoldCloseDist : CounterCloseDist)) _chestView.Show(false);
            // A site's panel also closes the moment the site becomes the dock (its id despawns first).
            else if (_deliverView.Open && _deliverView.Site != 0 && OutOfCounterRange(_deliverView.Site)) _deliverView.Show(false);
            else if (Clock.Now > _noticeUntil) _interact.Notice = "";
            // After the clear above, or the hint is wiped the frame it is set.
            if (_seat != 0 && Clock.Now > _noticeUntil) _interact.Notice = SeatKind == EntityType.Ship ? "F  ·  exit ship" : "F  ·  exit rover";
            if (li.InteractPressed && !_map.Open && !(_bagsView.Open || _sheetView.Open)) OnInteract();
            UpdateStructureHold(li.InteractHeld || _rigHoldF);

            Phase31Frame(li); // downed poses, the low eye, revive / execute / give-up holds
            Phase33Frame(); // the machine panel's poll, bar and walk-away close
            Phase32Frame(); // fitted attachments, the optic's sight line and zoom, the laser dot
            ArmsFrame(); // Boot.Arms: downed bodies' clips; the rig's third-person stand-in (-uiThird)
            _timeline.OneWaySeconds = _net.RttMs > 0 ? _net.RttMs / 2000.0 : 0.0;
            _views.Render(_timeline, _net.EntityId);
            if (_seat != 0) PlaceSeatCamera();
            else _fps.PlaceCamera(_predictor.Smooth.Pos);
            _views.PlaceSeated();   // after the vehicle you drive has moved
            _views.HideNearCamera(_camera.GlobalPosition, _net.EntityId); // no camera inside another body
            _rigLight.GlobalPosition = _camera.GlobalTransform * new Vector3(-0.10f, 0.30f, 0.05f); // above and a little left of the eye: lights the top and the left flank the hip pose turns to the eye (framing pass)

            // The rig follows the character sheet, which is the one place
            // that knows what is equipped. The body stands where the
            // simulation puts it, and the rig sways against the real speed
            // rather than the input.
            // -rigArmed: show the rig without a purchase (screenshot rig).
            // The server still drops the shots of an unarmed player.
            // -rigHold <item>: any weapon item (a blade too) in hand the same way.
            if ((_rigArmed || _rigHold != null) && string.IsNullOrEmpty(_character.Primary)) _character.Primary = _rigHold ?? "weapon.pulse";
            // -rigBody <asset>: the local body (and its first-person arms) for a
            // shot, before any -rigWorn piece hangs on it.
            if (_rigBody != null && _viewModel.BodyReady)
            {
                SelfBody = _rigBody;
                _viewModel.SetBody(_rigBody);
                _character.Body = _rigBody;
                GD.Print($"rig: body {_rigBody}");
                _rigBody = null;
            }
            if (_rigWorn.Count > 0 && _viewModel.BodyReady)
            {
                foreach (var (slot, asset) in _rigWorn)
                {
                    _viewModel.Wear(slot, asset);
                    GD.Print($"rig: wearing {slot}={asset}");
                }
                _rigWorn.Clear();
            }
            _viewModel.ArmsVisible = CanShoot && !_selfDowned;
            string held = _character.Held;
            bool holding = CanShoot && !_selfDowned && !string.IsNullOrEmpty(held);
            _viewModel.Hold(holding ? _views.Defs.ItemAsset(held) : "", holding ? _views.Defs.HoldSuffix(held) : "");
            _viewModel.BodyVisible = _seat == 0 && !_selfDowned; // downed: the eye is on the ground, inside the standing body
            State body = _predictor.State;
            _viewModel.Place(_predictor.Smooth.Pos, body.Facing);
            // Right mouse aims, only while the world has the pointer (a free
            // cursor's right-click belongs to the bags and the hotbar).
            bool aiming = AimHeld(captured);
            // Sprinting by the bit actually sent (aim and fire clear it) and
            // faster than a walk: the gun goes to its sprint pose. Hysteresis
            // (in past walk + 0.5, out under walk), and no grounded test: a
            // bump in the ground flickered the pose for a frame.
            double hs = HorizontalSpeed(body);
            _sprintPose = _seat == 0 && (li.ActionMask & Net.Action.Sprint) != 0
                && hs > Rules.WalkSpeed + (_sprintPose ? 0.0 : 0.5);
            _viewModel.Sprinting = _sprintPose;
            float clear = _rigLowered ? 0f
                : _seat == 0 ? ViewModel.Blocked(_camera.GlobalPosition, -_camera.GlobalBasis.Z, ViewModel.Reach, _colliders, _terrain)
                : float.PositiveInfinity;
            _viewModel.Tick(_fps.LookDelta, (float)body.Vel.Length, (float)delta, aiming, clear);
            // Footsteps: one per stride while on foot and on the ground.
            if (_seat == 0 && body.Grounded && body.Vel.Length > 0.5)
            {
                _stepDist += (float)(body.Vel.Length * delta);
                if (_stepDist > (body.Vel.Length > CharacterAnim.SprintAt ? 1.0f : 0.75f)) { _stepDist = 0; _sfx.OwnStep(_stepN++); }
            }
            _fx.Tick();

            UpdateHudView();
            Phase31Hud();
            ChatFrame();
            _combatFeed.Tick(_camera);
            _skillsFeed.Tick(_skills, _character.Defs, (float)Clock.Now);

            _statFrames++;
            if (delta > _statWorstDt) _statWorstDt = delta;
            double now = Clock.Now;
            if (now - _statWindowStart >= 5.0)
            {
                // The first window is skipped: it contains scene build and
                // model loads, which are startup cost, not frame budget.
                if (_statWindowStart > 0)
                    GD.Print($"framestats: {_statFrames / (now - _statWindowStart):F1} fps avg, worst frame {_statWorstDt * 1000:F1} ms, {_views.Count} entities");
                _statWindowStart = now;
                _statFrames = 0;
                _statWorstDt = 0;
            }
        }

        /// <summary>E, on whatever the cone picked.</summary>
        private void OnInteract()
        {
            if (_seat != 0)
            {
                // Always available, at any speed (GDD; C32).
                _net.Send(Encode.Disembark());
                return;
            }
            if (Phase31Swallows()) return; // downed, or F on a downed body (Phase31Frame holds it)
            if (_interact.ShopOpen) { _interact.CloseShop(); _shopView.Show(false); return; }
            if (_benchView.Open) { _benchView.Show(false); return; }
            if (_chestView.Open) { _chestView.Show(false); return; }
            if (_deliverView.Open) { _deliverView.Show(false); return; }
            if (Phase33InteractCloses()) return; // the machine panel / recipe tree
            if (_interact.Target == 0) return;
            switch (_interact.TargetType)
            {
                case EntityType.Node:
                    // Phase 12: the channel is the server's; the reply's
                    // duration starts the bar, gather_end ends it.
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.Gather, $"{{\"node\":{_interact.Target}}}"));
                    break;
                case EntityType.Structure when _views.TryGet(_interact.Target, out var sv):
                    // Phase 23: my own waits to see if F is held (a pick-up);
                    // anyone else's opens now.
                    if (_interact.IsMine(sv)) { _holdTarget = sv.Id; _holdStart = Clock.Now; }
                    else OpenStructure(sv);
                    break;
                case EntityType.Npc when _views.TryGet(_interact.Target, out var kv) && IsBank(kv.Label):
                    OpenBank(_interact.Target); // Phase 31
                    break;
                case EntityType.Npc when _views.TryGet(_interact.Target, out var bv) && UI.CraftRules.StationOfNpc(_character.Defs, bv.Label) != "":
                    OpenStation(_interact.Target, UI.CraftRules.StationOfNpc(_character.Defs, bv.Label));
                    break;
                case EntityType.Player:
                    // Look + E is the fast invite path (GDD "Parties").
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.PartyInvite, $"{{\"target\":{_interact.Target}}}"));
                    _interact.Notice = "invite sent";
                    _noticeUntil = Clock.Now + 2;
                    break;
                case EntityType.Npc when _views.TryGet(_interact.Target, out var tv) && tv.Label == "npc.dispatcher":
                    // The dispatcher is a BOARD, not a shop: E opens the
                    // journal and asks for the offers.
                    _journalView.Show(true);
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.MissionList, $"{{\"npc\":{_interact.Target}}}"));
                    break;
                case EntityType.Vehicle:
                case EntityType.Ship:
                    // Phase 30: wait to see if F is held (the cargo hold); a
                    // tap boards (UpdateStructureHold), as before.
                    _holdTarget = _interact.Target; _holdStart = Clock.Now;
                    break;
                default:
                {
                    byte[] cmd = _interact.OpenShop(NextCmdSeq());
                    if (cmd != null)
                    {
                        _net.Send(cmd);
                        _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                    }
                    break;
                }
            }
        }

        /// <summary>
        /// Camera at the seat eye point (GDD seat_eye, sim frame — which is
        /// the vehicle's local frame here, no conversion). The control seat
        /// sees the PREDICTED vehicle; steering one that lags your own input
        /// by a round trip is the bug prediction exists to kill. A passenger
        /// rides the interpolated view like any remote entity. Rotation stays
        /// the FpsController's — free look in every seat — except the
        /// pilot's, which is hull-fixed.
        /// </summary>
        private void PlaceSeatCamera()
        {
            bool ship = SeatKind == EntityType.Ship;
            Transform3D hull;
            bool haveView = _views.TryGet(_seatVehicle, out var vv) && vv.Root != null;
            if (_seat == 1 && (ship ? _ship.Ready : _rover.Ready))
            {
                RenderSmoother sm = ship ? _ship.Smooth : _rover.Smooth;
                Vec3 p = sm.Pos;
                Quat q = sm.Rot;
                hull = new Transform3D(Frame.BasisOf(q), Frame.ToGodot(p));
                if (haveView) vv.Root.GlobalTransform = hull;
            }
            else if (haveView)
            {
                hull = vv.Root.GlobalTransform;
            }
            else return; // no vehicle row seen yet; keep last camera pose

            var table = ship ? ShipSeatEye : RoverSeatEye;
            int seat = _seat < table.Length ? _seat : 1;
            _camera.GlobalPosition = hull * Frame.ToGodot(table[seat]);

            // The pilot's camera is hull-fixed: orientation IS the ship's
            // attitude, the mouse steers the ship, not the view (GDD "Camera
            // and rig"). The ship's forward is +Z and a Camera3D looks down
            // −Z, so the hull basis is turned about its own up first.
            if (ship && _seat == 1) _camera.GlobalBasis = hull.Basis * Frame.ModelFlip;
        }

        private const double PulseRecoilV = 0.32;   // the pulse rifle's recoil_v: the arms' kick is scaled against it

        /// <summary>Right mouse aims, only while the world has the pointer (a free cursor's right-click belongs to the bags and the hotbar).</summary>
        private bool AimHeld(bool captured) => _rigAim || (CanShoot && Swung == null && _input.RightButtonHeld && captured);

        private static double HorizontalSpeed(State st)
        {
            Vec3 up = st.Pos.Normalized();
            return (st.Vel - up * Vec3.Dot(st.Vel, up)).Length;
        }

        /// <summary>
        /// Phase 28 input rules, on the mask BOTH the predictor and the wire
        /// get: the aim bit while the view model is aiming a gun on foot (a
        /// blade or empty hands never set it); aiming clears sprint; pressing
        /// fire with a gun ends the sprint for FireEndsSprintFor so it comes up.
        /// </summary>
        private void GunplayInput(ref LocalInput li, bool captured)
        {
            bool gun = _seat == 0 && _viewModel.Armed && Swung == null && !_hud.Dead && !_selfDowned;
            bool aim = gun && AimHeld(captured) && !_viewModel.Lowered;
            if (gun && li.FirePressed && (li.ActionMask & Net.Action.Sprint) != 0) _sprintHoldUntil = Clock.Now + FireEndsSprintFor;
            if (aim || (gun && Clock.Now < _sprintHoldUntil)) li.ActionMask &= ~Net.Action.Sprint;
            if (aim) li.ActionMask |= Net.Action.Aim;
        }

        /// <summary>One local gun shot: the view's kick (on foot) and the predicted cone's bloom.</summary>
        private void LocalShotRecoil(WeaponDef wd, bool aimed)
        {
            double now = Clock.Now;
            if (_seat == 0)
            {
                bool first = _fps.Recoil.BurstOver(now);
                // A burst drifts one way, like a pattern; each burst rolls its own.
                if (first) _recoilBias = (_recoilRng.Next(2) == 0 ? -1 : 1) * (0.5 + 0.5 * _recoilRng.NextDouble());
                var (up, side) = ViewRecoil.ShotKick(wd, first, aimed, _recoilBias, _recoilRng.NextDouble() * 2 - 1);
                // Phase 30: a worn weapon kicks harder, as the server's spread grows (ViewModel.WearScale).
                float wear = 1f; // Phase 32: wear is in the folded table (WeaponFold) wd already is
                _fps.Kick((float)up * wear, (float)side * wear, ViewRecoil.SettleDelay(wd.FireInterval), wd.RecoilRecover);
            }
            if (_character.Primary != _coneWeapon) { _cone.Reset(); _coneWeapon = _character.Primary; }
            _cone.Shot(wd, now, ConeStance(wd, aimed));
            _localShots++;
        }

        /// <summary>The server's stance rule on the predicted body (a seat: 1).</summary>
        private double ConeStance(WeaponDef wd, bool aimed)
        {
            if (_seat != 0) return 1;
            State st = _predictor.State;
            return ConeOfFire.Stance(wd, aimed, HorizontalSpeed(st) > ConeOfFire.MovingSpeed, !st.Grounded);
        }

        private void SendTick(LocalInput li)
        {
            _seq++;

            if (Piloting)
            {
                // Pilot: mode 1, v = [thrust, roll, yaw_rate, pitch_rate, 0]
                // (GDD flight input map). Mouse deltas were accumulated per
                // frame; convert to rad/s over the tick. Rightward drag →
                // negative yaw (left turn positive, RH rule about +Y); upward
                // drag (pointer −Y) → negative pitch, which is nose up.
                double yaw = -_mouseAccum.X / Rules.DT * KRate;
                double pitch = _mouseAccum.Y / Rules.DT * KRate;
                _mouseAccum = Vector2.Zero;
                var finp = new FlightInput
                {
                    Thrust = li.MoveY,
                    Roll = -li.MoveX, // A (strafe −1) = roll left = +1
                    YawRate = yaw,
                    PitchRate = pitch,
                    Boost = (li.ActionMask & Net.Action.Sprint) != 0,
                };
                _ship.Colliders = WithMovingBodies(_seatVehicle);
                _ship.Apply(_seq, finp);
                _net.Send(Encode.Input(
                    (float)finp.Thrust, (float)finp.Roll,
                    (float)finp.YawRate, (float)finp.PitchRate, 0,
                    finp.Boost ? Net.Action.Boost : (ushort)0, _seq, 1));
                return;
            }
            if (_seat == 1)
            {
                // Driving: mode 2, v = [throttle, steer, 0, 0, 0]. Forward
                // key is throttle, strafe keys steer (PROTOCOL "input").
                double throttle = li.MoveY, steer = li.MoveX;
                _rover.Colliders = WithMovingBodies(_seatVehicle);
                _rover.Apply(_seq, throttle, steer);
                _net.Send(Encode.Input((float)throttle, (float)steer, 0, 0, 0, 0, _seq, 2));
                return;
            }
            if (_seat != 0)
            {
                // Passenger: movement is ignored server-side, but look still
                // flows for pitch_q. Send it zeroed so nothing depends on the mercy.
                _net.Send(Encode.Input(0, 0,
                    (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z, 0, _seq));
                return;
            }

            // Dead: the server ignores everything but look, so predict the
            // same -- moving a corpse locally only earned a teleport back
            // when the snapshot arrived.
            if (_hud.Dead)
            {
                li.MoveX = 0; li.MoveY = 0; li.ActionMask = 0; li.FirePressed = false;
            }
            // Phase 31: downed crawls -- no sprint, jump, aim or trigger.
            if (_selfDowned) { li.ActionMask = 0; li.FirePressed = false; }
            var input = new Sim.Input
            {
                MoveX = li.MoveX,
                MoveY = li.MoveY,
                LookDir = li.Look,
                ActionMask = li.ActionMask,
                // Phase 30: the server's own numbers (the `gear` event), so the
                // prediction runs the step the server runs: Athletics × the
                // heaviest worn weight class, and the encumbrance state.
                SprintMult = (1 + _skills.EfficacyBonus(_character.Defs, "athletics")) * _character.Gear.Sprint,
                // Phase 31: crawling while our row says downed.
                Load = PredictedLoad(_selfDowned, _character.Gear.Load),
            };
            _predictor.SetColliders(WithMovingBodies(0));
            _predictor.Apply(_seq, input);
            _net.Send(Encode.Input(
                (float)li.MoveX, (float)li.MoveY,
                (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z,
                (ushort)li.ActionMask, _seq));

            // Nothing happens without a weapon: the server drops a `fire`
            // from an unarmed player outright, and a muzzle flash anyway is a
            // lie. Cadence is enforced server-side and an early shot is
            // DROPPED, so hold to the weapon's own interval. The shot names
            // the input that was in effect when the trigger went down; the
            // server rewinds by how far back that input executed.
            // An empty magazine does not fire: the server drops the shot anyway
            // (server.go fireLocked), and drawing a flash and recoil for it
            // made an empty gun look like it was shooting. -1 = not known yet.
            // A hand weapon swings instead: same `fire`, no magazine, paced by
            // its interval; the server resolves who the arc touches.
            if (Swung is MeleeDef melee)
            {
                if (li.FirePressed && _viewModel.Armed && _seat == 0 && Clock.Now >= _nextFireAt)
                {
                    _nextFireAt = Clock.Now + (melee.Interval > 0 ? melee.Interval : 0.6);
                    _net.Send(Encode.Fire(_seq, (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z));
                    _viewModel.Swing(_character.Defs.SwingClip(_character.Held), melee.Interval > 0 ? melee.Interval : 0.6);
                    _sfx.Swing(melee.Hands >= 2);
                }
            }
            // No shot while the gun is still in its sprint or lowered pose:
            // the press ended the sprint (GunplayInput), the gun comes up, then it fires.
            else if (li.FirePressed && _viewModel.Armed && CanShoot && _character.Magazine != 0 && Clock.Now >= _nextFireAt
                     && (_seat != 0 || _viewModel.GunUp) && !Phase32Reloading)
            {
                WeaponDef wd = _character.PrimaryWeapon; // Phase 32: folded (attachments, ammo, wear)
                double fi = wd?.FireInterval ?? 0;
                _nextFireAt = Clock.Now + (fi > 0 ? fi : FireIntervalSeconds);
                _net.Send(Encode.Fire(_seq, (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z));
                if (!(wd?.NoFlash ?? false)) _fx.OnLocalFire(_viewModel.Muzzle, _viewModel.Layers); // Phase 32: a suppressor shows none
                // The arms kick (scaled by the gun's climb against the pulse
                // rifle's) and, on foot, the view does too (Phase 28 recoil).
                _viewModel.Fire(wd != null && wd.RecoilV > 0 ? (float)(wd.RecoilV / PulseRecoilV) : 1f);
                if (wd != null) LocalShotRecoil(wd, (li.ActionMask & Net.Action.Aim) != 0);
                _sfx.OwnShot(_character.Primary, Phase32Loudness(_character.Primary, wd)); // Phase 32: folded sound_radius over the bare gun's
            }
            else if (li.FirePressed && _viewModel.Armed && CanShoot && _character.Magazine == 0 && Clock.Now >= _nextFireAt)
            {
                _nextFireAt = Clock.Now + 0.3;   // an empty gun clicks, it does not rattle
                _sfx.DryFire();
            }
        }

        // ---- the wire -------------------------------------------------------

        private void DrainNetwork()
        {
            while (_net != null && _net.Poll(out Net.Frame frame))
            {
                try
                {
                    HandleFrame(frame);
                }
                catch (WireException e)
                {
                    GD.PushError($"malformed {frame.Type:x4}: {e.Message}");
                }
            }
        }

        private void HandleFrame(Net.Frame frame)
        {
            switch (frame.Type)
            {
                case Msg.Terrain:
                {
                    TerrainMsg t = Decode.Terrain(frame.Reader);
                    _terrain = TerrainField.FromWire(t.Radii, t.RadiusMin, t.RadiusMax);
                    _sfx.Terrain = _terrain;
                    _hudView.Terrain = _terrain;
                    BuildWorld();
                    break;
                }
                case Msg.Colliders:
                {
                    Net.Collider[] rows = Decode.Colliders(frame.Reader);
                    _colliders = new Sim.Collider[rows.Length];
                    for (int i = 0; i < rows.Length; i++)
                    {
                        _colliders[i] = new Sim.Collider
                        {
                            Kind = (Sim.ColliderKind)rows[i].Kind,
                            Center = new Vec3(rows[i].CenterX, rows[i].CenterY, rows[i].CenterZ),
                            Half = new Vec3(rows[i].HalfX, rows[i].HalfY, rows[i].HalfZ),
                            Rot = new Quat(rows[i].QuatX, rows[i].QuatY, rows[i].QuatZ, rows[i].QuatW),
                        };
                    }
                    _predictor.SetColliders(_colliders);
                    // Same array to the predictor and to the renderer, so what
                    // you walk into is what you can see.
                    _structures.Build(_colliders);
                    _sfx.Colliders = _colliders;   // and what you hear through
                    _hudView.Colliders = _colliders;   // and whose health bar you see
                    GD.Print($"colliders: {_colliders.Length}");
                    break;
                }
                case Msg.Props:
                    // Drawn by Structures; the solid ones collide.
                {
                    var props = Decode.Props(frame.Reader);
                    _structures.BuildProps(props);
                    // ...and, since full collision, the solid ones are walls
                    // (sim/props.go): prediction pushes out of them as the
                    // server does.
                    var solid = new List<Sim.Collider>();
                    foreach (var p in props)
                        if (Sim.Collide.PropCollider(p.Asset, new Vec3(p.PosX, p.PosY, p.PosZ),
                                new Quat(p.QuatX, p.QuatY, p.QuatZ, p.QuatW), p.Scale, out Sim.Collider c))
                            solid.Add(c);
                    _propColliders = solid.ToArray();
                }
                    break;
                case Msg.Defs:
                {
                    // Item names, kinds and equipment slots, and the `asset`
                    // id behind every entity, which is what tells EntityViews
                    // which model in art/manifest.json to load.
                    Defs defs = Decode.Defs(frame.Reader);
                    _character.Defs = defs;
                    _views.Defs = defs;
                    // The wallet and the worn set are only ever pushed in a
                    // reply, so ask once now: the credits and ammo boxes read
                    // "—" until the first shop or reload otherwise.
                    _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                    break;
                }
                case Msg.Spawn:
                    _views.OnSpawn(Decode.Spawn(frame.Reader));
                    break;
                case Msg.Despawn:
                    _views.OnDespawn(Decode.Despawn(frame.Reader));
                    break;
                case Msg.Snapshot:
                {
                    Snapshot snap = Decode.Snapshot(frame.Reader);
                    _gotSnapshot = true;
                    _timeline.Add(snap, Clock.Now);
                    foreach (var row in snap.Entities)
                    {
                        Phase31Row(row); // Boot.Phase31.cs: the downed set, our own downed flag
                        if (row.Id == _net.EntityId)
                        {
                            // Occupancy is whatever our row says. On a seat
                            // change, drop the stale predictor.
                            if (row.ParentId != _seatVehicle || row.Seat != _seat)
                            {
                                _seatVehicle = row.ParentId;
                                _seat = row.Seat;
                                _rover.Reset();
                                _ship.Reset();
                                _mouseAccum = Vector2.Zero;
                                if (_seat != 0) _predictor.Reset();
                            }
                            if (_seat == 0)
                            {
                                _predictor.Reconcile(
                                    new Vec3(row.PosX, row.PosY, row.PosZ),
                                    new Vec3(row.VelX, row.VelY, row.VelZ),
                                    SnapshotTimeline.FacingOf(row),
                                    row.Grounded,
                                    snap.AckSeq);
                            }
                            _hud.Health = row.Health;
                            _character.Health = row.Health;
                            // Death is the server's call (GDD: dead flag set,
                            // input ignored except look). Latch the moment for
                            // the countdown; the flag clearing is the respawn.
                            if (!_rigDeathDemo)
                            {
                                if (row.Dead && !_hud.Dead) _hud.DeadSince = Clock.Now;
                                _hud.Dead = row.Dead;
                            }
                        }
                        else if (_seat != 0 && row.Id == _seatVehicle)
                        {
                            // Our row precedes world entities in the snapshot
                            // (players first), so _seat is already current.
                            var pos = new Vec3(row.PosX, row.PosY, row.PosZ);
                            var vel = new Vec3(row.VelX, row.VelY, row.VelZ);
                            var q = new Quat(row.QuatX, row.QuatY, row.QuatZ, row.QuatW);
                            if (SeatKind == EntityType.Ship)
                                _ship.Reconcile(pos, vel, q, row.Grounded, row.Space, snap.AckSeq);
                            else
                                _rover.Reconcile(pos, vel, q, row.Grounded, snap.AckSeq);
                        }
                    }
                    break;
                }
                case Msg.Event:
                {
                    EventMsg ev = Decode.Event(frame.Reader);
                    switch (ev.EventId)
                    {
                        case EventId.ShotFired when ev.EntityId == _net.EntityId:
                            _character.OnShotFired();
                            goto case EventId.ShotFired;
                        case EventId.ShotFired:
                            // Our own shots are drawn from the barrel; everyone
                            // else's from the origin the server reported.
                            _fx.OnShotFired(ev, ev.EntityId == _net.EntityId ? _viewModel.MuzzlePosition : (Vector3?)null);
                            if (ev.EntityId != _net.EntityId && ev.Data.Length >= 12)
                            {
                                var sr = new WireReader(ev.Data);
                                Vector3 from = Frame.ToGodot(new Vec3(sr.ReadF32(), sr.ReadF32(), sr.ReadF32()));
                                _sfx.ShotAt(from, _views.TryGet(ev.EntityId, out var shooter) ? shooter.EquippedItem : "", Phase32Loudness(ev.EntityId)); // Phase 32: a suppressor carries less
                            }
                            break;
                        case EventId.Hit:
                            _fx.OnHit(ev, _net.EntityId);
                            if (ev.Data.Length >= 16)
                            {
                                var hr = new WireReader(ev.Data);
                                hr.ReadU32();
                                _sfx.ImpactAt(Frame.ToGodot(new Vec3(hr.ReadF32(), hr.ReadF32(), hr.ReadF32())));
                            }
                            _views.OnHit(ev.EntityId);
                            OnHitFeedback(ev);
                            break;
                        case EventId.MissionProgress:
                            _missionLog.OnProgress(WireReader.Utf8.GetString(ev.Data));
                            if (_journalView.Open) _journalView.Rebuild();
                            break;
                        case EventId.MissionComplete:
                            _missionLog.OnComplete(WireReader.Utf8.GetString(ev.Data));
                            // The event carries the reward, not the total: ask for the wallet now.
                            if (_missionLog.TakeWalletStale()) _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                            if (_journalView.Open) _journalView.Rebuild();
                            break;
                        case EventId.PriorityOffer:
                            _missionLog.OnPriorityOffer(WireReader.Utf8.GetString(ev.Data));
                            if (_journalView.Open) _journalView.Rebuild();
                            break;
                        case EventId.MissionShared:
                            _missionLog.OnShared(WireReader.Utf8.GetString(ev.Data));
                            if (_journalView.Open) _journalView.Rebuild();
                            break;
                        case EventId.PartyUpdate:
                            _partyState.OnUpdate(WireReader.Utf8.GetString(ev.Data));
                            if (_partyView.Open) _partyView.Rebuild();
                            break;
                        case EventId.PartyInvited:
                            _partyState.OnInvited(WireReader.Utf8.GetString(ev.Data));
                            if (_rigAutoParty)
                                _net.Send(Encode.Cmd(NextCmdSeq(), Op.PartyRespond, "{\"accept\":true}"));
                            if (_partyView.Open) _partyView.Rebuild();
                            break;
                        case EventId.SkillXP:
                            _skills.OnXP(WireReader.Utf8.GetString(ev.Data), (float)Clock.Now);
                            if (_skillsView.Open) _skillsView.Rebuild();
                            if (_benchView.Open) _benchView.Rebuild();
                            break;
                        case EventId.Attack:
                            // Our own swing was played when the button went down.
                            if (ev.EntityId != _net.EntityId)
                            {
                                _views.OnAttack(ev.EntityId);
                                if (_views.TryGet(ev.EntityId, out var swinger) && _views.Defs.Item(swinger.EquippedItem)?.Melee is MeleeDef m)
                                    _sfx.SwingAt(swinger.Model?.GlobalPosition ?? Vector3.Zero, m.Hands >= 2);
                            }
                            break;
                        case EventId.Explosion when ev.Data.Length >= 16:
                        {
                            // A thrown charge burst: pos, radius, item id.
                            var xr = new WireReader(ev.Data);
                            Vector3 at = Frame.ToGodot(new Vec3(xr.ReadF32(), xr.ReadF32(), xr.ReadF32()));
                            float radius = xr.ReadF32();
                            string what = WireReader.Utf8.GetString(ev.Data, 16, ev.Data.Length - 16);
                            _fx.OnExplosion(at, radius, what);
                            _sfx.ExplosionAt(at, radius);
                            break;
                        }
                        case EventId.GatherEnd:
                            OnGatherEnd(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.PickUpEnd:
                            OnPickUpEnd(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.Gear:
                            // Phase 30: carry, load, armor per zone, and the bag / worn map with fresh durability.
                            _character.OnGear(WireReader.Utf8.GetString(ev.Data));
                            if (_bagsView.Open) _bagsView.Rebuild();
                            if (_sheetView.Open) _sheetView.Rebuild();
                            if (_benchView.Open) _benchView.Rebuild();
                            break;
                        case EventId.CraftEnd:
                            OnCraftEnd(ChannelEnd.Parse(ev.Data));
                            break;
                        case EventId.Downed:
                            OnDownedEvent(ev); // Phase 31
                            break;
                        case EventId.ChannelEnd:
                            OnReviveChannelEnd(WireReader.Utf8.GetString(ev.Data)); // Phase 31
                            break;
                        case EventId.Worn:
                        {
                            // "slot=item" (PROTOCOL event_id 0x000F); armor on
                            // any body, our own included.
                            string data = WireReader.Utf8.GetString(ev.Data);
                            int eq = data.IndexOf('=');
                            if (eq > 0)
                            {
                                // Phase 29: "slot=item\0skin" when skinned; the display id renders it.
                                string slot = data.Substring(0, eq), item = SkinnedId(data.Substring(eq + 1));
                                _views.OnWorn(ev.EntityId, slot, item);
                                if (ev.EntityId == _net.EntityId)
                                {
                                    _viewModel.Wear(slot, string.IsNullOrEmpty(item) ? "" : EntityViews.WornAsset(_views.Defs, item));
                                    // Phase 21: our colours, for the sheet doll.
                                    if (slot == "skin") _character.Skin = item ?? "";
                                    else if (slot == "suit") _character.Suit = item ?? "";
                                }
                            }
                            break;
                        }
                        case EventId.Chat:
                        {
                            // name + "\0" + text (PROTOCOL event_id 0x0011);
                            // our own line comes back the same way.
                            string data = WireReader.Utf8.GetString(ev.Data);
                            int nul = data.IndexOf('\0');
                            if (nul >= 0) _chat.Push(data.Substring(0, nul), data.Substring(nul + 1), Clock.Now);
                            break;
                        }
                        case EventId.Equipped:
                        {
                            Phase32Equipped(ev.EntityId, WireReader.Utf8.GetString(ev.Data)); // Phase 32: the fitted tail, before the view re-holds
                            string item = SkinnedId(WireReader.Utf8.GetString(ev.Data)); // Phase 29: "item\0skin"
                            _views.OnEquipped(ev.EntityId, item);
                            // Our own weapon comes down the same channel, and
                            // is replayed at join, so a reconnect holding a
                            // rifle shows one (PROTOCOL event_id 0x0006).
                            if (ev.EntityId == _net.EntityId) _character.OnHeld(item);
                            break;
                        }
                    }
                    _hud.OnEvent(ev, _net.EntityId);
                    break;
                }
                case Msg.SeatResult:
                {
                    SeatResult sr = Decode.SeatResult(frame.Reader);
                    ushort crew = _views.TryGet(sr.EntityId, out var sv) && sv.Type == EntityType.Ship
                        ? (ushort)3 : (ushort)2;
                    if (sr.Result == SeatResult.Occupied && sr.Seat < crew)
                    {
                        // That seat is taken — walk down the bench.
                        _net.Send(Encode.Board(sr.EntityId, (ushort)(sr.Seat + 1)));
                    }
                    else if (!sr.Ok)
                    {
                        _interact.Notice = sr.Result switch
                        {
                            SeatResult.Occupied => "seat taken",
                            SeatResult.OutOfRange => "too far away",
                            _ => "can't do that",
                        };
                        _noticeUntil = Clock.Now + 2;
                    }
                    // A grant needs no handling here: occupancy is whatever
                    // our next snapshot row says (PROTOCOL "board/disembark").
                    break;
                }
                case Msg.CmdResult:
                {
                    CmdResult r = Decode.CmdResult(frame.Reader);
                    _hud.OnCmdResult(r);
                    if (r.Ok && (r.Opcode == Op.Inventory || r.Opcode == Op.ShopBuy || r.Opcode == Op.ShopSell || r.Opcode == Op.ShopBuyback || r.Opcode == Op.Craft
                        || r.Opcode == Op.Place || r.Opcode == Op.ChestPut || r.Opcode == Op.ChestTake || r.Opcode == Op.Deliver || r.Opcode == Op.Drop || r.Opcode == Op.Repair || r.Opcode == Op.MissionTurnin)) _character.OnWallet(r.Body);
                    if (r.Ok && r.Opcode == Op.MissionTurnin) _net.Send(Interaction.InventoryCmd(NextCmdSeq())); // the hand-in took items; the reply carries only credits
                    if (r.Opcode == Op.Repair)
                    {
                        // Phase 30: the bench's REPAIR tab.
                        _benchView.Status = r.Ok ? "repaired" : Reason(r.Body);
                        if (_benchView.Open) _benchView.Rebuild();
                    }
                    Phase32Result(r); // Boot.Phase32.cs: mod / ammo replies, the reload's reload_time
                    if (Phase33Result(r)) { } // Boot.Phase33.cs: the machine op, and a machine's buffer moves
                    else if (r.Opcode == Op.Place || r.Opcode == Op.ChestPut || r.Opcode == Op.ChestTake || r.Opcode == Op.PickUp) OnStructureResult(r);
                    if (r.Opcode == Op.Deliver) OnDeliverResult(r);
                    if (r.Opcode == Op.Gather) OnGatherResult(r);
                    if (r.Opcode == Op.Use) OnUseResult(r);
                    if (r.Opcode == Op.Craft) OnCraftResult(r);
                    if (r.Opcode == Op.Revive || r.Opcode == Op.Execute || r.Opcode == Op.GiveUp) OnReviveResult(r); // Phase 31
                    if (r.Opcode == Op.Chat && !r.Ok)
                    {
                        _interact.Notice = r.StatusCode switch
                        {
                            Status.RateLimited => "chat: too fast",
                            Status.Malformed => "chat: too long",
                            Status.Refused => "chat: nothing to send",
                            _ => "chat: not sent",
                        };
                        _noticeUntil = Clock.Now + 2;
                    }
                    if ((r.Opcode == Op.ShopSell || r.Opcode == Op.Drop) && !r.Ok) { _interact.Notice = Reason(r.Body); _noticeUntil = Clock.Now + 2; }
                    if (r.Ok && r.Opcode == Op.Equip) _character.OnEquipResult(r.Body);
                    if (r.Ok && (r.Opcode == Op.Equip || r.Opcode == Op.Inventory || r.Opcode == Op.ShopBuy))
                    {
                        if (_bagsView.Open) _bagsView.Rebuild();
                        if (_sheetView.Open) _sheetView.Rebuild();
                    }
                    if (r.Ok && r.Opcode == Op.Reload) _character.OnReload(r.Body);
                    byte[] followUp = _interact.OnCmdResult(r, NextCmdSeq);
                    if (followUp != null) _net.Send(followUp);
                    if (r.Opcode == Op.MissionList && r.Ok) _missionLog.OnListResult(r.Body);
                    // Playtest 2026-12-20: a refused hand-in or accept said nothing at all.
                    if ((r.Opcode == Op.MissionTurnin || r.Opcode == Op.MissionAccept) && !r.Ok) { _interact.Notice = Reason(r.Body); _noticeUntil = Clock.Now + 3; }
                    if (r.Opcode == Op.MissionAccept)
                    {
                        _missionLog.OnAcceptResult(r.Ok, r.Body);
                        if (_journalView.Open) _journalView.Rebuild();
                    }
                    if (r.Opcode == Op.Skills && r.Ok) _skills.OnSheet(r.Body);
                    if (_skillsView.Open) _skillsView.Rebuild();
                    if (_shopView.Open) _shopView.Rebuild();
                    if (_bagsView.Open) _bagsView.Rebuild();
                    if (_sheetView.Open) _sheetView.Rebuild();
                    if (_chestView.Open) _chestView.Rebuild();
                    if (_deliverView.Open) _deliverView.Rebuild();
                    if (_journalView.Open) _journalView.Rebuild();
                    if (_partyView.Open) _partyView.Rebuild();
                    break;
                }
            }
        }

        private void BuildWorld()
        {
            // The sky is scenery. If generating it fails, say so and carry on
            // with the flat environment rather than losing the planet.
            try
            {
                _environment = Sky.Install(this, _net.WorldSeed, _environment);
            }
            catch (Exception e)
            {
                GD.PushWarning($"sky unavailable, keeping the flat environment: {e.Message}");
            }
            _planet?.QueueFree();
            _planet = TerrainMesh.Build(_terrain, _material, this, _net.WorldSeed);
            _predictor.Seed(_terrain, _colliders);
            _rover.Seed(_terrain);
            _ship.Seed(_terrain);
            // Scatter is pure in (terrain, world_seed), so it can only run
            // once the terrain has landed -- which is here, and not earlier.
            _rocks.Build(_terrain, _net.WorldSeed);
            _worldBuilt = true;
            _rigArmed = Flag("-rigArmed");
            _rigHold = Arg("-rigHold");
            // -rigWorn slot=asset,...: dress the local body for a shot (asset
            // ids, not items). Applied by the frame loop once the body is on.
            _rigBody = Arg("-rigBody");
            if (Arg("-rigWorn") is string worn)
                foreach (string pair in worn.Split(',', StringSplitOptions.RemoveEmptyEntries))
                    if (pair.Split('=') is { Length: 2 } kv) _rigWorn.Add((kv[0].Trim(), kv[1].Trim()));
            // -rigSkin <id> / -rigSuit <id> (Phase 21): our colours without a
            // server frame, through the same path a `worn` frame takes.
            foreach (var (flag, slot) in new[] { ("-rigSkin", "skin"), ("-rigSuit", "suit") })
                if (Arg(flag) is string tint)
                {
                    _rigWorn.Add((slot, tint));
                    if (slot == "skin") _character.Skin = tint; else _character.Suit = tint;
                }
            _rigAim = Flag("-uiAim");
            _rigLowered = Flag("-uiLowered");
            // -uiFpOrbit <yaw>[,<pitch>[,<dist>[,1 = about `fore`]]]: look at the hands on the weapon from outside (ViewModel.Orbit).
            if (Arg("-uiFpOrbit") is string orbit)
            {
                string[] v = orbit.Split(',');
                float F(int i, float d) => v.Length > i && float.TryParse(v[i], NumberStyles.Float, CultureInfo.InvariantCulture, out float x) ? x : d;
                _viewModel.Orbit = new Vector3(F(0, 90f), F(1, 0f), F(2, 0.6f));
                _viewModel.OrbitFore = F(3, 0f) > 0.5f;
            }
            // The sheet up front, so the first drip and the K panel already
            // know the levels a reconnecting player arrives with.
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));

            // A packaged player has no HUD anyone is watching when it is run
            // headless in CI (C45 is "joins the deployed server from a cold
            // start"), so say so in the log. Once per world build.
            // No collider count here: `colliders` arrives AFTER `terrain`
            // (PROTOCOL's join order); they log themselves when they land.
            GD.Print($"world ready: entity={_net.EntityId} seed={_net.WorldSeed} " +
                     $"tickHz={_net.TickHz} spawn={_predictor.State.Pos.Length:F1} m from centre");
        }

        // ---- the interface ----------------------------------------------------


        /// <summary>The chat line's Enter: one cmd 0x0016, the text as a JSON string.</summary>
        private void SendChat(string text) =>
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.Chat, "{\"text\":" + Newtonsoft.Json.JsonConvert.ToString(text) + "}"));

        /// <summary>Per frame: lines past 10 s go, the rest fade and draw.</summary>
        private void ChatFrame()
        {
            _chat.Expire(Clock.Now);
            _chatView.Set(_chat, Clock.Now);
        }

        /// <summary>-uiPanel bags|sheet|map|journal|party|skills|account|debug: opened for a screenshot.</summary>
        private void OpenUiPanel(string name)
        {
            switch (name)
            {
                case "bags": case "backpack": OpenPanel(_bagsView, _sheetView); break;
                case "sheet": case "character": OpenPanel(_sheetView, _bagsView); break;
                case "map": _map.Toggle(); break;
                case "journal": _journalView.Show(true); break;
                case "party": _partyView.Show(true); break;
                case "skills": ToggleSkills(); break;
                case "debug": _hud.DebugOpen = true; break;
                case "menu": _gameMenu.Show(true); break;
                case "bench": _benchView.Bench = 0; _benchView.Station = "bench"; _benchView.Show(true); break;
                case "forge": _benchView.Bench = 0; _benchView.Station = "forge"; _benchView.Show(true); break;
                case "craft": _bagsView.ShowCraft(true); OpenPanel(_bagsView, _sheetView); _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}")); break;
                case "settings": _settingsView.Show(true); break;
                case "controls": _controlsView.Show(true); break;
                default: if (!OpenPhase30Panel(name) && !OpenPhase31Panel(name) && !OpenPhase32Panel(name)) OpenPhase33Panel(name); break; // Boot.Phase30.cs, Boot.Phase31.cs, Boot.Phase33.cs
            }
        }

        /// <summary>
        /// Feeds the HUD from the same sources everything else reads, plus
        /// compass markers by egocentric bearing (Bearing.To).
        /// </summary>
        private void UpdateHudView()
        {
            _hudView.SetVitals(_hud.Health, 100);
            _hudView.SetDeath(_hud.Dead ? _hud.RespawnIn : -1);
            _hudView.SetAmmo(_character.Magazine, _character.Reserve,
                _character.Magazine >= 0 && !string.IsNullOrEmpty(_character.Primary) && _character.Held == _character.Primary);
            _hudView.SetCredits(_character.Credits);
            _hudView.SetCarry(_character.Gear.Kg, _character.Gear.Cap, _character.Gear.Load);
            FirstStepsFrame(); // the 2026-12-20 playtest: the new player's pointer (Boot.Playtest.cs)
            // Phase 28: a gun's crosshair opens with the predicted cone (the
            // server's rule, GameCore ConeOfFire) and fades out as the sights
            // come up; a blade or empty hands keep the closed plus.
            WeaponDef cw = Swung == null && _viewModel.Armed && CanShoot ? _character.HeldWeapon : null; // Phase 32: folded
            if (cw != null)
            {
                if (_character.Primary != _coneWeapon) { _cone.Reset(); _coneWeapon = _character.Primary; }
                double coneDeg = _cone.Next(cw, Clock.Now, ConeStance(cw, _seat == 0 && _viewModel.Aiming));
                _hudView.SetCrosshair((float)ConeOfFire.GapPixels(coneDeg, _camera.Fov, _hudView.RootHeight),
                    1f - _viewModel.AdsWeight, (float)Clock.Dt);
            }
            else _hudView.SetCrosshair(0f, 1f, (float)Clock.Dt);
            _hotbarView.Refresh(Clock.Now);
            if (_channelEnd > 0)
            {
                double span = _channelEnd - _channelStart;
                float frac = span > 0 ? (float)((Clock.Now - _channelStart) / span) : 1f;
                _hudView.SetChannel(Mathf.Clamp(frac, 0f, 1f), _channelLabel);
            }
            else _hudView.SetChannel(-1f, "");

            var me = Viewer;
            var markers = new List<(string, double)>();
            foreach (var v in _views.All)
            {
                if (v.Root == null || !v.Root.Visible || (_seat != 0 && v.Id == _seatVehicle)) continue;
                string name = v.Type switch
                {
                    EntityType.Npc when v.Label == "npc.quartermaster" => "SHOP",
                    EntityType.Npc when v.Label == "npc.warlord" => "WARLORD",
                    EntityType.Vehicle => "ROVER",
                    EntityType.Ship => "SHIP",
                    // Playtest 2026-12-20: a dropped bag had no pointer back to it.
                    EntityType.Structure when v.Def == "bag.body" => v.Label == _views.LabelOf(_net.EntityId) ? "YOUR BAG" : "BAG",
                    _ => null,
                };
                if (name == null) continue;
                if (name == "YOUR BAG") name = BagMarker(Frame.ToGodot(me.Pos), v.Root.GlobalPosition); // live distance back to it
                markers.Add((name, Bearing.To(me.Pos, me.Facing, Frame.ToSim(v.Root.GlobalPosition))));
            }

            // POI markers, gated by mast visibility (C68): a site joins the
            // compass when its mast tip would clear the horizon —
            // visible ≈ 22.6 + √(300·h) m for eye height 1.7 on r=150
            // (GDD "Silhouette and the 23 m horizon"); 12.6 m masts → 84 m.
            const float mastDiscovery = 84f;
            Vector3 myPos = Frame.ToGodot(me.Pos);
            foreach (var (pos, scrap) in _structures.Masts)
            {
                float chord = (pos - myPos).Length();
                float surface = 2f * 150f * Mathf.Asin(Mathf.Clamp(chord / (2f * 150f), 0f, 1f));
                if (surface > mastDiscovery) continue;
                markers.Add((PoiName(pos, scrap).ToUpperInvariant(), Bearing.To(me.Pos, me.Facing, Frame.ToSim(pos))));
            }
            // Phase 13: scanner pings for scan_show seconds.
            _scanPings.RemoveAll(p => Clock.Now > p.until);
            foreach (var (name, pos, _) in _scanPings)
                markers.Add((name, Bearing.To(me.Pos, me.Facing, Frame.ToSim(pos))));
            _hudView.SetMarkers(markers, Bearing.Cardinals(me.Pos, me.Facing));

            // The shop view mirrors Interaction's state: stock arriving opens
            // it, CloseShop (or a despawned NPC) closes it.
            if (_interact.ShopOpen && !_shopView.Open) _shopView.Show(true);
            if (!_interact.ShopOpen && _shopView.Open) _shopView.Show(false);

            // The world prompt (E · talk) belongs to the world: with a panel
            // open it sat on top of the shop it had just opened.
            string prompt = !string.IsNullOrEmpty(_interact.Notice) ? _interact.Notice : _interact.Prompt;
            if (_wreckProgress.Length > 0) prompt += "   |   " + _wreckProgress;
            _promptView.Set(ModalOpen || _map.Open || _selfDowned ? "" : prompt);

            double now = Clock.Now;
            string payout = null;
            if (_missionLog.PriorityMission != null && now < _missionLog.PriorityUntil)
                _hudView.SetBanner($"PRIORITY: warlord sighted at {_missionLog.PriorityPoi?.ToUpperInvariant()} — open the journal (J)", true);
            else if ((payout = _missionLog.PayoutBanner((float)now)) != null)
                _hudView.SetBanner(payout, false);
            else if (now - _missionLog.LastSharedAt < 6)
                _hudView.SetBanner($"{_missionLog.LastSharedBy} shared \"{_missionLog.LastSharedName}\" — J for the journal", false);
            else if (_partyState.PendingFrom != 0 && now - _partyState.PendingAt < 10)
                _hudView.SetBanner($"{_partyState.PendingName} invites you to a party — P to answer", false);
            else if (!_worldBuilt || _net.State != LinkState.Joined)
                _hudView.SetBanner(LinkBanner(), true);
            else if (_updateReady != null)
                _hudView.SetBanner($"UPDATE {_updateReady.Version} READY — restart the game to play it", false);
            else
                _hudView.SetBanner(null, false);
            _hudView.SetVersion(_updateReady != null ? $"{BuildLabel} » v{_updateReady.Version}" : BuildLabel);

            UpdateFlightReadout();

            // Party frames, left edge: name + live health per member.
            _framesScratch.Clear();
            if (_partyState.InParty)
            {
                int playerMax = 100;
                if (_character.Defs.Entities != null &&
                    _character.Defs.Entities.TryGetValue("player", out var pd) && pd.MaxHealth > 0)
                    playerMax = pd.MaxHealth;
                foreach (var (mid, mname) in _partyState.Members)
                {
                    if (mid == _net.EntityId)
                        _framesScratch.Add((mname, _character.Health, playerMax, true, true));
                    else if (_views.TryGet(mid, out var mv))
                        _framesScratch.Add((mname, mv.Health, playerMax, true, false));
                    else
                        _framesScratch.Add((mname, 0, playerMax, false, false));
                }
            }
            _partyFrames.Update(_framesScratch);

            // The raw event log (cmd results as JSON) is a developer's view:
            // it rides with the F3 debug panel, not the player's screen.
            _hudView.SetLog(_hud.DebugOpen ? _hud.Lines : System.Array.Empty<string>());
            _hudView.SetDebug(_hud.DebugText(_net, _predictor, _character));
            _hudView.UpdateHealthBars(_camera, _views, !_map.Open);
            _hudView.UpdateSiteLabels(_camera, _views, !_map.Open);

            _map.Draw(_terrain, Frame.ToGodot(me.Pos), Frame.ToGodot(me.Facing), MapMarkers());
        }

        private readonly List<Sim.Collider> _moving = new List<Sim.Collider>();
        private Sim.Collider[] _propColliders = Array.Empty<Sim.Collider>();

        /// <summary>
        /// The static colliders plus everyone else as the server sees them
        /// (server.go tick, "moving obstacles"): on-foot players and live
        /// NPCs as body spheres, rovers and ships as hull boxes -- from the
        /// poses we draw, so contact predicts instead of snapping back.
        /// `except` leaves out the vehicle we drive (it is not its own wall).
        /// ponytail: remotes are drawn ~100 ms behind the server, so a body
        /// you walk into is where it was; the reconcile absorbs the gap.
        /// </summary>
        private Sim.Collider[] WithMovingBodies(uint except)
        {
            _moving.Clear();
            _moving.AddRange(_colliders);
            if (_rocks != null) _moving.AddRange(_rocks.Colliders);
            _moving.AddRange(_propColliders);
            foreach (EntityView v in _views.All)
            {
                if (v.Root == null || !v.Root.Visible || v.Id == _net.EntityId || v.Id == except) continue;
                Vec3 pos = Frame.ToSim(v.Root.GlobalPosition);
                if (v.Type == EntityType.Vehicle || v.Type == EntityType.Ship)
                {
                    Quaternion q = v.Root.GlobalBasis.GetRotationQuaternion();
                    var quat = new Quat(q.X, q.Y, q.Z, q.W);
                    _moving.Add(v.Type == EntityType.Vehicle ? Sim.Collide.RoverCollider(pos, quat) : Sim.Collide.ShipCollider(pos, quat));
                }
                else if (v.Type == EntityType.Structure)
                {
                    // Phase 23: a placed bench/forge/chest is its asset's prop box (props.go PropBoxes).
                    Quaternion q = v.Root.GlobalBasis.GetRotationQuaternion();
                    if (Sim.Collide.PropCollider(_views.Defs.ItemAsset(v.Def), pos, new Quat(q.X, q.Y, q.Z, q.W), 1, out var sc))
                        _moving.Add(sc);
                }
                else if ((v.Type == EntityType.Player || v.Type == EntityType.Npc) && !v.Dead && v.ParentId == 0)
                    _moving.Add(Sim.Collide.BodyCollider(pos, v.Type == EntityType.Npc ? _views.Defs.Npc(v.Label).Radius : Sim.Collide.BodyRadius));
            }
            return _moving.ToArray();
        }

        /// <summary>
        /// Where you are and where you face, for the compass and hit
        /// bearings: the CAMERA, not the on-foot predictor -- seated, the
        /// predictor is frozen at the boarding point and the compass froze
        /// with it (playtest 2026-10-02).
        /// </summary>
        private (Vec3 Pos, Vec3 Facing) Viewer =>
            (Frame.ToSim(_camera.GlobalPosition), Frame.ToSim(-_camera.GlobalBasis.Z));

        /// <summary>The seat readout: rover speed and role, or the ship's speed, altitude, regime, role.</summary>
        private void UpdateFlightReadout()
        {
            if (SeatKind == EntityType.Vehicle)
            {
                // The rover's line: speed from the predicted rover we steer.
                bool driver = _seat == 1 && _rover.Ready;
                _hudView.SetFlight(driver ? $"{_rover.State.Vel.Length * 3.6,5:F0} km/h   DRIVER" : "PASSENGER");
                return;
            }
            if (SeatKind != EntityType.Ship) { _hudView.SetFlight(null); return; }
            bool pilot = Piloting;
            Vec3 p;
            Vec3 v;
            bool space;
            if (pilot && _ship.Ready)
            {
                ShipSimState s = _ship.State;
                p = s.Pos; v = s.Vel; space = s.Space;
            }
            else if (_views.TryGet(_seatVehicle, out var vv) && vv.Root != null)
            {
                p = Frame.ToSim(vv.Root.GlobalPosition);
                v = Vec3.Zero;
                space = p.Length >= FlightRules.SpaceRadius;
            }
            else { _hudView.SetFlight(null); return; }

            double alt = p.Length - _terrain.SampleRadius(p.Normalized());
            _hudView.SetFlight(pilot
                ? $"{v.Length,6:F1} m/s   alt {alt,5:F0} m   {(space ? "SPACE" : "ATMO ")}   PILOT"
                : $"alt {alt,5:F0} m   {(space ? "SPACE" : "ATMO ")}   PASSENGER");
        }

        /// <summary>
        /// A mast's name from what stands under it: the client knows factions
        /// (kit style) but not zone ids, and both factions built two sites.
        /// The dispatcher marks the relay, the wrecks mark the outpost; the
        /// other colony site is the range and the other scrap site the camp.
        /// </summary>
        private string PoiName(Vector3 mast, bool scrap)
        {
            const float near = 60f;
            foreach (EntityView v in _views.All)
            {
                if (v.Root == null) continue;
                if (v.Root.GlobalPosition.DistanceTo(mast) > near) continue;
                if (!scrap && v.Type == EntityType.Npc && v.Label == "npc.dispatcher") return "Relay";
                if (scrap && v.Type == EntityType.Node && v.Label == "node.wreck") return "Outpost · raiders";
            }
            return scrap ? "Raider camp · DANGER" : "Range";
        }

        /// <summary>
        /// Everything on the map: the live entities, plus the spawn point. The
        /// map is heading-up with no compass rose, so one landmark that never
        /// moves is what turns "things near me" into "where am I".
        /// </summary>
        private IEnumerable<MapMarker> MapMarkers()
        {
            foreach (MapMarker m in _views.Markers()) yield return m;
            Vec3 dir = Step.SpawnDir.Normalized();
            yield return new MapMarker(Frame.ToGodot(dir * _terrain.SampleRadius(dir)), EntityType.Ship, "Spawn", "spawn");
            // The POIs by their masts, named: a map is for finding places.
            foreach (var (pos, scrap) in _structures.Masts)
                yield return new MapMarker(pos, EntityType.Target, PoiName(pos, scrap), "poi");
        }

        /// <summary>
        /// Feeds the combat feed from a hit event (wire layout: shooter u32 |
        /// pos f32[3] | damage u16 | health_after u16). Numbers for every hit;
        /// the marker only for YOURS; the incoming arc only when the victim is you.
        /// </summary>
        private void OnHitFeedback(EventMsg ev)
        {
            if (!HitEvent.TryParse(ev, out HitEvent hit)) return;
            uint shooter = hit.Shooter;
            int healthAfter = hit.HealthAfter;

            _combatFeed.Damage(Frame.ToGodot(hit.Point), hit.Damage, healthAfter == 0, hit.Stopped);
            if (shooter == _net.EntityId)
            {
                // Phase 28: a headshot has its own marker and its own sound;
                // Phase 30: armor's verdict, stopped or penetrated.
                _combatFeed.HitMarker(healthAfter == 0, hit.Headshot, hit.Armored, hit.Stopped);
                if (hit.Headshot) _sfx.Headshot();
            }
            if (ev.EntityId == _net.EntityId && _views.TryGet(shooter, out var sv) && sv.Root != null)
            {
                var me = Viewer;
                _combatFeed.Incoming(Bearing.To(me.Pos, me.Facing, Frame.ToSim(sv.Root.GlobalPosition)));
            }
        }

        /// <summary>The board NPC within interact reach, or 0.</summary>
        private uint NearestBoard()
        {
            Vector3 eye = _camera.GlobalPosition;
            foreach (var v in _views.All)
            {
                if (v.Root == null) continue;
                if (v.Label != "npc.dispatcher" && v.Label != "npc.quartermaster") continue;
                if ((v.Root.GlobalPosition - eye).Length() <= 3.5f) return v.Id;
            }
            return 0;
        }

        /// <summary>Players within 30 m, for the party panel's roster.</summary>
        private List<(uint id, string name)> NearbyPlayers()
        {
            var outp = new List<(uint, string)>();
            Vector3 eye = _camera.GlobalPosition;
            foreach (var v in _views.All)
            {
                if (v.Root == null || v.Type != EntityType.Player || v.Id == _net.EntityId) continue;
                if ((v.Root.GlobalPosition - eye).Length() <= 30f)
                    outp.Add((v.Id, string.IsNullOrEmpty(v.Label) ? $"player {v.Id}" : v.Label));
            }
            return outp;
        }

        /// <summary>K: the skills panel, refreshed from the server each time it opens.</summary>
        private void ToggleSkills()
        {
            bool open = !_skillsView.Open;
            _skillsView.Show(open);
            if (open)
            {
                _journalView.Show(false);
                _partyView.Show(false);
                _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
            }
        }

        /// <summary>
        /// Toggles a panel and, if it just opened, asks the server for fresh
        /// credits and inventory: panels show server truth rather than
        /// whatever was last seen.
        /// </summary>
        /// <summary>Escape's first job: every panel, the map and the shop.</summary>
        /// <summary>The rig or a self-test owns the window; a player's settings do not apply.</summary>
        private bool Rigged => Arg("-uiShot") != null || Arg("-quitAfter") != null || Flag("-selftest") || Flag("-dumpNodes") || Arg("-dumpSfx") != null;

        /// <summary>Window mode, canvas scale and look speed from the settings.</summary>
        private void ApplySettings()
        {
            _settings.Apply(GetTree().Root);
            _fps.Sensitivity = FpsController.BaseSensitivity * _settings.MouseSensitivity;
        }

        /// <summary>GDD "Interaction" `ui_close_dist`: how far from its NPC an open counter survives.</summary>
        private const float CounterCloseDist = 5.0f;

        /// <summary>Phase 30: a cargo hold opens from board_dist (8 m), so it closes a little past it.</summary>
        private const float HoldCloseDist = 9f;

        private bool OutOfCounterRange(uint npc, float dist = CounterCloseDist)
        {
            if (!_views.TryGet(npc, out var v) || v.Root == null) return true;
            return Frame.ToGodot(_predictor.State.Pos).DistanceTo(v.Root.GlobalPosition) > dist;
        }

        /// <summary>Phase 13: a hotbar slot fired — an item or a worn ability sends `use`.</summary>
        private void FireHotbar(int slot)
        {
            if (slot < 0) return;
            if (_selfDowned) { _interact.Notice = "you are down"; _noticeUntil = Clock.Now + 1.5; return; } // Phase 31: the server refuses `use` while downed
            var r = _hotbar.Refs[slot];
            switch (r.Kind)
            {
                case "item":
                case "ability":
                    if (_hotbarView.Cooling(r.Id, Clock.Now)) return; // the server would refuse; save the round trip
                    if (r.Kind == "item" && _character.Count(r.Id) <= 0) { _interact.Notice = "none left"; _noticeUntil = Clock.Now + 1.5; return; }
                    if (r.Kind == "ability" && _character.SlotHolding(r.Id) == "") { _interact.Notice = "not worn"; _noticeUntil = Clock.Now + 1.5; return; }
                    _net.Send(Character.UseCmd(NextCmdSeq(), r.Id));
                    break;
            }
        }

        /// <summary>Phase 13: the `use` reply — cooldown to the bar, pings to the compass, the bag refreshed.</summary>
        private void OnUseResult(CmdResult r)
        {
            if (!r.Ok) { _interact.Notice = Reason(r.Body); _noticeUntil = Clock.Now + 2; return; }
            try
            {
                var o = Newtonsoft.Json.Linq.JObject.Parse(r.Body);
                string item = (string)o["item"] ?? "";
                _hotbarView.SetCooldown(item, (double?)o["cooldown"] ?? 0, Clock.Now);
                var effect = o["effect"] as Newtonsoft.Json.Linq.JObject;
                if (effect?["health"] != null) { _interact.Notice = $"+{_character.Defs.ItemName(item)}"; _noticeUntil = Clock.Now + 1.5; }
                if (effect?["pings"] is Newtonsoft.Json.Linq.JArray pings)
                {
                    int nodes = 0, drops = 0;
                    foreach (var ping in pings)
                    {
                        string def = (string)ping["def"] ?? "";
                        var pos = ping["pos"];
                        if (pos == null) continue;
                        Vector3 p = Frame.ToGodot(new Vec3((double)pos[0], (double)pos[1], (double)pos[2]));
                        string name = def.StartsWith("node.ore.iron") ? "IRON" : def.StartsWith("node.ore.copper") ? "COPPER" : def.StartsWith("node.wreck") ? "WRECK" : "DROP";
                        if (name == "DROP") drops++; else nodes++;
                        _scanPings.Add((name, p, Clock.Now + 20));
                    }
                    _interact.Notice = $"scan: {nodes} node{(nodes == 1 ? "" : "s")}, {drops} drop{(drops == 1 ? "" : "s")}";
                    _noticeUntil = Clock.Now + 3;
                }
                if (_character.Defs.Item(item)?.Consumable != null) _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            }
            catch (Newtonsoft.Json.JsonException) { }
        }

        /// <summary>Phase 12: the gather reply — a duration starts the bar, a refusal explains itself.</summary>
        private void OnGatherResult(CmdResult r)
        {
            if (!r.Ok) { _interact.Notice = UI.SalvageFeedback.Recovery(UI.Refusals.CodeOf(r.Body), Reason(r.Body)); _noticeUntil = Clock.Now + 2; return; }
            double dur = 0;
            bool hand = false;
            try
            {
                var o = Newtonsoft.Json.Linq.JObject.Parse(r.Body);
                dur = (double?)o["duration"] ?? 0;
                hand = (bool?)o["hand"] ?? false;
            }
            catch (Newtonsoft.Json.JsonException) { }
            if (dur <= 0) return;
            _channelStart = Clock.Now;
            _channelEnd = Clock.Now + dur;
            var nd = _views.TryGet(_interact.Target, out var tv) ? _character.Defs.Node(tv.Label) : null;
            if (hand) _viewModel.StartGather((float)dur, false);
            else if (_character.Defs.ItemAsset(_character.Worn("tool")) == "tool.drill")
                _viewModel.StartGather((float)dur, true);
            _channelLabel = nd?.Skill == "salvaging" ? "cutting" : "drilling";
        }

        // Phase 23: hold F on my own structure to pick it up. _holdTarget is
        // the structure F went down on (its use waits for the release);
        // _pickUp is the structure whose pick_up went out, until its end.
        private uint _holdTarget, _pickUp;
        private double _holdStart;
        private bool _pickUpChannel;
        /// <summary>Phase 24: the pick-up that went out is a demolish (remembered: the site is gone by its end).</summary>
        private bool _pickUpDemolish;
        /// <summary>The last place reply's structure id (the rig faces it).</summary>
        private uint _lastPlaced;
        /// <summary>Rig: F reads as held (-uiPickUp).</summary>
        private bool _rigHoldF;

        private void UpdateStructureHold(bool held)
        {
            if (_holdTarget != 0)
            {
                if (_seat != 0 || !_views.TryGet(_holdTarget, out var hv)) { _holdTarget = 0; return; }
                bool vehicle = hv.Type == EntityType.Vehicle || hv.Type == EntityType.Ship;
                if (vehicle && held && Clock.Now - _holdStart >= StructureRules.HoldSeconds)
                {
                    // Phase 30: hold F on a vehicle opens its cargo hold (the
                    // chest panel; the server says not_yours for anyone else's).
                    _holdTarget = 0;
                    _chestView.OpenOn(hv.Id, CargoOf(hv));
                    _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                }
                else if (vehicle && !held)
                {
                    // A tap: ask for the control seat; on "occupied" the
                    // seat_result handler walks down the passenger seats.
                    _holdTarget = 0;
                    _net.Send(Encode.Board(hv.Id, 1));
                }
                else if (vehicle) { }
                else if (held && Clock.Now - _holdStart >= StructureRules.HoldSeconds)
                {
                    // A pick-up: no panel stays open over a thing that is leaving.
                    _holdTarget = 0;
                    if (_benchView.Open) _benchView.Show(false);
                    if (_chestView.Open) _chestView.Show(false);
                    if (_deliverView.Open) _deliverView.Show(false);
                    _pickUp = hv.Id;
                    _pickUpDemolish = Demolishing(hv.Id);
                    _pickUpChannel = false;
                    _net.Send(StructureRules.PickUpCmd(NextCmdSeq(), hv.Id));
                }
                else if (!held)
                {
                    // A tap: the ordinary use.
                    _holdTarget = 0;
                    OpenStructure(hv);
                }
                return;
            }
            if (_pickUp != 0 && !held)
            {
                // Let go before the end: cancel the channel (gather_cancel ends any channel).
                _net.Send(Encode.Cmd(NextCmdSeq(), Op.GatherCancel, "{}"));
                _pickUp = 0;
                _pickUpChannel = false;
                _channelStart = _channelEnd = -1;
            }
        }

        /// <summary>Phase 30: a vehicle's hold in kg, from the vehicle item whose asset it is drawn with.</summary>
        private double CargoOf(EntityView v)
        {
            string asset = v.Type == EntityType.Ship ? "ship.v1" : "vehicle.rover.v1";
            if (_character.Defs.Entities != null && _character.Defs.Entities.TryGetValue(v.Type == EntityType.Ship ? "ship" : "vehicle", out var ed) && !string.IsNullOrEmpty(ed.Asset)) asset = ed.Asset;
            foreach (var kv in _character.Defs.Items ?? new System.Collections.Generic.Dictionary<string, ItemDef>())
                if (kv.Value.Kind == "vehicle" && kv.Value.Asset == asset && kv.Value.Cargo > 0) return kv.Value.Cargo;
            return 0;
        }

        /// <summary>F on a structure: a station opens the craft panel on it, a chest the chest panel, a site the deliver panel.</summary>
        private void OpenStructure(EntityView v)
        {
            if (DeliverRules.IsSite(v.Def))
            {
                _deliverView.OpenOn(v.Id, v.Def, v.SitePct);
                _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                return;
            }
            if (OpenBag(v)) return; // Phase 31: a dropped bag, take only
            if (OpenMachine(v)) return; // Phase 33: a production machine
            string station = UI.CraftRules.StationOfStructure(_character.Defs, v.Def);
            if (station != "") { OpenStation(v.Id, station); return; }
            _chestView.OpenOn(v.Id);
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
        }

        /// <summary>Phase 23: place / chest_put / chest_take / pick_up replies.</summary>
        private void OnStructureResult(CmdResult r)
        {
            if (!r.Ok)
            {
                string why = Reason(r.Body);
                if (r.Opcode == Op.PickUp) { _pickUp = 0; _pickUpChannel = false; }
                // The panel's own peek (qty 0) is not worth a line.
                if ((r.Opcode == Op.ChestPut || r.Opcode == Op.ChestTake) && _chestView.Open)
                {
                    _chestView.OnChest(StructureRules.ParseChest(r.Body));
                    // A public vehicle has no hold: the server answers not-found, which carries no reason.
                    if (ReasonCode(r.Body) == "" && _views.TryGet(_chestView.Chest, out EntityView cv) && (cv.Type == EntityType.Vehicle || cv.Type == EntityType.Ship))
                        why = "this vehicle has no cargo hold";
                    if (!r.Body.Contains("bad_qty")) { _chestView.Status = why; _chestView.Rebuild(); }
                    return;
                }
                // Phase 24: a site's too_many is the one-dock rule, not the five-structure cap.
                if (r.Opcode == Op.Place && DeliverRules.IsSite(StructureRules.LastPlaceItem))
                {
                    string site = DeliverRules.Explain(ReasonCode(r.Body), true);
                    if (site != "") why = site;
                }
                _interact.Notice = why;
                _noticeUntil = Clock.Now + 2;
                return;
            }
            switch (r.Opcode)
            {
                case Op.Place:
                    try { _lastPlaced = (uint?)Newtonsoft.Json.Linq.JObject.Parse(r.Body)["structure"] ?? 0; }
                    catch (Newtonsoft.Json.JsonException) { }
                    _interact.Notice = "placed";
                    _noticeUntil = Clock.Now + 2;
                    if (_bagsView.Open) _bagsView.Rebuild();
                    break;
                case Op.ChestPut:
                case Op.ChestTake:
                    _chestView.Status = "";
                    _chestView.OnChest(StructureRules.ParseChest(r.Body));
                    if (_chestView.Open) _chestView.Rebuild();
                    break;
                case Op.PickUp:
                    if (_pickUp == 0) break; // released before the reply; the cancel is on its way
                    double secs = StructureRules.PickUpSeconds(r.Body);
                    _pickUpChannel = true;
                    _channelStart = Clock.Now;
                    _channelEnd = Clock.Now + secs;
                    _channelLabel = _pickUpDemolish ? DeliverRules.DemolishBar : "picking up";
                    break;
            }
        }

        /// <summary>Phase 24: is this structure one a pick-up demolishes (a site or the dock)?</summary>
        private bool Demolishing(uint structure) =>
            _views.TryGet(structure, out var v) && _character.Defs.Item(v.Def)?.Demolish == true;

        /// <summary>
        /// Phase 24: a deliver reply. The panel's own peek and every
        /// right-click land here; the bill redraws, a refusal says why.
        /// </summary>
        private void OnDeliverResult(CmdResult r)
        {
            if (!r.Ok)
            {
                string code = ReasonCode(r.Body);
                string why = DeliverRules.Explain(code, true);
                if (why == "") why = Reason(r.Body);
                if (_deliverView.Open) { _deliverView.Status = why; _deliverView.Rebuild(); }
                else { _interact.Notice = why; _noticeUntil = Clock.Now + 2; }
                return;
            }
            _deliverView.Status = "";
            _deliverView.OnResult(DeliverRules.ParseResult(r.Body));
            if (_bagsView.Open) _bagsView.Rebuild();
        }

        /// <summary>Phase 23: pick_up_end — the item is back in the bag, or why not.</summary>
        private void OnPickUpEnd(string json)
        {
            var (_, ok, reason) = StructureRules.ParsePickUpEnd(json);
            bool demolished = _pickUpDemolish;
            if (_pickUpChannel || _pickUp != 0) _channelStart = _channelEnd = -1;
            _pickUp = 0;
            _pickUpChannel = false;
            if (ok)
            {
                _character.OnWallet(json); // carries `inventory`
                _interact.Notice = demolished ? "demolished" : "picked up";
                if (_bagsView.Open) _bagsView.Rebuild();
            }
            else _interact.Notice = reason is "moved" or "hit" or "died" or "cancel" or "disconnect"
                ? EndWords(reason) : Reason(Newtonsoft.Json.JsonConvert.SerializeObject(new { reason }));
            _noticeUntil = Clock.Now + 2;
        }

        /// <summary>Phase 22: opens the station panel on a bench or forge NPC and refreshes what it counts against.</summary>
        private void OpenStation(uint npc, string station)
        {
            _benchView.Bench = npc;
            _benchView.Station = station;
            _benchView.Status = "";
            _benchView.Show(true);
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
        }

        // Phase 22: the craft channel. The server runs `qty` units back to
        // back; the reply's duration is ONE unit's (already skill-scaled),
        // and each finished unit is a craft_end "done".
        private string _craftRecipe = "", _craftItem = "";
        private int _craftQty, _craftDone;
        private double _craftUnit;

        /// <summary>Phase 22: the craft reply — a duration starts the bar on unit 1, a refusal explains itself.</summary>
        private void OnCraftResult(CmdResult r)
        {
            if (!r.Ok)
            {
                string why = Reason(r.Body);
                _benchView.Status = why;
                _interact.Notice = why;
                _noticeUntil = Clock.Now + 2;
                if (_benchView.Open) _benchView.Rebuild();
                if (_bagsView.Open) _bagsView.Rebuild();
                return;
            }
            string recipe = "";
            int qty = 1;
            double dur = 0;
            try
            {
                var o = Newtonsoft.Json.Linq.JObject.Parse(r.Body ?? "{}");
                recipe = (string)o["recipe"] ?? "";
                qty = (int?)o["qty"] ?? 1;
                dur = (double?)o["duration"] ?? 0;
            }
            catch (Exception e) when (e is Newtonsoft.Json.JsonException || e is FormatException || e is InvalidCastException || e is ArgumentException) { }
            // The first unit's inputs left the bag as it started.
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            if (dur <= 0) { _benchView.Status = "crafted"; if (_benchView.Open) _benchView.Rebuild(); return; } // an instant (Phase 12) server
            RecipeDef rd = _character.Defs.Recipes?.Find(x => x.Id == recipe);
            _craftRecipe = recipe;
            _craftItem = _character.Defs.ItemName(rd?.Output != null ? SpaceAdventure.Net.Defs.DisplayId(rd.Output.Item, rd.Output.Skin) : recipe);
            _craftQty = Math.Max(1, qty);
            _craftDone = 0;
            _craftUnit = dur;
            StartCraftUnit();
            _benchView.Status = "working…";
            if (_benchView.Open) _benchView.Rebuild();
        }

        private void StartCraftUnit()
        {
            _channelStart = Clock.Now;
            _channelEnd = Clock.Now + _craftUnit;
            _channelLabel = UI.CraftRules.BarText(_craftItem, _craftDone + 1, _craftQty);
        }

        /// <summary>Phase 22: craft_end — a "done" advances n/m (or ends the run), anything else ends it with the reason.</summary>
        private void OnCraftEnd(ChannelEnd e)
        {
            if (e.Reason == "done")
            {
                _craftDone++;
                _interact.Notice = e.Qty > 0 ? $"+{e.Qty} {_character.Defs.ItemName(e.Item)}" : "nothing came out";
                if (_craftRecipe != "" && _craftDone < _craftQty) StartCraftUnit();
                else EndCraft();
                _benchView.Status = _craftRecipe == "" ? "crafted" : _benchView.Status;
            }
            else
            {
                EndCraft();
                _interact.Notice = EndWords(e.Reason);
                _benchView.Status = _interact.Notice;
            }
            _noticeUntil = Clock.Now + 2;
            // Each unit's output landed (or its inputs came back): recount.
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            if (_benchView.Open) _benchView.Rebuild();
        }

        private void EndCraft()
        {
            _craftRecipe = "";
            _craftQty = _craftDone = 0;
            _channelStart = _channelEnd = -1;
        }

        /// <summary>A channel's non-"done" end reason in the HUD's words (gather and craft).</summary>
        private static string EndWords(string reason) => reason switch
        {
            "moved" => "you moved",
            "hit" => "interrupted",
            "died" => "",
            "depleted" => "depleted",
            "cancel" => "cancelled",
            "missing_materials" => "out of materials",
            "no_space" => "no room in the bag",
            "pinned" => UI.Refusals.Text("pinned"),
            "disconnect" => "",
            _ => (reason ?? "").Replace('_', ' '),
        };

        /// <summary>Phase 12: gather_end — clear the bar, say why, refresh the bag on a yield.</summary>
        private void OnGatherEnd(string json)
        {
            _viewModel.StopGather();
            _channelStart = _channelEnd = -1;
            string reason = "", item = "";
            int qty = 0;
            try
            {
                var o = Newtonsoft.Json.Linq.JObject.Parse(json);
                reason = (string)o["reason"] ?? "";
                item = (string)o["item"] ?? "";
                qty = (int?)o["qty"] ?? 0;
            }
            catch (Newtonsoft.Json.JsonException) { }
            if (reason == "done")
            {
                _interact.Notice = qty > 0 ? $"+{qty} {_character.Defs.ItemName(item)}" : "nothing came out";
                _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            }
            else _interact.Notice = UI.SalvageFeedback.Recovery(reason, EndWords(reason));
            _noticeUntil = Clock.Now + 2;
        }

        /// <summary>Phase 29: an `equipped`/`worn` item field, "item" or "item\0skin", as the display id (Defs.DisplayId).</summary>
        internal static string SkinnedId(string data)
        {
            data = WeaponFold.SplitFitted(data, out _); // Phase 32: the \x01 fitted tail is not part of the id
            int nul = data.IndexOf('\0');
            return nul < 0 ? data : SpaceAdventure.Net.Defs.DisplayId(data.Substring(0, nul), data.Substring(nul + 1));
        }

        /// <summary>A refusal body's bare {"reason"} code ("" when none).</summary>
        private static string ReasonCode(string body)
        {
            try { return (string)Newtonsoft.Json.Linq.JObject.Parse(string.IsNullOrEmpty(body) ? "{}" : body)["reason"] ?? ""; }
            catch (Newtonsoft.Json.JsonException) { return ""; }
        }

        /// <summary>A refusal's {"reason"} as the words the HUD shows.</summary>
        /// <summary>A refusal body in the player's words (UI/Refusals: one table for every panel).</summary>
        private static string Reason(string body) => UI.Refusals.Text(UI.Refusals.CodeOf(body));

        private void CloseAllPanels()
        {
            foreach (ModalView m in new ModalView[] { _sheetView, _bagsView, _shopView, _journalView, _partyView, _skillsView, _gameMenu, _benchView, _settingsView, _chestView, _deliverView, _controlsView })
                if (m != null && m.Open) m.Show(false);
            Phase33Close();
            Phase32Close();
            if (_map.Open) _map.Toggle();
            if (_interact.ShopOpen) _interact.CloseShop();
        }

        private void OpenPanel(ModalView view, ModalView other)
        {
            // Panels stack: the backpack and the character panel are meant
            // to be open together (drag between them), and every panel
            // drags to wherever the player keeps it. Nothing closes
            // anything else; each key toggles its own.
            bool open = !view.Open;
            view.Show(open);
            if (open) _net.Send(Character.RefreshCmd(NextCmdSeq()));
        }

        /// <summary>
        /// Tears down the connection and rejoins with a new token. The world
        /// stands; everything derived from OUR identity resets.
        /// </summary>
        private void Reconnect(string token)
        {
            LeaveWorld();
            _net.Connect(ResolveServerUrl(), System.Environment.MachineName ?? "player", token);
        }

        /// <summary>
        /// The teardown half of Reconnect: the socket gone, a fresh client
        /// waiting, everything derived from OUR identity reset. The world's
        /// views stand -- the next session's spawns reuse them.
        /// </summary>
        private void LeaveWorld()
        {
            _net.Dispose();
            _predictor.Reset();
            _rover.Reset();
            _ship.Reset();
            _timeline.Clear();
            _seat = 0;
            _seatVehicle = 0;
            _net = new NetClient();
        }

        /// <summary>
        /// The menu's CHARACTERS (playtest ask 2026-10-08): leave the world and
        /// open the select on the same session; its PLAY connects the chosen
        /// row on the fresh client, exactly as the first PLAY did.
        /// </summary>
        private void LeaveToSelect()
        {
            if (_selectUp) return;
            GD.Print("select: leaving the world for the select");
            LeaveWorld();
            _gotSnapshot = false;
            _selectBorn = false;
            OpenSelect(fake: false);
        }

        /// <summary>A select exists to go back to: a signed-in session, not a rig token (or the rig asks for the button).</summary>
        private bool CanLeaveToSelect() => Flag("-uiMenuChars") || (Identity("session") != "" && Arg("-token") == null);

        // ---- launcher rig (-uiShot … -uiLauncher <state>) ----------------------

        /// <summary>Puts the model in a named state with fake text: no update check, no network.</summary>
        private void FakeLauncher(string state)
        {
            switch (state)
            {
                case "updating": _launch.Found("1.0.42"); _launch.Progress(37); break;
                case "restarting": _launch.Found("1.0.42"); _launch.Downloaded(); break;
                case "uptodate": _launch.Current("1.0.42"); break;
                case "devbuild": _launch.NotInstalled(); break;
                case "offline": _launch.Failed("fake"); break;
                case "checking": break;
                default: GD.PushError($"-uiLauncher: unknown state {state}"); break;
            }
            _launcherView.SetServer(Launcher.ServerLine(3));
            GD.Print($"launcher: faked {_launch.Now}");
        }

        /// <summary>-uiLogin &lt;state&gt;: the account column in a named state, a fake email, no network.</summary>
        private void FakeLogin(string state)
        {
            const string email = "pilot@example.com";
            _login.SignOut(); // the model only: a remembered sign-in on this machine does not leak into the shot
            switch (state)
            {
                case "signedout": break;
                case "busy": _login.Submit(false); break;
                case "signedin": _login.Remembered(email); break;
                case "failed": _login.Submit(false); _login.Fail(401); break;
                default: GD.PushError($"-uiLogin: unknown state {state}"); break;
            }
            GD.Print($"launcher: login faked {_login.Now}");
        }

        private async System.Threading.Tasks.Task SaveLauncherShot(string path)
        {
            double wait = double.Parse(Arg("-uiShotAfter") ?? "2", CultureInfo.InvariantCulture);
            await ToSignal(GetTree().CreateTimer(wait), SceneTreeTimer.SignalName.Timeout);
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            Image img = GetViewport().GetTexture().GetImage();
            Error err = img.SavePng(path);
            GD.Print($"uiShot: {path} {img.GetWidth()}x{img.GetHeight()} {err}");
        }

        // ---- self-test --------------------------------------------------------

        /// <summary>
        /// `-selftest`: the engine-bound checks that need no server and no
        /// display — the sign rules in Fps and the winding measure. Console
        /// runner, exits non-zero, same shape as SimDump --selftest.
        /// </summary>
        /// <summary>
        /// Phase 21 (GDD "Skin and suit colours"): the palettes parse, Tint
        /// finds every surface the manifest names and nothing else, the
        /// worn path tints without hanging a piece, an unknown id is a
        /// no-op, and the form's SKIN/SUIT rows cycle and dirty an edit.
        /// </summary>
        private static void PaletteChecks(Action<string, bool> Check)
        {
            var reg = new AssetRegistry(new StandardMaterial3D { VertexColorUseAsAlbedo = true });
            Check("palette: 8 skin tones and 8 suit colours parse", Palette.Skin.Count == 8 && Palette.Suit.Count == 8);
            Check("palette: skin.01 is first, factor white (the bake)", Palette.Skin.Count > 0 && Palette.Skin[0].Id == "skin.01" && Palette.Skin[0].Albedo == Colors.White);
            Check("palette: suit.slate is first, #333B45", Palette.Suit.Count > 0 && Palette.Suit[0].Id == "suit.slate" && Palette.Suit[0].Albedo == Color.FromHtml("#333B45"));
            Check("palette: skin.06 tone #8A5433, factor #916342", Palette.Find("skin", "skin.06") is Swatch s6
                && s6.Tone == Color.FromHtml("#8A5433") && s6.Albedo == Color.FromHtml("#916342"));

            // What a suit surface shows on average: its factor times its texture's mean (linear).
            static bool Shows(Color albedo, Texture2D tex, Color want)
            {
                Color shown = AssetRegistry.MeanLinear(tex) is Color mu
                    ? new Color(albedo.SrgbToLinear().R * mu.R, albedo.SrgbToLinear().G * mu.G, albedo.SrgbToLinear().B * mu.B).LinearToSrgb()
                    : albedo;
                return Mathf.Abs(shown.R - want.R) < 0.01f && Mathf.Abs(shown.G - want.G) < 0.01f && Mathf.Abs(shown.B - want.B) < 0.01f;
            }
            var stage = new Node3D();
            Node3D Load(string id) { Node3D m = null; reg.Attach(id, stage, x => m = x); return m; }
            // What the manifest says one model carries, by surface name.
            int Expected(string id, string surface)
            {
                int n = 0;
                foreach (MeshInstance3D mi in (Load(id) is Node3D lm ? AssetRegistry.Descendants<MeshInstance3D>(lm) : System.Array.Empty<MeshInstance3D>()))
                {
                    string[] names = reg.Surfaces(id, mi.Name);
                    if (names != null) foreach (string nm in names) if (AssetRegistry.SurfaceIs(nm, surface)) n++;
                }
                return n;
            }
            // Every (mesh, surface index) of `model` named `surface`, with the material it draws with.
            List<(MeshInstance3D mi, int i, Material m)> Named(Node3D model, string surface)
            {
                var list = new List<(MeshInstance3D, int, Material)>();
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(model))
                {
                    string[] names = reg.Surfaces((string)model.GetMeta("asset"), mi.Name);
                    if (names == null || mi.Mesh == null) continue;
                    for (int i = 0; i < mi.Mesh.GetSurfaceCount() && i < names.Length; i++)
                        if (AssetRegistry.SurfaceIs(names[i], surface)) list.Add((mi, i, mi.GetActiveMaterial(i)));
                }
                return list;
            }

            Node3D a = Load("char.player"), other = Load("char.player");
            if (a == null || other == null) { Check("palette: char.player loads", false); stage.Free(); return; }
            int wantSkin = Expected("char.player", "skin"), wantSuit = Expected("char.player", "suit");
            var eyesBefore = Named(a, "eye");
            var skinBefore = Named(a, "skin");
            var otherSkin = Named(other, "skin");
            int skinN = reg.TintSlot(a, "skin", "skin.06");
            int suitN = reg.TintSlot(a, "suit", "suit.rust");
            Check($"tint: skin.06 touches every `skin` surface the manifest lists ({skinN}/{wantSkin})", wantSkin > 0 && skinN >= wantSkin);
            Check($"tint: suit.rust touches every `suit` surface the manifest lists ({suitN}/{wantSuit})", wantSuit > 0 && suitN >= wantSuit);
            Color f6 = Palette.Find("skin", "skin.06").Albedo, rust = Color.FromHtml("#8C4A2F");
            bool skinOk = true;
            for (int k = 0; k < skinBefore.Count; k++)
            {
                var (mi, i, was) = skinBefore[k];
                skinOk &= mi.GetActiveMaterial(i) is BaseMaterial3D now && was is BaseMaterial3D w && now != w
                    && Mathf.IsEqualApprox(now.AlbedoColor.R, w.AlbedoColor.R * f6.R) && Mathf.IsEqualApprox(now.AlbedoColor.B, w.AlbedoColor.B * f6.B);
            }
            Check("tint: a skin surface's albedo is the bake's times the factor, on a copy", skinBefore.Count > 0 && skinOk);
            GD.Print($"tint: suit texture mean readable here: {Named(a, "suit").Exists(x => x.m is BaseMaterial3D bm && AssetRegistry.MeanLinear(bm.AlbedoTexture) != null)}");
            Check("tint: every suit surface shows the suit colour on average", Named(a, "suit").TrueForAll(x => x.m is BaseMaterial3D bm && Shows(bm.AlbedoColor, bm.AlbedoTexture, rust)));
            Check("tint: the eyes are untouched", eyesBefore.Count > 0 && eyesBefore.TrueForAll(x => x.mi.GetActiveMaterial(x.i) == x.m));
            Check("tint: another body's materials are untouched (no leak)", otherSkin.TrueForAll(x => x.mi.GetActiveMaterial(x.i) == x.m
                && (x.m as BaseMaterial3D)?.AlbedoColor == (skinBefore[0].m as BaseMaterial3D)?.AlbedoColor));
            var suitTinted = Named(a, "suit");
            reg.TintSlot(a, "suit", "suit.slate");
            Check("tint: suit.slate (the default) is the suit as built", Named(a, "suit").TrueForAll(x => x.m is BaseMaterial3D bm && bm.AlbedoColor == Colors.White)
                && Named(a, "suit").TrueForAll(x => !suitTinted.Exists(t => t.m == x.m)));
            reg.TintSlot(a, "suit", "suit.rust");
            var tintedSkin = Named(a, "skin");
            Check("tint: an unknown id is a no-op", reg.TintSlot(a, "skin", "skin.99") == 0
                && tintedSkin.TrueForAll(x => x.mi.GetActiveMaterial(x.i) == x.m));
            reg.TintSlot(a, "skin", "skin.08");
            reg.TintSlot(a, "skin", "skin.06");
            Check("tint: re-tinting never compounds (skin.08 then skin.06 = skin.06)", Named(a, "skin").TrueForAll(x => tintedSkin.Exists(t => t.mi == x.mi && t.i == x.i && t.m == x.m)));
            reg.TintSlot(a, "skin", "");
            Check("tint: \"\" puts the bake back", Named(a, "skin").TrueForAll(x => skinBefore.Exists(t => t.mi == x.mi && t.i == x.i && t.m == x.m)));

            // The worn path: a `skin`/`suit` frame tints, hangs nothing; Cover's remembered base follows the tint.
            Node3D b = Load("char.player");
            var worn = new Dictionary<string, string> { ["feet"] = "armor.boots.scout", ["suit"] = "suit.teal" };
            var drawn = new Dictionary<string, string>();
            var nodes = new Dictionary<string, Node3D>();
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            Color teal = Color.FromHtml("#2F6E8C");
            Check("worn: a suit frame tints the body and hangs no piece", !nodes.ContainsKey("suit") && drawn["suit"] == "suit.teal"
                && Named(b, "suit").TrueForAll(x => x.m is BaseMaterial3D bm && Shows(bm.AlbedoColor, bm.AlbedoTexture, teal)));
            worn["feet"] = "";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            Check("worn: boots off, the suit keeps its colour (Cover restores the tinted base)",
                Named(b, "suit").TrueForAll(x => x.m is BaseMaterial3D bm && Shows(bm.AlbedoColor, bm.AlbedoTexture, teal)) && Named(b, "boot").TrueForAll(x => x.m is BaseMaterial3D));
            worn["feet"] = "armor.boots.scout";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            worn["suit"] = "suit.olive";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            Color olive = Color.FromHtml("#5A6B3A");
            Check("worn: a suit change under boots tints, the covered boot surface stays hidden",
                Named(b, "suit").TrueForAll(x => x.m is BaseMaterial3D bm && Shows(bm.AlbedoColor, bm.AlbedoTexture, olive)) && Named(b, "boot").TrueForAll(x => x.m is ShaderMaterial));
            worn["feet"] = "";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            Check("worn: boots off again, the suit is still olive", Named(b, "suit").TrueForAll(x => x.m is BaseMaterial3D bm && Shows(bm.AlbedoColor, bm.AlbedoTexture, olive)));

            // The first-person twin: the shader's `albedo` uniform carries the tint.
            Node3D fp = Load("char.player");
            ViewModel.FpOverride(fp);
            reg.TintSlot(fp, "suit", "suit.rust");
            Check("tint: on the first-person shader the suit's `albedo` is the colour", Named(fp, "suit").TrueForAll(x =>
                x.m is ShaderMaterial sm && Shows(sm.GetShaderParameter("albedo").AsColor(), sm.GetShaderParameter("albedo_tex").As<Texture2D>(), rust)));
            Node3D nc = Load("char.player");
            if (AssetRegistry.FindNode(nc, "legs") is Node3D legs) ViewModel.NearCutOverride(legs);
            reg.TintSlot(nc, "suit", "suit.rust");
            Check("tint: the near-cut legs' suit is the colour", Named(nc, "suit").Exists(x => x.mi.Name == "legs"
                && x.m is ShaderMaterial sm && Shows(sm.GetShaderParameter("albedo").AsColor(), sm.GetShaderParameter("albedo_tex").As<Texture2D>(), rust)));

            Node3D ubc = Load("char.ubc");
            int ubcWant = Expected("char.ubc", "skin");
            Check($"tint: the Vanguard's skin (its pack's material name) is found ({ubcWant})", ubc != null && ubcWant > 0 && reg.TintSlot(ubc, "skin", "skin.06") >= ubcWant);
            stage.Free();

            // The form's SKIN and SUIT rows.
            var cs = new Characters();
            cs.Loaded(new List<CharacterRow> { new CharacterRow { Token = "t-k", Name = "Kade", Body = "char.ubc.f", Hair = "hair.long", Skin = "skin.03", Suit = "suit.navy" } });
            Check("chars: List stages the row's skin and suit", cs.StageSkin == "skin.03" && cs.StageSuit == "suit.navy");
            cs.NewCharacter();
            Check("chars: NewCharacter is skin.01 / suit.slate, staged", cs.Skin == "skin.01" && cs.Suit == "suit.slate" && cs.StageSkin == "skin.01" && cs.StageSuit == "suit.slate");
            cs.NextSkin();
            Check("chars: NextSkin steps skin.01 → skin.02", cs.Skin == "skin.02");
            cs.PrevSkin(); cs.PrevSkin();
            Check("chars: PrevSkin wraps skin.01 → skin.08", cs.Skin == "skin.08");
            cs.NextSkin();
            Check("chars: NextSkin wraps skin.08 → skin.01", cs.Skin == "skin.01");
            cs.PrevSuit();
            Check("chars: PrevSuit wraps suit.slate → suit.maroon", cs.Suit == "suit.maroon");
            for (int i = 0; i < 8; i++) cs.NextSuit();
            Check("chars: a full lap of NextSuit comes home", cs.Suit == "suit.maroon");
            Check("chars: swatch labels and colours", Characters.SwatchLabel("skin", "skin.06") == "BROWN" && Characters.SwatchLabel("suit", "suit.slate") == "SLATE"
                && Characters.SwatchColor("suit", "suit.rust") == rust && Characters.SwatchColor("skin", "skin.99") == null);
            cs.Edit(0);
            Check("chars: Edit prefills the row's skin and suit, clean", cs.Skin == "skin.03" && cs.Suit == "suit.navy" && !cs.Dirty && !cs.CanSave);
            cs.NextSkin();
            Check("chars: a skin change is Dirty, SAVE lit, staged live", cs.Dirty && cs.CanSave && cs.StageSkin == "skin.04");
            cs.PrevSkin();
            Check("chars: skin back to the row's is clean again", !cs.Dirty && !cs.CanSave);
            cs.NextSuit();
            Check("chars: a suit change is Dirty, SAVE lit", cs.Dirty && cs.CanSave && cs.StageSuit == "suit.bone");
            cs.CreateFailed(400, "bad suit");
            Check("chars: CreateFailed(400, bad suit) is BAD SUIT", cs.Reason == "BAD SUIT");
            Check("chars: a palette id is its own worn asset", EntityViews.WornAsset(Defs.Empty, "skin.06") == "skin.06" && EntityViews.WornAsset(Defs.Empty, "suit.rust") == "suit.rust");
            Check("chars: an old server's row (no skin/suit) reads as the defaults",
                new CharacterRow().Skin == Palette.DefaultSkin && new CharacterRow().Suit == Palette.DefaultSuit);
        }

        /// <summary>
        /// Phase 22 (GDD "The refinery", C188): the station filter, the
        /// greying reasons and counts, the bar text, the craft_end decode.
        /// </summary>
        private static void CraftChecks(Action<string, bool> Check)
        {
            RecipeDef R(string id, string station, string skill, int level, params (string item, int qty)[] inputs)
            {
                var r = new RecipeDef { Id = id, Name = id, Station = station, Skill = skill, Level = level, Seconds = 6, Output = new ItemQtyDef { Item = "mat.plate.steel", Qty = 1 } };
                foreach (var (item, qty) in inputs) r.Inputs.Add(new ItemQtyDef { Item = item, Qty = qty });
                return r;
            }
            var recipes = new List<RecipeDef>
            {
                R("recipe.parts", "hand", "smithing", 1, ("mat.scrap", 3)),
                R("recipe.plate", "forge", "smithing", 3, ("mat.ingot.iron", 2), ("mat.parts", 1)),
                R("recipe.sidearm", "bench", "engineering", 1, ("mat.plate.steel", 2)),
                R("recipe.ingot", "forge", "smithing", 1, ("mat.ore.iron", 2)),
                new RecipeDef { Id = "recipe.old", Name = "old" }, // a Phase 12 server's row: no station
            };
            List<string> Ids(string st) => UI.CraftRules.For(recipes, st).ConvertAll(r => r.Id);
            Check("craft: hand lists only hand recipes", string.Join(",", Ids("hand")) == "recipe.parts");
            Check("craft: forge lists only forge recipes, in file order", string.Join(",", Ids("forge")) == "recipe.plate,recipe.ingot");
            Check("craft: bench lists bench recipes and an old server's station-less row", string.Join(",", Ids("bench")) == "recipe.sidearm,recipe.old");
            var defs = Defs.Parse("{\"npcs\":{\"npc.anvil\":{\"name\":\"Anvil\",\"kind\":\"forge\"},\"npc.grunt\":{\"kind\":\"melee\"}},\"skills\":[{\"id\":\"smithing\",\"name\":\"Smithing\"}]}");
            Check("craft: a station NPC's kind (defs kind, else the world ids)",
                UI.CraftRules.StationOfNpc(defs, "npc.anvil") == "forge" && UI.CraftRules.StationOfNpc(defs, "npc.workbench") == "bench"
                && UI.CraftRules.StationOfNpc(defs, "npc.forge") == "forge" && UI.CraftRules.StationOfNpc(defs, "npc.grunt") == "");
            var bag = new Dictionary<string, int> { ["mat.ingot.iron"] = 5, ["mat.parts"] = 1, ["mat.scrap"] = 2 };
            int Held(string i) => bag.TryGetValue(i, out int n) ? n : 0;
            string Name(string id) => UI.CraftRules.SkillName(defs, id);
            var plate = recipes[1];
            var lvl2 = UI.CraftRules.Check(plate, 1, Held, _ => 2, Name);
            Check("craft: level short greys with NEEDS SMITHING 3", !lvl2.Ok && lvl2.Reason == "NEEDS SMITHING 3");
            var ok1 = UI.CraftRules.Check(plate, 1, Held, _ => 3, Name);
            Check("craft: level met and inputs held is live", ok1.Ok && ok1.Reason == "");
            Check("craft: counts are have/need for qty 1", ok1.Inputs.Count == 2 && ok1.Inputs[0].Have == 5 && ok1.Inputs[0].Want == 2 && ok1.Inputs[1].Have == 1 && ok1.Inputs[1].Want == 1);
            var ok2 = UI.CraftRules.Check(plate, 2, Held, _ => 3, Name);
            Check("craft: qty 2 needs 4 ingots, 2 parts — parts short greys MISSING MATERIALS",
                !ok2.Ok && ok2.Reason == "MISSING MATERIALS" && ok2.Inputs[0].Want == 4 && ok2.Inputs[1].Want == 2 && ok2.Inputs[1].Short && !ok2.Inputs[0].Short);
            Check("craft: the input line reads have/need", UI.CraftRules.InputLine(null, ok2) == "5/4 mat.ingot.iron  ·  1/2 mat.parts");
            var hand = UI.CraftRules.Check(recipes[0], 1, Held, _ => 1, Name);
            Check("craft: scrap 2 of 3 greys the hand row", !hand.Ok && hand.Reason == "MISSING MATERIALS" && hand.Inputs[0].Have == 2 && hand.Inputs[0].Want == 3);
            Check("craft: the level outranks the inputs", UI.CraftRules.Check(plate, 9, Held, _ => 1, Name).Reason == "NEEDS SMITHING 3");
            Check("craft: an old row's skill is Engineering", UI.CraftRules.SkillOf(recipes[4]) == "engineering");
            Check("craft: the skill label", UI.CraftRules.SkillLabel(Name("smithing"), 3) == "SMITHING 3");
            Check("craft: the seconds", UI.CraftRules.Seconds(6) == "6 s" && UI.CraftRules.Seconds(1.5) == "1.5 s" && UI.CraftRules.Seconds(0) == "");
            Check("craft: the bar reads MAKING STEEL PLATE 2/4", UI.CraftRules.BarText("Steel Plate", 2, 4) == "MAKING STEEL PLATE 2/4");
            Check("craft: the cmd body clamps qty to 1–10, npc 0 is the hands",
                UI.CraftRules.CmdBody(0, "recipe.parts", 14) == "{\"npc\":0,\"recipe\":\"recipe.parts\",\"qty\":10}");

            // craft_end round trip through the event frame decoder.
            byte[] json = WireReader.Utf8.GetBytes("{\"recipe\":\"recipe.plate\",\"reason\":\"done\",\"item\":\"mat.plate.steel\",\"qty\":1}");
            byte[] frame = new WireWriter().U32(42).U16(EventId.CraftEnd).U32((uint)json.Length).Bytes(json).ToArray();
            EventMsg ev = Decode.Event(new WireReader(frame));
            ChannelEnd ce = ChannelEnd.Parse(ev.Data);
            Check("craft_end: event 0x0012 decodes {recipe,reason,item,qty}", ev.EventId == 0x0012 && ev.EntityId == 42
                && ce.Recipe == "recipe.plate" && ce.Reason == "done" && ce.Item == "mat.plate.steel" && ce.Qty == 1 && ce.Node == "");
            var moved = ChannelEnd.Parse("{\"recipe\":\"recipe.plate\",\"reason\":\"moved\",\"item\":\"\",\"qty\":0}");
            Check("craft_end: a cancel reason decodes with no item", moved.Reason == "moved" && moved.Item == "" && moved.Qty == 0);
            Check("craft_end: a gather_end body reads its node, junk is a blank end",
                ChannelEnd.Parse("{\"node\":\"node.ore.iron\",\"reason\":\"done\",\"item\":\"mat.ore.iron\",\"qty\":1}").Node == "node.ore.iron"
                && ChannelEnd.Parse("not json").Reason == "" && ChannelEnd.Parse((byte[])null).Reason == "");
        }

        /// <summary>
        /// Phase 23 (GDD "Placeable stations"): the wire numbers, the item
        /// def's station/verb, the prompts and owner suffix, the spawn data
        /// split, the cmd bodies, the result and pick_up_end parses.
        /// </summary>
        private static void StructureChecks(Action<string, bool> Check)
        {
            Check("structure: wire numbers (type 0x0009, ops 0x0017-0x0019 + 0x001B, event 0x0013)",
                EntityType.Structure == 0x0009 && Op.Place == 0x0017 && Op.ChestPut == 0x0018 && Op.ChestTake == 0x0019
                && Op.PickUp == 0x001B && EventId.PickUpEnd == 0x0013);
            var defs = Defs.Parse("{\"items\":{" +
                "\"structure.bench\":{\"id\":\"structure.bench\",\"name\":\"Workbench\",\"kind\":\"structure\",\"asset\":\"prop.bench\",\"station\":\"bench\",\"verb\":\"Use\"}," +
                "\"structure.forge\":{\"id\":\"structure.forge\",\"name\":\"Forge\",\"kind\":\"structure\",\"asset\":\"prop.forge\",\"station\":\"forge\",\"verb\":\"Use\"}," +
                "\"structure.chest\":{\"id\":\"structure.chest\",\"name\":\"Chest\",\"kind\":\"structure\",\"asset\":\"prop.chest\",\"verb\":\"Open\"}," +
                "\"mat.parts\":{\"id\":\"mat.parts\",\"name\":\"Parts\",\"kind\":\"material\"}}}");
            Check("structure: ItemDef parses station and verb (absent = \"\")",
                defs.Item("structure.bench")?.Station == "bench" && defs.Item("structure.bench")?.Verb == "Use"
                && defs.Item("structure.chest")?.Station == "" && defs.Item("structure.chest")?.Verb == "Open"
                && defs.Item("mat.parts")?.Station == "" && defs.Item("mat.parts")?.Verb == "");
            Check("structure: station of a structure (bench/forge; a chest is none)",
                UI.CraftRules.StationOfStructure(defs, "structure.bench") == "bench" && UI.CraftRules.StationOfStructure(defs, "structure.forge") == "forge"
                && UI.CraftRules.StationOfStructure(defs, "structure.chest") == "" && UI.CraftRules.StationOfStructure(defs, "nope") == "");
            Check("structure: prompts use/open + the owner's name",
                Interaction.StructurePrompt("F", defs, "structure.bench", "Kade", false) == "F  ·  use workbench (Kade's)"
                && Interaction.StructurePrompt("F", defs, "structure.forge", "Kade", false) == "F  ·  use forge (Kade's)"
                && Interaction.StructurePrompt("F", defs, "structure.chest", "Kade", false) == "F  ·  open chest (Kade's)");
            Check("structure: my own reads hold to pick up, no owner suffix",
                Interaction.StructurePrompt("F", defs, "structure.bench", "Kade", true) == "F  ·  use workbench  ·  hold to pick up"
                && Interaction.StructurePrompt("F", defs, "structure.chest", "Kade", true) == "F  ·  open chest  ·  hold to pick up");
            Check("structure: spawn data splits item \\0 owner",
                EntityViews.SplitStructureData("structure.chest\0Kade") == ("structure.chest", "Kade")
                && EntityViews.SplitStructureData("structure.bench") == ("structure.bench", ""));
            Check("structure: place body", UI.StructureRules.PlaceBody("structure.bench") == "{\"item\":\"structure.bench\"}");
            Check("structure: chest move body {structure,item,qty}",
                UI.StructureRules.MoveBody(12, "mat.parts", 4) == "{\"structure\":12,\"item\":\"mat.parts\",\"qty\":4}");
            Check("structure: pick_up body", UI.StructureRules.PickUpBody(7) == "{\"structure\":7}");
            byte[] put = UI.StructureRules.MoveCmd(3, true, 12, "mat.parts", 4), take = UI.StructureRules.MoveCmd(3, false, 12, "mat.parts", 4);
            Check("structure: put and take differ only in the opcode", put.Length == take.Length && !put.AsSpan().SequenceEqual(take));
            var chest = UI.StructureRules.ParseChest("{\"inventory\":[],\"chest\":[{\"item\":\"mat.parts\",\"qty\":4},{\"item\":\"mat.scrap\",\"qty\":9}]}");
            Check("structure: a chest result reads its stacks; no chest key is null",
                chest != null && chest.Count == 2 && chest[1].item == "mat.scrap" && chest[1].qty == 9
                && UI.StructureRules.ParseChest("{\"inventory\":[]}") == null && UI.StructureRules.ParseChest("junk") == null);
            Check("structure: pick_up seconds (1.5 default)",
                UI.StructureRules.PickUpSeconds("{\"seconds\":1.5}") == 1.5 && UI.StructureRules.PickUpSeconds("{}") == 1.5);
            Check("structure: pick_up_end ok and refused",
                UI.StructureRules.ParsePickUpEnd("{\"structure\":9,\"ok\":true,\"inventory\":[]}") == (9u, true, "")
                && UI.StructureRules.ParsePickUpEnd("{\"structure\":9,\"ok\":false,\"reason\":\"no_space\"}") == (9u, false, "no_space")
                && UI.StructureRules.ParsePickUpEnd("junk") == (0u, false, ""));
            // Phase 29: item instances.
            {
                var d29 = Defs.Parse("{\"items\":{\"weapon.pulse\":{\"name\":\"Pulse Rifle\",\"slot\":\"primary\",\"asset\":\"weapon.pulse\",\"unique\":true,"
                    + "\"weapon\":{\"magazine\":30,\"ammo_item\":\"ammo.cell\"},\"skins\":[{\"id\":\"dune\",\"name\":\"Pulse Rifle (Dune)\",\"asset\":\"weapon.pulse.dune\",\"rarity\":\"epic\"}]},"
                    + "\"ammo.cell\":{\"name\":\"Cell\",\"stack_max\":200}}}");
                ItemDef dune = d29.Item("weapon.pulse.dune");
                Check("instances: a display id is the base def in the skin's looks",
                    dune != null && dune.Name == "Pulse Rifle (Dune)" && dune.Asset == "weapon.pulse.dune" && dune.Rarity == "epic"
                    && dune.Weapon?.Magazine == 30 && dune.Slot == "primary" && d29.BaseId("weapon.pulse.dune") == "weapon.pulse"
                    && d29.Item("weapon.pulse.nope") == null && d29.Item("weapon.pulse")?.DurMax == 100
                    && SkinnedId("weapon.pulse\0dune") == "weapon.pulse.dune" && SkinnedId("weapon.pulse") == "weapon.pulse");
                Check("instances: quality tiers are five even bands",
                    Defs.QualityTier(1) == "Crude" && Defs.QualityTier(20) == "Crude" && Defs.QualityTier(21) == "Standard"
                    && Defs.QualityTier(50) == "Fine" && Defs.QualityTier(61) == "Superior" && Defs.QualityTier(100) == "Masterwork" && Defs.QualityTier(0) == "");
                var c29 = new Character { Defs = d29 };
                c29.OnWallet("{\"credits\":5,\"inventory\":[{\"item\":\"weapon.pulse\",\"qty\":1,\"uid\":7,\"quality\":50,\"dur\":100,\"dur_max\":100,\"maker\":\"\",\"skin\":\"\",\"mods\":[]},"
                    + "{\"item\":\"weapon.pulse\",\"qty\":1,\"uid\":-8,\"quality\":72,\"dur\":90,\"dur_max\":100,\"maker\":\"Kade\",\"skin\":\"dune\",\"mods\":[]},"
                    + "{\"item\":\"ammo.cell\",\"qty\":90}],\"equipped\":{\"primary\":{\"item\":\"weapon.pulse\",\"qty\":1,\"uid\":-8,\"quality\":72,\"dur\":90,\"dur_max\":100,\"maker\":\"Kade\",\"skin\":\"dune\",\"mods\":[]}}}");
                var shown29 = c29.BagShown();
                string eq29 = Encoding.UTF8.GetString(c29.EquipCmd(1, "primary", "weapon.pulse"));
                Check("instances: two rifles, only the worn one (by uid) is off the bag, equip sends a uid",
                    c29.Primary == "weapon.pulse.dune" && c29.EquippedInst["primary"].maker == "Kade" && c29.Count("weapon.pulse") == 2
                    && shown29.Count == 2 && shown29[0].uid == 7 && shown29[1].item == "ammo.cell" && c29.Reserve == 90
                    && c29.SlotHolding(c29.Inventory[1]) == "primary" && c29.SlotHolding(c29.Inventory[0]) == ""
                    && eq29.Contains("\"uid\":7") && Encoding.UTF8.GetString(Character.DropCmd(2, c29.Inventory[1], 1)).Contains("\"uid\":-8"));
                c29.OnWallet("{\"equipped\":{\"primary\":\"weapon.pulse\"}}"); // an id-string map (older body) still reads
                Check("instances: an id-string equipped map still reads", c29.Primary == "weapon.pulse");
            }
            Check("structure: refusals in words",
                Reason("{\"reason\":\"no_room\"}") == "no flat ground here" && Reason("{\"reason\":\"too_many\"}") == "you have placed as many as you can (20)"
                && Reason("{\"reason\":\"not_yours\"}") == "that is not yours" && Reason("{\"reason\":\"no_account\"}") == "guests cannot place"
                && Reason("{\"reason\":\"not_empty\"}") == "empty it first");
            Check("structure: the chest is a solid box, turned with the structure",
                Sim.Collide.PropCollider("prop.chest", new Vec3(0, 100, 0), new Quat(0, 0.7071067811865476, 0, 0.7071067811865476), 1, out var cc)
                && Math.Abs(cc.Half.X - 0.75) < 1e-6 && Math.Abs(cc.Half.Y - 0.375) < 1e-6 && Math.Abs(cc.Center.Y - 100.375) < 1e-4
                && Sim.Collide.PropCollider("prop.bench", Vec3.Zero, new Quat(0, 0, 0, 1), 1, out _)
                && Sim.Collide.PropCollider("prop.forge", Vec3.Zero, new Quat(0, 0, 0, 1), 1, out _));
        }

        /// <summary>
        /// Phase 24 (GDD "Buildings and the dock"): the deliver opcode and
        /// body, the result parse, pct from health, the ghost's thirds, the
        /// prompts and label, the refusal words, the dock's collider box.
        /// </summary>
        /// <summary>Key binds (Esc menu > CONTROLS): the table, the swap, the hotbar mirror.</summary>
        private static void BindChecks(Action<string, bool> Check)
        {
            Binds.Reset();
            Check("binds: defaults are WASD, F interacts, 1 is hotbar 1", Binds.Of("forward") == Key.W && Binds.Of("left") == Key.A
                && Binds.Of("interact") == Key.F && UI.Hotbar.Keys[0] == Key.Key1 && UI.Hotbar.SlotFor(Key.Q, false) == 5);
            Binds.Set("interact", Key.E);
            Check("binds: a taken key swaps (E interacts, hotbar 7 takes F)", Binds.Of("interact") == Key.E && Binds.Of("hotbar7") == Key.F
                && UI.Hotbar.SlotFor(Key.F, false) == 6 && UI.Hotbar.SlotFor(Key.E, false) == -1 && UI.Hotbar.Label(6) == Binds.Name(Key.F));
            Binds.Set("forward", Key.Up);
            Check("binds: a free key moves, nothing else changes", Binds.Of("forward") == Key.Up && Binds.Of("back") == Key.S);
            Binds.Reset();
            Check("binds: reset restores every default", Binds.Of("forward") == Key.W && Binds.Of("interact") == Key.F && Binds.Of("hotbar7") == Key.E
                && Binds.Name(Key.W).Length > 0 && Binds.Table.Length == 27); // Phase 32: + gunsmith
        }

        private static void SiteChecks(Action<string, bool> Check)
        {
            Check("site: wire number (deliver 0x001A)", Op.Deliver == 0x001A);
            var defs = Defs.Parse("{\"items\":{" +
                "\"site.dock\":{\"id\":\"site.dock\",\"name\":\"Dock Site\",\"kind\":\"structure\",\"asset\":\"prop.dock\",\"verb\":\"Deliver\",\"demolish\":true," +
                "\"site\":{\"becomes\":\"structure.dock\",\"footprint\":6.0,\"slope_max\":8,\"bill\":[{\"item\":\"mat.plate.steel\",\"qty\":60},{\"item\":\"mat.core\",\"qty\":4}]}}," +
                "\"structure.dock\":{\"id\":\"structure.dock\",\"name\":\"Dock\",\"kind\":\"structure\",\"asset\":\"prop.dock\",\"station\":\"dock\",\"verb\":\"Use\",\"demolish\":true}," +
                "\"structure.bench\":{\"id\":\"structure.bench\",\"name\":\"Workbench\",\"kind\":\"structure\",\"asset\":\"prop.bench\",\"station\":\"bench\",\"verb\":\"Use\"}," +
                "\"mat.plate.steel\":{\"id\":\"mat.plate.steel\",\"name\":\"Steel Plate\",\"kind\":\"material\"}}}");
            ItemDef site = defs.Item("site.dock");
            Check("site: ItemDef parses site (becomes, footprint, slope, bill) and demolish",
                site?.Site != null && site.Site.Becomes == "structure.dock" && site.Site.Footprint == 6.0 && site.Site.SlopeMax == 8
                && site.Site.Bill.Count == 2 && site.Site.Bill[0].Item == "mat.plate.steel" && site.Site.Bill[0].Qty == 60
                && site.Demolish && defs.Item("structure.dock")?.Demolish == true && defs.Item("structure.bench")?.Demolish == false
                && defs.Item("structure.bench")?.Site == null);
            Check("site: a site is site.*; the dock and a bench are not",
                DeliverRules.IsSite("site.dock") && !DeliverRules.IsSite("structure.dock") && !DeliverRules.IsSite("structure.bench") && !DeliverRules.IsSite(null));
            Check("site: deliver body {structure,item,qty}; a peek is qty 0",
                DeliverRules.DeliverBody(12, "mat.plate.steel", 20) == "{\"structure\":12,\"item\":\"mat.plate.steel\",\"qty\":20}"
                && DeliverRules.PeekCmd(1, 12, "mat.core").AsSpan().SequenceEqual(DeliverRules.DeliverCmd(1, 12, "mat.core", 0)));
            var res = DeliverRules.ParseResult("{\"bill\":[{\"item\":\"mat.plate.steel\",\"qty\":40},{\"item\":\"mat.core\",\"qty\":0}],\"pct\":43,\"inventory\":[]}");
            Check("site: a deliver result reads the remaining bill (zeros kept) and pct; junk is null",
                res != null && res.Value.Pct == 43 && res.Value.Remaining.Count == 2 && res.Value.Remaining[1].qty == 0
                && DeliverRules.Want(res.Value.Remaining, "mat.plate.steel") == 40 && DeliverRules.Want(res.Value.Remaining, "mat.wiring") == 0
                && DeliverRules.ParseResult("{\"inventory\":[]}") == null && DeliverRules.ParseResult("junk") == null
                && DeliverRules.ParseResult("{\"bill\":[],\"pct\":250}")?.Pct == 100);
            Check("site: a right-click delivers as much as the line wants",
                DeliverRules.Qty(res?.Remaining, "mat.plate.steel", 60) == 40 && DeliverRules.Qty(res?.Remaining, "mat.plate.steel", 7) == 7
                && DeliverRules.Qty(res?.Remaining, "mat.core", 4) == 0 && DeliverRules.Qty(res?.Remaining, "mat.scrap", 9) == 0);
            Check("site: pct is the row's health, clamped 0..100",
                DeliverRules.PctOf(43) == 43 && DeliverRules.PctOf(0) == 0 && DeliverRules.PctOf(140) == 100 && DeliverRules.PctOf(-3) == 0
                && new EntityView { Type = EntityType.Structure, Def = "site.dock", Health = 43 }.SitePct == 43);
            Check("site: the ghost fills by thirds (pad 34, gantry 67, beacon 100)",
                DeliverRules.SolidParts(0) == 0 && DeliverRules.SolidParts(33) == 0 && DeliverRules.SolidParts(34) == 1 && DeliverRules.SolidParts(66) == 1
                && DeliverRules.SolidParts(67) == 2 && DeliverRules.SolidParts(99) == 2 && DeliverRules.SolidParts(100) == 3
                && string.Join(",", DeliverRules.Parts) == "pad,gantry,beacon");
            Check("site: part names as the importer leaves them",
                EntityViews.PartIndex(AssetRegistry.NameKey("pad")) == 0 && EntityViews.PartIndex(AssetRegistry.NameKey("Gantry")) == 1
                && EntityViews.PartIndex(AssetRegistry.NameKey("beacon.001")) == 2 && EntityViews.PartIndex(AssetRegistry.NameKey("padding")) == -1
                && EntityViews.PartIndex(AssetRegistry.NameKey("deck")) == -1);
            {
                // A stand-in dock: pad (a mesh), gantry (a node over a mesh),
                // beacon (an emissive lamp), an outline, and a stray mesh.
                var model = new Node3D { Name = "prop_dock" };
                var shared = new StandardMaterial3D { AlbedoColor = new Color(0.5f, 0.5f, 0.5f) };
                var lamp = new StandardMaterial3D { EmissionEnabled = true, Emission = new Color(1f, 0.68f, 0.1f) };
                MeshInstance3D Mesh(Node parent, string name, Material mat)
                {
                    var m = new MeshInstance3D { Name = name, Mesh = new Godot.BoxMesh { Material = mat } };
                    parent.AddChild(m);
                    return m;
                }
                var pad = Mesh(model, "pad", shared);
                var gantry = new Node3D { Name = "gantry" }; model.AddChild(gantry);
                var boom = Mesh(gantry, "boom", shared);
                var beacon = Mesh(model, "beacon", lamp);
                var ink = Mesh(model, "ink", shared);
                var stray = Mesh(model, "skirt", shared);
                bool Ghost(MeshInstance3D m) => m.GetActiveMaterial(0) is BaseMaterial3D b && b.Transparency == BaseMaterial3D.TransparencyEnum.Alpha
                    && Math.Abs(b.AlbedoColor.A - EntityViews.GhostAlpha) < 1e-6 && !b.EmissionEnabled;
                bool Solid(MeshInstance3D m, Material own) => m.GetActiveMaterial(0) == own;
                var v = new EntityView { Type = EntityType.Structure, Def = "site.dock", Model = model, Health = 43 };
                EntityViews.DrawGhost(v);
                bool at43 = Solid(pad, shared) && Ghost(boom) && Ghost(beacon) && Solid(ink, shared) && Ghost(stray)
                    && shared.Transparency == BaseMaterial3D.TransparencyEnum.Disabled && lamp.EmissionEnabled;   // the sources untouched
                v.Health = 70;
                int redrawn = EntityViews.DrawGhost(v), again = EntityViews.DrawGhost(v);
                bool at70 = Solid(pad, shared) && Solid(boom, shared) && Ghost(beacon) && redrawn == 2 && again == 0;
                v.Health = 100;
                EntityViews.DrawGhost(v);
                bool lit = Solid(beacon, lamp);
                v.Health = 10;
                EntityViews.DrawGhost(v);
                bool at10 = Ghost(pad) && Ghost(boom) && Solid(ink, shared) && lit;
                Check("site: the ghost draws parts solid by pct, the outline kept, the rest translucent copies (alpha 0.35), a ghost lamp unlit",
                    at43 && at70 && at10);
                model.Free();
            }
            Check("site: prompts (deliver + pct; mine adds hold to demolish; the dock: use dock)",
                Interaction.StructurePrompt("F", defs, "site.dock", "Kade", false, 43) == "F  ·  deliver to dock site  ·  43 % (Kade's)"
                && Interaction.StructurePrompt("F", defs, "site.dock", "Kade", true, 43) == "F  ·  deliver to dock site  ·  43 %  ·  hold to demolish"
                && Interaction.StructurePrompt("F", defs, "structure.dock", "Kade", true) == "F  ·  use dock  ·  hold to demolish"
                && Interaction.StructurePrompt("F", defs, "structure.dock", "Kade", false) == "F  ·  use dock (Kade's)"
                && Interaction.StructurePrompt("F", defs, "structure.bench", "Kade", true) == "F  ·  use workbench  ·  hold to pick up");
            Check("site: the label over the ghost and the panel title",
                DeliverRules.Label(defs, "site.dock", 43) == "DOCK 43 %" && DeliverRules.Label(defs, "site.dock", 0) == "DOCK 0 %"
                && DeliverRules.Title(defs, "site.dock", 43) == "Dock Site  ·  43 %");
            Check("site: the dock is station dock, titled Dock; a site is no station",
                UI.CraftRules.StationOfStructure(defs, "structure.dock") == "dock" && UI.CraftRules.StationOfStructure(defs, "site.dock") == ""
                && BenchView.TitleOf("dock") == "Dock" && BenchView.TitleOf("forge") == "Forge" && BenchView.TitleOf("bench") == "Workbench");
            Check("site: refusals in words (not_wanted, not_yours, a site's too_many)",
                DeliverRules.Explain("not_wanted", true) == "the site does not need that" && DeliverRules.Explain("not_yours", true) == "not yours"
                && DeliverRules.Explain("too_many", true) == "you already have a dock" && DeliverRules.Explain("too_many", false) == ""
                && Reason("{\"reason\":\"not_wanted\"}") == "the site does not need that" && Reason("{\"reason\":\"too_many\"}") == "you have placed as many as you can (20)"
                && ReasonCode("{\"reason\":\"too_many\"}") == "too_many" && ReasonCode("junk") == "");
            Check("site: the demolish bar reads DEMOLISHING; demolish seconds come from the reply",
                DeliverRules.DemolishBar == "DEMOLISHING" && StructureRules.PickUpSeconds("{\"seconds\":3}") == 3.0);
            Check("site: the dock pad is a 6 x 0.25 x 6 box on the ground, as props.go has it",
                Sim.Collide.PropCollider("prop.dock", new Vec3(0, 100, 0), new Quat(0, 0, 0, 1), 1, out var dc)
                && Math.Abs(dc.Half.X - 3.0) < 1e-6 && Math.Abs(dc.Half.Z - 3.0) < 1e-6 && Math.Abs(dc.Half.Y - 0.125) < 1e-6
                && Math.Abs(dc.Center.Y - 100.125) < 1e-4);
        }

        /// <summary>The compass's own-bag marker with the surface distance to it: "YOUR BAG 84 m".</summary>
        internal static string BagMarker(Vector3 me, Vector3 bag)
        {
            float chord = (bag - me).Length();
            float surface = 2f * 150f * Mathf.Asin(Mathf.Clamp(chord / (2f * 150f), 0f, 1f));
            return $"YOUR BAG {surface:0} m";
        }

        private static int SelfTest()
        {
            int failed = 0;
            void Check(string what, bool ok)
            {
                GD.Print($"{(ok ? "PASS" : "FAIL")} {what}");
                if (!ok) failed++;
            }

            FpsController.SelfCheck(Check);

            // Frame: identity mapping, and the orientation basis puts +Z on
            // the facing and +Y on up, as Step.OrientationQuat promises.
            var p = new Vec3(0, 150, 0);
            var f = new Vec3(0, 0, 1);
            Basis b = Frame.OrientationBasis(p, f);
            Check("orientation basis: +Z is the facing", (b * Vector3.Back).DistanceTo(Frame.ToGodot(f)) < 1e-5f);
            Check("orientation basis: +Y is up", (b * Vector3.Up).DistanceTo(Vector3.Up) < 1e-5f);
            Check("model flip turns −Z into the facing", (Frame.ModelFlip * Vector3.Forward).DistanceTo(Vector3.Back) < 1e-5f);

            // First-person arms: the holder puts the body's eye on the camera
            // and the model's forward (+Z after Attach's flip) down −Z.
            Transform3D fp = ViewModel.FpHolder(Basis.Identity, Vector3.Zero);
            Check("fp arms: the body's eye sits on the camera", (fp * (Frame.ModelFlip * new Vector3(0, FpsController.EyeHeight, 0))).Length() < 1e-4f);
            Check("fp arms: the model faces down the camera's −Z", (fp.Basis * Vector3.Back).DistanceTo(Vector3.Forward) < 1e-5f);
            Check("fp base pose: unarmed beats lowered beats aiming beats the hip",
                FirstPersonAnim.Pick(false, true, true) == "fp_unarmed" && FirstPersonAnim.Pick(true, true, true) == "fp_lower"
                && FirstPersonAnim.Pick(true, true, false) == "fp_ads" && FirstPersonAnim.Pick(true, false, false) == "fp_idle");
            // Task 4: every swing sweeps the blade through the middle of the view
            // and never through the camera's near plane, at its weapons' intervals.
            foreach (var (cls, clip, table) in SwingTable.All())
                foreach (double len in cls == "_melee2h" ? new[] { 1.0, 1.3 } : new[] { 0.4, 0.6, 0.7 })
                {
                    float tanY = Mathf.Tan(Mathf.DegToRad(ViewModel.BaseFov / 2f));
                    var (centre, breach) = table.Audit(cls, len, cls == "_melee2h" ? 1.17f : 0.83f, 0.05f, tanY * 16f / 9f, tanY);
                    Check($"fp swing {cls}/{clip} over {len:F1} s: through the centre ({centre:F1} deg), not through the near plane", centre < 3f && breach <= 0f);
                }
            foreach (bool pistol in new[] { false, true })
            {
                var fore = new Transform3D(Basis.Identity, new Vector3(0f, 0.05f, 0.3f));
                Check($"fp reload {(pistol ? "pistol" : "rifle")}: the left hand leaves fore and comes back to it, the gun ends at rest",
                    ReloadPath.For(pistol, Vector3.Zero, fore, Vector3.Back, null).EndsOnFore(fore.Origin));
            }
            Check("near cut: all eight variants compile with NearCut/NearCutBand", ViewModel.NearCutShadersParse());
            var wall = new[] { new Sim.Collider { Kind = Sim.ColliderKind.Box, Center = new Vec3(0, 151, -0.8), Half = new Vec3(1, 1, 0.1), Rot = new Quat(0, 0, 0, 1) } };
            var ball = new[] { new Sim.Collider { Kind = Sim.ColliderKind.Sphere, Center = new Vec3(2, 151, -0.8), Half = new Vec3(0.5, 0, 0), Rot = new Quat(0, 0, 0, 1) } };
            var eyeAt = new Vector3(0, 151, 0);
            Check("fp lower: a wall 0.8 m ahead is in the way", ViewModel.Blocked(eyeAt, Vector3.Forward, ViewModel.Reach, wall, null) < ViewModel.LowerAt);
            Check("fp lower: the same wall behind is not", float.IsPositiveInfinity(ViewModel.Blocked(eyeAt, Vector3.Back, ViewModel.Reach, wall, null)));
            Check("fp lower: a ball off to the side is not", float.IsPositiveInfinity(ViewModel.Blocked(eyeAt, Vector3.Forward, ViewModel.Reach, ball, null)));
            Check("sfx: a shot behind the wall is muffled, one beside it is not",
                Sfx.Occluded(eyeAt, new Vector3(0, 150, -6), wall, null) && !Sfx.Occluded(eyeAt, new Vector3(10, 150, -6), wall, null));

            // Winding: a counter-clockwise triangle seen from outside the
            // planet is a front face and must NOT be flipped.
            var verts = new[] { new Vector3(0, 150, 0), new Vector3(1, 150, 0), new Vector3(0, 150, -1) };
            // Phase 13: the hotbar's defaults and its save format.
            var hb = new UI.Hotbar();
            Check("hotbar: a fresh profile's bar is empty", Array.TrueForAll(hb.Refs, r => r.Empty));
            Check("hotbar: a reference round-trips through its string", UI.HotbarRef.Parse("item:consumable.medkit").Id == "consumable.medkit" && UI.HotbarRef.Parse("").Empty);
            Check("hotbar: an old action entry reads as empty", UI.HotbarRef.Parse("action:interact").Empty);
            Check("hotbar: keys are 1–5 Q E T Z X; Shift+Q is slot 16; R and F are not on the bar",
                UI.Hotbar.SlotFor(Key.Q, true) == 15 && UI.Hotbar.SlotFor(Key.Z, false) == 8 && UI.Hotbar.SlotFor(Key.X, false) == 9
                && UI.Hotbar.SlotFor(Key.R, false) == -1 && UI.Hotbar.SlotFor(Key.F, false) == -1);
            Check("sfx: weapon families", Sfx.Family("weapon.dmr") == "dmr" && Sfx.Family("weapon.sidearm") == "pistol"
                && Sfx.Family("weapon.smg") == "smg" && Sfx.Family("weapon.pulse") == "rifle" && Sfx.Family("") == "rifle"
                && Sfx.Family("weapon.smg.frost") == "smg" && Sfx.Family("weapon.pulse.dune") == "rifle");
            var sfx = new Sfx(null);
            Check("sfx: every sound synthesizes, 16-bit, normalized", Array.TrueForAll(sfx.All(), s =>
            {
                byte[] d = s.wav.Data;
                int peak = 0;
                for (int i = 0; i + 1 < d.Length; i += 2) peak = Math.Max(peak, Math.Abs((int)(short)(d[i] | d[i + 1] << 8)));
                return d.Length > 400 && peak > 25000 && peak < 32000;
            }));
            CraftChecks(Check);
            GearChecks(Check); // Phase 30, Boot.Phase30.cs
            Phase31Checks(Check); // Phase 31, Boot.Phase31.cs
            Phase33Checks(Check); // Phase 33, Boot.Phase33.cs
            ArmsChecks(Check); // arms pass 4, Boot.Arms.cs
            Phase32Checks(Check); // Phase 32, Boot.Phase32.cs
            FirstStepsView.SelfCheck(Check);
            PlaytestChecks(Check); // the 2026-12-20 playtest fixes, Boot.Playtest.cs
            StructureChecks(Check);
            SiteChecks(Check);
            BindChecks(Check);
            // Phase 20: the chat log's model (GDD "Chat (Phase 20)", C176).
            var chat = new UI.ChatLog();
            Check("chat: an empty log is not visible", !chat.Visible && chat.Lines.Count == 0);
            for (int i = 0; i < 10; i++) chat.Push($"p{i}", $"line {i}", i * 0.1);
            Check("chat: Push caps at 8, oldest dropped", chat.Visible && chat.Lines.Count == UI.ChatLog.MaxLines
                && chat.Lines[0].Text == "line 2" && chat.Lines[7].Text == "line 9");
            var aged = new UI.ChatLog();
            aged.Push("Kade", "old", 0.0);
            aged.Push("Tam", "young", 5.0);
            aged.Expire(10.5);
            Check("chat: Expire drops lines older than 10 s, keeps younger", aged.Lines.Count == 1 && aged.Lines[0].Name == "Tam");
            Check("chat: a line fades over its last 2 s", UI.ChatLog.Alpha(aged.Lines[0], 12.0) == 1f
                && Math.Abs(UI.ChatLog.Alpha(aged.Lines[0], 14.0) - 0.5f) < 1e-5f);
            aged.Expire(16.0);
            Check("chat: all expired is not visible", !aged.Visible);
            var open = new UI.ChatLog();
            bool closedAtStart = !open.Open;
            open.Open = true;
            bool opened = open.Open;
            open.Open = false;
            Check("chat: Open toggles", closedAtStart && opened && !open.Open);
            // Phase 15: the launcher's state machine (GDD table).
            var l1 = new UI.Launcher();
            Check("launcher: starts Checking with PLAY disabled", l1.Now == UI.Launcher.State.Checking && !l1.PlayEnabled && l1.Line == "CHECKING FOR UPDATES…");
            l1.Found("1.0.42");
            l1.Progress(37);
            Check("launcher: Updating line is exact", l1.Line == "UPDATING TO v1.0.42 … 37 %" && Math.Abs(l1.Fraction - 0.37f) < 1e-6f && !l1.PlayEnabled);
            l1.Downloaded();
            Check("launcher: Found→Progress→Downloaded is Restarting, PLAY disabled", l1.Now == UI.Launcher.State.Restarting && !l1.PlayEnabled && l1.Line == "RESTARTING…");
            var l2 = new UI.Launcher();
            l2.Current("1.0.42");
            Check("launcher: Current is UpToDate, PLAY enabled", l2.Now == UI.Launcher.State.UpToDate && l2.PlayEnabled && l2.Line == "UP TO DATE · v1.0.42" && l2.Fraction < 0);
            var l3 = new UI.Launcher();
            l3.Failed("timeout");
            Check("launcher: Failed is Offline, PLAY enabled", l3.Now == UI.Launcher.State.Offline && l3.PlayEnabled && l3.Line == "UPDATE CHECK FAILED · playing the installed build" && l3.Reason == "timeout");
            var l4 = new UI.Launcher();
            l4.Found("1.0.42");
            l4.Failed("download died");
            Check("launcher: a download failing mid-way is Offline, PLAY enabled", l4.Now == UI.Launcher.State.Offline && l4.PlayEnabled);
            var l5 = new UI.Launcher();
            l5.NotInstalled();
            Check("launcher: NotInstalled is DevBuild, PLAY enabled", l5.Now == UI.Launcher.State.DevBuild && l5.PlayEnabled && l5.Line == "DEV BUILD · not installed, no update check");
            Check("launcher: site URL from the game URL",
                UI.Launcher.SiteUrl("wss://game.stevenholder.info/ws") == "https://game.stevenholder.info"
                && UI.Launcher.SiteUrl("ws://127.0.0.1:18080/ws") == "http://127.0.0.1:18080");
            Check("launcher: server line", UI.Launcher.ServerLine(3) == "SERVER · ONLINE · 3 PLAYING" && UI.Launcher.ServerLine(null) == "SERVER · UNREACHABLE");
            // Phase 16: the account column's model (GDD "Account column in the launcher").
            var g = new UI.Login();
            Check("login: starts SignedOut, PLAY not allowed", g.Now == UI.Login.State.SignedOut && !g.PlayAllowed && g.Line == "Sign in to play");
            g.Remembered("pilot@example.com");
            Check("login: Remembered is SignedIn, PLAY allowed", g.Now == UI.Login.State.SignedIn && g.PlayAllowed && g.Line == "SIGNED IN · pilot@example.com");
            var gb = new UI.Login();
            gb.Submit(false);
            Check("login: Submit(sign in) is Busy", gb.Now == UI.Login.State.Busy && !gb.PlayAllowed && gb.Line == "SIGNING IN…");
            var gc = new UI.Login();
            gc.Submit(true);
            Check("login: Submit(create) is Busy", gc.Now == UI.Login.State.Busy && gc.Creating && gc.Line == "CREATING ACCOUNT…");
            gc.Ok("pilot@example.com");
            Check("login: Ok is SignedIn", gc.Now == UI.Login.State.SignedIn && gc.PlayAllowed && gc.Email == "pilot@example.com");
            foreach (var (status, reason) in new[] { (401, "WRONG EMAIL OR PASSWORD"), (409, "EMAIL ALREADY REGISTERED"), (400, "PASSWORD TOO SHORT"), (429, "TOO MANY TRIES · wait a moment"), (0, "SITE UNREACHABLE") })
            {
                var gf = new UI.Login();
                gf.Submit(false);
                gf.Fail(status);
                Check($"login: Fail({status}) is Failed · {reason}", gf.Now == UI.Login.State.Failed && gf.Reason == reason && !gf.PlayAllowed);
            }
            var gr = new UI.Login();
            gr.Remembered("pilot@example.com");
            gr.Refused();
            Check("login: Refused is SIGNED OUT · sign in again", gr.Now == UI.Login.State.Failed && gr.Reason == "SIGNED OUT · sign in again" && !gr.PlayAllowed);
            g.SignOut();
            Check("login: SignOut is SignedOut, email gone", g.Now == UI.Login.State.SignedOut && g.Email == "" && !g.PlayAllowed);
            string longName = UI.Login.Shorten("averyveryverylongname@example.com");
            Check("login: a long email is shortened with …", longName.Length <= 26 && longName.EndsWith("…", StringComparison.Ordinal));
            Check("login: a short email is unchanged", UI.Login.Shorten("a@b.c") == "a@b.c");
            // Phase 16: the character select's model (GDD "Character select").
            CharacterRow Row(string name, string body) => new CharacterRow { Token = "t-" + name, Name = name, Body = body, Credits = 10, LastSeenMs = 0 };
            var three = new List<CharacterRow> { Row("Kade", "char.ubc.f"), Row("Tam", "char.player"), Row("Vex", "char.player.f") };
            var ch = new Characters();
            Check("chars: starts Loading, PLAY dark", ch.Now == Characters.State.Loading && !ch.CanPlay);
            ch.Loaded(three);
            Check("chars: Loaded(3) is List, row 0 selected, PLAY lit, stage on row 0's body",
                ch.Now == Characters.State.List && ch.Selected == 0 && ch.CanPlay && ch.StageBody == "char.ubc.f");
            ch.Select(2);
            Check("chars: Select(2) stages row 2's body", ch.Selected == 2 && ch.StageBody == "char.player.f");
            var ce = new Characters();
            ce.Loaded(new List<CharacterRow>());
            Check("chars: Loaded(empty) opens Create, PLAY dark", ce.Now == Characters.State.Create && !ce.CanPlay);
            ch.NewCharacter();
            Check("chars: NewCharacter is Create, stage char.player", ch.Now == Characters.State.Create && ch.StageBody == "char.player");
            ch.SetFemale(true);
            ch.SetVanguard(true);
            Check("chars: F + VANGUARD stages char.ubc.f", ch.StageBody == "char.ubc.f");
            foreach (var (name, ok) in new[] { ("Ka", false), ("Kade", true), ("Kade!", false), (" Kade", false), ("Ka  de", false), ("Abcdefghijklmnop", true), ("Abcdefghijklmnopq", false) })
                Check($"chars: NameOk(\"{name}\") is {ok}", Characters.NameOk(name) == ok);
            ch.SetName("Kade");
            Check("chars: a good name lights CREATE", ch.CanCreate);
            ch.CreateFailed(409, "name taken");
            Check("chars: CreateFailed(409, name taken) is NAME TAKEN, still Create", ch.Reason == "NAME TAKEN" && ch.Now == Characters.State.Create);
            ch.Created(Row("Juno", "char.ubc.f"));
            Check("chars: Created lists and selects the new row, PLAY lit",
                ch.Now == Characters.State.List && ch.Rows.Count == 4 && ch.Rows[ch.Selected].Name == "Juno" && ch.CanPlay);
            ch.NewCharacter();
            ch.Cancel();
            Check("chars: Cancel is List", ch.Now == Characters.State.List);
            Check("chars: NEW lit under five", ch.CanNew);
            ch.NewCharacter();
            ch.Created(Row("Zed", "char.player"));
            Check("chars: NEW dark at five", ch.Rows.Count == 5 && !ch.CanNew);
            var cf = new Characters();
            cf.Fail("COULD NOT LOAD CHARACTERS · retry");
            Check("chars: Fail is Failed, PLAY dark", cf.Now == Characters.State.Failed && !cf.CanPlay && cf.Reason == "COULD NOT LOAD CHARACTERS · retry");
            foreach (var (female, vanguard, id) in new[] { (false, false, "char.player"), (true, false, "char.player.f"), (false, true, "char.ubc"), (true, true, "char.ubc.f") })
                Check($"chars: BodyId/ParseBody round-trip {id}", Characters.BodyId(female, vanguard) == id && Characters.ParseBody(id) == (female, vanguard));
            // Phase 17: the HAIR row (GDD "Faces and hair").
            var hr = new Characters();
            hr.Loaded(new List<CharacterRow>
            {
                new CharacterRow { Token = "t-k", Name = "Kade", Body = "char.ubc.f", Hair = "hair.long" },
                new CharacterRow { Token = "t-t", Name = "Tam", Body = "char.player", Hair = "hair.none" },
            });
            Check("chars: StageHair in List is the selected row's", hr.StageHair == "hair.long");
            hr.Select(1);
            Check("chars: StageHair follows Select", hr.StageHair == "hair.none");
            hr.NewCharacter();
            Check("chars: NewCharacter's hair is the first real style, staged",
                hr.Hair == Characters.HairStyles[1].id && hr.Hair == "hair.buzzed" && hr.StageHair == "hair.buzzed");
            hr.NextHair();
            Check("chars: NextHair steps BUZZED → BUZZED F", hr.Hair == "hair.buzzed_female" && Characters.HairLabel(hr.Hair) == "BUZZED F");
            hr.PrevHair(); hr.PrevHair();
            Check("chars: PrevHair steps back to NONE", hr.Hair == "hair.none" && Characters.HairLabel(hr.Hair) == "NONE");
            hr.PrevHair();
            Check("chars: PrevHair wraps NONE → BEARD", hr.Hair == "hair.beard");
            hr.NextHair();
            Check("chars: NextHair wraps BEARD → NONE", hr.Hair == "hair.none");
            for (int i = 0; i < Characters.HairStyles.Length; i++) hr.NextHair();
            Check("chars: a full lap of NextHair comes home", hr.Hair == "hair.none");
            hr.SetHair("hair.long");
            hr.Cancel();
            Check("chars: Cancel stages the row's hair again", hr.StageHair == "hair.none");
            hr.NewCharacter();
            Check("chars: NewCharacter resets the hair", hr.Hair == "hair.buzzed");
            hr.CreateFailed(400, "bad hair");
            Check("chars: CreateFailed(400, bad hair) is BAD HAIR, still Create", hr.Reason == "BAD HAIR" && hr.Now == Characters.State.Create);
            // Phase 18: edit and delete (GDD "Edit a character").
            var ed = new Characters();
            ed.Loaded(new List<CharacterRow>
            {
                new CharacterRow { Token = "t-k", Name = "Kade", Body = "char.ubc.f", Hair = "hair.long" },
                new CharacterRow { Token = "t-t", Name = "Tam", Body = "char.player", Hair = "hair.none" },
                new CharacterRow { Token = "t-v", Name = "Vex", Body = "char.player.f", Hair = "hair.buns" },
            });
            ed.Edit(0);
            Check("chars: Edit(0) is Create prefilled from row 0, Editing set",
                ed.Now == Characters.State.Create && ed.Editing == ed.Rows[0] && ed.Name == "Kade" && ed.Hair == "hair.long"
                && ed.Female && ed.Vanguard && ed.Selected == 0);
            Check("chars: edit mode stages the row's body and the form's hair", ed.StageBody == "char.ubc.f" && ed.StageHair == "hair.long");
            Check("chars: unchanged edit is not Dirty, SAVE dark, CREATE dark", !ed.Dirty && !ed.CanSave && !ed.CanCreate);
            ed.NextHair();
            Check("chars: a hair change is Dirty, SAVE lit, staged live", ed.Dirty && ed.CanSave && ed.StageHair == "hair.buns");
            ed.PrevHair();
            Check("chars: hair back to the row's is clean again", !ed.Dirty && !ed.CanSave);
            ed.SetName("Ka");
            Check("chars: a bad name is Dirty but SAVE dark", ed.Dirty && !ed.CanSave);
            ed.SetName("Kadence");
            Check("chars: a good new name lights SAVE", ed.CanSave);
            ed.CreateFailed(404, "no such character");
            Check("chars: CreateFailed(404) is NO SUCH CHARACTER, still editing", ed.Reason == "NO SUCH CHARACTER" && ed.Editing != null && ed.Now == Characters.State.Create);
            ed.Saved(new CharacterRow { Token = "t-k", Name = "Kadence", Body = "char.ubc.f", Hair = "hair.buns" });
            Check("chars: Saved replaces the row in place, selected, List, Editing cleared",
                ed.Now == Characters.State.List && ed.Rows.Count == 3 && ed.Selected == 0 && ed.Rows[0].Name == "Kadence"
                && ed.StageHair == "hair.buns" && ed.Editing == null);
            ed.Edit(1);
            ed.Cancel();
            Check("chars: Cancel clears Editing, List", ed.Editing == null && !ed.Deleting && ed.Now == Characters.State.List);
            ed.Edit(1);
            ed.AskDelete();
            Check("chars: AskDelete asks", ed.Deleting && ed.Now == Characters.State.Create);
            ed.KeepIt();
            Check("chars: KeepIt keeps, still editing", !ed.Deleting && ed.Editing != null && ed.Now == Characters.State.Create);
            ed.AskDelete();
            ed.Deleted("t-t");
            Check("chars: Deleted removes the row and selects the next",
                ed.Now == Characters.State.List && ed.Rows.Count == 2 && ed.Rows[ed.Selected].Name == "Vex" && ed.Editing == null && !ed.Deleting);
            ed.Edit(1);
            ed.Deleted("t-v");
            Check("chars: Deleted on the last row selects the previous", ed.Rows.Count == 1 && ed.Selected == 0 && ed.Rows[0].Name == "Kadence");
            ed.Edit(0);
            ed.Deleted("t-k");
            Check("chars: Deleted on the only row opens Create", ed.Rows.Count == 0 && ed.Now == Characters.State.Create && ed.Editing == null && ed.Selected == -1);
            ed.NewCharacter();
            Check("chars: NewCharacter is not edit mode", ed.Editing == null && !ed.CanSave);
            PaletteChecks(Check);
            Check("chars: a hair slot's item is its own asset, armor goes through items.json",
                EntityViews.WornAsset(Defs.Empty, "hair.buns") == "hair.buns" && EntityViews.WornAsset(Defs.Empty, "armor.helmet.scout") == "");
            Check("chars: a player spawn's data splits on the first NUL",
                EntityViews.SplitPlayerData("Kade\0char.ubc.f") == ("Kade", "char.ubc.f") && EntityViews.SplitPlayerData("Tam") == ("Tam", null));
            Check("outward CCW triangle is not inward", !TerrainMesh.FacesInward(verts, new[] { 0, 1, 2 }));
            Check("the same triangle reversed is inward", TerrainMesh.FacesInward(verts, new[] { 0, 2, 1 }));

            // Recovering from death (2026-12-20): the downed screen's rule line and the bag marker.
            Check("death rule: contested names the worn gear and the bag that drops",
                DeathRule.Text(false, new[] { "Pocket Pulser", "Scout Suit" }, 12, 18.04)
                    == "GIVE UP: you keep what you wear (Pocket Pulser, Scout Suit) · your bag drops here (12 items, 18 kg) — anyone can loot it");
            Check("death rule: a safe zone drops nothing", DeathRule.Text(true, new[] { "Pocket Pulser" }, 12, 18).Contains("safe zone — nothing drops"));
            Check("death rule: an empty bag in contested space drops nothing", DeathRule.Text(false, new string[0], 0, 0).Contains("bag is empty, nothing drops"));
            Check("bag marker: the surface distance in metres",
                BagMarker(new Vector3(0, 150, 0), new Vector3(150 * Mathf.Sin(0.56f), 150 * Mathf.Cos(0.56f), 0)) == "YOUR BAG 84 m");
            GD.Print(failed == 0 ? "OVERALL: PASS" : $"OVERALL: FAIL ({failed})");
            return failed == 0 ? 0 : 1;
        }
    }
}
