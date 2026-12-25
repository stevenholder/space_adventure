using System;
using Godot;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

// A preview never reserves a drop. The server checks reach and the selected row on every take.
public sealed class LootView : ModalView
{
    private readonly Character player;
    private readonly Icons icons;
    private readonly Func<ushort> next;
    private readonly Action<byte[]> send;
    private ItemStack[] rows = Array.Empty<ItemStack>();
    private string status = "";
    private ushort? pending;
    public uint Target { get; private set; }
    public bool Waiting => pending != null;

    public LootView(Control root, Character player, Icons icons, Func<ushort> next, Action<byte[]> send)
        : base(root, "Loot", 826, category: "F I E L D    /    RECOVERY")
    {
        this.player = player;
        this.icons = icons;
        this.next = next;
        this.send = send;
    }

    public void Inspect(uint id, bool corpse)
    {
        Target = id;
        rows = Array.Empty<ItemStack>();
        status = "";
        SetTitle(corpse ? "Loot body" : "Ground items");
        Show(true);
        Request("view");
    }

    public override void Show(bool on)
    {
        if (!on) { pending = null; Target = 0; }
        base.Show(on);
    }

    private void Request(string action, int slot = -1)
    {
        if (!Open || Waiting) return;
        var seq = next();
        pending = seq;
        string body = slot < 0 ? JsonConvert.SerializeObject(new { target = Target, action })
            : JsonConvert.SerializeObject(new { target = Target, action, slot, item = rows[slot].item });
        send(Encode.Cmd(seq, Op.Loot, body));
        Rebuild();
    }

    public void Receive(CmdResult result, string message)
    {
        if (!Open || result.Seq != pending) return;
        pending = null;
        if (!result.Ok)
        {
            string why = Refusals.CodeOf(result.Body);
            if (why == "gone" || why == "out_of_range") { Show(false); return; }
            if (why == "changed") { status = "Contents changed. Choose again."; Request("view"); return; }
            status = message;
        }
        else
        {
            var data = JObject.Parse(result.Body);
            rows = data["contents"]?.ToObject<ItemStack[]>() ?? Array.Empty<ItemStack>();
            if (rows.Length == 0) { Show(false); return; }
            if (!string.IsNullOrEmpty(message)) status = message;
        }
        Rebuild();
    }

    // Also used by the scripted playtest driver when it explicitly requests all drops.
    internal void TakeStack(int slot)
    {
        if (slot >= 0 && slot < rows.Length) Request("take", slot);
    }

    public void TakeAll() => Request("all");

    protected override void Fill(VBoxContainer body)
    {
        var head = Styles.Row(10);
        head.AddChild(Styles.Grow(FrontierPanel.Label("Drag to your backpack or right-click to take a stack.", 17, Styles.Cream)));
        var take = FrontierPanel.Button("Take all", true, TakeAll);
        take.Disabled = Waiting || rows.Length == 0;
        head.AddChild(take);
        body.AddChild(head);

        var frame = new PanelContainer();
        frame.AddThemeStyleboxOverride("panel", FrontierPanel.Surface("061420","324d5f",13));
        body.AddChild(frame);
        var pack = Styles.Column(10);
        frame.AddChild(pack);
        var title = Styles.Row();
        title.AddChild(Styles.Grow(FrontierPanel.Label("CONTENTS",16,new Color(FrontierPanel.Cyan))));
        double weight = 0;
        foreach (var stack in rows) weight += (player.Defs.Item(stack.item)?.Weight ?? 0) * stack.qty;
        title.AddChild(FrontierPanel.Label($"{rows.Length} {(rows.Length == 1 ? "stack" : "stacks")}    /    {weight:0.##} kg",17,Styles.Dust));
        pack.AddChild(title);
        var scroll = new ScrollContainer { CustomMinimumSize = new(0,Math.Clamp((rows.Length+9)/10,2,6)*75),
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        pack.AddChild(scroll);
        var grid = EquipmentLocker.SlotGrid(scroll);
        for (int i = 0; i < Math.Max(20, (rows.Length+9)/10*10); i++)
        {
            var cell = new ItemSlot { Defs = player.Defs, Icons = icons, Locker = true, CellSize = 69,
                Static = Waiting || i >= rows.Length, LootSource = this, Hint = "Drag to backpack or right-click to take" };
            if (i < rows.Length)
            {
                int slot = i;
                cell.Set(rows[i]);
                cell.OnAlt = () => TakeStack(slot);
            }
            grid.AddChild(cell);
        }
        body.AddChild(FrontierPanel.Label(Waiting ? "Checking contents…" : status, 16, Styles.Amber));
    }
}
