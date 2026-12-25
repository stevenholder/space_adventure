using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    // The lift's pictures (#518), the only place that puts one up. Join a server with -play and
    //   -rigLift <dir> [-rigLiftAt station] [-rigLiftCraft vehicle.rover.v2] [-rigLiftFilm] [-rigLiftNear] [-rigLiftWide 1104]
    // Pictures at set moments, or a film: 24 numbered pictures for each second, however slow the machine draws.
    public partial class Boot
    {
        private const int LiftFps = 24;

        private async Task RigLift(string dir)
        {
            async Task<bool> Until(Func<bool> done, double seconds)
            {
                for (double end = Clock.Now + seconds; Clock.Now < end && !done();) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                return done();
            }
            void Quit(string fail) { GD.Print(fail == null ? "lift: PASS" : $"lift: FAIL {fail}"); GetTree().Quit(fail == null ? 0 : 1); }
            Directory.CreateDirectory(dir);
            GetWindow().Borderless = true;
            int wide = int.Parse(Arg("-rigLiftWide") ?? "1672"); // the software renderer runs out of memory at the full width
            GetWindow().Size = new Vector2I(wide, wide * 941 / 1672);
            GetViewport().Disable3D = true; // nothing to see until it is set up, and drawing it costs the software renderer gigabytes
            bool station = Arg("-rigLiftAt") == "station";
            string craft = Arg("-rigLiftCraft") ?? "ship.v1";
            if (!await Until(() => _worldBuilt && _gotSnapshot && _startup == null && Eye.Length() > 1, 240)) { Quit("no world"); return; }
            if (!await Until(() => _stationWork == null && _stations.Count > 0 && _planet.HasNode("Wildflowers"), 240)) GD.Print($"lift: the scenery is not all there: work {_stationWork != null}, stations {_stations.Count}, on the planet {string.Join(" ", _planet.GetChildren().Select(c => c.Name).Distinct().Take(12))}");
            GD.Print($"lift: the world stands at {Clock.Now:0}");
            await Until(() => false, 4);

            // Berth 2 of Haven Port, or pad 1 of Haven Station.
            Transform3D at;
            Node[] floors;
            Godot.Environment air = _environment.Environment;
            if (station)
            {
                var (_, def, node) = _stations.First(s => s.Def.Id == "space.haven-station");
                var hall = node.GetNode<Node3D>("HavenStation");
                at = hall.GlobalTransform * new Transform3D(Basis.Identity, new((float)def.Pads[0][0], 0, (float)def.Pads[0][1]));
                floors = new Node[] { hall };
                foreach (Label3D mark in hall.GetChildren().OfType<Label3D>())
                    if (mark.Position.Y < .1f && mark.GlobalPosition.DistanceTo(at.Origin) < 6) mark.Visible = false; // the pad's number
            }
            else
            {
                const double z = 45;
                double r = _terrain.Datum;
                Vec3 dir3 = new Vec3(0, Math.Sqrt(r * r - z * z), z).Normalized();
                Deck.Tangent(dir3, out Vec3 east, out Vec3 up, out Vec3 north);
                at = new Transform3D(new Basis(Frame.ToGodot(east), Frame.ToGodot(up), Frame.ToGodot(north)), Frame.Draw(dir3 * _terrain.SampleRadius(dir3)));
                floors = new Node[] { _planet, _scenery };
            }
            // The world stands still: a slow display would have people run through the film.
            SetProcess(false);
            _ui.Root.Visible = false;
            foreach (var clip in AssetRegistry.Descendants<AnimationPlayer>(GetTree().Root)) clip.SpeedScale = 0;
            if (station)
            {
                air.FogDensity = 0;
                (air.Sky?.SkyMaterial as ShaderMaterial)?.SetShaderParameter("air", 0f);
            }

            var stage = new Node3D { Name = "lift-stage" };
            AddChild(stage);
            var lift = new HangarLift(_assets, stage, at, floors, _sfx);
            var load = new EntityView { Id = 1, Label = craft, Root = new Node3D() };
            lift.Load.AddChild(load.Root);
            _assets.Attach(craft == "ship.v1" ? "ship.scout" : craft, load.Root, m => load.Model = m);
            if (load.Model == null) { Quit("no " + craft); return; }
            HangarLift.Horn().SaveToWav(Path.Combine(dir, "horn.wav"));
            var eye = new Camera3D { Near = .05f, Far = 4000, Fov = 62 };
            AddChild(eye);
            eye.MakeCurrent();
            if (Flag("-rigLiftNear")) // only what stands round the lift: the whole port is too much for the software renderer
                foreach (var g in AssetRegistry.Descendants<GeometryInstance3D>(GetTree().Root))
                    if (g is MultiMeshInstance3D || !(g.GlobalTransform * g.GetAabb()).Grow(12).HasPoint(at.Origin)) g.Visible = false;
            GetViewport().Disable3D = false;
            GD.Print($"lift: set up at {Time.GetTicksMsec() / 1000} s");
            void Look(Vector3 from, Vector3 to, float fov)
            {
                eye.Fov = fov;
                eye.LookAtFromPosition(at * from, at * to, at.Basis.Y);
            }
            void Pose(double t, bool outwards)
            {
                lift.Show(t, outwards);
                if (craft == "ship.v1") ScoutBody.Of(load, _sfx).Tend(1f / LiftFps, new ScoutFeed { Off = true, Up = Frame.ToSim(at.Basis.Y), Hull = 1 });
            }
            async Task Draw(string name, int settle)
            {
                // The picture there is at the start of a frame is the last one's.
                for (int i = 0; i <= settle; i++) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                using Image shot = GetViewport().GetTexture().GetImage();
                if (name.EndsWith(".jpg")) shot.SaveJpg(Path.Combine(dir, name), .93f); else shot.SavePng(Path.Combine(dir, name));
            }

            // +X is the west of whoever looks north, where the ship's nose points.
            Vector3 stand = station ? new(9.2f, 1.68f, 9.4f) : new(-7.6f, 1.68f, 9.2f);
            if (Flag("-rigLiftFilm"))
            {
                // Half a second shut, out, two seconds parked, away, one second shut.
                int n = 0;
                foreach (var (from, to, outwards) in new[] { (-.5, 10.0, true), (0.0, 9.0, false) })
                    for (double t = from; t < to - 1e-6; t += 1.0 / LiftFps, n++)
                    {
                        Pose(t, outwards);
                        Look(stand, new(0, .5f, -.3f), 58);
                        await Draw($"f{n:0000}.jpg", n == 0 ? 6 : 0);
                    }
                GD.Print($"lift: {n} pictures");
                Quit(null);
                return;
            }
            var views = new (string Name, double T, Vector3 Eye, Vector3 At, float Fov)[]
            {
                ("01-shut", 0, stand, new(0, .5f, -.3f), 58),
                ("02-opening", 1.35, stand, new(0, .5f, -.3f), 58),
                ("03-open-down", 2.45, stand, new(0, .2f, -.3f), 58),
                ("04-half", 4, stand, new(0, .5f, -.3f), 58),
                ("05-nearly", 5.2, stand, new(0, .5f, -.3f), 58),
                ("06-up", 7.95, stand, new(0, .9f, -.3f), 58),
                ("07-above-shut", 0, new(0, 15, -9), new(0, 0, 0), 48),
                ("08-above-opening", 1.35, new(0, 15, -9), new(0, 0, 0), 48),
                ("09-above-half", 4, new(0, 15, -9), new(0, 0, 0), 48),
                ("10-above-up", 7.95, new(0, 15, -9), new(0, 0, 0), 48),
                ("11-into-shaft", 2.45, new(-5.1f, 2.4f, 5.6f), new(1.2f, -3.4f, -1.4f), 72),
                ("12-into-shaft-back", 2.45, new(5.1f, 2.4f, -5.6f), new(-1.2f, -3.4f, 1.4f), 72),
                ("13-lip", 4.6, new(-5.6f, 1.2f, 2.2f), new(-3.2f, -.4f, -.6f), 60),
                ("14-row", 4, new(6.5f, 6, 17), new(0, 0, -2), 55),
                ("15-below", 4, new(9, -40, 26), new(0, 0, 0), 50),
                ("16-plate-empty", 7.95, new(-6.5f, 5.5f, 9.5f), new(0, 0, 0), 55),
            };
            if (station) // under the roof's ribs
                for (int i = 0; i < views.Length; i++)
                    if (views[i].Name.Contains("above")) (views[i].Eye, views[i].Fov) = (new(0, 8.6f, -6.4f), 78);
            string only = Arg("-rigLiftOnly");
            foreach (var v in views)
            {
                if (only != null && !only.Split(',').Contains(v.Name[..2])) continue;
                if (v.Name.StartsWith("15") && !station) continue;
                load.Root.Visible = !v.Name.EndsWith("empty");
                Pose(v.T, true);
                Look(v.Eye, v.At, v.Fov);
                await Draw(v.Name + ".png", 5);
                GD.Print($"lift: {v.Name} at {Time.GetTicksMsec() / 1000} s");
            }
            Quit(null);
        }
    }
}
