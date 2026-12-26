// The flags and banners of a frontier town (docs/FRONTIER-WAR.md "In a site's file"):
// a piece whose id has .flag or .banner in it flies the colours of who holds the place
// it stands in, and so do the banners, plaques and signs on its buildings (KitMarks.cs).
// All of them are painted by the town's own shader from two numbers on each copy, so
// that a flag costs no more to draw than a wall does.
// In the same way a stillage shows as many cases as the store of its place has, and a
// machine stands still while the place has no work (FRONTIER-WAR.md "A yard shows its store").

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal sealed class KitFlags
{
    private const double Reach = 420;   // metres from a place's middle: past that a piece is nobody's
    private const float Changes = 2.6f; // seconds from one flag to the next

    // The small places (struct.wild) are nobody's: the string of flags there is only a string of flags.
    internal static bool Is(string asset) => (asset.Contains(".flag") || asset.Contains(".banner")) && !asset.Contains(".wild.");

    // ---- the shader ------------------------------------------------------------

    // q in the mark's own square, 16 by 16 round its middle, up is up (VIS-09 on issue #150).
    private const string Marks = """
        varying vec4 cloth;             // where in the mark's square, what it is and how high in it, which way it runs: KitMarks.cs
        varying flat vec3 whose;        // now, before, how far between
        varying vec3 across;
        varying vec3 rise;
        vec3 field_of(float f){
            if(f<.5) return vec3(.1500,.1330,.1080); // a warm grey: in the shade the sky turns the chart's own into a blue
            if(f<1.5) return vec3(.0176,.0976,.4793);
            if(f<2.5) return vec3(.5029,.0578,.0242);
            return vec3(.0086,.1329,.0782);
        }
        float in_box(vec2 q, vec2 middle, vec2 half_){ vec2 d=abs(q-middle)-half_; return max(d.x,d.y); }
        float mark_of(float f, vec2 q){   // metres inside below 0
            if(f<.5) return abs(abs(q.x)+abs(q.y)-5.5)*.7-.9;
            if(f<1.5){
                float arch=min(in_box(q,vec2(0.,-6.5),vec2(3.,3.)),length(q-vec2(0.,-3.5))-3.);
                return min(in_box(q,vec2(0.,4.5),vec2(7.,1.5)),max(in_box(q,vec2(0.,-2.25),vec2(6.,3.75)),-arch));
            }
            if(f<2.5){
                float lean=q.y/3.;
                return max(min(abs(q.x+3.-lean),abs(q.x-3.-lean))-1.7,abs(q.y)-6.);
            }
            float r=length(q);
            return min(abs(r-6.)-1.,r-2.1);
        }
        vec3 flown(float f, vec2 q, float shade){
            float d=mark_of(f,q), w=max(fwidth(d),.02);
            return mix(field_of(f),vec3(.905,.863,.738),1.-smoothstep(-w,w,d))*shade;
        }
        """;

    internal static string Shade(string code, bool flag) => code
        .Replace("// FLAG", flag ? Marks : "")
        .Replace("RAISE", flag ? "cloth=CUSTOM1; whose=INSTANCE_CUSTOM.xyz; across=(MODELVIEW_MATRIX*vec4(cos(cloth.w),0.,sin(cloth.w),0.)).xyz; rise=(MODELVIEW_MATRIX*vec4(0.,1.,0.,0.)).xyz;" : "")
        .Replace("FLY", !flag ? "" : """
            if(cloth.z>.5){
                float what=floor(cloth.z*.5-.499), high=cloth.z-1.-2.*what;
                vec2 q=cloth.xy*16.;
                if(cloth.w<8.&&dot(cross(across,rise),VIEW)<0.) q.x=-q.x;      // it reads the same from behind
                float shade=mix(1.,dot(c.rgb,vec3(.3,.5,.2))*1.35,.5), seam=whose.z*1.04-.02-high, f=seam>0.?whose.x:whose.y;
                if(what<.5) ALBEDO=flown(f,q,shade);
                else if(what>1.5) ALBEDO=field_of(f)*shade;
                ALONE
                if(whose.z<.999&&abs(what-1.)>.5) ALBEDO=mix(ALBEDO,vec3(.9,.85,.7),1.-smoothstep(0.,.02,abs(seam)));
            }
            """);

    // ---- the ones that stand -----------------------------------------------------

    private sealed class Flag
    {
        internal MultiMesh Many;
        internal int I;
        internal Vec3 At;
        internal float Built, Now, Was, Turn = 1;
        internal WarPlace Place;
        internal bool Flies, Store;         // whose the place is; what it has in store, or whether it works
        internal int RoomRaw, RoomSupply;   // the cases it can show
        internal int Raw, Supply, Works = 1; // what it shows
    }

    private readonly List<Flag> _all = new(), _turning = new();
    private readonly Dictionary<Vector3I, WarPlace> _near = new(); // the place of each square of the map
    private WarState _war;
    private int _version = -1, _known;

    internal int Count => _all.Count;

    internal static float Code(string faction) => Array.IndexOf(Factions.All, faction) + 1;

    /// <summary>What a copy starts with: the colours of the kit it is of, or more than half of what it can hold.</summary>
    internal static Color Built(string asset, bool flies, int raw, int supply) =>
        flies ? new(Code(asset.Split('.')[1]), Code(asset.Split('.')[1]), 1, 1) : new(Some(raw), Some(supply), 0, 1);

    private static int Some(int room) => (room * 5 + 7) / 8;

    internal void Stand(MultiMesh many, Transform3D[] spots, string asset, bool flies, bool store, int raw, int supply)
    {
        float built = Code(asset.Split('.')[1]);
        for (int i = 0; i < spots.Length; i++)
            _all.Add(new Flag { Many = many, I = i, At = Frame.ToSim(spots[i].Origin), Built = built, Now = built, Was = built, Flies = flies, Store = store, RoomRaw = raw, RoomSupply = supply, Raw = Some(raw), Supply = Some(supply) });
    }

    private static void Paint(Flag f) => f.Many.SetInstanceCustomData(f.I, f.Flies ? new Color(f.Now, f.Was, f.Turn, f.Works) : new Color(f.Raw, f.Supply, 0, f.Works));

    /// <summary>
    /// Shares what a place has in store among all that can show it, each as full as the next, down to a single
    /// case: where a place has room for as many cases as it holds, there is one for each.
    /// </summary>
    internal static int[] Share(int[] rooms, double stock, double holds)
    {
        int all = rooms.Sum(), left = holds <= 0 || all == 0 ? 0 : (int)Math.Clamp(Math.Ceiling(Math.Floor(stock) * all / holds - 1e-6), 0, all);
        var each = rooms.Select(r => all == 0 ? 0 : (int)((long)left * r / all)).ToArray();
        left -= each.Sum();
        for (int i = 0; left > 0; i = (i + 1) % rooms.Length) if (each[i] < rooms[i]) { each[i]++; left--; }
        return each;
    }

    /// <summary>The yard of one place. A piece and its lod1 are two copies in one spot, and show the same.</summary>
    private sealed class Yard
    {
        internal WarPlace Place;
        internal Flag[][] Stands;
        internal Flag[] Machines;
        internal int[] Raw, Supply;     // what each stand has room for
        internal (double, double, double) Told = (-1, 0, 0);
    }

    private readonly List<Yard> _yards = new();

    private void FindYards()
    {
        _yards.Clear();
        foreach (var place in _all.Where(f => f.Store && f.Place != null).GroupBy(f => f.Place))
        {
            Flag[][] stands = place.Where(f => f.RoomRaw + f.RoomSupply > 0).GroupBy(f => f.At).OrderBy(g => g.Key.X).ThenBy(g => g.Key.Z).Select(g => g.ToArray()).ToArray();
            _yards.Add(new Yard { Place = place.Key, Stands = stands, Machines = place.Where(f => f.RoomRaw + f.RoomSupply == 0).ToArray(), Raw = stands.Select(g => g[0].RoomRaw).ToArray(), Supply = stands.Select(g => g[0].RoomSupply).ToArray() });
        }
    }

    private static void Store(WarState war, Yard y)
    {
        WarPlace p = y.Place;
        var now = (p.Now.Raw, p.Now.Supply, WarMarket.Holds(war.Rules, p, Freight.Supply));
        if (!p.Known || now == y.Told) return;
        y.Told = now;
        int works = war.Works(p) ? 1 : 0;
        int[] raw = Share(y.Raw, p.Now.Raw, WarMarket.Holds(war.Rules, p, Freight.Raw)), supply = Share(y.Supply, p.Now.Supply, now.Item3);
        for (int i = 0; i < y.Stands.Length; i++)
            foreach (Flag f in y.Stands[i])
                if ((f.Raw, f.Supply, f.Works) != (raw[i], supply[i], works)) { (f.Raw, f.Supply, f.Works) = (raw[i], supply[i], works); Paint(f); }
        foreach (Flag f in y.Machines) if (f.Works != works) { f.Works = works; Paint(f); }
    }

    /// <summary>Each frame: what changed hands runs up its new flag.</summary>
    internal void Follow(WarState war, float dt)
    {
        bool first = war != _war || _all.Count != _known;
        if (first)
        {
            (_war, _known) = (war, _all.Count);
            _near.Clear();
            foreach (Flag f in _all)
            {
                var square = (Vector3I)(Frame.ToGodot(f.At) / 32).Round();
                if (!_near.TryGetValue(square, out WarPlace near))
                    _near[square] = near = war?.Places.Values.Where(p => war.Metres(f.At.Normalized(), p) < Reach).OrderBy(p => war.Metres(f.At.Normalized(), p)).FirstOrDefault();
                f.Place = near;
            }
            FindYards();
        }
        if (first || war != null && war.Version != _version)
        {
            _version = war?.Version ?? -1;
            foreach (Flag f in _all.Where(f => f.Flies))
            {
                float now = f.Place == null ? f.Built : Code(f.Place.Owner);
                if (now == f.Now) continue;
                (f.Was, f.Now, f.Turn) = (first ? now : f.Now, now, first ? 1 : 0);
                Paint(f);
                if (!first && !_turning.Contains(f)) _turning.Add(f);
            }
            if (war is { On: true }) foreach (Yard y in _yards) Store(war, y);
        }
        for (int i = _turning.Count - 1; i >= 0; i--)
        {
            Flag f = _turning[i];
            f.Turn = Mathf.Min(1, f.Turn + dt / Changes);
            Paint(f);
            if (f.Turn >= 1) _turning.RemoveAt(i);
        }
    }

    /// <summary>What the flags near a spot show, for the tests: faction codes.</summary>
    internal IEnumerable<float> Flown(string place) => _all.Where(f => f.Flies && f.Place?.Id == place).Select(f => f.Now);

    /// <summary>What the stores of a place show, for the tests: cases of raw freight and of supplies, and whether it works.</summary>
    internal (int Raw, int Supply, bool Works) Shown(string place)
    {
        var there = _all.Where(f => f.Store && f.Place?.Id == place).GroupBy(f => f.At).Select(g => g.First()).ToArray();
        return (there.Sum(f => f.Raw), there.Sum(f => f.Supply), there.Length > 0 && there.All(f => f.Works == 1));
    }
}
