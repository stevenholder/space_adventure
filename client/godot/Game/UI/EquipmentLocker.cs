using Godot;
using SpaceAdventure.Net;
using System;
using System.Collections.Generic;
using System.Linq;

namespace SpaceAdventure.Game.UI;

// Both worlds provide a character snapshot and their own command handlers.
// The training station never receives a public inventory command sender.
public sealed class EquipmentLocker
{
    public readonly PanelContainer Root = new();
    public bool Inspecting { get; private set; }
    public Button EquipButton { get; private set; }
    public ItemSlot PistolSlot { get; private set; }
    public System.Action Close, Craft, Stats;
    public Action<ItemStack> Drop;
    public Action<ItemStack> Sell;
    private Action<VBoxContainer> section;
    private string sectionName;
    public bool InSection => section != null;
    public void ShowSection(string title, Action<VBoxContainer> render)
    {
        Inspecting=false;
        section=render;
        sectionName=title;
        Refresh();
    }
    public Action<ItemStack,string> Equip;
    public Action<string> Remove;
    public Action<ItemStack> Use;
    public RecipeDef Recipe;
    public string Goal;
    public ChestView Chest;

    private readonly Character ch;
    private readonly Icons icons;
    private readonly AssetRegistry assets;
    private int density = 1;
    private bool hidden;
    private ItemStack selected;
    private string source = "";
    private ItemSlot focus;
    private VBoxContainer details;
    private const string Gold = "ffb336", Mint = "85edd6", Ivory = "fff4df", Dust = "d2bfa8";
    private static readonly string[] Slots = { "head","chest","hands","feet","back","legs","accessory1","accessory2","tool","gadget","mod","primary","melee" };
    private bool Training => Recipe != null;
    public HotbarView Hotbar;
    public Func<string> PilotName;
    private string Pilot => PilotName?.Invoke() ?? (string.IsNullOrEmpty(ch.Name) ? "Colonist" : ch.Name);
    private string Kit => $"KIT    {Slots.Count(s => ch.Worn(s) != "")} / {Slots.Length}";
    private const string Settings = "user://locker.cfg";

