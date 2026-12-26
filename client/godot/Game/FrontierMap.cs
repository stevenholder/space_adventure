// The map of a planet with a supply war (docs/FRONTIER-WAR.md): the whole ground
// laid flat round a point one can move, the 42 places with their owners and stores,
// the roads between them, and what is on them. FrontierMap.Side.cs draws the column
// beside it. When one is dead the same map asks where to come back.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;
using Action = System.Action;

namespace SpaceAdventure.Game;

internal sealed partial class FrontierMap : Control
{
    /// <summary>
    /// The maps of this game, drawn and in play, have east on the right; the planet
    /// under one's feet has it on the left when one looks north, and so has the
    /// compass. -1 here turns this map to agree with the ground.
    /// </summary>
    private const int EastIs = 1;

    private static readonly Color Ink = new("08151f"), Paper = new("f8f4e7"), Dust = new("b0c7cd"),
        Gold = new("ffc16b"), Cyan = new("60e7ee"), Rule = new("294351"), Row = new("112532"), Hot = new("213d4c"),
        Low = new("ffc16b"), Gone = new("ff684e"), Full = new("a8dc84");
    private static readonly Rect2 Chart = new(32, 104, 1392, 900);
    private const double Nearest = .9, Farthest = 29; // metres for each unit

    private readonly WarState _war;
    private readonly WarFeed _feed;
    private readonly WorldPack _pack;
    private Task<Image[]> _paint;
    private readonly ShaderMaterial _relief = FrontierRelief.Material();
    private readonly Control _clip = new() { ClipContents = true, MouseFilter = MouseFilterEnum.Ignore };
    private readonly ColorRect _ground = new() { MouseFilter = MouseFilterEnum.Ignore, Visible = false };
    private readonly Layer _land, _live, _names;

    internal Action Exit, ToSystem;
    internal Action<WarPlace> Pin;
    internal string Pinned = "";
    /// <summary>Our vehicles and where each is, in words.</summary>
    internal List<(string name, string where)> Garage = new();

    private Vec3 _me = new(0, 1, 0), _facing;
    private List<MapMarker> _others = new();
    private double _metres = 9;
    private GlobeView _view;
    private bool _follow = true;
    private WarPlace _over, _card;
    private float _scale = 1;
    private Vector2 _origin, _cursor;
    private readonly List<(Rect2 area, Action press)> _hits = new();
    private Vector2? _grip;
    private float _dragged;
    private int _drawn = -1;
    private (Vec3, double, WarPlace, string, int) _drawnFor;

    /// <summary>A canvas of its own, so that what moves does not redraw what lies still.</summary>
    private sealed partial class Layer : Control
    {
        private readonly Action<Layer> _draw;
        internal Layer(Action<Layer> draw)
        {
            _draw = draw;
            MouseFilter = MouseFilterEnum.Ignore;
        }
        public override void _Draw() => _draw(this);
    }

    internal FrontierMap(WarState war, WarFeed feed, WorldPack pack)
    {
        (_war, _feed, _pack) = (war, feed, pack);
        _view = new GlobeView(_me, war.Datum);
        _relief.SetShaderParameter("beyond", Ink);
        _ground.Material = _relief;
        _land = new Layer(DrawLand);
        _live = new Layer(DrawLive);
        _names = new Layer(DrawNames);
        AddChild(_clip);
        foreach (Control c in new Control[] { _ground, _land, _live, _names })
        {
            _clip.AddChild(c);
            c.Size = Chart.Size;
        }
        _clip.Size = Chart.Size;
        if (DisplayServer.GetName() != "headless") _paint = FrontierRelief.Paint(pack);
    }

    /// <summary>Nothing of ours may be left running when the game ends (Boot._ExitTree).</summary>
    internal void Finish() => _paint?.Wait();

    // ---- what the game tells it ------------------------------------------------

    internal void Opened()
    {
        _follow = true;
        _card = null;
        _grip = null;
        _drawn = -1;
    }

