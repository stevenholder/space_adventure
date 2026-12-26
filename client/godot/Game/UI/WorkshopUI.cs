using Godot;
using SpaceAdventure.Net;
using System;
using System.Linq;

namespace SpaceAdventure.Game.UI;

internal static class WorkshopUI
{
    internal const string Paper = "f4f8ff", Soft = "c1cede", Ice = "80dcff", Good = "94edc4", Short = "ffac94", Gold = "ffca78";

    internal static VBoxContainer Card(Control parent, int pad = 14, string edge = "365269")
    {
        var panel = new PanelContainer();
        var skin = FrontierPanel.Surface("122537",edge,pad);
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

    internal static string Source(Defs data,string id)
    {
        var recipe = RecipeTree.RecipeFor(data,id);
        if (recipe != null) return WorkshopPlan.Where(recipe);
        if (id == "mat.hide") return "Haven  /  Western herd";
        var node = data.Node(WorkshopPlan.Source(id));
        return node == null ? "Check player market" : $"{node.Name}  /  {WorkshopPlan.Area(id)}";
    }

    internal static string Status(CraftRules.Verdict v) => v.Ok ? "Ready" :
        v.MissingMaterials ? $"Missing {v.Inputs.Sum(i=>Math.Max(0,i.Want-i.Have))}" : "Locked";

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
        var badge = Text(button,state,state == "Ready" ? Good : state.StartsWith("Missing") ? Short : state == "Locked" ? Gold : Ice,17);
        badge.MouseFilter = Control.MouseFilterEnum.Ignore;
        badge.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        badge.HorizontalAlignment = HorizontalAlignment.Right;
        badge.OffsetRight = -12;
        skin.ContentMarginRight = hover.ContentMarginRight = badge.GetCombinedMinimumSize().X + 24;
        button.AddThemeStyleboxOverride("normal",skin);
        button.AddThemeStyleboxOverride("hover",hover);
        return button;
    }

    internal static void Ingredient(Control parent,Defs data,Icons icons,CraftRules.Need need,System.Action open = null)
    {
        var row = Styles.Row(12);
        parent.AddChild(row);
        row.AddChild(new ItemSlot { Defs=data,Icons=icons,Static=true,Locker=true,CellSize=44,Item=need.Item,Qty=1 });
        var name = Styles.Column(1);
        row.AddChild(Styles.Grow(name));
        Text(name,data.ItemName(need.Item),Paper,19,true);
        Text(name,Source(data,need.Item),Soft,16,true);
        Text(row,$"{need.Have} / {need.Want}",Paper,19);
        var state = Text(row,need.Short ? $"Need {need.Want-need.Have}" : "Enough",need.Short ? Short : Good);
        state.CustomMinimumSize = new(98,0);
        state.HorizontalAlignment = HorizontalAlignment.Right;
        if (open != null) row.AddChild(FrontierPanel.Button("Guide",false,open));
    }

    internal static void Tile(Control parent,string label,string value,string ink = Paper)
    {
        var card = Card(parent,10);
        card.AddThemeConstantOverride("separation",2);
        Text(card,label,Soft,16);
        Text(card,value,ink,21,true);
    }
}
