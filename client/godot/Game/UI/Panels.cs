// The economy screens and the prompt, in Scrapyard Comic. Views here are
// DUMB: they read state from Character and Interaction (which keep owning
// the data and the reply handling) and hand finished cmd bytes to a Send
// callback — the exact bytes the earlier panels built, so t14's wire trace
// does not move.

using System;
using System.Linq;
using Godot;

namespace SpaceAdventure.Game.UI
{
    /// <summary>
    /// One item card: rarity band on the left edge, name, qty, an optional
    /// action button. The looter identity in 40 lines.
    /// </summary>
    public static class ItemCard
    {
        public static Control Make(string name, int qty, string rarity,
            string note, string actionLabel, Action onAction)
        {
            var sb = new StyleBoxFlat { BgColor = Styles.Steel, BorderColor = Styles.Ink };
            sb.SetBorderWidthAll(2);
            var card = new PanelContainer { CustomMinimumSize = new Vector2(0, 34) };
            card.AddThemeStyleboxOverride("panel", sb);
            var row = Styles.Row(8);
            card.AddChild(row);

            row.AddChild(new ColorRect
            {
                Color = Styles.Rarity(rarity), CustomMinimumSize = new Vector2(5, 0),
                SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore,
            });
            row.AddChild(Styles.Grow(Styles.Display_(qty > 1 ? $"{name}  ×{qty}" : name, 14, Styles.Cream)));
            if (!string.IsNullOrEmpty(note)) row.AddChild(Styles.Display_(note, 12, Styles.Dust));
            if (actionLabel != null)
            {
                var btn = Styles.Button(actionLabel, false, onAction);
                btn.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
                row.AddChild(btn);
                row.AddChild(new Control { CustomMinimumSize = new Vector2(2, 0) });
            }
            return card;
        }
    }

    /// <summary>Bottom-center prompt / notice ("E · talk", refusals).</summary>
    public sealed class PromptView
    {
        private readonly PanelContainer _box;
        private readonly Label _label;

        public PromptView(Control root)
        {
            _box = Styles.Panel(Styles.SkewNone);
            _box.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.PinAt(_box, 0.5f, 0.66f, 0, Control.GrowDirection.Both, Control.GrowDirection.Begin);
            Styles.SetPadding(_box, 14, 4, 14, 6);
            _box.Visible = false;
            _label = Styles.Display_("", 14, Styles.Cream);
            Styles.Body(_box).AddChild(_label);
            root.AddChild(_box);
        }

        /// <summary>`shows` 1..0: how much of it is left, for a hint that fades.</summary>
        public void Set(string text, float shows = 1)
        {
            _box.Visible = !string.IsNullOrEmpty(text);
            _box.Modulate = new Color(1, 1, 1, shows);
            if (_label.Text == (text ?? "")) return;
            _label.Text = text ?? "";
            // Taking what is somebody's must not look like any other key press.
            _label.AddThemeColorOverride("font_color", _label.Text.Contains("STEAL") || _label.Text.Contains("BREAK IN") ? Styles.Danger : Styles.Cream);
        }
    }

    /// <summary>
    /// A centered modal panel with a header; the base for shop/bags/sheet.
    /// </summary>
    /// <summary>
    /// A grip over a panel's header: press to grab, the panel follows the
    /// pointer until release, clamped to the screen. Follows via _Process,
    /// not GuiInput, so a fast drag that leaves the header keeps hold.
    /// </summary>
    public partial class DragHandle : Control
    {
        public Control Target;
        public Control Bounds;
        public System.Action OnDropped;
        private bool _dragging;
        private Vector2 _grab;

        public override void _Ready()
        {
            MouseFilter = MouseFilterEnum.Stop;
            MouseDefaultCursorShape = CursorShape.Move;
        }

        public override void _GuiInput(InputEvent e)
        {
            if (e is InputEventMouseButton mb && mb.ButtonIndex == MouseButton.Left)
            {
                if (mb.Pressed)
                {
                    _dragging = true;
                    _grab = GetGlobalMousePosition() - Target.GlobalPosition;
                    AcceptEvent();
                }
                else if (_dragging) Release();
            }
        }