    internal void Refresh(Vec3 me, Vec3 facing, IEnumerable<MapMarker> others)
    {
        (_me, _facing) = (me, facing);
        _others = others.ToList();
        if (_follow) _view = new GlobeView(_me, _war.Datum);
        if (_paint is { IsCompleted: true })
        {
            if (_paint.IsCompletedSuccessfully)
            {
                _relief.SetShaderParameter("sheets", FrontierRelief.Bind(_paint.Result));
                _ground.Visible = true;
            }
            else GD.PushWarning("map: no picture of the ground: " + _paint.Exception?.GetBaseException().Message);
            _paint = null;
        }
        _scale = Mathf.Min(Size.X / 1920, Size.Y / 1080);
        _origin = (Size - new Vector2(1920, 1080) * _scale) / 2;
        _cursor = (GetLocalMousePosition() - _origin) / _scale;
        _clip.Position = _origin + Chart.Position * _scale;
        _clip.Scale = Vector2.One * _scale;
        _over = _grip == null && Chart.HasPoint(_cursor) ? Under(_cursor - Chart.Position) : null;
        FrontierRelief.Turn(_relief, _view, _metres, Chart.Size, EastIs);
        QueueRedraw();
        _live.QueueRedraw();
        // The still layer: again when the map moved by a pixel, or something changed.
        var now = (_view.Middle, _metres, _over ?? _card, Pinned, _war.Small.Count(s => s.Found));
        if (_drawn == _war.Version && now.Equals(_drawnFor with { Item1 = now.Middle }) && (now.Middle - _drawnFor.Item1).Length * _war.Datum < _metres * .7) return;
        (_drawn, _drawnFor) = (_war.Version, now);
        _land.QueueRedraw();
        _names.QueueRedraw();
    }

    // ---- turning it ------------------------------------------------------------

    internal void ToMe() { _follow = true; _card = null; }
    internal void ToFarSide() { _follow = false; _view = _view.OtherSide; }
    internal void ToPlace(string id)
    {
        if (!_war.Places.TryGetValue(id, out WarPlace p)) return;
        (_follow, _view, _card) = (false, new GlobeView(p.Dir, _war.Datum), p);
    }
    internal void Zoom(double metres) => _metres = Math.Clamp(metres, Nearest, Farthest);

    public override void _GuiInput(InputEvent e)
    {
        if (e is InputEventMouseMotion move && _grip is { } from)
        {
            Vector2 to = (move.Position - _origin) / _scale, by = to - from;
            _dragged += by.Length();
            if (_dragged > 4)
            {
                _follow = false;
                _view = _view.Moved(-by.X * EastIs * _metres, by.Y * _metres);
            }
            _grip = to;
        }
        if (e is not InputEventMouseButton b) return;
        Vector2 at = (b.Position - _origin) / _scale;
        if (b.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown && b.Pressed && Chart.HasPoint(at))
        {
            Vector2 off = _follow ? Vector2.Zero : at - Chart.GetCenter();
            double was = _metres;
            Zoom(_metres * (b.ButtonIndex == MouseButton.WheelUp ? 1 / 1.22 : 1.22));
            if (!_follow) _view = _view.Moved(off.X * EastIs * (was - _metres), -off.Y * (was - _metres)); // what is under the hand stays there
        }
        else if (b.ButtonIndex == MouseButton.Left && b.Pressed)
        {
            foreach (var h in _hits)
                if (h.area.HasPoint(at)) { h.press(); AcceptEvent(); return; }
            if (Chart.HasPoint(at)) (_grip, _dragged) = (at, 0);
        }
        else if (b.ButtonIndex == MouseButton.Left && _grip != null)
        {
            _grip = null;
            if (_dragged > 4) return;
            _card = Under(at - Chart.Position);
            if (_card != null) Chosen(_card);
        }
        AcceptEvent();
    }

    // ---- where things are on the chart -----------------------------------------

    private Vector2 At(Vec3 on)
    {
        (double x, double y) = _view.To(on);
        return Chart.Size / 2 + new Vector2((float)(x / _metres) * EastIs, (float)(-y / _metres));
    }

    private bool Seen(Vector2 at, float more = 30) => new Rect2(Vector2.Zero, Chart.Size).Grow(more).HasPoint(at);

    /// <summary>Half the size of a place's sign.</summary>
    private float Half(string kind)
    {
        float k = _metres > 17 ? .74f : _metres > 12 ? .87f : 1;
        return k * kind switch { WarPlace.Capital => 25, WarPlace.Town => 19, WarPlace.Front => 19, _ => 15 };
    }

    private WarPlace Under(Vector2 at)
    {
        WarPlace best = null;
        float close = float.MaxValue;
        foreach (WarPlace p in _war.Places.Values)
        {
            if (!_view.Shows(p.Dir)) continue;
            float far = At(p.Dir).DistanceTo(at) - Half(p.Kind);
            if (far < 9 && far < close) (best, close) = (p, far);
        }
        return best;
    }

