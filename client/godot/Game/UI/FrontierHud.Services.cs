using Godot;
using SpaceAdventure.Net;
using System.Collections.Generic;

namespace SpaceAdventure.Game.UI;

public partial class FrontierHud
{
    /// <summary>What an interactable's icon shows: the drawing, its name, how high over its feet it hangs and from how far it is seen.</summary>
    internal readonly record struct Icon(Glyph Glyph, string Name, float Top, float Range, bool Named, string Role = "");
    internal enum Glyph { Talk, Shop, Bank, Gear, Ore, Scrap, Bag, Chest, Vehicle, Ship, Person }
    internal readonly record struct Service(Vector2 Anchor, Icon Icon, float Distance, bool Focused, string Note);
    internal readonly List<Service> Services = new();
    private readonly List<Rect2> serviceBounds = new();

    internal static string ServiceFor(Defs defs, EntityView v)
    {
        if (v.Type == EntityType.Npc)
        {
            if (v.Label == "npc.quartermaster") return "Vex";
            if (v.Label == "npc.dispatcher") return "Oru";
            if (v.Label == "npc.mira") return "Mira";
            if (v.Label == "npc.nera") return "Nera";
            if (v.Label == "npc.bank") return "Bank";
        }
        string station = v.Type switch {
            EntityType.Npc => CraftRules.StationOfNpc(defs, v.Label),
            EntityType.Structure => CraftRules.StationOfStructure(defs, v.Def),
            _ => ""
        };
        return station switch { "bench" => "Workbench", "forge" => "Forge", _ => null };
    }

    /// <summary>
    /// The icon over whatever F works on; null for anything else. A service is
    /// named from afar; the rest say their name when looked at.
    /// </summary>
    internal static Icon? IconFor(Defs defs, EntityView v, bool focused)
    {
        if (ServiceFor(defs, v) is { } service)
            return service switch {
                "Vex" or "Oru" => new(Glyph.Talk, service, 1.84f, 18, true, "Missions"),
                "Mira" or "Nera" => new(Glyph.Shop, service, 1.84f, 18, true, "Shop"),
                "Bank" => new(Glyph.Bank, service, 1.15f, 18, true),
                "Forge" => new(Glyph.Gear, service, 1.8f, 18, true),
                _ => new(Glyph.Gear, service, 1.5f, 18, true)
            };
        switch (v.Type)
        {
            case EntityType.Npc:
                var npc = defs.Npc(v.Label);
                if (Boot.WarService(v.Label) is { } job && !v.Dead)
                    return new(job == "recruiter" ? Glyph.Talk : Glyph.Shop, job == "recruiter" ? "Recruiter" : "Quartermaster", npc.Height + .04f, 18, true, job == "recruiter" ? "Join or leave" : "Faction store");
                if (focused && string.IsNullOrWhiteSpace(npc.Verb)) return new(Glyph.Person, npc.Name, .7f, 0, false); // downed
                return string.IsNullOrWhiteSpace(npc.Verb) ? null : new(npc.Kind == "shop" ? Glyph.Talk : Glyph.Person, npc.Name, npc.Height + .04f, 12, false);
            case EntityType.Loot:
                return v.CorpseSource != 0 ? new(Glyph.Bag, defs.Npc(v.Def).Name is { Length: > 0 } dead ? dead : "Body", .8f, 14, false) : new(Glyph.Bag, defs.ItemName(v.Label), .45f, 10, false);
            case EntityType.Node:
                if (v.Depleted && !focused) return null;
                var node = defs.Node(v.Label);
                return new(node?.Skill == "salvaging" ? Glyph.Scrap : Glyph.Ore, node?.Name ?? v.Label, 1.15f, 9, false);
            case EntityType.Structure:
                return new(v.Def == "bag.body" ? Glyph.Bag : string.IsNullOrEmpty(defs.Item(v.Def)?.Station) ? Glyph.Chest : Glyph.Gear,
                    defs.ItemName(v.Def), v.Def == "bag.body" ? .55f : 1.2f, 9, false);
            case EntityType.Vehicle:
            case EntityType.Ship:
                bool air = v.Type == EntityType.Ship;
                return new(air ? Glyph.Ship : Glyph.Vehicle, defs.Vehicle(v.Label)?.Name ?? (air ? "Ship" : "Vehicle"), air ? 2.4f : 1.9f, 14, false);
            case EntityType.Player:
                return focused ? new(Glyph.Person, v.Label, 1.9f, 0, false) : null;
            default:
                return null;
        }
    }

