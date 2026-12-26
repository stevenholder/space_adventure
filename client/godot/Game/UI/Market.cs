using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using Newtonsoft.Json;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

// One outstanding request per view. A confirmation always names the immutable
// lot the player reviewed, never a row number from a changing order book.
internal sealed partial class MarketView : ModalView
{
    internal sealed class Lot
    {
        public string id = "", seller = "", port = "";
        public long price = 0;
        public bool mine = false, sold = false, bid = false;
        public ItemStack stack = new();
        public long Total => price * stack.qty;
    }

    private sealed class Page
    {
        public Lot[] lots = Array.Empty<Lot>(), fleet = Array.Empty<Lot>();
        public bool more = false;
        public string reason = "";
        public Dictionary<string,Stats> stats = new();
        public Sale[] sales = Array.Empty<Sale>();
    }

    private readonly Character player;
    private readonly Interaction interaction;
    private readonly Icons icons;
    private readonly Func<ushort> next;
    private readonly Action<byte[]> send;
    private Defs Data => player.Defs;
    private static readonly Color Ink = new(FrontierPanel.White), Ice = new(FrontierPanel.Cyan);
    private readonly string[] sorts = { "Unit price", "Lot total", "Quality", "Newest" };
    private readonly string[] keys = { "unit", "total", "quality", "latest" };
    private Page data = new();
    private Lot selected;
    private Lot[] comparisons = Array.Empty<Lot>();
    private string product = "";
    private string tab = "Browse", term = "", filter = "", status = "", pending = "", confirm = "";
    private bool affordable;
    private int page, sort;
    private ushort sequence;
    private string quantity = "1", asking = "";
    internal bool Preview { get; private set; }

    internal MarketView(Control root,Character character,Interaction interact,Icons assets,Func<ushort> nextSeq,Action<byte[]> dispatch)
        : base(root,"Player marketplace",1320,.075f,category:"T R A D E    /    LOCAL EXCHANGE")
    {
        player = character;
        interaction = interact;
        icons = assets;
        next = nextSeq;
        send = dispatch;
    }

    internal void Enter()
    {
        Preview = false;
        selected = null;
        pending = "";
        data = new();
        Show(true);
        Change("Demand");
    }

    private void Change(string mode)
    {
        tab = mode;
        focusItem = "";
        craftable = false;
        sort = 0;
        product = term = filter = status = "";
        selected = null;
        affordable = false;
        page = 0;
        Reload();
    }

    private void Request(string action,object body)
    {
        if (Preview || pending != "") return;
        pending = action;
        sequence = next();
        send(Encode.Cmd(sequence,Op.Market,JsonConvert.SerializeObject(body)));
        Rebuild();
    }

    private void Reload()
    {
        selected = null;
        delivery = null;
        composing = showSales = false;
        confirm = "";
        if (Preview) { Rebuild(); return; }
        Request("browse",new { npc = interaction.ShopNpc, action = "browse", search = term.Trim(), kind = filter,
            mine = tab == "My trades", bids = tab == "Buy orders", product, affordable, page = tab == "Demand" ? 0 : page, sort = keys[sort] });
    }

