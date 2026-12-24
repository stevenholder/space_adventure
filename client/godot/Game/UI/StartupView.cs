using Godot;

namespace SpaceAdventure.Game.UI;

// Covers every gameplay canvas, including the first frame of a station viewport.
public partial class StartupView : Control
{
    private readonly Texture2D dawn = GD.Load<Texture2D>("res://Dawn.png");
    private readonly GradientTexture2D shade = new() {
        FillFrom = new(.5f,0), FillTo = new(.5f,1),
        Gradient = new Gradient {
            Offsets = [0,.30f,.59f,1],
            Colors = [new("02132735"),new("02132700"),new("02132710"),new("030d19fa")]
        }
    };
    private string status = "Starting up";
    private int progress;

    public void ShowStage(string text, int percent)
    {
        status = text;
        progress = percent;
        QueueRedraw();
    }

    public override void _Draw()
    {
        var screen = new Rect2(Vector2.Zero, Size);
        DrawRect(screen,new Color("071521"));
        if (dawn != null)
        {
            var image = dawn.GetSize();
            var crop = Size / Mathf.Max(Size.X/image.X,Size.Y/image.Y);
            DrawTextureRectRegion(dawn,screen,new Rect2((image-crop)*.5f,crop));
        }
        DrawTextureRect(shade,screen,false);
        Font display = Styles.Display ?? GetThemeDefaultFont();
        Font normal = GetThemeDefaultFont();
        Color gold = new("ffbb56"), paper = new("fff7e7");
        float left = Size.X*.061f, width = Size.X-2*left, y = Size.Y*.912f;
        float scale = Mathf.Clamp(Mathf.Min(Size.Y/1080,Size.X/1500),.6f,1.5f);
        DrawSetTransform(new Vector2(left,y),0,Vector2.One*scale);
        float w = width/scale;
        DrawString(display,new(0,-104),"SUNWARD",HorizontalAlignment.Left,-1,94,paper);
        DrawString(normal,new(4,-65),"D  I  V  I  D  E",HorizontalAlignment.Left,-1,27,gold);
        DrawString(normal,new(2,-17),status,HorizontalAlignment.Left,w-105,21,paper);
        DrawRect(new Rect2(0,0,w,5),new Color("95b6ca55"));
        if (progress > 0)
        {
            DrawRect(new Rect2(0,0,w*progress/100,5),gold);
            DrawString(display,new(0,-16),$"{progress}%",HorizontalAlignment.Right,w,31,gold);
        }
        else
        {
            float phase = (Time.GetTicksMsec()%1800)/1800f;
            DrawRect(new Rect2(w*.88f*(1-Mathf.Cos(phase*Mathf.Tau))*.5f,0,w*.12f,5),gold);
        }
    }
}