    private void DrawGlyph(Glyph glyph, Vector2 p, Color tint, Color bg)
    {
        switch (glyph)
        {
            case Glyph.Talk:
                DrawRect(new Rect2(p.X-12,p.Y-9,24,16), tint);
                DrawColoredPolygon(new[] { p+new Vector2(-7,6),p+new Vector2(-7,12),p+new Vector2(0,6) }, tint);
                for (int i=-1; i<=1; i++) DrawCircle(p+new Vector2(i*6,-1), 1.8f, bg);
                break;
            case Glyph.Shop:
                DrawRect(new Rect2(p.X-10,p.Y-5,20,15), tint);
                DrawArc(p+new Vector2(0,-4),5,Mathf.Pi,Mathf.Tau,16,tint,2,true);
                DrawLine(p+new Vector2(-6,0),p+new Vector2(6,0),bg,2);
                break;
            case Glyph.Bank:
                DrawRect(new Rect2(p.X-11,p.Y-10,22,20),tint,false,2);
                DrawCircle(p,5,tint,false,2,true);
                DrawLine(p,p+new Vector2(7,-6),tint,2,true);
                break;
            case Glyph.Gear:
                for (int i=0;i<8;i++)
                {
                    var dir = Vector2.FromAngle(i*Mathf.Tau/8);
                    DrawLine(p+dir*8,p+dir*13,tint,5,true);
                }
                DrawCircle(p,10,tint,true,-1,true);
                DrawCircle(p,4,bg,true,-1,true);
                break;
            case Glyph.Ore:   // a cut stone
                DrawColoredPolygon(new[] { p+new Vector2(-12,3),p+new Vector2(-6,-9),p+new Vector2(5,-10),p+new Vector2(12,-1),p+new Vector2(8,9),p+new Vector2(-7,10) }, tint);
                DrawPolyline(new[] { p+new Vector2(-6,-9),p+new Vector2(-1,0),p+new Vector2(12,-1) }, bg, 2, true);
                DrawLine(p+new Vector2(-1,0),p+new Vector2(-7,10),bg,2,true);
                break;
            case Glyph.Scrap: // a wrench
                DrawLine(p+new Vector2(-8,8),p+new Vector2(4,-4),tint,5,true);
                DrawArc(p+new Vector2(6,-6),6,-Mathf.Pi/4+.75f,Mathf.Tau-Mathf.Pi/4-.75f,20,tint,4,true);
                break;
            case Glyph.Bag:   // an open hand's worth: a tied sack
                DrawCircle(p+new Vector2(0,3),9,tint,true,-1,true);
                DrawColoredPolygon(new[] { p+new Vector2(-6,-11),p+new Vector2(6,-11),p+new Vector2(3,-4),p+new Vector2(-3,-4) }, tint);
                DrawLine(p+new Vector2(-5,-5),p+new Vector2(5,-5),bg,2);
                break;
            case Glyph.Chest:
                DrawRect(new Rect2(p.X-11,p.Y-8,22,17),tint);
                DrawLine(p+new Vector2(-11,-1),p+new Vector2(11,-1),bg,2);
                DrawRect(new Rect2(p.X-2.5f,p.Y-3,5,6),bg);
                break;
            case Glyph.Vehicle:
                DrawColoredPolygon(new[] { p+new Vector2(-13,4),p+new Vector2(-12,-2),p+new Vector2(-6,-3),p+new Vector2(-3,-9),p+new Vector2(6,-9),p+new Vector2(9,-3),p+new Vector2(13,-1),p+new Vector2(13,4) }, tint);
                foreach (int x in new[] { -7, 7 }) { DrawCircle(p+new Vector2(x,5),5,bg,true,-1,true); DrawCircle(p+new Vector2(x,5),3.4f,tint,true,-1,true); }
                break;
            case Glyph.Ship:
                DrawColoredPolygon(new[] { p+new Vector2(0,-13),p+new Vector2(4,-3),p+new Vector2(12,6),p+new Vector2(4,6),p+new Vector2(0,10),p+new Vector2(-4,6),p+new Vector2(-12,6),p+new Vector2(-4,-3) }, tint);
                break;
            case Glyph.Person:
                DrawCircle(p+new Vector2(0,-5),5,tint,true,-1,true);
                DrawArc(p+new Vector2(0,11),7,Mathf.Pi,Mathf.Tau,20,tint,5,true);
                break;
        }
    }

