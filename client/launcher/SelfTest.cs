// --selftest: the launcher's checks that need no display, no network and no
// install -- the two models (moved here from the game's -selftest with them),
// the sa.cfg identity edit, the exit-code table, the stall guard, the
// single-launcher lock. Console runner, one line per check, exit 0/1, same
// shape as the game's -selftest.

using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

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

            // The game's exit code (GDD "Launcher"): 64 hands back, anything else ends the launcher.
            Check("exit: 64 shows the window", Controller.AfterGame(64, false) == Controller.After.ShowWindow);
            Check("exit: 64 with an update ready restarts into it", Controller.AfterGame(64, true) == Controller.After.RestartIntoUpdate);
            Check("exit: 0 ends the launcher", Controller.AfterGame(0, false) == Controller.After.Exit);
            Check("exit: 0 with an update ready applies it, no restart", Controller.AfterGame(0, true) == Controller.After.ApplyAndExit);
            Check("exit: 1 (a crash) ends the launcher", Controller.AfterGame(1, false) == Controller.After.Exit);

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

            try { GuardChecks(Check); }
            catch (Exception e) { Check($"guard: no exception ({e.Message})", false); }

            // Last: it starts Avalonia, whose synchronization context would
            // deadlock the blocking waits above.
            try { ButtonChecks(Check); }
            catch (Exception e) { Check($"button: no exception ({e.Message})", false); }

            Console.WriteLine(failed == 0 ? "OVERALL: PASS" : $"OVERALL: FAIL ({failed})");
            return failed == 0 ? 0 : 1;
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
                Launcher.SiteUrl("wss://game.stevenholder.info/ws") == "https://game.stevenholder.info"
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
