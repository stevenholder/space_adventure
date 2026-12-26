// The third sheet of Haven's map: the sun and its planets. Where they stand is
// true, seen along one fixed line of sight that keeps them apart; how big they
// are drawn is not.

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

internal partial class HavenAtlas
{
    private const string Port_ = "Port view", Region_ = "Region view", System_ = "System view";
    private List<PlaceDef> places;
    /// <summary>The body whose row was pressed; space shows its tag brighter.</summary>
    internal string ChosenBody { get; private set; }

    internal bool HasSystem => places != null && places.Count(p => !p.Space) > 1;

    /// <summary>When the map opens: in space the system is what surrounds you.</summary>
    internal void Opened(List<PlaceDef> system, bool space)
    {
        places = system;
        if (space && HasSystem) level = 2;
        else if (level == 2) level = 1;
    }

    internal void PressBody(string id) { level = 2; ChosenBody = id; }

    private static readonly Vector3 Across = new(.0242f, .4574f, -.8889f), Upward = new(.4199f, -.8116f, -.4062f);
    internal static Vector2 Flat(Vector3 v) => new(v.Dot(Across), -v.Dot(Upward));

    private void DrawSystem()
    {
        DrawRect(Chart, new Color("040a12"));
        for (uint i = 0; i < 260; i++)
        {
            var p = Chart.Position + new Vector2(Hash(i) * Chart.Size.X, Hash(i + 977) * Chart.Size.Y);
            DrawCircle(p, .6f + Hash(i + 31) * .8f, new Color(.75f, .85f, 1f, .12f + .4f * Hash(i + 63)));
        }
        var planets = places.Where(p => !p.Space).ToList();
        var at = planets.ToDictionary(p => p, p => Flat(Frame.ToGodot(SolarSystem.At(p.Origin))));
        Vector2 low = at.Values.Aggregate((a, b) => a.Min(b)), high = at.Values.Aggregate((a, b) => a.Max(b));
        float k = Mathf.Min((Chart.Size.X - 230) / (high.X - low.X), (Chart.Size.Y - 210) / (high.Y - low.Y));
        Vector2 middle = (low + high) / 2;
        Vector2 Put(Vector2 v) => Chart.GetCenter() + new Vector2(0, -8) + (v - middle) * k;

        PlaceDef sun = planets.Find(p => p.Closed == PlaceDef.Hot);
        PlaceDef home = planets.Find(p => p.Id == "haven");
        if (sun != null)
            foreach (PlaceDef p in planets)
                if (p != sun) Ring(Put(at[sun]), at[p].DistanceTo(at[sun]) * k, new Color(SkyBody.Of(p.Id).Ink, .2f));

        StationDef dock = home?.Stations.FirstOrDefault();
        var rows = new List<(string id, string name, string owner, string state, Color ink, Vector3 pos, double radius)>();
        foreach (PlaceDef p in planets.OrderBy(p => sun == null ? 0 : (SolarSystem.At(p.Origin) - SolarSystem.At(sun.Origin)).Length))
        {
            SkyBody look = SkyBody.Of(p.Id);
            rows.Add((p.Id, p.Name, look.Owner, p.Closed switch { null => "OPEN", PlaceDef.Hot => "NO LANDING", _ => "NOT OPEN YET" },
                look.Ink, Frame.ToGodot(SolarSystem.At(p.Origin)), p.Radius));
            if (p == home && dock != null)
                rows.Add((dock.Id, dock.Name, "In orbit over Haven Port", "OPEN", new Color("fff0cf"), Frame.ToGodot(home.InSystem(SolarSystem.At(dock.Pos), Frame.Time)), 0));
        }

        for (int i = 0; i < rows.Count; i++)
        {
            var r = rows[i];
            PlaceDef planet = planets.Find(p => p.Id == r.id);
            float size = planet == null ? 5 : planet == sun ? 34 : planet.Radius > 2000 ? 23 : 17;
            // The station is a hair from Haven at this scale: beside it, then.
            Vector2 spot = planet != null ? Put(at[planet]) : Put(at[home]) + new Vector2(33, 0);
            var row = new Rect2(927, 113 + i * 77, 347, 70);
            bool chosen = ChosenBody == r.id;
            bool hot = row.HasPoint(cursor) || spot.DistanceTo(cursor) < size + 6;
            string id = r.id;
            void Choose() => ChosenBody = ChosenBody == id ? null : id;
            hits.Add((row, Choose));
            hits.Add((new Rect2(spot - Vector2.One * (size + 6), Vector2.One * 2 * (size + 6)), Choose));

            DrawRect(row, chosen ? new("164351") : hot ? new("213d4c") : new Color("112532"));
            DrawRect(new Rect2(row.Position, new(4, row.Size.Y)), chosen ? Cyan : r.ink);
            Type(945, row.Position.Y + 30, r.name, 23, Paper, true);
            Type(945, row.Position.Y + 55, r.owner, 15, Dust);
            bool there = planet != null && system.DistanceTo(r.pos) < r.radius + 300;
            Right(1262, row.Position.Y + 29, there ? "YOU ARE HERE" : SkyBody.Distance(system.DistanceTo(r.pos)), 15, there ? Cyan : r.ink);
            Right(1262, row.Position.Y + 55, r.state, 13, r.state == "OPEN" ? new("a8dc84") : Dust);

            if (planet == null)
            {
                DrawLine(Put(at[home]) + new Vector2(18, 0), spot, r.ink, 1, true);
                DrawRect(new Rect2(spot - Vector2.One * size, Vector2.One * size * 2), r.ink);
                Type(spot.X + 13, spot.Y + 6, r.name.ToUpperInvariant(), 15, r.ink, true);
            }
            else
            {
                Globe(spot, size, SkyBody.Of(r.id), planet == sun ? null : Put(at[sun ?? planet]) - spot);
                Mark(r.id, spot, size);
                Font font = Styles_(true);
                float wide = font.GetStringSize(r.name.ToUpperInvariant(), fontSize: 20).X;
                Type(spot.X - wide / 2, spot.Y + size + 25, r.name.ToUpperInvariant(), 20, r.ink, true);
            }
            if (chosen || hot) DrawArc(spot, size + 7, 0, Mathf.Tau, 48, chosen ? Cyan : r.ink, 2, true);
        }

        // You: on a planet or at its station you are at it, at this scale.
        Vector2 me = Put(Flat(system));
        if (planets.Find(p => p.Closed == null && me.DistanceTo(Put(at[p])) < 24) is { } near)
        {
            Vector2 p = Put(at[near]);
            DrawArc(p, 22, 0, Mathf.Tau, 48, Cyan, 2, true);
            DrawColoredPolygon([p + new Vector2(0, -25), p + new Vector2(-7, -38), p + new Vector2(7, -38)], Cyan);
            Type(p.X - 14, p.Y - 45, "YOU", 17, Cyan, true);
        }
        else if (Chart.Grow(-8).HasPoint(me))
        {
            DrawCircle(me, 8, Ink);
            DrawCircle(me, 5, Cyan);
            Type(me.X + 13, me.Y + 6, "YOU", 17, Cyan, true);
        }
        DrawGarage();
        Type(55, 142, "SIZES ARE NOT TO SCALE", 14, Dust, true);
        Type(39, 769, "Scroll to switch scale     /     Click a world to mark it for flight", 16, Dust);

        var box = new Rect2(927, 664, 347, 73);
        DrawRect(box, ChosenBody == null ? Rule : new Color("143e4b"));
        string about = SkyBody.Of(ChosenBody).Text;
        if (rows.Find(r => r.id == ChosenBody) is { id: not null } pick)
        {
            Type(946, 695, "MARKED    /    " + pick.name, 21, Cyan, true);
            Type(946, 721, about == "" ? "Dock, step out and look around." : about, 15, Paper);
        }
        else
        {
            Type(946, 695, "THE SYSTEM", 21, Gold, true);
            Type(946, 720, "One sun, five worlds, all of them open.", 15, Paper);
        }
    }

