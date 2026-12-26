// The supply war's counters (docs/FRONTIER-WAR.md): freight and lent vehicles at a
// place, the recruiter, and a faction's store. They show what the server said and
// send what the player presses; Boot.War.cs feeds them.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI;

internal static class WarRefusals
{
    internal static string Text(string code) => code switch
    {
        "enemy" => "This counter serves its own faction and guests",
        "not_yours" => "Nobody runs this counter",
        "no_stock" => "It sells no more: the last quarter stays here",
        "no_room" => "Its stores are full",
        "no_money" or "insufficient_credits" => "Not enough credits",
        "not_owned" => "You have none to sell",
        "no_space" => "No room for another case in your bag",
        "too_heavy" => "Too heavy for the hold",
        "short" => "It is short of supply and lends nothing now",
        "no_bay" => "Every bay is taken",
        "one_only" => "You already have one on loan",
        "standing" => "Your standing with them is too low",
        "too_soon" => "You left a faction less than a day ago",
        "already" => "You are in a faction already",
        "wrong_npc" => "They cannot do that for you",
        "not_dead" => "You are back already",
        "out" => "It has no supply left",
        "cut" => "It is cut off",
        "no_war" or "not_here" => "Not traded here",
        "" => "The server said no",
        _ => Refusals.Text(code),
    };
}

/// <summary>What one can load at a counter: the bag, or a hold that stands near.</summary>
internal sealed class Cargo
{
    internal uint Vehicle;
    internal string Name = "";
    /// <summary>Null until the server has said what is in it.</summary>
    internal List<ItemStack> In;
    internal double Kg, Cap;

    internal int Cases(string good) => In == null ? 0 : In.Where(s => s.item == Freight.Item(good)).Sum(s => s.qty);
}

internal sealed class FreightView : ModalView
{
    internal string Status = "";
    internal bool Bad;
    internal WarPlace Place;
    internal uint Vehicle;
    private int _n = 5;
    private bool _lend;

    private readonly WarState _war;
    private readonly Character _me;
    private readonly Func<List<Cargo>> _loads;
    private readonly Action<string, int> _trade;
    private readonly Action<string> _draw;
    private readonly Action<WarPlace> _pin;
    internal Func<string, string> NameOf = def => def;

    internal FreightView(Control root, WarState war, Character me, Func<List<Cargo>> loads, Action<string, int> trade, Action<string> draw, Action<WarPlace> pin)
        : base(root, "Freight", 1060, .12f, category: "S U P P L Y   W A R    /    C O U N T E R")
    {
        (_war, _me, _loads, _trade, _draw, _pin) = (war, me, loads, trade, draw, pin);
    }

    internal void OpenOn(WarPlace p)
    {
        Place = p;
        Status = "";
        _lend = false;
        SetTitle(p.Name);
        Show(true);
    }

    internal void Say(string text, bool bad)
    {
        (Status, Bad) = (text, bad);
        if (Open) Rebuild();
    }

    /// <summary>For the rig: the lending page.</summary>
    internal void Lend() { _lend = true; Rebuild(); }
    internal void Count(int n) { _n = Math.Clamp(n, 1, 100); Rebuild(); }

    private static string Cases(int n) => n == 1 ? "1 case" : $"{n} cases";

    protected override void Fill(VBoxContainer body)
    {
        Shrink();
        if (Place == null) return;
        var head = Styles.Row(12);
        head.AddChild(new FactionPlate(Place.Owner, 40));
        var who = Styles.Column(0);
        who.AddChild(FrontierPanel.Label(WarPlace.KindName(Place.Kind) + "   ·   " + WarHud.State(Place), 18, FactionMark.Light(Place.Owner)));
        who.AddChild(FrontierPanel.Label(_war.Mine == Place.Owner && _war.Mine != "" ? "Your faction's counter" : _war.Mine == "" ? "You trade here as a guest" : "Not your faction's", 16, Styles.Dust));
        head.AddChild(Styles.Grow(who));
        head.AddChild(FrontierPanel.Label(_me.Credits < 0 ? "– CR" : $"{_me.Credits:N0} CR", 24, Styles.Amber));
        body.AddChild(head);

        if (_war.Mine != "" && _war.Mine == Place.Owner && _war.Rules.Draw.Length > 0)
        {
            var tabs = Styles.Row(8);
            tabs.AddChild(FrontierPanel.Button("FREIGHT", !_lend, () => { _lend = false; Status = ""; Rebuild(); }));
            tabs.AddChild(FrontierPanel.Button("BORROW A VEHICLE", _lend, () => { _lend = true; Status = ""; Rebuild(); }));
            body.AddChild(tabs);
        }
        else _lend = false;
        if (_lend) Vehicles(body); else Goods(body);
        body.AddChild(Styles.Gap(2));
        body.AddChild(FrontierPanel.Label(Status == "" ? " " : Status, 17, Bad ? Styles.Danger : Styles.Good));
    }

