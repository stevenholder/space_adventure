using Godot;

namespace SpaceAdventure.Game.UI;

internal static class GameUI
{
    private const string OriginalSize = "ui_base_size";
    private static float textScale = 1;
    internal static int Pixels(int size) => Mathf.RoundToInt(size * textScale);

    // Store the authored value so changing a slider never multiplies an earlier override.
    internal static void FontSize(Control control,int size)
    {
        control.SetMeta(OriginalSize,size);
        control.AddThemeFontSizeOverride("font_size",Pixels(size));
    }

    internal static void ApplyText(Control root,float scale)
    {
        if (Mathf.IsEqualApprox(scale,textScale)) return;
        textScale=scale;
        root.Theme=Theme();
        void Refresh(Node node)
        {
            if (node is Control control && control.HasMeta(OriginalSize))
                control.AddThemeFontSizeOverride("font_size",Pixels(control.GetMeta(OriginalSize).AsInt32()));
            foreach (Node child in node.GetChildren()) Refresh(child);
        }
        Refresh(root.GetParent());
    }

    internal static float Fit(Vector2 available,Vector2 content) =>
        Mathf.Clamp(Mathf.Min((available.X-32)/Mathf.Max(1,content.X),
            (available.Y-32)/Mathf.Max(1,content.Y)),.01f,1);

    // Paired shop and inventory panels scale around the same screen midpoint.
    internal static void FitPanel(Control panel,System.Func<bool> paired,bool centered)
    {
        var parent=panel.GetParentControl();
        var viewport=panel.GetViewport();
        void Layout()
        {
            if (!panel.Visible || !panel.IsInsideTree()) return;
            bool pair=paired();
            if (pair && parent!=null)
            {
                FitPair(parent);
                return;
            }
            var extent=panel.Size;
            panel.PivotOffset=centered ? panel.Size/2 : Vector2.Zero;
            panel.Scale=Vector2.One*Fit(parent?.Size ?? viewport.GetVisibleRect().Size,extent);
            if (!pair && !centered) DragHandle.Clamp(panel,parent);
        }
        panel.Resized+=Layout;
        panel.VisibilityChanged+=Layout;
        if (parent!=null)
        {
            parent.Resized+=Layout;
            panel.TreeExiting+=()=>parent.Resized-=Layout;
        }
        else if (viewport!=null)
        {
            viewport.SizeChanged+=Layout;
            panel.TreeExiting+=()=>viewport.SizeChanged-=Layout;
        }
        Layout();
    }

    internal static void FitPair(Control parent)
    {
        var extent=new Vector2(BackpackLayout.Width,776);
        var panels=new System.Collections.Generic.List<Control>();
        foreach (var node in parent.GetChildren())
        {
            if (node is not Control c || !c.Visible || !c.HasMeta("backpack_pair")) continue;
            panels.Add(c);
            var origin=c.Position-parent.Size/2;
            extent.X=Mathf.Max(extent.X,2*Mathf.Max(-origin.X,origin.X+c.Size.X));
            extent.Y=Mathf.Max(extent.Y,2*Mathf.Max(-origin.Y,origin.Y+c.Size.Y));
        }
        foreach (var c in panels)
        {
            c.PivotOffset=parent.Size/2-c.Position;
            c.Scale=Vector2.One*Fit(parent.Size,extent);
        }
    }
    internal const string Base = "091422", Raised = "122537", Edge = "3d5871", Trough = "30465d";
    internal const int Body = 18, Caption = 16;
    internal const string Paper = "f4f8ff", Soft = "c1cede", Ice = "80dcff", Good = "94edc4", Short = "ffac94", Gold = "ffca78";

    internal static Theme Theme()
    {
        var theme = new Theme();
        theme.SetStylebox("panel","TooltipPanel",FrontierPanel.Surface(Base,Edge,10));
        theme.DefaultFontSize=Pixels(Caption);
        theme.SetFontSize("font_size","TooltipLabel",Pixels(Body));
        theme.SetColor("font_color","TooltipLabel",new Color(Paper));
        foreach (var type in new[]{"LineEdit","OptionButton"})
        {
            theme.SetFontSize("font_size",type,Pixels(Body));
            theme.SetColor("font_color",type,new Color(Paper));
            theme.SetStylebox("normal",type,FrontierPanel.Surface(Raised,Edge,7));
            theme.SetStylebox("focus",type,FrontierPanel.Surface(Base,Ice,7));
        }
        theme.SetStylebox("panel","PopupMenu",FrontierPanel.Surface(Base,Edge,8));
        theme.SetFontSize("font_size","PopupMenu",Pixels(Body));
        theme.SetStylebox("hover","PopupMenu",FrontierPanel.Surface(Trough,Ice,5));
        return theme;
    }

