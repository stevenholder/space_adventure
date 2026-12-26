using Godot;
using SpaceAdventure.Net;
using System;
using System.Collections.Generic;
using System.Linq;

namespace SpaceAdventure.Game.UI;

// Both worlds provide a character snapshot and their own command handlers.
// The training station never receives a public inventory command sender.
public sealed partial class EquipmentLocker
{
    public readonly PanelContainer Root = new();
    public bool Inspecting { get; private set; }
    public Button EquipButton { get; private set; }
    public ItemSlot PistolSlot { get; private set; }
    public System.Action Close, Craft, Stats, Vehicles, Handbook;
    public System.Action Skills;
    public bool InSkills => InSection && sectionName == "Skills & unlocks";
    private bool Hub => !Training && !Paired && Chest == null && Sell == null;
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
    public bool Paired;
    public LootView Loot;
    private ItemStack selected;
    private string source = "";
    private ItemSlot focus;
    private VBoxContainer details;
    private const string Gold = FrontierPanel.Gold, Mint = FrontierPanel.Cyan, Ivory = FrontierPanel.White, Dust = FrontierPanel.Muted;
    private static readonly string[] Slots = { "head","chest","under","hands","feet","back","legs","accessory1","accessory2","tool","gadget","mod","primary","melee" };
    private bool Training => Recipe != null;
    public HotbarView Hotbar;
    public Func<string> PilotName;
    private string Pilot => PilotName?.Invoke() ?? (string.IsNullOrEmpty(ch.Name) ? "Colonist" : ch.Name);
    private string Kit => $"KIT    {Slots.Count(s => ch.Worn(s) != "")} / {Slots.Length}";
    public EquipmentLocker(Node parent, Character pilot, Icons art, AssetRegistry registry)
    {
        ch = pilot;
        icons = art;
        assets = registry;
        parent.AddChild(Root);
        GameUI.FitPanel(Root,()=>Paired,true);
        Root.AddThemeStyleboxOverride("panel",new StyleBoxEmpty());
    }

    private static T Add<T>(Node parent, T node, bool grow = false) where T : Control
    {
        if (grow) node.SizeFlagsHorizontal = node.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
        parent.AddChild(node);
        return node;
    }

    private static VBoxContainer Panel(Node parent, int pad = 17, bool grow = false, string bg = "091c2af5", string border = "456475")
    {
        var p = Add(parent,new PanelContainer(),grow);
        p.AddThemeStyleboxOverride("panel",FrontierPanel.Surface(bg,border,pad));
        return Add(p,Styles.Column(12));
    }

    private static Label Text(Node parent, string value, int size = 19, string color = Ivory, bool grow = false)
    {
        var label = Add(parent,new Label { Text = value, VerticalAlignment = VerticalAlignment.Center });
        label.AddThemeColorOverride("font_color",new Color(color));
        GameUI.FontSize(label,size);
        if (size >= 24) label.AddThemeConstantOverride("outline_size",1);
        if (grow) { Styles.Grow(label); label.ClipText = true; }
        return label;
    }

    private static Button Button(Node parent, string text, System.Action pressed, bool active = false) =>
        Add(parent, FrontierPanel.Button(text, active, pressed));

    private static HBoxContainer Heading(Node parent, string title, string note = "")
    {
        var row = Add(parent,Styles.Row(12));
        Text(row,title,26,Ivory,true);
        if (note != "") Text(row,note,17,Mint);
        Add(parent,new ColorRect { Color = new Color("385363"), CustomMinimumSize = new(0,1) });
        return row;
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
        foreach (Node old in Root.GetChildren()) { Root.RemoveChild(old); old.QueueFree(); }
        EquipButton = null;
        focus = PistolSlot = null;
        selected = null;
        source = "";
        details = null;

        if (Hub) { HubView(); return; }
        bool wide = section != null || Chest != null;
        int span = wide || Paired ? BackpackLayout.Width : BackpackLayout.Bag;
        BackpackLayout.Place(Root, -span / 2, wide ? span : BackpackLayout.Bag);
        var split = Add(Root,Styles.Row(BackpackLayout.Gap));
        var body = Add(split,Styles.Column(10));
        body.CustomMinimumSize = new(BackpackLayout.Bag,0);
        var top = Add(Panel(body,10,false,"081925fc"),Styles.Row(12));
        Text(top,Inspecting ? "  C H A R A C T E R" : "  I N V E N T O R Y",17,Gold,true);
        if (!Training) Text(top,$"{ch.Credits:N0} CR",18,Mint);
        Button(top,"Close   ×",Close);

        var main = Add(body,Styles.Row(12),true);
        var bag = GradeRules.BagShown(ch);
        if (Inspecting) Inspect(main);
        else
        {
            CharacterPanel(main);
            Backpack(main,bag);
        }
        if (section != null)
        {
            var card=Panel(split,18,true);
            var header=Heading(card,sectionName);
            Button(header,"Back",()=>Show(false));
            var scroll=Add(card,new ScrollContainer(),true);
            scroll.HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled;
            var content=Add(scroll,Styles.Column(8),true);
            section(content);
            if (sectionName == "Character stats") foreach (var label in AssetRegistry.Descendants<Label>(content))
            {
                label.RemoveThemeFontOverride("font");
                label.AddThemeFontSizeOverride("font_size",Math.Max(18,label.GetThemeFontSize("font_size")));
            }
        }
        else if (Chest != null) Storage(Panel(split,17,true));
        var foot = Add(Panel(body,10,false,"081925f7"),Styles.Row(12));
        string hint = Inspecting ? "Drag to rotate    /    Hover for details    /    Right-click to unequip" :
            Sell != null ? "Right-click to sell one    /    Shift + right-click to sell stack" :
            Chest != null ? "Right-click to transfer    /    Hover for details" :
            Training && Paired ? "Hover for details    /    Open your backpack separately to equip" :
            Training ? "Right-click to equip    /    Drag to Primary" :
            "Hover for details    /    Right-click to use or equip    /    Ctrl + right-click to drop";
        Text(foot,hint,16,Dust,true);
        Text(foot,Inspecting || InSection ? "[ Esc ]   Back" : "[ Esc ]   Close",16);
    }