    // ---- what lies still -------------------------------------------------------

    private void DrawLand(Layer on)
    {
        var frame = new Rect2(Vector2.Zero, Chart.Size);
        Rings(on);
        foreach (WorldPack.Way w in _pack.Map.Ways)
            if (w.Kind == "lane" ? _metres < 4.5 : w.Kind is "spur" or "path" && _found.Contains(w.Id))
                Line(on, Enumerable.Range(0, w.Count).Select(w.Dir), new Color("e9dcb4a0"), Mathf.Max(1.2f, (float)(w.Width / _metres)), 0);
        foreach (WarRoad r in _war.Roads.OrderBy(r => r.Trucks))
        {
            bool held = r.Holder != "";
            Color ink = held ? FactionMark.Field(r.Holder) : new Color("8c9599");
            float wide = r.Kind == "road" ? 5 : r.Kind == "track" ? 3.4f : 2.4f;
            if (r.Trucks) Line(on, r.Line, held ? new Color("f4efdfcc") : new Color("10181ecc"), wide + 2.6f, 0);
            Line(on, r.Line, r.Trucks || held ? ink : new Color("d8dcd8b0"), wide, r.Trucks ? 0 : 7);
        }
        if (_metres < SmallShown)
            foreach (SmallPlace s in _war.Small)
            {
                if (!s.Found || !_view.Shows(s.Dir)) continue;
                Vector2 at = At(s.Dir);
                if (!Seen(at)) continue;
                on.DrawCircle(at, 5, Ink, true, -1, true);
                on.DrawCircle(at, 3.4f, Paper, true, -1, true);
            }
        WarPlace top = _over ?? _card;
        foreach (WarPlace p in _war.Places.Values)
        {
            if (!_view.Shows(p.Dir)) continue;
            Vector2 at = At(p.Dir);
            if (!Seen(at, 60)) continue;
            Sign(on, at, p);
            if (p != top && Pinned != p.Name) continue;
            on.DrawArc(at, Half(p.Kind) + 12, 0, Mathf.Tau, 48, p == top ? Gold : Cyan, 2.5f, true);
        }
        // The scale.
        Font body = GetThemeDefaultFont();
        double step = new[] { 50, 100, 250, 500, 1000, 2000, 5000 }.First(s => s / _metres > 90 || s == 5000);
        float bar = (float)(step / _metres);
        var foot = new Vector2(24, frame.End.Y - 26);
        on.DrawRect(new Rect2(foot + new Vector2(-10, -32), new Vector2(bar + 20, 46)), new Color(Ink, .72f));
        on.DrawLine(foot, foot + new Vector2(bar, 0), Paper, 3);
        on.DrawString(body, foot + new Vector2(0, -9), step >= 1000 ? $"{step / 1000:0} km" : $"{step:0} m", HorizontalAlignment.Left, -1, 16, Paper);
    }

    private const double SmallShown = 13; // m a pixel

    /// <summary>Over what drives past them.</summary>
    private void DrawNames(Layer on)
    {
        Font body = GetThemeDefaultFont(), title = Styles.Display ?? body;
        WarPlace top = _over ?? _card;
        var taken = new List<Rect2>();
        foreach (WarPlace p in _war.Places.Values)
            if (_view.Shows(p.Dir)) taken.Add(new Rect2(At(p.Dir) - Vector2.One * (Half(p.Kind) + 4), Vector2.One * 2 * (Half(p.Kind) + 4)));
        if (_view.Shows(_me)) taken.Add(new Rect2(At(_me) - Vector2.One * 17, Vector2.One * 34)); // we are not to be written over
        foreach (WarPlace p in _war.Places.Values.OrderBy(p => p == top ? 0 : p.Kind switch { WarPlace.Capital => 1, WarPlace.Town => 3, WarPlace.Front => 2, _ => 4 }))
        {
            if (!_view.Shows(p.Dir) || !Seen(At(p.Dir), 60)) continue;
            int size = p.Kind == WarPlace.Capital ? 25 : p.Kind is WarPlace.Town or WarPlace.Front ? 21 : 18;
            if (_metres > 17) size -= 3;
            Caption(on, taken, At(p.Dir), Half(p.Kind) + 5, p.Name.ToUpperInvariant(), title, size, p == top ? Gold : Paper, p == top);
        }
        if (_metres < SmallShown / 2)
            foreach (SmallPlace s in _war.Small)
                if (s.Found && _view.Shows(s.Dir) && Seen(At(s.Dir))) Caption(on, taken, At(s.Dir), 8, s.Name, body, 15, Dust, false);
    }

