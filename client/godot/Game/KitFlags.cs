// The flags and banners of a frontier town (docs/FRONTIER-WAR.md "In a site's file"):
// a piece whose id has .flag or .banner in it flies the colours of who holds the place
// it stands in. The cloth of all of them is painted by the town's own shader from two
// numbers on each copy, so that a flag costs no more to draw than a wall does.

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
        varying vec4 cloth;             // where in the mark's square, 1 + how high on the cloth, which way it runs
        varying flat vec3 whose;        // now, before, how far between
        varying vec3 across;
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
        .Replace("RAISE", flag ? "cloth=CUSTOM1; whose=INSTANCE_CUSTOM.xyz; across=(MODELVIEW_MATRIX*vec4(cloth.w<.5?vec3(1.,0.,0.):vec3(0.,0.,1.),0.)).xyz;" : "")
        .Replace("FLY", !flag ? "" : """
            if(cloth.z>.5){
                vec3 rise=(VIEW_MATRIX*MODEL_MATRIX*vec4(0.,1.,0.,0.)).xyz;
                vec2 q=cloth.xy*16.;
                if(dot(cross(across,rise),VIEW)<0.) q.x=-q.x;      // it reads the same from behind
                float shade=mix(1.,dot(c.rgb,vec3(.3,.5,.2))*1.35,.5), seam=whose.z*1.04-.02-(cloth.z-1.);
                ALBEDO=flown(seam>0.?whose.x:whose.y,q,shade);
                if(whose.z<.999) ALBEDO=mix(ALBEDO,vec3(.9,.85,.7),1.-smoothstep(0.,.02,abs(seam)));
            }
            """);

    // ---- a model's cloth -------------------------------------------------------

    /// <summary>The part of a model that is the cloth, and the parts that were painted on it.</summary>
    internal sealed class Cloth
    {
        internal JToken Sheet;
        internal readonly HashSet<JToken> Emblems = new();
        private Vector3 _low, _high, _middle;
        private float _size = 1;
        private bool _z;

        internal void Fit(Aabb sheet, Aabb? emblem)
        {
            (_low, _high) = (sheet.Position, sheet.End);
            _z = sheet.Size.Z > sheet.Size.X;
            float wide = _z ? sheet.Size.Z : sheet.Size.X, high = sheet.Size.Y;
            if (emblem is { } e)
            {
                _middle = e.GetCenter();
                _size = Mathf.Min(wide * .8f, Mathf.Max(e.Size.Y, _z ? e.Size.Z : e.Size.X) * 1.15f);
            }
            else
            {
                _size = .68f * Mathf.Min(wide, high);
                _middle = sheet.GetCenter();
                if (high > 1.6f * wide) _middle.Y = sheet.End.Y - .8f * wide; // a long one has it at the top
            }
        }

        internal void Lay(List<float> into, Vector3 p, bool cloth)
        {
            into.Add(cloth ? ((_z ? p.Z - _middle.Z : p.X - _middle.X) / _size) : 0);
            into.Add(cloth ? (p.Y - _middle.Y) / _size : 0);
            into.Add(cloth ? 1 + Mathf.Clamp((p.Y - _low.Y) / Mathf.Max(.01f, _high.Y - _low.Y), 0, 1) : 0);
            into.Add(_z ? 1 : 0);
        }
    }

    /// <summary>What a kit calls its flag: parts of a node mark.*, or materials named Banner. The largest is the cloth.</summary>
    internal static Cloth ClothOf(JObject doc)
    {
        var cloth = new Cloth();
        var parts = new List<(JToken part, Aabb box)>();
        foreach (JToken node in doc["nodes"])
        {
            if (node["mesh"] == null) continue;
            bool mark = ((string)node["name"] ?? "").StartsWith("mark.");
            foreach (JToken part in doc["meshes"][(int)node["mesh"]]["primitives"])
            {
                if (!mark && !((string)doc["materials"][(int)part["material"]]["name"] ?? "").StartsWith("Banner")) continue;
                JToken at = doc["accessors"][(int)part["attributes"]["POSITION"]];
                Vector3 V(string key) => new((float)at[key][0], (float)at[key][1], (float)at[key][2]);
                Vector3 low = V("min"), high = V("max");
                parts.Add((part, new Aabb(new(-high.X, low.Y, -high.Z), high - low))); // turned as KitTown stands it
            }
        }
        if (parts.Count == 0) return cloth;
        var sheet = parts.OrderByDescending(p => p.box.Size.Length()).First();
        cloth.Sheet = sheet.part;
        foreach (var p in parts) if (p.part != sheet.part) cloth.Emblems.Add(p.part);
        var rest = parts.Where(p => p.part != sheet.part).Select(p => p.box).ToArray();
        cloth.Fit(sheet.box, rest.Length == 0 ? null : rest.Aggregate((a, b) => a.Merge(b)));
        return cloth;
    }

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
    private WarState _war;
    private int _version = -1, _known;

    internal int Count => _all.Count;

    internal static float Code(string faction) => Array.IndexOf(Factions.All, faction) + 1;

    internal void Stand(MultiMesh many, Transform3D[] spots, string asset)
    {
        Vector3 middle = spots.Aggregate(Vector3.Zero, (a, t) => a + t.Origin) / spots.Length;
        float built = Code(asset.Split('.')[1]);
        for (int i = 0; i < spots.Length; i++)
        {
            many.SetInstanceTransform(i, new Transform3D(spots[i].Basis, spots[i].Origin - middle));
            var f = new Flag { Many = many, I = i, At = Frame.ToSim(spots[i].Origin), Built = built, Now = built, Was = built };
            Paint(f);
            _all.Add(f);
        }
    }

    private static void Paint(Flag f) => f.Many.SetInstanceCustomData(f.I, new Color(f.Now, f.Was, f.Turn));

    /// <summary>Each frame: what changed hands runs up its new flag.</summary>
    internal void Follow(WarState war, float dt)
    {
        bool first = war != _war || _all.Count != _known;
        if (first)
        {
            (_war, _known) = (war, _all.Count);
            foreach (Flag f in _all)
                f.Place = war?.Places.Values.Where(p => war.Metres(f.At.Normalized(), p) < Reach).OrderBy(p => war.Metres(f.At.Normalized(), p)).FirstOrDefault();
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
