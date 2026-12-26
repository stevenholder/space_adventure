using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

internal sealed partial class MarketView
{
    internal SkillSheet Skills;
    internal Action<RecipeDef> Plan;
    private sealed class Stats
    {
        public long wanted = 0, funded = 0, bid = 0, ask = 0, volume = 0, value = 0;
        public double[] days = new double[7];
    }
    private sealed class Sale
    {
        public long price = 0, time = 0;
        public int units = 0, rating = 0;
    }

    private Lot delivery;
    private string focusItem = "", minimum = "1";
    private bool composing, showSales, craftable;
    private static readonly Color Mint = new("72edc5");
    private Stats Summary(string id) => data.stats.GetValueOrDefault(id) ?? new Stats();
    private static string Money(long n) => n == 0 ? "—" : $"{n:N0} CR";
    private static string Average(Stats s) => s.volume == 0 ? "—" : $"{(double)s.value/s.volume:N1} CR";
    private RecipeDef Recipe(string id) => Data.Recipes?.Find(r => Proficiency.Product(r) == id && string.IsNullOrEmpty(r.Output.Skin));

    private void Offers(string id,bool bids)
    {
        tab = bids ? "Buy orders" : "Browse";
        product = id;
        term = Data.ItemName(id);
        filter = status = "";
        page = sort = 0;
        affordable = false;
        Reload();
    }

    private void Inspect(string id)
    {
        Change("Demand");
        term = Data.ItemName(id);
        focusItem = id;
        if (Preview) Rebuild();
    }

    private static VBoxContainer Tile(Node parent,string bg = "102839",string border = "27495a",int padding = 12)
    {
        var box = new PanelContainer();
        box.AddThemeStyleboxOverride("panel",FrontierPanel.Surface(bg,border,padding));
        parent.AddChild(Styles.Grow(box));
        var col = Styles.Column(6);
        box.AddChild(col);
        return col;
    }

    // Normalize the material bill to one output. Whole-lot availability and
    // quality can change what a player actually pays or receives.
    private double? Spread(string id)
    {
        var r = Recipe(id);
        var stats = Summary(id);
        if (stats.wanted == 0 || r == null || r.Inputs.Count == 0 || r.Output.Qty < 1) return null;
        long cost = 0;
        foreach (var input in r.Inputs)
        {
            long unit = Summary(input.Item).ask;
            if (unit == 0) return null;
            cost += unit * input.Qty;
        }
        return (double)stats.funded/stats.wanted - (double)cost/r.Output.Qty;
    }

