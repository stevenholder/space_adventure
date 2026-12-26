// The frame of the frontier's map and the column beside it: who holds how much, the
// place under the hand, the news, and, when one is dead, where to come back.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using Action = System.Action;

namespace SpaceAdventure.Game;

internal sealed partial class FrontierMap
{
    private const float Left = 1448, Wide = 440;

    /// <summary>Dead: seconds until one is back, below 0 for alive.</summary>
    internal double Back = -1;
    /// <summary>The place chosen, "" for the nearest safe one, null while one still looks.</summary>
    internal string RespawnAt;
    /// <summary>Why the last place asked for would not do, while dead.</summary>
    internal string Refused = "";
    internal Action<string> Respawn;
    internal string PlanetName = "Contested Frontier";

    private void Chosen(WarPlace p)
    {
        if (Back >= 0 && _war.Respawns(_me).Contains(p)) Respawn?.Invoke(p.Id);
    }

    private Font Title => Styles.Display ?? GetThemeDefaultFont();
    private float Wid(string s, int size, bool title = false) => (title ? Title : GetThemeDefaultFont()).GetStringSize(s, HorizontalAlignment.Left, -1, size).X;
    private void Type(float x, float y, string s, int size, Color ink, bool title = false, float max = -1)
    {
        while (max > 0 && size > 13 && Wid(s, size, title) > max) size--;
        DrawString(title ? Title : GetThemeDefaultFont(), new Vector2(x, y), s, HorizontalAlignment.Left, max, size, ink);
    }
    private void TypeRight(float x, float y, string s, int size, Color ink, bool title = false) => Type(x - Wid(s, size, title), y, s, size, ink, title);

    private void Press(Rect2 box, string text, Action press, bool on = false, int size = 20)
    {
        bool hot = box.HasPoint(_cursor);
        DrawRect(box, on ? Gold : hot ? Rule : new Color("172d3a"));
        if (hot) DrawRect(box, Cyan, false, 1.5f);
        Type(box.Position.X + (box.Size.X - Wid(text, size, true)) / 2, box.GetCenter().Y + size * .36f, text, size, on ? Ink : Paper, true);
        _hits.Add((box, press));
    }

    public override void _Draw()
    {
        _hits.Clear();
        DrawRect(new Rect2(Vector2.Zero, Size), new Color("030b14e6"));
        DrawSetTransform(_origin, 0, Vector2.One * _scale);
        DrawRect(new Rect2(12, 12, 1896, 1056), Ink);
        DrawRect(new Rect2(12, 12, 1896, 1056), Rule, false, 2);
        DrawRect(new Rect2(32, 30, 5, 58), Back >= 0 ? Gone : Gold);
        Type(52, 45, Back >= 0 ? "Y O U   D I E D" : "S U R F A C E   A T L A S", 15, Back >= 0 ? Gone : Gold);
        Type(51, 88, Back >= 0 ? "WHERE WILL YOU COME BACK?" : PlanetName.ToUpperInvariant(), 42, Paper, true);
        if (_paint != null) Type(Chart.GetCenter().X - 90, Chart.GetCenter().Y, "Drawing the ground...", 18, Dust);

        if (Back < 0)
        {
            float x = Chart.End.X;
            Press(new Rect2(x - 110, 46, 110, 42), "PLANET", () => { }, true);
            if (ToSystem != null) Press(new Rect2(x - 226, 46, 110, 42), "SYSTEM", ToSystem);
            Press(new Rect2(Left + Wide - 92, 34, 92, 42), $"[{Binds.Name(Binds.Of("map"))}]  ×", Exit);
        }
        Press(new Rect2(Chart.End.X - 390, 46, 150, 42), _follow ? "ON YOU" : "BACK TO YOU", ToMe, _follow, 18);
        Press(new Rect2(Chart.End.X - 536, 46, 140, 42), "FAR SIDE", ToFarSide, false, 18);
        Foot();
        float y = 104;
        if (Back >= 0) { Returning(y); Pointer(); return; }
        Type(Left, 66, "SUPPLY WAR", 32, Paper, true);
        y = Score(y);
        y = Card(y + 14);
        News(y + 14);
        DrawRect(new Rect2(Chart.Position - Vector2.One, Chart.Size + Vector2.One * 2), Rule, false, 1);
        Pointer();
    }

