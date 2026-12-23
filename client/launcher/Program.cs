// Entry point. Velopack first, before anything can draw: an install, update
// or uninstall hook run (`--veloapp-*`) exits inside Run() and shows nothing.
// Then one of three modes:
//
//   SpaceAdventure [game args…]                       the launcher (Controller)
//   SpaceAdventure --selftest                         headless checks, exit 0/1
//   SpaceAdventure --shot <png> --state <s> [--login <s>] [--focus play] [--game stopped|missing]   the faked window to a PNG
//
// Every argument that is not the launcher's own is forwarded to the game on
// PLAY (`-- -serverUrl ws://…`), so a shortcut that pointed at the old
// single exe keeps working.
//
// One launcher per user (#201): the launcher mode first takes launcher.lock
// beside sa.cfg, held until the process exits. A second start finds it held,
// leaves launcher.show for the first one's window, and exits 0 having
// written nothing else: no log, no marker, no window, no game, no update.

using System;
using System.Collections.Generic;
using System.IO;
using Avalonia;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Headless;
using Avalonia.Markup.Xaml.Styling;
using Avalonia.Media;
using Avalonia.Styling;
using Avalonia.Themes.Fluent;
using Velopack;

namespace SpaceAdventure.Launch
{
    public static class Program
    {
        [STAThread]
        public static int Main(string[] args)
        {
            VelopackApp.Build().Run();

            if (Array.IndexOf(args, "--selftest") >= 0) return SelfTest.Run();
            if (Arg(args, "--shot") is string shot) return Shot(shot, Arg(args, "--state") ?? "checking", Arg(args, "--login"), Arg(args, "--focus"), Arg(args, "--game"));

            if (!TryLock(Path.Combine(SaCfg.UserDir(), LockFile), out _lock, out Unguarded))
            {
                LeaveSignal(Path.Combine(SaCfg.UserDir(), ShowFile));
                Console.Error.WriteLine("launcher: another launcher is running for this user; asked it to show its window, exiting");
                return 0;
            }

            // #207: without a libssl the window would open and the first HTTPS
            // call abort natively a second later, uncatchable and unlogged.
            // After the lock: a second start must not touch the first one's log.
            if (OperatingSystem.IsLinux()
                && NoSsl(LoadsLibrary, Environment.GetEnvironmentVariable("DOTNET_OPENSSL_VERSION_OVERRIDE")) is string[] noSsl)
            {
                Log.Open(Controller.LogFile());
                foreach (string line in noSsl) Log.Line(line, true);
                return 1;
            }

            App.Args = args;
            try
            {
                return Builder().UsePlatformDetect().StartWithClassicDesktopLifetime(args, Avalonia.Controls.ShutdownMode.OnExplicitShutdown);
            }
            catch (Exception e) when (!WindowUp)
            {
                // No window to say it in (#202): stderr and launcher.log.
                if (!Log.IsOpen) Log.Open(Controller.LogFile());
                foreach (string line in StartFailed(e, Environment.GetEnvironmentVariable("DISPLAY"), Environment.GetEnvironmentVariable("WAYLAND_DISPLAY")))
                    Log.Line(line, true);
                return 1;
            }
        }

        /// <summary>Set once the window is shown; a later crash is not a start failure and propagates as before.</summary>
        public static bool WindowUp;

        /// <summary>
        /// The two lines a launcher that could not open its window prints: why,
        /// naming what is missing where that can be told (no display, a system
        /// library), then the exception's own message.
        /// </summary>
        public static string[] StartFailed(Exception e, string display, string wayland)
        {
            Exception b = e.GetBaseException();
            string why =
                b is DllNotFoundException ? $"missing system library {MissingLibrary(b.Message)}, install it with your package manager"
                : !b.Message.Contains("XOpenDisplay", StringComparison.Ordinal) ? "unexpected error"
                : !string.IsNullOrEmpty(display) ? $"cannot connect to the X display {display}"
                : !string.IsNullOrEmpty(wayland) ? "no X display: WAYLAND_DISPLAY is set but DISPLAY is not, the launcher needs X11 or XWayland"
                : "no display: neither DISPLAY nor WAYLAND_DISPLAY is set";
            return new[]
            {
                $"launcher: cannot open its window: {why}",
                $"launcher: {b.GetType().Name}: {string.Join(" ", b.Message.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))}",
            };
        }