    private void DrawDemand(VBoxContainer body)
    {
        if (status.Length > 0) Note(body,status,Styles.Amber);
        var metrics = Styles.Row(10);
        body.AddChild(metrics);
        void Metric(string title,string amount,Color color)
        {
            var col = Tile(metrics);
            Text(col,title,Styles.Dust,14);
            Text(col,amount,color,23);
        }
        Metric("CREDITS IN BUY ORDERS",$"{data.stats.Values.Sum(s => s.funded):N0} CR",Mint);
        Metric("ITEMS IN DEMAND",$"{data.stats.Values.Count(s => s.wanted > 0):N0} products",Ice);
        Metric("UNITS SOLD   /   7 DAYS",$"{data.stats.Values.Sum(s => s.volume):N0}",Ink);
        Metric("TRADE VALUE   /   7 DAYS",$"{data.stats.Values.Sum(s => s.value):N0} CR",Styles.Amber);
        var area = Styles.Row(18);
        body.AddChild(area);
        var left = Styles.Column(7);
        left.CustomMinimumSize = new(796,0);
        area.AddChild(left);
        var right = Tile(area,"0c2231","376077",15);
        var controls = Styles.Row(6);
        left.AddChild(controls);
        var search = new LineEdit { Text = term, PlaceholderText = "Find a product", MaxLength = 48 };
        controls.AddChild(Styles.Grow(search));
        void Reset()
        {
            focusItem = status = confirm = "";
            composing = showSales = false;
            page = 0;
            Rebuild();
        }
        search.TextChanged += text => term = text;
        search.TextSubmitted += _ => Reset();
        Button(controls,"Find",false,Reset);
        var rank = new OptionButton { CustomMinimumSize = new(155,0) };
        foreach (var label in new[]{"Most funded","Units wanted","Most sold","Highest bid","Est. margin"}) rank.AddItem(label);
        rank.Selected = sort;
        rank.ItemSelected += i => { sort = (int)i; Reset(); };
        controls.AddChild(rank);
        Button(controls,"Skill ready",craftable,() => { craftable = !craftable; Reset(); });
        Button(controls,"Clear",false,() => { term = ""; craftable = false; sort = 0; Reset(); });
        var products = Data.Items.Values.Where(i => i.Id is not ("undersuit.standard" or "bag.body") && !i.Id.StartsWith("freight.") &&
                (i.Kind != "structure" || Recipe(i.Id) != null))
            .Select(i => i.Id).Concat(Data.Vehicles.Where(v => v.Crew == 0).Select(v => v.Id))
            .Where(id => (Data.ItemName(id)+" "+id).Contains(term.Trim(),StringComparison.OrdinalIgnoreCase))
            .Where(id => !craftable || Recipe(id) is { } r && CraftRules.Qualified(r,Skills.Level))
            .OrderByDescending(id => sort switch { 1 => Summary(id).wanted, 2 => Summary(id).volume, 3 => Summary(id).bid, 4 => Spread(id) ?? double.NegativeInfinity, _ => Summary(id).funded })
            .ThenByDescending(id => Summary(id).volume).ThenBy(Data.ItemName).ToList();
        var rows = products.Skip(7*page).Take(7).ToList();
        if (!rows.Contains(focusItem)) focusItem = rows.FirstOrDefault() ?? "";
        var head = Styles.Row(6);
        left.AddChild(head);
        foreach (var (h,w) in new[]{("PRODUCT",298),("WANTED",85),("BID / CR",100),("ASK / CR",100),("SOLD 7D",92),(sort == 4 ? "EST. CR" : "TREND",80)})
            Text(head,h,Styles.Dust,14,w);
        foreach (string id in rows)
        {
            var s = Summary(id);
            var row = Styles.Row(6);
            left.AddChild(row);
            bool active = id == focusItem;
            row.AddChild(new ItemSlot { Defs = Data,Icons = icons,Static = true,Locker = true,CellSize = 45,Item = id,Qty = 1 });
            var b = Button(row,Data.ItemName(id),active,() => {
                focusItem = id; composing = showSales = false; confirm = status = ""; Rebuild();
            });
            b.ClipText = true;
            b.CustomMinimumSize = new(247,45);
            b.Alignment = HorizontalAlignment.Left;
            b.TooltipText = $"{Data.ItemName(id)}   /   {s.funded:N0} CR reserved";
            Text(row,s.wanted == 0 ? "—" : $"{s.wanted:N0}",s.wanted > 0 ? Mint : Styles.Dust,17,85);
            Text(row,s.bid == 0 ? "—" : $"{s.bid:N0}",Mint,16,100);
            Text(row,s.ask == 0 ? "—" : $"{s.ask:N0}",Styles.Amber,16,100);
            Text(row,s.volume == 0 ? "—" : $"{s.volume:N0}",Ink,16,92);
            if (sort == 4)
            {
                double? margin = Spread(id);
                Text(row,margin?.ToString("+0.#;-0.#;0") ?? "—",margin > 0 ? Mint : Styles.Dust,16,80);
            }
            else row.AddChild(new PriceChart { Values = s.days, CustomMinimumSize = new(80,42) });
        }
        if (rows.Count == 0) Note(left,"No matching products. Clear the search or turn off Skill ready.",Styles.Dust);
        var pager = Styles.Row(8);
        left.AddChild(pager);
        void Move(int step) { page += step; composing = showSales = false; confirm = ""; Rebuild(); }
        Button(pager,"Previous",false,() => Move(-1),page == 0);
        Text(pager,$"{page+1} / {Math.Max(1,(products.Count+6)/7)}",Styles.Dust);
        Button(pager,"Next",false,() => Move(1),products.Count <= 7*(page+1));
        Note(left,sort == 4 ? "Estimate per unit uses the average funded bid less direct inputs at the lowest asks. A dash means prices are missing. Check grades and lot sizes before crafting." : "Bid is the highest funded offer per unit. Ask is the lowest listing. Prices include all qualities. Skill ready checks training only.",Styles.Dust);
        if (focusItem == "") return;
        Text(right,Data.ItemName(focusItem),Ink,23,394);
        var stats = Summary(focusItem);
        if (composing) { OrderForm(right,stats); return; }
        if (showSales) { Sales(right); return; }
        Note(right,stats.wanted > 0 ? $"{stats.wanted:N0} wanted   •   {stats.funded:N0} CR reserved" : "No funded buy orders yet.",Mint);
        var prices = Styles.Row(8);
        right.AddChild(prices);
        Button(prices,"View bids   "+Money(stats.bid),false,() => Offers(focusItem,true),stats.bid==0);
        Button(prices,"Offers   "+Money(stats.ask),false,() => Offers(focusItem,false),stats.ask==0);
        right.AddChild(FrontierPanel.Heading("Daily sale price   /   7 days"));
        if (stats.volume > 0)
        {
            right.AddChild(new PriceChart { Values = stats.days, Large = true, CustomMinimumSize = new(394,100) });
            Note(right,$"Weighted average {Average(stats)}   •   {stats.volume:N0} sold",Ice);
        }
        else Note(right,"No completed sales this week. Listed prices may differ from what buyers pay.",Styles.Dust);
        Button(right,"Recent trades",false,() => Request("history",new { action = "history", npc = interaction.ShopNpc, product = focusItem }));
        if (Recipe(focusItem) is { } recipe)
        {
            bool ready = CraftRules.Qualified(recipe,Skills.Level);
            Note(right,$"{WorkshopPlan.Where(recipe)}   /   {CraftRules.Requirements(Data,recipe)}",ready ? Ice : Styles.Dust);
            int available = recipe.Inputs.Count(i => player.Count(i.Item) >= i.Qty);
            string estimate = Spread(focusItem) is double net ? $"   •   Est. {net:+0.#;-0.#;0} CR/unit" : "";
            var cost = Text(right,$"Inputs on hand   {available}/{recipe.Inputs.Count}" + estimate,Styles.Cream,16);
            cost.TooltipText = "One batch. Estimate uses average funded bids and lowest input asks, before lot sizes and grade requirements.";
            string runs = stats.wanted == 0 ? "" : $"   •   {(stats.wanted+recipe.Output.Qty-1)/recipe.Output.Qty:N0} batches for demand";
            Button(right,"Plan recipe"+runs,false,() => Plan?.Invoke(recipe));
        }
        Button(right,"Place buy order",true,() => {
            quantity = minimum = "1"; asking = ""; composing = true; confirm = ""; Rebuild();
        });
    }

