using Godot;
using System;
using System.IO;
using System.Threading.Tasks;

namespace SpaceAdventure.Game
{
    public partial class CopperReview
    {
        // Review-only thresholds. A fresh process per case keeps cached models
        // from inflating the baseline memory counters.
        private async Task ProfileCopper(AssetRegistry registry, Camera3D camera)
        {
            Engine.MaxFps = 0;
            string[] args = OS.GetCmdlineUserArgs();
            bool dense = Array.IndexOf(args, "-dense") >= 0;
            bool trial = Array.IndexOf(args, "-candidate") >= 0;
            string label = (trial ? "candidate" : "baseline") + (dense ? "-dense" : "-single");
            var viewport = GetViewport().GetViewportRid();
            RenderingServer.ViewportSetMeasureRenderTime(viewport, true);
            Material shared = null;
            var placements = new Node3D[dense ? 49 : 1];
            var models = new Node3D[placements.Length, trial ? 3 : 1];
            for (int i = 0; i < placements.Length; ++i)
            {
                // Keep the first deposit on the camera axis in both layouts.
                var group = new Node3D { Position = new Vector3(((i + 3) % 7 - 3) * 1.8f, 0, -(i / 7) * 1.8f) };
                AddChild(group);
                placements[i] = group;
                for (int lod = 0; lod < models.GetLength(1); ++lod)
                {
                    string id = trial ? "review.copper." + lod : "prop.node.ore.copper";
                    Node3D holder = null;
                    registry.Attach(id, group, node => holder = node);
                    if (holder == null) throw new InvalidDataException("Missing review model " + id);
                    if (trial)
                    {
                        int surfaces = 0;
                        foreach (var part in AssetRegistry.Descendants<MeshInstance3D>(holder))
                        {
                            var material = part.GetActiveMaterial(0);
                            shared ??= material;
                            if (material == null || material != shared)
                                throw new InvalidDataException("Copper LODs must share one material");
                            surfaces += part.Mesh.GetSurfaceCount();
                        }
                        if (surfaces != 1) throw new InvalidDataException("Expected one copper surface");
                    }
                    models[i, lod] = holder;
                }
            }

            using var csv = new StreamWriter(Path.Combine(registry.Root, label + ".csv"));
            csv.WriteLine("frame,distance,near,mid,far,interval_us,gpu_ms,draws,primitives,texture_bytes,buffer_bytes");
            ulong last = 0;
            for (int frame = -90; frame < 480; ++frame)
            {
                float z = 11f + 9f * Mathf.Cos(Mathf.Tau * Math.Max(0, frame) / 479f);
                camera.LookAtFromPosition(new Vector3(0, 1.6f, z), new Vector3(0, .45f, 0), Vector3.Up);
                int near = 0, mid = 0, far = 0;
                for (int i = 0; i < placements.Length; ++i)
                {
                    float d = camera.Position.DistanceTo(placements[i].Position);
                    int tier = d < 6 ? 0 : d < 12 ? 1 : 2;
                    if (tier == 0) near++;
                    else if (tier == 1) mid++;
                    else far++;
                    if (trial)
                        for (int j = 0; j < 3; ++j) models[i, j].Visible = j == tier;
                }
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                ulong now = Time.GetTicksUsec();
                if (frame >= 0)
                {
                    double gpu = RenderingServer.ViewportGetMeasuredRenderTimeGpu(viewport);
                    ulong draws = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalDrawCallsInFrame);
                    ulong primitives = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TotalPrimitivesInFrame);
                    ulong textures = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.TextureMemUsed);
                    ulong buffers = RenderingServer.GetRenderingInfo(RenderingServer.RenderingInfo.BufferMemUsed);
                    csv.WriteLine(FormattableString.Invariant($"{frame},{z},{near},{mid},{far},{now-last},{gpu},{draws},{primitives},{textures},{buffers}"));
                }
                last = now;
            }
            GD.Print("Copper budget ", label, " ", GetViewport().GetTexture().GetSize(), " ", RenderingServer.GetVideoAdapterName());
        }
    }
}
