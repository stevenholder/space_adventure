// --selftest: the launcher's checks that need no display, no network and no
// install -- the two models (moved here from the game's -selftest with them),
// the sa.cfg identity edit, the exit-code table, the stall guard, the lines a
// window that cannot open prints, the libssl and game-library checks, the
// single-launcher lock. Console runner, one line per check, exit 0/1, same
// shape as the game's -selftest.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Velopack;

namespace SpaceAdventure.Launch
{
    public static class SelfTest
    {
        /// <summary>A launcher button from the keyboard: a tab stop while enabled, Enter and Space press it.</summary>
        private static void ButtonChecks(Action<string, bool> Check)
        {
            Program.Headless();
            int pressed = 0;
            Btn b = Btn.Primary("PLAY", 22, () => pressed++);
            void Key(Avalonia.Input.Key k) => b.RaiseEvent(new Avalonia.Input.KeyEventArgs { RoutedEvent = Avalonia.Input.InputElement.KeyDownEvent, Key = k });
            Key(Avalonia.Input.Key.Enter);
            Key(Avalonia.Input.Key.Space);
            Key(Avalonia.Input.Key.A);
            Check("button: Enter and Space press it, another key does not", pressed == 2 && b.Focusable);
            b.Enabled = false;
            Key(Avalonia.Input.Key.Enter);
            Check("button: disabled is no tab stop and ignores Enter", pressed == 2 && !b.Focusable);
        }

        /// <summary>Signed.cs: what is installed is what we signed, and nothing else in the feed's place.</summary>
        private static void SignedChecks(Action<string, bool> Check)
        {
            Check("signed: this launcher knows two keys, P-256", Signed.Keys(false) is { Count: 2 } built && built.All(k => k.KeySize == 256));
            using ECDsa ours = ECDsa.Create(ECCurve.NamedCurves.nistP256), spare = ECDsa.Create(ECCurve.NamedCurves.nistP256), theirs = ECDsa.Create(ECCurve.NamedCurves.nistP256);
            IReadOnlyList<ECDsa> keys = Signed.Keys(ours.ExportSubjectPublicKeyInfoPem() + "\n" + spare.ExportSubjectPublicKeyInfoPem());

            VelopackAsset Asset(VelopackAssetType type, string version) => new VelopackAsset
            {
                PackageId = "SpaceAdventure", Type = type, Version = SemanticVersion.Parse(version), Size = 5,
                FileName = $"SpaceAdventure-{version}-{type.ToString().ToLowerInvariant()}.nupkg", SHA1 = "1A", SHA256 = "2B" + version,
            };
            byte[] File(ECDsa by, string channel, params VelopackAsset[] on)
            {
                string body = $"sunward-update-1 SpaceAdventure {channel}\n" + string.Concat(on.Select(a => $"{a.Type} {a.Version} {a.FileName} {a.Size} {a.SHA256}\n"));
                byte[] signature = by.SignData(Encoding.ASCII.GetBytes(body), HashAlgorithmName.SHA256, DSASignatureFormat.Rfc3279DerSequence);
                return Encoding.ASCII.GetBytes(Convert.ToBase64String(signature) + "\n" + body);
            }
            VelopackAsset full = Asset(VelopackAssetType.Full, "1.0.3"), d3 = Asset(VelopackAssetType.Delta, "1.0.3"), d2 = Asset(VelopackAssetType.Delta, "1.0.2");
            byte[] good = File(ours, "win", full, d3);
            Check("signed: our package passes, with either key", Signed.Lists(good, "win", full, keys) && Signed.Lists(File(spare, "win", full), "win", full, keys));
            Check("signed: somebody else's key does not", !Signed.Lists(File(theirs, "win", full), "win", full, keys));
            Check("signed: another channel's list does not", !Signed.Lists(File(ours, "linux", full), "win", full, keys));
            bool Changed(Action<VelopackAsset> change) { VelopackAsset a = full with { }; change(a); return Signed.Lists(good, "win", a, keys); }
            Check("signed: nothing about the package may differ", !Changed(a => a.SHA256 = "2C") && !Changed(a => a.SHA256 = "") && !Changed(a => a.SHA256 = null)
                && !Changed(a => a.Size = 6) && !Changed(a => a.FileName = "other.nupkg") && !Changed(a => a.PackageId = "Other") && !Changed(a => a.Type = VelopackAssetType.Delta));
            Check("signed: an old package under a new number does not pass", !Changed(a => a.Version = SemanticVersion.Parse("1.0.9")));
            byte[] edited = (byte[])good.Clone();
            edited[^2] ^= 1;
            Check("signed: an edited list does not", !Signed.Lists(edited, "win", full, keys));
            Check("signed: nor do an empty file, a web page, or no signature", new[] { "", "\n", "<html>\n</html>", "AAAA\nx", new string('A', 4000) + "\nx" }
                .All(s => !Signed.Lists(Encoding.ASCII.GetBytes(s), "win", full, keys)));

            var feed = new Dictionary<string, byte[]> { ["SpaceAdventure-1.0.3-win.sig"] = good, ["SpaceAdventure-1.0.2-win.sig"] = File(ours, "win", d2) };
            UpdateInfo Take(UpdateInfo u) => Signed.Only(u, "win", name => Task.FromResult(feed[name]), keys).GetAwaiter().GetResult();
            bool Refused(UpdateInfo u) { try { Take(u); return false; } catch (Exception) { return true; } }
            var update = new UpdateInfo(full, false, Asset(VelopackAssetType.Full, "1.0.1"), new[] { d2, d3 });
            Check("signed: an update with its deltas is taken as it is", Take(update) == update);
            feed["SpaceAdventure-1.0.2-win.sig"] = File(theirs, "win", d2);
            Check("signed: a delta that is not ours: the full package instead", Take(update) is { DeltasToTarget.Length: 0 } u1 && u1.TargetFullRelease == full);
            feed.Remove("SpaceAdventure-1.0.2-win.sig");
            Check("signed: a delta without a signature: the full package instead", Take(update) is { DeltasToTarget.Length: 0 });
            Check("signed: a delta in the place of the full package is refused", Refused(new UpdateInfo(d3, false)));
            feed["SpaceAdventure-1.0.3-win.sig"] = File(theirs, "win", full, d3);
            Check("signed: a full package that is not ours is refused", Refused(update));
            feed.Clear();
            Check("signed: one without a signature is refused", Refused(update));
        }

