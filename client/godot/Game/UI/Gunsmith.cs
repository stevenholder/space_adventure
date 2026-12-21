// Phase 32 the gunsmith (GDD "Weapon customization", C247): a bag weapon
// drawn large with its fitted parts, its slots, what in the bag fits each,
// and the stat change a candidate would make BEFORE it is fitted — the
// would-be numbers come from the same fold the server runs
// (client/shared/Core/WeaponFold.cs), so the preview is the result. FIT and
// STRIP send op 0x0022, the ammo row op 0x0023; the reply's bag and worn map
// land in Character and the panel rebuilds (Boot.Phase32).
//
// Opened with N (Binds "gunsmith"), or shift + right-click on a weapon in the
// backpack or on the doll's WEAPON slot.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    /// <summary>Display rules shared by the gunsmith and the weapon tooltips.</summary>
    public static class GunsmithRules
    {
        /// <summary>The quality tier's colour: crude dust, standard cream, fine good, superior shield, masterwork amber.</summary>
        public static Color TierColor(int q) => Defs.QualityTier(q) switch
        {
            "Crude" => Styles.Dust,
            "Standard" => Styles.Cream,
            "Fine" => Styles.Good,
            "Superior" => Styles.Shield,
            "Masterwork" => Styles.Amber,
            _ => Styles.Dust,
        };

        public static string SlotLabel(string slot) => slot switch { "underbarrel" => "UNDER", _ => slot.ToUpperInvariant() };

        /// <summary>One stat row: label, value, whether higher is better (null: neither), format.</summary>
        public readonly struct Stat
        {
            public readonly string Label, Unit;
            public readonly Func<WeaponDef, double> Of;
            public readonly bool? HigherGood;
            public readonly string Fmt;
            public Stat(string label, Func<WeaponDef, double> of, bool? higherGood, string fmt, string unit = "")
            { Label = label; Of = of; HigherGood = higherGood; Fmt = fmt; Unit = unit; }
        }

        /// <summary>The panel's stat list (ADS / hip spread are the resting cone aimed / at the hip, deg).</summary>
        public static readonly Stat[] Stats =
        {
            new Stat("damage", w => w.Damage, true, "0"),
            new Stat("magazine", w => w.Magazine, true, "0"),
            new Stat("reload", w => w.ReloadTime, false, "0.00", " s"),
            new Stat("ADS spread", w => w.SpreadBase * w.SpreadAds, false, "0.000", "°"),
            new Stat("hip spread", w => w.SpreadBase * (w.SpreadHip > 0 ? w.SpreadHip : 1), false, "0.00", "°"),
            new Stat("bloom / shot", w => w.SpreadPerShot, false, "0.000", "°"),
            new Stat("recoil climb", w => w.RecoilV, false, "0.000", "°"),
            new Stat("recoil side", w => w.RecoilH, false, "0.000", "°"),
            new Stat("ADS time", w => w.AdsTime, false, "0.000", " s"),
            new Stat("zoom", w => w.Zoom, null, "0.#", "×"),
            new Stat("sound radius", w => w.SoundRadius, false, "0.0", " m"),
            new Stat("falloff start", w => w.FalloffStart, true, "0.0", " m"),
            new Stat("falloff end", w => w.FalloffEnd, true, "0.0", " m"),
            new Stat("penetration", w => w.Pen, true, "0.#"),
        };

        /// <summary>The weapon tooltip's Phase 32 lines: what is fitted, slot by slot, and the loaded ammo.</summary>
        public static void TipLines(VBoxContainer body, Defs defs, ItemStack inst)
        {
            ItemDef def = defs?.Item(inst?.item);
            if (def?.Weapon == null || inst == null) return;
            foreach (string slot in WeaponFold.SlotsOf(defs, inst.item))
            {
                ItemStack m = inst.mods?.Find(x => x?.slot == slot);
                body.AddChild(Styles.Display_(m == null ? $"{SlotLabel(slot)}  ·  —" : $"{SlotLabel(slot)}  ·  {defs.ItemName(m.item)}  ·  {Defs.QualityTier(m.quality)}",
                    12, m == null ? Styles.Dust : TierColor(m.quality)));
            }
            string ammo = string.IsNullOrEmpty(inst.ammo) ? def.Weapon.AmmoItem : inst.ammo;
            if (!string.IsNullOrEmpty(ammo)) body.AddChild(Styles.Display_($"loaded: {defs.ItemName(ammo)}", 12, Styles.Amber));
            if (WeaponFold.SlotsOf(defs, inst.item).Count > 0) body.AddChild(Styles.Display_("shift right-click: gunsmith (N)", 12, Styles.Dust));
        }
    }

    /// <summary>The gun drawn large in its own lit world (as the sheet doll is), turned slowly; its fitted parts on it.</summary>
    public sealed class GunStage
    {
        public readonly SubViewportContainer View;
        private readonly Node3D _turn;
        private readonly Camera3D _cam;
        private readonly AssetRegistry _assets;
        private Node3D _gun;
        private string _gunAsset = "";
        public float Yaw = -0.35f;

        public GunStage(AssetRegistry assets, int width, int height)
        {
            _assets = assets;
            View = new SubViewportContainer { Stretch = true, CustomMinimumSize = new Vector2(width, height), MouseFilter = Control.MouseFilterEnum.Stop };
            View.GuiInput += e =>
            {
                if (e is InputEventMouseMotion m && (m.ButtonMask & MouseButtonMask.Left) != 0) Yaw += m.Relative.X * 0.01f;
            };
            var vp = new SubViewport { OwnWorld3D = true, TransparentBg = true, RenderTargetUpdateMode = SubViewport.UpdateMode.Always, Size = new Vector2I(width, height) };
            View.AddChild(vp);
            _cam = new Camera3D { Fov = 30f, Near = 0.02f, Far = 20f };
            vp.AddChild(_cam);
            _cam.Current = true;
            var key = new DirectionalLight3D { LightEnergy = 1.4f, ShadowEnabled = false };
            key.Basis = Basis.LookingAt(new Vector3(-0.4f, -0.6f, -0.7f), Vector3.Up);
            vp.AddChild(key);
            var fill = new DirectionalLight3D { LightEnergy = 0.6f, ShadowEnabled = false };
            fill.Basis = Basis.LookingAt(new Vector3(0.8f, -0.1f, 0.5f), Vector3.Up);
            vp.AddChild(fill);
            vp.AddChild(new WorldEnvironment { Environment = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color, BackgroundColor = new Color(0, 0, 0, 0),
                AmbientLightSource = Godot.Environment.AmbientSource.Color, AmbientLightColor = new Color(0.4f, 0.41f, 0.47f), AmbientLightEnergy = 1f,
            } });
            _turn = new Node3D();
            vp.AddChild(_turn);
        }

        /// <summary>The gun model on the stage, fitted with `ids`.</summary>
        public void Show(string asset, Defs defs, IReadOnlyList<string> ids)
        {
            asset ??= "";
            if (asset != _gunAsset || _gun == null || !GodotObject.IsInstanceValid(_gun))
            {
                _gun?.QueueFree();
                _gun = null;
                _gunAsset = asset;
                if (asset != "") _assets.Attach(asset, _turn, g => _gun = g);
            }
            if (_gun != null && WeaponMods.Fit(_assets, defs, _gun, ids)) FrameCamera();
        }

        public Node3D Gun => _gun;

        /// <summary>Camera from the gun's right side, a little above, the whole fitted gun in view.</summary>
        private void FrameCamera()
        {
            Aabb box = new Aabb();
            bool any = false;
            foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(_gun))
            {
                if (mi.Mesh == null) continue;
                Transform3D t = WeaponMods.RelTo(_gun, mi);
                Aabb b = t * mi.Mesh.GetAabb();
                box = any ? box.Merge(b) : b;
                any = true;
            }
            foreach (Node3D a in WeaponMods.Attachments(_gun))
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(a))
                {
                    if (mi.Mesh == null) continue;
                    Aabb b = WeaponMods.RelTo(_gun, mi) * mi.Mesh.GetAabb();
                    box = any ? box.Merge(b) : b;
                    any = true;
                }
            if (!any) return;
            _gun.Position = -box.GetCenter();
            float len = Mathf.Max(box.Size.Z, Mathf.Max(box.Size.Y * 2.2f, 0.2f));
            float dist = len * 0.5f / Mathf.Tan(Mathf.DegToRad(_cam.Fov * 0.5f)) * 0.62f;
            _cam.Position = new Vector3(dist, dist * 0.18f, 0f);
            _cam.Basis = Basis.LookingAt(-_cam.Position, Vector3.Up);
        }

        public void Tick(float dt) { _turn.Rotation = new Vector3(0f, Yaw, 0f); }
    }

    /// <summary>The gunsmith panel.</summary>
    public sealed class GunsmithView : ModalView
    {
        private readonly Character _character;
        private readonly Icons _icons;
        private readonly AssetRegistry _assets;
        private readonly Func<ushort> _nextSeq;
        private readonly Action<byte[]> _send;
        private GunStage _stage;

        /// <summary>The bag weapon being worked on (by uid; 0 = the worn primary).</summary>
        public long WeaponUid;
        /// <summary>The slot picked, and the bag attachment picked for it (0 = none: the deltas show stripping).</summary>
        public string SelSlot = "";
        public long SelAttach;
        /// <summary>The last status line (a refusal's words, "fitted …").</summary>
        public string Status = "";

        public GunsmithView(Control root, Character character, Icons icons, AssetRegistry assets, Func<ushort> nextSeq, Action<byte[]> send)
            : base(root, "Gunsmith", 1080, 0.08f, 0.5f)
        {
            _character = character;
            _icons = icons;
            _assets = assets;
            _nextSeq = nextSeq;
            _send = send;
        }

        private Defs D => _character.Defs;

        /// <summary>Every carried weapon instance with attachment slots.</summary>
        public List<ItemStack> Weapons()
        {
            var l = new List<ItemStack>();
            if (_character.Inventory != null)
                foreach (ItemStack st in _character.Inventory)
                    if (st != null && st.IsInstance && WeaponFold.SlotsOf(D, st.item).Count > 0) l.Add(st);
            return l;
        }

        /// <summary>The weapon worked on: WeaponUid's, else the worn primary, else the first carried.</summary>
        public ItemStack Weapon()
        {
            List<ItemStack> ws = Weapons();
            ItemStack w = ws.Find(x => x.uid == WeaponUid);
            if (w == null && _character.EquippedInst.TryGetValue("primary", out ItemStack p)) w = ws.Find(x => x.uid == p.uid);
            return w ?? (ws.Count > 0 ? ws[0] : null);
        }

        /// <summary>Bag attachments that fit `slot` of the weapon (unfitted instances), best quality first.</summary>
        public List<ItemStack> Candidates(ItemStack weapon, string slot)
        {
            var l = new List<ItemStack>();
            if (weapon == null || _character.Inventory == null) return l;
            foreach (ItemStack st in _character.Inventory)
                if (st != null && st.IsInstance && WeaponFold.Fits(D, weapon.item, slot, st.item)) l.Add(st);
            l.Sort((a, b) => b.quality.CompareTo(a.quality));
            return l;
        }

        public static ItemStack FittedIn(ItemStack weapon, string slot) => weapon?.mods?.Find(m => m?.slot == slot);

        /// <summary>The weapon as it would be with `attach` in `slot` (null attach: the slot stripped), folded.</summary>
        public WeaponDef WouldBe(ItemStack weapon, string slot, ItemStack attach)
        {
            var mods = new List<FittedMod>();
            if (weapon?.mods != null) foreach (ItemStack m in weapon.mods) if (m != null && m.slot != slot) mods.Add(new FittedMod(m.item, m.quality, m.slot));
            if (attach != null) mods.Add(new FittedMod(attach.item, attach.quality, slot));
            return WeaponFold.Fold(D, weapon.item, weapon.quality, weapon.dur, weapon.dur_max, weapon.uid, mods, weapon.ammo);
        }

        /// <summary>Opens on a weapon (null: the worn one; a pending swap's gun while one runs).</summary>
        public void OpenOn(ItemStack weapon)
        {
            WeaponUid = weapon?.uid ?? (Swap.Pending ? Swap.Weapon : 0);
            SelSlot = "";
            SelAttach = 0;
            if (!Swap.Pending) Status = ""; // a running swap keeps its line across close / reopen
            Show(true);
        }

        /// <summary>Picks a slot and (optionally) a candidate, for the deltas.</summary>
        public void Select(string slot, long attach)
        {
            SelSlot = slot ?? "";
            SelAttach = attach;
            Rebuild();
        }

        public void Tick(float dt) => _stage?.Tick(dt);

        /// <summary>
        /// A SWAP in flight (#155): the strip's seq, the gun, the slot and the
        /// replacement, recorded when it was sent. Only the strip's own reply
        /// moves it on, and the fit goes to the recorded gun and slot whatever
        /// the panel shows by then.
        /// </summary>
        public readonly GunsmithSwap Swap = new GunsmithSwap();
        private string _swapOld = "", _swapNew = "";

        public const string SwapBusy = "a swap is in progress: wait for it to finish";
        public const string WaitBusy = "wait for the last change to finish";

        /// <summary>
        /// How long an unanswered gunsmith cmd (or a swap's step) holds the
        /// panel before it is given up on, seconds. The server answers every
        /// cmd on the tick it arrives, so 10 s only ever trips on a lost reply.
        /// </summary>
        public const double ReplyTimeout = 10.0;

        /// <summary>The clock (Boot: Clock.Now); the selftest drives its own.</summary>
        public Func<double> Now = () => 0;

        // A plain FIT / STRIP / ammo cmd not yet answered, by its seq + opcode.
        private bool _waiting;
        private ushort _waitSeq, _waitOp;
        private double _waitSince, _swapSince;

        /// <summary>A gunsmith cmd is out (a plain one, or a swap's step): further changes wait.</summary>
        public bool AwaitingReply => _waiting || Swap.Pending;

        private void Await(ushort seq, ushort op) { _waiting = true; _waitSeq = seq; _waitOp = op; _waitSince = Now(); }

        /// <summary>Per frame (and before any action): an answer overdue by ReplyTimeout is given up on, said so.</summary>
        public void Expire()
        {
            double now = Now();
            bool changed = false;
            if (_waiting && now - _waitSince > ReplyTimeout)
            {
                _waiting = false;
                Status = $"no reply to the last change after {ReplyTimeout:0} s: check the gun";
                changed = true;
            }
            if (Swap.Pending && now - _swapSince > ReplyTimeout)
            {
                bool stripping = Swap.State == GunsmithSwap.Step.Stripping;
                Swap.Clear();
                Status = stripping
                    ? $"no reply to the swap after {ReplyTimeout:0} s: check the gun ({D.ItemName(_swapOld)} may or may not be off)"
                    : $"no reply to the swap after {ReplyTimeout:0} s: {D.ItemName(_swapOld)} is off, {D.ItemName(_swapNew)} may not be fitted: check the gun";
                changed = true;
            }
            if (changed && Open) Rebuild();
        }

        /// <summary>
        /// A mod / ammo reply (Boot.Phase32) by its echoed seq and opcode: the
        /// status line, and the swap's next step when it is the swap's reply.
        /// Returns the line for the HUD notice.
        /// </summary>
        public string OnResult(ushort seq, ushort op, bool ok, string words)
        {
            if (_waiting && seq == _waitSeq && op == _waitOp) _waiting = false;
            string slot = GunsmithRules.SlotLabel(Swap.Slot);
            switch (Swap.OnReply(seq, op, ok))
            {
                case GunsmithSwap.Outcome.Unrelated:
                    if (!Swap.Pending) Status = words; // a running swap keeps its line
                    break;
                case GunsmithSwap.Outcome.StripRefused:
                    Status = $"swap stopped: {words} (nothing changed)";
                    words = Status;
                    break;
                case GunsmithSwap.Outcome.FitNext:
                    Status = ContinueSwap();
                    words = Status;
                    break;
                case GunsmithSwap.Outcome.Swapped:
                    Status = $"fitted {D.ItemName(_swapNew)} in {slot} ({D.ItemName(_swapOld)} back in the bag)";
                    words = Status;
                    break;
                case GunsmithSwap.Outcome.FitRefused:
                    Status = Partial(slot, words);
                    words = Status;
                    break;
            }
            if (Open) Rebuild();
            return words;
        }

        private string Partial(string slot, string why) =>
            $"partial swap: {D.ItemName(_swapOld)} is off {slot} (in the bag), {D.ItemName(_swapNew)} was NOT fitted: {why}";

        /// <summary>The strip landed: fit the recorded replacement into the recorded gun and slot (never the one on screen).</summary>
        private string ContinueSwap()
        {
            ItemStack w = Weapons().Find(x => x.uid == Swap.Weapon);
            ItemStack att = null;
            if (_character.Inventory != null)
                foreach (ItemStack st in _character.Inventory)
                    if (st != null && st.IsInstance && st.uid == Swap.Replacement) { att = st; break; }
            string slot = GunsmithRules.SlotLabel(Swap.Slot);
            if (w == null || att == null || !WeaponFold.Fits(D, w.item, Swap.Slot, att.item))
            {
                string why = w == null ? "the gun is no longer in the bag" : att == null ? "the part is no longer in the bag" : "it does not fit that slot";
                Swap.Clear();
                return Partial(slot, why);
            }
            ushort seq = _nextSeq();
            _send(Character.ModCmd(seq, Swap.Weapon, Swap.Slot, Swap.Replacement));
            Swap.Fitting(seq);
            _swapSince = Now();
            return $"swap: {D.ItemName(_swapOld)} stripped, fitting {D.ItemName(_swapNew)}…";
        }

        /// <summary>The connection dropped (or a new session began) with a swap out: its replies will never come.</summary>
        public void LinkLost()
        {
            if (_waiting && !Swap.Pending)
            {
                _waiting = false;
                Status = "connection lost: the last change may or may not have happened: check the gun";
                if (Open) Rebuild();
                return;
            }
            _waiting = false;
            if (!Swap.Pending) return;
            bool stripping = Swap.State == GunsmithSwap.Step.Stripping;
            Swap.Clear();
            Status = stripping
                ? $"connection lost during the swap: check the gun ({D.ItemName(_swapOld)} may or may not be off)"
                : $"connection lost during the swap: {D.ItemName(_swapOld)} is off, {D.ItemName(_swapNew)} may not be fitted: check the gun";
            if (Open) Rebuild();
        }

        /// <summary>A conflicting action while a swap runs or a change is unanswered: refused, said so.</summary>
        private bool Busy()
        {
            Expire();
            if (!AwaitingReply) return false;
            Status = Swap.Pending ? SwapBusy : WaitBusy;
            if (Open) Rebuild();
            return true;
        }

        public void Fit()
        {
            if (Busy()) return;
            ItemStack w = Weapon();
            if (w == null || SelSlot == "" || SelAttach == 0) return;
            ushort seq = _nextSeq();
            Await(seq, Op.Mod);
            _send(Character.ModCmd(seq, w.uid, SelSlot, SelAttach));
            Status = "fitting…";
        }

        public void Strip()
        {
            if (Busy()) return;
            ItemStack w = Weapon();
            if (w == null || SelSlot == "" || FittedIn(w, SelSlot) == null) return;
            ushort seq = _nextSeq();
            Await(seq, Op.Mod);
            _send(Character.StripCmd(seq, w.uid, SelSlot));
            Status = "stripping…";
        }

        /// <summary>SWAP: strip the picked slot, then (on that strip's own success) fit the picked part. An empty slot just fits.</summary>
        public void SwapIn()
        {
            if (Busy()) return;
            ItemStack w = Weapon();
            if (w == null || SelSlot == "" || SelAttach == 0) return;
            ItemStack fitted = FittedIn(w, SelSlot);
            if (fitted == null) { Fit(); return; }
            ItemStack att = Candidates(w, SelSlot).Find(c => c.uid == SelAttach);
            if (att == null) return;
            ushort seq = _nextSeq();
            if (!Swap.Begin(seq, Op.Mod, w.uid, SelSlot, SelAttach)) return;
            _swapOld = fitted.item;
            _swapNew = att.item;
            _swapSince = Now();
            _send(Character.StripCmd(seq, w.uid, SelSlot));
            Status = $"swap: stripping {D.ItemName(_swapOld)}…";
            if (Open) Rebuild();
        }

        public void LoadAmmo(string type)
        {
            if (Busy()) return;
            ItemStack w = Weapon();
            if (w == null) return;
            ushort seq = _nextSeq();
            Await(seq, Op.Ammo);
            _send(Character.AmmoCmd(seq, w.uid, type));
            Status = "loading…";
        }

        /// <summary>The bag counts of every ammo type the weapon can load (its own first).</summary>
        public List<(string id, int count)> AmmoTypes(ItemStack weapon)
        {
            var l = new List<(string, int)>();
            WeaponDef wd = D.Item(weapon?.item)?.Weapon;
            if (wd == null || string.IsNullOrEmpty(wd.AmmoItem) || D.Items == null) return l;
            l.Add((wd.AmmoItem, _character.Count(wd.AmmoItem)));
            foreach (var kv in D.Items.OrderBy(k => k.Key, StringComparer.Ordinal))
                if (kv.Key != wd.AmmoItem && WeaponFold.AmmoFits(D, wd, kv.Key)) l.Add((kv.Key, _character.Count(kv.Key)));
            return l;
        }

        protected override void Fill(VBoxContainer body)
        {
            ItemStack w = Weapon();
            if (w == null)
            {
                Line(body, "no weapon with attachment slots in the bag", Styles.Dust, 14);
                return;
            }
            ItemDef wdef = D.Item(w.item);
            IReadOnlyList<string> slots = WeaponFold.SlotsOf(D, w.item);
            if (SelSlot != "" && !slots.Contains(SelSlot)) { SelSlot = ""; SelAttach = 0; }
            List<ItemStack> cands = SelSlot != "" ? Candidates(w, SelSlot) : new List<ItemStack>();
            ItemStack sel = cands.Find(c => c.uid == SelAttach);
            if (sel == null) SelAttach = 0;

            // The weapon picker (several carried guns).
            List<ItemStack> ws = Weapons();
            if (ws.Count > 1)
            {
                var pick = Styles.Row(6);
                foreach (ItemStack g in ws)
                {
                    ItemStack gg = g;
                    bool on = g.uid == w.uid;
                    Button b = Styles.Button((on ? "› " : "") + D.ItemName(g.Display).ToUpperInvariant() + (_character.SlotHolding(g) != "" ? " (WORN)" : ""), false, () => { WeaponUid = gg.uid; SelSlot = ""; SelAttach = 0; Rebuild(); });
                    if (!on) b.Modulate = new Color(1, 1, 1, 0.6f);
                    pick.AddChild(b);
                }
                body.AddChild(pick);
            }

            var top = Styles.Row(14);
            body.AddChild(top);
            // Left: the gun, its title, its slots.
            var left = Styles.Column(6);
            top.AddChild(left);
            left.AddChild(Styles.Display_($"{D.ItemName(w.Display)}  ·  {Defs.QualityTier(w.quality)} {w.quality}  ·  {wdef?.Weapon?.Family}", 16, Styles.Rarity(D.ItemRarity(w.Display))));
            _stage ??= new GunStage(_assets, 600, 270);
            if (_stage.View.GetParent() != null) _stage.View.GetParent().RemoveChild(_stage.View);
            left.AddChild(_stage.View);
            // The stage shows what is fitted, the picked candidate in its slot as a preview.
            var showIds = new List<string>();
            foreach (string slot in WeaponFold.AttachSlots)
            {
                if (!slots.Contains(slot)) continue;
                string id = slot == SelSlot && sel != null ? sel.item : FittedIn(w, slot)?.item;
                if (!string.IsNullOrEmpty(id)) showIds.Add(id);
            }
            _stage.Show(D.ItemAsset(w.Display), D, showIds);
            left.AddChild(Styles.Display_(sel != null ? $"preview: {D.ItemName(sel.item)} in {GunsmithRules.SlotLabel(SelSlot)}  ·  drag to turn" : "drag to turn", 12, Styles.Dust));

            var slotRow = Styles.Row(6);
            left.AddChild(slotRow);
            foreach (string slot in slots)
            {
                string s = slot;
                ItemStack fitted = FittedIn(w, slot);
                var col = Styles.Column(2);
                col.CustomMinimumSize = new Vector2(144, 0);
                Button b = Styles.Button((slot == SelSlot ? "› " : "") + GunsmithRules.SlotLabel(slot), false, () => Select(s, 0));
                if (slot != SelSlot) b.Modulate = new Color(1, 1, 1, 0.7f);
                col.AddChild(b);
                col.AddChild(Styles.Display_(fitted == null ? "— empty —" : D.ItemName(fitted.item), 12, fitted == null ? Styles.Dust : GunsmithRules.TierColor(fitted.quality)));
                if (fitted != null) col.AddChild(Styles.Display_($"{Defs.QualityTier(fitted.quality)} {fitted.quality}", 11, GunsmithRules.TierColor(fitted.quality)));
                slotRow.AddChild(col);
            }

            // Right: current → would-be.
            var right = Styles.Column(1);
            right.CustomMinimumSize = new Vector2(400, 0);
            top.AddChild(right);
            WeaponDef cur = _character.Fold(w);
            WeaponDef next = SelSlot != "" ? WouldBe(w, SelSlot, sel) : null;
            bool change = SelSlot != "" && (sel != null || FittedIn(w, SelSlot) != null);
            right.AddChild(Styles.Display_(!change ? "STATS" : sel != null ? $"STATS  ·  WITH {D.ItemName(sel.item).ToUpperInvariant()}" : $"STATS  ·  {GunsmithRules.SlotLabel(SelSlot)} STRIPPED", 14, Styles.Amber));
            foreach (GunsmithRules.Stat st in GunsmithRules.Stats)
            {
                if (cur == null) break;
                double a = st.Of(cur), b2 = next != null && change ? st.Of(next) : a;
                if (st.Label == "zoom" && a == 0 && b2 == 0) continue;
                var row = Styles.Row(6);
                var lab = Styles.Display_(st.Label, 13, Styles.Dust);
                lab.CustomMinimumSize = new Vector2(130, 0);
                row.AddChild(lab);
                var v = Styles.Display_(a.ToString(st.Fmt) + st.Unit, 13, Styles.Cream);
                v.CustomMinimumSize = new Vector2(90, 0);
                v.HorizontalAlignment = HorizontalAlignment.Right;
                row.AddChild(v);
                bool diff = Math.Abs(b2 - a) > 1e-9 * Math.Max(1, Math.Abs(a));
                if (change)
                {
                    Color c = !diff || st.HigherGood == null ? Styles.Cream : (b2 > a) == st.HigherGood.Value ? Styles.Good : Styles.Danger;
                    row.AddChild(Styles.Display_("»", 13, Styles.Dust));
                    var nv = Styles.Display_(b2.ToString(st.Fmt) + st.Unit, 13, diff ? c : Styles.Dust);
                    nv.CustomMinimumSize = new Vector2(90, 0);
                    nv.HorizontalAlignment = HorizontalAlignment.Right;
                    row.AddChild(nv);
                    if (diff)
                    {
                        string pct = Math.Abs(a) > 1e-9 ? $"{(b2 - a) / Math.Abs(a) * 100:+0;-0}%" : $"{b2 - a:+0.##;-0.##}";
                        row.AddChild(Styles.Display_(pct, 12, c));
                    }
                }
                right.AddChild(row);
            }
            if (cur != null && (cur.NoFlash || cur.Laser || (next != null && change && (next.NoFlash || next.Laser))))
            {
                string Flags(WeaponDef x) => x == null ? "" : string.Join(", ", new[] { x.NoFlash ? "no flash" : null, x.Laser ? "laser" : null }.Where(t => t != null));
                right.AddChild(Styles.Display_($"flags: {Flags(cur)}{(change && Flags(next) != Flags(cur) ? $"  »  {(Flags(next) == "" ? "none" : Flags(next))}" : "")}", 12, Styles.Shield));
            }

            body.AddChild(Styles.Rule());
            // The picked slot: what fits from the bag, FIT / STRIP.
            if (SelSlot == "")
                Line(body, "pick a slot to see what fits", Styles.Dust, 13);
            else
            {
                ItemStack fitted = FittedIn(w, SelSlot);
                var head = LabelRow(body, $"{GunsmithRules.SlotLabel(SelSlot)}  ·  {(fitted == null ? "empty" : "fitted: " + D.ItemName(fitted.item))}  ·  {cands.Count} in the bag fit", 14, Styles.Cream);
                if (sel != null) { Button fb = Styles.Button(fitted == null ? "FIT" : "SWAP", false, SwapIn); fb.Disabled = AwaitingReply; head.AddChild(fb); }
                if (fitted != null) { Button sb = Styles.Button("STRIP", true, Strip); sb.Disabled = AwaitingReply; head.AddChild(sb); }
                var grid = new HFlowContainer();
                grid.AddThemeConstantOverride("h_separation", 6);
                grid.AddThemeConstantOverride("v_separation", 6);
                body.AddChild(grid);
                if (cands.Count == 0) Line(body, "nothing in the bag fits this slot", Styles.Dust, 12);
                foreach (ItemStack c in cands)
                {
                    ItemStack cc = c;
                    var icon = new ItemSlot { Static = true, Defs = D, Icons = _icons };
                    icon.Set(c);
                    var card = Styles.Card(c.uid == SelAttach ? Styles.Amber : GunsmithRules.TierColor(c.quality), icon, D.ItemName(c.item),
                        Styles.Rarity(D.ItemRarity(c.item)), $"{Defs.QualityTier(c.quality)} {c.quality}",
                        Styles.Button(c.uid == SelAttach ? "PICKED" : "PICK", false, () => Select(SelSlot, cc.uid)));
                    card.CustomMinimumSize = new Vector2(330, 0);
                    grid.AddChild(card);
                }
            }

            body.AddChild(Styles.Rule());
            // The ammo type: bag counts, the loaded one marked.
            var ammoRow = LabelRow(body, "AMMO", 14, Styles.Amber);
            string loaded = string.IsNullOrEmpty(w.ammo) ? wdef?.Weapon?.AmmoItem ?? "" : w.ammo;
            foreach (var (id, count) in AmmoTypes(w))
            {
                string a = id;
                Button b = Styles.Button($"{(id == loaded ? "› " : "")}{D.ItemName(id).ToUpperInvariant()} ×{count}", false, () => { if (a != loaded) LoadAmmo(a); });
                if (id != loaded) b.Modulate = new Color(1, 1, 1, 0.7f);
                b.Disabled = AwaitingReply;
                ammoRow.AddChild(b);
            }
            if (Swap.Pending)
            {
                ItemStack sw = Weapons().Find(x => x.uid == Swap.Weapon);
                Line(body, $"swap running on {(sw == null ? "a gun" : D.ItemName(sw.Display))} ({GunsmithRules.SlotLabel(Swap.Slot)}): other changes wait for it", Styles.Shield, 12);
            }
            if (Status != "") Line(body, Status, Status.StartsWith("fitted") || Status.StartsWith("stripped") || Status.StartsWith("loads") ? Styles.Good : Styles.Amber, 13);
            Line(body, "switching ammo unloads the magazine; the next reload loads the new type", Styles.Dust, 11);
        }
    }
}