    private void DrawServices()
    {
        serviceBounds.Clear();
        Services.Sort((a,b) => a.Focused != b.Focused ? b.Focused.CompareTo(a.Focused) : a.Distance.CompareTo(b.Distance));
        plateFont ??= new FontVariation { BaseFont = font, VariationEmbolden = .55f };
        foreach (var it in Services)
        {
            var icon = it.Icon;
            bool talk = icon.Glyph == Glyph.Talk && icon.Named;
            bool taking = it.Note.Contains("STEAL") || it.Note.Contains("BREAK IN");   // somebody's: never like any other press
            string sub = it.Note != "" ? it.Note : icon.Role;
            float ring = it.Focused || icon.Named ? 20 : 14;
            float fade = it.Focused ? 1 : 1-Mathf.SmoothStep(icon.Range*.78f,icon.Range,it.Distance);
            Color accent = taking ? new Color("ff8063") : talk ? Gold : Cyan;
            var tip = it.Anchor.Round();
            Rect2 bounds;
            if (it.Focused)
            {
                // The nameplate: the icon in its own cell, the name, and what there is to know under it.
                float words = Mathf.Max(Wide(icon.Name, NameSize), sub == "" ? 0 : Width(sub, SubSize));
                float w = Mathf.Round(PlateTall + 18 + words + 24);
                // From close by it stays on the screen, clear of the compass and the hotbar.
                tip = new Vector2(Mathf.Clamp(tip.X, w/2 + 8, Size.X - w/2 - 8), Mathf.Clamp(tip.Y, PlateTall + 132, Size.Y - 200));
                bounds = new Rect2(Mathf.Round(tip.X-w/2), tip.Y-PlateTall-12, w, PlateTall);
            }
            else
            {
                float w = Mathf.Max(2*ring + 4, icon.Named ? Wide(icon.Name, FarSize) + 8 : 0), tall = 2*ring + 12 + (icon.Named ? 28 : 0);
                bounds = new Rect2(tip.X-w/2, tip.Y-tall, w, tall);
            }
            if (bounds.Position.Y < 0 || bounds.Position.X < 0 || bounds.End.X > Size.X) continue;
            bool overlaps = false;
            foreach (var other in serviceBounds)
                if (bounds.Intersects(other)) { overlaps = true; break; }
            if (overlaps) continue;
            serviceBounds.Add(bounds);
            if (it.Focused) Nameplate(bounds, tip, icon, sub, accent);
            else
            {
                Color tint = new(accent, fade), bg = new(Ink, .9f*fade);
                var p = tip - new Vector2(0, ring + 10);
                DrawColoredPolygon(new[] { tip, tip+new Vector2(-6,-10), tip+new Vector2(6,-10) }, tint);
                DrawCircle(p, ring+1, bg, true, -1, true);
                DrawCircle(p, ring, tint, false, 1.8f, true);
                DrawSetTransform(p, 0, Vector2.One * (ring/20));
                DrawGlyph(icon.Glyph, Vector2.Zero, tint, bg);
                DrawSetTransform(Vector2.Zero, 0, Vector2.One);
                if (icon.Named) Lettered(new Vector2(tip.X - Wide(icon.Name, FarSize)/2, bounds.Position.Y + 19), icon.Name, FarSize, new Color(White, fade));
            }
        }
    }

    private const int NameSize = 24, SubSize = 18, FarSize = 20;
    private const float PlateTall = 64;
    private FontVariation plateFont;
    private float Wide(string s, int size) => plateFont.GetStringSize(s, HorizontalAlignment.Left, -1, size).X;

    /// <summary>Words straight on the world: a dark edge round each letter, no box.</summary>
    private void Lettered(Vector2 at, string text, int size, Color color)
    {
        DrawStringOutline(plateFont, at.Round(), text, HorizontalAlignment.Left, -1, size, 7, new Color(Ink, .85f * color.A));
        DrawString(plateFont, at.Round(), text, HorizontalAlignment.Left, -1, size, color);
    }

    private void Nameplate(Rect2 at, Vector2 tip, Icon icon, string sub, Color accent)
    {
        float x = at.Position.X, y = at.Position.Y, w = at.Size.X, h = at.Size.Y;
        const float cut = 12;
        var path = new Vector2[] { new(x,y), new(x+w-cut,y), new(x+w,y+cut), new(x+w,y+h), new(x+cut,y+h), new(x,y+h-cut) };
        DrawColoredPolygon(path, new Color(Ink, .93f));
        // The icon's cell, in the accent, the drawing cut out of it.
        DrawColoredPolygon(new Vector2[] { new(x,y), new(x+h,y), new(x+h,y+h), new(x+cut,y+h), new(x,y+h-cut) }, accent);
        DrawSetTransform(new Vector2(x + h/2, y + h/2), 0, Vector2.One * 1.45f);
        DrawGlyph(icon.Glyph, Vector2.Zero, Ink, accent);
        DrawSetTransform(Vector2.Zero, 0, Vector2.One);
        DrawPolyline([..path, path[0]], new Color(accent, .75f), 1.6f, true);
        DrawColoredPolygon(new[] { tip, new Vector2(tip.X-9, y+h), new Vector2(tip.X+9, y+h) }, accent);
        float left = x + h + 18;
        DrawString(plateFont, new Vector2(left, Mathf.Round(y + (sub == "" ? 41 : 29))), icon.Name, HorizontalAlignment.Left, -1, NameSize, White);
        if (sub != "") DrawString(font, new Vector2(left, Mathf.Round(y + 52)), sub, HorizontalAlignment.Left, -1, SubSize, accent);
    }
}