        public static int Run()
        {
            int failed = 0;
            void Check(string what, bool ok)
            {
                Console.WriteLine($"{(ok ? "PASS" : "FAIL")} {what}");
                if (!ok) failed++;
            }

            ModelChecks(Check);
            try { CfgChecks(Check); }
            catch (Exception e) { Check($"sa.cfg: no exception ({e.Message})", false); }

            try { SignedChecks(Check); }
            catch (Exception e) { Check($"signed: no exception ({e.Message})", false); }

            // The game's exit code (GDD "Launcher"): 64 hands back, 0 ends the
            // launcher, anything else brings the window back saying so (#208).
            Check("exit: 64 shows the window", Controller.AfterGame(64, false, false) == Controller.After.ShowWindow);
            Check("exit: 64 with an update ready restarts into it", Controller.AfterGame(64, true, false) == Controller.After.RestartIntoUpdate);
            Check("exit: 0 ends the launcher", Controller.AfterGame(0, false, false) == Controller.After.Exit);
            Check("exit: 0 with an update ready applies it, no restart", Controller.AfterGame(0, true, false) == Controller.After.ApplyAndExit);
            Check("exit: 1 and 139 (a crash) show the window with the stopped line",
                Controller.AfterGame(1, false, false) == Controller.After.ShowStopped && Controller.AfterGame(139, false, false) == Controller.After.ShowStopped);
            Check("exit: a crash with an update ready restarts into it", Controller.AfterGame(139, true, false) == Controller.After.RestartIntoUpdate);
            Check("exit: --autoplay, a crash ends the launcher (nobody at the window)",
                Controller.AfterGame(1, false, true) == Controller.After.Exit && Controller.AfterGame(137, true, true) == Controller.After.ApplyAndExit);
            Check("exit: --autoplay, 0 and 64 as without it",
                Controller.AfterGame(0, false, true) == Controller.After.Exit && Controller.AfterGame(64, false, true) == Controller.After.ShowWindow);
            var stopped = Controller.StoppedLine(139);
            Check("exit: the stopped line names the code and the game's log",
                stopped.Head == "THE GAME STOPPED UNEXPECTEDLY · EXIT 139" && stopped.Detail.StartsWith("its log: ", StringComparison.Ordinal)
                && stopped.Detail.EndsWith(Path.Combine("app_userdata", "Space Adventure", "logs", "godot.log"), StringComparison.Ordinal)
                && Controller.GameLog() == Path.Combine(SaCfg.UserDir(), "logs", "godot.log"));

            // Arguments: ours stay here, the game's go through in order.
            string[] args = { "--autoplay", "--", "-serverUrl", "ws://127.0.0.1:18240/ws" };
            Check("args: --autoplay is not forwarded, the rest are, in order",
                string.Join(" ", Program.GameArgs(args)) == "-- -serverUrl ws://127.0.0.1:18240/ws");
            Check("args: -serverUrl wins", Program.ServerUrl(args) == "ws://127.0.0.1:18240/ws");
            Check("args: no -serverUrl and no SA_SERVER_URL is the public door",
                Environment.GetEnvironmentVariable("SA_SERVER_URL") is { Length: > 0 } || Program.ServerUrl(new string[0]) == Program.PublicServerUrl);
            Check("game: game/<exe> beside the launcher", Controller.GameExe().EndsWith(Path.Combine("game", OperatingSystem.IsWindows() ? "SpaceAdventure.exe" : "SpaceAdventure.x86_64"), StringComparison.Ordinal));

            // The stall guard: a download that stops moving is abandoned; one that keeps moving is not.
            var stall = TimeSpan.FromMilliseconds(200);
            Exception stalled = null;
            try
            {
                Controller.Guarded(async (p, ct) => { p(1); await Task.Delay(Timeout.Infinite, ct); }, null, stall).GetAwaiter().GetResult();
            }
            catch (Exception e) { stalled = e; }
            Check("stall: no progress for the limit is a TimeoutException", stalled is TimeoutException);
            int last = -1;
            Exception moving = null;
            try
            {
                Controller.Guarded(async (p, ct) =>
                {
                    for (int i = 0; i <= 100; i += 10) { p(i); await Task.Delay(50, ct); } // 550 ms in all, never 200 ms still
                }, p => last = p, stall).GetAwaiter().GetResult();
            }
            catch (Exception e) { moving = e; }
            Check("stall: a download that keeps moving finishes", moving == null && last == 100);
            Check("stall: the limit is 120 s", Controller.StallLimit == TimeSpan.FromSeconds(120));

            StartFailedChecks(Check);
            LibraryChecks(Check);

            try { GuardChecks(Check); }
            catch (Exception e) { Check($"guard: no exception ({e.Message})", false); }

            // Last: it starts Avalonia, whose synchronization context would
            // deadlock the blocking waits above.
            try { ButtonChecks(Check); }
            catch (Exception e) { Check($"button: no exception ({e.Message})", false); }

            Console.WriteLine(failed == 0 ? "OVERALL: PASS" : $"OVERALL: FAIL ({failed})");
            return failed == 0 ? 0 : 1;
        }