    private void Sales(VBoxContainer panel)
    {
        panel.AddChild(FrontierPanel.Heading("Last 12 trades   /   UTC"));
        if (data.sales.Length == 0) Note(panel,"No sales recorded yet.",Styles.Dust);
        var item = Data.Item(focusItem);
        foreach (var sale in data.sales)
        {
            string rating = item?.Unique == true ? $"Q{sale.rating}" : item?.Graded == true ? $"G{sale.rating/20}" :
                item == null ? $"{sale.rating}% HP" : "";
            Text(panel,$"{DateTimeOffset.FromUnixTimeMilliseconds(sale.time):MMM dd HH:mm}    {sale.units:N0} × {sale.price:N0} CR    {rating}",Ink,16);
        }
        Button(panel,"Back to overview",false,() => {showSales = false; Rebuild();});
    }

    private void OrderForm(VBoxContainer panel,Stats stats)
    {
        var item = Data.Item(focusItem);
        int limit = item?.StackMax ?? 1;
        int threshold = item?.Unique == true ? 100 : item?.Graded == true ? 5 : 0;
        Note(panel,$"Bid {Money(stats.bid)}   /   Ask {Money(stats.ask)}\n7-day sale average   {Average(stats)}",Ice);
        var total = FrontierPanel.Label("",20,Styles.Amber);
        var submit = FrontierPanel.Button("",true,() => {
            if (confirm != "order") { confirm = "order"; Rebuild(); return; }
            Request("order",new { action = "order", npc = interaction.ShopNpc, item = focusItem,
                qty = int.Parse(quantity),price = long.Parse(asking), grade = threshold == 5 ? int.Parse(minimum) : 0,
                quality = threshold == 100 ? int.Parse(minimum) : 0 });
        });
        void Validate()
        {
            bool valid = long.TryParse(asking,out long unit) && unit is > 0 and <= 1000000000;
            valid &= int.TryParse(quantity,out int count) && count >= 1 && count <= limit;
            valid &= threshold == 0 || int.TryParse(minimum,out int n) && n >= 1 && n <= threshold;
            total.Text = !valid ? "Enter whole numbers in range" : count*unit > player.Credits ?
                $"Need {count*unit-player.Credits:N0} more CR" : $"Reserve {count*unit:N0} CR";
            submit.Disabled = !valid || count*unit > player.Credits;
            submit.Text = confirm == "order" ? "Confirm and reserve credits" : "Review buy order";
        }
        void Field(string name,string initial,int digits,Action<string> update)
        {
            var line = Styles.Row(5);
            panel.AddChild(line);
            Text(line,name,Ink,16,215);
            var edit = new LineEdit { Text = initial, MaxLength = digits, CustomMinimumSize = new(155,40) };
            edit.TextChanged += v => { update(v); confirm = ""; Validate(); };
            line.AddChild(edit);
        }
        if (limit > 1) Field($"Quantity   1–{limit}",quantity,7,v => quantity = v);
        if (threshold > 0) Field(threshold == 5 ? "Minimum grade   1–5" : "Minimum quality   1–100",minimum,3,v => minimum = v);
        Field("Credits per unit",asking,10,v => asking = v);
        if (item?.Unique == true) Note(panel,"Any skin. Minimum durability is 90% of the new item's durability at your requested quality.",Styles.Dust);
        if (item == null) Note(panel,"Empty vehicle with at least 90% hull. Collect at the seller’s storage port.",Styles.Dust);
        Note(panel,"Credits are held until a seller delivers the whole order. Cancel for a full refund or collect under My trades.",Styles.Cream);
        panel.AddChild(total);
        panel.AddChild(submit);
        Validate();
        Button(panel,"Back",false,() => { composing = false; confirm = ""; Rebuild(); });
    }

