// The three factions' colours and marks (docs/visual/FACTIONS.md, geometry in VIS-09
// on issue #150), drawn on any canvas. A colour says whose something is. It never
// says friend or enemy: that is Tint(Stance), which has its own colours and shapes.

using System;
using Godot;

namespace SpaceAdventure.Game.UI;

internal static class FactionMark
{
    internal static readonly Color Ivory = new("f4efdf");
    private static readonly Color Nobodys = new("59646b");

    /// <summary>The faction's own colour: fields, flags, plates.</summary>
    internal static Color Field(string id) => id switch
    {
        Factions.Compact => new("2458B8"), Factions.League => new("BC442B"), Factions.Assembly => new("17664F"),
        Factions.Raider => new("4a3140"), _ => Nobodys,
    };

    /// <summary>The same hue light enough for words and thin lines on a dark panel.</summary>
    internal static Color Light(string id) => id switch
    {
        Factions.Compact => new("8ab4ff"), Factions.League => new("ff9a80"), Factions.Assembly => new("6fd3b0"),
        Factions.Raider => new("d9a6bd"), _ => new("c2d3db"),
    };

    internal static int Palette;
    internal static Color Tint(Stance s) => Tint(s,Palette);
    internal static Color Tint(Stance s,int palette) => (s,palette) switch
    {
        (Stance.Friend,1) => new("66caff"), (Stance.Enemy,1) => new("ffcc45"),
        (Stance.Friend,2) => new("59ffca"), (Stance.Enemy,2) => new("df9aff"),
        (Stance.Friend,_) => new("60e7ee"), (Stance.Enemy,_) => new("ff684e"), _ => new("f8f4e7"),
    };

    /// <summary>The mark alone, size pixels square.</summary>
    internal static void Mark(CanvasItem on, Vector2 middle, float size, string id, Color ink)
    {
        float k = size / 16;
        Vector2 P(float x, float y) => middle + new Vector2(x - 8, y - 8) * k;
        void Fill(params Vector2[] p) => on.DrawColoredPolygon(p, ink);
        switch (id)
        {
            case Factions.Compact: // a flat lintel over a bridge with an arch
                on.DrawRect(new Rect2(P(1, 2), new Vector2(14, 3) * k), ink);
                Vector2 At(float a) => P(8 + 3 * Mathf.Cos(a), 11.5f - 3 * Mathf.Sin(a));
                for (int side = -1; side <= 1; side += 2) // each half: the arch bends the other way
                {
                    var half = new Vector2[8];
                    half[0] = P(8 + 6 * side, 6.5f);
                    half[1] = P(8 + 6 * side, 14);
                    half[2] = P(8 + 3 * side, 14);
                    for (int i = 0; i < 4; i++) half[3 + i] = At(side > 0 ? i * Mathf.Pi / 6 : Mathf.Pi - i * Mathf.Pi / 6);
                    half[7] = P(8, 6.5f);
                    Fill(half);
                }
                break;
            case Factions.League: // two rising slashes
                foreach (float x in new[] { 0f, 6f }) Fill(P(1.2f + x, 14), P(4.8f + x, 14), P(8.8f + x, 2), P(5.2f + x, 2));
                break;
            case Factions.Assembly: // a ring and a dot
                on.DrawArc(middle, 6 * k, 0, Mathf.Tau, 40, ink, 2 * k, true);
                on.DrawCircle(middle, 2.1f * k, ink, true, -1, true);
                break;
            case Factions.Raider: // a cross, nobody's mark
                on.DrawLine(P(3.5f, 3.5f), P(12.5f, 12.5f), ink, 2.4f * k, true);
                on.DrawLine(P(12.5f, 3.5f), P(3.5f, 12.5f), ink, 2.4f * k, true);
                break;
            default: // hollow: nobody's
                on.DrawPolyline([P(8, 2.5f), P(13.5f, 8), P(8, 13.5f), P(2.5f, 8), P(8, 2.5f), P(13.5f, 8)], ink, 1.8f * k, true);
                break;
        }
    }

    /// <summary>The mark in its colour's square, as it is on a plate.</summary>
    internal static void Plate(CanvasItem on, Vector2 middle, float size, string id)
    {
        var box = new Rect2(middle - Vector2.One * size / 2, Vector2.One * size);
        on.DrawRect(box, Field(id));
        on.DrawRect(box, new Color(Ivory, .55f), false, Mathf.Max(1, size / 24));
        Mark(on, middle, size * .72f, id, Ivory);
    }
}

/// <summary>A plate as a control, for the panels.</summary>
internal partial class FactionPlate : Control
{
    private string _id = "";
    internal string Id { get => _id; set { if (_id == value) return; _id = value; QueueRedraw(); } }

    internal FactionPlate(string id, float size)
    {
        _id = id ?? "";
        CustomMinimumSize = Vector2.One * size;
        MouseFilter = MouseFilterEnum.Ignore;
    }

    public override void _Draw() => FactionMark.Plate(this, Size / 2, Mathf.Min(Size.X, Size.Y), _id);
}