        /// <summary>
        /// #202: a window that cannot open says why. The messages are the ones
        /// the released AppImage printed in bare containers.
        /// </summary>
        private static void StartFailedChecks(Action<string, bool> Check)
        {
            const string skia = "Unable to load shared library 'libSkiaSharp' or one of its dependencies. In order to help diagnose loading problems, consider using a tool like strace. If you're using glibc, consider setting the LD_DEBUG environment variable: \n"
                + "libfontconfig.so.1: cannot open shared object file: No such file or directory\n"
                + "libSkiaSharp.so: cannot open shared object file: No such file or directory\n"
                + "/app/usr/bin/liblibSkiaSharp.so: cannot open shared object file: No such file or directory\n";
            const string x11 = "Unable to load shared library 'libX11.so.6' or one of its dependencies. In order to help diagnose loading problems, consider using a tool like strace. If you're using glibc, consider setting the LD_DEBUG environment variable: \n"
                + "/app/usr/bin/libX11.so.6: cannot open shared object file: No such file or directory\n"
                + "/app/usr/bin/liblibX11.so.6: cannot open shared object file: No such file or directory\n";
            string[] font = Program.StartFailed(new TypeInitializationException("SkiaSharp.SKImageInfo", new DllNotFoundException(skia)), ":0", null);
            Check("start: Skia failing on fontconfig names libfontconfig.so.1",
                font.Length == 2 && font[0] == "launcher: cannot open its window: missing system library libfontconfig.so.1, install it with your package manager");
            Check("start: the exception's own message is kept, on one line",
                font[1].StartsWith("launcher: DllNotFoundException: Unable to load shared library 'libSkiaSharp'", StringComparison.Ordinal)
                && font[1].Contains("libfontconfig.so.1: cannot open shared object file", StringComparison.Ordinal) && font[1].IndexOf('\n') < 0);
            Check("start: a missing libX11 names libX11.so.6", Program.StartFailed(new DllNotFoundException(x11), ":0", null)[0].Contains("missing system library libX11.so.6,", StringComparison.Ordinal));
            Check("start: Windows' wording names the DLL", Program.MissingLibrary("Unable to load DLL 'libSkiaSharp' or one of its dependencies: The specified module could not be found.") == "libSkiaSharp");
            var noDisplay = new Exception("XOpenDisplay failed");
            Check("start: no DISPLAY and no WAYLAND_DISPLAY is no display", Program.StartFailed(noDisplay, null, "")[0] == "launcher: cannot open its window: no display: neither DISPLAY nor WAYLAND_DISPLAY is set");
            Check("start: Wayland without DISPLAY asks for X11 or XWayland", Program.StartFailed(noDisplay, "", "wayland-0")[0].Contains("WAYLAND_DISPLAY is set but DISPLAY is not", StringComparison.Ordinal));
            Check("start: a DISPLAY that does not answer is named", Program.StartFailed(noDisplay, ":99", null)[0] == "launcher: cannot open its window: cannot connect to the X display :99");
            string[] other = Program.StartFailed(new InvalidOperationException("boom"), ":0", null);
            Check("start: anything else is unexpected, with its message", other[0] == "launcher: cannot open its window: unexpected error" && other[1] == "launcher: InvalidOperationException: boom");
        }

