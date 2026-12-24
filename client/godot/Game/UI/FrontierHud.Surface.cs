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
        frame=frame with { Bearing=double.IsFinite(north) ? Mathf.PosMod(Mathf.RadToDeg((float)north),360) : 0 };
        QueueRedraw();
    }

    private void DrawSurface()
    {
        font=GetThemeDefaultFont();
        var center=Size/2;
        DrawServices();
        Compass(center.X);
        Reticle(center);
        // Keep overlapping pins on their bearing by using a second row.
        var taken=new List<Rect2>();
        float span=Mathf.Min(290,center.X-16);
        float noticeTop=150;
        sites.Sort((a,b)=>{
            // What the player set, then what is theirs, before all else that would take the room.
            static int First(string name) => name.StartsWith("PIN  ", StringComparison.Ordinal) ? 0 : name.StartsWith("YOUR ", StringComparison.Ordinal) ? 1 : 2;
            int pin = First(a.name).CompareTo(First(b.name));
            return pin != 0 ? pin : Math.Abs(a.bearingRad).CompareTo(Math.Abs(b.bearingRad));
        });
        foreach(var m in sites)
        {
            if (!double.IsFinite(m.bearingRad)) continue;
            float angle=Mathf.RadToDeg((float)m.bearingRad);
            string name=angle < -90 ? "‹ "+m.name : angle>90 ? m.name+" ›" : m.name;
            float w=Width(name,15)+32;
            if (w>span*2) continue;
            float x=center.X+Mathf.Clamp(angle*2.8f,-span+w/2,span-w/2);
            for(int row=0;row<2;row++)
            {
                float top=112+row*36;
                var box=new Rect2(x-w/2,top,w,30);
                if(taken.Exists(p=>p.Intersects(box.Grow(4)))) continue;
                taken.Add(box);
                Plate(box.Position.X,top,w,30);
                Middle(x,top+21,name,15,Mathf.Abs(angle)<12 ? Gold : White);
                noticeTop=Mathf.Max(noticeTop,top+38);
                break;
            }
        }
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

        void Message(string text,float top,Color tint)
        {
            if (string.IsNullOrEmpty(text)) return;
            float w=Mathf.Min(Size.X-100,Width(text,18)+60);
            Plate(center.X-w/2,top,w,42,true);
            Text(center.X-w/2+26,top+28,text,18,tint,w-48);
        }
        Message(Flight,noticeTop,Cyan);
        Message(Notice.text,string.IsNullOrEmpty(Flight)?noticeTop:noticeTop+48,Notice.priority?Gold:White);
    }
}