    private void Vehicles(VBoxContainer body)
    {
        bool can = Place.Now.State == WarPlaceRow.Supplied;
        foreach (string def in _war.Rules.Draw)
        {
            string id = def;
            Button take = FrontierPanel.Button("BORROW", can, () => _draw(id));
            take.Disabled = !can;
            take.CustomMinimumSize = new Vector2(150, 44);
            body.AddChild(FrontierPanel.Card(FactionMark.Light(Place.Owner), null, NameOf(def), $"{_me.Defs.Vehicle(def)?.Seats.Count ?? 0} seats, carries {Math.Floor((_me.Defs.Vehicle(def)?.Cargo ?? 0) / (_me.Defs.Item("freight.supply")?.Weight ?? 25)):0} cases. Costs this place 10 supply.", take));
        }
        body.AddChild(FrontierPanel.Label(can ? "One at a time, ready in a free bay. It is gone 10 minutes after you leave it empty and out of sight, or an hour with something in it." : "Only a place with enough supply lends vehicles.", 16, can ? Styles.Dust : Styles.Amber));
    }

    private void Goods(VBoxContainer body)
    {
        List<Cargo> loads = _loads();
        Cargo on = loads.Find(l => l.Vehicle == Vehicle) ?? loads[0];
        Vehicle = on.Vehicle;
        body.AddChild(FrontierPanel.Label("LOAD AND UNLOAD", 15, Styles.Dust));
        var row = new HFlowContainer();
        row.AddThemeConstantOverride("h_separation", 8);
        foreach (Cargo l in loads)
        {
            uint id = l.Vehicle;
            string full = l.In == null ? "" : $"\n{Cases(l.Cases(Freight.Supply) + l.Cases(Freight.Raw))}   ·   {l.Kg:0} / {l.Cap:0} kg";
            Button b = FrontierPanel.Button(l.Name + full, l == on, () => { Vehicle = id; Status = ""; _trade(null, 0); Rebuild(); });
            b.CustomMinimumSize = new Vector2(236, 58);
            row.AddChild(b);
        }
        body.AddChild(row);

        var many = Styles.Row(8);
        many.AddChild(FrontierPanel.Label("Cases", 18, new Color(FrontierPanel.White)));
        foreach (int n in new[] { 1, 5, 10, 20, 50 }) many.AddChild(Size(FrontierPanel.Button(n.ToString(), n == _n, () => Count(n)), 56));
        many.AddChild(Size(FrontierPanel.Button("–", false, () => Count(_n - 1)), 44));
        many.AddChild(Size(FrontierPanel.Button("+", false, () => Count(_n + 1)), 44));
        if (!new[] { 1, 5, 10, 20, 50 }.Contains(_n)) many.AddChild(FrontierPanel.Label(_n.ToString(), 20, Styles.Amber));
        body.AddChild(many);

        var goods = Styles.Row(16);
        foreach (string good in new[] { Freight.Supply, Freight.Raw })
            if (WarMarket.Holds(_war.Rules, Place, good) > 0) goods.AddChild(Styles.Grow(Good(good, on)));
        body.AddChild(goods);
        if (_war.Rules.Kinds.Count == 0) body.AddChild(FrontierPanel.Label("Asking for prices...", 17, Styles.Dust));
    }

    private static Button Size(Button b, float w) { b.CustomMinimumSize = new Vector2(w, 40); return b; }

