using Godot;
using SpaceAdventure.Net;
using System;
using System.Collections.Generic;
using System.Linq;

namespace SpaceAdventure.Game.UI;

public sealed partial class EquipmentLocker
{
    public System.Action Queues;
    private string query = "", remembered = "", rememberedSlot = "";
    private int category, order;
    private string comparisonKey;
    private static string KeyOf(ItemStack st) => st.IsInstance ? $"uid:{st.uid}" : GradeRules.Key(st);

    private void HubView()
    {
        const int width = 1330;
        BackpackLayout.Place(Root,-710,width + 90);
        Root.OffsetTop = -443;
        Root.OffsetBottom = 443;
        var split = Add(Root,Styles.Row(4));
        var body = Panel(split,16,true,"091422fd","56738f");
        body.CustomMinimumSize = new(width-32,0);
        var top = Add(body,Styles.Row(16));
        Text(top,"P E R S O N A L",16,Gold);
        Text(top,InSection ? sectionName : Inspecting ? "Inspect outfit" : "Backpack & equipment",28,Ivory,true);
        Text(top,$"{ch.Credits:N0} CR",20,Mint);
        Button(top,"Close   ×",Close);

        var tabs = Add(split,Styles.Column(6));
        Add(tabs,new Control { CustomMinimumSize = new(0,52) });
        void Tab(string title,string icon,System.Action open,bool active)
        {
            if (open == null) return;
            var b = Button(tabs,title,open,active);
            b.TooltipText = title;
            b.Icon = icons?.Get(icon);
            b.IconAlignment = HorizontalAlignment.Center;
            b.VerticalIconAlignment = VerticalAlignment.Top;
            b.ExpandIcon = true;
            b.CustomMinimumSize = new(86,88);
            b.AddThemeFontSizeOverride("font_size",16);
            var skin = FrontierPanel.Surface(active ? Gold : "112b3bfa",active ? Gold : "426072",5);
            skin.CornerRadiusTopRight = skin.CornerRadiusBottomRight = 12;
            b.AddThemeStyleboxOverride("normal",skin);
        }
        Tab("Backpack","pack.scout",()=>Show(false),!InSection && !Inspecting);
        Tab("Outfit","armor.helmet.scout",()=>Show(true),Inspecting);
        Tab("Vehicles","vehicle.rover",Vehicles,InSection && sectionName == "Your vehicles");
        Tab("Skills","mat.crystal",Skills,InSkills);
        Tab("Stats","gadget.scanner",Stats,InSection && sectionName == "Character stats");
        Tab("Craft","structure.bench",Craft,InSection && sectionName == "Craft by hand");
        Tab("Handbook","comp.panel",Handbook,InSection && sectionName == "Crafting handbook");
        Tab("Queues","structure.assembler",Queues,InSection && sectionName == "Production queues");

        if (InSection)
        {
            var scroll = Add(body,new ScrollContainer(),true);
            var page = Add(scroll,Styles.Column(8),true);
            section(page);
            if (sectionName == "Character stats")
                foreach (var label in AssetRegistry.Descendants<Label>(page))
                {
                    label.RemoveThemeFontOverride("font");
                    label.AddThemeFontSizeOverride("font_size",Math.Max(18,label.GetThemeFontSize("font_size")));
                }
        }
        else
        {
            var main = Add(body,Styles.Row(12),true);
            if (Inspecting) Inspect(main);
            else
            {
                CharacterPanel(main);
                Backpack(main,GradeRules.BagShown(ch));
            }
        }
        var footer = Add(body,Styles.Row());
        Text(footer,InSection ? "Choose a tab to switch views" : Inspecting ? "Drag to rotate    /    Right-click to unequip" :
            "Select to compare    /    Right-click to equip or use    /    Drag to gear or quick slots    /    Ctrl + right-click to drop",16,Dust,true);
        Text(footer,InSection || Inspecting ? "Esc    Backpack" : "Esc    Close",16,Mint);
    }