        public override void _Process(double delta)
        {
            if (!_dragging) return;
            if (!Input.IsMouseButtonPressed(MouseButton.Left)) { Release(); return; }
            Target.GlobalPosition = GetGlobalMousePosition() - _grab;
            Clamp(Target, Bounds);
        }

        private void Release()
        {
            _dragging = false;
            OnDropped?.Invoke();
        }

        /// <summary>Keep the panel in bounds, including after a layout or resolution change.</summary>
        public static void Clamp(Control target, Control bounds)
        {
            if (target == null || bounds == null) return;
            Vector2 size = target.Size * target.Scale;
            Vector2 max = bounds.Size - size;
            Vector2 p = target.GlobalPosition;
            target.GlobalPosition = new Vector2(Mathf.Clamp(p.X, 0f, Mathf.Max(0f, max.X)), Mathf.Clamp(p.Y, 0f, Mathf.Max(0f, max.Y)));
        }
    }

    /// <summary>
    /// Where a panel was left: user://sa.cfg [panels] key = position. Shared
    /// by the modals and the map, which is not a modal.
    /// </summary>
    public static class PanelMemory
    {
        private const string ConfigPath = "user://sa.cfg";

        /// <summary>Puts the title label's grip on a panel: drag + save.</summary>
        public static void Grip(PanelContainer box, Control root, string key, VBoxContainer header)
        {
            var grip = new DragHandle { Target = box, Bounds = root, OnDropped = () => Save(box, key) };
            header.GetChild<Control>(0).AddChild(grip);
            grip.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        }

        public static void Restore(Control box, Control root, string key, ref bool restored)
        {
            if (restored) { DragHandle.Clamp(box, root); return; }
            restored = true;
            var cf = new ConfigFile();
            if (cf.Load(ConfigPath) != Error.Ok) return;
            if (!cf.HasSectionKey("panels", key)) return;
            Vector2 at = cf.GetValue("panels", key).AsVector2();
            // Deferred: the panel's size is known only after a layout pass.
            box.CallDeferred(Control.MethodName.SetPosition, at);
            Callable.From(() => DragHandle.Clamp(box, root)).CallDeferred();
        }

        public static void Save(Control box, string key)
        {
            var cf = new ConfigFile();
            cf.Load(ConfigPath);
            cf.SetValue("panels", key, box.Position);
            cf.Save(ConfigPath);
        }
    }

    // Both halves use the same viewport midpoint, including on ultrawide displays.
    internal static class BackpackLayout
    {
        public const int Bag = 1024, Gap = 20, Companion = 826;
        public const int Width = Bag + Gap + Companion;

        public static void Place(Control panel, int left, int width)
        {
            panel.SetAnchorsPreset(Control.LayoutPreset.Center);
            panel.GrowHorizontal = left < 0 ? Control.GrowDirection.Begin : Control.GrowDirection.End;
            panel.GrowVertical = Control.GrowDirection.Both;
            panel.OffsetLeft = left;
            panel.OffsetRight = left + width;
            panel.OffsetTop = -388;
            panel.OffsetBottom = 388;
            if (width==Companion || width==Bag && left==-Width/2)
            {
                panel.SetMeta("backpack_pair",true);
                if (panel.GetParentControl() is Control parent) GameUI.FitPair(parent);
            }
        }
    }

    public abstract class ModalView
    {
        protected readonly PanelContainer Box;
        private readonly VBoxContainer _body;

        private readonly Control _root;
        private readonly string _key;
        private readonly bool _paired;