        /// <summary>
        /// The library a DllNotFoundException could not load: the first
        /// dependency the loader names by bare file name (libSkiaSharp failing
        /// on libfontconfig.so.1), else the quoted library itself.
        /// </summary>
        public static string MissingLibrary(string message)
        {
            int q = message.IndexOf('\''), q2 = q < 0 ? -1 : message.IndexOf('\'', q + 1);
            string named = q2 > q ? message.Substring(q + 1, q2 - q - 1) : "";
            foreach (string line in message.Split('\n'))
            {
                int c = line.IndexOf(": cannot open shared object file", StringComparison.Ordinal);
                if (c <= 0) continue;
                string lib = line.Substring(0, c).Trim();
                if (lib.IndexOf('/') < 0 && (named == "" || !lib.StartsWith(named, StringComparison.Ordinal))) return lib;
            }
            return named != "" ? named : "(unnamed)";
        }

        /// <summary>
        /// #207: the libssl names .NET 10's OpenSSL shim tries, in its order
        /// (dotnet/runtime release/10.0,
        /// src/native/libs/System.Security.Cryptography.Native/opensslshim.c,
        /// OpenLibraryOnce, Linux): DOTNET_OPENSSL_VERSION_OVERRIDE first as
        /// libssl.so.&lt;it&gt; when it is at most 32 bytes, then 3, 1.1,
        /// 1.0.2, 1.0.0, 10, 4. The shim takes the first that dlopens.
        /// </summary>
        public static List<string> SslNames(string versionOverride)
        {
            var names = new List<string>();
            if (versionOverride != null && System.Text.Encoding.UTF8.GetByteCount(versionOverride) <= 32)
                names.Add("libssl.so." + versionOverride);
            foreach (string v in new[] { "3", "1.1", "1.0.2", "1.0.0", "10", "4" }) names.Add("libssl.so." + v);
            return names;
        }

        /// <summary>
        /// The two lines for a host where none of SslNames loads, else null.
        /// Fails open: a loader that throws lets the launcher start, so a
        /// host the runtime would accept is never refused.
        /// </summary>
        public static string[] NoSsl(Func<string, bool> loads, string versionOverride)
        {
            List<string> names = SslNames(versionOverride);
            try
            {
                foreach (string name in names) if (loads(name)) return null;
            }
            catch (Exception) { return null; }
            return new[]
            {
                "launcher: cannot start: missing system library libssl (OpenSSL 3 or 1.1), install libssl3 (Ubuntu 24.04: libssl3t64) or openssl-libs (Fedora) with your package manager",
                $"launcher: none of {string.Join(", ", names)} could be loaded",
            };
        }

        /// <summary>dlopen by name, as the runtime's own loaders do; the handle is kept (the runtime opens the same one).</summary>
        public static bool LoadsLibrary(string name) => System.Runtime.InteropServices.NativeLibrary.TryLoad(name, out _);

        public const string LockFile = "launcher.lock", ShowFile = "launcher.show";

        /// <summary>Held, never read, for the process's life: a static so the GC cannot finalize it early.</summary>
        private static FileStream _lock;

        /// <summary>Why this launcher runs without the lock (Controller logs it), or null.</summary>
        public static string Unguarded;

        /// <summary>
        /// An exclusive handle on `path`. False only when another live process
        /// holds it: the OS drops the lock with its holder, so a file left by
        /// a crashed launcher does not block. Any other failure (an unwritable
        /// dir) is true with `held` null and `why` set: never lock the player out.
        /// </summary>
        public static bool TryLock(string path, out FileStream held, out string why)
        {
            held = null;
            why = null;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                held = new FileStream(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
                return true;
            }
            catch (IOException e) when (Held(e)) { return false; }
            catch (Exception e) { why = e.Message; return true; }
        }

        /// <summary>
        /// "Another handle holds it": Windows' share mode is ERROR_SHARING_VIOLATION
        /// (0x80070020); on Linux .NET takes flock(LOCK_EX | LOCK_NB) and the
        /// IOException carries the raw errno, EWOULDBLOCK (11).
        /// </summary>
        private static bool Held(IOException e) => OperatingSystem.IsWindows() ? (e.HResult & 0xFFFF) == 32 : e.HResult == 11;

        /// <summary>A second start's request: launcher.show beside the lock.</summary>
        public static void LeaveSignal(string path)
        {
            try { File.WriteAllText(path, ""); }
            catch (Exception) { /* the first launcher just stays where it is */ }
        }

        /// <summary>The show signal: true once per launcher.show left by a second start, which it deletes.</summary>
        public static bool TakeSignal(string path)
        {
            if (!File.Exists(path)) return false;
            try { File.Delete(path); }
            catch (Exception) { return false; }
            return true;
        }

