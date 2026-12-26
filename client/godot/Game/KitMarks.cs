// What of a kit's model changes with the owner (docs/FRONTIER.md "The building kit"): the nodes mark.*.
// A banner, a plaque or a sign plate gets the owner's field and emblem in place of what was painted on it,
// a square of mark.emblem the emblem alone, a striped awning the owner's colour. KitFlags.cs draws them.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Newtonsoft.Json.Linq;

namespace SpaceAdventure.Game;

internal sealed class KitMarks
{
    // What the shader does with a corner: 0 nothing, then a kind, plus how high it lies in its mark (0 to 1).
    private const float Cloth = 1, Alone = 3, Dyed = 5, Drop = -1;
    internal const float Flat = 9; // in place of the way it runs: it lies on the ground

    // The factions' own colours, and what they paint their emblems with.
    private static readonly string[] Dyes = { "Cobalt canvas", "Coastguard cobalt", "Assembly jade", "Red canvas" };
    private static readonly string[] Inks = { "Marking white", "Rain shell", "Stencil bone" };

    /// <summary>Of each part that changes, for each corner: where in the emblem's square, the kind, which way it runs.</summary>
    internal readonly Dictionary<JToken, Vector4[]> Corners = new();
    /// <summary>What was painted there: the shader draws the owner's.</summary>
    internal readonly HashSet<JToken> Gone = new();
    /// <summary>The squares that are nothing but an emblem.</summary>
    internal readonly HashSet<JToken> Squares = new();
    internal bool Any => Corners.Count > 0;

    private sealed class Sheet
    {
        internal JToken Part;
        internal int[] At;                  // its corners in the part
        internal Vector3 Low = new(1e9f, 1e9f, 1e9f), High = new(-1e9f, -1e9f, -1e9f), Faces;
        internal Aabb? Emblem;
        internal Aabb Box => new(Low, High - Low);
    }

    /// <summary>corners and triangles read a part, turned as KitTown stands it. banner: the whole piece is a flag.</summary>
    internal static KitMarks Of(JObject doc, bool banner, Func<JToken, Vector3[]> corners, Func<JToken, int[]> triangles)
    {
        var marks = new KitMarks();
        var parts = new List<(JToken part, string kind, string paint)>();
        foreach (JToken node in doc["nodes"])
        {
            if (node["mesh"] == null) continue;
            string name = (string)node["name"] ?? "", kind = name.StartsWith("mark.") ? name[5..] : "";
            foreach (JToken part in doc["meshes"][(int)node["mesh"]]["primitives"])
            {
                string paint = (string)doc["materials"][(int)part["material"]]["name"] ?? "";
                if (kind != "" || banner && paint.StartsWith("Banner")) parts.Add((part, kind, paint));
            }
        }
        if (parts.Count == 0) return marks;
        var at = parts.ToDictionary(p => p.part, p => corners(p.part));
        if (banner)
        {
            Sheet[] all = parts.Select(p => Whole(p.part, at[p.part], triangles(p.part))).OrderByDescending(s => s.Box.Size.Length()).ToArray();
            foreach (Sheet s in all.Skip(1)) { marks.Gone.Add(s.Part); all[0].Emblem = all[0].Emblem?.Merge(s.Box) ?? s.Box; }
            Vector3 size = all[0].Box.Size;
            marks.Lay(all[0], at[all[0].Part], Cloth, size.Z > size.X ? new Vector3(0, 0, 1) : new Vector3(1, 0, 0), false);
            return marks;
        }

        var sheets = new List<(Sheet sheet, string kind)>();
        foreach (var (part, kind, paint) in parts.Where(p => Dyes.Contains(p.paint)))
            if (kind is "awning" or "sail") marks.Corners[part] = at[part].Select(_ => new Vector4(0, 0, Dyed + .5f, 0)).ToArray();
            else sheets.AddRange(Pieces(part, at[part], triangles(part)).Select(s => (s, kind)));
        Sheet Under(Vector3 p, string kind) => sheets.Where(s => kind == null || s.kind == kind).Select(s => s.sheet)
            .Select(s => (s, d: p.DistanceTo(p.Clamp(s.Low, s.High)))).Where(q => q.d < .5f).OrderBy(q => q.d).FirstOrDefault().s;
        foreach (var (part, kind, paint) in parts)
        {
            if (kind == "emblem")
            {
                marks.Squares.Add(part);
                foreach (Sheet square in Pieces(part, at[part], triangles(part)))
                {
                    Sheet under = Under(square.Box.GetCenter(), null);
                    if (under != null) under.Emblem = under.Emblem?.Merge(square.Box) ?? square.Box;
                    marks.Lay(square, at[part], under != null ? Drop : Alone, Across(square), true);
                }
            }
            else if (Inks.Contains(paint) && kind is not ("awning" or "sail"))
            {
                Sheet[] ink = Pieces(part, at[part], triangles(part)).ToArray(), on = ink.Select(s => Under(s.Box.GetCenter(), kind)).ToArray();
                if (on.Contains(null)) continue; // no emblem of a sheet: it stays as it is
                marks.Gone.Add(part);
                for (int i = 0; i < ink.Length; i++) on[i].Emblem = on[i].Emblem?.Merge(ink[i].Box) ?? ink[i].Box;
            }
        }
        foreach (var (sheet, _) in sheets) marks.Lay(sheet, at[sheet.Part], Cloth, Across(sheet), false);
        return marks;
    }

