// Fetches a place's world file (docs/FRONTIER.md "The world file"), keeps it on
// disk under its hash, and takes it apart. All of it away from the frame's thread.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

/// <summary>A world file that is ready: its parts, and what of it is solid, by place.</summary>
internal sealed record WorldFile(WorldPack Pack, Solids Solids);

internal static class WorldFiles
{
    private static readonly CancellationTokenSource Quit = new();
    private static readonly System.Net.Http.HttpClient Web = new() { Timeout = TimeSpan.FromMinutes(10) };
    private static (string Sha, Task<WorldFile> Work) _last; // one is enough: a second planet of this size would not fit beside it

    /// <summary>The file, from memory, from disk or from the server of the address ws. Main thread.</summary>
    internal static Task<WorldFile> Get(PackName name, string ws, Func<Net.Prop[], Collider[]> solidProps)
    {
        if (_last.Sha != name.Sha || _last.Work.IsFaulted) _last = (name.Sha, Task.Run(() => Load(name, ws, OS.GetUserDataDir(), solidProps)));
        return _last.Work;
    }

    /// <summary>Before the game goes: nothing of ours may still run when the engine is taken down.</summary>
    internal static bool Finish(int milliseconds)
    {
        Quit.Cancel();
        return _last.Work == null || ((IAsyncResult)_last.Work).AsyncWaitHandle.WaitOne(milliseconds);
    }

    private static async Task<WorldFile> Load(PackName name, string ws, string dir, Func<Net.Prop[], Collider[]> solidProps)
    {
        dir = Path.Combine(dir, "worlds");
        string path = Path.Combine(dir, name.File);
        byte[] file = null;
        try { if (File.Exists(path)) file = File.ReadAllBytes(path); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { Console.WriteLine($"world file: {e.Message}"); }
        if (file == null || !name.Matches(file))
        {
            file = await Fetch(name, name.Url(ws));
            Keep(name, dir, path, file);
        }
        WorldPack pack = WorldPack.Read(file);
        Quit.Token.ThrowIfCancellationRequested();
        // The server's order: what is built, what grows, the props (docs/FRONTIER.md).
        return new WorldFile(pack, new Solids(pack.Built.Concat(pack.Woods()).Concat(solidProps(pack.Props)).ToArray()));
    }

    private static async Task<byte[]> Fetch(PackName name, string url)
    {
        for (int wait = 1; ; wait = Math.Min(wait * 2, 15))
        {
            try
            {
                byte[] file = await Web.GetByteArrayAsync(url, Quit.Token);
                if (name.Matches(file)) return file;
                Console.WriteLine("world file: not what was promised");
            }
            catch (Exception e) when (e is HttpRequestException || e is TaskCanceledException && !Quit.IsCancellationRequested)
            {
                Console.WriteLine($"world file: {e.Message}");
            }
            await Task.Delay(TimeSpan.FromSeconds(wait), Quit.Token);
        }
    }

    private static void Keep(PackName name, string dir, string path, byte[] file)
    {
        try
        {
            Directory.CreateDirectory(dir);
            string part = $"{path}.{System.Environment.ProcessId}.part"; // two clients may share this folder
            File.WriteAllBytes(part, file);
            File.Move(part, path, true);
            // Older files of this place. The two newest stay: a client of another server may need the second.
            foreach (string old in Directory.GetFiles(dir, name.Place + "-*.pack").OrderByDescending(File.GetLastWriteTimeUtc).Skip(2)) File.Delete(old);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { Console.WriteLine($"world file: not kept: {e.Message}"); }
    }
}
