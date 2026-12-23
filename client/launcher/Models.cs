// The launcher's two pure models (docs/GDD.md "Launcher"), moved unchanged
// from the Godot client's UI/Launcher.cs when the launcher became its own exe
// (#196). `Launcher` is the six-state update table -- events in, line text and
// PLAY-enabled out. `Login` is the account column (GDD "Account column in the
// launcher"). No UI types, so --selftest walks both.

using System;

namespace SpaceAdventure.Launch
{
    public sealed class Launcher
    {
        public enum State { Checking, Updating, Restarting, UpToDate, DevBuild, Offline }

        public State Now { get; private set; } = State.Checking;
        public string Version { get; private set; } = "";
        public int Percent { get; private set; }
        /// <summary>Why the check failed (the log's, not the line's).</summary>
        public string Reason { get; private set; } = "";

        public void NotInstalled() => Now = State.DevBuild;

        public void Found(string version)
        {
            Version = Bare(version);
            Percent = 0;
            Now = State.Updating;
        }

        public void Progress(int percent)
        {
            if (Now == State.Updating) Percent = Math.Clamp(percent, 0, 100);
        }

        public void Downloaded()
        {
            if (Now == State.Updating) { Percent = 100; Now = State.Restarting; }
        }

        public void Current(string version)
        {
            Version = Bare(version);
            Now = State.UpToDate;
        }

        /// <summary>A check that threw or ran out of time, or a download that failed mid-way.</summary>
        public void Failed(string reason)
        {
            Reason = reason ?? "";
            Now = State.Offline;
        }

        /// <summary>The update line, verbatim from the GDD table.</summary>
        public string Line => Now switch
        {
            State.Checking => "CHECKING FOR UPDATES…",
            State.Updating => $"UPDATING TO v{Version} … {Percent} %",
            State.Restarting => "RESTARTING…",
            State.UpToDate => $"UP TO DATE · v{Version}",
            State.DevBuild => "DEV BUILD · not installed, no update check",
            _ => "UPDATE CHECK FAILED · playing the installed build",
        };

        /// <summary>The bar's fill, 0–1, or −1 when there is no bar.</summary>
        public float Fraction => Now switch
        {
            State.Updating => Percent / 100f,
            State.Restarting => 1f,
            _ => -1f,
        };

        public bool PlayEnabled => Now is State.UpToDate or State.DevBuild or State.Offline;

        private static string Bare(string v) => (v ?? "").TrimStart('v', 'V');

        /// <summary>
        /// The site behind a game URL: `wss://host/ws` → `https://host`,
        /// `ws://host:port/ws` → `http://host:port`. Null if it does not parse.
        /// </summary>
        public static string SiteUrl(string gameUrl)
        {
            if (!Uri.TryCreate(gameUrl, UriKind.Absolute, out Uri u)) return null;
            string scheme = u.Scheme switch { "wss" => "https", "ws" => "http", _ => u.Scheme };
            return $"{scheme}://{u.Authority}";
        }

        /// <summary>The server line; null online = unreachable.</summary>
        public static string ServerLine(int? online) =>
            online is int n ? $"SERVER · ONLINE · {n} PLAYING" : "SERVER · UNREACHABLE";
    }

    /// <summary>
    /// The account column's model (docs/GDD.md "Account column in the
    /// launcher"): four states, the line text, and the sign-in half of
    /// PLAY's two gates. No UI types, so --selftest walks it.
    /// </summary>
    public sealed class Login
    {
        public enum State { SignedOut, Busy, SignedIn, Failed }

        public State Now { get; private set; } = State.SignedOut;
        /// <summary>The signed-in email, "" otherwise.</summary>
        public string Email { get; private set; } = "";
        /// <summary>The Failed reason line, "" otherwise.</summary>
        public string Reason { get; private set; } = "";
        /// <summary>Busy: true = creating an account, false = signing in.</summary>
        public bool Creating { get; private set; }

        /// <summary>A remembered session and email: signed in with no request.</summary>
        public void Remembered(string email) => Ok(email);

        public void Submit(bool creating)
        {
            Creating = creating;
            Reason = "";
            Now = State.Busy;
        }

        public void Ok(string email)
        {
            Email = email ?? "";
            Reason = "";
            Now = State.SignedIn;
        }

        /// <summary>A sign-in or sign-up answered with this HTTP status (0 = no answer).</summary>
        public void Fail(int status) => Failed(status switch
        {
            401 => "WRONG EMAIL OR PASSWORD",
            409 => "EMAIL ALREADY REGISTERED",
            400 => "PASSWORD TOO SHORT",
            429 => "TOO MANY TRIES · wait a moment",
            _ => "SITE UNREACHABLE",
        });

        /// <summary>The remembered session was refused (a 401 on PLAY).</summary>
        public void Refused() => Failed("SIGNED OUT · sign in again");

        public void SignOut()
        {
            Email = "";
            Reason = "";
            Now = State.SignedOut;
        }

        private void Failed(string reason)
        {
            Email = "";
            Reason = reason;
            Now = State.Failed;
        }

        public bool PlayAllowed => Now == State.SignedIn;

        /// <summary>The column's status line, verbatim from the GDD table.</summary>
        public string Line => Now switch
        {
            State.Busy => Creating ? "CREATING ACCOUNT…" : "SIGNING IN…",
            State.SignedIn => "SIGNED IN · " + Shorten(Email),
            State.Failed => Reason,
            _ => "Sign in to play",
        };

        /// <summary>An email cut to at most `max` characters, "…" at the end when cut.</summary>
        public static string Shorten(string email, int max = 26)
        {
            email ??= "";
            if (email.Length <= max) return email;
            return max <= 1 ? "…" : email.Substring(0, max - 1) + "…";
        }
    }
}