    private readonly HashSet<string> _found = new();
    /// <summary>The small places one was near: their paths are on the map too.</summary>
    internal void Found()
    {
        _found.Clear();
        foreach (SmallPlace s in _war.Small) if (s.Found) _found.Add(s.Id);
    }

    /// <summary>Circles round the middle, where every distance is true, and the way north at the edge of the first.</summary>
    private void Rings(Layer on)
    {
        double step = new[] { 100, 250, 500, 1000, 2500, 5000 }.First(s => s / _metres > 190 || s == 5000);
        Vector2 middle = Chart.Size / 2;
        for (int i = 1; i * step / _metres < 900 && i * step < _war.Datum * GlobeView.Edge; i++)
        {
            float r = (float)(i * step / _metres);
            on.DrawArc(middle, r, 0, Mathf.Tau, 96, new Color("d5f3fa30"), 1, true);
            string far = i * step >= 1000 ? $"{i * step / 1000:0.#} km" : $"{i * step:0} m";
            on.DrawString(GetThemeDefaultFont(), middle + new Vector2(r * .707f + 4, r * .707f + 14), far, HorizontalAlignment.Left, -1, 14, new Color("d5f3fa90"));
        }
        var pole = new Vec3(0, 0, 1);
        if (!_view.Shows(pole)) return;
        Vector2 at = At(pole);
        on.DrawArc(at, 6, 0, Mathf.Tau, 20, Paper, 1.5f, true);
        on.DrawString(GetThemeDefaultFont(), at + new Vector2(10, 5), "North pole", HorizontalAlignment.Left, -1, 14, Dust);
    }

    private void Line(Layer on, IEnumerable<Vec3> line, Color ink, float wide, float dash)
    {
        var run = new List<Vector2>();
        void End()
        {
            if (run.Count > 1)
            {
                if (dash == 0) on.DrawPolyline(run.ToArray(), ink, wide, true);
                else Dashes(on, run, ink, wide, dash);
            }
            run.Clear();
        }
        foreach (Vec3 d in line)
        {
            Vector2 at = At(d);
            if (!_view.Shows(d) || !Seen(at, 400) || run.Count > 0 && run[^1].DistanceTo(at) > 1500) { End(); continue; }
            if (run.Count > 0 && run[^1].DistanceTo(at) < 2.5f) continue;
            run.Add(at);
        }
        End();
    }

    private static void Dashes(Layer on, List<Vector2> run, Color ink, float wide, float dash)
    {
        var pairs = new List<Vector2>();
        float into = 0;
        for (int i = 1; i < run.Count; i++)
        {
            float length = run[i].DistanceTo(run[i - 1]), at = 0;
            while (at < length)
            {
                float left = dash - into % dash, to = Mathf.Min(length, at + left);
                if ((int)(into / dash) % 2 == 0) { pairs.Add(run[i - 1].Lerp(run[i], at / length)); pairs.Add(run[i - 1].Lerp(run[i], to / length)); }
                into += to - at + 1e-4f;
                at = to + 1e-4f;
            }
        }
        if (pairs.Count > 1) on.DrawMultiline(pairs.ToArray(), ink, wide, true);
    }

    /// <summary>A name beside its sign, on the first side with room; left out if there is none, unless it must be there.</summary>
    private static void Caption(Layer on, List<Rect2> taken, Vector2 at, float off, string text, Font font, int size, Color ink, bool must)
    {
        Vector2 box = font.GetStringSize(text, HorizontalAlignment.Left, -1, size);
        box.Y = size * .92f;
        Span<Vector2> spots = [new(off, -box.Y / 2), new(-off - box.X, -box.Y / 2), new(-box.X / 2, off), new(-box.X / 2, -off - box.Y)];
        Vector2 spot = spots[0];
        bool free = false;
        foreach (Vector2 s in spots)
        {
            var r = new Rect2(at + s, box).Grow(1);
            if (taken.Exists(t => t.Intersects(r))) continue;
            (spot, free) = (s, true);
            break;
        }
        if (!free && !must) return;
        taken.Add(new Rect2(at + spot, box));
        Vector2 line = at + spot + new Vector2(0, box.Y * .88f);
        on.DrawStringOutline(font, line, text, HorizontalAlignment.Left, -1, size, 7, new Color(Ink, .92f));
        on.DrawString(font, line, text, HorizontalAlignment.Left, -1, size, ink);
    }

