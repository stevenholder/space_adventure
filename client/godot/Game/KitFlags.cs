// The flags and banners of a frontier town (docs/FRONTIER-WAR.md "In a site's file"):
// a piece whose id has .flag or .banner in it flies the colours of who holds the place
// it stands in, and so do the banners, plaques and signs on its buildings (KitMarks.cs).
// All of them are painted by the town's own shader from two numbers on each copy, so
// that a flag costs no more to draw than a wall does.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Game.UI;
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
    }

    private readonly List<Flag> _all = new(), _turning = new();
    private readonly Dictionary<Vector3I, WarPlace> _near = new(); // the place of each square of the map
    private WarState _war;
    private int _version = -1, _known;

    internal int Count => _all.Count;

    internal static float Code(string faction) => Array.IndexOf(Factions.All, faction) + 1;

    /// <summary>What a copy starts with: the colours of the kit it is of.</summary>
    internal static Color Built(string asset) => new(Code(asset.Split('.')[1]), Code(asset.Split('.')[1]), 1);

    internal void Stand(MultiMesh many, Transform3D[] spots, string asset)
    {
        float built = Code(asset.Split('.')[1]);
        for (int i = 0; i < spots.Length; i++)
            _all.Add(new Flag { Many = many, I = i, At = Frame.ToSim(spots[i].Origin), Built = built, Now = built, Was = built });
    }

    private static void Paint(Flag f) => f.Many.SetInstanceCustomData(f.I, new Color(f.Now, f.Was, f.Turn));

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
        }
        if (first || war != null && war.Version != _version)
        {
            _version = war?.Version ?? -1;
            foreach (Flag f in _all)
            {
                float now = f.Place == null ? f.Built : Code(f.Place.Owner);
                if (now == f.Now) continue;
                (f.Was, f.Now, f.Turn) = (first ? now : f.Now, now, first ? 1 : 0);
                Paint(f);
                if (!first && !_turning.Contains(f)) _turning.Add(f);
            }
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
    internal IEnumerable<float> Flown(string place) => _all.Where(f => f.Place?.Id == place).Select(f => f.Now);
}
