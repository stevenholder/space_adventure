// Where a frame's time goes, for the playtest script (Boot.Playtest.cs):
//   perf <name> <seconds> [degrees a second]   measures, turning meanwhile when told to
//   part <what> on|off                         leaves one part of the picture or of the work out
//   census                                     what there is to draw and to run
//   whole on|off|auto|none                     everybody as one mesh, as parts, as it falls, or no such meshes made (OneBody.cs)
//   pair <who> <m> <name>                      two pictures of the nearest <who>: as parts, and as one mesh
// The frame is cut at the engine's own marks: the nodes' _Process, what they put
// off (skeletons, transforms), the drawing on the CPU with its wait for the
// graphics card, and the rest (physics, input, the cap).

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private sealed partial class PerfEnd : Node
    {
        internal System.Action Now;
        public override void _Process(double delta) => Now();
    }

    private bool _perfNoPeople; // their code is left out: Boot.cs asks

    private async Task PtPerf(string name, double seconds, float turn, int most = 0)
    {
        ulong start = 0, nodes = 0, draw = 0, last = 0;
        var rows = new List<double[]>(); // frame, nodes, put off, drawing, rest, gpu, render cpu, ours
        var end = new PerfEnd { ProcessPriority = int.MaxValue, Now = () => nodes = Time.GetTicksUsec() };
        AddChild(end);
        Rid view = GetViewport().GetViewportRid();
        RenderingServer.ViewportSetMeasureRenderTime(view, true);
        await Wait(1); // the first frames after that are long ones
        int cap = Engine.MaxFps;
        Engine.MaxFps = most;
        double draws = 0, tris = 0, shadow = 0, most1 = 0; // the longest but for those the graphics driver held up
        int held = 0;
        var slow = new List<string>(); // over 25 ms, whole=nodes/put off/drawing/rest, what of ours was long, the collector's runs so far
        int gc0 = GC.CollectionCount(0), gc1 = GC.CollectionCount(1), gc2 = GC.CollectionCount(2);
        long bytes = GC.GetTotalAllocatedBytes();
        void Begin() => start = Time.GetTicksUsec();
        void Before() => draw = Time.GetTicksUsec();
        void After()
        {
            ulong now = Time.GetTicksUsec();
            if (last != 0 && start > last && nodes >= start && draw >= nodes)
                rows.Add(new[] { now - last, nodes - start, draw - nodes, now - draw, start - last,
                    RenderingServer.ViewportGetMeasuredRenderTimeGpu(view) * 1000, RenderingServer.ViewportGetMeasuredRenderTimeCpu(view) * 1000 + RenderingServer.GetFrameSetupTimeCpu() * 1000 });
            if (last != 0 && now - last > 25000)
                slow.Add($"{(now - last) / 1000}={(nodes - start) / 1000}/{(draw - nodes) / 1000}/{(now - draw) / 1000}/{(start - last) / 1000} {string.Join(' ', _lapNow.Where(l => l.Value > 1500).Select(l => $"{l.Key}:{l.Value / 1000}"))} gc{GC.CollectionCount(0)}.{GC.CollectionCount(1)}.{GC.CollectionCount(2)}");
            if (last != 0 && now - draw > 150000) held++;
            else if (last != 0) most1 = Math.Max(most1, now - last);
            last = now;
            draws += Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame);
            tris += Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame);
            shadow += RenderingServer.ViewportGetRenderInfo(view, RenderingServer.ViewportRenderInfoType.Shadow, RenderingServer.ViewportRenderInfo.DrawCallsInFrame);
        }
        GetTree().ProcessFrame += Begin;
        RenderingServer.Singleton.FramePreDraw += Before;
        RenderingServer.Singleton.FramePostDraw += After;
        for (double t = Clock.Now + seconds, was = Clock.Now; Clock.Now < t; was = Clock.Now)
        {
            await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
            if (turn == 0) continue;
            Vector3 up = Frame.Up(Eye), way = CameraForward.Slide(up).Normalized();
            _fps.FaceToward(Eye, Eye + way.Rotated(up, -Mathf.DegToRad(turn * (float)(Clock.Now - was))) * 10);
        }
        GetTree().ProcessFrame -= Begin;
        RenderingServer.Singleton.FramePreDraw -= Before;
        RenderingServer.Singleton.FramePostDraw -= After;
        end.QueueFree();
        Engine.MaxFps = cap;
        if (rows.Count == 0) { GD.Print($"perf: {name}: nothing was drawn"); return; }
        double Mean(int i) => rows.Average(r => r[i]) / 1000;
        double[] all = rows.Select(r => r[0] / 1000).OrderBy(x => x).ToArray();
        double[] worst = rows.MaxBy(r => r[0]);
        GD.Print($"perf: {name}: {1000 / Mean(0):F1} fps, frame {Mean(0):F2} ms, 99% {all[(int)(all.Length * .99)]:F1}, worst {all[^1]:F1}, but for {held} held by the driver {most1 / 1000:F1} | nodes {Mean(1):F2} put-off {Mean(2):F2} draw {Mean(3):F2} rest {Mean(4):F2} | gpu {Mean(5):F2} render-cpu {Mean(6):F2} | " +
            $"{draws / rows.Count:F0} draws ({shadow / rows.Count:F0} shadow), {tris / rows.Count / 1e6:F2} M tris | {_views.Count} entities | gc {GC.CollectionCount(0) - gc0}/{GC.CollectionCount(1) - gc1}/{GC.CollectionCount(2) - gc2}, {(GC.GetTotalAllocatedBytes() - bytes) / 1024.0 / rows.Count:F0} kB a frame | " +
            $"video {Performance.GetMonitor(Performance.Monitor.RenderVideoMemUsed) / 1e6:F0} MB, heap {GC.GetTotalMemory(false) / 1e6:F0} MB, process {System.Diagnostics.Process.GetCurrentProcess().WorkingSet64 / 1e6:F0} MB | worst: {string.Join(' ', worst.Select(w => (w / 1000).ToString("F1")))} | {_laps}");
        if (slow.Count > 0) GD.Print($"perf: {name}: {slow.Count} of {rows.Count} over 25 ms: {string.Join(", ", slow.Take(30))}");
    }

    private void PtPart(string what, bool on)
    {
        void Drawn(IEnumerable<Node> of)
        {
            foreach (Node n in of)
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(n)) RenderingServer.InstanceSetVisible(g.GetInstance(), on);
        }
        bool Person(EntityView v) => v.Type is EntityType.Npc or EntityType.Player && v.Root != null;
        switch (what)
        {
            case "people": Drawn(_views.All.Where(Person).Select(v => (Node)v.Root)); break;
            case "things": Drawn(_views.All.Where(v => !Person(v) && v.Root != null).Select(v => (Node)v.Root)); break;
            case "minds":
                _perfNoPeople = !on;
                foreach (EntityView v in _views.All) if (v.Root != null) v.Root.ProcessMode = on ? ProcessModeEnum.Inherit : ProcessModeEnum.Disabled;
                break;
            case "town": Drawn(_structures.Props.GetChildren().OfType<MultiMeshInstance3D>()); break;
            case "land": _land.Visible = on; break;
            case "plants": _land.GetNode<Node3D>("Plants").Visible = on; break;
            case "hud": _ui.Root.Visible = on; break;
            case "shadow": _sun.ShadowEnabled = on; break;
            case "sky": _environment.Environment.BackgroundMode = on ? Godot.Environment.BGMode.Sky : Godot.Environment.BGMode.Color; break;
            case "ssao": _environment.Environment.SsaoEnabled = on; break;
            case "glow": _environment.Environment.GlowEnabled = on; break;
            case "lamps": foreach (Light3D l in AssetRegistry.Descendants<Light3D>(this)) if (l is not DirectionalLight3D) RenderingServer.InstanceSetVisible(l.GetInstance(), on); break;
            case "all": GetViewport().Disable3D = !on; break;
        }
        GD.Print($"perf: {what} {(on ? "on" : "off")}");
    }

    // Two pictures of the nearest of a kind from so many metres: as its parts, and as the one mesh it is from afar.
    private async Task PtPair(string who, float metres, string name)
    {
        EntityView v = _views.All.Where(v => v.Type == EntityType.Npc && v.Model != null && v.One?.Casts == true && v.Label.Contains(who)).OrderBy(v => v.Root.GlobalPosition.DistanceTo(_camera.GlobalPosition)).FirstOrDefault();
        if (v == null) { GD.Print($"perf: pair: no {who}"); return; }
        _fps.FaceToward(Eye, v.Root.GlobalPosition); // who is out of our own view keeps still
        await Wait(1);
        var eye = new Camera3D { Fov = 12, Far = 4000 };
        AddChild(eye);
        eye.MakeCurrent();
        _ui.Root.Visible = false;
        foreach (bool whole in new[] { false, true })
        {
            OneBody.Always = whole;
            for (int i = 0; i < 3; i++)
            {
                Vector3 up = Frame.Up(v.Root.GlobalPosition), at = v.Root.GlobalPosition + up;
                eye.LookAtFromPosition(at + (-v.Root.GlobalBasis.Z * .8f + v.Root.GlobalBasis.X * .5f).Normalized() * metres * 4 + up * metres, at, up);
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
            }
            GetViewport().GetTexture().GetImage().SavePng($"{_ptDir}/{name}-{(whole ? "whole" : "parts")}.png");
        }
        GD.Print($"perf: pair {name}: {v.Label} worn {string.Join(' ', v.Worn)}");
        OneBody.Always = null;
        _ui.Root.Visible = true;
        eye.QueueFree();
        _camera.MakeCurrent();
    }

    private void PtCensus()
    {
        var kinds = new Dictionary<string, (int nodes, int parts, long tris)>();
        void Count(string of, Node under)
        {
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(under))
            {
                if (!g.IsVisibleInTree()) continue;
                Mesh mesh = g is MeshInstance3D m ? m.Mesh : g is MultiMeshInstance3D mm ? mm.Multimesh.Mesh : null;
                float d = g.GlobalPosition.DistanceTo(_camera.GlobalPosition);
                if (g.VisibilityRangeEnd > 0 && d > g.VisibilityRangeEnd || d < g.VisibilityRangeBegin) continue;
                long tris = 0;
                int parts = mesh?.GetSurfaceCount() ?? 1;
                if (mesh is ArrayMesh a) for (int i = 0; i < parts; i++) tris += a.SurfaceGetArrayIndexLen(i) / 3;
                if (g is MultiMeshInstance3D many) tris *= many.Multimesh.InstanceCount;
                var k = kinds.GetValueOrDefault(of);
                kinds[of] = (k.nodes + 1, k.parts + parts, k.tris + tris);
            }
        }
        foreach (EntityView v in _views.All) if (v.Root != null) Count(v.Type switch { EntityType.Npc => "npc", EntityType.Player => "player", EntityType.Node => "node", EntityType.Vehicle => "vehicle", EntityType.Structure => "structure", _ => "other" }, v.Root);
        foreach (Node n in _structures.Props.GetChildren()) Count(n is MultiMeshInstance3D ? "town" : "prop", n);
        if (_land != null) { Node plants = _land.GetNode("Plants"); Count("plants", plants); foreach (Node n in _land.GetChildren()) if (n != plants) Count("land", n); }
        Count("camera", _camera);
        foreach (var (k, c) in kinds) GD.Print($"perf: census {k}: {c.nodes} to draw, {c.parts} parts, {c.tris / 1e6:F2} M tris");
        var near = _views.All.Where(v => v.Type == EntityType.Npc && v.Root != null).Select(v => (v, d: v.Root.GlobalPosition.DistanceTo(_camera.GlobalPosition))).ToArray();
        GD.Print($"perf: census people: {near.Length}, under 25 m {near.Count(n => n.d < 25)}, 50 {near.Count(n => n.d < 50)}, 90 {near.Count(n => n.d < 90)}, 160 {near.Count(n => n.d < 160)}, 500 {near.Count(n => n.d < 500)}");
        GD.Print("perf: census runs: " + string.Join(", ", AssetRegistry.Descendants<Node>(this).Where(n => n.CanProcess() && (n.IsProcessing() || n.IsProcessingInternal())).GroupBy(n => n.GetType().Name).OrderByDescending(g => g.Count()).Take(20).Select(g => $"{g.Key} {g.Count()}")));
        GD.Print($"perf: census whole: {near.Count(n => n.v.One?.Casts == true)} made, {near.Count(n => n.v.One?.Away == true)} drawn so; {OneBody.Spent:F0} ms in {OneBody.Steps} steps, the longest {OneBody.Longest:F1} ms: {OneBody.LongestAt}");
        OneBody.Longest = 0;
        GD.Print($"perf: census skeletons {AssetRegistry.Descendants<Skeleton3D>(this).Count()}, lights {string.Join(", ", AssetRegistry.Descendants<Light3D>(this).Where(l => l.IsVisibleInTree()).GroupBy(l => (l.GetType().Name, l.ShadowEnabled)).Select(g => $"{g.Key} {g.Count()}"))}, nodes {Performance.GetMonitor(Performance.Monitor.ObjectNodeCount)}");
    }
}