    /// <summary>The outline says what kind it is, colour and mark whose, the band under it what is left in its stores.</summary>
    private void Sign(CanvasItem on, Vector2 at, WarPlace p)
    {
        float h = Half(p.Kind);
        Vector2[] shape = Shape(p.Kind, at, h);
        on.DrawColoredPolygon(Shape(p.Kind, at, h + 5), new Color(Ink, .9f));
        on.DrawColoredPolygon(shape, FactionMark.Field(p.Owner));
        on.DrawPolyline([.. shape, shape[0], shape[1]], p.Now.State == WarPlaceRow.Out ? Gone : FactionMark.Ivory, p.Kind == WarPlace.Capital ? 3 : 2, true);
        FactionMark.Mark(on, at, h * (p.Kind == WarPlace.Front ? .92f : 1.12f), p.Owner, FactionMark.Ivory);
        if (!p.Known) return;
        double holds = WarMarket.Holds(_war.Rules, p, Freight.Supply);
        if (holds > 0 && p.Owner != "")
        {
            float wide = h * 1.7f, part = (float)Math.Clamp(p.Now.Supply / holds, 0, 1);
            var band = new Rect2(at + new Vector2(-wide / 2, h + 1), new Vector2(wide, 6));
            on.DrawRect(band.Grow(1.5f), Ink);
            on.DrawRect(new Rect2(band.Position, new Vector2(wide * part, 6)), StateInk(p));
        }
        // A bar that moves, and a place that is cut off.
        if (p.Now.By != "" && (p.Now.By != p.Owner || p.Now.Bar < 100))
            on.DrawArc(at, h + 8, -Mathf.Pi / 2, -Mathf.Pi / 2 + Mathf.Tau * (float)p.Now.Bar / 100, 40, FactionMark.Light(p.Now.By), 4, true);
        if (p.Now.Cut) Cut(on, at + new Vector2(h, -h), 9);
    }

    internal static void Cut(CanvasItem on, Vector2 at, float r)
    {
        on.DrawCircle(at, r + 1.5f, Ink, true, -1, true);
        on.DrawCircle(at, r, Gone, true, -1, true);
        float a = r * .5f;
        on.DrawLine(at + new Vector2(-a, -a), at + new Vector2(a, a), Ink, r * .28f, true);
        on.DrawLine(at + new Vector2(a, -a), at + new Vector2(-a, a), Ink, r * .28f, true);
    }

    internal static Color StateInk(WarPlace p) => p.Now.State switch { WarPlaceRow.Out => Gone, WarPlaceRow.Short => Low, _ => Full };

    internal static Vector2[] Shape(string kind, Vector2 at, float h)
    {
        Vector2[] Ring(int n, float turn, float r)
        {
            var p = new Vector2[n];
            for (int i = 0; i < n; i++) p[i] = at + Vector2.Right.Rotated(Mathf.Tau * i / n + turn) * r;
            return p;
        }
        return kind switch
        {
            WarPlace.Capital => Ring(8, Mathf.Pi / 8, h * 1.05f),
            WarPlace.Town => Ring(4, Mathf.Pi / 4, h * 1.25f),
            WarPlace.Front => Ring(4, 0, h * 1.25f),
            WarPlace.Depot => Ring(6, Mathf.Pi / 6, h * 1.15f),
            WarPlace.Camp => [at + new Vector2(-h, h * .8f), at + new Vector2(-h, -h * .35f), at + new Vector2(0, -h * 1.15f), at + new Vector2(h, -h * .35f), at + new Vector2(h, h * .8f)],
            _ => Ring(24, 0, h),
        };
    }

    // ---- what moves ------------------------------------------------------------

