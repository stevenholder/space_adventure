// Updates are installed only if we signed them (docs/RUNBOOK.md "Signing the
// updates"). Velopack compares a download with the hashes in the feed, and the
// feed comes from the same place as the download: whoever can write there could
// give every player any program. So before a download starts, each package it
// uses has to be on a list signed with a key that never is where the downloads
// are. The deltas too: Velopack does not check the package it builds from them.
//
// tools/release/update-signature.py writes the lists and describes the format.

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Velopack;

namespace SpaceAdventure.Launch
{
    public static class Signed
    {
        private static readonly HttpClient Http = new HttpClient { Timeout = TimeSpan.FromSeconds(5), MaxResponseContentBufferSize = 64 * 1024 };

        public static string Channel => OperatingSystem.IsWindows() ? "win" : "linux";

        /// <summary>
        /// The update with only what we signed in it. Throws if the full package is not signed; when a delta is
        /// not, the full package is what gets downloaded.
        /// </summary>
        public static async Task<UpdateInfo> Only(UpdateInfo update, string channel, Func<string, Task<byte[]>> read, IReadOnlyList<ECDsa> keys)
        {
            VelopackAsset full = update.TargetFullRelease;
            if (full.Type != VelopackAssetType.Full || !Lists(await read(FileName(full, channel)), channel, full, keys))
                throw new CryptographicException($"{full.Version} is not signed by us");
            try
            {
                bool[] signed = await Task.WhenAll(update.DeltasToTarget.Select(async d =>
                    d.Type == VelopackAssetType.Delta && Lists(await read(FileName(d, channel)), channel, d, keys)));
                if (signed.All(ok => ok)) return update;
                Log.Line("update: a delta is not signed by us, taking the full package");
            }
            catch (Exception e)
            {
                Log.Line($"update: no signature for a delta ({e.Message}), taking the full package");
            }
            return new UpdateInfo(full, update.IsDowngrade);
        }

        private static string FileName(VelopackAsset a, string channel) => $"SpaceAdventure-{a.Version}-{channel}.sig";

        /// <summary>Whether file is a list we signed, for this channel, with exactly this package on it.</summary>
        public static bool Lists(byte[] file, string channel, VelopackAsset a, IReadOnlyList<ECDsa> keys)
        {
            int end = Array.IndexOf(file, (byte)'\n');
            var signature = new byte[256];
            if (end < 0 || !Convert.TryFromBase64String(Encoding.ASCII.GetString(file, 0, end), signature, out int length)) return false;
            ReadOnlyMemory<byte> body = file.AsMemory(end + 1);
            if (!keys.Any(k => k.VerifyData(body.Span, signature.AsSpan(0, length), HashAlgorithmName.SHA256, DSASignatureFormat.Rfc3279DerSequence))) return false;
            string[] lines = Encoding.ASCII.GetString(body.Span).Split('\n');
            return a.PackageId == "SpaceAdventure" && lines[0] == $"sunward-update-1 SpaceAdventure {channel}"
                && lines.Skip(1).Contains($"{a.Type} {a.Version} {a.FileName} {a.Size} {a.SHA256}");
        }

        /// <summary>A file beside the feed, which is a URL or (SA_UPDATE_SOURCE) a folder.</summary>
        public static Func<string, Task<byte[]>> Beside(string feed) => name =>
            Uri.TryCreate(feed, UriKind.Absolute, out Uri url) && !url.IsFile
                ? Http.GetByteArrayAsync($"{feed.TrimEnd('/')}/{name}")
                : File.ReadAllBytesAsync(Path.Combine(feed, name));

        /// <summary>The keys this launcher was built with; for a test feed, those of the file in SA_UPDATE_KEYS.</summary>
        public static IReadOnlyList<ECDsa> Keys(bool testFeed)
        {
            if (testFeed && Environment.GetEnvironmentVariable("SA_UPDATE_KEYS") is { Length: > 0 } file) return Keys(File.ReadAllText(file));
            using var built = new StreamReader(typeof(Signed).Assembly.GetManifestResourceStream("update-keys.pem"));
            return Keys(built.ReadToEnd());
        }

        public static IReadOnlyList<ECDsa> Keys(string pem)
        {
            var keys = new List<ECDsa>();
            for (ReadOnlySpan<char> rest = pem; PemEncoding.TryFind(rest, out PemFields f); rest = rest[f.Location.End..])
            {
                var key = ECDsa.Create();
                key.ImportSubjectPublicKeyInfo(Convert.FromBase64String(rest[f.Base64Data].ToString()), out _);
                keys.Add(key);
            }
            return keys;
        }
    }
}