    /// <summary>Which way a sheet runs: along the ground, square to the way it faces; none if it lies flat.</summary>
    private static Vector3 Across(Sheet s)
    {
        Vector3 n = s.Faces.Normalized();
        return Mathf.Abs(n.Y) > .8f ? Vector3.Zero : new Vector3(n.Z, 0, -n.X).Normalized();
    }

    private void Lay(Sheet s, Vector3[] at, float kind, Vector3 across, bool whole)
    {
        bool flat = across == Vector3.Zero;
        Vector3 x = flat ? new(-1, 0, 0) : across, y = flat ? new(0, 0, 1) : new(0, 1, 0);
        (float low, float high) Along(Vector3 way) => (s.At.Min(i => at[i].Dot(way)), s.At.Max(i => at[i].Dot(way)));
        var (left, right) = Along(x);
        var (foot, head) = Along(y);
        float wide = right - left, tall = head - foot, size = .68f * Mathf.Min(wide, tall);
        var middle = new Vector2((left + right) / 2, (foot + head) / 2);
        if (whole) size = Mathf.Max(wide, tall);
        else if (tall > 1.6f * wide) middle.Y = head - .8f * wide; // a long one has it at the top
        else if (s.Emblem is { } e)
        {
            Vector3 c = e.GetCenter();
            middle = new(c.Dot(x), c.Dot(y));
            size = Mathf.Min(wide * .8f, Mathf.Max(e.Size.Y, Mathf.Abs(e.Size.Dot(x.Abs()))) * 1.15f);
        }
        if (!Corners.TryGetValue(s.Part, out Vector4[] codes)) Corners[s.Part] = codes = new Vector4[at.Length];
        foreach (int i in s.At)
            codes[i] = new Vector4((at[i].Dot(x) - middle.X) / size, (at[i].Dot(y) - middle.Y) / size,
                kind < 0 ? kind : kind + Mathf.Clamp((at[i].Dot(y) - foot) / Mathf.Max(.01f, tall), 0, 1), flat ? Flat : Mathf.Atan2(x.Z, x.X));
    }

    private static Sheet Whole(JToken part, Vector3[] at, int[] tri) => new()
    {
        Part = part, At = Enumerable.Range(0, at.Length).ToArray(),
        Low = at.Aggregate((a, b) => a.Min(b)), High = at.Aggregate((a, b) => a.Max(b)), Faces = Vector3.Back,
    };

    /// <summary>The pieces of a part that touch nowhere, each a banner or a plate.</summary>
    private static IEnumerable<Sheet> Pieces(JToken part, Vector3[] at, int[] tri)
    {
        var same = new Dictionary<Vector3I, int>();
        int[] up = Enumerable.Range(0, at.Length).ToArray();
        int Root(int i) { while (up[i] != i) i = up[i] = up[up[i]]; return i; }
        for (int i = 0; i < at.Length; i++)
        {
            var key = (Vector3I)(at[i] * 1000).Round();
            if (same.TryGetValue(key, out int first)) up[Root(i)] = Root(first); else same[key] = i;
        }
        for (int i = 0; i < tri.Length; i += 3) { up[Root(tri[i])] = Root(tri[i + 1]); up[Root(tri[i + 1])] = Root(tri[i + 2]); }
        var all = Enumerable.Range(0, at.Length).GroupBy(Root).ToDictionary(g => g.Key, g => new Sheet
        {
            Part = part, At = g.ToArray(), Low = g.Select(i => at[i]).Aggregate((a, b) => a.Min(b)), High = g.Select(i => at[i]).Aggregate((a, b) => a.Max(b)),
        });
        for (int i = 0; i < tri.Length; i += 3)
        {
            Sheet s = all[Root(tri[i])];
            Vector3 n = (at[tri[i + 1]] - at[tri[i]]).Cross(at[tri[i + 2]] - at[tri[i]]);
            if (n.Length() > s.Faces.Length()) s.Faces = n; // its largest triangle says
        }
        return all.Values;
    }

    /// <summary>Whether a triangle is still drawn: a square before a banner is not, the banner has the emblem.</summary>
    internal static bool Shown(Vector4[] codes, int corner) => codes == null || codes[corner].Z >= 0;
}