    internal static List<ItemStack> OrganizeBag(Defs defs,List<ItemStack> bag,string query,int category,int order)
    {
        string Name(ItemStack s) => defs.ItemName(s.Display);
        double Mass(ItemStack s) => (defs.Item(s.item)?.Weight ?? 0)*s.qty;
        var items = bag.Where(s => {
            var d = defs.Item(s.item);
            if (!$"{Name(s)} {s.maker} {d?.Kind} {d?.Slot}".Contains(query.Trim(),StringComparison.OrdinalIgnoreCase)) return false;
            return category switch {
                1 => defs.SlotOf(s.item) != "",
                2 => d?.Consumable != null || s.item.StartsWith("ammo."),
                3 => s.item.StartsWith("mat.") || s.item.StartsWith("comp."),
                4 => d?.Kind == "structure",
                5 => s.dur_max > 0 && s.dur < s.dur_max,
                _ => true
            };
        });
        return (order switch {
            1 => items.OrderBy(Name),
            2 => items.OrderByDescending(s=>s.quality).ThenByDescending(s=>GradeRules.Of(defs,s)).ThenBy(Name),
            3 => items.OrderByDescending(s=>s.qty),
            4 => items.OrderByDescending(Mass),
            5 => items.OrderBy(s=>s.dur_max > 0 ? (double)s.dur/s.dur_max : 2),
            _ => items
        }).ToList();
    }

    private void Organize(VBoxContainer col,List<ItemStack> bag)
    {
        col.AddThemeConstantOverride("separation",9);
        var tools = Add(col,Styles.Row(8));
        var search = Add(tools,new LineEdit { Text=query, PlaceholderText="Search item, slot or maker", ClearButtonEnabled=true, MaxLength=48 },true);
        search.SizeFlagsVertical = Control.SizeFlags.Fill;
        var filter = Add(tools,new OptionButton());
        foreach (var s in new[]{"All items","Equipment","Supplies & ammo","Materials & parts","Structures","Needs repair"}) filter.AddItem(s);
        filter.Selected = category;
        var sort = Add(tools,new OptionButton());
        foreach (Control field in new Control[]{search,filter,sort})
        {
            field.CustomMinimumSize = new(0,42);
            field.AddThemeFontSizeOverride("font_size",17);
            field.AddThemeStyleboxOverride("normal",FrontierPanel.Surface("102b3c","38596d",9));
        }
        foreach (var s in new[]{"Bag order","Name","Best quality / grade","Quantity","Heaviest stack","Most worn"}) sort.AddItem(s);
        sort.Selected = order;
        var info = Add(col,Styles.Row());
        var count = Text(info,"",16,Mint,true);
        Text(info,$"{ch.UsedSlots} / {Character.InventorySlots} slots",16,Dust);
        var center = Add(col,new CenterContainer());
        var grid = SlotGrid(center);
        var quick = Add(col,Styles.Row(12));
        Text(quick,"QUICK SLOTS",15,Mint);
        Hotbar?.Dock(Add(quick,new CenterContainer()));
        details = Panel(col,12,true,"102b3c","38596d");
        details.AddThemeConstantOverride("separation",6);

        void UpdateGrid()
        {
            var visible = OrganizeBag(ch.Defs,bag,query,category,order);
            count.Text = visible.Count == 0 ? (bag.Count == 0 ? "Your backpack is empty" : "No matches    /    Clear the search or change the filter") :
                $"{visible.Count} of {bag.Count} stacks";
            if (focus != null && source == "")
            {
                focus = null;
                selected = null;
            }
            foreach (Node old in grid.GetChildren()) { grid.RemoveChild(old); old.QueueFree(); }
            for (int i=0; i<Math.Max(Character.InventorySlots,visible.Count); i++)
                Cell(grid,i<visible.Count ? visible[i] : null,73);
            Describe();
        }
        search.TextChanged += value => { query=value; UpdateGrid(); };
        search.TextSubmitted += _ => search.ReleaseFocus();
        filter.ItemSelected += i => { category=(int)i; UpdateGrid(); };
        sort.ItemSelected += i => { order=(int)i; UpdateGrid(); };
        UpdateGrid();
    }

