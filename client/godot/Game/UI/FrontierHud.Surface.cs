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
    internal Settings LayoutOptions;
    internal static float BottomMargin(float lift) => 38+Mathf.Round(110*lift);
    private float SideInset => 40+Mathf.Round((LayoutOptions?.EdgeInset ?? 0)*Mathf.Min(180,Size.X*.1f));
    private bool Compact => LayoutOptions?.Compact == true;
    internal bool PanelOpen;
    internal bool Driver, Pilot, EnginesOff;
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
        float w = Mathf.Min(448, Width(text, 18) + 30);
        float start = Mathf.Clamp(at - w/2, cx-224, cx+224-w);
        Plate(start, 77, w, 32);
        Text(start+15, 99, text, 18, Cyan, w-30);
    }

    /// <summary>From the bottom of the screen to the top of the health plate, and of the one on it when the load is too heavy.</summary>
    internal const float VitalsTop = 38 + 108, LoadTop = VitalsTop + 54;

    private void DrawSurface()
    {
        font=GetThemeDefaultFont();
        if (PanelOpen && Size.Y<1100 && !Notice.priority) return;
        var center=Size/2;
        if (!PanelOpen)
        {
            DrawServices();
            SurfaceCompass(center.X);
            DrawWar(center.X);
            if (!Instruments) Reticle(center);
        }
        float edge=PanelOpen ? 40 : SideInset;
        float bottom=Size.Y-BottomMargin(PanelOpen ? 0 : LayoutOptions?.HudLift ?? 0);
        // On a narrow canvas move above the quick slots instead of covering their keys.
        if (!PanelOpen && !Pilot && Size.X/2-310 < edge+(Driver ? 438 : 351)) bottom-=72;
        float heightVitals=PanelOpen || Compact ? 66 : 108;
        float y=bottom-heightVitals;
        Plate(edge,y,351,heightVitals);
        bool critical = Health.max>0 && Health.value < .30 * Health.max;
        var color = critical ? new Color(GameUI.Short) : Cyan;
        string hp = $"{Health.value} / {Health.max}";
        Text(edge+22,y+32,critical ? "LOW HEALTH" : "HEALTH",19,critical ? color : White,300-Width(hp,22));
        Text(edge+330-Width(hp,22),y+32,hp,22,color);
        Bar(edge+22,y+46,310,20,(int)Math.Ceiling(20.0*Health.value/Math.Max(1,Health.max)),
            color);
        float topRight = Size.X < 1570 ? 190 : 116;
        float left = LayoutOptions?.ObjectiveLeft == true ? edge : Size.X - 438 - edge;
        if (left < center.X+230 && left+438 > center.X-230) topRight=190;
        if (PanelOpen)
        {
            if (Notice.priority) Message(Notice.text, Gold);
            return;
        }
        if (!Compact)
        {
            Text(edge+22,y+88,Credits<0 ? "— CR" : $"{Credits:N0} CR",20,Gold,144);
            string mass=$"{Carry.kg:0.#} / {Carry.cap:0.#} kg";
            Text(edge+330-Mathf.Min(156,Width(mass,19)),y+88,mass,19,Carry.load==0?Muted:Gold,156);
        }
        if (Carry.load>0)
        {
            Plate(edge,y-54,351,44,true);
            Text(edge+22,y-26,Carry.load==1?"OVERLOADED   /   No sprint":"PINNED   /   Drop or store gear",18,Gold,310);
        }

        if (Driver || Pilot) DrawControls(bottom);
        else if (!Instruments) DrawWeapon(y);

        var goal = SurfaceTask;
        if (!string.IsNullOrEmpty(goal.Title))
        {
            var lines = Wrap(goal.Action, 20);
            var hints = Wrap(Compact ? "" : goal.Detail ?? "",18);
            int actionStep=GameUI.Pixels(27),hintStep=GameUI.Pixels(24);
            float height = 116 + lines.Count * actionStep + hints.Count * hintStep;
            Plate(left, topRight, 438, height, true);
            float x = left + 24;
            Text(x, topRight + 32, goal.Category, 17, Gold,212);
            string badge = goal.Total > 0 ? $"{goal.Count}  /  {goal.Total}" : $"[{Binds.Name(Binds.Of("journal"))}] Journal";
            Text(x + 390 - Width(badge, 17), topRight + 32, badge, 17, Gold);
            Text(x, topRight + 71, goal.Title, 27, White, 390);
            if (goal.Total > 0) Bar(x, topRight + 88, 394, goal.Total, goal.Count, Gold);
            else DrawLine(new(x, topRight + 88), new(x + 390, topRight + 88), Rail, 2);
            float lineY = topRight + 121;
            foreach (string line in lines) { Text(x, lineY, line, 20, White, 390); lineY += actionStep; }
            foreach (string line in hints) { Text(x, lineY, line, 18, Cyan, 390); lineY += hintStep; }
            topRight += height + 8;
        }

        void Message(string text, Color tint)
        {
            if (string.IsNullOrEmpty(text)) return;
            var lines = Wrap(text, 18);
            int step=GameUI.Pixels(24);
            float h = 22 + lines.Count * step;
            Plate(left, topRight, 438, h, true);
            for (int i = 0; i < lines.Count; i++) Text(left + 24, topRight + 29 + step*i, lines[i], 18, tint, 390);
            topRight += h + 8;
        }
        if (!Pilot && !Driver) Message(Flight, Cyan);
        Message(Notice.text, Notice.priority ? Gold : White);
    }

    private void DrawControls(float bottom)
    {
        float x=Size.X-438-SideInset, y=bottom-(Compact ? 46 : Pilot ? 184 : 132);
        Plate(x,y,438,bottom-y,true);
        string title = Pilot ? "PILOT" : "DRIVER";
        string info = Pilot && EnginesOff ? "ENGINES OFF" :
            string.IsNullOrEmpty(Flight) ? (Pilot ? "Flight controls" : "Ground controls") :
            Flight;
        Text(x+20,y+30,title,18,Gold);
        Text(x+120,y+30,info,19,Pilot && EnginesOff ? Gold : Cyan,302);
        if (Compact) return;
        DrawLine(new(x+20,y+43),new(x+418,y+43),Rail,2);
        void Hint(int col,int line,string label,string id,string other=null)
        {
            float left=x+20+col*202, top=y+52+line*42;
            string keys=Binds.Name(Binds.Of(id));
            if (other!=null) keys+=" / "+Binds.Name(Binds.Of(other));
            float width=Mathf.Clamp(Width(keys,17)+20,44,104);
            DrawRect(new(left,top,width,32),Rail);
            Text(left+8,top+22,keys,17,White,width-14);
            Text(left+width+9,top+22,label,18,Muted,185-width);
        }
        if (Pilot)
        {
            Hint(0,0,"Thrust","ship_forward","ship_back");
            Hint(1,0,"Yaw","ship_left","ship_right");
            Hint(0,1,"Lift","ship_up","ship_down");
            Hint(1,1,"Roll","ship_roll_left","ship_roll_right");
            Hint(0,2,"Engines","ship_power");
            Hint(1,2,"Boost","ship_boost");
        }
        else
        {
            Hint(0,0,"Drive","forward","back");
            Hint(1,0,"Steer","left","right");
            Hint(0,1,"Exit","interact");
            Hint(1,1,"Lights","lamp");
        }
    }

    private void DrawWeapon(float y)
    {
        float right=Size.X-351-SideInset;
        Plate(right,y,351,Compact ? 66 : 108);
        string count=$"{Ammo.mag}  /  {Ammo.reserve}";
        Text(right+20,y+32,Ammo.item??"",22,White,Ammo.armed ? 299-Width(count,23) : 308);
        if (Ammo.armed)
        {
            Text(right+331-Width(count,23),y+32,count,23,Ammo.mag==0 ? new Color(GameUI.Short) : Gold);
            int capacity=Math.Max(1,Ammo.capacity);
            int ticks=Math.Min(30,capacity);
            Bar(right+20,y+46,312,ticks,(int)Math.Ceiling((double)ticks*Ammo.mag/capacity),Gold);
        }
        else DrawLine(new(right+20,y+50),new(right+330,y+50),Rail,2);
        bool reload = Ammo.armed && Ammo.mag==0 && Ammo.reserve>0;
        if (Compact && !reload) return;
        if (Compact) { y-=108; Plate(right,y+60,210,44,true); }
        float x1=right+20;
        x1+=Keycap(x1,y+65,Binds.Name(Binds.Of(reload ? "reload" : "bags")),reload)+9;
        Text(x1,y+87,reload ? "Reload" : "Backpack",18,White);
        if (Compact) return;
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