    private Control Good(string good, Cargo on)
    {
        double holds = WarMarket.Holds(_war.Rules, Place, good), stock = Place.Stock(good);
        bool serves = WarMarket.Serves(Place, _war.Mine);
        var card = new PanelContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        card.AddThemeStyleboxOverride("panel", FrontierPanel.Surface("112b3b", "2c4c5e", 16));
        var col = Styles.Column(8);
        card.AddChild(col);
        var top = Styles.Row();
        top.AddChild(Styles.Grow(FrontierPanel.Label(good == Freight.Supply ? "Supply" : "Raw freight", 22, new Color(FrontierPanel.White))));
        top.AddChild(FrontierPanel.Label($"{Math.Floor(stock):0} / {holds:0} here", 16, Styles.Dust));
        col.AddChild(top);
        var (bar, fill) = Styles.Bar(good == Freight.Supply ? FrontierMap.StateInk(Place) : new Color("b98a5e"), 12);
        Styles.SetFill(fill, (float)Math.Clamp(stock / holds, 0, 1));
        col.AddChild(bar);

        (int one, int next) = WarMarket.Quote(_war.Rules, Place, good, 1);
        (int takes, int brings) = WarMarket.Quote(_war.Rules, Place, good, -1);
        col.AddChild(FrontierPanel.Label($"Next case:   buy {(one > 0 ? next + " CR" : "–")}   ·   sell {(takes < 0 ? -brings + " CR" : "–")}", 16, Styles.Dust));

        (int buys, int cost) = WarMarket.Quote(_war.Rules, Place, good, _n);
        int has = on.Cases(good);
        (int sells, int gain) = WarMarket.Quote(_war.Rules, Place, good, -Math.Min(_n, Math.Max(has, 0)));
        var press = Styles.Row(8);
        Button buy = FrontierPanel.Button(buys > 0 ? $"BUY {buys}\n{cost:N0} CR" : "BUY\nnone for sale", serves && buys > 0, () => _trade(good, buys));
        buy.Disabled = !serves || buys == 0 || _me.Credits >= 0 && _me.Credits < cost;
        Button sell = FrontierPanel.Button(sells < 0 ? $"SELL {-sells}\n+{-gain:N0} CR" : has == 0 ? "SELL\nyou have none" : "SELL\nstores are full", false, () => _trade(good, sells));
        sell.Disabled = !serves || sells == 0;
        foreach (Button b in new[] { buy, sell }) { b.CustomMinimumSize = new Vector2(0, 62); press.AddChild(Styles.Grow(b)); }
        col.AddChild(press);
        col.AddChild(FrontierPanel.Label($"In {(on.Vehicle == 0 ? "your bag" : on.Name)}: {has}", 16, new Color(FrontierPanel.Cyan)));

        // What the same load would bring in other places, by what they have now.
        int haul = has > 0 ? has : Math.Max(1, buys);
        List<WarMarket.Offer> offers = WarMarket.Elsewhere(_war, Place, good, haul);
        col.AddChild(new ColorRect { Color = new Color("365464"), CustomMinimumSize = new Vector2(0, 1) });
        col.AddChild(FrontierPanel.Label(offers.Count == 0 ? "No other place buys it now" : $"{Cases(haul)} now {(haul == 1 ? "brings" : "bring")}", 15, Styles.Dust));
        foreach (WarMarket.Offer o in offers)
        {
            var line = Styles.Row(8);
            line.AddChild(new FactionPlate(o.Place.Owner, 22));
            line.AddChild(Styles.Grow(FrontierPanel.Label(o.Place.Name + (o.Cases < haul ? $"  (takes {o.Cases})" : ""), 17, new Color(FrontierPanel.White))));
            line.AddChild(FrontierPanel.Label($"{o.Metres / 1000:0.0} km", 15, Styles.Dust));
            line.AddChild(FrontierPanel.Label($"{o.Credits:N0} CR", 17, Styles.Amber));
            line.AddChild(FrontierPanel.Button("PIN", false, () => _pin(o.Place)));
            col.AddChild(line);
        }
        return card;
    }
}