    private void Model(Node parent, int width, int height)
    {
        var doll = new Doll(assets,width,height);
        Add(parent,doll.View,true);
        doll.Ensure(ch,Slots.Take(7));
    }

    private void CharacterPanel(Node main)
    {
        var left = Panel(main);
        left.CustomMinimumSize = new(350,0);
        Heading(left,Pilot,Kit);
        var row = Add(left,Styles.Row(4),true);
        var a = Add(row,Styles.Column(12));
        a.Alignment = BoxContainer.AlignmentMode.Center;
        Text(a,"ARMOR",15,Dust);
        foreach (var slot in Slots.Take(5)) Worn(a,slot);
        Model(row,188,364);
        var b = Add(row,Styles.Column(12));
        b.Alignment = BoxContainer.AlignmentMode.Center;
        Text(b,"GEAR",15,Dust);
        foreach (var slot in Slots.Skip(5).Take(4)) Worn(b,slot);
        var inspect = Add(left,Styles.Row());
        Text(inspect,"Drag to rotate",17,Dust,true);
        if (!Paired && !InSection && Chest == null) Button(inspect,"Inspect outfit",() => Show(true));
        Text(left,"UTILITY    /    WEAPON MOUNTS",17,Dust);
        var mounts = Add(left,Styles.Row(8));
        foreach (var slot in Slots.Skip(9)) Worn(mounts,slot);
    }

    private void Inspect(Node main)
    {
        var panel = Panel(main,17,true,"123044f3");
        var header = Heading(panel,Pilot,Kit);
        Button(header,"Backpack",() => Show(false));
        var row = Add(panel,Styles.Row(24),true);
        row.Alignment = BoxContainer.AlignmentMode.Center;
        var armor = Add(row,Styles.Column(12));
        armor.Alignment = BoxContainer.AlignmentMode.Center;
        Text(armor,"ARMOR",16,Dust);
        foreach (var slot in Slots.Take(5)) Worn(armor,slot);
        Model(row,370,540);
        var gear = Add(row,Styles.Column(12));
        gear.Alignment = BoxContainer.AlignmentMode.Center;
        Text(gear,"GEAR",16,Dust);
        foreach (var slot in Slots.Skip(5).Take(4)) Worn(gear,slot);
        var mounts = Add(row,Styles.Column(12));
        mounts.Alignment = BoxContainer.AlignmentMode.Center;
        Text(mounts,"UTILITY",16,Dust);
        foreach (var slot in Slots.Skip(9)) Worn(mounts,slot);
    }

    private void Worn(Node parent,string slot)
    {
        ch.EquippedInst.TryGetValue(slot,out var st);
        if (st == null && ch.Worn(slot) != "") st = new ItemStack { item = ch.Worn(slot), qty = 1 };
        Cell(parent,st,62,slot);
    }