    private string Minimum(ItemStack st) => Data.Item(st.item)?.Unique == true ? $"Q{st.quality} or higher" :
        Data.Item(st.item)?.Graded == true ? $"Grade {Math.Max(1,st.grade)}+" : Data.Vehicle(st.item) != null ? "90% hull" : "Any";

    private void DrawBid(VBoxContainer panel,Lot bid)
    {
        var st = bid.stack;
        Note(panel,Name(bid)+"   /   "+(bid.sold ? Quality(st) : Minimum(st)),Ice);
        Note(panel,$"{st.qty:N0} × {bid.price:N0} CR   =   {bid.Total:N0} CR",Styles.Amber);
        if (bid.mine)
        {
            string action = bid.sold ? "collect" : "refund";
            Note(panel,bid.sold ? "Delivery ready. Collect to your bag or stored fleet." : "Credits reserved until filled or cancelled.",Styles.Cream);
            if (bid.port != "") Note(panel,"Port   /   "+bid.port,Ice);
            Button(panel,(confirm==action ? "Confirm   /   " : "")+(bid.sold ? "Collect delivery" : "Cancel and refund"),true,() => Submit(action));
        }
        else
        {
            Note(panel,"Buyer   /   "+bid.seller,Styles.Cream);
            if (st.dur > 0) Note(panel,$"At least {st.dur} durability or hull required.",Styles.Dust);
            var options = StockForBid(st);
            if (options.Count == 0)
                Note(panel,"No eligible goods. Bring the full quantity in one stack, unequip gear or store an empty vehicle.",Styles.Dust);
            else
            {
                Note(panel,"Choose what to deliver. All fitted parts transfer too.",Styles.Dust);
                var scroll = new ScrollContainer { CustomMinimumSize = new(380,125), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
                panel.AddChild(scroll);
                var choices = Styles.Column(4);
                scroll.AddChild(Styles.Grow(choices));
                foreach (var choice in options)
                {
                    var part = choice.stack;
                    string extra = part.IsInstance ? $"   {part.dur}/{part.dur_max}   {part.mods?.Count ?? 0} mods" : $"   ×{part.qty}   {choice.port}";
                    var pick = Button(choices,Name(choice)+"   "+Quality(part)+extra,delivery?.stack == part,() => {
                        delivery = choice; confirm = ""; Rebuild();
                    });
                    pick.ClipText = true;
                    pick.TooltipText = $"{part.maker}   {part.uid}   {choice.id} "+string.Join(", ",part.mods?.Select(m => Data.ItemName(m.Display)) ?? Array.Empty<string>());
                }
                Button(panel,confirm=="fill" ? $"Confirm delivery   /   {bid.Total:N0} CR" : "Sell to buyer",true,() => Submit("fill"),delivery==null);
            }
            if (Recipe(st.item) is { } r) Button(panel,"Plan in crafting handbook",false,() => Plan?.Invoke(r));
        }
        if (confirm != "") Button(panel,"Back",false,() => { confirm = ""; Rebuild(); });
        Button(panel,"Demand & price history",false,() => Inspect(st.item));
    }

    private List<Lot> StockForBid(ItemStack st) =>
        (player.Inventory ?? Array.Empty<ItemStack>()).Where(i => string.IsNullOrEmpty(player.SlotHolding(i)))
            .Select(i => new Lot { stack = i }).Concat(data.fleet)
            .Where(o => o.stack.item == st.item && o.stack.qty >= st.qty && o.stack.dur >= st.dur &&
                o.stack.quality >= st.quality && Math.Max(1,o.stack.grade) >= st.grade).ToList();

    internal void DemandDemo()
    {
        Preview = true;
        tab = "Demand";
        int i = 0;
        foreach (var (id,want,bid,ask,count) in new[]{
            ("weapon.pulse.field",32,295,320,57), ("ammo.cell",2400,3,4,5230), ("comp.rack",65,86,92,142),
            ("ship.heavy",3,1500,1700,6), ("comp.chassis",48,80,95,62), ("weapon.smg.field",18,188,215,33), ("mat.plate.steel",285,10,13,610) })
        {
            double[] path = { .82,.93,.86,1.04,.95,1.02,1.12 };
            data.stats[id] = new Stats { wanted=want, funded=want*bid, bid=bid, ask=ask, volume=count,value=count*bid,
                days=path.Select((_,j) => Math.Round(path[(j+i)%7]*bid,1)).ToArray() };
            i++;
        }
        foreach (var input in Recipe("weapon.pulse.field").Inputs)
            data.stats[input.Item] = new Stats { ask = 20 };
        Show(true);
    }
}

internal partial class PriceChart : Control
{
    internal double[] Values;
    internal bool Large;
    public override void _Draw()
    {
        if (Values == null || Values.Length != 7) return;
        var font = GetThemeDefaultFont();
        var cyan = new Color("66e6c1");
        var muted = new Color("91b5c6");
        var nonzero = Values.Where(x => x > 0).ToList();
        float left = Large ? 12 : 4, w = Size.X-left*2, top = Large ? 22 : 6, h = Size.Y-top-(Large ? 27 : 6);
        for (int j=0;j<=2;j++)
            DrawLine(new(left,top+h*j/2),new(left+w,top+h*j/2),new Color("254353"),1);
        if (nonzero.Count == 0) return;
        double low = nonzero.Min(), high = nonzero.Max();
        Vector2? prev = null;
        for (int i=0;i<7;i++)
        {
            float x = left+w*i/6;
            if (Large) DrawString(font,new(x-12,Size.Y-4),DateTime.UtcNow.AddDays(i-6).ToString("dd"),HorizontalAlignment.Center,24,13,muted);
            if (Values[i] == 0) {prev = null; continue;}
            float y = top+h*(high == low ? .5f : (float)((high-Values[i])/(high-low)));
            var p = new Vector2(x,y);
            if (prev is Vector2 last) DrawLine(last,p,cyan,Large ? 2.6f : 1.6f,true);
            DrawCircle(p,Large ? 4 : 2,cyan);
            if (Large) DrawString(font,new(x-26,y-8),Values[i].ToString("0.#"),HorizontalAlignment.Center,52,14,Colors.White);
            prev=p;
        }
    }
}