        protected ModalView(Control root, string title, float width, float top = 0.18f, float left = 0.5f, string category = null)
        {
            _root = root;
            _paired = this is BenchView or ShopView or LootView;
            _key = (category == null ? "" : "frontier_") + title.ToLowerInvariant().Replace(' ', '_');
            Box = Styles.Panel(Styles.SkewNone);
            var surface=FrontierHud.Surface(category != null);
            surface.ContentMarginLeft=surface.ContentMarginRight=14;
            surface.ContentMarginTop=surface.ContentMarginBottom=11;
            Box.AddThemeStyleboxOverride("panel",surface);
            Styles.PinAt(Box, left, top, width);
            Box.Visible = false;
            VBoxContainer stack = Styles.Body(Box);
            if (category != null)
            {
                surface.ContentMarginLeft = surface.ContentMarginRight = 24;
                surface.ContentMarginTop = surface.ContentMarginBottom = 20;
                var strip = Styles.Row();
                strip.AddChild(Styles.Grow(FrontierHud.Line(category, 15, true)));
                if (this is MenuPage page && this is not GameMenuView)
                    strip.AddChild(FrontierPanel.Button("[ Esc ]   Back", false, () => page.Back?.Invoke()));
                else strip.AddChild(FrontierPanel.Label("[ Esc ]   Close", 15, Styles.Dust));
                stack.AddChild(strip);
            }
            VBoxContainer header = category != null ? FrontierPanel.Heading(title) : Styles.Header(title);
            _title = header.GetChild<Label>(0);
            if (category != null)
            {
                GameUI.FontSize(_title,27);
                _title.AddThemeColorOverride("font_color", new Color(FrontierPanel.White));
            }
            stack.AddChild(header);
            // The header is the grip: drag the panel anywhere, and it stays
            // there across sessions (user://sa.cfg [panels]).
            // Parented to the title LABEL, not the header container: a
            // container lays its children out, and the grip would become a
            // zero-height row that nothing can press.
            if (!_paired && this is not MenuPage) PanelMemory.Grip(Box, root, _key, header);
            _body = Styles.Column(category != null ? 8 : 2);
            stack.AddChild(_body);
            root.AddChild(Box);
            GameUI.FitPanel(Box,()=>_paired,this is MenuPage);
        }

        public virtual bool Open => Box.Visible;

        private readonly Label _title;
        /// <summary>Renames the header (one panel serving two stations).</summary>
        protected void SetTitle(string title) { if (_title != null) _title.Text = title.ToUpperInvariant(); }

        public virtual void Show(bool on)
        {
            if (Box.Visible != on) Styles.Sound?.Invoke(on ? "ui.open" : "ui.close");
            Box.Visible = on;
            if (on)
            {
                Rebuild();
                Box.MoveToFront();
                if (_paired) DockRight();
                else if (this is not MenuPage) RestorePosition();
            }
        }

        protected void DockRight()
        {
            BackpackLayout.Place(Box, BackpackLayout.Width / 2 - BackpackLayout.Companion, BackpackLayout.Companion);
        }

        private void RestorePosition() => PanelMemory.Restore(Box, _root, _key, ref _restored);
        private bool _restored;
        private void SavePosition() => PanelMemory.Save(Box, _key);

        /// <summary>Screen position, for the rig's drag proof.</summary>
        public Vector2 Position => Box.Position;
        public Vector2 HeaderCentre => Box.GlobalPosition + new Vector2(Box.Size.X * 0.5f, 18f);

        /// <summary>Clears and repopulates the body from current state.</summary>
        public virtual void Rebuild()
        {
            foreach (Node child in _body.GetChildren())
            {
                _body.RemoveChild(child);
                child.QueueFree();
            }
            Fill(_body);
        }

        protected abstract void Fill(VBoxContainer body);

        /// <summary>After a rebuild: no taller than what is in it now, once its lines have been laid out.</summary>
        protected async void Shrink()
        {
            for (int i = 0; i < 3; i++)
            {
                await Box.ToSignal(Box.GetTree(), SceneTree.SignalName.ProcessFrame);
                if (!GodotObject.IsInstanceValid(Box) || !Box.IsInsideTree()) return;
            }
            Box.Size = new Vector2(Box.Size.X, 0);
        }