    internal void Result(CmdResult r)
    {
        if (r.Ok) player.OnWallet(r.Body);
        if (r.Seq != sequence || pending == "") return;
        string action = pending;
        pending = confirm = "";
        if (!Open) return;
        var reply = string.IsNullOrWhiteSpace(r.Body) ? new Page() : JsonConvert.DeserializeObject<Page>(r.Body) ?? new Page();
        if (!r.Ok)
        {
            status = reply.reason switch {
                "wrong_goods" => "Check the requested quality, grade and condition.",
                "bad_qty" => "Request one stack or one instance per order.",
                "bad_price" => "Check the unit price and total.",
                "lot_unavailable" => "This listing changed. Refresh to see current offers.",
                "no_space" => "Make room in your bag first.",
                "not_enough_credits" => "You need enough credits for the whole lot.",
                "account_required" => "Sign in with a persistent character to trade.",
                "out_of_range" => "Move closer and face the shopkeeper.",
                "equipped" => "Unequip the item before listing it.",
                "vehicle_unavailable" => "Empty the hold and store the vehicle at a port first.",
                "too_many" => "Free a vehicle slot first.",
                "credit_limit" => "Spend some credits before collecting this payment.",
                "not_owned" => "Your inventory changed. Refresh to choose another stack.",
                _ => "Trade unavailable. Refresh and try again."
            };
            if (action == "browse") data = new();
            if (action == "compare") selected = null;
            Rebuild();
            return;
        }
        if (action == "history")
        {
            data.sales = reply.sales;
            showSales = true;
            Rebuild();
            return;
        }
        if (action == "compare")
        {
            data.stats = reply.stats;
            comparisons = reply.lots;
            Rebuild();
            return;
        }
        if (action == "browse")
        {
            data = reply;
            if (tab != "Sell") selected = data.lots.FirstOrDefault();
            Rebuild();
            return;
        }
        if (action is "list" or "order") { tab = "My trades"; product = filter = term = ""; affordable = false; }
        status = action switch {
            "order" => "Buy order funded. Collect your delivery here when it arrives.",
            "refund" => "Order cancelled. Your credits were returned.",
            "fill" => "Delivered. Payment added to your wallet.",
            "collect" => "Order collected. Check your bag or storage port.",
            "list" => "Listed. Collect your credits here once it sells.",
            "claim" => "Payment added to your wallet.",
            "cancel" => "Listing removed. Your property was returned.",
            _ => "Purchased. Check your bag or the vehicle's storage port."
        };
        page = 0;
        Reload();
    }

    private void Submit(string action)
    {
        if (selected == null) return;
        if (confirm != action) { confirm = action; Rebuild(); return; }
        var st = selected.stack;
        if (action == "list")
        {
            if (!Quote(out int qty,out long price)) return;
            Request(action,new { npc = interaction.ShopNpc, action, item = st.item, st.uid, st.grade,
                vehicle = selected.id, qty, price });
        }
        else if (action == "fill" && delivery != null)
            Request(action,new { npc = interaction.ShopNpc, action, selected.id, selected.price, st.item, st.qty,
                delivery.stack.uid, delivery.stack.grade, vehicle = delivery.id });
        else Request(action,new { npc = interaction.ShopNpc, action, selected.id, selected.price });
    }

    private bool Quote(out int qty,out long price)
    {
        int.TryParse(quantity,out qty);
        long.TryParse(asking,out price);
        return qty > 0 && qty <= selected.stack.qty && price is > 0 and <= 1000000000 && qty*price <= int.MaxValue;
    }

    private string Name(Lot lot) => Data.ItemName(lot.stack.Display);
    private string Quality(ItemStack st) => st.IsInstance ? $"{st.quality}  {Defs.QualityTier(st.quality)}" :
        Data.Vehicle(st.item) != null ? $"{st.dur}/{st.dur_max} HP" :
        Data.Item(st.item)?.Graded == true ? $"Grade {Math.Max(1,st.grade)} / 5" : "Standard";

    private List<Lot> Stock()
    {
        var bag = (player.Inventory ?? Array.Empty<ItemStack>()).Where(st =>
            st.item != "undersuit.standard" && st.item != "bag.body" && !st.item.StartsWith("freight.") &&
            string.IsNullOrEmpty(player.SlotHolding(st))).Select(st => new Lot { stack = st });
        return bag.Concat(data.fleet).Where(l => Name(l).Contains(term.Trim(),StringComparison.OrdinalIgnoreCase))
            .OrderBy(Name).ToList();
    }

    private static Button Button(Node parent,string text,bool active,System.Action click,bool disabled = false)
    {
        var b = FrontierPanel.Button(text,active,click);
        b.Disabled = disabled;
        parent.AddChild(b);
        return b;
    }

    private static Label Text(Node parent,string value,Color color,int size = 16,int width = 0)
    {
        var l = FrontierPanel.Label(value,size,color);
        if (width > 0) { l.CustomMinimumSize = new(width,0); l.ClipText = true; l.TooltipText = value; }
        parent.AddChild(l);
        return l;
    }

