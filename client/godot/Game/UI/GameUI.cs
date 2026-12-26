using Godot;

namespace SpaceAdventure.Game.UI;

internal static class GameUI
{
    internal const string Base = "091422", Raised = "122537", Edge = "3d5871", Trough = "30465d";
    internal const int Body = 18, Caption = 16;
    internal const string Paper = "f4f8ff", Soft = "c1cede", Ice = "80dcff", Good = "94edc4", Short = "ffac94", Gold = "ffca78";

    internal static Theme Theme()
    {
        var theme = new Theme();
        theme.SetStylebox("panel","TooltipPanel",FrontierPanel.Surface(Base,Edge,10));
        theme.SetFontSize("font_size","TooltipLabel",Body);
        theme.SetColor("font_color","TooltipLabel",new Color(Paper));
        foreach (var type in new[]{"LineEdit","OptionButton"})
        {
            theme.SetFontSize("font_size",type,Body);
            theme.SetColor("font_color",type,new Color(Paper));
            theme.SetStylebox("normal",type,FrontierPanel.Surface(Raised,Edge,7));
            theme.SetStylebox("focus",type,FrontierPanel.Surface(Base,Ice,7));
        }
        theme.SetStylebox("panel","PopupMenu",FrontierPanel.Surface(Base,Edge,8));
        theme.SetFontSize("font_size","PopupMenu",Body);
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
        edit.AddThemeFontSizeOverride("font_size",19);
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
        button.AddThemeFontSizeOverride("font_size",19);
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
        skin.ContentMarginRight = hover.ContentMarginRight = badge.GetCombinedMinimumSize().X + 24;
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