internal sealed class RecruitView : ModalView
{
    internal string Status = "";
    internal uint Npc;
    internal string Faction = "";
    private bool _sure;
    /// <summary>Its button, for the playtest.</summary>
    internal System.Action Go;
    private readonly WarState _war;
    private readonly Action<bool> _pledge;

    internal RecruitView(Control root, WarState war, Action<bool> pledge)
        : base(root, "Recruiter", 760, .14f, category: "S U P P L Y   W A R    /    R E C R U I T E R") => (_war, _pledge) = (war, pledge);

    internal void OpenOn(uint npc, string faction)
    {
        (Npc, Faction, Status, _sure) = (npc, faction, "", false);
        SetTitle(Factions.Name(faction));
        Show(true);
    }

    internal void Say(string text) { Status = text; _sure = false; if (Open) Rebuild(); }

    protected override void Fill(VBoxContainer body)
    {
        Shrink();
        bool member = _war.Mine == Faction && Faction != "", other = _war.Mine != "" && !member;
        int standing = _war.Me.With(Faction);
        long left = _war.Me.Left == 0 ? 0 : _war.Me.Left + Factions.LeaveHours * 3600 - DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var head = Styles.Row(16);
        head.AddChild(new FactionPlate(Faction, 72));
        var who = Styles.Column(4);
        who.AddChild(FrontierPanel.Label(member ? "You are one of us" + ": " + Factions.Rank(_war.Me.Rank) : other ? "You are with the " + Factions.Name(_war.Mine) : "You are a guest here", 22, new Color(FrontierPanel.White)));
        who.AddChild(FrontierPanel.Label($"Your standing with us: {standing:+0;-0;0}", 18, standing < 0 ? Styles.Danger : FactionMark.Light(Faction)));
        head.AddChild(Styles.Grow(who));
        body.AddChild(head);

        body.AddChild(FrontierPanel.Label(member ? "WHAT IT MEANS TO LEAVE" : "WHAT IT MEANS TO JOIN", 15, new Color(FrontierPanel.Cyan)));
        string[] lines = member
            ? new[] { $"You lose {Factions.LeaveCost} standing with us.", $"You cannot join anybody for {Factions.LeaveHours} hours.", "Our places are no longer yours to come back at, and our guards see a guest." }
            : new[] { "You come back at any of our supplied places, and borrow vehicles there.", "You take places for us, and our store sells to you by your rank.", "Members of the other two are your enemies, and their guards shoot on sight outside the safe zones.", "You trade only at our counters.", $"Leaving costs {Factions.LeaveCost} standing, and you wait {Factions.LeaveHours} hours to join again." };
        foreach (string s in lines)
        {
            var row = Styles.Row(10);
            row.AddChild(FrontierPanel.Label("■", 15, FactionMark.Light(Faction)));
            Label text = FrontierPanel.Label(s, 18, new Color(FrontierPanel.White));
            text.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            row.AddChild(Styles.Grow(text));
            body.AddChild(row);
        }
        body.AddChild(FrontierPanel.Label("WHAT EACH THINKS OF YOU", 15, new Color(FrontierPanel.Cyan)));
        var three = Styles.Row(12);
        foreach (string f in Factions.All)
        {
            var one = Styles.Row(8);
            one.AddChild(new FactionPlate(f, 30));
            one.AddChild(FrontierPanel.Label($"{Factions.Short(f)}  {_war.Me.With(f):+0;-0;0}", 18, FactionMark.Light(f)));
            three.AddChild(Styles.Grow(one));
        }
        body.AddChild(three);
        body.AddChild(Styles.Gap(4));

        string no = other ? $"Leave the {Factions.Short(_war.Mine)} first, with its own recruiter" : member ? "" : standing < 0 ? "They take nobody they think ill of" : left > 0 ? $"You can join again in {Math.Ceiling(left / 3600.0):0} h" : "";
        var buttons = Styles.Row(10);
        string word = member ? "LEAVE THE " : "JOIN THE ";
        void Press()
        {
            if (!_sure) { _sure = true; Rebuild(); return; }
            _pledge(!member);
        }
        Go = Press;
        Button go = FrontierPanel.Button(_sure ? "YES, " + word + Factions.Short(Faction).ToUpperInvariant() : word + Factions.Short(Faction).ToUpperInvariant(), _sure || !member, Press);
        go.Disabled = no != "";
        go.CustomMinimumSize = new Vector2(300, 48);
        buttons.AddChild(go);
        if (_sure) { Button stop = FrontierPanel.Button("NOT NOW", false, () => { _sure = false; Rebuild(); }); stop.CustomMinimumSize = new Vector2(160, 48); buttons.AddChild(stop); }
        body.AddChild(buttons);
        body.AddChild(FrontierPanel.Label(Status != "" ? Status : no != "" ? no : " ", 17, Styles.Amber));
    }
}

