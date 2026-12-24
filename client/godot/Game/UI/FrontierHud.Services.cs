using Godot;
using SpaceAdventure.Net;
using System.Collections.Generic;

namespace SpaceAdventure.Game.UI;

public partial class FrontierHud
{
    internal readonly record struct Service(Vector2 Anchor, string Name, float Distance, bool Focused);
    internal readonly List<Service> Services = new();
    private readonly List<Rect2> serviceBounds = new();

    internal static string ServiceFor(Defs defs, EntityView v)
    {
        if (v.Type == EntityType.Npc)
        {
            if (v.Label == "npc.quartermaster") return "Vex";
            if (v.Label == "npc.dispatcher") return "Oru";
            if (v.Label == "npc.mira") return "Mira";
            if (v.Label == "npc.bank") return "Bank";
        }
        string station = v.Type switch {
            EntityType.Npc => CraftRules.StationOfNpc(defs, v.Label),
            EntityType.Structure => CraftRules.StationOfStructure(defs, v.Def),
            _ => ""
        };
        return station switch { "bench" => "Workbench", "forge" => "Forge", _ => null };
    }

    private void DrawServices()
    {
        serviceBounds.Clear();
        Services.Sort((a,b) => a.Focused != b.Focused ? b.Focused.CompareTo(a.Focused) : a.Distance.CompareTo(b.Distance));
        foreach (var icon in Services)
        {
            bool talk = icon.Name is "Vex" or "Oru";
            string caption = talk ? $"{icon.Name}   Missions" : icon.Name == "Mira" ? "Mira   Shop" : icon.Name;
            float w = Width(caption, 16) + 20;
            var bottom = icon.Anchor.Round();
            var bounds = new Rect2(bottom.X-w/2, bottom.Y-78, w, 78);
            if (bounds.Position.Y < 0 || bounds.Position.X < 0 || bounds.End.X > Size.X) continue;
            bool overlaps = false;
            foreach (var other in serviceBounds)
                if (bounds.Intersects(other)) { overlaps = true; break; }
            if (overlaps) continue;
            serviceBounds.Add(bounds);
            float fade = 1-Mathf.SmoothStep(14,18,icon.Distance);
            Color tint = new(icon.Focused ? White : talk ? Gold : Cyan, fade);
            Color bg = new(Ink, .94f*fade);
            var p = bottom - new Vector2(0, 30);
            DrawColoredPolygon(new[] { bottom, bottom+new Vector2(-6,-10), bottom+new Vector2(6,-10) }, tint);
            DrawCircle(p, 21, bg, true, -1, true);
            DrawCircle(p, 20, tint, false, icon.Focused ? 3 : 1.6f, true);
            if (talk)
            {
                DrawRect(new Rect2(p.X-12,p.Y-9,24,16), tint);
                DrawColoredPolygon(new[] { p+new Vector2(-7,6),p+new Vector2(-7,12),p+new Vector2(0,6) }, tint);
                for (int i=-1; i<=1; i++) DrawCircle(p+new Vector2(i*6,-1), 1.8f, bg);
            }
            else if (icon.Name == "Mira")
            {
                DrawRect(new Rect2(p.X-10,p.Y-5,20,15), tint);
                DrawArc(p+new Vector2(0,-4),5,Mathf.Pi,Mathf.Tau,16,tint,2,true);
                DrawLine(p+new Vector2(-6,0),p+new Vector2(6,0),bg,2);
            }
            else if (icon.Name == "Bank")
            {
                DrawRect(new Rect2(p.X-11,p.Y-10,22,20),tint,false,2);
                DrawCircle(p,5,tint,false,2,true);
                DrawLine(p,p+new Vector2(7,-6),tint,2,true);
            }
            else
            {
                for (int i=0;i<8;i++)
                {
                    var dir = Vector2.FromAngle(i*Mathf.Tau/8);
                    DrawLine(p+dir*8,p+dir*13,tint,5,true);
                }
                DrawCircle(p,10,tint,true,-1,true);
                DrawCircle(p,4,bg,true,-1,true);
            }
            DrawRect(new Rect2(bounds.Position,new Vector2(w,24)),bg);
            Middle(p.X,bottom.Y-60,caption,16,new Color(White,fade));
        }
    }
}