        protected Label Line(VBoxContainer body, string text, Color color, int size = 13)
        {
            var l = this is ShopView or JournalView or BenchView
                ? FrontierPanel.Label(text, size, color) : Styles.Display_(text, size, color);
            body.AddChild(l);
            return l;
        }

        /// <summary>A row with a growing label and trailing buttons.</summary>
        protected static HBoxContainer LabelRow(VBoxContainer body, string text, int size, Color color)
        {
            var row = Styles.Row(6);
            row.AddChild(Styles.Grow(Styles.Display_(text, size, color)));
            body.AddChild(row);
            return row;
        }
    }

    /// <summary>The shop: stock cards with prices, wallet, carrying list.</summary>
    public sealed class ShopView : ModalView
    {
        private readonly Character _character;
        private readonly Interaction _interact;
        private readonly Icons _icons;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;

        public ShopView(Control root, Character character, Interaction interact, Icons icons,
            Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Shopkeeper Mira", 800, 0.13f, category: "M A R K E T    /    TRADE")
        {
            _character = character;
            _interact = interact;
            _icons = icons;
            _nextSeq = nextSeq;
            _send = send;
        }

        /// <summary>
        /// Where the stock list is scrolled to, kept across rebuilds. A buy
        /// rebuilds the panel twice (the click, then the server's reply), so
        /// this is fed by the scrollbar's own value changes -- never read
        /// back from a fresh box, which starts at 0 -- and restored once the
        /// new bar has a range to restore into.
        /// </summary>
        private int _scrollAt;
        private ScrollContainer _scrollBox;

        /// <summary>The rig's scroll proof: where the list is, and a way to move it.</summary>
        public int ScrollOffset => _scrollBox != null && GodotObject.IsInstanceValid(_scrollBox) ? _scrollBox.ScrollVertical : -1;
        public void ScrollTo(int px) { if (_scrollBox != null && GodotObject.IsInstanceValid(_scrollBox)) _scrollBox.ScrollVertical = px; }
        /// <summary>Phase 33 rig: scroll the stock list so row `index` is at the top.</summary>
        public void ScrollToRow(int index)
        {
            if (_scrollBox == null || !GodotObject.IsInstanceValid(_scrollBox) || _scrollBox.GetChildCount() == 0) return;
            if (_scrollBox.GetChild(0) is Control list && index >= 0 && index < list.GetChildCount() && list.GetChild(index) is Control row)
                _scrollBox.ScrollVertical = (int)row.Position.Y;
        }

        /// <summary>Phase 13: STOCK or BUYBACK, WoW's two tabs.</summary>
        internal Action OpenMarket;
        private bool _buybackTab, _affordable;
        private string query = "";
        private int sort;
        internal bool Editing => Open && Box.GetViewport().GuiGetFocusOwner() is LineEdit line && Box.IsAncestorOf(line);

        internal static bool Matches(string name,string kind,string slot,string phrase) =>
            $"{name} {kind} {slot}".Contains(phrase.Trim(),StringComparison.OrdinalIgnoreCase);
        /// <summary>The rig's tab switch.</summary>
        public void ShowBuyback(bool on) { _buybackTab = on; if (Open) Rebuild(); }

        protected override void Fill(VBoxContainer body)
        {
            long credits = _character.Credits;
            var head = Styles.Row(8);
            head.AddChild(FrontierPanel.Button("Player market",false,() => OpenMarket?.Invoke()));
            head.AddChild(FrontierPanel.Button("Stock", !_buybackTab, () => { _buybackTab = false; Rebuild(); }));
            head.AddChild(FrontierPanel.Button("Buyback", _buybackTab, () => { _buybackTab = true; Rebuild(); }));
            if (!_buybackTab)
                head.AddChild(FrontierPanel.Button("Affordable only", _affordable, () => { _affordable = !_affordable; _scrollAt = 0; Rebuild(); }));
            head.AddChild(Styles.Grow(new Control()));
            head.AddChild(FrontierPanel.Label(credits < 0 ? "— CR" : $"{credits:N0} CR", 22, Styles.Amber));
            body.AddChild(head);
            body.AddChild(Styles.Gap(4));

            if (_buybackTab) { FillBuyback(body); return; }
            var stock = _interact.Stock;
            if (stock != null)
            {
                var filters = Styles.Row(8);
                body.AddChild(filters);
                var search = new LineEdit { Text=query, PlaceholderText="Find item, type or slot",MaxLength=60 };
                GameUI.Search(search);
                filters.AddChild(Styles.Grow(search));
                var order = new OptionButton();
                foreach (var title in new[]{"Shop order","Lowest price","Highest price","Name"}) order.AddItem(title);
                order.Selected=sort;
                order.ItemSelected += value=> { sort=(int)value; _scrollAt=0; Rebuild(); };
                filters.AddChild(order);
                var count = GameUI.Text(filters,"",GameUI.Ice,17);
                // Ten items of stock at 76 px each outrun a 720p frame: the
                // list scrolls inside a fixed height, the wallet stays put.
                var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 480), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
                _scrollBox = scroll;
                VScrollBar bar = scroll.GetVScrollBar();
                int want = _scrollAt;
                bool restored = want == 0;
                void Restore()
                {
                    if (restored || bar.MaxValue <= bar.Page) return;
                    restored = true;
                    scroll.ScrollVertical = want;
                }
                bar.Changed += Restore;
                bar.ValueChanged += v => { if (restored) _scrollAt = (int)v; };
                var list = Styles.Column(8);
                list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
                scroll.AddChild(list);
                var shown = sort switch {
                    1 => stock.OrderBy(e=>e.price),
                    2 => stock.OrderByDescending(e=>e.price),
                    3 => stock.OrderBy(e=>_character.Defs.ItemName(e.Display)),
                    _ => stock.AsEnumerable()
                };
                var cards = new System.Collections.Generic.List<(Control card,string name,string kind,string slot)>();
                foreach (var e in shown)
                {
                    // Phase 29: a skinned row is the base item in that look: drawn as the skin, bought with it.
                    string item = e.Display;
                    int price = e.price;
                    SpaceAdventure.Net.Defs defs = _character.Defs;
                    var slot = new ItemSlot { Defs = defs, Icons = _icons, Static = true, Locker = true, CellSize = 62, Item = item, Qty = 1 };
                    bool owned = _character.Equipped.ContainsValue(item);
                    bool canAfford = credits < 0 || credits >= price;
                    // Phase 33: a capped row (the vendor's basic materials) says what today leaves.
                    string daily = _interact.DailyNote(e);
                    bool soldOut = daily == "sold out today";
                    if (_affordable && (!canAfford || soldOut)) continue;
                    Control buy = canAfford && !soldOut
                        ? FrontierPanel.Button("Buy 1", true, () => { _send(_interact.BuyCmd(_nextSeq(), e.item, price, e.skin)); Rebuild(); })
                        : FrontierPanel.Label(soldOut ? "Sold out" : $"Need {price - credits} CR", 15, Styles.Dust);
                    int bulk = Interaction.BulkQty(defs.Item(e.item)?.StackMax ?? 1, price, credits, e.daily, _interact.DailyLeftFor(e));
                    if (bulk > 0 && !soldOut)
                    {
                        var both = Styles.Column(2);
                        both.AddChild(buy);
                        both.AddChild(FrontierPanel.Button($"{bulk} for {bulk * price} CR", false, () => { _send(_interact.BuyCmd(_nextSeq(), e.item, price, e.skin, bulk)); Rebuild(); }));
                        buy = both;
                    }
                    var priceLab = FrontierPanel.Label($"{price:N0} CR", 20, canAfford ? Styles.Amber : Styles.Dust);
                    priceLab.CustomMinimumSize = new Vector2(96, 0);
                    priceLab.HorizontalAlignment = HorizontalAlignment.Right;
                    Control priceCol = priceLab;
                    if (daily != "")
                    {
                        var col = Styles.Column(0);
                        col.AddChild(priceLab);
                        var left = FrontierPanel.Label(daily, 11, soldOut ? Styles.Danger : Styles.Dust);
                        left.HorizontalAlignment = HorizontalAlignment.Right;
                        col.AddChild(left);
                        priceCol = col;
                    }
                    var def = defs.Item(item);
                    int held = _character.Inventory?.Where(st=>st.Display==item).Sum(st=>st.IsInstance ? 1 : st.qty) ?? 0;
                    var card = FrontierPanel.Card(Styles.Rarity(defs.ItemRarity(item)), slot,
                        defs.ItemName(item) + (owned ? "  ·  equipped" : held > 0 ? $"  ·  own {held}" : ""),
                        def?.Desc ?? "", priceCol, buy);
                    if (canAfford && credits>=0 && !soldOut) buy.TooltipText=$"After buying one    {(credits-price):N0} CR";
                    list.AddChild(card);
                    cards.Add((card,defs.ItemName(item),def?.Kind,def?.Slot));
                }
                var empty = GameUI.Text(list,"",GameUI.Soft,18,true);
                void Filter()
                {
                    int n=0;
                    foreach (var row in cards)
                    {
                        row.card.Visible = Matches(row.name,row.kind,row.slot,query);
                        if (row.card.Visible) n++;
                    }
                    count.Text=$"{n} / {stock.Length}";
                    empty.Visible=n==0;
                    empty.Text=_affordable ? "No matches within budget. Clear search or turn off Affordable only." : "No matches. Try a shorter item name.";
                }
                search.TextChanged += value=> { query=value; _scrollAt=scroll.ScrollVertical=0; Filter(); };
                Filter();
                body.AddChild(scroll);
            }
            if (!string.IsNullOrEmpty(_interact.Status))
                Line(body, _interact.Status, Styles.Dust);
            body.AddChild(Styles.Gap(4));
            Line(body, "Right-click a backpack item to sell one   •   Shift + right-click to sell the stack", Styles.Dust);
        }