    private void Compare(ItemStack st,string target)
    {
        var def = ch.Defs.Item(st.item);
        if (def == null) return;
        var pinned = comparisonKey == null ? null : GradeRules.BagShown(ch).Find(s=>KeyOf(s)==comparisonKey);
        if (pinned == null) comparisonKey = null;
        bool usePin = pinned != null && KeyOf(st) != comparisonKey && def.Slot == ch.Defs.SlotOf(pinned.item);
        var other = usePin ? pinned : source == "" && target != "" ? ch.EquippedInst.GetValueOrDefault(target) : null;
        var worn = other == null ? null : ch.Defs.Item(other.item);
        string slot = source != "" ? $"Equipped  /  {source}" : target == "" ? def.Kind : $"Fits  /  {target}";
        var context = Add(details,Styles.Row());
        Text(context,slot.ToUpperInvariant(),15,Gold);
        Text(context,$"{ch.Defs.ItemRarity(st.item)}    ·    {def.Weight*st.qty:0.##} kg" +
            (string.IsNullOrEmpty(st.maker) ? "" : $"    ·    Made by {st.maker}"),16,Dust,true);
        if (other != null)
        {
            string basis = usePin ? "pinned" : "equipped";
            Text(details,$"Compared with   /   {ch.Defs.ItemName(other.Display)}   ·   {basis}",17,Mint,true).SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        }

        var row = Add(details,Styles.Row(6));
        void Metric(string label,double value,double? before = null,bool lower = false,string suffix = "")
        {
            var box = Panel(row,10,true,"081c2a","294656");
            box.AddThemeConstantOverride("separation",4);
            Text(box,label,16,Dust);
            Text(box,$"{value:0.##}{suffix}",23);
            if (before is double previous)
            {
                double delta = Math.Round(value-previous,2);
                Text(box,$"{previous:0.##}  /  {delta:+0.##;-0.##;equal}",15,
                    delta == 0 ? Dust : (delta > 0) != lower ? "91e9ba" : "ff9e91");
            }
        }
        if (st.quality > 0) Metric("Quality",st.quality,other?.quality);
        if (st.dur_max > 0) Metric("Condition",Math.Round(100d*st.dur/st.dur_max),
            other?.dur_max > 0 ? Math.Round(100d*other.dur/other.dur_max) : null,false,"%");
        if (def.Weapon != null)
        {
            var w = ch.Fold(st,true) ?? def.Weapon;
            var old = ch.Fold(other,true) ?? worn?.Weapon;
            Metric("Damage",w.Damage,old?.Damage);
            Metric("Magazine",w.Magazine,old?.Magazine);
            Metric("Range",w.MaxRange,old?.MaxRange,false," m");
            if (w.FireInterval > 0) Metric("RPM",Math.Round(60/w.FireInterval),
                old?.FireInterval > 0 ? Math.Round(60/old.FireInterval) : null);
        }
        if (def.Armor != null) Metric("Armor class",def.Armor.Class*ArmorRules.Scale(st),worn?.Armor?.Class*ArmorRules.Scale(other));
        if (def.Melee is {} m)
        {
            Metric("Damage",m.Damage,worn?.Melee?.Damage);
            Metric("Reach",m.Range,worn?.Melee?.Range,false," m");
            Metric("Swing",m.Interval,worn?.Melee?.Interval,true," s");
        }
        if (def.Carry > 0) Metric("Capacity",def.Carry,worn?.Carry,false," kg");
        if (def.GatherMult > 0) Metric("Gather time",def.GatherMult,worn?.GatherMult,true,"×");
        if (def.Mod is {} mod)
        {
            Metric("Damage bonus",mod.Damage,worn?.Mod?.Damage);
            Metric("Magazine bonus",mod.Magazine,worn?.Mod?.Magazine);
            Metric("Range bonus",mod.MaxRange,worn?.Mod?.MaxRange,false," m");
        }
        int grade = GradeRules.Of(ch.Defs,st);
        if (grade > 0) Metric("Grade",grade,null,false," / 5");
        if (!st.IsInstance) Metric("Quantity",st.qty);
        if (def.Weapon == null) Metric("Unit weight",def.Weight,worn?.Weight,true," kg");
        string note = st.quality > 0 ? $"{Defs.QualityTier(st.quality)} quality    ·    Durability {st.dur} / {st.dur_max}" : def.Desc;
        if (def.Weapon != null) note += "    ·    Includes ammo and fitted mods";
        if (other != null) note += usePin ? "    ·    Pinned value / change" : "    ·    Equipped value / change";
        if (!string.IsNullOrEmpty(note))
        {
            var line = Text(details,note,16,Dust);
            line.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        }
        if (pinned != null || (source == "" && target != ""))
        {
            var actions = Add(details,Styles.Row(10));
            if (pinned != null)
            {
                Button(actions,"Clear pin",()=> { comparisonKey=null; Describe(); });
                Text(actions,$"Pinned   /   {ch.Defs.ItemName(pinned.Display)}    ·    Select another {ch.Defs.SlotOf(pinned.item)} item",16,Gold,true);
            }
            else
            {
                Button(actions,"Pin comparison",()=> { comparisonKey=KeyOf(st); Describe(); });
                Text(actions,"Pin this item to compare two pieces of gear for the same slot.",16,Dust,true);
            }
        }
    }
}