    private static void Note(Node parent,string value,Color color)
    {
        Text(parent,value,color,17).AutowrapMode = TextServer.AutowrapMode.WordSmart;
    }

    protected override void Fill(VBoxContainer body)
    {
        bool wait = pending != "", selling = tab == "Sell";
        var nav = Styles.Row(8);
        body.AddChild(nav);
        foreach (var mode in new[]{"Demand","Buy orders","Browse","Sell","My trades"})
            Button(nav,mode,mode == tab,() => Change(mode),wait);
        nav.AddChild(Styles.Grow(new Control()));
        Text(nav,$"{Math.Max(0,player.Credits):N0} CR",Styles.Amber,21);
        Button(nav,"Refresh",false,() => { status = ""; Reload(); },wait);
        Button(nav,"Back to shop",false,() => Show(false));
        if (tab == "Demand")
        {
            if (wait) Note(body,"Loading local market…",Ice);
            else DrawDemand(body);
            return;
        }
        var find = Styles.Row(8);
        body.AddChild(find);
        var search = new LineEdit { Text = term, PlaceholderText = selling ? "Search your bag and stored fleet" : "Search item, maker, seller or attachment", MaxLength = 48, Editable = !wait };
        find.AddChild(Styles.Grow(search));
        void Search() { if (pending != "") return; page = 0; status = ""; Reload(); }
        search.TextChanged += value => { term = value; product = ""; };
        search.TextSubmitted += _ => Search();
        Button(find,"Search",false,Search,wait);
        if (!selling)
        {
            var order = new OptionButton { CustomMinimumSize = new(172,0), Disabled = wait };
            foreach (var label in tab == "Buy orders" ? new[]{"Highest bid","Largest payout","Lowest minimum","Newest"} : sorts) order.AddItem(label);
            order.Selected = sort;
            order.ItemSelected += i => { sort = (int)i; Search(); };
            find.AddChild(order);
            if (tab == "Browse") Button(find,"Affordable only",affordable,() => { affordable = !affordable; Search(); },wait);
        }
        if (tab == "Buy orders") Button(find,"New order",true,() => Change("Demand"),wait);
        Button(find,"Reset",false,() => { sort = 0; Change(tab); },wait);
        if (!selling)
        {
            var categories = Styles.Row(7);
            body.AddChild(categories);
            foreach (var (id,name) in new[]{("","All goods"),("weapon","Weapons"),("armor","Armor"),("ammo","Ammo"),
                ("material","Materials & parts"),("vehicle","Vehicles & ships"),("structure","Structures")})
                Button(categories,name,filter == id,() => { filter = id; product = ""; Search(); },wait);
        }
        if (wait) { Note(body,pending == "browse" ? "Checking local offers…" : "Completing trade…",Ice); return; }
        if (status != "") Note(body,status,Styles.Amber);
        var area = Styles.Row(24);
        body.AddChild(area);
        var list = Styles.Column(5);
        list.CustomMinimumSize = new(814,0);
        area.AddChild(list);
        var detail = Styles.Column(8);
        area.AddChild(Styles.Grow(detail));
        var stock = selling ? Stock() : data.lots.ToList();
        bool more = selling ? stock.Count > (page+1)*8 : data.more;
        if (selling) stock = stock.Skip(page*8).Take(8).ToList();
        var head = Styles.Row(8);
        list.AddChild(head);
        Text(head,selling ? "AVAILABLE TO LIST" : "ITEM",Ice,15,319);
        Text(head,tab == "Buy orders" ? "MINIMUM" : "QUALITY",Ice,15,149);
        Text(head,"QTY",Ice,15,59);
        Text(head,selling ? "CONDITION" : "CR EACH",Ice,15,122);
        if (!selling) Text(head,"LOT TOTAL",Ice,15,124);
        foreach (var lot in stock)
        {
            var st = lot.stack;
            var row = Styles.Row(8);
            list.AddChild(row);
            var slot = new ItemSlot { Defs = Data, Icons = icons, Static = true, Locker = true, CellSize = 46, Item = st.Display, Qty = st.qty, Inst = st.IsInstance ? st : null };
            row.AddChild(slot);
            string name = (tab == "My trades" ? (lot.bid ? "Buy   /   " : "Sell   /   ") : "") + Name(lot) + (tab != "My trades" && !selling && lot.mine && !lot.sold ? "   •   Yours" : "");
            var pick = Button(row,name,selected == lot,() => {
                selected = lot; delivery = null; confirm = status = "";
                quantity = st.qty.ToString();
                asking = "";
                comparisons = Array.Empty<Lot>();
                if (selling && !Preview)
                    Request("compare",new { npc = interaction.ShopNpc, action = "browse", product = st.item });
                else Rebuild();
            });
            pick.ClipText = true;
            pick.CustomMinimumSize = new(265,46);
            pick.Alignment = HorizontalAlignment.Left;
            pick.TooltipText = name + (selling ? "" : "  /  " + lot.seller);
            Text(row,lot.bid && !lot.sold ? Minimum(st) : Quality(st),Styles.Cream,16,149);
            Text(row,$"{st.qty:N0}",Styles.Dust,16,59);
            Text(row,selling ? (st.dur_max > 0 ? $"{st.dur}/{st.dur_max}" : "—") : $"{lot.price:N0}",Ice,17,122);
            if (!selling) Text(row,lot.sold ? (lot.bid ? "Ready" : "Sold") : $"{lot.Total:N0}",Styles.Amber,17,124);
        }
        if (stock.Count == 0)
            Note(list,tab == "Buy orders" ? "No matching requests. Open Demand to place a buy order." : selling ? "No matching goods. Unequip gear first. Store empty vehicles at a port." :
                tab == "My trades" ? "No matching trades. Place a buy order from Demand or list goods under Sell." :
                "No offers match. Reset filters or choose Sell to list your own goods.",Styles.Dust);
        var pager = Styles.Row(8);
        list.AddChild(pager);
        Button(pager,"Previous",false,() => { page--; Reload(); },page == 0);
        Text(pager,$"Page {page+1}",Styles.Dust);
        Button(pager,"Next",false,() => { page++; Reload(); },!more);
        detail.AddChild(FrontierPanel.Heading(selling ? "Create listing" : "Offer details"));
        if (selected == null)
        {
            Note(detail,selling ? "Choose an item to set quantity and price per unit. Only unworn goods and empty stored vehicles appear." :
                "Select an item to inspect its condition and seller. Offers are local to this world instance.",Styles.Cream);
            return;
        }
        DrawOffer(detail,selling);
    }

