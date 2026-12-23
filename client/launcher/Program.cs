// Entry point. Velopack first, before anything can draw: an install, update
// or uninstall hook run (`--veloapp-*`) exits inside Run() and shows nothing.
// Then one of three modes:
//
//   SpaceAdventure [game args…]                       the launcher (Controller)
//   SpaceAdventure --selftest                         headless checks, exit 0/1
//   SpaceAdventure --shot <png> --state <s> [--login <s>] [--focus play]   the faked window to a PNG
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
            if (Arg(args, "--shot") is string shot) return Shot(shot, Arg(args, "--state") ?? "checking", Arg(args, "--login"), Arg(args, "--focus"));

            if (!TryLock(Path.Combine(SaCfg.UserDir(), LockFile), out _lock, out Unguarded))
            {
                LeaveSignal(Path.Combine(SaCfg.UserDir(), ShowFile));
                Console.Error.WriteLine("launcher: another launcher is running for this user; asked it to show its window, exiting");
                return 0;
            }
            App.Args = args;
            return Builder().UsePlatformDetect().StartWithClassicDesktopLifetime(args, Avalonia.Controls.ShutdownMode.OnExplicitShutdown);
        }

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
        private static int Shot(string path, string state, string login, string focus)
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
            var w = new LauncherWindow(null, null, null, null, null);
            w.Set(launch, Controller.BuildLabel(null));
            w.SetLogin(lg);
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
