// The session handoff (docs/GDD.md "Launcher"): the launcher reads and writes
// the `[identity]` keys of the file the game already uses, Godot's
// `user://sa.cfg`. The game owns everything else in that file (settings,
// binds…), so an edit touches only the identity keys' lines and leaves every
// other byte as it was. Nothing secret ever goes on a command line.
//
// Godot's ConfigFile text format: `[section]` headers, `key=value` lines, a
// string value quoted with `\` escapes. Godot writes a string's newlines raw;
// the identity values never hold one (we write `\n`), and a line scan is
// enough for the keys we own.

using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace SpaceAdventure.Launch
{
    public static class SaCfg
    {
        public const string Section = "identity";

        /// <summary>
        /// Godot's user:// for "Space Adventure": %APPDATA%\Godot\app_userdata\…
        /// on Windows, ${XDG_DATA_HOME:-~/.local/share}/godot/app_userdata/… on Linux.
        /// </summary>
        public static string UserDir()
        {
            string root;
            if (OperatingSystem.IsWindows())
                root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Godot");
            else
            {
                string xdg = Environment.GetEnvironmentVariable("XDG_DATA_HOME");
                root = Path.Combine(!string.IsNullOrEmpty(xdg) && Path.IsPathRooted(xdg)
                    ? xdg
                    : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".local", "share"), "godot");
            }
            return Path.Combine(root, "app_userdata", "Space Adventure");
        }

        public static string DefaultPath() => Path.Combine(UserDir(), "sa.cfg");

        /// <summary>`[identity] key`; a missing file, section or key is "".</summary>
        public static string Read(string path, string key)
        {
            if (!File.Exists(path)) return "";
            List<string> lines = Lines(Load(path));
            var (start, end) = Find(lines);
            for (int i = start + 1; i < end; i++)
                if (KeyOf(lines[i]) == key) return Value(lines[i]);
            return "";
        }

        /// <summary>
        /// Sets `set` and erases `erase` under `[identity]`; every other line
        /// keeps its bytes. A missing file or section is created in Godot's
        /// own layout.
        /// </summary>
        public static void Write(string path, IReadOnlyDictionary<string, string> set, params string[] erase)
        {
            string text = File.Exists(path) ? Load(path) : "";
            List<string> lines = Lines(text);
            var todo = new Dictionary<string, string>(set ?? new Dictionary<string, string>());
            var (start, end) = Find(lines);
            if (start < 0)
            {
                if (todo.Count == 0) return; // nothing to erase from a section that is not there
                if (lines.Count > 0 && !lines[^1].EndsWith("\n", StringComparison.Ordinal)) lines[^1] += "\n";
                if (lines.Count > 0) lines.Add("\n");
                lines.Add($"[{Section}]\n");
                lines.Add("\n");
                start = lines.Count - 2;
                end = lines.Count;
            }
            int last = start; // the section's last non-blank line, where new keys go
            for (int i = start + 1; i < end; i++)
            {
                string key = KeyOf(lines[i]);
                if (key != null && Array.IndexOf(erase, key) >= 0)
                {
                    lines.RemoveAt(i);
                    i--;
                    end--;
                    continue;
                }
                if (key != null && todo.TryGetValue(key, out string v))
                {
                    lines[i] = $"{key}={Quote(v)}{Ending(lines[i])}";
                    todo.Remove(key);
                }
                if (lines[i].Trim().Length > 0) last = i;
            }
            if (todo.Count > 0)
            {
                if (!lines[last].EndsWith("\n", StringComparison.Ordinal)) lines[last] += "\n";
                int at = last + 1;
                // Godot leaves a blank line under the header; keep that shape.
                if (last == start && at < lines.Count && lines[at].Trim().Length == 0) at++;
                foreach (var (k, v) in todo) lines.Insert(at++, $"{k}={Quote(v)}\n");
            }
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path)));
            if (!OperatingSystem.IsWindows() && !File.Exists(path)) File.Create(path).Dispose();
            OursAlone(path); // before the session is in it
            File.WriteAllBytes(path, new UTF8Encoding(false).GetBytes(string.Concat(lines)));
        }

        /// <summary>
        /// Nobody else on this computer may read the session. Windows keeps
        /// %APPDATA% to its user already.
        /// </summary>
        private static void OursAlone(string path)
        {
            if (OperatingSystem.IsWindows() || !File.Exists(path)) return;
            try { File.SetUnixFileMode(path, UnixFileMode.UserRead | UnixFileMode.UserWrite); }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException) { } // a disk without modes
        }

        /// <summary>A Godot string literal: quoted, `\` and `"` escaped, line breaks as escapes.</summary>
        public static string Quote(string s) => "\"" + (s ?? "")
            .Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", "\\n").Replace("\r", "\\r") + "\"";

        // A BOM, if any, survives as U+FEFF and is written back as the same bytes.
        private static string Load(string path) => Encoding.UTF8.GetString(File.ReadAllBytes(path));

        /// <summary>The text as lines, each keeping its own terminator.</summary>
        private static List<string> Lines(string text)
        {
            var lines = new List<string>();
            int from = 0;
            for (int i = 0; i < text.Length; i++)
            {
                if (text[i] != '\n') continue;
                lines.Add(text.Substring(from, i + 1 - from));
                from = i + 1;
            }
            if (from < text.Length) lines.Add(text.Substring(from));
            return lines;
        }

        private static string Ending(string line) =>
            line.EndsWith("\r\n", StringComparison.Ordinal) ? "\r\n" : line.EndsWith("\n", StringComparison.Ordinal) ? "\n" : "";

        private static bool IsHeader(string line, out string name)
        {
            string t = line.Trim();
            name = t.Length >= 2 && t[0] == '[' && t[^1] == ']' ? t.Substring(1, t.Length - 2).Trim() : null;
            return name != null;
        }

        /// <summary>The `[identity]` header's line and the line after the section; (-1, -1) when absent.</summary>
        private static (int start, int end) Find(List<string> lines)
        {
            int start = -1;
            for (int i = 0; i < lines.Count; i++)
            {
                if (!IsHeader(lines[i], out string name)) continue;
                if (start >= 0) return (start, i);
                if (name == Section) start = i;
            }
            return start >= 0 ? (start, lines.Count) : (-1, -1);
        }

        private static string KeyOf(string line)
        {
            int eq = line.IndexOf('=');
            if (eq <= 0 || IsHeader(line, out _)) return null;
            string key = line.Substring(0, eq).Trim();
            return key.Length == 0 || key.StartsWith(";", StringComparison.Ordinal) ? null : key;
        }

        /// <summary>A `key=value` line's value: a quoted string unescaped (Godot's escapes), anything else as written.</summary>
        private static string Value(string line)
        {
            string raw = line.Substring(line.IndexOf('=') + 1).Trim();
            if (raw.Length == 0 || raw[0] != '"') return raw;
            var sb = new StringBuilder();
            for (int i = 1; i < raw.Length; i++)
            {
                char c = raw[i];
                if (c == '"') break;
                if (c != '\\' || i + 1 >= raw.Length) { sb.Append(c); continue; }
                char e = raw[++i];
                switch (e)
                {
                    case 'n': sb.Append('\n'); break;
                    case 't': sb.Append('\t'); break;
                    case 'r': sb.Append('\r'); break;
                    case 'b': sb.Append('\b'); break;
                    case 'f': sb.Append('\f'); break;
                    case 'u' when i + 4 < raw.Length:
                        sb.Append((char)Convert.ToInt32(raw.Substring(i + 1, 4), 16));
                        i += 4;
                        break;
                    default: sb.Append(e); break; // \" \\ and anything else: the character itself
                }
            }
            return sb.ToString();
        }
    }
}
