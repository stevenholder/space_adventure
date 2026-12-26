// The supply war in the field (docs/FRONTIER-WAR.md): the bar while one stands at a
// capture point, one line of news at a time, the name of a place on coming into it,
// and on the compass the places near and who is in sight.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;

namespace SpaceAdventure.Game.UI;

internal static class WarHud
{
    /// <summary>What the bar says about itself.</summary>
    internal static string Words(in WarBar b)
    {
        string who = b.Actor == "" ? "Unaligned" : Factions.Short(b.Actor);
        return b.Phase switch
        {
            BarPhase.Held => "Held by the " + Factions.Short(b.Place.Owner),
            BarPhase.Nobodys => "Held by nobody",
            BarPhase.Clearing => who + (b.Actor == "" ? " crews bring it down" : " brings it down"),
            BarPhase.Taking => who + " is taking it",
            BarPhase.Contested => "Contested",
            _ => b.Place.Owner == "" ? "Falling back to nobody" : Factions.Short(b.Place.Owner) + " recovers it",
        };
    }

    internal static string State(WarPlace p) => p.Owner == "" ? "Held by nobody" : Factions.Name(p.Owner)
        + (!p.Known ? "" : p.Now.State switch { "out" => "   ·   Out of supply", "short" => "   ·   Short of supply", _ => "" }) + (p.Now.Cut ? "   ·   Cut off" : "");
}

public partial class FrontierHud
{
    /// <summary>What Boot.War.cs gives it each frame; null on a planet without a war.</summary>
    internal sealed class WarView
    {
        internal WarBar? Bar;
        internal WarLine Line;
        internal double LineFor;
        internal WarPlace Entered;
        /// <summary>The planet one has just come to; its name goes before that of the place one stands in.</summary>
        internal string Planet;
        internal double EnteredFor;
        /// <summary>Radians from where one looks, to the right above 0.</summary>
        internal readonly List<(double Turn, string Owner, double Metres)> Places = new();
        internal readonly List<(double Turn, Stance Side)> Bodies = new();
    }

    internal WarView War;
    /// <summary>Beside each health bar the shape of what that body is to us.</summary>
    internal readonly List<(Vector2 At, Stance Side)> Sides = new();
    internal const double EnteredShows = 4.5;
    private const float Tape = 2.5f; // pixels for a degree, as SurfaceCompass

    private static float Fade(double at, double shows) => Mathf.Clamp(Mathf.Min((float)at / .25f, (float)(shows - at) / .6f), 0, 1);

    private void DrawWar(float cx)
    {
        foreach (var (at, side) in Sides) FrontierMap.Body(this, at, side, 5);
        if (War == null) return;
        foreach (var (turn, side) in War.Bodies)
        {
            float off = Mathf.RadToDeg((float)turn) * Tape;
            if (Mathf.Abs(off) < 212) FrontierMap.Body(this, new Vector2(cx + off, 33), side, 3.4f);
        }
        foreach (var (turn, owner, metres) in War.Places)
        {
            float off = Mathf.RadToDeg((float)turn) * Tape;
            if (Mathf.Abs(off) < 214) FactionMark.Plate(this, new Vector2(cx + off, 66), metres < 600 ? 18 : 14, owner);
        }
        float y = sites is { Count: > 0 } ? 121 : 86;
        if (War.Bar is { } bar) y = Capture(cx, y, bar) + 8;
        if (LayoutOptions?.Combat.News!=false && War.Line is { } line) News(cx, y, line, Fade(War.LineFor, WarFeed.Shows));
        if (War.Bar != null) return;
        float fade = Fade(War.EnteredFor, EnteredShows);
        if (War.Planet != null) Welcome(cx, War.Planet, null, "", White, fade);
        else if (War.Entered is { } p)
            Welcome(cx, p.Name, p.Owner, WarPlace.KindName(p.Kind) + "   ·   " + WarHud.State(p), p.Now.State is "out" or "short" || p.Now.Cut ? Gold : FactionMark.Light(p.Owner), fade);
    }