    public EquipmentLocker(Node parent, Character pilot, Icons art, AssetRegistry registry)
    {
        ch = pilot;
        icons = art;
        assets = registry;
        var cfg = new ConfigFile();
        if (cfg.Load(Settings) == Error.Ok)
        {
            density = Math.Clamp(cfg.GetValue("layout","density",1).AsInt32(),0,2);
            hidden = cfg.GetValue("layout","hidden",false).AsBool();
        }
        parent.AddChild(Root);
        Root.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        Root.AddThemeStyleboxOverride("panel", new StyleBoxEmpty());
        Root.AddChild(new ColorRect { Material = new ShaderMaterial { Shader = new Shader { Code = @"
shader_type canvas_item;
uniform sampler2D scene : hint_screen_texture, filter_linear_mipmap;
void fragment(){
    vec3 world = textureLod(scene, SCREEN_UV, 4.0).rgb;
    COLOR = vec4(world * vec3(.46,.33,.24) + vec3(.105,.065,.045), 1.);
}" } } });
    }

    private void Layout(int mode, bool hide)
    {
        density = mode;
        hidden = hide;
        var cfg = new ConfigFile();
        cfg.SetValue("layout","density",mode);
        cfg.SetValue("layout","hidden",hide);
        cfg.Save(Settings);
        Refresh();
    }

    private static StyleBoxFlat Surface(string fill, string border, int pad)
    {
        var sb = new StyleBoxFlat { BgColor = new Color(fill), BorderColor = new Color(border),
            ContentMarginLeft = pad, ContentMarginRight = pad, ContentMarginBottom = pad, ContentMarginTop = pad };
        sb.SetBorderWidthAll(1);
        sb.SetCornerRadiusAll(pad > 13 ? 13 : 8);
        return sb;
    }

    private static T Add<T>(Node parent, T node, bool grow = false) where T : Control
    {
        if (grow) node.SizeFlagsHorizontal = node.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
        parent.AddChild(node);
        return node;
    }

    private static VBoxContainer Panel(Node parent, int pad = 17, bool grow = false, string bg = "231f1dec", string border = "83705b")
    {
        var p = Add(parent,new PanelContainer(),grow);
        p.AddThemeStyleboxOverride("panel",Surface(bg,border,pad));
        return Add(p,Styles.Column(12));
    }

    private static Label Text(Node parent, string value, int size = 19, string color = Ivory, bool grow = false)
    {
        var label = Add(parent,new Label { Text = value, VerticalAlignment = VerticalAlignment.Center });
        label.AddThemeColorOverride("font_color",new Color(color));
        label.AddThemeFontSizeOverride("font_size",size);
        if (size >= 24) label.AddThemeConstantOverride("outline_size",1);
        if (grow) { Styles.Grow(label); label.ClipText = true; }
        return label;
    }

    private static Button Button(Node parent, string text, System.Action pressed, bool active = false)
    {
        var b = Add(parent,new Button { Text = text, FocusMode = Control.FocusModeEnum.None });
        b.AddThemeFontSizeOverride("font_size",19);
        b.AddThemeStyleboxOverride("normal",Surface(active ? Gold : "302a25",active ? "ffda91" : "73624e",11));
        b.AddThemeStyleboxOverride("hover",Surface("533d26",Gold,11));
        b.AddThemeStyleboxOverride("pressed",Surface("694622",Gold,11));
        b.AddThemeColorOverride("font_color",new Color(active ? "20170c" : Ivory));
        b.Pressed += Styles.Click;
        b.Pressed += pressed;
        return b;
    }

    private static HBoxContainer Heading(Node parent, string title, string note = "")
    {
        var row = Add(parent,Styles.Row(12));
        Text(row,title,29,Ivory,true);
        if (note != "") Text(row,note,18,Dust);
        Add(parent,new ColorRect { Color = new Color("71604e"), CustomMinimumSize = new(0,1) });
        return row;
    }

    private void Icon(Node parent, string item, int size)
    {
        Add(parent,new TextureRect { Texture = icons.Get(item), CustomMinimumSize = new(size,size),
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize, StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered });
    }

    public void Show(bool inspect)
    {
        section=null;
        Inspecting = inspect;
        Refresh();
    }

    public void Refresh()
    {
        Hotbar?.Dock(null);
        if (Root.GetChildCount() > 1) { var old = Root.GetChild(1); Root.RemoveChild(old); old.QueueFree(); }
        EquipButton = null;
        focus = PistolSlot = null;
        selected = null;
        source = "";
        details = null;
        var margin = Add(Root,new MarginContainer());
        foreach (string side in new[]{"left","right","top","bottom"})
            margin.AddThemeConstantOverride("margin_"+side,Inspecting && side is "left" or "right" ? 250 : 26);
        var body = Add(margin,Styles.Column(16));
        var top = Add(Panel(body,12,false,"181515f9"),Styles.Row(12));
        Text(top," S U N W A R D   D I V I D E",18,Gold);
        Text(top,Inspecting ? " /  OUTFIT INSPECTION" : " /  LOCKER",19,Ivory,true);
        if (Inspecting) Button(top,"Done",() => Show(false),true);
        else
        {
            Button(top,"A  ·  Comfortable",() => Layout(0,hidden),density == 0);
            Button(top,"B  ·  Compact",() => Layout(1,hidden),density == 1);
            Button(top,"C  ·  Expanded storage",() => Layout(2,hidden),density == 2);
            Button(top,hidden ? "Show character" : "Hide character",() => Layout(density,!hidden));
            Button(top,"Reset",() => Layout(1,false));
        }
        Button(top,"Close   ×",Close);
        var main = Add(body,Styles.Row(16),true);
        var bag = GradeRules.BagShown(ch);
        if (section != null)
        {
            Backpack(main,bag);
            var card=Panel(main,18,true);
            var header=Heading(card,sectionName);
            Button(header,"Back to gear",()=>Show(false));
            var scroll=Add(card,new ScrollContainer(),true);
            var content=Add(scroll,Styles.Column(8),true);
            section(content);
            foreach (var label in AssetRegistry.Descendants<Label>(content))
            {
                label.RemoveThemeFontOverride("font");
                label.AddThemeFontSizeOverride("font_size",Math.Max(18,label.GetThemeFontSize("font_size")));
            }
        }
        else if (Inspecting) Inspect(main,bag);
        else
        {
            if (!hidden) CharacterPanel(main);
            Backpack(main,bag);
            var right = Panel(main,17,true);
            if (Chest != null) Storage(right);
            else if (Training) Checklist(right);
            else Equipment(right);
            details = Add(right,Styles.Column(14));
            Describe();
        }
        var foot = Add(Panel(body,13,false,"191615f7"),Styles.Row(28));
        Text(foot,$"  [ {Binds.Name(Binds.Of("bags"))} ]   Backpack      [ {Binds.Name(Binds.Of("sheet"))} ]   Inspect",18);
        Text(foot,Inspecting && Training ? Goal : Training ? PistolSlot == null ? "Select an item to see its details" : "Right-click the pistol or drag it to Primary" :
            Sell != null ? "Right-click to sell one    /    Shift + right-click to sell stack" :
            "Drag to equip    /    Right-click for quick action    /    Ctrl + right-click to drop",18,Dust,true);
        Text(foot,Inspecting ? "[ Esc ]   Back  " : "[ Esc ]   Close  ",18);
    }

    private void Model(Node parent, int width, int height)
    {
        var doll = new Doll(assets,width,height);
        Add(parent,doll.View,true);
        doll.Ensure(ch,Slots.Take(6));
    }

    private void CharacterPanel(Node main)
    {
        var left = Panel(main);
        left.CustomMinimumSize = new(396,0);
        Heading(left,Pilot,Kit);
        var row = Add(left,Styles.Row(4),true);
        var a = Add(row,Styles.Column(12));
        a.Alignment = BoxContainer.AlignmentMode.Center;
        Text(a,"ARMOR",15,Dust);
        foreach (var slot in Slots.Take(4)) Worn(a,slot);
        Model(row,220,410);
        var b = Add(row,Styles.Column(12));
        b.Alignment = BoxContainer.AlignmentMode.Center;
        Text(b,"GEAR",15,Dust);
        foreach (var slot in Slots.Skip(4).Take(4)) Worn(b,slot);
        var inspect = Add(left,Styles.Row());
        Text(inspect,"Drag to rotate",17,Dust,true);
        Button(inspect,"Inspect outfit   ↗",() => Show(true));
        Text(left,"UTILITY    /    WEAPON MOUNTS",17,Dust);
        var mounts = Add(left,Styles.Row(8));
        foreach (var slot in Slots.Skip(8)) Worn(mounts,slot);
    }

    private void Inspect(Node main,List<ItemStack> bag)
    {
        var left = Panel(main,17,false,"372b23f3");
        Heading(left,Pilot,Kit);
        Model(left,520,640);
        Text(left,"Drag the character to rotate",18,Dust).HorizontalAlignment = HorizontalAlignment.Center;
        var right = Panel(main,17,true);
        right.AddThemeConstantOverride("separation",3);
        Heading(right,"Outfit");
        foreach (string slot in Slots)
        {
            var row = Add(right,Styles.Row(14));
            var item = ch.Worn(slot);
            Text(row,SlotTitle(slot),18,Dust).CustomMinimumSize = new(146,48);
            if (item != "") Icon(row,item,46);
            Text(row,item == "" ? "Empty" : ch.Defs.ItemName(item),19,item == "" ? "a59582" : Ivory,true);
            var match = bag.FirstOrDefault(s => Defs.SlotAccepts(ch.Defs.SlotOf(s.item),slot));
            if (match != null && (!Training || slot == "primary"))
                Button(row,"Equip " + ch.Defs.ItemName(match.item),() => Equip(match,slot),true);
            if (item != "" && !Training) Button(row,"Unequip",() => Remove(slot));
            Add(right,new ColorRect { Color = new Color("4a3e34"), CustomMinimumSize = new(0,1) });
        }
        if (Stats != null) Button(right,"Character stats",Stats);
    }

    private static string SlotTitle(string slot) => slot switch {
        "accessory1" => "Accessory 1", "accessory2" => "Accessory 2",
        "primary" => "Primary", _ => char.ToUpperInvariant(slot[0]) + slot[1..]
    };

    private void Worn(Node parent,string slot)
    {
        ch.EquippedInst.TryGetValue(slot,out var st);
        if (st == null && ch.Worn(slot) != "") st = new ItemStack { item = ch.Worn(slot), qty = 1 };
        Cell(parent,st,70,slot);
    }

    private void Cell(Node parent,ItemStack st,int size,string slot = "",bool storage = false)
    {
        var cell = new ItemSlot { Defs = ch.Defs, Icons = icons, SlotName = slot, CellSize = size, Locker = true, Training = Training };
        cell.Set(st);
        if (Training && st != null)
        {
            if (slot != "") cell.Hint = "Equipped for range training";
            else if (st.item == Recipe.Output.Item) cell.Hint = "Right-click to equip or drag to Primary";
            else cell.Hint = "Crafting component for the Pocket Pulser";
        }
        if (Chest != null && slot == "")
        {
            cell.Pool = storage ? "chest" : "bag";
            cell.OnDropStack = (id,qty,uid,grade,from) => Chest.Move(storage,new ItemStack { item=id,qty=qty,uid=uid,grade=grade });
        }
        else cell.OnDrop = (id,from,uid) => {
            if (slot == "") { if (!Training && from != "") Remove(from); return; }
            var stack = GradeRules.BagShown(ch).FirstOrDefault(s => s.uid == uid && (s.item == id || s.Display == id));
            if (stack != null) Equip(stack,slot);
        };
        Add(parent,cell);
        if (Training && slot == "primary" && st == null && ch.Count(Recipe.Output.Item) > 0) cell.Highlight(true);
        if (st == null) return;
        string location = storage ? "storage" : slot;
        cell.OnAlt = () => {
            if (location == "" && Chest == null && Godot.Input.IsKeyPressed(Key.Ctrl) && Drop != null) Drop(st);
            else Activate(st,location);
        };
        cell.GuiInput += e => {
            if (e is InputEventMouseButton { Pressed:true, ButtonIndex:MouseButton.Left }) Select(cell,st,location);
        };
        if (slot == "" && !storage && Training && st.item == Recipe.Output.Item) PistolSlot = cell;
        if (selected == null || (source != "" && slot == "" && !storage)) Select(cell,st,location);
    }

    private void Select(ItemSlot cell,ItemStack st,string location)
    {
        focus?.Highlight(false);
        focus = cell;
        focus.Highlight(true);
        selected = st;
        source = location;
        Describe();
    }

    private string Target(ItemStack st)
    {
        string slot = ch.Defs.SlotOf(st.item);
        if (slot == "accessory") return ch.Worn("accessory1") != "" && ch.Worn("accessory2") == "" ? "accessory2" : "accessory1";
        return slot;
    }

    private void Activate(ItemStack st,string location)
    {
        if (location == "storage") Chest.Move(false,st);
        else if (location != "") Remove?.Invoke(location);
        else if (Chest != null) Chest.Move(true,st);
        else if (Sell != null) Sell(st);
        else if (Target(st) != "") Equip(st,Target(st));
        else Use?.Invoke(st);
    }

    private void Backpack(Node main,List<ItemStack> bag)
    {
        var col = Panel(main,17,hidden);
        col.CustomMinimumSize = new(600,0);
        var gear = ch.Gear;
        var header = Heading(col,"Carried");
        double kg = Training ? ch.Inventory?.Sum(s => (ch.Defs.Item(s.item)?.Weight ?? 0)*s.qty) ?? 0 : gear.Kg;
        var meter = Add(header,new ProgressBar { ShowPercentage = false, CustomMinimumSize = new(164,9),
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter, MaxValue = gear.Cap > 0 ? gear.Cap : Character.InventorySlots,
            Value = gear.Cap > 0 ? kg : ch.UsedSlots });
        meter.AddThemeStyleboxOverride("background",Surface("51493f","51493f",0));
        meter.AddThemeStyleboxOverride("fill",Surface(Mint,Mint,0));
        Text(header,gear.Cap > 0 ? $"{kg:0.#} / {gear.Cap:0.#} kg" : $"{ch.UsedSlots} / {Character.InventorySlots} slots",18,Dust);
        var center = Add(col,new CenterContainer());
        var pack = Panel(center,13,false,"1a1716","605141");
        var title = Add(pack,Styles.Row());
        Text(title,"▾   BACKPACK",18,Ivory,true);
        Text(title,$"{bag.Count} / {Character.InventorySlots}",18,Dust);
        Grid(pack,bag,Character.InventorySlots,false);
        var actions = Add(col,Styles.Row(10));
        if (hidden) Button(actions,"Inspect outfit",() => Show(true));
        if (Craft != null) Button(actions,"Craft",Craft);
        if (Stats != null) Button(actions,"Stats",Stats);
        if (Hotbar != null) Hotbar.Dock(Add(col,new CenterContainer()));
        if (Training)
        {
            var guide = Panel(col,15,false,"30261dd9","826342");
            Text(guide,"FIRST STEPS    /    TRAINING",17,Gold);
            Text(guide,Goal,21).AutowrapMode = TextServer.AutowrapMode.WordSmart;
        }
    }

    private void Grid(Node parent,List<ItemStack> stacks,int count,bool storage)
    {
        int cols = density == 2 ? 10 : 5;
        int size = density switch { 0 => 103, 1 => 85, _ => 49 };
        if (storage) { cols = density == 2 ? 10 : 7; size = density == 2 ? 50 : 67; }
        var grid = Add(parent,new GridContainer { Columns = cols });
        grid.AddThemeConstantOverride("h_separation",6);
        grid.AddThemeConstantOverride("v_separation",6);
        for (int i = 0; i < Math.Max(count,stacks.Count); i++) Cell(grid,i < stacks.Count ? stacks[i] : null,size,"",storage);
    }

    private void Storage(Node right)
    {
        Heading(right,string.IsNullOrEmpty(Chest.Title) ? (Chest.HoldCap > 0 ? "Cargo" : "Chest") : Chest.Title,Chest.Capacity);
        if (!string.IsNullOrEmpty(Chest.Status)) Text(right,Chest.Status,18,Gold);
        var scroll = Add(right,new ScrollContainer(),true);
        Grid(scroll,Chest.Stacks ?? new(),Chest.TakeOnly ? Math.Max(5,Chest.Stacks?.Count ?? 0) : Chest.Slots,true);
    }

    private void Equipment(Node right)
    {
        Heading(right,"Equipment",Kit);
        var grid = Add(right,new GridContainer { Columns = 2 });
        grid.AddThemeConstantOverride("h_separation",16);
        foreach (string slot in Slots)
        {
            var row = Add(grid,Styles.Row(8),true);
            Text(row,SlotTitle(slot),17,Dust).CustomMinimumSize = new(116,44);
            var id = ch.Worn(slot);
            Text(row,id == "" ? "—" : ch.Defs.ItemName(id),17,Ivory,true);
        }
    }

    private void Checklist(Node right)
    {
        Heading(right,"Training locker",ch.Primary != "" ? "04    /    RANGE" : "03    /    FABRICATION");
        if (PistolSlot != null || ch.Primary != "")
        {
            var gun = ch.Defs.Item(Recipe.Output.Item)?.Weapon;
            if (gun != null)
            {
                var stats = Panel(right,15,false,"191715","605340");
                Text(stats,"PISTOL    /    BASE STATS",17,Dust);
                var values = Add(stats,Styles.Row(24));
                Text(values,$"{gun.Damage}  damage",21);
                Text(values,$"{gun.Magazine}  rounds",21);
                Text(values,$"{gun.ReloadTime:0.##} s  reload",21);
            }
            return;
        }
        var plan = Panel(right,13,false,"1b1816","635647");
        var row = Add(plan,Styles.Row(20));
        Icon(row,Recipe.Output.Item,126);
        var description = Add(row,Styles.Column(8),true);
        description.Alignment = BoxContainer.AlignmentMode.Center;
        Text(description,Recipe.Name,26);
        Text(description,"PISTOL    /    WORKBENCH",17,Mint);
        foreach (var part in Recipe.Inputs)
        {
            var line = Add(plan,Styles.Row(15));
            int have = ch.Count(part.Item);
            Icon(line,part.Item,54);
            Text(line,ch.Defs.ItemName(part.Item),19,Ivory,true);
            Text(line,$"{have} / {part.Qty}",18,have >= part.Qty ? Mint : Dust);
        }
    }

    private void Describe()
    {
        if (details == null) return;
        foreach (Node node in details.GetChildren()) { details.RemoveChild(node); node.QueueFree(); }
        var card = Panel(details,16,false,"211e1b","73614c");
        var st = selected;
        if (st == null)
        {
            Text(card,Training ? "Your backpack is empty" : "Select an item",23);
            Text(card,Training ? "Parts you salvage will appear here." : "Click a carried or equipped item to see its details.",18,Dust);
            return;
        }
        string name = ch.Defs.ItemName(st.Display);
        var row = Add(card,Styles.Row(18));
        Icon(row,st.Display,Training && st.item == Recipe.Output.Item ? 162 : 86);
        var item = Add(row,Styles.Column(4),true);
        item.Alignment = BoxContainer.AlignmentMode.Center;
        Text(item,name,25,Ivory,true);
        string place = source == "" ? "Backpack" : source == "storage" ? "Locker" : SlotTitle(source);
        var def = ch.Defs.Item(st.item);
        Text(item,$"{place}   /   × {st.qty}   /   {(def?.Weight ?? 0)*st.qty:0.##} kg",18,Dust);
        var buttons = Add(card,Styles.Row(10));
        string target = Target(st);
        if (source == "storage") Button(buttons,"Take",() => Chest.Move(false,st),true);
        else if (source != "") { if (!Training) Button(buttons,"Unequip",() => Remove(source)); }
        else
        {
            if (target != "") EquipButton = Button(buttons,"Equip",() => Equip(st,target),true);
            if (Chest != null && !Chest.TakeOnly) Button(buttons,"Store",() => Chest.Move(true,st));
            if (!Training && (def?.Consumable != null || def?.Kind == "structure"))
                Button(buttons,def.Kind == "structure" ? "Place" : "Use",() => Use(st),true);
        }
        if (target == "") return;
        var preview = Panel(details,14,false,"192824","4f8376");
        Text(preview,"EQUIPMENT PREVIEW",17,Mint);
        Text(preview,source != "" && source != "storage" ? $"{name}   /   Equipped" : $"{name}   →   {SlotTitle(target)}",19);
        if (source == "" && ch.Worn(target) != "") Text(preview,ch.Defs.ItemName(ch.Worn(target)) + " returns to your backpack.",17,Dust);
    }
}