    private void Pointer()
    {
        MouseDefaultCursorShape = _hits.Exists(h => h.area.HasPoint(_cursor)) || _over != null ? CursorShape.PointingHand
            : _grip != null ? CursorShape.Drag : CursorShape.Arrow;
    }

    /// <summary>What the signs mean, and what the hand does.</summary>
    private void Foot()
    {
        float x = 40, y = 1036;
        foreach (string kind in new[] { WarPlace.Capital, WarPlace.Town, WarPlace.Depot, WarPlace.Camp, WarPlace.Outpost, WarPlace.Front })
        {
            Vector2[] s = Shape(kind, new Vector2(x + 9, y - 6), 9);
            DrawPolyline([.. s, s[0]], Paper, 2, true);
            string name = WarPlace.KindName(kind);
            Type(x + 26, y, name, 15, Dust);
            x += 44 + Wid(name, 15);
        }
        x += 10;
        foreach (var (ink, name) in new[] { (Full, "supplied"), (Low, "short"), (Gone, "out") })
        {
            DrawRect(new Rect2(x, y - 9, 20, 6), ink);
            Type(x + 26, y, name, 15, Dust);
            x += 42 + Wid(name, 15);
        }
        Cut(this, new Vector2(x + 8, y - 6), 8);
        Type(x + 24, y, "cut off", 15, Dust);
        TypeRight(Chart.End.X, y, "Drag to turn   ·   Scroll to zoom", 15, Paper);
    }

    // ---- who holds how much ----------------------------------------------------

    private float Score(float y)
    {
        const float gap = 8, w = (Wide - 2 * gap) / 3;
        for (int i = 0; i < 3; i++)
        {
            string f = Factions.All[i];
            var box = new Rect2(Left + i * (w + gap), y, w, 72);
            DrawRect(box, f == _war.Mine ? new Color("164351") : Row);
            DrawRect(new Rect2(box.Position, w, 4), FactionMark.Field(f));
            FactionMark.Plate(this, box.Position + new Vector2(29, 40), 38, f);
            Type(box.Position.X + 58, y + 42, _war.Places.Values.Count(p => p.Owner == f).ToString(), 30, Paper, true);
            Type(box.Position.X + 58, y + 62, Factions.Short(f), 15, FactionMark.Light(f));
            if (f == _war.Mine) TypeRight(box.End.X - 7, y + 24, "YOURS", 13, Cyan);
        }
        string me = _war.Mine == "" ? "You are a guest: trade with all, hold nothing"
            : $"{Factions.Rank(_war.Me.Rank)} of the {Factions.Name(_war.Mine)}   ·   standing {_war.Me.With(_war.Mine)}";
        Type(Left, y + 96, me, 16, Dust, false, Wide);
        return y + 104;
    }

    // ---- one place -------------------------------------------------------------

