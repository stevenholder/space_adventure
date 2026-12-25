using Godot;
using System;
using System.IO;

namespace SpaceAdventure.Game
{
    // Offline client review scene. Uses the normal manifest, flip and PBR path.
    public partial class CopperReview : Node3D
    {
        public override async void _Ready()
        {
            try
            {
                var registry = new AssetRegistry(new StandardMaterial3D { VertexColorUseAsAlbedo = true });
                var camera = new Camera3D { Fov = 60, Near = .05f, Current = true };
                AddChild(camera);
                var sun = new DirectionalLight3D { ShadowEnabled = true };
                Look.Sun(sun);
                AddChild(sun);
                sun.LookAtFromPosition(Vector3.Zero, new Vector3(-.527f,-.574f,.627f), Vector3.Up);
                AddChild(new WorldEnvironment { Environment = new Godot.Environment {
                    BackgroundMode = Godot.Environment.BGMode.Color,
                    BackgroundColor = new Color("98aec2"),
                    AmbientLightSource = Godot.Environment.AmbientSource.Color,
                    AmbientLightColor = new Color("b6c7d5"), AmbientLightEnergy = .55f
                }});
                AddChild(new MeshInstance3D { Mesh = new PlaneMesh { Size = new Vector2(90,90) },
                    MaterialOverride = new StandardMaterial3D { AlbedoColor = new Color("94795e") } });
                if (Array.IndexOf(OS.GetCmdlineUserArgs(), "-copperBudget") >= 0)
                {
                    await ProfileCopper(registry, camera);
                    GetTree().Quit();
                    return;
                }
                var deposit = new Node3D();
                AddChild(deposit);
                registry.Attach("prop.node.ore.copper", deposit, null);
                if (deposit.GetChildCount() == 0) throw new InvalidOperationException("Missing copper model");
                foreach (string shot in new [] { "near", "approach", "rear", "depleted" })
                {
                    bool empty = shot == "depleted";
                    deposit.Scale = Vector3.One * (empty ? .6f : 1f);
                    foreach (var geo in AssetRegistry.Descendants<GeometryInstance3D>(deposit))
                        geo.Transparency = empty ? .45f : 0f;
                    var eye = new Vector3(.68f, 0, 1.65f) * (shot == "approach" ? 3 : shot == "rear" ? -1 : 1);
                    eye.Y = 1.65f;
                    camera.LookAtFromPosition(eye, Vector3.Up * .42f, Vector3.Up);
                    for (int i=0; i<5; i++) await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                    using var image = GetViewport().GetTexture().GetImage();
                    if (image.SavePng(Path.Combine(registry.Root,shot+".png")) != Error.Ok)
                        throw new IOException("Failed to save " + shot);
                    GD.Print("Copper review ", shot, " ", RenderingServer.GetCurrentRenderingMethod());
                }
                GetTree().Quit();
            }
            catch (Exception ex) { GD.PushError(ex.ToString()); GetTree().Quit(1); }
        }
    }
}
