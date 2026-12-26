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
using System.Linq;
using System.Net.Http;
using System.Text;
using Godot;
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
        private static readonly string[] Said = OS.GetCmdlineUserArgs(); // the engine makes a new list each time, and some are asked every frame
        internal static string Arg(string name)
        {
            string[] argv = Said;
            for (int i = 0; i < argv.Length - 1; i++)
            {
                if (argv[i] == name) return argv[i + 1];
            }
            return null;
        }

        /// <summary>-rigWorn pieces waiting for the local body to attach.</summary>
        private readonly List<(string slot, string asset)> _rigWorn = new List<(string, string)>();
        private string _rigBody;   // -rigBody <asset>: applied once the registry has a body

        private static bool Flag(string name) => Array.IndexOf(Said, name) >= 0;

        /// <summary>
        /// Server URL. C45 requires this to come from config rather than being
        /// compiled in, so -serverUrl or the env var wins over the default.
        /// </summary>
        /// <summary>What the HUD says while there is no world to look at.</summary>
        private string LinkBanner() => _net == null ? "" : _net.State switch
        {
            LinkState.Reconnecting when _serverNotice?.StartsWith("Restarting") == true => "THE SERVER IS RESTARTING — reconnecting…",
            LinkState.Failed => $"CONNECTION FAILED: {_serverUrl} — {_net.LastError}",
            LinkState.Reconnecting => $"RECONNECTING to {_serverUrl}… ({_net.LastError})",
            LinkState.Joined => "JOINED — loading the world…",
            _ => $"CONNECTING to {_serverUrl}…",
        };

        // The last line the server itself said (a chat event from entity 0:
        // PROTOCOL 0x0011) and when. Kept through the reconnect it announces,
        // which ends in a new terrain frame.
        private string _serverNotice;
        private double _serverNoticeAt;

        /// <summary>The restart countdown, while it is fresh: the server repeats it every 10 s.</summary>
        private bool ServerNoticeUp => _serverNotice != null && _net?.State == LinkState.Joined && Clock.Now - _serverNoticeAt < 12;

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
        private const string PublicServerUrl = "wss://api.sunwarddivide.com/ws";
        private string _serverUrl;

        private const string ConfigPath = "user://sa.cfg";

        // Local playtests can enter a character directly while keeping the roster
        // available. Never read or replace the launcher identity in this mode.
        private static Dictionary<string,string> localIdentity;
        private static void BeginLocalIdentity()
        {
            if (!Flag("-localSession")) return;
            if (!Uri.TryCreate(ResolveServerUrl(), UriKind.Absolute, out var url) || !url.IsLoopback)
                throw new InvalidOperationException("Local playtest sessions require a loopback server.");
            localIdentity = new Dictionary<string,string>();
            foreach (string key in new[] { "session", "token" })
            {
                string variable = "SA_LOCAL_" + key.ToUpperInvariant();
                localIdentity[key] = System.Environment.GetEnvironmentVariable(variable) ?? "";
                System.Environment.SetEnvironmentVariable(variable,null);
            }
        }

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
            if (localIdentity != null) return localIdentity.GetValueOrDefault(key,"");
            var cf = new ConfigFile();
            cf.Load(ConfigPath); // a missing file is an empty config
            return (string)cf.GetValue("identity", key, "");
        }

        private static void SaveIdentity(string key, string value)
        {
            if (localIdentity != null) { localIdentity[key] = value; return; }
            var cf = new ConfigFile();
            cf.Load(ConfigPath);
            cf.SetValue("identity", key, value);
            cf.Save(ConfigPath);
            // Nobody else on this computer may read it. Windows keeps the folder to its user already.
            if (!OperatingSystem.IsWindows())
                try { System.IO.File.SetUnixFileMode(ProjectSettings.GlobalizePath(ConfigPath), System.IO.UnixFileMode.UserRead | System.IO.UnixFileMode.UserWrite); }
                catch (Exception e) when (e is System.IO.IOException or UnauthorizedAccessException) { }
        }

        /// <summary>Signed out (session, email and token) or the session died (session and token).</summary>
        private static void ClearIdentity(params string[] keys)
        {
            if (localIdentity != null)
            {
                foreach (string key in keys) localIdentity.Remove(key);
                return;
            }
            var cf = new ConfigFile();
            if (cf.Load(ConfigPath) != Error.Ok) return;
            foreach (string key in keys)
                if (cf.HasSectionKey("identity", key)) cf.EraseSectionKey("identity", key);
            cf.Save(ConfigPath);
        }

        // ---- state ----------------------------------------------------------

        private NetClient _net;
        private Predictor _predictor;
        private FpsController _fps;
        private SnapshotTimeline _timeline;
        private readonly SnapshotTable _told = new();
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
        private AudioEffectRecord _record; // -recordAudio <file.wav>: what the speakers get, saved on exit (works headless)
        private float _stepDist;
        private int _stepN;

        private readonly Gunplay _gunplay = new();
        private double _sprintHoldUntil;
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

        /// <summary>A vehicle's row in the defs, null before they came or for anything else.</summary>
        private VehicleDef VehicleOf(uint id) =>
            _views.TryGet(id, out var v) && (v.Type == EntityType.Vehicle || v.Type == EntityType.Ship) ? _views.Defs.Vehicle(v.Label) : null;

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
        private MarketView _marketView;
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
        private EquipmentLocker _locker;
        private LootView _lootView;
        private bool CounterOpen => _interact.ShopOpen || _benchView.Open || _lootView.Open;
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
        private readonly List<(string, int, int, bool, bool, string)> _framesScratch = new List<(string, int, int, bool, bool, string)>();

        private bool ModalOpen => _locker != null || _lootView?.Open == true ||
            (_marketView?.Open ?? false) || (_shopView?.Open ?? false) || (_bagsView?.Open ?? false) ||
            (_sheetView?.Open ?? false) ||
            (_journalView?.Open ?? false) || (_partyView?.Open ?? false) ||
            (_skillsView?.Open ?? false) || (_gameMenu?.Open ?? false) ||
            (_benchView?.Open ?? false) || (_settingsView?.Open ?? false) ||
            (_chestView?.Open ?? false) || (_deliverView?.Open ?? false) || (_controlsView?.Open ?? false) || (_emoteView?.Open ?? false) || (_leaveView?.Open ?? false) || Phase33Open || Phase32Open || WarPanelOpen;

        private TerrainField _terrain;
        private Sim.Collider[] _colliders = Array.Empty<Sim.Collider>();
        /// <summary>What a vehicle is drawn standing on: the colliders and the props, as they are now.</summary>
        private readonly Sim.Collider[][] _floors = { Array.Empty<Sim.Collider>(), Array.Empty<Sim.Collider>() };
        private MeshInstance3D _planet;
        private double _noticeUntil;

        // One material for everything with geometry: terrain, bodies, props
        // and the viewmodel all carry their colour in the vertex stream.
        // Godot's standard material reads it; no custom shader needed.
        private StandardMaterial3D _material;

        private ushort _seq;
        private ushort _acked; // the last input the newest snapshot has run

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
        private bool _boardCheck, _orbitalDeployed;
        private double _elapsed;

        /// <summary>
        /// The launcher's update marker (docs/GDD.md "Launcher"): SA_UPDATE_MARKER
        /// names a file the launcher writes the downloaded version into while
        /// the game runs. Polled every few seconds; "" until it appears.
        /// </summary>
        private static readonly string UpdateMarker = System.Environment.GetEnvironmentVariable("SA_UPDATE_MARKER");
        private string _updateReady = "";
        private double _nextMarkerCheck;

        /// <summary>The marker's version, "" while there is none.</summary>
        private static string ReadMarker()
        {
            try { return System.IO.File.Exists(UpdateMarker) ? System.IO.File.ReadAllText(UpdateMarker).Trim() : ""; }
            catch (Exception) { return ""; }
        }

        /// <summary>The exit code that hands the player back to the launcher's window (SIGN OUT, a dead session, no session).</summary>
        private const int HandBack = 64;

        /// <summary>
        /// What build this is, top-right on the HUD and in a bug report: the
        /// release number the launcher passes (SA_BUILD_VERSION, set when
        /// installed: `v1.0.57`), `dev` otherwise, plus the commit the SDK
        /// stamps into the assembly.
        /// </summary>
        private static string BuildLabel => System.Environment.GetEnvironmentVariable("SA_BUILD_VERSION") is { Length: > 0 } v ? $"v{v}{Sha}" : $"dev{Sha}";

        /// <summary>" · abc1234" from the commit the SDK stamps into the assembly, or "".</summary>
        private static readonly string Sha = ((System.Reflection.AssemblyInformationalVersionAttribute)Attribute.GetCustomAttribute(
            typeof(Boot).Assembly, typeof(System.Reflection.AssemblyInformationalVersionAttribute)))?.InformationalVersion is { } info
            && info.IndexOf('+') is int plus and >= 0 && info.Length >= plus + 8 ? $" · {info.Substring(plus + 1, 7)}" : "";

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

        /// <summary>A guest's name; -rigName tells two rigs on one machine apart.</summary>
        private static string PlayerName => Arg("-rigName") ?? System.Environment.MachineName ?? "player";

        private void Connect(string token)
        {
            BeginStartup();
            var url = _serverUrl;
            if (Flag("-stationReplay")) url += (url.Contains("?") ? "&" : "?") + "replay=1";
            _net.Connect(TravelUrl(url), PlayerName, token);
        }

        // ---- the account calls the select makes (GDD "Character select") ------

        /// <summary>Characters, logout; each call carries its own 5 s budget.</summary>
        private static readonly System.Net.Http.HttpClient AccountHttp = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(10) };
        private const int AccountBudgetMs = 5000;

        /// <summary>
        /// The site behind a game URL: `wss://host/ws` → `https://host`,
        /// `ws://host:port/ws` → `http://host:port`. Null if it does not parse.
        /// The launcher derives its site the same way (client/launcher Models.cs).
        /// </summary>
        public static string SiteUrl(string gameUrl)
        {
            if (!Uri.TryCreate(gameUrl, UriKind.Absolute, out Uri u)) return null;
            string scheme = u.Scheme switch { "wss" => "https", "ws" => "http", _ => u.Scheme };
            return $"{scheme}://{u.Authority}";
        }

        /// <summary>The name players see; project.godot's config/name stays, it names user://.</summary>
        private const string GameTitle = "Sunward Divide";

        /// <summary>
        /// The game's window: titled, the project's canvas size clamped to the
        /// screen, centred, resizable. A CLI --resolution (rig shots) is kept
        /// as given; the saved display mode is applied after this
        /// (ApplySettings) for a player's run.
        /// </summary>
        private void OpenGameWindow()
        {
            Window w = GetWindow();
            w.Title = GameTitle;
            if (Array.IndexOf(OS.GetCmdlineArgs(), "--resolution") < 0)
            {
                Rect2I usable = DisplayServer.ScreenGetUsableRect(w.CurrentScreen);
                var size = new Vector2I(Math.Min(w.Size.X, usable.Size.X), Math.Min(w.Size.Y, usable.Size.Y));
                w.Position = usable.Position + (usable.Size - size) / 2;
                w.Size = size;
            }
            GD.Print($"window: game {w.Size.X}x{w.Size.Y} at {w.Position.X},{w.Position.Y}");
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

        /// <summary>SIGN OUT: end the session on the server (best effort), forget it here.</summary>
        private void SignOut()
        {
            string session = Identity("session");
            string site = SiteUrl(_serverUrl);
            if (session != "" && site != null) _ = Logout(site, session);
            ClearIdentity("session", "email", "token");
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

        // ---- the character select (GDD "Character select", Phase 16) ----------

        private Characters _chars;
        private CharactersView _charsView;
        private CanvasLayer _charsLayer;
        private CharacterStage _stage;
        private string _stageBody, _stageHair, _stageSkin, _stageSuit;
        private bool _selectUp;
        private bool _createBusy;
        /// <summary>The session came from the select: a 1008 or 4001 before the first snapshot returns there.</summary>
        private bool _selectBorn;
        /// <summary>The line the next loaded select shows (#216), "" for none, and the row it is about.</summary>
        private string _selectNotice = "", _selectNoticeToken;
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
            if (!fake) BeginStartup();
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
            _charsView.OnStageZoom = delta => _stage?.Zoom(delta);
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
            if (_startup != null)
            {
                if (_chars.Now == Characters.State.Loading) _startup.ShowStage("Loading characters…",0);
                else EndStartup();
            }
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

        /// <summary>
        /// The select gone, the launcher's window back (a dead session, SIGN
        /// OUT): the game exits HandBack (64) and the launcher, waiting on
        /// it, re-reads sa.cfg and shows itself.
        /// </summary>
        private void BackToLauncher()
        {
            CloseSelect();
            GD.Print($"select: back to the launcher (exit {HandBack})");
            GetTree().Quit(HandBack);
        }

        /// <summary>
        /// A 401 anywhere in the select: the session and token cleared, the
        /// email kept -- the launcher reads an email without a session as
        /// this, shows `SIGNED OUT · sign in again` and then forgets it.
        /// </summary>
        private void SessionRefused()
        {
            GD.Print("select: session refused, signed out");
            ClearIdentity("session", "token");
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
            var chars = _chars = new Characters { Notice = _selectNotice, SelectToken = _selectNoticeToken ?? Identity("token") };
            _selectNotice = "";
            _selectNoticeToken = null;
            try
            {
                string site = SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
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
                string site = SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string json = new Newtonsoft.Json.Linq.JObject
                {
                    ["name"] = chars.Name,
                    ["body"] = chars.StageBody,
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
                PlaySelected();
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
                string site = SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
                string json = new Newtonsoft.Json.Linq.JObject
                {
                    ["name"] = chars.Name,
                    ["hair"] = chars.Hair,
                    ["skin"] = chars.Skin,
                    ["suit"] = chars.Suit,
                    ["build"] = chars.StageBody,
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
                string site = SiteUrl(_serverUrl) ?? throw new FormatException(_serverUrl);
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
            SelfBody = string.IsNullOrEmpty(row.Body) ? "char.player" : BodyBuild.PlayerId(row.Body);
            _viewModel.SetBody(SelfBody);
            _character.Body = SelfBody;
            _character.Name = row.Name ?? "";
            _character.Skin = row.Skin;
            _character.Suit = row.Suit;
            _character.Hair = row.Hair ?? "";
            _viewModel.Wear("skin", _character.Skin);
            _viewModel.Wear("suit", _character.Suit);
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
        /// the dead token forever, so the client is replaced. A 4001 at join
        /// (#216: the character is still in the world on another connection,
        /// e.g. for up to 10 s after a crash) does the same and says so; the
        /// player presses PLAY again, nothing retries by itself. A 4001 on a
        /// session that was already in (a snapshot, or the private station
        /// up) is our own dead socket still holding the seat: the pump keeps
        /// reconnecting and lands once the server drops it.
        /// </summary>
        private bool CharacterRefused()
        {
            if (!_selectBorn || _gotSnapshot) return false;
            int code = _net.LastCloseCode;
            bool seated = code == CloseCode.AlreadyPlaying && privateStation == null;
            if (code != CloseCode.Refused && !seated) return false;
            GD.Print($"select: the server refused the character ({code}), back to the select");
            _selectBorn = false;
            EndWaiting(play: false);
            _net.Dispose();
            _net = new NetClient();
            _selectNotice = seated ? Characters.AlreadyPlaying : "";
            _selectNoticeToken = seated ? Identity("token") : null;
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
                    string body = Arg("-uiBody") ?? BodyBuild.Balanced(true).Id;
                    _chars.SetFemale(BodyBuild.Asset(body).EndsWith(".f", StringComparison.Ordinal));
                    var build = BodyBuild.Parse(BodyBuild.PlayerId(body));
                    if (build != default) _chars.SetBuild(build);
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
                case "waiting": FakeWaiting(rows[0]); break;   // in the login line, -uiQueue <json>
                case "empty": _chars.Loaded(new List<CharacterRow>()); break;
                case "loading": break;
                case "failed": _chars.Fail(LoadFailed); break;
                case "playing":   // #216: back from a PLAY of Tam closed 4001
                    _chars.Notice = Characters.AlreadyPlaying;
                    _chars.SelectToken = "fake-tam";
                    _chars.Loaded(rows);
                    break;
                default: GD.PushError($"-uiChars: unknown state {state}"); break;
            }
            GD.Print($"select: faked {_chars?.Now}");
        }

        // ---- lifecycle ------------------------------------------------------

        public override void _Ready()
        {
            if (Flag("-copperReview") && Arg("-artDir") != null)
            {
                SetProcess(false);
                SetProcessInput(false);
                SetProcessUnhandledInput(false);
                AddChild(new CopperReview());
                return;
            }
            _boardCheck = Flag("-stationBoardCheck");
            string q = Arg("-quitAfter");
            if (q != null) _quitAfter = double.Parse(q, CultureInfo.InvariantCulture);

            GD.Print($"boot: godot {Engine.GetVersionInfo()["string"]} " +
                     $"dotnet {RuntimeInformation.FrameworkDescription} " +
                     $"display {DisplayServer.GetName()} window {DisplayServer.WindowGetSize().X}x{DisplayServer.WindowGetSize().Y} at {DisplayServer.WindowGetPosition().X},{DisplayServer.WindowGetPosition().Y}");

            if (Arg("-recordAudio") != null)
            {
                Sfx.BuildBuses(); // the limiter first, so the file has what the speakers get
                _record = new AudioEffectRecord { Format = AudioStreamWav.FormatEnum.Format16Bits };
                AudioServer.AddBusEffect(0, _record);
                _record.SetRecordingActive(true);
            }

            if ((Arg("-orbitalCapture") ?? Arg("-systemCapture")) is string folder)
            {
                SetProcess(false);
                SetProcessInput(false);
                SetProcessUnhandledInput(false);
                AddChild(Arg("-systemCapture") == null ? new OrbitalReview { Folder = folder } : new SystemReview { Folder = folder });
                return;
            }

            if (Arg("-shuttleCapture") is string shots)
            {
                SetProcess(false);
                SetProcessInput(false);
                SetProcessUnhandledInput(false);
                string craft = Arg("-shuttle") ?? "ship.shuttle";
                AddChild(craft.StartsWith("ship.scout") ? new ScoutReview { Folder = shots, Asset = craft }
                    : craft.StartsWith("ship.lift") || craft.StartsWith("ship.carrier") ? new FreighterReview { Folder = shots, Asset = craft }
                    : new ShuttleReview { Folder = shots, Asset = craft });
                return;
            }

            if (Flag("-station"))
            {
                SetProcess(false);
                SetProcessInput(false);
                SetProcessUnhandledInput(false);
                if (DisplayServer.GetName() != "headless") OpenGameWindow();
                AddChild(new Station {
                    Sound = new Sfx(this, AssetRegistry.ResolveArtRoot()),
                    StartAtGate = Flag("-skipGate"), StartInShuttle = Flag("-shuttle"), StartInRange = Flag("-range"),
                    StartInFabrication = Flag("-fabrication"), StartInSalvage = Flag("-salvage"),
                    LogWalk = Flag("-stationLog"), Check = Flag("-stationCheck"), Capture = Arg("-stationCapture") });
                return;
            }

            if (Arg("-landReview") != null)
            {
                AddChild(new LandReview());
                SetProcess(false);
                return;
            }

            if (Flag("-selftest"))
            {
                GetTree().Quit(SelfTest());
                SetProcess(false); // Quit lands after this frame; no HUD was built for RunFrame to draw
                return;
            }

            BeginLocalIdentity();
            // A player's run comes from the launcher (GDD "Launcher") with the
            // session already in sa.cfg, and opens on the character select.
            // No session: nothing to select with, so back to the launcher
            // before a window or a model loads.
            if (!SkipsSelect && Arg("-uiChars") == null && Identity("session") == "")
            {
                GD.Print($"boot: no session: sign in with the launcher, or pass -token (exit {HandBack})");
                GetTree().Quit(HandBack);
                SetProcess(false);
                return;
            }
            OpenGameWindow();

            _material = new StandardMaterial3D
            {
                VertexColorUseAsAlbedo = true, VertexColorIsSrgb = true,
                Roughness = 1f,
                Metallic = 0f,
                SpecularMode = BaseMaterial3D.SpecularModeEnum.Disabled,
            };

            // Far enough that the whole planet reads as a planet from any
            // altitude a flight reaches, up to the border at 2,850 m.
            _camera = new Camera3D { Name = "Eye", Near = 0.05f, Far = 10000f, Fov = 60f };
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
            Look.Sun(_sun);
            _sun.LightCullMask &= ~VmLayer; // the rig has its own light
            AddChild(_sun);
            _sun.LookAtFromPosition(Vector3.Zero, new Vector3(-0.527f, -0.574f, 0.627f), Vector3.Up);

            // A light that follows the eye and reaches ONLY the rig (cull
            // mask). Ambient is low now that the sky is space, so a weapon
            // lit by the sun alone is a black cutout whenever you face away
            // from it. An omni, not a directional: a second DirectionalLight3D
            // never lit anything under gl_compatibility, still the fallback.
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
            AddChild(_scenery);
            _structures = new Structures(_scenery, _material, _assets);
            _rocks = new Rocks(_scenery, _assets);
            _viewModel = new ViewModel(_camera, _material, VmLayer, this, _assets);
            _viewModel.ArmsVisible = false; // until the world is up
            _fx = new CombatFx(this);
            _sfx = new Sfx(this, _assets.Root) { Ear = () => _camera.GlobalPosition };
            _views.Sound = _sfx;
            _views.Sfx = _sfx;
            Styles.Sound = name => _sfx.Play(name);
            _hud = new Hud();
            _character = new Character();
            _interact = new Interaction(_views, _character);
            VehiclesReady(); // Boot.Vehicles.cs

            _ui = new UiRoot(this);
            _hudView = new HudView(_ui.Root) { Side = SideOf };
            _combatFeed = new CombatFeed(_ui.Root);
            _map = new MapView(_ui.Root);
            _icons = new Icons(_assets.Root);
            GarageReady(); // Boot.Vehicles.cs
            _shopView = new ShopView(_ui.Root, _character, _interact, _icons, NextCmdSeq, b => _net.Send(b));
            _marketView = new MarketView(_ui.Root,_character,_interact,_icons,NextCmdSeq,b => _net.Send(b));
            _shopView.OpenMarket = () => {
                CloseLocker();
                _shopView.Show(false);
                _marketView.Enter();
            };
            _benchView = new BenchView(_ui.Root, _character, _skills, _icons, NextCmdSeq, b => _net.Send(b)) { Table = s => _views.OrderAt(s) };
            _emoteView = new EmoteView(_ui.Root, SendEmote);
            _lootView = new LootView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b));
            _chestView = new ChestView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b));
            _deliverView = new DeliverView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b));
            _hotbar = new Hotbar();
            _hotbar.Load();
            _chestView.OpenLocker = () => { if (_locker == null) ToggleLocker(false); };
            _hotbarView = new HotbarView(_ui.Root, _hotbar, _character, _icons);
            _chatView = new ChatView(_ui.Root, SendChat) { Closed = () => _chat.Open = false };
            _bagsView = new BackpackView(_ui.Root, _character, _icons, NextCmdSeq, b => _net.Send(b), _interact, _skills);
            _sheetView = new CharacterView(_ui.Root, _character, _skills, _icons, _assets, NextCmdSeq, b => _net.Send(b));
            _sheetView.SelfLabel = () => _views.LabelOf(_net.EntityId);
            _promptView = new PromptView(_ui.Root);
            _journalView = new JournalView(_ui.Root, _missionLog, _partyState, NextCmdSeq, b => _net.Send(b));
            _journalView.Carried = _character.Count;
            _journalView.PinName = () => _map.Pin?.Name;
            _journalView.TogglePin = name =>
            {
                foreach (var stop in HavenStops())
                    if (stop.Name == name) { _map.TogglePin(stop); break; }
            };
            _journalView.HuntAction = () => Haven.PestAction(_character, !Flag("-uiNoMarkers"));
            _partyView = new PartyView(_ui.Root, _partyState, () => _character.Defs?.Places, NearbyPlayers, NextCmdSeq, b => _net.Send(b));
            _partyFrames = new PartyFrames(_ui.Root);
            _skillsView = new SkillsView(_ui.Root, _skills, _character);
            _skillsView.RefreshTab = () => { if (_locker?.InSkills == true) _locker.Refresh(); };
            _skillsView.OpenRecipe = recipe => {
                CloseAllPanels();
                _handbook.SelectRecipe(recipe);
                ToggleLocker(false);
                _locker.Handbook();
            };
            _marketView.Skills = _skills;
            _marketView.Plan = _skillsView.OpenRecipe;
            _skillsFeed = new SkillsFeed(_ui.Root);
            Phase31Init(); // Boot.Phase31.cs: the downed screen, security tag, plates, the cone's downed prompt
            Phase33Init(); // Boot.Phase33.cs: the machine panel, the recipe tree
            Phase32Init(); // Boot.Phase32.cs: the gunsmith, fitted attachments on every gun
            // Input tests change and reload preferences. Keep the player profile untouched.
            if (Rigged && (Flag("-uiMenuCheck") || Arg("-uiRebind") != null))
                Settings.ConfigPath = $"user://menu-test-{Guid.NewGuid():N}.cfg";
            _settings = new Settings();
            _settings.Load();
            // Keep the same menus available above either world viewport.
            var menus = new Control { Name = "Menus", MouseFilter = Control.MouseFilterEnum.Ignore };
            _ui.Root.AddSibling(menus);
            menus.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            _settingsView = new SettingsView(menus, _settings, ApplySettings);
            Binds.Load();
            _controlsView = new ControlsView(menus);
            _settingsView.Back = _controlsView.Back = ToggleGameMenu;
            _gameMenu = new GameMenuView(menus, () => Leave(() => GetTree().Quit(0)), () => _settingsView.Show(true), () => Leave(LeaveToSelect), CanLeaveToSelect, () => _controlsView.Show(true));
            _leaveView = new LeaveView(menus);
            GetTree().AutoAcceptQuit = false; // Boot.Leaving.cs
            // The rig fixes its own window (--resolution, headless shots), so
            // the saved display mode is for a player's session only.
            if (!Rigged) ApplySettings();
            else ApplyInterface();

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
            string fakeChars = Arg("-uiChars");
            if (fakeChars != null)
            {
                FakeChars(fakeChars);
                if (Flag("-uiPortrait")) _stage?.Zoom(1f);
            }
            else if (SkipsSelect)
            {
                Connect(RigToken());
                Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
            }
            else OpenSelect(fake: false);

            // -uiShot <path>: save a screenshot once the world settles, the
            // review artifact for C60 (test/out/ui/) and the only eyes a
            // headless agent has.
            if (Arg("-rigFerry") is string ferryShots) _ = RigFerry(ferryShots).ContinueWith(t => GD.PrintErr($"ferry: {t.Exception}"), System.Threading.Tasks.TaskContinuationOptions.OnlyOnFaulted); // Shuttle.cs
            if (Arg("-cityViews") is string cityViews) _ = RigCityViews(cityViews, Arg("-cityShots")).ContinueWith(t => GD.PrintErr($"city views: {t.Exception}"), System.Threading.Tasks.TaskContinuationOptions.OnlyOnFaulted); // CityViews.cs
            if (Arg("-rigScout") is string scoutShots) _ = RigScout(scoutShots).ContinueWith(t => GD.PrintErr($"scout: {t.Exception}"), System.Threading.Tasks.TaskContinuationOptions.OnlyOnFaulted); // Scout.cs
            if (Arg("-rigTravel") is string outside) _ = RigTravel(double.Parse(outside, CultureInfo.InvariantCulture)).ContinueWith(t => GD.PrintErr($"travel: {t.Exception}"), System.Threading.Tasks.TaskContinuationOptions.OnlyOnFaulted); // Travel.cs
            string shot = Arg("-uiShot");
            if (shot != null && fakeChars != null) _ = SaveSelectShot(shot);
            else if (shot != null) _ = SaveUiShot(shot);
        }

        public override void _ExitTree()
        {
            _net?.Dispose();
            _record?.GetRecording()?.SaveToWav(Arg("-recordAudio"));
            Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
            if (!AssetRegistry.FinishReading(5000)) GD.Print("quit: still reading a model");
            _warMap?.Finish();
            if (!WorldFiles.Finish(5000) || !Land.Finish(5000)) GD.Print("quit: still at work on the land");
            // The self-test leaves at the worst moment: much garbage just found, none of it cleaned up.
            if (Flag("-selftest")) GC.Collect(2, GCCollectionMode.Forced, true);
            OneBody.Free();
            AssetRegistry.FreeFirsts();
            StopCollecting();
        }

        /// <summary>
        /// The last thing before the engine takes its C# side down (#362). An object that
        /// was collected but not finalized yet is one the engine does not dispose of; its
        /// finalizer then calls into a language that is gone, and the process aborts.
        /// So: no collection from here on, and the finalizers already waiting run now.
        /// Not for ever, should one of them wait for this thread.
        /// </summary>
        private static void StopCollecting()
        {
            try { GC.TryStartNoGCRegion(32 << 20); }
            catch (Exception e) when (e is InvalidOperationException or ArgumentOutOfRangeException) { GD.Print($"quit: {e.Message}"); }
            if (!System.Threading.Tasks.Task.Run(GC.WaitForPendingFinalizers).Wait(2000)) GD.Print("quit: finalizers still running");
        }

        /// <summary>A bind waiting for its key takes the next press before the GUI or the game sees it.</summary>
        public override void _Input(InputEvent e)
        {
            if (_controlsView?.Listening != null && e is InputEventKey k && k.Pressed && !k.Echo)
            {
                _controlsView.Capture(k.PhysicalKeycode == Key.None ? k.Keycode : k.PhysicalKeycode);
                GetViewport().SetInputAsHandled();
            }
            else if (privateStation != null && !privateStation.Descending &&
                e is InputEventKey { Pressed: true, Echo: false } key &&
                (key.PhysicalKeycode == Key.Escape || key.Keycode == Key.Escape))
            {
                privateStation.Escape();
                GetViewport().SetInputAsHandled();
            }
        }

        public override void _UnhandledInput(InputEvent e) => _input.Feed(e);

        public override void _Process(double delta)
        {
            if (UpdateMarker != null && _updateReady == "" && Clock.Now > _nextMarkerCheck)
            {
                _nextMarkerCheck = Clock.Now + 5;
                _updateReady = ReadMarker();
            }
            // Godot .NET reports an unhandled exception and keeps running, which
            // is the same lie Unity's batchmode told: a headless run would log
            // the error and still exit 0. Under -quitAfter the exit code is the
            // verdict, so the first exception ends the run with a non-zero one.
            try
            {
                Clock.Dt = delta;
                Clock.NextFrame();
                if (_selectUp)
                {
                    _elapsed += delta;
                    if (_quitAfter >= 0 && _elapsed >= _quitAfter) GetTree().Quit(0);
                    else SelectFrame(delta);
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

        // Where the code's time goes, longest first, for framestats.
        private readonly Dictionary<string, double> _lap = new();
        private ulong _lapAt;
        private readonly Dictionary<string, ulong> _lapNow = new(); // this frame's, for Boot.Perf.cs
        private void Lap(string what)
        {
            ulong now = Time.GetTicksUsec();
            if (what != null) _lap[what] = _lap.GetValueOrDefault(what) * .95 + (now - _lapAt) * .05 / 1000;
            if (what != null) _lapNow[what] = now - _lapAt;
            _lapAt = now;
        }
        private string _laps => string.Join(", ", System.Linq.Enumerable.Select(System.Linq.Enumerable.Take(System.Linq.Enumerable.OrderByDescending(_lap, l => l.Value), 6), l => $"{l.Key} {l.Value:F1}"));

        private void RunFrame(double delta)
        {
            _elapsed += delta;
            if (_quitAfter >= 0 && _elapsed >= _quitAfter)
            {
                GD.Print($"boot: quitting after {_elapsed:F1}s");
                GetTree().Quit(Flag("-stationSessionCheck") ? 1 : 0);
                return;
            }

            Lap(null);
            DrainNetwork();
            Lap("network");
            TravelFrame();
            LandFrame();
            Lap("land");
            if (CharacterRefused()) { CloseStation(); return; }
            if (SentAway() || WaitingInLine(delta)) return;
            if (WaitingForWorld()) return;
            if (privateStation?.Descending == true)
            {
                if (!FinishLanding(delta)) return;
                CloseStation();
                return;
            }
            if (privateStation != null)
            {
                privateStation.SyncMenu();
                if (Godot.Input.IsKeyPressed(Key.F10) && !StationMenuOpen)
                {
                    CloseStation();
                    if (CanLeaveToSelect()) LeaveToSelect();
                    else GetTree().Quit();
                }
                return;
            }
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
                if (_treeView?.Open == true) _treeView.Show(false);
                else if (_locker?.Inspecting == true || _locker?.InSection == true) _locker.Show(false);
                else ToggleGameMenu();
            }
            LeavingFrame(); // Boot.Leaving.cs
            _input.Muted |= _marketView.Open || _gameMenu.Open || _settingsView.Open || _controlsView.Open || _leaveView.Open
                || _shopView.Editing || (_locker != null && GetViewport().GuiGetFocusOwner() is LineEdit);
            if (_input.Pressed(Key.F3)) _hud.DebugOpen = !_hud.DebugOpen;
            if (_input.Pressed(Binds.Of("map"))) _map.Toggle();
            LampKey(); // Lamps.cs
            // R reloads when a gun is worn; the server would refuse otherwise,
            // and a refusal for pressing R with empty hands is noise.
            // Tab swaps the hand between the gun and the melee weapon (when
            // both are worn). The server answers with `equipped`; flipping
            // here too means the swap shows on the frame the key went down.
            if (!Piloting && _input.Pressed(Binds.Of("swap")) && _character.Primary != "" && _character.Melee != "")
            {
                _character.WieldMelee = !_character.WieldMelee;
                _net.Send(Character.WieldCmd(NextCmdSeq(), _character.WieldMelee));
            }
            ReturnKeys(); // Boot.War.cs
            ShipKeys(); // ShipControls.cs
            if (!Piloting && _input.Pressed(Binds.Of("reload")) && !_selfDowned && _character.Held == _character.Primary && _character.Defs.Item(_character.Primary)?.Weapon != null && !SwimsInstead("reload"))
            {
                _net.Send(Character.ReloadCmd(NextCmdSeq()));
                // Cosmetic and local, like the muzzle flash: the arms time
                // themselves to the weapon's reload_time.
                double rt = Phase32ReloadPressed(); // Phase 32: the folded reload_time, shots held until it ends
                _viewModel.Reload(rt > 0 ? rt : 2.0);
                _sfx.Reload(rt > 0 ? rt : 2.0, _character.Defs.HoldSuffix(_character.Primary) == "_pistol");
            }
            // Phase 13: 1–5 Q E T Z X fire the hotbar; Shift picks the second
            // row (Shift is also sprint — a hotkey while sprinting fires the
            // shift row, which is what a modifier means).
            _hotbarView.Shift = (Hotbar.ShiftRow && _input.Held(Binds.Of("sprint"))) || _rigShift;
            foreach (Key k in Hotbar.Keys) // a pilot's keys fly, and the gestures are numbered
                if (!Piloting && !_emoteView.Open && _input.Pressed(k)) FireHotbar(Hotbar.SlotFor(k, _hotbarView.Shift));
            if (_input.Pressed(Binds.Of("bags")))
            {
                if (_skillsView.Open) _skillsView.Show(false);
                ToggleLocker(false);
            }
            if (_input.Pressed(Binds.Of("journal")))
            {
                if (_journalView.Open) _journalView.Show(false);
                else OpenJournal();
            }
            if (_input.Pressed(Binds.Of("emote")) && _seat == 0 && !_selfDowned && !_hud.Dead)
            {
                bool list = !_emoteView.Open;
                CloseAllPanels();
                _emoteView.Show(list);
            }
            if (_input.Pressed(Binds.Of("party")))
            {
                bool open = !_partyView.Open;
                _partyView.Show(open);
                if (open) _journalView.Show(false);
            }
            if (_input.Pressed(Binds.Of("skills"))) ToggleSkills();
            if (!Piloting && _input.Pressed(Binds.Of("gunsmith"))) ToggleGunsmith(); // Phase 32

            // The map and the panels want the pointer. Movement keeps working
            // under either.
            bool wantsCursor = _map.Open || ModalOpen || Returning;
            if (wantsCursor && Godot.Input.MouseMode == Godot.Input.MouseModeEnum.Captured)
                Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
            else if (!wantsCursor && Godot.Input.MouseMode != Godot.Input.MouseModeEnum.Captured)
                Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
            // The pilot's mouse steers the ship, never the view (GDD:
            // hull-fixed camera). Accumulate the raw delta for SendTick.
            bool captured = Godot.Input.MouseMode == Godot.Input.MouseModeEnum.Captured;
            TurnFrame();
            MoveOrigin(Frame.OriginFor(Frame.Where(_camera.GlobalPosition)));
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
            // A passenger of a ship looks about in its cabin. At a border the
            // ship is unknown for a moment: the cabin stays as it was.
            if (_seat <= 1 || SeatKind == EntityType.Vehicle) _fps.Ride(null, Frame.Way(upPos.Normalized()));
            else if (SeatKind == EntityType.Ship && _views.TryGet(_seatVehicle, out EntityView cabin) && cabin.Root != null)
                _fps.Ride(cabin.Root.GlobalBasis, Frame.Way(upPos.Normalized()));
            _fps.RecoilEnabled = _seat == 0;
            // On a station's deck the view is level with its floor and walls: at the far end
            // of a pier (docs/WORLDS.md "Stations") the planet's own up leans 4 degrees from theirs.
            _fps.Level = _seat == 0 && _terrain.At(upPos).Deck is { } under ? Frame.Way(under.Up) : null;
            LocalInput li = _fps.Sample(upPos.Normalized(), state.Facing);
            RigInput(ref li);
            MovesInput(ref li);
            GunplayInput(ref li, captured);
            EmoteInput(ref li);
            DragInput(ref li);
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
            Lap("own steps");
            _predictor.Smooth.Advance(alpha, delta);
            _rover.Smooth.Advance(alpha, delta);
            _ship.Smooth.Advance(alpha, delta);

            // Look-at targeting, then E. The shop swallows E so closing it
            // does not immediately reopen it on the same key press.
            if (_seat == 0)
            {
                Vector3 eye = Frame.Draw(state.Pos);
                float eyeHeight = (float)Sim.Move.Eye(state);   // the server measures from there
                eye += Frame.Up(eye) * eyeHeight;
                _interact._selfId = _net.EntityId;
                _interact.Update(eye, Frame.Way(li.Look), eyeHeight);
            }
            // An NPC's panel closes when you walk away from the NPC (GDD
            // `ui_close_dist`): the shop and the bench are somebody's counter.
            if (_interact.ShopOpen && OutOfCounterRange(_interact.ShopNpc)) { _interact.CloseShop(); _shopView.Show(false); _marketView.Show(false); }
            if (_benchView.Open && _benchView.Bench != 0 && OutOfCounterRange(_benchView.Bench)) _benchView.Show(false);
            else if (_chestView.Open && _chestView.Chest != 0 && OutOfCounterRange(_chestView.Chest, _chestView.HoldCap > 0 ? HoldCloseDist : CounterCloseDist)) _chestView.Show(false);
            // A site's panel also closes the moment the site becomes the dock (its id despawns first).
            else if (_deliverView.Open && _deliverView.Site != 0 && OutOfCounterRange(_deliverView.Site)) _deliverView.Show(false);
            else if (Clock.Now > _noticeUntil) _interact.Notice = "";
            // After the clear above, or the hint is wiped the frame it is set.
            bool seatHint = _seat != 0 && Clock.Now > _noticeUntil;
            if (seatHint) _interact.Notice = SeatHint();
            else _hintShows = 1;
            if (_seat == 0) _hint = default; // the next seat says it again
            if (_lootView.Open && !_lootView.Waiting && OutOfCounterRange(_lootView.Target, 2.6f)) _lootView.Show(false);
            if ((_locker?.Chest != null && !_chestView.Open) || (_locker?.Paired == true && !CounterOpen)) CloseLocker();
            if (li.InteractPressed && !_map.Open && !(_bagsView.Open || _sheetView.Open))
            {
                if (CounterOpen) CloseAllPanels();
                else if (_locker == null) OnInteract();
            }
            UpdateStructureHold(li.InteractHeld || _rigHoldF);
            LockKeyFrame();
            StoreKeyFrame();
            SeatPressFrame(li.InteractHeld || _rigHoldF);

            Phase31Frame(li); // downed poses, the low eye, revive / execute / give-up holds
            MovesFrame((float)delta); // crouch, slide, roll: the eye, the gun, the own body
            Phase33Frame(); // the machine panel's poll, bar and walk-away close
            Phase32Frame(); // fitted attachments, the optic's sight line and zoom, the laser dot
            ArmsFrame(); // Boot.Arms: downed bodies' clips; the rig's third-person stand-in (-uiThird)
            _timeline.OneWaySeconds = _net.RttMs > 0 ? _net.RttMs / 2000.0 : 0.0;
            Lap("moves");
            if (!_perfNoPeople) _views.Render(_timeline, _net.EntityId, _camera);
            Lap("bodies");
            _structures.Hoist?.Pose(_timeline.RenderSeconds);
            _structures.Conveyor?.Pose(_timeline.RenderSeconds);
            _structures.Crane?.Pose(_timeline.RenderSeconds);
            (_floors[0], _floors[1]) = (_colliders, _propColliders);
            if (!InSpace) _views.StandVehicles(_camera.GlobalPosition, _seat == 1 ? _seatVehicle : 0, _terrain, _floors);
            LiftFrame(); // Boot.Hangar.cs
            if (_seat != 0) PlaceSeatCamera();
            else _fps.PlaceCamera(_predictor.Smooth.Pos);
            EmoteFrame();
            FerryFrame((float)delta);
            CargoFrame((float)delta);
            CargoStopsFrame((float)delta); // CargoStops.cs
            _views.PlaceSeated();   // after the vehicle you drive has moved
            _views.TurnWheels();
            ScoutFrame((float)delta); // Scout.cs
            LampFrame(); // Lamps.cs
            _views.HideNearCamera(_camera.GlobalPosition, _net.EntityId); // no camera inside another body
            Lap("camera");
            if (_thirdView?.Model != null) _thirdView.Model.Visible = true;   // the rig's stand-in stands where our eye is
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
            _viewModel.ArmsVisible = CanShoot && !_selfDowned && _emote == null && _dragging == 0;
            string held = _rigHeld ?? _character.Held;
            bool holding = CanShoot && !_selfDowned && _dragging == 0 && _craftRecipe == "" && !_gatherHands && !string.IsNullOrEmpty(held);
            if (held != _lastHeld)
            {
                // Another weapon is up after this long; the server drops an earlier shot or swing.
                _lastHeld = held;
                _gunplay.NextFireAt = System.Math.Max(_gunplay.NextFireAt, Clock.Now + ViewModel.SwapDown + ViewModel.SwapUp);
            }
            _viewModel.SwapTo(holding ? _views.Defs.ItemAsset(held) : "", holding ? _views.Defs.HoldSuffix(held) : "");
            _viewModel.BodyVisible = _seat == 0 && !_selfDowned && _viewModel.BodyFollows && _emote == null; // downed: the eye is on the ground, inside the standing body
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
            _sprintPose = _seat == 0 && !body.Swims && body.Move == Sim.Move.None && (li.ActionMask & Net.Action.Sprint) != 0
                && hs > Rules.WalkSpeed + (_sprintPose ? 0.0 : 0.5);
            _viewModel.Sprinting = _sprintPose;
            float clear = _rigLowered ? 0f
                : _seat == 0 ? ViewModel.Blocked(_camera.GlobalPosition, -_camera.GlobalBasis.Z, ViewModel.Reach, _colliders, _terrain)
                : float.PositiveInfinity;
            _viewModel.Tick(_fps.LookDelta, (float)body.Vel.Length, (float)delta, aiming, clear, Frame.Way(body.Vel),
                _seat == 0 && !body.Grounded && !body.Swims ? (float)Vec3.Dot(body.Vel, body.Pos.Normalized()) : null);
            // Footsteps: one per stride while on foot and on the ground.
            if (_seat == 0 && body.Grounded && !body.Swims && body.Vel.Length > 0.5 && !Sim.Move.Dashing(body.Move))
            {
                _stepDist += (float)(body.Vel.Length * delta);
                if (_stepDist > (body.Vel.Length > CharacterAnim.SprintAt ? 1.0f : 0.75f)) 
                {
                    _stepDist = 0;
                    if (body.Water > 0.1) _sfx.Wade();
                    else _sfx.OwnStep(_stepN++);
                }
            }
            _fx.Tick();

            Lap("held");
            UpdateHudView();
            Phase31Hud();
            ChatFrame();
            _combatFeed.Tick(_camera);
            _skillsFeed.Tick(_skills, _character.Defs, (float)Clock.Now);
            Lap("hud");

            _statFrames++;
            if (delta > _statWorstDt) _statWorstDt = delta;
            double now = Clock.Now;
            if (now - _statWindowStart >= 5.0)
            {
                // The first window is skipped: it contains scene build and
                // model loads, which are startup cost, not frame budget.
                if (_statWindowStart > 0)
                    GD.Print($"framestats: {_statFrames / (now - _statWindowStart):F1} fps avg, worst frame {_statWorstDt * 1000:F1} ms, {_views.Count} entities, " +
                        $"{Performance.GetMonitor(Performance.Monitor.TimeProcess) * 1000:F1} ms of code, {Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):F0} draws, {Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1e6:F2} M triangles, {_laps}");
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
                PressInSeat();
                return;
            }
            if (_breaching) { _net.Send(Encode.Cmd(NextCmdSeq(), Op.GatherCancel, "{}")); return; }
            if (Phase31Swallows()) return; // downed, or F on a downed body (Phase31Frame holds it)
            if (WarInteract()) return; // Boot.War.cs
            if (_interact.ShopOpen) { _interact.CloseShop(); _shopView.Show(false); _marketView.Show(false); return; }
            if (_benchView.Open) { _benchView.Show(false); return; }
            if (_chestView.Open) { _chestView.Show(false); return; }
            if (_deliverView.Open) { _deliverView.Show(false); return; }
            if (Phase33InteractCloses()) return; // the machine panel / recipe tree
            if (_interact.Kiosk != null) { OpenKiosk(); return; }
            if (_interact.Target == 0) return;
            switch (_interact.TargetType)
            {
                case EntityType.Loot:
                    _lootView.Inspect(_interact.Target, _views.TryGet(_interact.Target, out var loot) && loot.CorpseSource != 0);
                    if (_locker == null) ToggleLocker(false);
                    break;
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
                case EntityType.Npc when _views.TryGet(_interact.Target, out var tv) &&
                    tv.Label is "npc.dispatcher" or "npc.quartermaster":
                    OpenJournal(tv.Id);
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
                hull = haveView && !InSpace ? EntityViews.Stood(vv, p, q, _terrain, _floors) : new Transform3D(Frame.Lies(q), Frame.Draw(p));
                if (haveView) vv.Root.GlobalTransform = hull;
            }
            else if (haveView)
            {
                hull = vv.Root.GlobalTransform;
            }
            else return; // no vehicle row seen yet; keep last camera pose

            _camera.GlobalPosition = hull * Frame.ToGodot(VehicleOf(_seatVehicle)?.Eye(_seat) ?? new Vec3(0, 1.6, 0));

            // The pilot's camera is hull-fixed: orientation IS the ship's
            // attitude, the mouse steers the ship, not the view (GDD "Camera
            // and rig"). The ship's forward is +Z and a Camera3D looks down
            // −Z, so the hull basis is turned about its own up first.
            // Behind instruments of its own it looks a little down, on all of them.
            if (ship && _seat == 1) _camera.GlobalBasis = hull.Basis * Frame.ModelFlip * new Basis(Vector3.Right, ScoutBody.Showing(vv) ? -ScoutBody.Tilt : 0);
            else if (ship) _fps.CarryCamera(hull.Basis);
        }


        /// <summary>Right mouse aims, only while the world has the pointer (a free cursor's right-click belongs to the bags and the hotbar).</summary>
        private string _lastHeld = "", _rigHeld;
        private bool AimHeld(bool captured) => _rigAim || (CanShoot && !(_seat == 0 && _predictor.State.Swims) && Swung == null && _input.RightButtonHeld && captured);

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
            bool gun = _seat == 0 && _viewModel.Armed && Swung == null && !_hud.Dead && !_selfDowned && _dragging == 0;
            bool aim = gun && AimHeld(captured) && !_viewModel.Lowered && !_viewModel.Swapping;
            ApplyGunActions(ref li,gun,aim,ref _sprintHoldUntil);
        }

        internal static void ApplyGunActions(ref LocalInput li, bool gun, bool aim, ref double sprintHoldUntil)
        {
            if (gun && li.FirePressed && (li.ActionMask & Net.Action.Sprint) != 0) sprintHoldUntil = Clock.Now + FireEndsSprintFor;
            if (aim || (gun && Clock.Now < sprintHoldUntil)) li.ActionMask &= ~Net.Action.Sprint;
            if (aim) li.ActionMask |= Net.Action.Aim;
        }

        /// <summary>The server's stance rule on the predicted body (a seat: 1).</summary>
        private double ConeStance(WeaponDef wd, bool aimed)
        {
            if (_seat != 0) return 1;
            State st = _predictor.State;
            return ConeOfFire.Stance(wd, aimed, HorizontalSpeed(st) > ConeOfFire.MovingSpeed, !st.Grounded, st.Move == Sim.Move.Crouch);
        }

        private void SendTick(LocalInput li)
        {
            _seq++;
            TakeRoll(ref li);

            if (Piloting)
            {
                // Pilot: mode 1, v = [thrust, roll, yaw_rate, pitch_rate, lift]
                // (GDD flight input map). Mouse deltas were accumulated per
                // frame; convert to rad/s over the tick.
                FlightInput finp = Stick(_input.Held, _mouseAccum * (float)(KRate * _settings.MouseSensitivity / Rules.DT));
                _mouseAccum = Vector2.Zero;
                (finp.Cruise, finp.Off) = (_cruiseOn, _enginesOff);
                RigPilot(ref finp); // Travel.cs
                _flown = finp;
                _ship.Colliders = WithMovingBodies(_seatVehicle);
                _ship.Hull = VehicleOf(_seatVehicle)?.Spheres;
                _ship.Apply(_seq, finp);
                CruiseStepped(finp.Thrust);
                _net.Send(Encode.Input(
                    (float)finp.Thrust, (float)finp.Roll,
                    (float)finp.YawRate, (float)finp.PitchRate, (float)finp.Lift,
                    (ushort)((finp.Boost ? Net.Action.Boost : 0) | (finp.Cruise ? Net.Action.Cruise : 0) | (finp.Off ? Net.Action.EnginesOff : 0) | LampBit), _seq, 1));
                return;
            }
            if (_seat == 1)
            {
                // Driving: mode 2, v = [throttle, steer, 0, 0, 0]. Forward
                // key is throttle, strafe keys steer (PROTOCOL "input").
                double throttle = li.MoveY, steer = li.MoveX;
                _rover.Colliders = WithMovingBodies(_seatVehicle);
                _rover.Hull = VehicleOf(_seatVehicle)?.Spheres;
                _rover.Numbers = VehicleOf(_seatVehicle)?.Drive;
                _rover.Apply(_seq, throttle, steer);
                _net.Send(Encode.Input((float)throttle, (float)steer, 0, 0, 0, LampBit, _seq, 2));
                return;
            }
            if (_seat != 0)
            {
                // Passenger: movement is ignored server-side, but look still
                // flows for pitch_q. Send it zeroed so nothing depends on the mercy.
                _net.Send(Encode.Input(0, 0,
                    (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z, LampBit, _seq));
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
                Load = PredictedLoad(_selfDowned, _character.Gear.Load, _selfStill, _dragging != 0),
            };
            _predictor.SetColliders(WithMovingBodies(0, false), LiftsNow());
            _predictor.Apply(_seq, input);
            _net.Send(Encode.Input(
                (float)li.MoveX, (float)li.MoveY,
                (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z,
                (ushort)(li.ActionMask | LampBit), _seq));
            if (Sim.Move.HandsBusy(_predictor.State))   // no shot or swing in a roll, a climb or the water
            {
                if (li.FirePressed && _viewModel.Armed && _seat == 0) SwimsInstead(Swung != null ? "swing" : "shoot");
                return;
            }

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
                if (li.FirePressed && _viewModel.Armed && _seat == 0 && Clock.Now >= _gunplay.NextFireAt)
                {
                    _gunplay.NextFireAt = Clock.Now + (melee.Interval > 0 ? melee.Interval : 0.6);
                    _net.Send(Encode.Fire(_seq, (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z));
                    _viewModel.Swing(_character.Defs.SwingClip(_character.Held), melee.Interval > 0 ? melee.Interval : 0.6);
                    _sfx.Swing(melee.Hands >= 2);
                }
            }
            // No shot while the gun is still in its sprint or lowered pose:
            // the press ended the sprint (GunplayInput), the gun comes up, then it fires.
            else if (li.FirePressed && _viewModel.Armed && CanShoot)
            {
                WeaponDef wd = _character.PrimaryWeapon;
                if (!_gunplay.Trigger(wd, _character.Magazine, _seat != 0 || _viewModel.GunUp, Phase32Reloading, _sfx)) return;
                _net.Send(Encode.Fire(_seq, (float)li.Look.X, (float)li.Look.Y, (float)li.Look.Z));
                bool aimed = (li.ActionMask & Net.Action.Aim) != 0;
                _gunplay.Fire(_character.Primary,wd,aimed,wd == null ? 1 : ConeStance(wd,aimed),
                    _seat == 0 ? _fps : null, _viewModel,_fx);
                if (wd != null) _localShots++;
                _sfx.OwnShot(_character.Primary, Phase32Loudness(_character.Primary, wd));
            }
        }

        // ---- the wire -------------------------------------------------------

        private void DrainNetwork()
        {
            if (!PumpLanding()) return;
            while (_net != null && !Filmed && _net.Poll(out Net.Frame frame))
            {
                try
                {
                    HandleFrame(frame);
                    if (_landingWork != null) return;
                }
                catch (WireException e)
                {
                    GD.PushError($"malformed {frame.Type:x4}: {e.Message}");
                }
            }
        }

        private void HandleFrame(Net.Frame frame)
        {
            if (frame.Type == Msg.HelloAck)
            {
                EndWaiting(play: true); // before the world begins to load
                MoveOrigin(Vec3.Zero); // a new world, or our own training deck
            }
            if (TravelFrame(frame)) return; // Travel.cs
            switch (frame.Type)
            {
                case Msg.Station:
                    StationFrame(frame.Bytes);
                    break;
                case Msg.Terrain:
                {
                    if (LoadingSurface || privateStation != null)
                    {
                        privateStation?.BeginDescent();
                        _landingProgress = 5;
                        _landed = false;
                    }
                    _orbitalDeployed = false;
                    _serverNotice = null; // a new world: that restart is over
                    TerrainMsg t = Decode.Terrain(frame.Reader);
                    _drawnField = Ground(t);
                    _groundCame = true;
                    UseGround();
                    LoadStage(BuildWorld());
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
                    // Same array to the predictor and to the renderer, so what
                    // you walk into is what you can see.
                    _structures.Build(_colliders);
                    UseColliders(_colliders);
                    GD.Print($"colliders: {_colliders.Length}");
                    break;
                }
                case Msg.Props:
                    // Drawn by Structures; the solid ones collide.
                {
                    var props = Decode.Props(frame.Reader);
                    LoadStage(_structures.BuildProps(props, LoadingSurface));
                    // ...and, since full collision, the solid ones are walls
                    // (sim/props.go): prediction pushes out of them as the
                    // server does.
                    _propColliders = SolidProps(props);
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
                    TravelDefs(defs); // Travel.cs
                    SkyDefs(defs);
                    // The surface handshake sends terrain before planet definitions.
                    if (_planet != null && !_planet.HasNode("TidalFlats")) LoadStage(Dress());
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
                case Msg.SnapshotDelta:
                {
                    Snapshot snap;
                    if (frame.Type == Msg.Snapshot) snap = Decode.Snapshot(frame.Reader);
                    else if (!_told.Apply(frame.Reader, out snap)) break;
                    if (LoadingSurface && _worldBuilt && !_landed &&
                        Array.Exists(snap.Entities, row => row.Id == _net.EntityId))
                    {
                        _landed = true;
                        LoadStage(PrepareArrival(snap));
                    }
                    _gotSnapshot = true;
                    _timeline.Add(snap, Clock.Now);
                    _acked = snap.AckSeq;
                    foreach (var row in snap.Entities)
                    {
                        Phase31Row(row); // Boot.Phase31.cs: the downed set, our own downed flag
                        if (row.Id == _net.EntityId)
                        {
                            if (privateStation == null && _boardCheck && _orbitalDeployed && new System.Uri(_serverUrl).IsLoopback)
                            {
                                _boardCheck = false;
                                GD.Print($"COLONY PASS: public snapshot for {row.Id}");
                                GetTree().Quit();
                            }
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
                                    snap.AckSeq, row.Move);
                                Corrected(_predictor.LastCorrection); // Boot.Playtest.cs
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
                            _seatAtRest = row.Grounded && vel.Length < 0.5;
                            var q = new Quat(row.QuatX, row.QuatY, row.QuatZ, row.QuatW);
                            if (SeatKind == EntityType.Ship)
                                _ship.Reconcile(pos, vel, q, row.Grounded, row.Space, snap.AckSeq, row.Cruising, row.Charging);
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
                        case EventId.Deployed when ev.EntityId == _net.EntityId:
                            _orbitalDeployed = true;
                            break;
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
                                Vector3 from = Frame.Draw(new Vec3(sr.ReadF32(), sr.ReadF32(), sr.ReadF32()));
                                _sfx.ShotAt(from, _views.TryGet(ev.EntityId, out var shooter) ? shooter.EquippedItem : "", Phase32Loudness(ev.EntityId)); // Phase 32: a suppressor carries less
                            }
                            break;
                        case EventId.Hit:
                            _fx.OnHit(ev, _net.EntityId);
                            if (ev.Data.Length >= 16)
                            {
                                var hr = new WireReader(ev.Data);
                                hr.ReadU32();
                                _sfx.ImpactAt(Frame.Draw(new Vec3(hr.ReadF32(), hr.ReadF32(), hr.ReadF32())));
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
                            _sfx.Play("ui.complete");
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
                            _sfx.Play("ui.notify");
                            if (_journalView.Open) _journalView.Rebuild();
                            break;
                        case EventId.PartyUpdate:
                            _partyState.OnUpdate(WireReader.Utf8.GetString(ev.Data));
                            if (_partyView.Open) _partyView.Rebuild();
                            break;
                        case EventId.PartyInvited:
                            _partyState.OnInvited(WireReader.Utf8.GetString(ev.Data));
                            _sfx.Play("ui.notify");
                            if (_rigAutoParty)
                                _net.Send(Encode.Cmd(NextCmdSeq(), Op.PartyRespond, "{\"accept\":true}"));
                            if (_partyView.Open) _partyView.Rebuild();
                            break;
                        case EventId.SkillXP:
                            _skills.OnXP(WireReader.Utf8.GetString(ev.Data), (float)Clock.Now);
                            if (WireReader.Utf8.GetString(ev.Data).Contains("\"leveled\":true")) _sfx.Play("ui.objective");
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
                        case EventId.Act:
                            // Our own view showed it when the key went down.
                            if (!ActEvent.TryParse(ev.Data, out ActEvent act)) break;
                            if (ev.EntityId != _net.EntityId) _views.OnAct(ev.EntityId, act);
                            else if (act.Kind == ActEvent.Emote) StartEmote(act);
                            break;
                        case EventId.Explosion when ev.Data.Length >= 16:
                        {
                            // A thrown charge burst: pos, radius, item id.
                            var xr = new WireReader(ev.Data);
                            Vector3 at = Frame.Draw(new Vec3(xr.ReadF32(), xr.ReadF32(), xr.ReadF32()));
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
                            _locker?.Refresh();
                            if (_bagsView.Open) _bagsView.Rebuild();
                            if (_sheetView.Open) _sheetView.Rebuild();
                            if (_benchView.Open) _benchView.Rebuild();
                            break;
                        case EventId.CraftEnd:
                            OnCraftEnd(ChannelEnd.Parse(ev.Data));
                            break;
                        case EventId.Load when LoadEvent.TryParse(ev.Data, out LoadEvent load):
                            _views.OnLoad(ev.EntityId, load);
                            break;
                        case EventId.Drag:
                            OnDragEvent(ev);
                            break;
                        case EventId.Downed:
                            OnDownedEvent(ev); // Phase 31
                            break;
                        case EventId.ChannelEnd:
                            if (!OnBreachEnd(WireReader.Utf8.GetString(ev.Data)))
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
                                    else if (slot == "hair") _character.Hair = item ?? "";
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
                            if (nul < 0) break;
                            _chat.Push(data.Substring(0, nul), data.Substring(nul + 1), Clock.Now);
                            if (ev.EntityId == 0) // the server itself: a restart is coming
                            {
                                _serverNotice = data.Substring(nul + 1);
                                _serverNoticeAt = Clock.Now;
                            }
                            break;
                        }
                        case EventId.Vehicles:
                            OnVehicles(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.Standing:
                            OnStanding(ev.Data);
                            break;
                        case EventId.Clock:
                            OnClock(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.Ferry:
                            OnFerry(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.VehicleAlarm:
                            OnVehicleAlarm(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.Lift:
                            OnLift(ev.EntityId, WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.Port:
                            OnPort(WireReader.Utf8.GetString(ev.Data));
                            break;
                        case EventId.VehicleTaken:
                            OnVehicleTaken(WireReader.Utf8.GetString(ev.Data));
                            break;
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
                case Msg.War:
                    OnWar(WarMsg.Read(frame.Reader));
                    break;
                case Msg.Freight:
                    _lots.Apply(LotsMsg.Read(frame.Reader));
                    break;
                case Msg.SeatResult:
                {
                    SeatResult sr = Decode.SeatResult(frame.Reader);
                    int crew = VehicleOf(sr.EntityId)?.Seats.Count ?? 0;
                    if (sr.Result == SeatResult.Occupied && sr.Seat < crew && _seat == 0)
                    {
                        // That seat is taken — walk down the bench.
                        _net.Send(Encode.Board(sr.EntityId, (ushort)(sr.Seat + 1)));
                    }
                    else if (sr.Result == SeatResult.Locked && _seat == 0 && DoorShut(sr.EntityId, sr.Seat)) { }
                    else if (!sr.Ok)
                    {
                        _interact.Notice = sr.Result switch
                        {
                            SeatResult.Occupied => "seat taken",
                            SeatResult.OutOfRange => "too far away",
                            SeatResult.Locked => IsFerry(sr.EntityId) ? "the ramp is closed" : VehicleRules.NotYours,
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
                    if (r.Opcode == Op.Market) _marketView.Result(r);
                    WarResult(r);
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
                    if (r.Opcode == Op.VehicleLock) OnLockResult(r);
                    if (r.Opcode == Op.VehicleBreach) OnBreachResult(r);
                    if (r.Opcode is Op.VehicleFetch or Op.VehicleStore) OnPortResult(r);
                    if (r.Opcode == Op.Deliver) OnDeliverResult(r);
                    if (r.Opcode == Op.Gather) OnGatherResult(r);
                    if (r.Opcode == Op.Loot) OnLootResult(r);
                    if (r.Opcode == Op.Use) OnUseResult(r);
                    if (r.Ok && r.Opcode == Op.Inventory) ReadBenchOrder(r.Body, out _);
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
                    if (r.Opcode is Op.ShopSell or Op.Drop or Op.Emote or Op.Grab && !r.Ok) { _interact.Notice = Reason(r.Body); _noticeUntil = Clock.Now + 2; }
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
                    if (r.Opcode is Op.ShopBuy or Op.ShopBuyback or Op.Inventory or Op.Equip or Op.Use or Op.Place or Op.Drop or Op.Loot or Op.ChestPut or Op.ChestTake or Op.ShopSell or Op.Craft or Op.Skills or Op.Market)
                        _locker?.Refresh();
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

        private static Sim.Collider[] SolidProps(Prop[] props)
        {
            var solid = new List<Sim.Collider>();
            foreach (var p in props)
                if (Sim.Collide.PropCollider(p.Asset, new Vec3(p.PosX, p.PosY, p.PosZ),
                        new Quat(p.QuatX, p.QuatY, p.QuatZ, p.QuatW), p.Scale, out Sim.Collider c))
                    solid.Add(c);
            return solid.ToArray();
        }

        private IEnumerable<int> BuildWorld()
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
            yield return 20;
            var surface = new ArrayMesh();
            if (_drawnField.Fine == null)
                foreach (int stage in TerrainMesh.Build(surface, _drawnField, _material))
                    yield return stage;
            _planet?.QueueFree();
            _planet = new MeshInstance3D { Name = "Planet", Mesh = surface };
            _scenery.AddChild(_planet);
            StandLand();
            StandWar(); // Boot.War.cs
            yield return 35;
            UseGround();
            // Scatter is pure in (terrain, world_seed), so it can only run
            // once the terrain has landed -- which is here, and not earlier.
            if (_drawnField.Fine == null) _rocks.Build(_drawnField, _net.WorldSeed);
            yield return 42;
            if (_drawnField.Fine != null) foreach (int stage in Fill()) yield return stage;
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
            _chatView.Above(_character.Gear.Load > 0 ? FrontierHud.LoadTop : FrontierHud.VitalsTop);
            _chatView.Set(_chat, Clock.Now);
        }

        /// <summary>-uiPanel bags|sheet|map|journal|party|skills|account|debug|emotes|emote=<id>: opened for a screenshot.</summary>
        private void OpenUiPanel(string name)
        {
            switch (name)
            {
                case "bags": case "backpack": ToggleLocker(false); break;
                case "bag-skills": ToggleLocker(false); _locker.Skills(); break;
                case "queues": ToggleLocker(false); _locker.Queues(); break;
                case "sheet": case "character": ToggleLocker(true); break;
                case "map": _map.Toggle(); break;
                case "journal": OpenJournal(); break;
                case "party": _partyView.Show(true); break;
                case "skills": ToggleSkills(); break;
                case "demand": _marketView.DemandDemo(); break;
                case "market": _marketView.Demo(); break;
                case "market-sell": _marketView.Demo(true); break;
                case "industry": _skillsView.ShowBranch("gunsmith"); ToggleSkills(); break;
                case "specialties": _skillsView.ShowBranch("rifles"); ToggleSkills(); break;
                case "debug": _hud.DebugOpen = true; break;
                case "menu": _gameMenu.Show(true); break;
                case "bench": case "forge":
                    _benchView.Bench = 0; _benchView.Station = name; _benchView.Show(true);
                    if (_locker == null) ToggleLocker(false);
                    break;

                case "handbook": if (_locker == null) ToggleLocker(false); _locker.Handbook?.Invoke(); break;
                case "craft": if (_locker==null) ToggleLocker(false); _locker.Craft?.Invoke(); break;
                case "stats": if (_locker==null) ToggleLocker(false); _locker.Stats?.Invoke(); break;
                case "vehicles": if (_locker==null) ToggleLocker(false); _locker.Vehicles(); break;
                case "settings": _settingsView.Show(true); break;
                case "controls": _controlsView.Show(true); break;
                case "emotes": _emoteView.Show(true); break;
                case string s when s.StartsWith("emote="): SendEmote(s[6..]); break;
                default: if (!OpenPhase30Panel(name) && !OpenPhase31Panel(name) && !OpenPhase32Panel(name)) OpenPhase33Panel(name); break; // Boot.Phase30.cs, Boot.Phase31.cs, Boot.Phase33.cs
            }
        }

        /// <summary>
        /// Feeds the HUD from the same sources everything else reads, plus
        /// compass markers by egocentric bearing (Bearing.To).
        /// </summary>
        private void UpdateHudView()
        {
            _hudView.SetPanelOpen(ModalOpen || _map.Open);
            _hudView.SetVitals(_hud.Health, 100);
            _hudView.SetDeath(_hud.Dead && !Returning ? _hud.RespawnIn : -1);
            WarFrame();
            _hudView.SetAmmo(_character.Magazine, _character.Reserve,
                _character.Magazine >= 0 && !string.IsNullOrEmpty(_character.Primary) && _character.Held == _character.Primary,
                string.IsNullOrEmpty(_character.Held) ? "Unarmed" : _character.Defs.ItemName(_character.Held),
                _character.HeldWeapon?.Magazine ?? 0);
            _hudView.SetCredits(_character.Credits);
            _hudView.SetCarry(_character.Gear.Kg, _character.Gear.Cap, _character.Gear.Load);
            HintsFrame(); // Boot.Playtest.cs
            // Phase 28: a gun's crosshair opens with the predicted cone (the
            // server's rule, GameCore ConeOfFire) and fades out as the sights
            // come up; a blade or empty hands keep the closed plus.
            WeaponDef cw = Swung == null && _viewModel.Armed && CanShoot ? _character.HeldWeapon : null; // Phase 32: folded
            if (cw != null)
            {
                var sight = _gunplay.Sight(_character.Primary,cw,ConeStance(cw,_seat == 0 && _viewModel.Aiming),
                    _viewModel,_camera.Fov,_hudView.RootHeight);
                _hudView.SetCrosshair(sight.gap,sight.opacity,(float)Clock.Dt);
            }
            else _hudView.SetCrosshair(0f, 1f, (float)Clock.Dt);
            bool instruments = Piloting && _views.TryGet(_seatVehicle, out EntityView flown) && ScoutBody.Showing(flown);
            _hudView.SetInstruments(instruments,SeatKind == EntityType.Vehicle && _seat == 1,Piloting,_enginesOff);
            _hotbarView.Hidden = Piloting;
            _hotbarView.Refresh(Clock.Now);
            if (_channelEnd > 0)
            {
                double span = _channelEnd - _channelStart;
                float frac = span > 0 ? (float)((Clock.Now - _channelStart) / span) : 1f;
                _hudView.SetChannel(Mathf.Clamp(frac, 0f, 1f), _channelLabel);
            }
            else _hudView.SetChannel(-1f, "");

            var me = Viewer;
            var markers = new List<(string Name, Vec3 At)>(1);
            Vector3 myPos = Frame.ToGodot(me.Pos);
            // A chosen destination takes precedence. Local services and landmarks stay on the map.
            if (_here?.Space != true && _map.Pin is { } pin && _character.Defs?.Planet != null)
            {
                float distance = pin.Distance(myPos,(float)_character.Defs.Planet.Radius);
                if (distance > 2)
                    markers.Add(($"{pin.Name}   {distance:0} m", Frame.ToSim(pin.Pos)));
            }
            _scanPings.RemoveAll(p => Clock.Now > p.until);
            if (markers.Count == 0 && _scanPings.Count > 0)
            {
                var ping = _scanPings[0];
                foreach (var p in _scanPings)
                    if (myPos.DistanceSquaredTo(p.pos) < myPos.DistanceSquaredTo(ping.pos)) ping = p;
                markers.Add(($"{ping.name}   {myPos.DistanceTo(ping.pos):0} m", Frame.ToSim(ping.pos)));
            }
            if (markers.Count == 0)
            {
                string owner = _views.LabelOf(_net.EntityId);
                EntityView bag = null;
                foreach (var v in _views.All)
                {
                    if (v.Type != EntityType.Structure || v.Def != "bag.body" || v.Label != owner ||
                        string.IsNullOrEmpty(owner) || v.Root == null || !v.Root.Visible) continue;
                    if (bag == null || myPos.DistanceSquaredTo(v.Root.GlobalPosition) < myPos.DistanceSquaredTo(bag.Root.GlobalPosition)) bag = v;
                }
                if (bag != null)
                    markers.Add((BagMarker(myPos, Frame.Site(bag.Root)), Frame.Where(bag.Root.GlobalPosition)));
            }
            // Keep the compass to one target. All owned vehicles remain on the map.
            // One that is being broken into comes before everything.
            if (!Flag("-uiNoMarkers") && AlarmMarker(myPos) is { } alarm)
            {
                markers.Clear();
                markers.Add((alarm.name, Frame.ToSim(alarm.at)));
            }
            if (markers.Count == 0 && !Flag("-uiNoMarkers"))
            {
                double closest = double.PositiveInfinity;
                foreach (var (name, at) in OwnMarkers(myPos))
                {
                    double distance = MetresTo(myPos, at);
                    if (distance >= closest) continue;
                    closest = distance;
                    markers.Clear();
                    markers.Add((name, Frame.ToSim(at)));
                }
            }
            if (Flag("-uiNoMarkers")) markers.Clear();
            if (_logHavenWalk) LogHavenWalk();
            List<(string, double)> bearings = markers.ConvertAll(m => (m.Name, Bearing.To(me.Pos, me.Facing, m.At)));
            _markAt = markers.Count > 0 ? markers[0].At : null;
            _hudView.SetMarkers(bearings, Bearing.Cardinals(Frame.Native(me.Pos), Frame.ToSim(Frame.Way(me.Facing))));
            // The dashboard of the vehicle we sit in points at the same one target.
            _views.Dash = new DashFeed
            {
                Speed = SeatKind == EntityType.Vehicle && _seat == 1 && _rover.Ready ? _rover.State.Vel.Length : double.NaN,
                Marker = markers.Count > 0 ? markers[0].Name : "", Bearing = markers.Count > 0 ? bearings[0].Item2 : 0,
                Facing = Frame.Way(me.Facing),
            };

            // The shop view mirrors Interaction's state: stock arriving opens
            // it, CloseShop (or a despawned NPC) closes it.
            if (_interact.ShopOpen && !_shopView.Open && !_marketView.Open)
            {
                _shopView.Show(true);
                if (_locker == null) ToggleLocker(false);
            }
            if (!_interact.ShopOpen && _shopView.Open) _shopView.Show(false);
            if (!_interact.ShopOpen && _marketView.Open && !_marketView.Preview) _marketView.Show(false);

            // The world prompt (E · talk) belongs to the world: with a panel
            // open it sat on top of the shop it had just opened.
            // In a seat there is none: what was in front of us before we got in is not on offer.
            // What can be used wears an icon, and what the icon cannot say is a
            // note under its name; the line below the reticle is for notices.
            string note = _seat != 0 ? "" : _interact.Note;
            if (_seat == 0 && _views.TryGet(_interact.Target,out var targetBench) &&
                _views.OrderAt(targetBench.Bench?.Station) is { } order)
            {
                var now_ = order.Current;
                string item = _character.Defs.Recipes?.Find(r => r.Id == now_.Recipe)?.Name ?? "order";
                note = now_.Ready ? $"{order.Stored} ready to take" :
                    $"{item}  ·  {CraftRules.Seconds(System.Math.Ceiling(now_.Left))}" + (order.Stored > 0 ? $"  ·  {order.Stored} ready" : "");
            }
            if (_wreckProgress.Length > 0) note = note.Length > 0 ? note + "  ·  " + _wreckProgress : _wreckProgress;
            _promptView.Set(ModalOpen || _map.Open || _selfDowned || _breaching ? "" : DragLine() ?? _interact.Notice, _hintShows);

            double now = Clock.Now;
            string payout = null;
            _hudView.SetGoal(WorkshopGoal() ?? HavenHint());
            if (ServerNoticeUp)
                _hudView.SetBanner(_serverNotice, true);
            else if (BerthBanner() is { } berth)
                _hudView.SetBanner(berth, true);
            else if (TakenBanner() is { } taken)
                _hudView.SetBanner(taken, true);
            else if (_missionLog.PriorityMission != null && now < _missionLog.PriorityUntil)
                _hudView.SetBanner($"PRIORITY: warlord sighted at {_missionLog.PriorityPoi?.ToUpperInvariant()} — open the journal (J)", true);
            else if ((payout = _missionLog.PayoutBanner((float)now)) != null)
                _hudView.SetBanner(payout, false);
            else if (now - _missionLog.LastSharedAt < 6)
                _hudView.SetBanner($"{_missionLog.LastSharedBy} shared \"{_missionLog.LastSharedName}\" — J for the journal", false);
            else if (_partyState.PendingFrom != 0 && now - _partyState.PendingAt < 10)
                _hudView.SetBanner($"{_partyState.PendingName} invites you to a party — P to answer", false);
            else if (!_worldBuilt || _net.State != LinkState.Joined)
                _hudView.SetBanner(LinkBanner(), true);
            else if (_updateReady != "")
                _hudView.SetBanner($"UPDATE {_updateReady} READY — restart the game to play it", false);
            else
                _hudView.SetBanner(null, false);
            _hudView.SetVersion(_updateReady != "" ? $"{BuildLabel} » v{_updateReady}" : BuildLabel);

            UpdateFlightReadout();
            SkyFrame(); // Travel.cs
            CruiseFrame((float)Clock.Dt); // Cruise.cs
            AlarmFrame();

            // Party frames, left edge: name + live health per member.
            _framesScratch.Clear();
            if (_partyState.InParty)
            {
                int playerMax = 100;
                if (_character.Defs.Entities != null &&
                    _character.Defs.Entities.TryGetValue("player", out var pd) && pd.MaxHealth > 0)
                    playerMax = pd.MaxHealth;
                foreach (var member in _partyState.Members)
                {
                    var (mid, mname, _, _) = member;
                    if (mid == _net.EntityId)
                        _framesScratch.Add((mname, _character.Health, playerMax, true, true, ""));
                    else if (_views.TryGet(mid, out var mv))
                        _framesScratch.Add((mname, mv.Health, playerMax, true, false, ""));
                    else
                        _framesScratch.Add((mname, 0, playerMax, false, false, PartyState.Where(member, _character.Defs.Places)));
                }
            }
            _partyFrames.Update(_framesScratch);

            // The raw event log (cmd results as JSON) is a developer's view:
            // it rides with the F3 debug panel, not the player's screen.
            _hudView.SetLog(_hud.DebugOpen ? _hud.Lines : System.Array.Empty<string>());
            _hudView.SetDebug(_hud.DebugText(_net, _predictor, _character));
            _hudView.UpdateHealthBars(_camera, _views, !_map.Open);
            bool hunting = !ModalOpen && !_selfDowned && !_hud.Dead
                && _missionLog.Tracked == "mission.cull.wild" && !Flag("-uiNoMarkers");
            bool services = !ModalOpen && !_selfDowned && !_hud.Dead && _seat == 0 && _viewModel?.Aiming != true && !Flag("-uiNoMarkers");
            _hudView.UpdateWorldLabels(_camera, _views, !_map.Open, hunting, services && !_breaching && !(_channelEnd > now && _channelLabel != ""), _interact.Target, note, _net.EntityId, services ? KioskMarks : null);
            if (services && !_map.Open) WarIcons(_hudView.Services);

            if (_map.Open && _character.Defs?.Planet != null)
            {
                _map.Guide(HavenStops(), Frame.ToGodot(Frame.Native(Viewer.Pos)), (float)(_drawn?.Radius ?? _character.Defs.Planet.Radius), _character.Defs.Places,
                    Frame.ToGodot(_here?.InSystem(Viewer.Pos, Frame.Time) ?? Viewer.Pos), _drawn, _structures);
                _map.Garage(OwnRows(myPos));
            }
            _map.Draw(_drawnField ?? _terrain, Frame.Way(me.Facing), MapMarkers(), WarSpot());
        }

        /// <summary>What stands still in the place: terrain, buildings, rocks, the station. Inside it, the place's own coordinates.</summary>
        private readonly Node3D _scenery = new Node3D { Name = "Scenery" };

        /// <summary>
        /// Draws the world around another point (Frame.Origin). All of it moves
        /// in one go, before anything is placed for the frame, so nobody sees it.
        /// </summary>
        private void MoveOrigin(Vec3 to)
        {
            if ((to - Frame.Origin).Length == 0) return;
            Vector3 by = Frame.Way(Frame.Origin - to);
            Frame.Origin = to;
            foreach (Node3D node in Loose()) node.Position += by;
            PlaceScenery();
            _views?.Moved(by);
        }

        private readonly List<Sim.Collider> _moving = new List<Sim.Collider>();
        private Sim.Collider[] _solid = Array.Empty<Sim.Collider>();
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
        private Sim.Collider[] WithMovingBodies(uint except, bool lifts = true)
        {
            _moving.Clear();
            _moving.AddRange(_colliders);
            if (!InSpace)
            {
                if (_rocks != null) _moving.AddRange(_rocks.Colliders);
                _moving.AddRange(_propColliders);
            }
            if (lifts) AddLifts(_moving, except);
            foreach (EntityView v in _views.All)
            {
                if (_lifted.Contains(v.Id)) continue; // AddLifts
                if (v.Root == null || !v.Root.Visible || v.Id == _net.EntityId || v.Id == except || v.Id == ThirdId || _views.DraggerOf(v.Id) != 0) continue; // a body that is dragged stops nobody
                Vec3 pos = Frame.Where(v.Root.GlobalPosition);
                if (v.Type == EntityType.Ship && v.Cruising) continue; // it passes through
                if (v.Type == EntityType.Vehicle || v.Type == EntityType.Ship) AddHull(_moving, v);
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
            if (_solid.Length != _moving.Count) _solid = new Sim.Collider[_moving.Count];
            _moving.CopyTo(_solid);   // the predictors read it until the next call, no longer
            return _solid;
        }

        private void AddHull(List<Sim.Collider> to, EntityView v)
        {
            _views.Defs.Vehicle(v.Label)?.AddColliders(to, Frame.Where(v.Root.GlobalPosition), Frame.Attitude(v.Root.GlobalBasis));
        }

        /// <summary>
        /// Where you are and where you face, for the compass and hit
        /// bearings: the CAMERA, not the on-foot predictor -- seated, the
        /// predictor is frozen at the boarding point and the compass froze
        /// with it (playtest 2026-10-02).
        /// </summary>
        private (Vec3 Pos, Vec3 Facing) Viewer =>
            (Frame.Where(_camera.GlobalPosition), Frame.Sense(-_camera.GlobalBasis.Z));

        /// <summary>The seat readout: rover speed and role, or the ship's speed, altitude, regime, role.</summary>
        private void UpdateFlightReadout()
        {
            if (SeatKind == EntityType.Vehicle)
            {
                // A dashboard that says it needs no second one in the corner.
                if (_views.TryGet(_seatVehicle, out EntityView car) && car.Cockpit?.Showing == true) { _hudView.SetFlight(null); return; }
                // The rover's line: speed from the predicted rover we steer.
                bool driver = _seat == 1 && _rover.Ready;
                _hudView.SetFlight(driver ? $"{_rover.State.Vel.Length * 3.6:F0} km/h" : _seat == 1 ? null : "PASSENGER");
                return;
            }
            if (SeatKind != EntityType.Ship) { _hudView.SetFlight(null); return; }
            bool pilot = Piloting;
            _views.TryGet(_seatVehicle, out EntityView vv0);
            if (ScoutBody.Showing(vv0)) { _hudView.SetFlight(null); return; }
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
                p = Frame.Where(vv.Root.GlobalPosition);
                v = Vec3.Zero;
                space = p.Length >= FlightRules.SpaceLine(_terrain);
            }
            else { _hudView.SetFlight(null); return; }

            if (space && (pilot ? _ship.State.Cruising : vv0?.Cruising == true)) { _hudView.SetFlight(null); return; } // CruiseView says it larger
            TerrainField ground = _terrain.At(p);
            double alt = p.Length - ground.SampleRadius(p.Normalized());
            string air = ground.Deck != null ? "DECK " : space ? "SPACE" : "ATMO ";
            _hudView.SetFlight(pilot
                ? $"{v.Length:F1} m/s   alt {System.Math.Round(alt) + 0.0:F0} m   {air}"
                : $"alt {System.Math.Round(alt) + 0.0,5:F0} m   {air}   PASSENGER");
        }

        private IEnumerable<(Vector3, string)> HavenSites()
        {
            foreach (var site in _character.Defs.Security)
            {
                if (site.Dir is not { Length: 3 }) continue;
                var axis = new Vec3(site.Dir[0], site.Dir[1], site.Dir[2]).Normalized();
                string label = site.Zone switch
                {
                    "relay" => "Haven Port", "compact" => "Breakwater Compact",
                    "league" => "Kiln League", "assembly" => "Canopy Assembly",
                    "camp" => "Abandoned camp", "outpost" => "Old scrapyard", _ => site.Zone
                };
                yield return (Frame.ToGodot(axis * _terrain.SampleRadius(axis)), label);
            }
        }

        /// <summary>Everything on the map: the live entities and the sites.</summary>
        private IEnumerable<MapMarker> MapMarkers()
        {
            if (WorkshopSource() is { } source)
                yield return new MapMarker(Frame.Site(source.Root), EntityType.Target, "Craft  /  " + _character.Defs.Node(source.Label)?.Name, "craft");
            foreach (MapMarker m in OwnMapMarkers()) yield return m;
            foreach (var m in _views.Markers())
                yield return m.Type is EntityType.Npc or EntityType.Node ? new MapMarker(m.Pos,m.Type,"",m.Icon,m.Dim) : m;
            foreach (var (point, label) in HavenSites())
                yield return new MapMarker(point, EntityType.Target, label, "poi");
        }

        /// <summary>
        /// Feeds the combat feed from a hit event (wire layout: shooter u32 |
        /// pos f32[3] | damage u16 | health_after u16). Numbers for every hit;
        /// the marker only for YOURS; the incoming arc only when the victim is you.
        /// </summary>
        private void OnHitFeedback(EventMsg ev)
        {
            if (!HitEvent.TryParse(ev, out HitEvent hit)) return;
            FightHit(hit);
            uint shooter = hit.Shooter;
            int healthAfter = hit.HealthAfter;

            _combatFeed.Damage(Frame.ToGodot(hit.Point), hit.Damage, healthAfter == 0, hit.Stopped);
            if (shooter == _net.EntityId)
            {
                // Phase 28: a headshot has its own marker and its own sound;
                // Phase 30: armor's verdict, stopped or penetrated.
                _combatFeed.HitMarker(healthAfter == 0, hit.Headshot, hit.Armored, hit.Stopped);
                if (hit.Headshot && _settings.Combat.Chime) _sfx.Headshot();
            }
            if (ev.EntityId == _net.EntityId && _views.TryGet(shooter, out var sv) && sv.Root != null)
            {
                var me = Viewer;
                _combatFeed.Incoming(Bearing.To(me.Pos, me.Facing, Frame.Where(sv.Root.GlobalPosition)));
            }
        }

        private void OpenJournal(uint contact = 0)
        {
            _partyView.Show(false);
            _missionLog.Offers.Clear();
            _journalView.ShowMissions(contact, _views.LabelOf(contact));
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.MissionList, $"{{\"npc\":{contact}}}"));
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
            if (_locker?.Skills != null && !_locker.Paired && _locker.Chest == null)
            {
                if (_locker.InSkills) _locker.Show(false);
                else _locker.Skills();
                return;
            }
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
        private bool Rigged => Arg("-uiShot") != null || Arg("-rigTravel") != null || Arg("-quitAfter") != null || Flag("-selftest") || Flag("-dumpNodes") || Arg("-dumpSfx") != null;

        /// <summary>
        /// Straight into the world with no select: -token, -play, and every
        /// rig except one that asks for the select (-uiSelectPlay, the
        /// headless sign-in → select → world path, which reads the session
        /// in sa.cfg as a player's run does).
        /// </summary>
        private bool SkipsSelect => Arg("-token") != null || Flag("-play") || (Rigged && Arg("-uiSelectPlay") == null);

        /// <summary>One notch of the master volume (0 = none): the station has no settings page, only these keys.</summary>
        private float StepVolume(int notches)
        {
            if (notches != 0)
            {
                _settings.Master = Mathf.Clamp(Mathf.Snapped(_settings.Master + 0.1f * notches, 0.1f), 0f, 1f);
                _settings.ApplyVolume();
                _settings.Save();
            }
            return _settings.Master;
        }

        /// <summary>Window mode, canvas scale, volumes and look speed from the settings.</summary>
        private void ApplyInterface()
        {
            var window=GetTree().Root;
            if (!Mathf.IsEqualApprox(window.ContentScaleFactor,_settings.UiScale))
                window.ContentScaleFactor=_settings.UiScale;
            GameUI.ApplyText(_ui.Root,_settings.TextScale);
            _hudView.SetLayout(_settings);
            FactionMark.Palette=_settings.Combat.Palette;
            _combatFeed.Options=_settings.Combat;
            _viewModel.ReducedMotion=_settings.Combat.ReducedMotion;
            _hotbarView.SetLift(_settings.HudLift);
        }

        private void ApplySettings()
        {
            if (!Rigged) _settings.Apply(GetTree().Root);
            ApplyInterface();
            _settings.ApplyVolume();
            _fps.Sensitivity = FpsController.BaseSensitivity * _settings.MouseSensitivity;
            if (privateStation != null) privateStation.MouseSensitivity = _settings.MouseSensitivity;
        }

        /// <summary>GDD "Interaction" `ui_close_dist`: how far from its NPC an open counter survives.</summary>
        private const float CounterCloseDist = 5.0f;

        /// <summary>Phase 30: a cargo hold opens from board_dist (8 m), so it closes a little past it.</summary>
        private const float HoldCloseDist = 9f;

        private bool OutOfCounterRange(uint npc, float dist = CounterCloseDist)
        {
            if (!_views.TryGet(npc, out var v) || v.Root == null) return true;
            return Frame.Draw(_predictor.State.Pos).DistanceTo(v.Root.GlobalPosition) > dist;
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

        private void OnLootResult(CmdResult result)
        {
            string message = "";
            if (result.Ok)
            {
                _character.OnWallet(result.Body);
                var data = Newtonsoft.Json.Linq.JObject.Parse(result.Body);
                var items = new List<string>();
                if (data["items"] is Newtonsoft.Json.Linq.JObject receipt)
                    foreach (var entry in receipt.Properties())
                        items.Add($"{entry.Value} × {_character.Defs.ItemName(entry.Name)}");
                message = string.Join("   •   ", items);
            }
            else message = Reason(result.Body);
            _lootView.Receive(result,message);
            if (message.Length > 0)
            {
                _interact.Notice = message;
                _noticeUntil = Clock.Now + 2.5;
            }
        }

        /// <summary>Phase 12: the gather reply — a duration starts the bar, a refusal explains itself.</summary>
        private void OnGatherResult(CmdResult r)
        {
            if (!r.Ok) { _interact.Notice = UI.SalvageFeedback.Recovery(UI.Refusals.CodeOf(r.Body), Reason(r.Body)); _noticeUntil = Clock.Now + 2; return; }
            double dur = 0;
            bool hand = false;
            uint node = _interact.Target;
            try
            {
                var o = Newtonsoft.Json.Linq.JObject.Parse(r.Body);
                dur = (double?)o["duration"] ?? 0;
                hand = (bool?)o["hand"] ?? false;
                node = (uint?)o["node"] ?? node;
            }
            catch (Newtonsoft.Json.JsonException) { }
            if (dur <= 0) return;
            _channelStart = Clock.Now;
            _channelEnd = Clock.Now + dur;
            var nd = _views.TryGet(node, out var tv) ? _character.Defs.Node(tv.Label) : null;
            if (nd?.Skill == "salvaging" && tv.Root != null)
                _workFx = WorkEffect.Start(tv.Root, new Vector3(0,.85f,0), (float)dur, hand ? _viewModel : null);
            string tool = _character.Defs.ItemAsset(_character.Worn("tool")) ?? "";
            bool drill = !hand && tool.StartsWith("tool.drill", StringComparison.Ordinal);   // every drill has its own model
            if (drill && _assets.Has("review.rivet") && nd?.Id == "node.ore.copper" && tv.Model != null)
                _workFx = WorkEffect.Mine(tv.Root, tv.Model, Eye, (float)dur, _viewModel);
            _gatherHands = hand || drill || nd?.Skill == "salvaging";
            if (_gatherHands)
            {
            if (hand && nd?.Skill != "salvaging" && tv?.Model != null)
                _workFx = WorkEffect.Blows(tv.Root, tv.Model, Eye, (float)dur, _viewModel);
                _viewModel.Hold("");
                _viewModel.StartGather((float)dur, drill ? tool : null, !hand ? ViewModel.BarWork.None : nd?.Skill == "salvaging" ? ViewModel.BarWork.Pry : ViewModel.BarWork.Strike);
            }
            _channelLabel = nd?.Skill == "salvaging" ? (hand ? "prying" : "cutting") : hand ? "mining" : "drilling";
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
                    // Phase 30: hold F on a vehicle opens its cargo hold (the chest panel).
                    _holdTarget = 0;
                    OpenHold(hv);
                }
                else if (vehicle && !held)
                {
                    // A tap: the seat the prompt spoke of; on "occupied" the
                    // seat_result handler walks down the passenger seats.
                    _holdTarget = 0;
                    EnterVehicle(hv);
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

        /// <summary>Phase 30: a vehicle's hold in kg.</summary>
        private double CargoOf(EntityView v) => _character.Defs.Vehicle(v.Label)?.Cargo ?? 0;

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
            if (station != "") { OpenStation(v.Id, station, v.Def); return; }
            _chestView.OpenOn(v.Id);
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
        }

        /// <summary>Phase 23: place / chest_put / chest_take / pick_up replies.</summary>
        private void OnStructureResult(CmdResult r)
        {
            if (!r.Ok)
            {
                string why = Reason(r.Body);
                if (r.Opcode != Op.PickUp && ReasonCode(r.Body) == "locked" && _chestView.Open && DoorShut(_chestView.Chest, 0)) { _chestView.Show(false); return; }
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
                    _handbook?.Placed(StructureRules.LastPlaceItem);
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
        private void OpenStation(uint npc, string station, string structure = "")
        {
            _benchView.List.Starter = structure is "structure.fieldbench" or "structure.kiln";
            _benchView.Bench = npc;
            _benchView.Station = station;
            _benchView.Status = "";
            _benchView.Show(true);
            if (_locker == null) ToggleLocker(false);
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
            if (r.Ok && ReadBenchOrder(r.Body, out var station))
            {
                // The panel stays: the next order goes in right behind this one.
                int taken = (int?)Newtonsoft.Json.Linq.JObject.Parse(r.Body)["orders"] ?? 0;
                _benchView.Status = taken == 0 ? "" : _views.OrderAt(station)?.Stored > 0
                    ? "Your backpack is full   /   The rest stays in the table" : "Taken to your backpack";
                if (_benchView.Open) _benchView.Rebuild();
                _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                return;
            }
            if (!r.Ok)
            {
                string why = ReasonCode(r.Body) == "too_many" ? "you own five vehicles already, that is the most" : Reason(r.Body);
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

        private bool ReadBenchOrder(string body, out string station)
        {
            var data = Newtonsoft.Json.Linq.JObject.Parse(body);
            station = null;
            foreach (string key in new[] { "bench", "forge" })
            {
                if (!data.TryGetValue(key, out var token)) continue;
                station = key;
                var next = token.ToObject<BenchOrder>();
                var current = _views.OrderAt(key);
                if (!BenchOrder.Same(current,next)) _views.ShowOrder(key,next);
            }
            return station != null;
        }

        private WorkEffect _workFx;
        private bool _gatherHands;
        private void ClearWork()
        {
            if (GodotObject.IsInstanceValid(_workFx)) _workFx.QueueFree();
            _workFx = null;
            _gatherHands = false;
            _viewModel.StopGather();
        }

        private void StartCraftUnit()
        {
            _channelStart = Clock.Now;
            _channelEnd = Clock.Now + _craftUnit;
            ClearWork();
            _viewModel.Hold("");
            _viewModel.StartAssembly((float)_craftUnit);
            _channelLabel = UI.CraftRules.BarText(_craftItem, _craftDone + 1, _craftQty);
        }

        /// <summary>Phase 22: craft_end — a "done" advances n/m (or ends the run), anything else ends it with the reason.</summary>
        private void OnCraftEnd(ChannelEnd e)
        {
            if (e.Reason == "done")
            {
                _craftDone++;
                _interact.Notice = _character.Defs.Vehicle(e.Item) is { } made ? $"{made.Name} built, and marked on your compass"
                    : e.Qty > 0 ? $"+{e.Qty} {_character.Defs.ItemName(e.Item)}" : "nothing came out";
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
            ClearWork();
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
            ClearWork();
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

        private void CloseLocker()
        {
            if (_locker == null) return;
            _hotbarView.Dock(null);
            _locker.Root.Hide();
            _locker.Root.QueueFree();
            _locker.Chest?.Show(false);
            _locker = null;
        }

        private void ToggleLocker(bool inspect)
        {
            if (_locker != null)
            {
                if (!_locker.InSection && _locker.Inspecting == inspect) CloseLocker();
                else _locker.Show(inspect);
                return;
            }
            _locker = new EquipmentLocker(_ui.Root,_character,_icons,_assets) {
                Hotbar = _hotbarView, Paired = CounterOpen, Loot = _lootView.Open ? _lootView : null,
                PilotName = () => CharacterView.SheetName(_views.LabelOf(_net.EntityId),_character.Name),
                Chest = _chestView.Open ? _chestView : null,
                Close = CloseLocker,
                Queues = () => {
                    _locker.ShowSection("Production queues",body => {
                        GameUI.Text(body,"Orders continue while you are away. Each timer shows time until pickup.",GameUI.Ice,20);
                        var tables = Styles.Row(16);
                        body.AddChild(tables);
                        foreach (string station in new[] { "bench","forge" })
                        {
                            var card = GameUI.Card(tables,16);
                            card.AddChild(new QueueStrip {
                                Station = station=="bench" ? "Workbench" : "Forge",
                                Table = () => _views.OrderAt(station), Defs=_character.Defs, Icons=_icons,
                                Capacity=Proficiency.WorkshopLimit(_skills.Level("construction"))
                            });
                        }
                        GameUI.Text(body,"Use Take all at a matching station to collect. Public stations are in Haven Port’s Foundry.",GameUI.Paper,19,true);
                        GameUI.Text(body,"Open each automated machine to manage its own jobs, inputs and output storage.",GameUI.Soft,18,true);
                    });
                    _net.Send(Character.RefreshCmd(NextCmdSeq()));
                    _net.Send(Encode.Cmd(NextCmdSeq(),Op.Skills,"{}"));
                },
                Skills = () => {
                    _locker.ShowSection("Skills & unlocks", _skillsView.FillTab);
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
                },
                Equip = (st,slot) => _net.Send(_character.EquipCmd(NextCmdSeq(),slot,st)),
                Remove = slot => _net.Send(_character.UnequipCmd(NextCmdSeq(),slot)),
                Drop = st => _net.Send(GradeRules.DropCmd(NextCmdSeq(),st,st.qty)),
                Use = st => {
                    var def = _character.Defs.Item(st.item);
                    if (def?.Kind == "structure") _net.Send(StructureRules.PlaceCmd(NextCmdSeq(),st.item));
                    else if (def?.Consumable != null) _net.Send(Character.UseCmd(NextCmdSeq(),st.item));
                },
                Sell = _interact.ShopOpen ? st => {
                    if (_character.Defs.SellPrice(st.item)<=0) { _interact.Notice="no one buys that"; return; }
                    _net.Send(_interact.SellCmd(NextCmdSeq(),st,Godot.Input.IsKeyPressed(Key.Shift)?st.qty:1));
                } : null,
                Stats = () => {
                    _locker.ShowSection("Character stats",body=>_sheetView.FillStats(body,true));
                    _net.Send(Encode.Cmd(NextCmdSeq(),Op.Skills,"{}"));
                },
                Craft = () => {
                    _locker.ShowSection("Craft by hand", body => {
                        if (HavenWorkshopHint(false) is { Length: > 0 } hint)
                            body.AddChild(FrontierHud.Line(hint, 17, true));
                        _bagsView.Craft.Workshop(body,(item,runs) => {
                            _handbook.SelectItem(item,runs);
                            _locker?.Handbook?.Invoke();
                        });
                    });
                    _net.Send(Encode.Cmd(NextCmdSeq(),Op.Skills,"{}"));
                },
                Handbook = () => {
                    _locker.ShowSection("Crafting handbook", _handbook.Fill);
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.Skills, "{}"));
                },
                Vehicles = () => _locker.ShowSection("Your vehicles", _garage.Fill)
            };
            _locker.Show(inspect);
            _net.Send(Character.RefreshCmd(NextCmdSeq()));
        }

        private void ToggleGameMenu()
        {
            if (_settingsView.Open || _controlsView.Open)
            {
                _settingsView.Show(false);
                _controlsView.Show(false);
                _gameMenu.Show(true);
            }
            else if (ModalOpen || _map.Open) CloseAllPanels();
            else _gameMenu.Show(true);
        }

        private void CloseAllPanels()
        {
            CloseLocker();
            foreach (ModalView m in new ModalView[] { _lootView, _sheetView, _bagsView, _shopView, _marketView, _journalView, _partyView, _skillsView, _gameMenu, _benchView, _settingsView, _chestView, _deliverView, _controlsView, _emoteView, _leaveView })
                if (m != null && m.Open) m.Show(false);
            Phase33Close();
            Phase32Close();
            WarClose();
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
            _net.Connect(TravelUrl(ResolveServerUrl()), PlayerName, token);
        }

        /// <summary>
        /// The teardown half of Reconnect: the socket gone, a fresh client
        /// waiting, everything derived from OUR identity reset. The world's
        /// views stand -- the next session's spawns reuse them.
        /// </summary>
        private void LeaveWorld()
        {
            CloseStation();
            _views?.ShowOrder("bench",null);
            _views?.ShowOrder("forge",null);
            _map?.ResetGuide();
            _landingWork?.Dispose();
            _landingWork = null;
            CloseLocker();
            _net.Dispose();
            _dragging = 0;
            _views?.NoDrags();
            _predictor.Reset();
            _rover.Reset();
            _ship.Reset();
            _timeline.Clear();
            _seat = 0;
            _takenLines.Clear();
            _fightUntil = 0;
            ForgetLocks();
            _takenSince = -1;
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
            EndWaiting(play: false);
            LeaveWorld();
            _gotSnapshot = false;
            _selectBorn = false;
            OpenSelect(fake: false);
        }

        /// <summary>A select exists to go back to: a signed-in session, not a rig token (or the rig asks for the button).</summary>
        private bool CanLeaveToSelect() => Flag("-uiMenuChars") || (Identity("session") != "" && Arg("-token") == null);

        /// <summary>-uiShot with -uiChars: the select's photograph, after -uiShotAfter (2 s) and two drawn frames.</summary>
        private async System.Threading.Tasks.Task SaveSelectShot(string path)
        {
            double wait = double.Parse(Arg("-uiShotAfter") ?? "2", CultureInfo.InvariantCulture);
            await ToSignal(GetTree().CreateTimer(wait), SceneTreeTimer.SignalName.Timeout);
            if (Arg("-uiStageDrag") is string dx) _stage?.Drag(float.Parse(dx, CultureInfo.InvariantCulture));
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
            var icons = new Icons("art");
            Check("icons: an item's file is in the folder, and an id that leads out of it has none",
                icons.FileOf("att.mag_ext-2.x") == System.IO.Path.Combine("art", "icons", "att.mag_ext-2.x.png")
                && Array.TrueForAll(new[] { null, "", "../x", "a/b", "\\\\host\\share\\x", "C:\\x", "x:y" }, id => icons.FileOf(id) == null));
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

            // From afar somebody is one mesh (OneBody.cs): as large as they are, and all they wear is in it.
            string shapes = OneBody.ShapesWrong();
            Check($"one body: the plain shapes are as the engine's{(shapes == null ? "" : ": " + shapes)}", shapes == null);
            var bare = OneBody.Try(new EntityView { Type = EntityType.Npc, Label = "bare", Model = b });
            worn["back"] = "pack.scout"; worn["head"] = "armor.helmet.scout";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            var packed = OneBody.Try(new EntityView { Type = EntityType.Npc, Label = "packed", Model = b });
            Check($"one body: {bare} bare, {packed} with a pack and a helmet", bare.had > 1000 && bare.left < bare.had && bare.box.Size.Y is > 1.6f and < 2 && bare.box.Position.Y is > -.05f and < .05f
                && packed.had > bare.had + 500 && packed.box.Size.Z > bare.box.Size.Z + .08f && packed.box.End.Y > bare.box.End.Y);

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

        /// <summary>#161: each recipe keeps its own quantity, pressed on the panel's own buttons, by hand and at a station.</summary>
        private static void CraftQuantityChecks(Action<string, bool> Check)
        {
            var defs = Defs.Parse("{}");
            defs.Recipes = new List<RecipeDef>();
            foreach (string id in new[] { "hand.a", "hand.b", "forge.a", "forge.b" })
                defs.Recipes.Add(new RecipeDef { Id = id, Name = id, Station = id.Split('.')[0], Skill = "smithing", Level = 1, Seconds = 6, Output = new ItemQtyDef { Item = "mat.parts", Qty = 1 } });
            var sent = new List<string>();
            ushort seq = 0;
            var list = new UI.CraftList(new Character { Defs = defs }, new SkillSheet(), null, () => ++seq,
                b => { string t = System.Text.Encoding.UTF8.GetString(b); sent.Add(t[t.IndexOf('{')..]); });
            VBoxContainer panel = null;
            string station = "hand";
            uint npc = 0;
            void Rebuild() { panel?.Free(); panel = new VBoxContainer(); list.Fill(panel, station, npc, () => { }); }
            void Press(string text, int times = 1)
            {
                for (int i = 0; i < times; i++)
                {
                    foreach (Node n in panel.FindChildren("*", "Button", true, false))
                        if (n is Button b && b.Text == text) { b.EmitSignal(BaseButton.SignalName.Pressed); break; }
                    Rebuild();
                }
            }
            string Craft() { sent.Clear(); Press("Craft"); return string.Join(" ", sent); }
            string Want(string recipe, int qty) => UI.CraftRules.CmdBody(npc, recipe, qty);
            foreach (var (st, id) in new[] { ("hand", 0u), ("forge", 77u) })
            {
                (station, npc) = (st, id);
                string a = st + ".a", b = st + ".b";
                Rebuild();
                Press(a); Press("+", 2);
                Check($"craft {st}: a recipe set to three sends three", Craft() == Want(a, 3));
                Press(b);
                Check($"craft {st}: the next recipe starts at one", Craft() == Want(b, 1));
                Press("+");
                Check($"craft {st}: and keeps its own two", Craft() == Want(b, 2));
                Press(a);
                Check($"craft {st}: back at the first, still three", Craft() == Want(a, 3));
                Press("+", 12);
                Check($"craft {st}: ten at most", Craft() == Want(a, 10));
                Press("−", 14);
                Check($"craft {st}: one at least", Craft() == Want(a, 1) && list.QtyOf(b) == 2);
            }
            panel.Free();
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
            string Service(string id) => FrontierHud.ServiceFor(defs, new EntityView { Type = EntityType.Npc, Label = id });
            Check("Haven: only job contacts and usable services have interaction badges",
                Service("npc.quartermaster") == "Vex" && Service("npc.dispatcher") == "Oru" &&
                Service("npc.mira") == "Mira" && Service("npc.bank") == "Bank" && Service("npc.workbench") == "Workbench" &&
                Service("npc.anvil") == "Forge" && Service("npc.grunt") == null && Service("npc.haven.porter") == null);
            var bag = new Dictionary<string, int> { ["mat.ingot.iron"] = 5, ["mat.parts"] = 1, ["mat.scrap"] = 2 };
            int Held(string i) => bag.TryGetValue(i, out int n) ? n : 0;
            string Name(string id) => UI.CraftRules.SkillName(defs, id);
            var plate = recipes[1];
            var talker = Defs.Parse("{\"npcs\":{\"npc.tam\":{\"name\":\"Tam\",\"kind\":\"shop\",\"verb\":\"talk\"},\"npc.grunt\":{\"name\":\"Grunt\",\"kind\":\"melee\"}}}");
            FrontierHud.Icon? Icon(ushort type, string label, uint corpse = 0, string def = "") =>
                FrontierHud.IconFor(talker, new EntityView { Type = type, Label = label, Def = def, CorpseSource = corpse, Health = 10 }, false);
            Check("icons: over what can be used, none over a grunt or a passing player",
                Icon(EntityType.Npc, "npc.tam") is { Glyph: FrontierHud.Glyph.Talk, Name: "Tam" } && Icon(EntityType.Npc, "npc.grunt") == null
                && Icon(EntityType.Player, "Kade") == null && Icon(EntityType.Loot, "mat.scrap") is { Glyph: FrontierHud.Glyph.Bag }
                && Icon(EntityType.Loot, "mat.scrap", 7, "npc.grunt") is { Name: "Grunt" } && Icon(EntityType.Vehicle, "vehicle.rover") is { Glyph: FrontierHud.Glyph.Vehicle });
            // A body 2 m ahead, from a standing eye: on it, a metre to its side, and up at the horizon.
            Vector3 stand = new(0, 1.7f, 0), lies = new(0, 0, -2);
            float Off(Vector3 at) => Interaction.OffAim(stand, (at - stand).Normalized(), lies, Vector3.Up, .4f, .8f);
            Check("aim: a body counts over its whole length, not at one point",
                Off(lies) == 0 && Off(lies + Vector3.Right * .7f) < 1 && Off(lies + Vector3.Right * 1.2f) < 20 && Off(new Vector3(0, 1.7f, -9)) > 1
                && Off(new Vector3(0, 1.7f, 9)) > 90);
            Check("icons: a structure's note says whose it is and what holding does, not the key",
                Interaction.StructureNote(defs, "structure.chest", "Kade", false) == "Kade's" && Interaction.StructureNote(defs, "structure.chest", "Kade", true) == "Hold to pick up"
                && Interaction.StructureNote(defs, "site.dock", "Kade", false, 43) == "43 %  ·  Kade's");
            var lvl2 = UI.CraftRules.Check(plate, 1, Held, _ => 2, Name);
            Check("craft: level short greys with NEEDS SMITHING 3", !lvl2.Ok && lvl2.Reason == "NEEDS SMITHING 3");
            var ok1 = UI.CraftRules.Check(plate, 1, Held, _ => 3, Name);
            Check("craft: level met and inputs held is live", ok1.Ok && ok1.Reason == "");
            Check("craft: counts are have/need for qty 1", ok1.Inputs.Count == 2 && ok1.Inputs[0].Have == 5 && ok1.Inputs[0].Want == 2 && ok1.Inputs[1].Have == 1 && ok1.Inputs[1].Want == 1);
            var ok2 = UI.CraftRules.Check(plate, 2, Held, _ => 3, Name);
            Check("craft: qty 2 needs 4 ingots, 2 parts — parts short marks missing materials",
                !ok2.Ok && ok2.MissingMaterials && ok2.Reason == "MISSING MATERIALS" && ok2.Inputs[0].Want == 4 && ok2.Inputs[1].Want == 2 && ok2.Inputs[1].Short && !ok2.Inputs[0].Short);
            Check("craft: the input line reads have/need", UI.CraftRules.InputLine(null, ok2) == "5/4 mat.ingot.iron  ·  1/2 mat.parts");
            var hand = UI.CraftRules.Check(recipes[0], 1, Held, _ => 1, Name);
            Check("craft: scrap 2 of 3 flags the hand row red", !hand.Ok && hand.MissingMaterials && hand.Reason == "MISSING MATERIALS" && hand.Inputs[0].Have == 2 && hand.Inputs[0].Want == 3);
            Check("craft: the level outranks the inputs", UI.CraftRules.Check(plate, 9, Held, _ => 1, Name) is { Reason: "NEEDS SMITHING 3", MissingMaterials: false });
            Check("craft: an old row's skill is Engineering", UI.CraftRules.SkillOf(recipes[4]) == "engineering");
            Check("craft: the skill label", UI.CraftRules.SkillLabel(Name("smithing"), 3) == "SMITHING 3");
            Check("craft: the seconds", UI.CraftRules.Seconds(6) == "6 s" && UI.CraftRules.Seconds(1.5) == "1.5 s" && UI.CraftRules.Seconds(0) == "");
            Check("craft: the bar reads MAKING STEEL PLATE 2/4", UI.CraftRules.BarText("Steel Plate", 2, 4) == "MAKING STEEL PLATE 2/4");
            Check("craft: the cmd body clamps qty to 1–10, npc 0 is the hands",
                UI.CraftRules.CmdBody(0, "recipe.parts", 14) == "{\"npc\":0,\"recipe\":\"recipe.parts\",\"qty\":10}");

            CraftQuantityChecks(Check);
            // #475: a table with one order done, one running and one waiting.
            var table = Newtonsoft.Json.JsonConvert.DeserializeObject<BenchOrder>("{\"Recipe\":\"a\",\"Units\":1,\"Duration\":3,\"Remaining\":0,\"Limit\":5,\"Queue\":[{\"Recipe\":\"b\",\"Units\":2,\"Duration\":60,\"Remaining\":30},{\"Recipe\":\"c\",\"Units\":1,\"Duration\":60,\"Remaining\":90}]}");
            Check("queue: the table shows the running order, what is next and what is stored",
                table.Current.Recipe == "b" && table.Working == 2 && table.Stored == 1 && table.Limit == 5 && Mathf.Abs(table.Current.Progress - .5f) < .05f && table.Queue[1].Progress == 0);
            Check("queue: a change behind the first order is a change",
                BenchOrder.Same(table, table) && !BenchOrder.Same(table, null)
                && !BenchOrder.Same(table, new BenchOrder { Recipe = "a", Units = 1, Duration = 3, Limit = 5 }));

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
            Check("load: event 0x0021 is u16 supply, u16 raw", EventId.Load == 0x0021 && !LoadEvent.TryParse(new byte[3], out _)
                && LoadEvent.TryParse(new byte[] { 20, 0, 1, 2 }, out LoadEvent hold) && hold.Supply == 20 && hold.Raw == 513);
            Check("load: a full hold fills every place of the bed, one case is never lost beside many",
                VehicleLoad.Drawn(20, 5) == (20, 5) && VehicleLoad.Drawn(200, 0) == (VehicleLoad.Places, 0) && VehicleLoad.Drawn(999, 1) == (VehicleLoad.Places - 1, 1) && VehicleLoad.Drawn(1, 999) == (1, VehicleLoad.Places - 1)
                && Enumerable.Range(0, VehicleLoad.Places).Select(VehicleLoad.Place).Distinct().Count() == VehicleLoad.Places);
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
                var stacks = new System.Collections.Generic.List<ItemStack>(c29.Inventory);
                Check("backpack: find maker and preserve exact instance",
                    EquipmentLocker.OrganizeBag(d29,stacks,"kAde",1,0).Single().uid == -8);
                Check("backpack: sort quality, wear and quantity without moving the original stacks",
                    EquipmentLocker.OrganizeBag(d29,stacks,"",0,2)[0].uid == -8 &&
                    EquipmentLocker.OrganizeBag(d29,stacks,"",5,5).Single().uid == -8 &&
                    EquipmentLocker.OrganizeBag(d29,stacks,"",0,3)[0].qty == 90 && stacks[0].uid == 7);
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
            var combatPrefs=new CombatOptions();
            Check("combat accessibility: original sight and all feedback enabled by default",
                combatPrefs.Palette==0 && combatPrefs.Shape==0 && combatPrefs.Size==1 && combatPrefs.ColorIndex==0 &&
                !combatPrefs.ReducedMotion && combatPrefs.Markers && combatPrefs.Incoming && combatPrefs.Numbers &&
                combatPrefs.Chime && combatPrefs.News && combatPrefs.Armor);
            using (var config=new ConfigFile())
            {
                combatPrefs.Incoming=false;
                combatPrefs.Armor=false;
                combatPrefs.Chime=false;
                combatPrefs.Save(config);
                config.SetValue("settings","crosshair_size",99);
                config.SetValue("settings","combat_palette",-1);
                config.SetValue("settings","crosshair_shape",99);
                var loaded=new CombatOptions();
                loaded.Load(config);
                Check("combat accessibility: constrain invalid values and keep alerts independent",
                    loaded.Size==1.5f && loaded.Palette==0 && loaded.Shape==CombatOptions.Shapes.Length-1 &&
                    !loaded.Incoming && !loaded.Armor && !loaded.Chime && loaded.Markers && loaded.News && loaded.Numbers);
            }
            for (int i=0; i<CombatOptions.Palettes.Length; ++i)
                Check($"combat accessibility: distinct team colors in {CombatOptions.Palettes[i]}",
                    FactionMark.Tint(Stance.Friend,i)!=FactionMark.Tint(Stance.Enemy,i) &&
                    FactionMark.Tint(Stance.Neutral,i)!=FactionMark.Tint(Stance.Friend,i) &&
                    FactionMark.Tint(Stance.Neutral,i)!=FactionMark.Tint(Stance.Enemy,i));
            var feedbackRoot=new Control { Size=new(1280,720) };
            try
            {
                var feed=new CombatFeed(feedbackRoot);
                feed.Options.Markers=feed.Options.Incoming=feed.Options.Numbers=false;
                int controls=feedbackRoot.GetChildCount();
                feed.Damage(Vector3.Zero,12,false);
                feed.HitMarker(false,false,true,true);
                feed.Incoming(0);
                feed.Tick(null); // No number to project when disabled.
                Check("combat accessibility: muting ticks, arcs and numbers preserves armor text",
                    feedbackRoot.GetChildCount()==controls && !feed.MarkerHeld &&
                    !AssetRegistry.Descendants<ColorRect>(feedbackRoot).Any(c=>c.Visible) &&
                    AssetRegistry.Descendants<Label>(feedbackRoot).Any(l=>l.Visible && l.Text=="STOPPED"));
                feed.Options.Armor=false;
                feed.Options.Markers=feed.Options.Incoming=true;
                feed.HitMarker(false,false,true);
                feed.Incoming(0);
                feed.Tick(null);
                Check("combat accessibility: four ticks and one incoming sector without armor text",
                    AssetRegistry.Descendants<ColorRect>(feedbackRoot).Count(c=>c.Visible)==5 &&
                    !AssetRegistry.Descendants<Label>(feedbackRoot).Any(l=>l.Visible));
            }
            finally { feedbackRoot.Free(); }
            Check("accessibility: large panels fit small canvases and never upscale on wide displays",
                GameUI.Fit(new(1280,720),new(1870,776))*1870 <=1248.01f &&
                GameUI.Fit(new(1920,720),new(1080,900))*900 <=688.01f &&
                GameUI.Fit(new(2560,1440),new(1330,886))==1);
            var layoutTest=new Settings { UiScale=1.5f,TextScale=1.2f,Compact=true,ObjectiveLeft=true,
                EdgeInset=.35f,HudLift=1,Master=.4f,MouseSensitivity=2,DisplayMode=2 };
            layoutTest.ResetInterface();
            Check("accessibility: resetting layout preserves controls, sound and display mode",
                layoutTest.UiScale==1 && layoutTest.TextScale==1 && !layoutTest.Compact && !layoutTest.ObjectiveLeft &&
                layoutTest.EdgeInset==0 && layoutTest.HudLift==0 && layoutTest.Master==.4f &&
                layoutTest.MouseSensitivity==2 && layoutTest.DisplayMode==2);
            Check("shop: item, type and slot search ignores case and outer spaces",
                ShopView.Matches("Pulse Rifle","weapon","primary"," PULSE ") &&
                ShopView.Matches("Pulse Rifle","weapon","primary","Weapon") &&
                ShopView.Matches("Pulse Rifle","weapon","primary","PRIMARY") &&
                ShopView.Matches("Pulse Rifle","weapon","primary","") &&
                !ShopView.Matches("Pulse Rifle","weapon","primary","helmet"));
            Check("binds: defaults are WASD, F interacts, 1 is hotbar 1", Binds.Of("forward") == Key.W && Binds.Of("left") == Key.A
                && Binds.Of("interact") == Key.F && UI.Hotbar.Keys[0] == Key.Key1 && UI.Hotbar.SlotFor(Key.Q, false) == 5);
            Binds.Set("interact", Key.E);
            Check("binds: a taken key swaps (E interacts, hotbar 7 takes F)", Binds.Of("interact") == Key.E && Binds.Of("hotbar7") == Key.F
                && UI.Hotbar.SlotFor(Key.F, false) == 6 && UI.Hotbar.SlotFor(Key.E, false) == -1 && UI.Hotbar.Label(6) == Binds.Name(Key.F));
            Binds.Set("forward", Key.Up);
            Check("binds: a free key moves, nothing else changes", Binds.Of("forward") == Key.Up && Binds.Of("back") == Key.S);
            Binds.Reset();
            Check("binds: reset restores every default", Binds.Name(Key.W).Length > 0 &&
                System.Array.TrueForAll(Binds.Table, row => Binds.Of(row.Id) == row.Default));
            Check("binds: B opens backpack and character without a separate sheet shortcut",
                Binds.Of("bags") == Key.B && !System.Array.Exists(Binds.Table, row => row.Id == "sheet"));
            Check("binds: crouch is Ctrl, which boosts a ship, and roll is C, which nothing else has", Binds.Of("crouch") == Key.Ctrl && Binds.Of("ship_boost") == Key.Ctrl
                && System.Array.FindAll(Binds.Table, row => row.Default == Key.C).Length == 1);
            Binds.Set("roll", Key.Ctrl);
            Check("binds: roll on Ctrl swaps with crouch and leaves the ship alone", Binds.Of("roll") == Key.Ctrl && Binds.Of("crouch") == Key.C && Binds.Of("ship_boost") == Key.Ctrl);
            Binds.Reset();
            MovesChecks(Check);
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
            float surface = me.AngleTo(bag) * me.Length();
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
            TravelChecks(Check);

            // Leaving while a worker reads a model: the game waits for it (#362).
            IEnumerator<bool> reading = new AssetRegistry(null).PrepareModel("char.player").GetEnumerator();
            Check("quit: waits for a model that is half read", reading.MoveNext() && AssetRegistry.FinishReading(5000) && !reading.MoveNext());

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
            string linear = Look.Linear("uniform sampler2D t : source_color, repeat_enable; uniform vec4 p : source_color; void fragment() { if (true) { ALBEDO = p.rgb; } } void light() { }");
            Check("look: a shader's colour hints go, and ALBEDO is converted once, last in fragment()",
                !linear.Contains("source_color") && linear.Contains("t : repeat_enable;")
                && linear.IndexOf("ALBEDO=mix(") > linear.IndexOf("p.rgb; }") && linear.IndexOf("ALBEDO=mix(") < linear.IndexOf("void light")
                && linear.Split("ALBEDO=mix(").Length == 2 && !linear.Contains("EMISSION"));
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
            var sfx = new Sfx(null, AssetRegistry.ResolveArtRoot());
            Check("sfx: the bank loads, and has the pistol's shot and the deck's steps", sfx.Count > 0 && sfx.Has("shot.pistol") && sfx.Has("step.deck"));
            Check("sfx: the volume sliders' buses exist, at full by default",
                Array.TrueForAll(new[] { "Master", Sfx.Effects, Sfx.Ambience, Sfx.Interface },
                    b => AudioServer.GetBusIndex(b) >= 0 && AudioServer.GetBusVolumeDb(AudioServer.GetBusIndex(b)) == 0f));
            Sfx.SetVolume(Sfx.Ambience, 0f);
            bool muted = AudioServer.IsBusMute(AudioServer.GetBusIndex(Sfx.Ambience));
            Sfx.SetVolume(Sfx.Ambience, 1f);
            Check("sfx: a slider at 0 mutes its bus, and 1 gives it back",
                muted && !AudioServer.IsBusMute(AudioServer.GetBusIndex(Sfx.Ambience)));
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
            WarChecks(Check); // the supply war, Boot.War.cs
            HavenAtlas.SelfCheck(Check);
            HavenGrove.SelfCheck(Check);
            HavenRegion.SelfCheck(Check);
            HangarLift.SelfCheck(Check);
            LampChecks(Check); // Lamps.cs
            PlaytestChecks(Check); // the 2026-12-20 playtest fixes, Boot.Playtest.cs
            StructureChecks(Check);
            SiteChecks(Check);
            BindChecks(Check);
            ShipControlChecks(Check);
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
            // The site the select's account calls go to (the launcher has the same rule).
            Check("site: URL from the game URL",
                SiteUrl("wss://api.sunwarddivide.com/ws") == "https://api.sunwarddivide.com"
                && SiteUrl("ws://127.0.0.1:18080/ws") == "http://127.0.0.1:18080");
            // Phase 16: the character select's model (GDD "Character select").
            CharacterRow Row(string name, string body) => new CharacterRow { Token = "t-" + name, Name = name, Body = body, Credits = 10, LastSeenMs = 0 };
            var three = new List<CharacterRow> { Row("Kade", "char.ubc.f"), Row("Tam", "char.player"), Row("Vex", "char.player.f") };
            var ch = new Characters();
            Check("chars: starts Loading, PLAY dark", ch.Now == Characters.State.Loading && !ch.CanPlay);
            ch.Loaded(three);
            Check("chars: Loaded(3) is List, row 0 selected, PLAY lit, stage on row 0's body",
                ch.Now == Characters.State.List && ch.Selected == 0 && ch.CanPlay && ch.StageBody == BodyBuild.Preset('C').Id);
            ch.SelectToken = "t-Tam";
            ch.Loaded(three);
            Check("chars: reopen on last played pilot", ch.Selected == 1 && ch.CanPlay);
            ch.SelectToken = "deleted";
            ch.Loaded(three);
            Check("chars: missing last pilot falls back to first owned row", ch.Selected == 0);
            ch.Select(2);
            Check("chars: Select(2) stages row 2's body", ch.Selected == 2 && ch.StageBody == "char.player.f");
            var ce = new Characters();
            ce.Loaded(new List<CharacterRow>());
            Check("chars: Loaded(empty) opens Create, PLAY dark", ce.Now == Characters.State.Create && !ce.CanPlay);
            ch.NewCharacter();
            foreach (char frame in "BCD")
            {
                var build = BodyBuild.Preset(frame);
                var test = new Characters();
                test.Loaded(new[] { new CharacterRow { Name = "Pilot", Token = "pilot", Body = build.Id } });
                test.Edit(0);
                Check($"chars: {frame} loads unchanged", !test.Dirty && test.Build == build);
                test.SetBuild(new BodyBuild(frame, 0, 100));
                Check($"chars: {frame} can be edited", test.Dirty && BodyBuild.Parse(test.StageBody).Heavy == 100);
            }
            Check("chars: a new character starts balanced", ch.Now == Characters.State.Create && ch.StageBody == "char.player~B033033");
            ch.SetFemale(true);
            Check("chars: female stages the same build on her own body", ch.StageBody == "char.player.f~C033033");
            ch.SetBuild(new BodyBuild('C', 70, 10));
            ch.SetFemale(false);
            Check("chars: the build stays when the gender changes", ch.StageBody == "char.player~B070010");
            ch.SetFemale(true);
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
            // #216: the 4001 line is set before the rows load and survives them; PLAY stays lit (the retry).
            var cp = new Characters { Notice = Characters.AlreadyPlaying, SelectToken = "t-Tam" };
            cp.Loaded(three);
            Check("chars: a Notice survives Loaded, its row selected, PLAY lit", cp.Notice == Characters.AlreadyPlaying && cp.Now == Characters.State.List && cp.Selected == 1 && cp.CanPlay);
            var cg = new Characters { SelectToken = "t-gone" };
            cg.Loaded(three);
            Check("chars: a SelectToken not listed selects row 0", cg.Selected == 0);
            Check("chars: a fresh model has no Notice", new Characters().Notice == "");
            var cf = new Characters();
            cf.Fail("COULD NOT LOAD CHARACTERS · retry");
            Check("chars: Fail is Failed, PLAY dark", cf.Now == Characters.State.Failed && !cf.CanPlay && cf.Reason == "COULD NOT LOAD CHARACTERS · retry");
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
                && ed.Female && ed.Selected == 0);
            Check("chars: edit mode stages the row's body and the form's hair", ed.StageBody == BodyBuild.Preset('C').Id && ed.StageHair == "hair.long");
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
            LeaveChecks(Check); // Boot.Leaving.cs
            Check("death rule: an empty bag in contested space drops nothing", DeathRule.Text(false, new string[0], 0, 0).Contains("bag is empty, nothing drops"));
            Check("bag marker: the surface distance in metres",
                BagMarker(new Vector3(0, 150, 0), new Vector3(150 * Mathf.Sin(0.56f), 150 * Mathf.Cos(0.56f), 0)) == "YOUR BAG 84 m");
            {
                var blob = new EntityView { Type = EntityType.Npc, Label = "mob.blob.green_blob", Health = 10 };
                Check("Haven: only the mission archetype is marked", Haven.PestTarget(blob)
                    && !Haven.PestTarget(new EntityView { Type = EntityType.Npc, Label = "npc.grunt", Health = 10 })
                    && !Haven.PestTarget(new EntityView { Type = EntityType.Player, Label = blob.Label, Health = 10 }));
                blob.Health = 0;
                Check("Haven: zero health removes the marker", !Haven.PestTarget(blob));
                blob.Health = 10;
                blob.Dead = true;
                Check("Haven: dead targets stay unmarked", !Haven.PestTarget(blob));
                var hunter = new Character { Defs = Defs.Parse(
                    """{"items":{"weapon.sidearm":{"slot":"primary","weapon":{"magazine":12,"ammo_item":"ammo.cell"}}}}""") };
                var trackedJobs = new MissionLog();
                trackedJobs.State["a"] = new MissionStateRow { active = true };
                Check("Journal: first job tracked", trackedJobs.Tracked == "a");
                trackedJobs.State["b"] = new MissionStateRow { active = true };
                trackedJobs.ToggleTracking("b");
                Check("Journal: choose a different job", trackedJobs.Tracked == "b" && trackedJobs.State["a"].active);
                trackedJobs.ToggleTracking("b");
                Check("Journal: clear tracker without abandoning jobs", trackedJobs.Tracked == null && trackedJobs.State["b"].active);
                trackedJobs.ToggleTracking("a");
                trackedJobs.State["a"].active = false;
                Check("Journal: completed job leaves tracker", trackedJobs.Tracked == "b");
                Check("Haven: missing gun points to backpack", Haven.PestAction(hunter).Contains("Backpack"));
                hunter.Primary = "weapon.sidearm";
                hunter.Equipped["melee"] = "weapon.sword";
                hunter.WieldMelee = true;
                Check("Haven: switch from melee", Haven.PestAction(hunter).Contains("Switch"));
                hunter.WieldMelee = false;
                hunter.OnReload("""{"magazine":0,"reserve":0}""");
                Check("Haven: no cells points to Mira", Haven.PestAction(hunter).Contains("Mira"));
                hunter.OnReload("""{"magazine":0,"reserve":12}""");
                Check("Haven: empty gun with cells prompts reload", Haven.PestAction(hunter).Contains("Reload"));
                hunter.OnReload("""{"magazine":12,"reserve":0}""");
                Check("Haven: loaded gun needs no spare cells", Haven.PestAction(hunter).Contains("80 m west"));
                Check("Haven: hunt guidance respects target markers", Haven.PestAction(hunter).Contains("BLOB ▼")
                    && !Haven.PestAction(hunter, false).Contains("▼") && Haven.PestAction(hunter, false).Contains("80 m west"));
                var huntOffer = new MissionRow { count = 4, reward = 200 };
                Check("Haven: accepted hunt shows credit and automatic payout", JournalView.HuntSub(huntOffer, 2, "Reload")
                    == "Reload\n2 / 4 credited • 200 CR paid automatically at 4 kills");
            }
            {
                // The frontier's buildings stand where the server's solids of them do, near and far off.
                var reg = new AssetRegistry(null);
                foreach (string id in new[] { "struct.league.hopper", "struct.compact.portal", "struct.assembly.station" })
                {
                    string solids = reg.FileOf(id)?.Replace(".glb", ".solids.json");
                    if (solids == null || !System.IO.File.Exists(solids)) { Check($"KitTown: {id} and its solids are there", false); continue; }
                    var hard = new Aabb();
                    foreach (var o in Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(solids))["solids"])
                    {
                        float[] F(string k) => o[k].Select(x => (float)x).ToArray();
                        float[] c = F("center"), h = F("half"), q = F("quat");
                        var half = new Vector3(h[0], h[1], h[2]);
                        Aabb one = new Transform3D(new Basis(new Quaternion(q[0], q[1], q[2], q[3])), new Vector3(c[0], c[1], c[2])) * new Aabb(-half, half * 2);
                        hard = hard.Size == Vector3.Zero ? one : hard.Merge(one);
                    }
                    var stage = new Node3D();
                    foreach (int _ in new KitTown(reg).Build(stage, new[] { new Prop { Asset = id, QuatW = 1, Scale = 1 } })) { }
                    var drawn = stage.GetChildren().OfType<MultiMeshInstance3D>().Select(m => m.Multimesh.Mesh.GetAabb()).ToArray();
                    int want = reg.Has(id + ".lod1") ? 2 : 1;
                    // Both boxes have to reach further on the same side: turned about, they would be this far apart.
                    float off = drawn.Length == 0 ? 99 : drawn.Max(b => new Vector2(b.GetCenter().X - hard.GetCenter().X, b.GetCenter().Z - hard.GetCenter().Z).Length());
                    float lean = new Vector2(hard.GetCenter().X, hard.GetCenter().Z).Length();
                    Check($"KitTown: {id} is drawn round its solids ({drawn.Length} meshes, {off:F1} m off, {2 * lean:F1} m if turned about)", drawn.Length == want && lean > 2 && off < lean / 2);
                    stage.Free();
                }
                // What moves in a launch yard is a node of its own, with the end of its way (docs/INTERPLANETARY.md).
                foreach (var (id, name, end) in new[] { ("quay_platform", "hoist", new Vector3(0, 5.67f, 0)), ("quay_leaf", "bridge", new Vector3(0, 0, 12)),
                    ("quay_door", "door", new Vector3(-8.2f, 0, 0)), ("quay_gate", "gate", new Vector3(0, 2.4f, 0)) })
                {
                    var stage = new Node3D();
                    var town = new KitTown(reg);
                    foreach (int _ in town.Build(stage, new[] { new Prop { Asset = "struct.compact." + id, QuatY = 1, Scale = 1 } })) { }
                    KitTown.Part part = town.Parts.Count == 1 ? town.Parts[0] : null;
                    part?.Go(1);
                    Check($"KitTown: {id} is the part {name} and goes {end}", part?.Name == name && part.End.DistanceTo(end) < .01f
                        && part.Node.Position.DistanceTo(new Vector3(-end.X, end.Y, -end.Z)) < .01f && stage.GetChildCount() == 1);
                    stage.Free();
                }
                // What a kit script marks to turn (KitMoves.cs) is a name; one that does not read would only stand still.
                string where = System.IO.Path.GetDirectoryName(reg.FileOf("struct.assembly.basin") ?? "");
                var going = System.IO.Directory.Exists(where) ? System.IO.Directory.GetFiles(where, "*.glb")
                    .SelectMany(f => KitTown.Header(System.IO.File.ReadAllBytes(f), out _)["nodes"].Select(n => (string)n["name"] ?? "")).Where(n => n.StartsWith("go_") || n.StartsWith("work_") || n.StartsWith("stock_")).ToArray() : System.Array.Empty<string>();
                Check($"KitMoves: every part that is to move reads ({going.Length})", going.Length > 0 && going.All(n => KitMoves.Going(n) != null));
                Check("KitMoves: axes and metres are turned as the model is", KitMoves.Going("go_turn_z_1_2_3_40") == new Vector4(-1, 3, 2, 3540)
                    && KitMoves.Going("go_step_x_2.1_0_0_25") == new Vector4(2.1f, 0, 0, 7525) && KitMoves.Going("mark.flag") == null);
            }
            GD.Print(failed == 0 ? "OVERALL: PASS" : $"OVERALL: FAIL ({failed})");
            return failed == 0 ? 0 : 1;
        }
    }
}