    private static float Hash(uint i) { i = (i ^ 61) * 2654435769; i ^= i >> 15; i *= 668265261; return (i >> 8) / 16777216f; }

    private Font Styles_(bool title) => title ? UI.Styles.Display ?? GetThemeDefaultFont() : GetThemeDefaultFont();

    private void Right(float x, float y, string text, int size, Color ink) =>
        DrawString(Styles_(false), new(x - Styles_(false).GetStringSize(text, fontSize: size).X, y), text, fontSize: size, modulate: ink);

    // An orbit's look, cut off at the edge of the chart.
    private void Ring(Vector2 centre, float radius, Color ink)
    {
        const int steps = 240;
        Vector2 last = centre + new Vector2(radius, 0);
        for (int i = 1; i <= steps; i++)
        {
            Vector2 next = centre + Vector2.FromAngle(Mathf.Tau * i / steps) * radius;
            if (Chart.HasPoint(last) && Chart.HasPoint(next)) DrawLine(last, next, ink, 1.4f, true);
            last = next;
        }
    }

    // A disc with its night side turned away from the sun; the sun has none.
    private void Globe(Vector2 at, float size, SkyBody look, Vector2? sunward)
    {
        if (sunward is not { } toward)
        {
            for (int i = 5; i > 0; i--) DrawCircle(at, size + i * 7, new Color(look.Tint, .055f), antialiased: true);
            DrawCircle(at, size, look.Tint, antialiased: true);
            DrawCircle(at, size * .8f, new Color("ffd98c"), antialiased: true);
            return;
        }
        DrawCircle(at, size, look.Tint.Darkened(.62f), antialiased: true);
        float turn = toward.Angle();
        var day = new Vector2[48];
        for (int i = 0; i < 24; i++) // the lit limb, and back along the terminator
        {
            float a = Mathf.Pi * i / 23 - Mathf.Pi / 2;
            day[i] = at + (Vector2.FromAngle(a) * size).Rotated(turn);
            day[47 - i] = at + (new Vector2(-.35f * Mathf.Cos(a), Mathf.Sin(a)) * size * .995f).Rotated(turn);
        }
        DrawColoredPolygon(day, look.Tint.Lightened(.08f));
        DrawArc(at, size, 0, Mathf.Tau, 48, new Color(look.Ink, .8f), 1.3f, true);
    }