    private void DrawOffer(VBoxContainer panel,bool selling)
    {
        var lot = selected;
        var st = lot.stack;
        var vehicle = Data.Vehicle(st.item);
        if (lot.bid) { DrawBid(panel,lot); return; }
        Note(panel,Name(lot) + "   /   " + Quality(st),Ice);
        if (vehicle != null) Note(panel,$"{vehicle.Cargo:N0} kg hold   •   Stored at {(lot.port == "" ? "main port" : lot.port)}",Styles.Cream);
        if (st.IsInstance)
        {
            Note(panel,$"Durability {st.dur}/{st.dur_max}" + (string.IsNullOrEmpty(st.maker) ? "" : $"   •   Made by {st.maker}"),Styles.Cream);
            if (st.mods?.Count > 0) Note(panel,"Includes " + string.Join(", ",st.mods.Select(m => Data.ItemName(m.Display))),Styles.Dust);
        }
        if (selling)
        {
            var market = Summary(st.item);
            Note(panel,$"Best bid  {Money(market.bid)}    •    7d average  {Average(market)}",Ice);
            if (market.bid > 0) Button(panel,"View buyers",false,() => Offers(st.item,true));
            if (comparisons.Length == 0) Note(panel,"No active offers for this item.",Styles.Dust);
            else
            {
                panel.AddChild(FrontierPanel.Heading("Lowest asking prices"));
                foreach (var offer in comparisons.Take(3))
                    Text(panel,$"{offer.price:N0} CR each   /   {Quality(offer.stack)}   ×{offer.stack.qty}",Styles.Cream);
            }
            Note(panel,"Quantity × price per item. Buyers take the whole lot.",Styles.Dust);
            var fields = Styles.Row(8);
            panel.AddChild(fields);
            var amount = new LineEdit { Text = quantity, Editable = st.qty > 1, MaxLength = 7, CustomMinimumSize = new(100,42) };
            var price = new LineEdit { Text = asking, PlaceholderText = "CR each", MaxLength = 10, CustomMinimumSize = new(152,42) };
            fields.AddChild(amount);
            Text(fields,"×",Styles.Dust,20);
            fields.AddChild(price);
            if (confirm == "") price.CallDeferred(Control.MethodName.GrabFocus);
            var quote = Text(panel,"",Styles.Amber,19);
            var post = Button(panel,confirm == "list" ? "Confirm listing" : "Review listing",true,() => Submit("list"));
            void Update(bool edited)
            {
                if (edited) { confirm = ""; post.Text = "Review listing"; }
                bool valid = Quote(out int qty,out long unit);
                quote.Text = valid ? $"You receive {qty*unit:N0} CR" : $"Qty 1–{st.qty:N0}   /   Whole credits only";
                post.Disabled = !valid;
            }
            amount.TextChanged += v => { quantity = v; Update(true); };
            price.TextChanged += v => { asking = v; Update(true); };
            Update(false);
            Note(panel,"Goods leave your bag or hangar while listed. Collect payment or cancel under My trades.",Styles.Dust);
        }
        else
        {
            Note(panel,"Seller   /   " + lot.seller,Styles.Cream);
            Note(panel,$"{st.qty:N0} × {lot.price:N0} CR   =   {lot.Total:N0} CR",Styles.Amber);
            var desc = vehicle?.Desc ?? Data.Item(st.Display)?.Desc;
            if (!string.IsNullOrWhiteSpace(desc)) Note(panel,desc,Styles.Dust);
            string action = lot.mine ? (lot.sold ? "claim" : "cancel") : "buy";
            bool shortfall = !lot.mine && player.Credits < lot.Total;
            string label = lot.sold ? $"Collect {lot.Total:N0} CR" : lot.mine ? "Cancel listing" : $"Buy lot for {lot.Total:N0} CR";
            Button(panel,confirm == action ? "Confirm   /   " + label : label,true,() => Submit(action),shortfall);
            if (shortfall) Note(panel,$"Need {lot.Total-player.Credits:N0} more credits.",Styles.Dust);
        }
        if (confirm != "") Button(panel,"Back",false,() => { confirm = ""; Rebuild(); });
        Button(panel,"Demand & price history",false,() => Inspect(st.item));
        Button(panel,"Compare this item",false,() => {
            tab = "Browse"; product = lot.stack.item; term = Data.ItemName(product); filter = status = ""; sort = page = 0; affordable = false; Reload();
        });
    }