        /// <summary>What was sold this session, newest first, each at what the shop paid.</summary>
        private void FillBuyback(VBoxContainer body)
        {
            var entries = _interact.Buyback;
            var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 504), HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            var list = Styles.Column(8);
            list.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            scroll.AddChild(list);
            if (entries == null || entries.Length == 0)
                GameUI.Text(list,"No sales this session. Right-click a backpack item to sell it.",GameUI.Soft,18,true);
            else
                for (int i = entries.Length - 1; i >= 0; i--)
                {
                    var e = entries[i];
                    string item = e.Display;
                    SpaceAdventure.Net.Defs defs = _character.Defs;
                    // Phase 29: an instance row is that very item (its quality and maker on hover), bought back by uid.
                    var slot = new ItemSlot { Defs = defs, Icons = _icons, Static = true, Locker = true, CellSize = 62, Item = item, Qty = e.qty, Inst = e };
                    bool canAfford = _character.Credits < 0 || _character.Credits >= e.price;
                    Control back = canAfford
                        ? FrontierPanel.Button("Buy back", true, () => { _send(_interact.BuybackCmd(_nextSeq(), e)); Rebuild(); })
                        : FrontierPanel.Label($"Need {e.price-_character.Credits:N0} CR", 17, Styles.Danger);
                    var priceLab = FrontierPanel.Label($"{e.price} CR", 17, canAfford ? Styles.Amber : Styles.Dust);
                    priceLab.CustomMinimumSize = new Vector2(60, 0);
                    priceLab.HorizontalAlignment = HorizontalAlignment.Right;
                    list.AddChild(FrontierPanel.Card(Styles.Rarity(defs.ItemRarity(item)), slot,
                        defs.ItemName(item) + (e.qty > 1 ? $"  ×{e.qty}" : ""),
                        e.IsInstance ? $"{Net.Defs.QualityTier(e.quality)} quality {e.quality}   ·   Durability {e.dur} / {e.dur_max}" :
                        $"Sold this session   ·   {e.price / (double)Math.Max(1,e.qty):N2} CR each", priceLab, back));
                }
            body.AddChild(scroll);
            if (!string.IsNullOrEmpty(_interact.Status)) Line(body, _interact.Status, Styles.Dust);
            body.AddChild(Styles.Gap(4));
            GameUI.Text(body,"Last 12 sales at the original price. Buy them back before logging out.",GameUI.Soft,17,true);
        }