    private void DrawLive(Layer on)
    {
        double now = Clock.Now;
        foreach (WarTruck t in _war.Trucks)
        {
            if (!_war.Spot(t, now, out Vec3 d, out Vec3 way) || !_view.Shows(d)) continue;
            Vector2 at = At(d);
            if (!Seen(at)) continue;
            Vector2 ahead = (At((d + way * .002).Normalized()) - at).Normalized();
            if (!ahead.IsFinite() || ahead == Vector2.Zero) ahead = Vector2.Up;
            if (t.Row.State == WarTruckRow.Fighting)
                on.DrawArc(at, 15 + 3 * Mathf.Sin((float)(now * 6)), 0, Mathf.Tau, 28, Gone, 2.5f, true);
            on.DrawSetTransform(at, ahead.Angle(), Vector2.One);
            on.DrawColoredPolygon([new(-11, -6.5f), new(6, -6.5f), new(12, 0), new(6, 6.5f), new(-11, 6.5f)], Ink);
            on.DrawColoredPolygon([new(-9, -4.5f), new(5, -4.5f), new(9.5f, 0), new(5, 4.5f), new(-9, 4.5f)], FactionMark.Light(t.Row.Faction));
            on.DrawRect(new Rect2(-7, -2.5f, 8, 5), t.Row.Good == Freight.Raw ? new Color("6b4a2f") : Paper);
            on.DrawSetTransform(Vector2.Zero);
        }
        Font font = GetThemeDefaultFont();
        foreach (MapMarker m in _others)
        {
            Vec3 d = Frame.ToSim(m.Pos).Normalized();
            if (!_view.Shows(d)) continue;
            Vector2 at = At(d);
            if (!Seen(at)) continue;
            bool own = m.Label != "" && m.Icon is "rover" or "ship";
            if (own)
            {
                on.DrawCircle(at, 11, Ink, true, -1, true);
                on.DrawArc(at, 11, 0, Mathf.Tau, 32, Cyan, 2, true);
                if (m.Icon == "ship") on.DrawColoredPolygon([at + new Vector2(0, -7), at + new Vector2(5, 5), at + new Vector2(0, 2), at + new Vector2(-5, 5)], Paper);
                else { on.DrawRect(new Rect2(at + new Vector2(-6, -2), 12, 6), Paper); on.DrawRect(new Rect2(at + new Vector2(-4, -5), 8, 4), Paper); }
                if (_metres < 8) on.DrawString(font, at + new Vector2(16, 5), m.Label, HorizontalAlignment.Left, -1, 15, Cyan);
                continue;
            }
            if (_metres > 5 || m.Dim) continue;
            if (m.Type == EntityType.Player) Body(on, at, StanceOf?.Invoke(m) ?? Stance.Neutral, 6);
            else if (m.Icon == "civil") { if (_metres < 3) on.DrawCircle(at, 2.4f, new Color(Paper, .75f), true, -1, true); }
            else if (m.Icon is "hostile" or "friendly" or "neutral") Body(on, at, m.Icon switch { "hostile" => Stance.Enemy, "friendly" => Stance.Friend, _ => Stance.Neutral }, 4.5f);
        }
        if (!_view.Shows(_me)) return;
        Vector2 here = At(_me);
        Vector2 dir = (At((_me.Normalized() + _facing * .01).Normalized()) - here).Normalized();
        if (!dir.IsFinite() || dir == Vector2.Zero) dir = Vector2.Up;
        var side = new Vector2(-dir.Y, dir.X);
        on.DrawCircle(here, 17, new Color(Ink, .55f), true, -1, true);
        on.DrawArc(here, 17, 0, Mathf.Tau, 40, new Color(Cyan, .8f), 1.5f, true);
        on.DrawColoredPolygon([here + dir * 14, here - dir * 9 + side * 9, here - dir * 4, here - dir * 9 - side * 9], Cyan);
    }

    /// <summary>What another player is to us.</summary>
    internal Func<MapMarker, Stance> StanceOf;

    /// <summary>A friend is a disc, an enemy a triangle, anybody else a small square: a shape and a colour.</summary>
    internal static void Body(CanvasItem on, Vector2 at, Stance s, float r)
    {
        Color ink = FactionMark.Tint(s);
        Vector2[] Tri(float k) => [at + new Vector2(0, -k * 1.2f), at + new Vector2(k * 1.05f, k * .8f), at + new Vector2(-k * 1.05f, k * .8f)];
        switch (s)
        {
            case Stance.Enemy: on.DrawColoredPolygon(Tri(r + 2.5f), Ink); on.DrawColoredPolygon(Tri(r), ink); break;
            case Stance.Friend: on.DrawCircle(at, r + 1.5f, Ink, true, -1, true); on.DrawCircle(at, r, ink, true, -1, true); break;
            default: on.DrawRect(new Rect2(at - Vector2.One * (r + .5f), Vector2.One * (2 * r + 1)), Ink); on.DrawRect(new Rect2(at - Vector2.One * (r - 1), Vector2.One * 2 * (r - 1)), ink); break;
        }
    }
}