    // Screenshot rig only. Preview never submits commands.
    internal void Demo(bool selling = false)
    {
        Preview = true;
        static int Hull(string id) => id.StartsWith("ship.") ? 400 : id.StartsWith("vehicle.") ? 200 : 0;
        var examples = new List<Lot>();
        foreach (var (id,q,cost,seller,qty) in new[] {
            ("ammo.cell",0,3,"Ren",60),("comp.chassis",0,42,"Ash",2),("comp.rack",0,68,"Sol",1),
            ("weapon.smg.field",56,190,"Kade",1),("weapon.pulse.field",72,260,"Ana",1),
            ("weapon.pulse.field",91,320,"Tali",1),("vehicle.heavy",0,940,"Soren",1),("ship.heavy",0,1600,"Eli",1) })
            examples.Add(new Lot { seller = seller, price = cost, stack = new ItemStack { item = id, quality = q, qty = qty,
                grade = 3, uid = q, maker = seller, dur = q > 0 ? 93 : Hull(id), dur_max = q > 0 ? 100 : Hull(id) } });
        data.lots = examples.ToArray();
        selected = data.lots[4];
        if (selling)
        {
            tab = "Sell";
            data.fleet = data.lots;
            comparisons = data.lots.Skip(4).Take(2).ToArray();
            asking = "275";
        }
        Show(true);
    }
}
