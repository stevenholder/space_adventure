using Godot;
using System;

namespace SpaceAdventure.Game.UI;

// The compact flight-deck overlay. Its owner supplies all gameplay values.
// Coordinates are logical pixels on the game's 1080p canvas.
public partial class FrontierHud : Control
{
    public readonly record struct Objective(int Stage, string Area, string Title, string Instruction,
        string Detail, string Key, string Action, bool Complete = false);

    public readonly record struct Frame(Objective Goal, float Bearing, float? Heading, string Destination,
        float Distance, bool Expanded, bool PanelOpen, bool Armed, int Loaded, int Reserve, int Magazine,
        int Hits, bool Reloaded, string Status, string MoveKeys, string BagKey, string JournalKey);

    private Frame frame;
    private static readonly Color Glass = new(GameUI.Base+"f5"), Edge = new("6687a4"),
        Gold = new(GameUI.Gold), White = new(GameUI.Paper), Muted = new(GameUI.Soft),
        Cyan = new(GameUI.Ice), Rail = new(GameUI.Trough), Ink = new(GameUI.Base);
    private static readonly string[] Directions = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };
    private static readonly string[] Steps = { "Recover parts", "Craft the pistol", "Equip the pistol", "Qualify at the range" };
    private Font font;

    // Shared with the interactive training panels. Leave input and focus to Godot.
    public static StyleBoxFlat Surface(bool stripe = true)
    {
        var box = new StyleBoxFlat {
            BgColor = new Color(GameUI.Base+"fc"), BorderColor = stripe ? Gold : Edge,
            ContentMarginLeft = 22, ContentMarginRight = 22,
            ContentMarginTop = 16, ContentMarginBottom = 16,
            CornerRadiusTopRight = 12, CornerRadiusBottomLeft = 12, CornerDetail = 1
        };
        box.SetBorderWidthAll(1);
        if (stripe) { box.BorderWidthLeft = 4; box.BorderWidthRight = box.BorderWidthTop = box.BorderWidthBottom = 0; }
        return box;
    }

    public static Label Line(string text, int size, bool accent = false)
    {
        var label = new Label { Text = text, VerticalAlignment = VerticalAlignment.Center };
        GameUI.FontSize(label,size);
        label.AddThemeColorOverride("font_color",accent ? Gold : White);
        return label;
    }

    public FrontierHud() => MouseFilter = MouseFilterEnum.Ignore;

    public void Present(Frame next)
    {
        if (next == frame) return;
        frame = next;
        QueueRedraw();
    }

    private float Width(string s, int size) => font.GetStringSize(s, HorizontalAlignment.Left, -1, GameUI.Pixels(size)).X;

    private void Text(float x, float y, string s, int size, Color color, float max = 0)
    {
        size=GameUI.Pixels(size);
        while (max > 0 && size > 14 && font.GetStringSize(s,HorizontalAlignment.Left,-1,size).X > max) size--;
        DrawString(font, new(x, y), s, HorizontalAlignment.Left, max > 0 ? max : -1, size, color);
    }

    private void Middle(float x, float y, string s, int size, Color color) =>
        Text(x - Width(s, size) / 2, y, s, size, color);

    private void Plate(float x, float y, float w, float h, bool accent = false)
    {
        Vector2[] path = { new(x,y), new(x+w-12,y), new(x+w,y+12), new(x+w,y+h),
            new(x+12,y+h), new(x,y+h-12) };
        DrawColoredPolygon(path, Glass);
        DrawPolyline([..path, path[0]], Edge, 1.4f, true);
        if (accent) DrawRect(new(x,y,5,h-12), Gold);
    }

    private void Bar(float x, float y, float width, int count, int filled, Color color)
    {
        if (count <= 0) return;
        // XP and production goals can have thousands of units.
        if (count > width / 8)
        {
            DrawRect(new(x,y,width,8),Rail);
            DrawRect(new(x,y,width*Mathf.Clamp((float)filled/count,0,1),8),color);
            return;
        }
        float unit = width / count;
        for (int i = 0; i < count; ++i)
            DrawRect(new(x+i*unit,y,unit-3,8), i < filled ? color : Rail);
    }

    private float Keycap(float x, float y, string key, bool primary)
    {
        float w = Mathf.Max(32, Width(key, 18)+18);
        DrawRect(new(x,y,w,31), primary ? Gold : Rail);
        Middle(x+w/2, y+22, key, 18, primary ? Ink : White);
        return w;
    }

    private void Tracker(float x, float y)
    {
        var g = frame.Goal;
        bool more = frame.Expanded && !frame.PanelOpen;
        bool range = g.Stage == 4;
        float h = (range ? 254 : 198) + (more ? 151 : 0);
        Plate(x,y,438,h,true);
        x += 24;
        Text(x,y+32,"F I R S T   S T E P S",16,Gold);
        string badge = g.Complete ? "CERTIFIED" : g.Stage > 4 ? "DEPARTURE" : $"0{g.Stage}  /  04";
        Text(x+391-Width(badge,17),y+32,badge,17,g.Complete ? Cyan : Gold);
        Text(x,y+71,g.Title,27,White,390);
        Bar(x,y+88,394,4,Math.Min(g.Stage,4),Gold);
        Text(x,y+126,g.Area,17,Cyan,390);
        Text(x,y+153,g.Instruction,19,White,390);
        Text(x,y+179,g.Detail,17,Muted,390);
        if (range)
        {
            for (int i = 0; i < 4; i++)
            {
                bool done = i == 3 ? frame.Reloaded : (frame.Hits & (1 << i)) != 0;
                float at = x+i*100;
                DrawRect(new(at,y+197,91,4),done ? Cyan : Rail);
                string label = i switch { 0 => "LEFT", 1 => "CENTER", 2 => "RIGHT", _ => "RELOAD" };
                Middle(at+45,y+226,(done ? "✓ " : "")+label,15,done ? Cyan : Muted);
            }
        }
        if (!more) return;
        float top = y+h-148;
        DrawLine(new(x,top),new(x+390,top),Rail,1);
        for (int i=0; i<4; i++)
        {
            bool active = i+1 == g.Stage;
            bool done = i+1 < g.Stage && (g.Stage <= 4 || g.Complete);
            Text(x,top+31+i*32,done ? "✓" : $"0{i+1}",17,done ? Cyan : active ? Gold : Muted);
            Text(x+42,top+31+i*32,Steps[i],18,active ? Gold : White);
        }
    }

    private void Compass(float cx)
    {
        Vector2[] shape = { new(cx-294,32),new(cx+294,32),new(cx+283,78),
            new(cx+50,78),new(cx+40,105),new(cx-40,105),new(cx-50,78),new(cx-283,78) };
        DrawColoredPolygon(shape,Glass);
        DrawPolyline([..shape,shape[0]],Edge,1,true);
        int bearing = Mathf.RoundToInt(frame.Bearing);
        for (int deg = (bearing/5-20)*5; deg <= bearing+100; deg+=5)
        {
            float offset = (deg-frame.Bearing)*2.8f;
            if (Mathf.Abs(offset)>268) continue;
            int d = (deg+360)%360;
            float x = cx+offset;
            if (d%45 == 0) Middle(x,63,Directions[d/45],21,Mathf.Abs(offset)<20 ? Gold : White);
            else DrawLine(new(x,52),new(x,d%15 == 0 ? 64 : 59),Muted,1.5f,true);
        }
        DrawColoredPolygon([new(cx-8,20),new(cx+8,20),new(cx,30)],Gold);
        Middle(cx,99,$"{bearing%360:000}°",17,Gold);
    }

    private void Marker(Vector2 center, float turn)
    {
        // A bearing pointer stays on screen even for a door behind the player.
        float dx = Mathf.Clamp(turn/52f,-1,1)*(center.X-175);
        float x = center.X+dx, y = center.Y-95;
        if (x > Size.X-620 && (frame.Expanded || frame.Goal.Stage == 4))
            y = Mathf.Max(y, frame.Expanded ? 615 : 460);
        string label = $"{frame.Destination}   {frame.Distance:0} m";
        float w = Width(label,18)+34;
        Plate(x-w/2,y-66,w,39);
        Middle(x,y-40,label,18,White);
        Vector2[] diamond = { new(x,y-13),new(x+13,y),new(x,y+13),new(x-13,y),new(x,y-13) };
        DrawColoredPolygon(diamond[..4],Ink);
        DrawPolyline(diamond,Gold,3,true);
        DrawCircle(new(x,y),4,Gold);
        if (Mathf.Abs(turn) < 9) return;
        float s = Mathf.Sign(turn);
        DrawPolyline([new(x+22*s,y-9),new(x+31*s,y),new(x+22*s,y+9)], Ink,7,true);
        DrawPolyline([new(x+22*s,y-9),new(x+31*s,y),new(x+22*s,y+9)], Gold,3,true);
    }

    private float gap = -1, alpha = 1;
    internal float ReticleOpacity => alpha;
    private void Reticle(Vector2 center)
    {
        float gap = Mathf.Max(7,this.gap);
        if (alpha<=.01f) return;
        var ink = new Color(Ink,alpha);
        var light = new Color(White,alpha);
        foreach (Vector2 v in new[] { Vector2.Up, Vector2.Down, Vector2.Left, Vector2.Right })
        {
            DrawLine(center+v*gap,center+v*(gap+11),ink,5,true);
            DrawLine(center+v*gap,center+v*(gap+11),light,2,true);
        }
        DrawCircle(center,5,ink);
        DrawCircle(center,3,light);
    }

    public override void _Draw()
    {
        if (surfacePlay) { DrawSurface(); return; }
        if (frame.Goal.Title == null) return;
        font = GetThemeDefaultFont();
        var center = Size/2;
        Tracker(Size.X-478,116);
        if (frame.PanelOpen) return;
        Compass(center.X);
        Reticle(center);
        if (frame.Heading is float heading) Marker(center,Mathf.Wrap(heading-frame.Bearing,-180f,180f));

        float left = 40, bottom = Size.Y-40;
        float second = left+Mathf.Max(225, Mathf.Max(Width(frame.MoveKeys,18)+112, Width(frame.BagKey,18)+160));
        float right = second+Mathf.Max(170,Width(frame.JournalKey,18)+146);
        Plate(left,bottom-157,right-left,157);
        float next = left+20;
        float keyWidth = Keycap(next,bottom-142,Binds.Name(Binds.Of("sprint")),false);
        Text(next+keyWidth+12,bottom-119,"Sprint",19,White);
        keyWidth = Keycap(second,bottom-142,Binds.Name(Binds.Of("jump")),false);
        Text(second+keyWidth+10,bottom-119,"Jump",19,White);
        DrawLine(new(next,bottom-103),new(right-20,bottom-103),Rail,1);
        keyWidth = Keycap(next,bottom-94,frame.MoveKeys,false);
        Text(next+keyWidth+12,bottom-71,"Move",19,White);
        Text(second,bottom-71,"Mouse   Look",19,Muted);
        DrawLine(new(next,bottom-53),new(right-20,bottom-53),Rail,1);
        if (frame.Goal.Stage < 5)
        {
            keyWidth = Keycap(next,bottom-43,frame.BagKey,false);
            Text(next+keyWidth+10,bottom-21,"Backpack",18,White);
        }
        else
        {
            keyWidth = Keycap(next,bottom-43,"Esc",false);
            Text(next+keyWidth+10,bottom-21,"Menu",18,White);
        }
        keyWidth = Keycap(second,bottom-43,frame.JournalKey,false);
        Text(second+10+keyWidth,bottom-21,frame.Expanded ? "Collapse" : "Steps",18,White);

        if (frame.Armed)
        {
            float x = Size.X-374;
            Plate(x,bottom-108,334,108);
            Text(x+20,bottom-75,"Pocket Pulser",22,White);
            string rounds = $"{frame.Loaded}  /  {frame.Reserve}";
            Text(x+311-Width(rounds,23),bottom-75,rounds,23,Gold);
            Bar(x+20,bottom-58,298,Math.Max(1,frame.Magazine),frame.Loaded,Gold);
            Text(x+20,bottom-22,"PRACTICE CELLS   /   RANGE ONLY",16,Muted);
        }
        if (!string.IsNullOrEmpty(frame.Status))
        {
            string[] lines = frame.Status.Split('\n');
            float width = 0;
            foreach (string line in lines) width = Mathf.Max(width,Width(line,21));
            Plate(center.X-width/2-26,bottom-36-lines.Length*32,width+52,36+lines.Length*32,true);
            for (int i=0; i<lines.Length; ++i)
                Middle(center.X,bottom-25-(lines.Length-1-i)*32,lines[i],21,i==0 ? Gold : White);
        }
        else if (!string.IsNullOrEmpty(frame.Goal.Key))
        {
            string key = frame.Goal.Key, action = frame.Goal.Action;
            float w = Mathf.Max(32,Width(key,18)+18)+Width(action,21)+62;
            float x = center.X-w/2, y = bottom-72;
            Plate(x,y,w,72,true);
            float cap = Keycap(x+24,y+20,key,true);
            Text(x+cap+38,y+43,action,21,White);
        }
    }
}