        /// <summary>#207 and #208: the libssl names the runtime tries, and the game's X11 libraries, with a fake loader.</summary>
        private static void LibraryChecks(Action<string, bool> Check)
        {
            Check("ssl: the runtime's order, no override",
                string.Join(" ", Program.SslNames(null)) == "libssl.so.3 libssl.so.1.1 libssl.so.1.0.2 libssl.so.1.0.0 libssl.so.10 libssl.so.4");
            Check("ssl: DOTNET_OPENSSL_VERSION_OVERRIDE is tried first", Program.SslNames("1.1")[0] == "libssl.so.1.1" && Program.SslNames("1.1").Count == 7);
            Check("ssl: an override over 32 bytes is ignored, as the shim does",
                Program.SslNames(new string('9', 32)).Count == 7 && Program.SslNames(new string('9', 33)).Count == 6);
            Check("ssl: any one name loading is a pass", Program.NoSsl(n => n == "libssl.so.10", null) == null);
            Check("ssl: only the override loading is a pass", Program.NoSsl(n => n == "libssl.so.7", "7") == null);
            Check("ssl: a loader that throws is a pass (fail open)", Program.NoSsl(_ => throw new InvalidOperationException("boom"), null) == null);
            string[] none = Program.NoSsl(_ => false, null);
            Check("ssl: none loading names libssl and the package",
                none != null && none.Length == 2 && none[0].StartsWith("launcher: cannot start: missing system library libssl", StringComparison.Ordinal)
                && none[0].Contains("libssl3", StringComparison.Ordinal) && none[0].Contains("openssl-libs", StringComparison.Ordinal)
                && none[1] == "launcher: none of libssl.so.3, libssl.so.1.1, libssl.so.1.0.2, libssl.so.1.0.0, libssl.so.10, libssl.so.4 could be loaded");

            // The messages NativeLibrary.Load gave in debian:12-slim with the library, or its dependency, deleted.
            const string head = "' or one of its dependencies. In order to help diagnose loading problems, consider using a tool like strace. If you're using glibc, consider setting the LD_DEBUG environment variable: \n";
            const string noRandr = "Unable to load shared library 'libXrandr.so.2" + head + "libXrandr.so.2: cannot open shared object file: No such file or directory\n";
            const string noRender = "Unable to load shared library 'libXcursor.so.1" + head + "libXrender.so.1: cannot open shared object file: No such file or directory\n";
            Check("game libs: all loading is none missing", Controller.MissingGameLibrary(_ => null) == null);
            Check("game libs: libXrandr missing is named", Controller.MissingGameLibrary(n => n == "libXrandr.so.2" ? noRandr : null) == "libXrandr.so.2");
            Check("game libs: libXcursor failing on libXrender names libXrender", Controller.MissingGameLibrary(n => n == "libXcursor.so.1" ? noRender : null) == "libXrender.so.1");
            Check("game libs: a message naming nothing names the library tried", Controller.MissingGameLibrary(n => n == "libXi.so.6" ? "odd" : null) == "libXi.so.6");
            Check("game libs: the four, Godot's order",
                string.Join(" ", Controller.GameX11) == "libXcursor.so.1 libXext.so.6 libXrandr.so.2 libXi.so.6");
            Check("game libs: a loader that throws starts the game (fail open)", Controller.MissingGameLibrary(_ => throw new InvalidOperationException("boom")) == null);
            Check("game libs: the window line", Controller.CannotStartLine("MISSING", "libXi.so.6, install it") == ("THE GAME CANNOT START · MISSING", "libXi.so.6, install it")
                && Controller.CannotStartLine(null, "boom").Head == "THE GAME CANNOT START");
        }