    private float Card(float y)
    {
        WarPlace p = _over ?? _card ?? _war.Places.Values.OrderBy(q => _war.Metres(_me, q)).First();
        bool near = _over == null && _card == null;
        const float high = 452;
        DrawRect(new Rect2(Left, y, Wide, high), Row);
        DrawRect(new Rect2(Left, y, 5, high), FactionMark.Field(p.Owner));
        float x = Left + 22, end = Left + Wide - 18;
        Type(x, y + 26, near ? "NEAREST TO YOU" : WarPlace.KindName(p.Kind).ToUpperInvariant(), 14, Gold);
        double far = _war.Metres(_me, p);
        TypeRight(end, y + 26, far < p.Reach ? "you are here" : far >= 1000 ? $"{far / 1000:0.0} km away" : $"{far:0} m away", 15, Cyan);
        FactionMark.Plate(this, new Vector2(x + 24, y + 64), 48, p.Owner);
        Type(x + 62, y + 62, p.Name, 32, Paper, true, end - x - 62);
        Type(x + 62, y + 86, (near ? WarPlace.KindName(p.Kind) + "   ·   " : "") + (p.Owner == "" ? "Held by nobody" : Factions.Name(p.Owner)), 16, FactionMark.Light(p.Owner), false, end - x - 62);
        y += 104;
        if (!_war.On || !p.Known)
        {
            Type(x, y + 26, "No word from there yet.", 17, Dust);
            return y + high - 104;
        }
        // How it is, in words.
        string state = p.Owner == "" ? "Raiders keep it" : p.Now.State switch { WarPlaceRow.Out => "Out of supply", WarPlaceRow.Short => "Short of supply", _ => "Supplied" };
        DrawRect(new Rect2(x, y + 9, 12, 12), p.Owner == "" ? Dust : StateInk(p));
        Type(x + 22, y + 21, state, 18, Paper);
        if (p.Now.Cut && p.Owner != "")
        {
            float at = x + 40 + Wid(state, 18);
            Cut(this, new Vector2(at + 8, y + 15), 8);
            Type(at + 24, y + 21, "Cut off", 18, Gone);
        }
        double hours = WarMarket.Lasts(_war.Rules, p);
        if (p.Owner != "" && p.Now.State != WarPlaceRow.Out && !double.IsInfinity(hours)) TypeRight(end, y + 21, hours < 1 ? "lasts under 1 h" : $"lasts {hours:0} h", 15, Dust);
        y += 34;
        y = Store(p, Freight.Supply, "Supply", x, end, y);
        y = Store(p, Freight.Raw, "Raw freight", x, end, y);
        if (p.Now.By != "" && (p.Now.By != p.Owner || p.Now.Bar < 100))
        {
            WarBar bar = _war.BarOf(p);
            Type(x, y + 22, WarHud.Words(bar), 16, FactionMark.Light(p.Now.By), false, end - x);
            DrawRect(new Rect2(x, y + 30, end - x, 8), Rule);
            DrawRect(new Rect2(x, y + 30, (end - x) * (float)p.Now.Bar / 100, 8), FactionMark.Light(p.Now.By));
        }
        else foreach (string line in Needs(p))
        {
            Type(x, y + 22, line, 16, Paper, false, end - x);
            y += 23;
        }
        float bottom = 104 + 104 + 14 + high;
        bool pinned = Pinned == p.Name;
        Press(new Rect2(x, bottom - 52, 196, 38), pinned ? "CLEAR THE PIN" : "PIN ON COMPASS", () => Pin?.Invoke(p), pinned, 18);
        Press(new Rect2(x + 206, bottom - 52, 194, 38), "SHOW ON MAP", () => ToPlace(p.Id), false, 18);
        return bottom;
    }

    /// <summary>One good in a place's stores: how much, how much there could be, what it costs and brings.</summary>
    private float Store(WarPlace p, string good, string name, float x, float end, float y)
    {
        double holds = WarMarket.Holds(_war.Rules, p, good), stock = p.Stock(good);
        if (holds <= 0) return y;
        Type(x, y + 20, name, 16, Dust);
        TypeRight(end, y + 20, $"{Math.Floor(stock):0} / {holds:0} cases", 16, Paper);
        var bar = new Rect2(x, y + 28, end - x, 10);
        DrawRect(bar, Rule);
        DrawRect(new Rect2(bar.Position, bar.Size.X * (float)Math.Clamp(stock / holds, 0, 1), 10), good == Freight.Supply ? StateInk(p) : new Color("b98a5e"));
        if (good == Freight.Supply) // under this mark it is short
            DrawRect(new Rect2(x + bar.Size.X * (float)_war.Rules.Supplied - 1, y + 25, 2, 16), Paper);
        (int can, int buy) = WarMarket.Quote(_war.Rules, p, good, 1);
        (int takes, int sell) = WarMarket.Quote(_war.Rules, p, good, -1);
        string price = p.Owner == "" ? "No trade" : !WarMarket.Serves(p, _war.Mine) ? "Does not trade with you"
            : $"Buy {(can == 0 ? "–" : buy + " CR")}      Sell {(takes == 0 ? "–" : -sell + " CR")}";
        Type(x, y + 58, price, 16, p.Owner != "" && WarMarket.Serves(p, _war.Mine) ? Gold : Dust);
        return y + 70;
    }

    /// <summary>What would help it, or us, there.</summary>
    private IEnumerable<string> Needs(WarPlace p)
    {
        if (p.Owner == "")
        {
            yield return Factions.Is(_war.Mine) ? _war.CanTake(p, _war.Mine) ? "Your faction can take it" : "Too far from your faction's supply to take" : "Any faction beside it can take it";
            yield break;
        }
        double holds = WarMarket.Holds(_war.Rules, p, Freight.Supply), stock = p.Now.Supply;
        if (stock < holds * .5) yield return $"Needs {Math.Ceiling(holds * .5 - stock):0} cases of supply";
        else yield return "Needs nothing now";
        if (p.Now.Cut) yield return "No road of its faction reaches it";
        else if (_war.Mine != "" && _war.Mine != p.Owner && _war.CanTake(p, _war.Mine)) yield return "Your faction can take it";
    }