        /// <summary>
        /// Phase 12 task 15: the SELL side. One compact row per carried
        /// stack the shop will take (SellPrice > 0) that is not on the
        /// body; click sells one, shift-click the whole stack. The price
        /// shown is the BASE price -- the server may pay more (the
        /// Scavenging→Commerce synergy), so the header says so.
        /// </summary>
    }

    /// <summary>
    /// Centered pages in the Escape menu share the same backdrop and navigation.
    /// </summary>
    public abstract class MenuPage : ModalView
    {
        private readonly ColorRect shade = new() { Color = new Color("020e1c99"), Visible = false };
        private readonly int width;
        public System.Action Back;

        protected MenuPage(Control root, string title, int width, string category)
            : base(root, title, width, .5f, category: category)
        {
            this.width = width;
            root.AddChild(shade);
            shade.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        }

        public override void Show(bool on)
        {
            shade.Visible = on;
            if (on) shade.MoveToFront();
            base.Show(on);
            if (on) Styles.PinAt(Box, .5f, .5f, width, growV: Control.GrowDirection.Both);
        }

        protected static VBoxContainer Section(HBoxContainer parent, string title)
        {
            var column = GameUI.Card(parent,18);
            column.AddChild(FrontierPanel.Heading(title));
            return column;
        }
    }

    public sealed class GameMenuView : MenuPage
    {
        private readonly System.Action _onQuit;
        private readonly System.Action _onSettings;
        private readonly System.Action _onCharacters;
        private readonly System.Func<bool> _hasCharacters;
        private readonly System.Action _onControls;

        /// <param name="onCharacters">Leave the world for the character select (playtest ask 2026-10-08); shown only while <paramref name="hasCharacters"/> says a select exists to go back to (a signed-in session, not a rig token).</param>
        public GameMenuView(Control root, System.Action onQuit, System.Action onSettings = null,
                            System.Action onCharacters = null, System.Func<bool> hasCharacters = null,
                            System.Action onControls = null)
            : base(root, "Game menu", 464, "S U N W A R D    /    D I V I D E")
        {
            _onQuit = onQuit;
            _onSettings = onSettings;
            _onCharacters = onCharacters;
            _hasCharacters = hasCharacters;
            _onControls = onControls;
        }

        protected override void Fill(VBoxContainer body)
        {
            Button ActionRow(string text, System.Action action, bool primary = false)
            {
                var button = FrontierPanel.Button(text, primary, action);
                button.CustomMinimumSize = new(0, 54);
                GameUI.FontSize(button,19);
                body.AddChild(button);
                return button;
            }

            body.AddChild(Styles.Gap(4));
            ActionRow("Return to game", () => Show(false), true);
            if (_onSettings != null) ActionRow("Settings", () => { Show(false); _onSettings(); });
            if (_onControls != null) ActionRow("Controls", () => { Show(false); _onControls(); });
            body.AddChild(Styles.Gap(8));
            body.AddChild(FrontierPanel.Heading("Session"));
            if (_onCharacters != null && (_hasCharacters?.Invoke() ?? true))
                ActionRow("Return to character select", () => { Show(false); _onCharacters(); }).Name = "ReturnToCharacters";
            var quit = ActionRow("Quit game", _onQuit);
            quit.AddThemeColorOverride("font_color", new Color("ffac99"));
            body.AddChild(Styles.Gap(6));
            var note = FrontierPanel.Label("The world stays live while this menu is open.", 16, Styles.Dust);
            note.HorizontalAlignment = HorizontalAlignment.Center;
            body.AddChild(note);
        }
    }
}