    private float Capture(float cx, float y, in WarBar bar)
    {
        const float w = 480, h = 92;
        float x = cx - w / 2;
        Plate(x, y, w, h);
        FactionMark.Plate(this, new Vector2(x + 38, y + 38), 44, bar.Place.Owner);
        Text(x + 74, y + 30, bar.Place.Name, 21, White, 220);
        string words = WarHud.Words(bar);
        bool fight = bar.Phase == BarPhase.Contested;
        Text(x + 74, y + 52, words, 16, fight ? Gold : bar.Phase is BarPhase.Held or BarPhase.Nobodys ? Muted : FactionMark.Light(bar.Phase == BarPhase.Back ? bar.Place.Owner : bar.Actor), 250);
        // Who stands there.
        float right = x + w - 18;
        foreach (var (f, n) in (bar.Place.Now.Here ?? new()).Where(p => p.Value > 0).OrderBy(p => p.Key))
        {
            string many = n.ToString();
            Text(right - Width(many, 18), y + 32, many, 18, White);
            FactionMark.Plate(this, new Vector2(right - Width(many, 18) - 17, y + 25), 20, f);
            right -= Width(many, 18) + 40;
        }
        string percent = $"{bar.Percent:0} %";
        if (bar.Of != "") Text(x + w - 18 - Width(percent, 16), y + 55, percent, 16, White);
        var trough = new Rect2(x + 18, y + 66, w - 36, 12);
        DrawRect(trough, Rail);
        float fill = trough.Size.X * Mathf.Clamp((float)bar.Percent / 100, 0, 1);
        if (bar.Of != "") DrawRect(new Rect2(trough.Position, fill, 12), FactionMark.Light(bar.Of));
        if (fight) // nothing moves: it is barred
            for (float at = 0; at < trough.Size.X - 8; at += 16)
                DrawColoredPolygon([trough.Position + new Vector2(at, 12), trough.Position + new Vector2(at + 5, 12), trough.Position + new Vector2(at + 11, 0), trough.Position + new Vector2(at + 6, 0)], Ink);
        DrawRect(trough, new Color(White, .35f), false, 1);
        if (bar.Why == "") return y + h;
        Plate(cx - (Width(bar.Why, 16) + 36) / 2, y + h + 6, Width(bar.Why, 16) + 36, 32);
        Middle(cx, y + h + 28, bar.Why, 16, Gold);
        return y + h + 38;
    }

    private void News(float cx, float y, WarLine line, float fade)
    {
        if (fade <= 0) return;
        float w = Width(line.Text, 19) + 82;
        float x = cx - w / 2;
        DrawColoredPolygon([new(x, y), new(x + w - 10, y), new(x + w, y + 10), new(x + w, y + 42), new(x + 10, y + 42), new(x, y + 32)], new Color(Glass, Glass.A * fade));
        Color edge = line.Side switch { Stance.Enemy => new("ff8063"), Stance.Friend => Cyan, _ => Muted };
        if (FactionMark.Palette!=0) edge=FactionMark.Tint(line.Side);
        DrawRect(new Rect2(x, y, 4, 32), new Color(edge, fade));
        if (fade > .5f) FactionMark.Plate(this, new Vector2(x + 30, y + 21), 26, line.Faction);
        var enemyText=FactionMark.Palette==0 ? new Color("ffc7b8") : edge.Lightened(.48f);
        Text(x + 56, y + 28, line.Text, 19, new Color(line.Side == Stance.Enemy ? enemyText : White, fade));
    }

    /// <summary>A name across the screen; owner null for one nobody holds.</summary>
    private void Welcome(float cx, string name, string owner, string under, Color tint, float fade)
    {
        if (fade <= 0) return;
        plateFont ??= new FontVariation { BaseFont = font, VariationEmbolden = .55f };
        Font title = Styles.Display ?? font;
        const int size = 58;
        float mark = owner == null ? 0 : 74, y = 268;
        float x = cx - (title.GetStringSize(name, HorizontalAlignment.Left, -1, size).X + mark) / 2;
        if (owner != null && fade > .5f) FactionMark.Plate(this, new Vector2(x + 28, y - 21), 52, owner);
        DrawStringOutline(title, new Vector2(x + mark, y), name, HorizontalAlignment.Left, -1, size, 10, new Color(Ink, .85f * fade));
        DrawString(title, new Vector2(x + mark, y), name, HorizontalAlignment.Left, -1, size, new Color(White, fade));
        if (under != "") Lettered(new Vector2(cx - Wide(under, 20) / 2, y + 34), under, 20, new Color(tint, fade));
    }
}
