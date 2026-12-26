using Godot;
using System;
using System.Collections.Generic;

namespace SpaceAdventure.Game.UI;

// Live surface state uses the training HUD's compass, reticle, plates and type.
// Health, carry and weapon data belong to the server, never to a practice frame.
public partial class FrontierHud
{
    internal (int value,int max) Health;
    internal (int mag,int reserve,bool armed,string item,int capacity) Ammo;
    internal (double kg,double cap,int load) Carry;
    internal long Credits;
    internal (string text,bool priority) Notice;
    internal string Flight;
    /// <summary>At the controls of a ship with its own instruments: no crosshair and no weapon over them.</summary>
    internal bool Instruments;
    internal readonly record struct SurfaceGoal(string Title, string Action, string Detail, int Count = 0, int Total = 0, string Category = "H A V E N");
    internal SurfaceGoal SurfaceTask;
    private bool surfacePlay;
    private List<(string name,double bearingRad)> sites;
    internal void Aim(float radius,float opacity,float delta)
    {
        gap=gap<0 ? radius : Mathf.Lerp(gap,radius,1-Mathf.Exp(-25*delta));
        alpha=opacity;
    }

    internal void Navigate(List<(string name,double bearingRad)> markers,double north)
    {
        surfacePlay=true;
        sites=markers;
        frame=frame with { Bearing=double.IsFinite(north) ? Mathf.PosMod(-Mathf.RadToDeg((float)north),360) : 0 };
        QueueRedraw();
    }

    private void SurfaceCompass(float cx)
    {
        // The degree scale and the target are on the same tape, with off-screen turns
        // indicated at its ends.
        const float step = 2.5f;
        Plate(cx - 224, 25, 448, 42);
        for (int d = -90; d <= 450; d += 15)
        {
            float offset = (d - frame.Bearing) * step;
            if (Mathf.Abs(offset) > 207) continue;
            float x = cx + offset;
            if (d % 45 == 0) Middle(x, 53, Directions[((d + 360) % 360) / 45], 17, Mathf.Abs(offset) < 15 ? Gold : White);
            else DrawLine(new(x, 43), new(x, 50), Rail, 2);
        }
        DrawColoredPolygon([new(cx-6, 22),new(cx+6, 22),new(cx, 31)], Gold);
        if (sites.Count == 0 || !double.IsFinite(sites[0].bearingRad)) return;
        var target = sites[0];
        float turn = Mathf.RadToDeg((float)target.bearingRad);
        float at = cx + Mathf.Clamp(turn * step, -212, 212);
        string text = turn < -84 ? "‹  " + target.name : turn > 84 ? target.name + "  ›" : target.name;
        DrawColoredPolygon([new(at, 59), new(at+6, 65), new(at, 71), new(at-6, 65)], Cyan);
        float w = Mathf.Min(448, Width(text, 16) + 30);
        float start = Mathf.Clamp(at - w/2, cx-224, cx+224-w);
        Plate(start, 77, w, 32);
        Text(start+15, 99, text, 16, Cyan, w-30);
    }

    /// <summary>From the bottom of the screen to the top of the health plate, and of the one on it when the load is too heavy.</summary>
    internal const float VitalsTop = 38 + 108, LoadTop = VitalsTop + 54;

