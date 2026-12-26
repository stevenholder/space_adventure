// Pictures of a city from where one likes, by the client in the game (docs/WORLDS.md "To look at one"):
//   ... -play -serverUrl ws://127.0.0.1:18560/ws -cityViews views.txt -cityShots dir
// A line of views.txt: name, metres east and north of the city's middle, metres over its level, course, pitch
// [field of view [seconds to wait first]]. Who is logged in stays where they are; the picture is taken by a camera of its own.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public sealed partial class Boot
{
    private async System.Threading.Tasks.Task RigCityViews(string file, string dir)
    {
        async System.Threading.Tasks.Task Frames(int n) { while (n-- > 0) await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame); }
        for (double end = Clock.Now + 180; Clock.Now < end && !(_worldBuilt && _gotSnapshot && _startup == null && Eye.Length() > 1);) await Frames(1);
        await Frames(120);
        DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
        Engine.MaxFps = 0;
        Directory.CreateDirectory(dir);
        var eye = new Camera3D { Near = .05f, Far = 10000 };
        AddChild(eye);
        foreach (Node n in GetTree().Root.FindChildren("*", "CanvasLayer", true, false)) ((CanvasLayer)n).Visible = false;
        SecurityDef city = _character.Defs.Security[0];
        Deck.Tangent(new Vec3(city.Dir[0], city.Dir[1], city.Dir[2]), out Vec3 east, out Vec3 up, out Vec3 north);
        foreach (string line in File.ReadAllLines(file))
        {
            string[] a = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (a.Length < 6 || a[0].StartsWith('#')) continue;
            double[] v = a.Skip(1).Select(s => double.Parse(s, CultureInfo.InvariantCulture)).ToArray();
            Vec3 at = (up * _terrain.Datum + east * v[0] + north * v[1]).Normalized(), n = (north - at * Vec3.Dot(north, at)).Normalized(), e = Vec3.Cross(at, n);
            double c = v[3] * Math.PI / 180, p = v[4] * Math.PI / 180;
            Vec3 way = (n * Math.Cos(c) + e * Math.Sin(c)) * Math.Cos(p) + at * Math.Sin(p), from = at * (_terrain.Datum + v[2]);
            eye.Fov = v.Length > 5 ? (float)v[5] : 70;
            if (v.Length > 6) await ToSignal(GetTree().CreateTimer(v[6]), SceneTreeTimer.SignalName.Timeout);
            var times = new List<double>();
            for (int i = 0; i < 60; i++)
            {
                eye.LookAtFromPosition(Frame.Draw(from), Frame.Draw(from + way * 100), Frame.ToGodot(at));
                eye.MakeCurrent();
                await Frames(1);
                if (i > 20) times.Add(GetProcessDeltaTime());
            }
            times.Sort();
            GetViewport().GetTexture().GetImage().SavePng(Path.Combine(dir, a[0] + ".png"));
            GD.Print(FormattableString.Invariant($"city view {a[0]}: {times[times.Count / 2] * 1000:F1} ms a frame, {Performance.GetMonitor(Performance.Monitor.RenderTotalDrawCallsInFrame):F0} draws, {Performance.GetMonitor(Performance.Monitor.RenderTotalPrimitivesInFrame) / 1e6:F2} M triangles"));
        }
        GetTree().Quit();
    }
}