        /// <summary>The launcher's own flags; everything else goes to the game.</summary>
        private static readonly HashSet<string> Own = new HashSet<string> { "--autoplay" };

        /// <summary>The arguments the game gets: ours removed, the rest in order.</summary>
        public static string[] GameArgs(string[] args)
        {
            var rest = new List<string>();
            foreach (string a in args) if (!Own.Contains(a)) rest.Add(a);
            return rest.ToArray();
        }

        public static string Arg(string[] args, string name)
        {
            for (int i = 0; i < args.Length - 1; i++)
                if (args[i] == name) return args[i + 1];
            return null;
        }

        /// <summary>The public door (docs/RUNBOOK.md), as the game's Boot.ResolveServerUrl.</summary>
        public const string PublicServerUrl = "wss://game.stevenholder.info/ws";

        /// <summary>-serverUrl, else SA_SERVER_URL, else the public door: the game resolves the same way.</summary>
        public static string ServerUrl(string[] args)
        {
            string url = Arg(args, "-serverUrl");
            if (url != null) return url;
            string env = Environment.GetEnvironmentVariable("SA_SERVER_URL");
            return string.IsNullOrEmpty(env) ? PublicServerUrl : env;
        }

        private static AppBuilder Builder() => AppBuilder.Configure<App>()
            .WithInterFont()
            .With(new FontManagerOptions { DefaultFamilyName = "fonts:Inter#Inter" });

        /// <summary>Avalonia offscreen (Skia): no display, for --shot and --selftest's button checks.</summary>
        public static void Headless() =>
            Builder().UseSkia().UseHeadless(new AvaloniaHeadlessPlatformOptions { UseHeadlessDrawing = false }).SetupWithoutStarting();

        /// <summary>
        /// --shot: the window in a named state with fake text, rendered offscreen
        /// with Skia (no display, no network), saved as a PNG at 1024×576.
        /// </summary>
        private static int Shot(string path, string state, string login, string focus, string game)
        {
            Headless();
            var launch = new Launcher();
            switch (state)
            {
                case "updating": launch.Found("1.0.42"); launch.Progress(37); break;
                case "restarting": launch.Found("1.0.42"); launch.Downloaded(); break;
                case "uptodate": launch.Current("1.0.42"); break;
                case "devbuild": launch.NotInstalled(); break;
                case "offline": launch.Failed("fake"); break;
                case "checking": break;
                default: Console.Error.WriteLine($"--state: unknown state {state}"); return 2;
            }
            var lg = new Login();
            const string email = "pilot@example.com";
            switch (login ?? "signedout")
            {
                case "signedout": break;
                case "busy": lg.Submit(false); break;
                case "signedin": lg.Remembered(email); break;
                case "failed": lg.Submit(false); lg.Fail(401); break;
                default: Console.Error.WriteLine($"--login: unknown state {login}"); return 2;
            }
            (string, string)? gameLine;
            switch (game)
            {
                case null: gameLine = null; break;
                case "stopped": gameLine = Controller.StoppedLine(139); break;
                case "missing": gameLine = Controller.CannotStartLine("MISSING", "libXrandr.so.2, install it with your package manager"); break;
                default: Console.Error.WriteLine($"--game: unknown state {game}"); return 2;
            }
            var w = new LauncherWindow(null, null, null, null, null);
            w.Set(launch, Controller.BuildLabel(null));
            w.SetLogin(lg);
            w.SetGame(gameLine);
            w.SetServer(Launcher.ServerLine(3));
            w.Show();
            if (focus == "play") w.FocusPlay(); // the keyboard-focus outline, for a shot
            Avalonia.Threading.Dispatcher.UIThread.RunJobs();
            using var frame = w.CaptureRenderedFrame();
            if (frame == null) { Console.Error.WriteLine("shot: nothing rendered"); return 1; }
            frame.Save(path, new Avalonia.Media.Imaging.PngBitmapEncoderOptions());
            Console.WriteLine($"shot: {path} {frame.PixelSize.Width}x{frame.PixelSize.Height} {launch.Now} {lg.Now}");
            return 0;
        }
    }

    public sealed class App : Application
    {
        public static string[] Args = Array.Empty<string>();

        public override void Initialize()
        {
            RequestedThemeVariant = ThemeVariant.Dark;
            Styles.Add(new FluentTheme());
        }

        public override void OnFrameworkInitializationCompleted()
        {
            if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
                new Controller(desktop, Args).Start();
            base.OnFrameworkInitializationCompleted();
        }
    }
}