    // The factions' marks (docs/visual/FACTIONS.md), so that no world is told by its colour alone.
    private void Mark(string id, Vector2 at, float size)
    {
        float u = size / 17;
        Vector2 P(float x, float y) => at + new Vector2(x, y) * u;
        switch (id)
        {
            case "tidemark": // a solid lintel over an arch
                DrawRect(new Rect2(P(-8, -7), new Vector2(16, 4) * u), Paper);
                DrawArc(P(0, 6), 5.5f * u, Mathf.Pi, Mathf.Tau, 20, Paper, 3 * u, true);
                break;
            case "cinderbank": // twin rising slashes
                DrawLine(P(-7, 6), P(0, -7), Paper, 3 * u, true);
                DrawLine(P(0, 6), P(7, -7), Paper, 3 * u, true);
                break;
            case "ilex": // a ring and a central dot
                DrawArc(at, 7 * u, 0, Mathf.Tau, 32, Paper, 2.4f * u, true);
                DrawCircle(at, 2.6f * u, Paper, antialiased: true);
                break;
            case "conflict": // three claims that meet
                for (int i = 0; i < 3; i++)
                {
                    Vector2 d = Vector2.FromAngle(Mathf.Tau * i / 3 - Mathf.Pi / 2) * u;
                    DrawLine(at + d * 2.5f, at + d * 9, Paper, 3 * u, true);
                }
                break;
        }
    }
}