    private void Cell(Node parent,ItemStack st,int size,string slot = "",bool storage = false)
    {
        var cell = new ItemSlot { Defs = ch.Defs, Icons = icons, SlotName = slot, CellSize = size, Locker = true, Training = Training };
        cell.Set(st);
        if (slot == "" && !storage) cell.LootDestination = Loot;
        if (Training && Paired)
        {
            cell.Static = true;
            Add(parent,cell);
            return;
        }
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
        if (Sell != null && slot == "" && st != null)
            cell.Hint = ch.Defs.SellPrice(st.item)>0 ? $"Sell for {ch.Defs.SellPrice(st.item)} CR each   •   Right-click to sell" : "Not accepted by this merchant";
        if (Training && slot == "primary" && st == null && ch.Count(Recipe.Output.Item) > 0) cell.Highlight(true);
        if (st == null) return;
        string location = storage ? "storage" : slot;
        cell.OnAlt = () => {
            if (location == "" && Chest == null && Godot.Input.IsKeyPressed(Key.Ctrl) && Drop != null) Drop(st);
            else Activate(st,location);
        };
        cell.GuiInput += e => {
            if (e is InputEventMouseButton { Pressed:true, ButtonIndex:MouseButton.Left })
            {
                remembered = KeyOf(st);
                rememberedSlot = location;
                Select(cell,st,location);
            }
        };
        if (slot == "" && !storage && Training && st.item == Recipe.Output.Item) PistolSlot = cell;
        if (selected == null || (source != "" && slot == "" && !storage && (!Hub || KeyOf(selected) != remembered)) ||
            (Hub && KeyOf(st) == remembered && location == rememberedSlot)) Select(cell,st,location);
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
        var col = Panel(main,14,true);
        var gear = ch.Gear;
        var header = Heading(col,"Backpack");
        double kg = Training ? ch.Inventory?.Sum(s => (ch.Defs.Item(s.item)?.Weight ?? 0)*s.qty) ?? 0 : gear.Kg;
        var meter = Add(header,new ProgressBar { ShowPercentage = false, CustomMinimumSize = new(164,9),
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter, MaxValue = gear.Cap > 0 ? gear.Cap : Character.InventorySlots,
            Value = gear.Cap > 0 ? kg : ch.UsedSlots });
        meter.AddThemeStyleboxOverride("background",FrontierPanel.Surface("314e61","314e61",0));
        meter.AddThemeStyleboxOverride("fill",FrontierPanel.Surface(Mint,Mint,0));
        Text(header,gear.Cap > 0 ? $"{kg:0.#} / {gear.Cap:0.#} kg" : $"{ch.UsedSlots} / {Character.InventorySlots} slots",18,Dust);
        if (Hub) { Organize(col,bag); return; }
        var center = Add(col,new CenterContainer());
        var pack = Panel(center,13,false,"061420","324d5f");
        var title = Add(pack,Styles.Row());
        Text(title,"SLOTS",16,Mint,true);
        Text(title,$"{bag.Count} / {Character.InventorySlots}",18,Dust);
        Grid(pack,bag,Character.InventorySlots,false);
        var actions = Add(col,Styles.Row(10));
        if (!Paired && Chest == null)
        {
            // They work as tabs: the lit one is the section that is open.
            if (Craft != null) Button(actions,"Craft by hand",Craft,section == null || sectionName == "Craft by hand");
            if (Handbook != null) Button(actions,"Handbook",Handbook,sectionName == "Crafting handbook" && InSection);
            if (Stats != null) Button(actions,"Stats",Stats,InSection && sectionName == "Character stats");
            if (Vehicles != null) Button(actions,"Vehicles",Vehicles,InSection && sectionName == "Your vehicles");
        }
        if (Hotbar != null)
        {
            Text(col,"QUICK SLOTS",15,Mint);
            Hotbar.Dock(Add(col,new CenterContainer()));
        }
        details = Add(col,Styles.Column(8));
        Describe();
        if (Training)
        {
            var guide = Panel(col,15,false,"112e41ee","577789");
            Text(guide,"FIRST STEPS    /    TRAINING",17,Gold);
            Text(guide,Goal,21).AutowrapMode = TextServer.AutowrapMode.WordSmart;
        }
    }

    private void Grid(Node parent,List<ItemStack> stacks,int count,bool storage)
    {
        int size = storage ? 60 : 49;
        var grid = SlotGrid(parent);
        for (int i = 0; i < Math.Max(count,stacks.Count); i++) Cell(grid,i < stacks.Count ? stacks[i] : null,size,"",storage);
    }

    internal static GridContainer SlotGrid(Node parent)
    {
        var grid = Add(parent,new GridContainer { Columns = 10 });
        grid.AddThemeConstantOverride("h_separation",6);
        grid.AddThemeConstantOverride("v_separation",6);
        return grid;
    }

    private void Storage(Node right)
    {
        Heading(right,string.IsNullOrEmpty(Chest.Title) ? (Chest.HoldCap > 0 ? "Cargo" : "Chest") : Chest.Title,Chest.Capacity);
        if (!string.IsNullOrEmpty(Chest.Status)) Text(right,Chest.Status,18,Gold);
        var scroll = Add(right,new ScrollContainer(),true);
        Grid(scroll,Chest.Stacks ?? new(),Chest.TakeOnly ? Math.Max(5,Chest.Stacks?.Count ?? 0) : Chest.Slots,true);
    }

    private void Describe()
    {
        if (details == null) return;
        EquipButton = null;
        foreach (Node node in details.GetChildren()) { details.RemoveChild(node); node.QueueFree(); }
        var st = selected;
        if (st == null) return;
        var def = ch.Defs.Item(st.item);
        var buttons = Add(details,Styles.Row(8));
        Text(buttons,ch.Defs.ItemName(st.Display),Hub ? 22 : 17,Ivory,true);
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
        if (Sell != null && source == "" && ch.Defs.SellPrice(st.item) > 0)
            Button(buttons,"Sell",()=>Sell(st));
        if (Hub) Compare(st,target);
    }
}
