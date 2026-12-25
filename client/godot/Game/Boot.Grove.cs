using Godot;
using SpaceAdventure.Sim;
using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;

namespace SpaceAdventure.Game;

// The playtest's walk through the trial stand (#369). It follows the stand's
// path whether or not the stand is there, so that two runs see the same places.
public partial class Boot
{
    /// <summary>grovewalk METRES [csv NAME | film NAME]: along the path to that many metres north of its middle.</summary>
    private async Task PtGroveWalk(string[] a)
    {
        float goal = float.Parse(a[1], System.Globalization.CultureInfo.InvariantCulture);
        string mode = a.Length > 3 ? a[2] : "", name = a.Length > 3 ? a[3] : "";
        HavenGrove grove = _planet.GetNodeOrNull<HavenGrove>("Grove");
        Rid view = GetViewport().GetViewportRid();
        if (mode == "csv") RenderingServer.ViewportSetMeasureRenderTime(view, true);
        var rows = new List<string> { "t,north,frame_ms,gpu_ms,cpu_ms,draws,primitives,texture_bytes,buffer_bytes,tree0,tree1,tree2,plant0,plant1,plant2" };
        var film = new List<(Image Picture, double T, float North)>();
        double start = Clock.Now, last = start, moved = start, filmed = 0;
        Vector2 stood = new(1e6f, 0);
        bool there = false;
        _rigWalk = true;
        while (Clock.Now - start < 60 && !_selfDowned)
        {
            Vector2 at = HavenGrove.Local(Frame.ToGodot(_predictor.State.Pos));
            bool onPath = Mathf.Abs(at.Y) < HavenGrove.Half.Y + 1 && Mathf.Abs(at.X - HavenGrove.Lane(at.Y)) < 5;
            if (onPath && Mathf.Abs(goal - at.Y) < .4f) { there = true; break; }
            float north = onPath ? at.Y + 4.5f * Mathf.Sign(goal - at.Y) : Mathf.Clamp(at.Y, -HavenGrove.Half.Y, HavenGrove.Half.Y);
            Vector3 up = HavenGrove.Up(HavenGrove.Centre + new Vector2(HavenGrove.Lane(north), north));
            Vector3 aim = up * ((float)_terrain.SampleRadius(Frame.ToSim(up).Normalized()) + 1.65f);
            if (at.DistanceTo(stood) > .3f) { stood = at; moved = Clock.Now; }
            _rigJump = Clock.Now - moved > .7;
            _fps.FaceToward(Eye, aim);
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            double now = Clock.Now;
            if (mode == "csv")
            {
                static ulong Info(RenderingServer.RenderingInfo what) => RenderingServer.GetRenderingInfo(what);
                rows.Add(FormattableString.Invariant($"{now - start:F4},{at.Y:F2},{(now - last) * 1000:F3},{RenderingServer.ViewportGetMeasuredRenderTimeGpu(view):F3},{RenderingServer.ViewportGetMeasuredRenderTimeCpu(view):F3},{Info(RenderingServer.RenderingInfo.TotalDrawCallsInFrame)},{Info(RenderingServer.RenderingInfo.TotalPrimitivesInFrame)},{Info(RenderingServer.RenderingInfo.TextureMemUsed)},{Info(RenderingServer.RenderingInfo.BufferMemUsed)},{string.Join(',', grove?.Counts ?? new int[6])}"));
            }
            else if (mode == "film" && now - start >= filmed && film.Count < 600)
            {
                filmed = Math.Max(filmed + 1 / 15.0, now - start - 1 / 15.0);
                Image picture = GetViewport().GetTexture().GetImage();
                picture.Resize(960, 540, Image.Interpolation.Bilinear);
                film.Add((picture, now - start, at.Y));
            }
            last = now;
        }
        _rigWalk = _rigJump = false;
        await Wait(.6);
        if (mode == "csv")
        {
            RenderingServer.ViewportSetMeasureRenderTime(view, false);
            File.WriteAllLines(Path.Combine(_ptDir, name + ".csv"), rows);
        }
        for (int i = 0; i < film.Count; i++)
        {
            film[i].Picture.SaveJpg(Path.Combine(_ptDir, $"{name}-{i:000}.jpg"), .92f);
            film[i].Picture.Dispose();
            GD.Print(FormattableString.Invariant($"grove-frame {name}-{i:000} {film[i].T:F3} {film[i].North:F2}"));
        }
        GD.Print($"pt: grovewalk {a[1]}: {(there ? "there" : "NOT THERE")} at {HavenGrove.Local(Frame.ToGodot(_predictor.State.Pos))}, " +
                 $"{Clock.Now - start:0.0}s, stand {(grove == null ? "off" : string.Join('/', grove.Counts))}, {PtState()}");
    }
}