internal sealed class StoreView : ModalView
{
    internal string Status = "";
    internal uint Npc;
    internal string Faction = "";
    internal List<StoreReply.Row> Rows;
    private readonly WarState _war;
    private readonly Character _me;
    private readonly Icons _icons;
    private readonly Action<string, int> _buy;

    internal StoreView(Control root, WarState war, Character me, Icons icons, Action<string, int> buy)
        : base(root, "Faction store", 820, .1f, category: "S U P P L Y   W A R    /    F A C T I O N   S T O R E") => (_war, _me, _icons, _buy) = (war, me, icons, buy);

    internal void OpenOn(uint npc, string faction)
    {
        (Npc, Faction, Status, Rows) = (npc, faction, "", null);
        SetTitle(Factions.Short(faction) + " store");
        Show(true);
    }

    internal void Say(string text) { Status = text; if (Open) Rebuild(); }

    protected override void Fill(VBoxContainer body)
    {
        Shrink();
        bool member = _war.Mine == Faction;
        int standing = _war.Me.With(Faction);
        var head = Styles.Row(12);
        head.AddChild(new FactionPlate(Faction, 40));
        head.AddChild(Styles.Grow(FrontierPanel.Label(member ? $"{Factions.Rank(_war.Me.Rank)}   ·   standing {standing}" : "For members only", 18, member ? FactionMark.Light(Faction) : Styles.Amber)));
        head.AddChild(FrontierPanel.Label(_me.Credits < 0 ? "– CR" : $"{_me.Credits:N0} CR", 24, Styles.Amber));
        body.AddChild(head);
        body.AddChild(FrontierPanel.Label("Made at home from the raw freight our trucks and haulers sent up.", 16, Styles.Dust));
        if (!member) { body.AddChild(FrontierPanel.Label("Join with the recruiter first.", 17, Styles.Cream)); return; }
        if (Rows == null) { body.AddChild(FrontierPanel.Label("Asking for the list...", 17, Styles.Dust)); return; }
        foreach (StoreReply.Row r in Rows)
        {
            bool rank = standing >= r.Rank, can = member && rank && r.Qty > 0 && (_me.Credits < 0 || _me.Credits >= r.Price);
            var slot = new ItemSlot { Defs = _me.Defs, Icons = _icons, Static = true, CellSize = 52 };
            slot.Set(new ItemStack { item = r.Item, qty = 1 });
            string item = r.Item;
            Button buy = FrontierPanel.Button($"{r.Price:N0} CR", can, () => _buy(item, 1));
            buy.Disabled = !can;
            buy.CustomMinimumSize = new Vector2(120, 42);
            Button ten = r.Qty >= 10 && can && _me.Defs.Item(item)?.StackMax >= 10 ? FrontierPanel.Button("×10", false, () => _buy(item, 10)) : null;
            if (ten != null) { ten.CustomMinimumSize = new Vector2(60, 42); ten.Disabled = _me.Credits >= 0 && _me.Credits < 10 * r.Price; }
            string need = rank ? Left(r.Qty) : $"{Factions.Rank(r.Rank)}, standing {r.Rank}, and above   ·   {Left(r.Qty)}";
            body.AddChild(FrontierPanel.Card(rank && r.Qty > 0 ? FactionMark.Light(Faction) : Styles.Dust, slot, _me.Defs.ItemName(r.Item), need, ten, buy));
        }
        body.AddChild(FrontierPanel.Label(Status == "" ? " " : Status, 17, Styles.Amber));

        static string Left(int n) => n > 0 ? $"{n} in store" : "Being made";
    }
}