        /// <summary>Phase 15 + 16: the update table and the account column, as the game's -selftest had them.</summary>
        private static void ModelChecks(Action<string, bool> Check)
        {
            var l1 = new Launcher();
            Check("launcher: starts Checking with PLAY disabled", l1.Now == Launcher.State.Checking && !l1.PlayEnabled && l1.Line == "CHECKING FOR UPDATES…");
            l1.Found("1.0.42");
            l1.Progress(37);
            Check("launcher: Updating line is exact", l1.Line == "UPDATING TO v1.0.42 … 37 %" && Math.Abs(l1.Fraction - 0.37f) < 1e-6f && !l1.PlayEnabled);
            l1.Downloaded();
            Check("launcher: Found→Progress→Downloaded is Restarting, PLAY disabled", l1.Now == Launcher.State.Restarting && !l1.PlayEnabled && l1.Line == "RESTARTING…");
            var l2 = new Launcher();
            l2.Current("1.0.42");
            Check("launcher: Current is UpToDate, PLAY enabled", l2.Now == Launcher.State.UpToDate && l2.PlayEnabled && l2.Line == "UP TO DATE · v1.0.42" && l2.Fraction < 0);
            var l3 = new Launcher();
            l3.Failed("timeout");
            Check("launcher: Failed is Offline, PLAY enabled", l3.Now == Launcher.State.Offline && l3.PlayEnabled && l3.Line == "UPDATE CHECK FAILED · playing the installed build" && l3.Reason == "timeout");
            var l4 = new Launcher();
            l4.Found("1.0.42");
            l4.Failed("download died");
            Check("launcher: a download failing mid-way is Offline, PLAY enabled", l4.Now == Launcher.State.Offline && l4.PlayEnabled);
            var l5 = new Launcher();
            l5.NotInstalled();
            Check("launcher: NotInstalled is DevBuild, PLAY enabled", l5.Now == Launcher.State.DevBuild && l5.PlayEnabled && l5.Line == "DEV BUILD · not installed, no update check");
            Check("launcher: site URL from the game URL",
                Launcher.SiteUrl("wss://api.sunwarddivide.com/ws") == "https://api.sunwarddivide.com"
                && Launcher.SiteUrl("ws://127.0.0.1:18080/ws") == "http://127.0.0.1:18080");
            Check("launcher: server line", Launcher.ServerLine(3) == "SERVER · ONLINE · 3 PLAYING" && Launcher.ServerLine(null) == "SERVER · UNREACHABLE");

            var g = new Login();
            Check("login: starts SignedOut, PLAY not allowed", g.Now == Login.State.SignedOut && !g.PlayAllowed && g.Line == "Sign in to play");
            g.Remembered("pilot@example.com");
            Check("login: Remembered is SignedIn, PLAY allowed", g.Now == Login.State.SignedIn && g.PlayAllowed && g.Line == "SIGNED IN · pilot@example.com");
            var gb = new Login();
            gb.Submit(false);
            Check("login: Submit(sign in) is Busy", gb.Now == Login.State.Busy && !gb.PlayAllowed && gb.Line == "SIGNING IN…");
            var gc = new Login();
            gc.Submit(true);
            Check("login: Submit(create) is Busy", gc.Now == Login.State.Busy && gc.Creating && gc.Line == "CREATING ACCOUNT…");
            gc.Ok("pilot@example.com");
            Check("login: Ok is SignedIn", gc.Now == Login.State.SignedIn && gc.PlayAllowed && gc.Email == "pilot@example.com");
            foreach (var (status, reason) in new[] { (401, "WRONG EMAIL OR PASSWORD"), (409, "EMAIL ALREADY REGISTERED"), (400, "PASSWORD TOO SHORT"), (429, "TOO MANY TRIES · wait a moment"), (0, "SITE UNREACHABLE") })
            {
                var gf = new Login();
                gf.Submit(false);
                gf.Fail(status);
                Check($"login: Fail({status}) is Failed · {reason}", gf.Now == Login.State.Failed && gf.Reason == reason && !gf.PlayAllowed);
            }
            var gr = new Login();
            gr.Remembered("pilot@example.com");
            gr.Refused();
            Check("login: Refused is SIGNED OUT · sign in again", gr.Now == Login.State.Failed && gr.Reason == "SIGNED OUT · sign in again" && !gr.PlayAllowed);
            g.SignOut();
            Check("login: SignOut is SignedOut, email gone", g.Now == Login.State.SignedOut && g.Email == "" && !g.PlayAllowed);
            string longName = Login.Shorten("averyveryverylongname@example.com");
            Check("login: a long email is shortened with …", longName.Length <= 26 && longName.EndsWith("…", StringComparison.Ordinal));
            Check("login: a short email is unchanged", Login.Shorten("a@b.c") == "a@b.c");
        }

