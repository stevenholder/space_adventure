using System;
using Godot;

namespace SpaceAdventure.Game.UI;

// Presentation preferences only. Never used to select a target or resolve a shot.
internal sealed class CombatOptions
{
    internal static readonly string[] Palettes = { "Standard", "Blue & gold", "Mint & violet" };
    internal static readonly string[] Shapes = { "Cross + dot", "Cross", "Ring + dot" };
    internal static readonly string[] Colors = { "White", "Yellow", "Cyan", "Pink" };
    internal int Palette, Shape, ColorIndex;
    internal float Size = 1;
    internal bool ReducedMotion;
    internal bool Numbers = true, Markers = true, Armor = true, Incoming = true, Chime = true, News = true;

    internal void Load(ConfigFile cf)
    {
        int Index(string key,string[] names) => Math.Clamp(cf.GetValue("settings",key,0).AsInt32(),0,names.Length-1);
        bool Flag(string key,bool fallback=true) => cf.GetValue("settings",key,fallback).AsBool();
        Palette=Index("combat_palette",Palettes);
        Shape=Index("crosshair_shape",Shapes);
        ColorIndex=Index("crosshair_color",Colors);
        float size=(float)cf.GetValue("settings","crosshair_size",1.0).AsDouble();
        Size=float.IsFinite(size) ? Mathf.Clamp(size,.75f,1.5f) : 1;
        ReducedMotion=Flag("reduced_motion",false);
        Numbers=Flag("damage_numbers");
        Markers=Flag("hit_markers");
        Armor=Flag("armor_feedback");
        Incoming=Flag("incoming_arcs");
        Chime=Flag("headshot_sound");
        News=Flag("war_news");
    }

    internal void Save(ConfigFile cf)
    {
        cf.SetValue("settings","combat_palette",Palette);
        cf.SetValue("settings","crosshair_shape",Shape);
        cf.SetValue("settings","crosshair_color",ColorIndex);
        cf.SetValue("settings","crosshair_size",Size);
        cf.SetValue("settings","reduced_motion",ReducedMotion);
        cf.SetValue("settings","damage_numbers",Numbers);
        cf.SetValue("settings","hit_markers",Markers);
        cf.SetValue("settings","armor_feedback",Armor);
        cf.SetValue("settings","incoming_arcs",Incoming);
        cf.SetValue("settings","headshot_sound",Chime);
        cf.SetValue("settings","war_news",News);
    }

    internal Color ReticleColor => ColorIndex switch
    {
        1 => new("ffed57"), 2 => new("5afaff"), 3 => new("ff90da"), _ => new(GameUI.Paper)
    };

    // Only the strokes change size. The game supplies the same spread and ADS fade.
    internal void DrawSight(CanvasItem canvas,Vector2 center,float gap,float alpha)
    {
        if (alpha<=.01f) return;
        gap=Mathf.Max(7,gap);
        var ink=new Color(new Color(GameUI.Base),alpha);
        var light=new Color(ReticleColor,alpha);
        if (Shape==2)
        {
            canvas.DrawArc(center,gap+3,0,Mathf.Tau,64,ink,2*Size+3,true);
            canvas.DrawArc(center,gap+3,0,Mathf.Tau,64,light,2*Size,true);
        }
        else
        {
            void Stroke(Vector2 v)
            {
                var start=center+v*gap;
                var end=center+v*(gap+11*Size);
                canvas.DrawLine(start,end,ink,2*Size+3,true);
                canvas.DrawLine(start,end,light,2*Size,true);
            }
            Stroke(Vector2.Up); Stroke(Vector2.Down); Stroke(Vector2.Left); Stroke(Vector2.Right);
        }
        if (Shape==1) return;
        canvas.DrawCircle(center,3*Size+2,ink);
        canvas.DrawCircle(center,3*Size,light);
    }
}

internal partial class SightSample : Control
{
    internal CombatOptions Options;
    public override void _Draw()
    {
        DrawRect(new(Vector2.Zero,Size),new Color(GameUI.Base));
        DrawRect(new(new Vector2(Size.X/2,0),new Vector2(Size.X/2,Size.Y)),new Color("cfdae2"));
        Options.DrawSight(this,new(Size.X*.25f,Size.Y/2),10,1);
        Options.DrawSight(this,new(Size.X*.75f,Size.Y/2),10,1);
    }
}

internal partial class StanceSample : Control
{
    internal Stance Side;
    public override void _Draw() => FrontierMap.Body(this,Size/2,Side,9);
}