    // ---- news ------------------------------------------------------------------

    private void News(float y)
    {
        float high = 1052 - y;
        DrawRect(new Rect2(Left, y, Wide, high), Row);
        Type(Left + 22, y + 30, "NEWS", 22, Paper, true);
        y += 40;
        if (_feed.Log.Count == 0) Type(Left + 22, y + 24, "Nothing has happened since you came.", 16, Dust);
        foreach (WarLine l in _feed.Log.Take((int)((high - 48) / 44)))
        {
            var row = new Rect2(Left + 8, y + 2, Wide - 16, 42);
            if (row.HasPoint(_cursor)) DrawRect(row, Hot);
            string id = l.PlaceId;
            _hits.Add((row, () => ToPlace(id)));
            FactionMark.Plate(this, new Vector2(Left + 34, y + 23), 24, l.Faction);
            double ago = Clock.Now - l.At;
            string when = ago < 60 ? "now" : ago < 3600 ? $"{ago / 60:0} min" : $"{ago / 3600:0} h";
            float left = Wide - 84 - Wid(when, 14);
            Type(Left + 56, y + 28, l.Text, 16, Paper, false, left);
            TypeRight(Left + Wide - 18, y + 28, when, 14, Dust);
            y += 44;
        }
    }

    // ---- dead ------------------------------------------------------------------

    private void Returning(float y)
    {
        Type(Left, 66, Back <= .05 ? "COMING BACK..." : RespawnAt == null ? $"{Math.Ceiling(Back):0} S TO CHOOSE" : $"BACK IN {Math.Ceiling(Back):0}", 32, Gold, true);
        List<WarPlace> all = _war.Respawns(_me);
        Type(Left, y + 18, all.Count > 0 ? "Your faction's supplied places, the nearest first" : "No place of yours that has supply is connected.", 16, Dust, false, Wide);
        y += 34;
        int n = 0;
        foreach (WarPlace p in all.Take(ReturnRows))
        {
            double far = _war.Metres(_me, p);
            Rect2 row = Choice(ref y, ++n, p.Name, p.Id, FactionMark.Field(p.Owner), $"{WarPlace.KindName(p.Kind)}   ·   {Math.Floor(p.Now.Supply):0} supply left", p == _over);
            TypeRight(Left + Wide - 18, row.Position.Y + 36, far >= 1000 ? $"{far / 1000:0.0} km" : $"{far:0} m", 17, Cyan);
            DrawRect(new Rect2(Left + 66, row.Position.Y + 55, 10, 10), StateInk(p));
        }
        Choice(ref y, 0, "Nearest safe place", "", Dust, "As without a faction: costs no supply", false);
        Type(Left, y + 20, all.Count > 0 ? "Press its number, or click it here or on the map" : "Press 0 to go on at once", 16, Dust);
        if (Refused != "") Type(Left, y + 46, Refused, 18, Gold, false, Wide);
    }

    internal const int ReturnRows = 8;

    private Rect2 Choice(ref float y, int key, string name, string id, Color edge, string note, bool under)
    {
        var row = new Rect2(Left, y, Wide, 78);
        bool on = id == RespawnAt;
        DrawRect(row, on ? new Color("164351") : row.HasPoint(_cursor) || under ? Hot : Row);
        DrawRect(new Rect2(row.Position, 5, row.Size.Y), on ? Cyan : edge);
        var cap = new Rect2(Left + 18, y + 23, 32, 32);
        DrawRect(cap, on ? Cyan : Rule);
        Type(cap.GetCenter().X - Wid(key.ToString(), 19) / 2, y + 46, key.ToString(), 19, on ? Ink : Paper);
        Type(Left + 66, y + 38, name, 26, Paper, true);
        Type(Left + (id == "" ? 66 : 84), y + 66, note, 16, Dust);
        if (on) TypeRight(Left + Wide - 18, y + 66, "CHOSEN", 15, Cyan);
        _hits.Add((row, () => Respawn?.Invoke(id)));
        y += 86;
        return row;
    }
}