        /// <summary>The sa.cfg identity edit: only our keys move, odd characters survive, a missing file is created.</summary>
        private static void CfgChecks(Action<string, bool> Check)
        {
            string dir = Path.Combine(Path.GetTempPath(), "sa-launcher-selftest-" + Environment.ProcessId);
            Directory.CreateDirectory(dir);
            try
            {
                // A file as Godot's ConfigFile.Save writes it: the game's own sections around ours.
                string cfg = Path.Combine(dir, "sa.cfg");
                const string before = "[settings]\n\nui_scale=1.25\nfullscreen=true\nname=\"a \\\"quoted\\\" \\\\ path\"\n\n[identity]\n\ntoken=\"tok-1\"\n\n[binds]\n\nfire=\"Mouse1\"\n";
                File.WriteAllBytes(cfg, Encoding.UTF8.GetBytes(before));
                Check("sa.cfg: reads a key Godot wrote", SaCfg.Read(cfg, "token") == "tok-1");
                Check("sa.cfg: a missing key is \"\"", SaCfg.Read(cfg, "session") == "");
                SaCfg.Write(cfg, new Dictionary<string, string> { ["session"] = "s-1", ["email"] = "pilot@example.com" });
                string after = File.ReadAllText(cfg);
                Check("sa.cfg: set keys read back", SaCfg.Read(cfg, "session") == "s-1" && SaCfg.Read(cfg, "email") == "pilot@example.com" && SaCfg.Read(cfg, "token") == "tok-1");
                Check("sa.cfg: the other sections keep every byte",
                    after.StartsWith("[settings]\n\nui_scale=1.25\nfullscreen=true\nname=\"a \\\"quoted\\\" \\\\ path\"\n\n[identity]\n\ntoken=\"tok-1\"\n", StringComparison.Ordinal)
                    && after.EndsWith("\n\n[binds]\n\nfire=\"Mouse1\"\n", StringComparison.Ordinal));
                Check("sa.cfg: new keys land inside [identity], Godot's layout",
                    after.Contains("[identity]\n\ntoken=\"tok-1\"\nsession=\"s-1\"\nemail=\"pilot@example.com\"\n\n[binds]", StringComparison.Ordinal));
                SaCfg.Write(cfg, new Dictionary<string, string> { ["session"] = "s-2" });
                Check("sa.cfg: a set key is replaced in place", SaCfg.Read(cfg, "session") == "s-2" && File.ReadAllText(cfg).Split("session=").Length == 2);
                SaCfg.Write(cfg, null, "session", "email", "token");
                Check("sa.cfg: erase removes our keys and only those, every other byte back as it was",
                    File.ReadAllText(cfg) == before.Replace("token=\"tok-1\"\n", ""));

                const string odd = "a\"b\\c=d [x] ; é ✓ \n2";
                SaCfg.Write(cfg, new Dictionary<string, string> { ["email"] = odd });
                Check("sa.cfg: odd characters round-trip (quote, backslash, =, brackets, ;, unicode, newline)", SaCfg.Read(cfg, "email") == odd);
                Check("sa.cfg: odd characters are escaped the way Godot reads them",
                    File.ReadAllText(cfg).Contains("email=\"a\\\"b\\\\c=d [x] ; é ✓ \\n2\"\n", StringComparison.Ordinal));
                Check("sa.cfg: Godot's \\u escape reads", ReadLine(dir, "email=\"caf\\u00e9\"") == "café");

                string missing = Path.Combine(dir, "nested", "none.cfg");
                Check("sa.cfg: a missing file reads \"\"", SaCfg.Read(missing, "session") == "");
                SaCfg.Write(missing, null, "session");
                Check("sa.cfg: erasing from a missing file creates nothing", !File.Exists(missing));
                SaCfg.Write(missing, new Dictionary<string, string> { ["session"] = "s-3", ["email"] = "e@x" });
                Check("sa.cfg: a missing file (and directory) is created in Godot's layout",
                    File.ReadAllText(missing) == "[identity]\n\nsession=\"s-3\"\nemail=\"e@x\"\n");

                if (!OperatingSystem.IsWindows())
                {
                    Check("sa.cfg: nobody else can read it", File.GetUnixFileMode(missing) == (UnixFileMode.UserRead | UnixFileMode.UserWrite)
                        && File.GetUnixFileMode(cfg) == (UnixFileMode.UserRead | UnixFileMode.UserWrite));
                }

                string bare = Path.Combine(dir, "bare.cfg");
                File.WriteAllText(bare, "[settings]\n\nvsync=false"); // no newline at the end
                SaCfg.Write(bare, new Dictionary<string, string> { ["session"] = "s-4" });
                Check("sa.cfg: a section is appended after a file with no final newline",
                    File.ReadAllText(bare) == "[settings]\n\nvsync=false\n\n[identity]\n\nsession=\"s-4\"\n");

                string crlf = Path.Combine(dir, "crlf.cfg");
                File.WriteAllText(crlf, "[identity]\r\n\r\nsession=\"old\"\r\n\r\n[x]\r\n\r\ny=1\r\n");
                SaCfg.Write(crlf, new Dictionary<string, string> { ["session"] = "new" });
                Check("sa.cfg: CRLF lines keep their endings", File.ReadAllText(crlf) == "[identity]\r\n\r\nsession=\"new\"\r\n\r\n[x]\r\n\r\ny=1\r\n");
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }

        /// <summary>One launcher per user (#201): the lock and the show signal, on separate handles as two processes would hold them.</summary>
        private static void GuardChecks(Action<string, bool> Check)
        {
            string dir = Path.Combine(Path.GetTempPath(), "sa-launcher-guard-" + Environment.ProcessId);
            Directory.CreateDirectory(dir);
            try
            {
                string path = Path.Combine(dir, "sub", Program.LockFile);
                bool first = Program.TryLock(path, out FileStream held, out string why);
                Check("guard: the first launcher takes the lock (and its directory)", first && held != null && why == null);
                bool second = Program.TryLock(path, out FileStream twice, out string why2);
                Check("guard: a second launcher cannot while the first holds it", !second && twice == null && why2 == null);
                held.Dispose();
                Check("guard: the lock file stays on disk after its holder", File.Exists(path));
                bool after = Program.TryLock(path, out FileStream again, out _);
                Check("guard: a leftover file does not block, only a live holder", after && again != null);
                again?.Dispose();

                string blocked = Path.Combine(dir, "a-file");
                File.WriteAllText(blocked, "");
                bool odd = Program.TryLock(Path.Combine(blocked, Program.LockFile), out FileStream none, out string reason);
                Check("guard: a lock that cannot be made (unwritable dir) runs unguarded, with a reason", odd && none == null && !string.IsNullOrEmpty(reason));

                string show = Path.Combine(dir, Program.ShowFile);
                Check("guard: no signal, nothing to show", !Program.TakeSignal(show));
                Program.LeaveSignal(show);
                Check("guard: a second start's signal is taken once and deleted", Program.TakeSignal(show) && !File.Exists(show) && !Program.TakeSignal(show));
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }

        private static string ReadLine(string dir, string line)
        {
            string p = Path.Combine(dir, "one.cfg");
            File.WriteAllText(p, "[identity]\n\n" + line + "\n");
            return SaCfg.Read(p, line.Substring(0, line.IndexOf('=')));
        }
    }
}