    private void DrawSurface()
    {
        font=GetThemeDefaultFont();
        var center=Size/2;
        DrawServices();
        SurfaceCompass(center.X);
        DrawWar(center.X);
        if (!Instruments) Reticle(center);
        float bottom=Size.Y-38;
        float y=bottom-108;
        Plate(40,y,351,108,true);
        Text(62,y+31,"HEALTH",18,White);
        Text(302,y+31,$"{Health.value} / {Health.max}",17,Cyan);
        Bar(62,y+46,310,20,(int)Math.Ceiling(20.0*Health.value/Math.Max(1,Health.max)),
            Health.value<30 ? new Color("ff8063") : Cyan);
        Text(62,y+87,Credits<0 ? "— CR" : $"{Credits:N0} CR",18,Gold);
        string mass=$"{Carry.kg:0.#} / {Carry.cap:0.#} kg";
        Text(370-Width(mass,18),y+87,mass,18,Carry.load==0?Muted:Gold);
        if (Carry.load>0)
        {
            Plate(40,y-54,351,44,true);
            Text(62,y-26,Carry.load==1?"OVERLOADED   /   No sprint":"PINNED   /   Drop or store gear",18,Gold);
        }

        if (!Instruments) DrawWeapon(y);

        float topRight = Size.X < 1570 ? 190 : 116;
        float left = Size.X - 478;
        var goal = SurfaceTask;
        if (!string.IsNullOrEmpty(goal.Title))
        {
            var lines = Wrap(goal.Action, 19);
            float height = 141 + lines.Count * 25;
            Plate(left, topRight, 438, height, true);
            float x = left + 24;
            Text(x, topRight + 32, goal.Category, 16, Gold);
            string badge = goal.Total > 0 ? $"{goal.Count}  /  {goal.Total}" : $"[{Binds.Name(Binds.Of("journal"))}] Journal";
            Text(x + 390 - Width(badge, 17), topRight + 32, badge, 17, Gold);
            Text(x, topRight + 71, goal.Title, 27, White, 390);
            if (goal.Total > 0) Bar(x, topRight + 88, 394, goal.Total, goal.Count, Gold);
            else DrawLine(new(x, topRight + 88), new(x + 390, topRight + 88), Rail, 2);
            float lineY = topRight + 121;
            foreach (string line in lines) { Text(x, lineY, line, 19, White, 390); lineY += 25; }
            Text(x, lineY, goal.Detail, 17, Cyan, 390);
            topRight += height + 8;
        }

        void Message(string text, Color tint)
        {
            if (string.IsNullOrEmpty(text)) return;
            var lines = Wrap(text, 18);
            float h = 22 + lines.Count * 24;
            Plate(left, topRight, 438, h, true);
            for (int i = 0; i < lines.Count; i++) Text(left + 24, topRight + 29 + 24*i, lines[i], 18, tint, 390);
            topRight += h + 8;
        }
        Message(Flight, Cyan);
        Message(Notice.text, Notice.priority ? Gold : White);
    }

    private void DrawWeapon(float y)
    {
        float right=Size.X-391;
        Plate(right,y,351,108);
        Text(right+20,y+32,Ammo.item??"",21,White,206);
        if (Ammo.armed)
        {
            string count=$"{Ammo.mag}  /  {Ammo.reserve}";
            Text(right+331-Width(count,22),y+32,count,22,Gold);
            int capacity=Math.Max(1,Ammo.capacity);
            int ticks=Math.Min(30,capacity);
            Bar(right+20,y+46,312,ticks,(int)Math.Ceiling((double)ticks*Ammo.mag/capacity),Gold);
        }
        else DrawLine(new(right+20,y+50),new(right+330,y+50),Rail,2);
        float x1=right+20;
        x1+=Keycap(x1,y+65,Binds.Name(Binds.Of("bags")),false)+9;
        Text(x1,y+87,"Backpack",17,White);
        x1=right+187;
        x1+=Keycap(x1,y+65,Binds.Name(Binds.Of("journal")),false)+9;
        Text(x1,y+87,"Journal",17,White);
    }

    private List<string> Wrap(string text, int size)
    {
        var lines = new List<string>();
        string line = "";
        foreach (string word in text.Split(' ', StringSplitOptions.RemoveEmptyEntries))
        {
            string next = line.Length == 0 ? word : line + " " + word;
            if (line.Length > 0 && Width(next, size) > 390) { lines.Add(line); line = word; }
            else line = next;
        }
        if (line.Length > 0) lines.Add(line);
        return lines;
    }
}