    internal static VBoxContainer Card(Control parent, int pad = 14, string edge = Edge)
    {
        var panel = new PanelContainer();
        var skin = FrontierPanel.Surface(Raised,edge,pad);
        skin.BorderWidthLeft = 3;
        panel.AddThemeStyleboxOverride("panel",skin);
        parent.AddChild(Styles.Grow(panel));
        var body = Styles.Column(8);
        panel.AddChild(body);
        return body;
    }

    internal static Label Text(Control parent,string value,string ink = Paper,int size = 18,bool wrap = false)
    {
        var label = FrontierPanel.Label(value,size,new Color(ink));
        if (wrap) label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        parent.AddChild(label);
        return label;
    }

    internal static void Search(LineEdit edit)
    {
        edit.ClearButtonEnabled = true;
        edit.CustomMinimumSize = new(0,46);
        GameUI.FontSize(edit,19);
        edit.AddThemeColorOverride("font_placeholder_color",new Color(Soft));
        edit.AddThemeStyleboxOverride("normal",FrontierPanel.Surface("102235","48647a",10));
        edit.TextSubmitted += _ => edit.ReleaseFocus();
    }

    internal static Button Entry(string title, string state, bool active, System.Action click, Texture2D icon = null)
    {
        var button = FrontierPanel.Button(title,false,click);
        button.Alignment = HorizontalAlignment.Left;
        button.ClipText = true;
        button.CustomMinimumSize = new(0,54);
        button.TooltipText = title + "   /   " + state;
        GameUI.FontSize(button,19);
        button.Icon = icon;
        button.ExpandIcon = true;
        button.AddThemeConstantOverride("icon_max_width",38);
        var skin = FrontierPanel.Surface(active ? "24425b" : "112335",active ? Gold : "2d465e",9);
        skin.BorderWidthLeft = active ? 4 : 1;
        var hover = FrontierPanel.Surface("223f58",Ice,9);
        var badge = Text(button,state,state is "Ready" or "OPEN" ? Good : state.StartsWith("Missing") ? Short :
            state is "Locked" or "NEXT" ? Gold : state=="LOCKED" ? Soft : Ice,17);
        badge.MouseFilter = Control.MouseFilterEnum.Ignore;
        badge.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        badge.HorizontalAlignment = HorizontalAlignment.Right;
        badge.OffsetRight = -12;
        button.TextOverrunBehavior=TextServer.OverrunBehavior.TrimEllipsis;
        // Move the status below a long name before the two labels collide.
        void Arrange()
        {
            float titleWidth=button.GetThemeFont("font").GetStringSize(title,HorizontalAlignment.Left,-1,
                button.GetThemeFontSize("font_size")).X;
            float space=badge.GetCombinedMinimumSize().X+30;
            bool stacked=button.Size.X < titleWidth+space+(icon==null ? 16 : 62);
            badge.VerticalAlignment=stacked ? VerticalAlignment.Bottom : VerticalAlignment.Center;
            badge.OffsetBottom=stacked ? -5 : 0;
            skin.ContentMarginRight=hover.ContentMarginRight=stacked ? 10 : space;
            skin.ContentMarginBottom=hover.ContentMarginBottom=stacked ? badge.GetCombinedMinimumSize().Y+6 : 9;
        }
        button.Resized+=Arrange;
        button.AddThemeStyleboxOverride("normal",skin);
        button.AddThemeStyleboxOverride("hover",hover);
        button.AddThemeStyleboxOverride("pressed",hover);
        button.AddThemeColorOverride("font_pressed_color",new Color(Paper));
        return button;
    }

    internal static void Tile(Control parent,string label,string value,string ink = Paper)
    {
        var card = Card(parent,10);
        card.GetParent<PanelContainer>().AddThemeStyleboxOverride("panel",FrontierPanel.Surface(Base,Edge,10));
        card.AddThemeConstantOverride("separation",2);
        Text(card,label,Soft,16);
        Text(card,value,ink,21,true);
    }
}
