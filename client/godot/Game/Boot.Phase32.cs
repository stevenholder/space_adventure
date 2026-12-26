// Phase 32 (weapon customization), the client half: kept out of Boot.cs,
// which only calls in at hooks (init, the frame, the cmd_result switch, the
// `equipped` event, the reload key, the shot, the remote shot's sound,
// CloseAllPanels, ModalOpen, OpenUiPanel's default case, the selftest).
//
//   fitted parts   every frame each drawn gun (first person, the body's shadow
//                  gun, other players', the sheet doll's) is reconciled with
//                  what it should carry: our own from the worn primary
//                  instance's `mods`, others' from their `equipped` tail
//                  (item[\0skin][\x01id,id,...]) — Game/WeaponMods.cs
//   the optic      aimed, the camera looks down the optic's sight→front line
//                  (ViewModel.SetAdsSight); a scope's zoom sets the aimed FOV
//                  (tan(fov/2) = tan(60°/2) / zoom) and scales the mouse by
//                  the FOV ratio; the ADS ease runs at ads_time / 0.25
//   the muzzle     a device's own `muzzle` empty is where the flash and the
//                  tracer start; a suppressor shows no flash and its shot is
//                  quieter (ours and others', from the folded sound_radius)
//   the laser      a red dot where the beam (the `beam` empty, along the
//                  bore) lands, for us and every other player who has one
//   the reload     timed to the folded reload_time (the reply's when it
//                  lands); no shot is sent while it runs (the server drops
//                  them)
//   gunsmith       N, or shift + right-click a weapon (UI/Gunsmith.cs)
//
// Rig (StageAndShoot calls Phase32Rig after -uiBuy / -uiWield):
//   -rigSideStep <secs>       strafe right, then face the nearest other player's chest
//   -rigEquip <item>          put the first carried instance of item in PRIMARY
//   -rigStrip                 strip every fitted slot of the held gun first
//   -rigFit [all|id,id,...]   fit those bag attachments (all: every slot the
//                             held gun has, the first bag part that fits)
//   -rigAmmo <type>           load that ammo type, then reload
//   -uiGunsmith [slot]        open the gunsmith, pick the slot (default the
//                             first with a candidate) and its first candidate
//   -uiFitSheet <prefix>      a first-person sheet: per config (-uiFitConfigs
//                             "name=id+id;...;@weapon.sidearm;..."; @item
//                             equips it) strip, fit, shoot <prefix>-<name>-hip.png
//                             and -ads.png

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private GunsmithView _gunsmith;
        private LaserDots _laserDots;
        /// <summary>Other entities' fitted attachment ids, from their `equipped` tails.</summary>
        private readonly Dictionary<uint, string[]> _fittedById = new Dictionary<uint, string[]>();
        private double _reloadPressedAt, _reloadUntil;
        private bool _zoomSens;

        private bool Phase32Open => _gunsmith?.Open ?? false;
        private bool Phase32Reloading => Clock.Now < _reloadUntil;

        private void Phase32Init()
        {
            _gunsmith = new GunsmithView(_ui.Root, _character, _icons, _assets, NextCmdSeq, b => _net.Send(b)) { Now = () => Clock.Now };
            _laserDots = new LaserDots(this);
            ItemSlot.OnGunsmith = st => OpenGunsmith(st);
        }

        private void Phase32Close() { if (_gunsmith?.Open ?? false) _gunsmith.Show(false); }

        private void OpenGunsmith(ItemStack weapon)
        {
            CloseLocker();
            _gunsmith.OpenOn(weapon);
            _net.Send(Character.RefreshCmd(NextCmdSeq()));
        }

        private void ToggleGunsmith()
        {
            if (_gunsmith.Open) _gunsmith.Show(false);
            else OpenGunsmith(null);
        }

        private bool OpenPhase32Panel(string name)
        {
            if (name != "gunsmith") return false;
            OpenGunsmith(null);
            return true;
        }

        // ---- the wire --------------------------------------------------------

        /// <summary>The `equipped` event's tail: the fitted ids an entity's gun shows.</summary>
        private void Phase32Equipped(uint id, string data)
        {
            WeaponFold.SplitFitted(data, out string[] ids);
            _fittedById[id] = ids;
        }

        /// <summary>The reload key: the folded reload_time; shots are held until it ends.</summary>
        private double Phase32ReloadPressed()
        {
            double rt = _character.PrimaryWeapon?.ReloadTime ?? 0;
            rt *= _skills.ReloadFactor(_character.Defs);
            _reloadPressedAt = Clock.Now;
            _reloadUntil = Clock.Now + (rt > 0 ? rt : 2.0);
            return rt;
        }

        /// <summary>A shot's loudness: its folded sound_radius over the bare gun's.</summary>
        private double Phase32Loudness(string item, WeaponDef folded)
        {
            double bare = _character.Defs.Item(item)?.Weapon?.SoundRadius ?? 0;
            return folded != null && bare > 0 && folded.SoundRadius > 0 ? folded.SoundRadius / bare : 1;
        }

        /// <summary>Someone else's shot: their gun folded from its fitted ids at quality 50 (the tail carries no quality).</summary>
        private double Phase32Loudness(uint id)
        {
            if (!_views.TryGet(id, out EntityView v) || string.IsNullOrEmpty(v.EquippedItem)) return 1;
            string item = _character.Defs.BaseId(v.EquippedItem);
            WeaponDef w = WeaponFold.Fold(_character.Defs, item, 50, 0, 0, 0, FittedOf(id), "");
            return Phase32Loudness(item, w);
        }

        private List<FittedMod> FittedOf(uint id)
        {
            var l = new List<FittedMod>();
            if (_fittedById.TryGetValue(id, out string[] ids))
                foreach (string a in ids) l.Add(new FittedMod(a, 50, WeaponMods.SlotOf(_character.Defs, a)));
            return l;
        }

        private static string ModWords(string reason) => reason switch
        {
            "no_slot" => "that slot does not take it",
            "wrong_class" => "does not fit this gun",
            "occupied" => "slot taken: strip it first",
            "not_yours" => "you do not carry that",
            "downed" => "not while downed",
            "busy" => "not while busy",
            "bag_full" => "no room in the bag",
            "empty" => "nothing fitted there",
            "wrong_ammo" => "this gun cannot load that",
            "no_ammo" => "none of that ammo carried",
            "dead" => "you are dead",
            _ => UI.Refusals.Text(reason), // never the raw code
        };

        /// <summary>The cmd_result hook: mod / ammo replies, and the reload's own numbers.</summary>
        private void Phase32Result(CmdResult r)
        {
            if (r.Opcode == Op.Reload)
            {
                if (!r.Ok)
                {
                    _reloadUntil = 0;
                    string why = ReasonCode(r.Body);
                    if (why == "no_ammo") { _interact.Notice = ModWords(why); _noticeUntil = Clock.Now + 2; }
                }
                else if (_character.LastReloadTime > 0) _reloadUntil = _reloadPressedAt + _character.LastReloadTime;
                return;
            }
            if (r.Opcode != Op.Mod && r.Opcode != Op.Ammo) return;
            if (r.Ok)
            {
                long held = _character.EquippedInst.TryGetValue("primary", out ItemStack p) ? p.uid : 0;
                string before = p?.ammo ?? "";
                long weapon = 0;
                try { weapon = (long?)Newtonsoft.Json.Linq.JObject.Parse(r.Body ?? "{}")["weapon"]?["uid"] ?? 0; } catch (Newtonsoft.Json.JsonException) { }
                _character.OnModResult(r.Body, r.Opcode == Op.Ammo && weapon == held && held != 0);
                string after = _character.EquippedInst.TryGetValue("primary", out ItemStack p2) ? p2.ammo ?? "" : "";
                string okWords = r.Opcode == Op.Ammo ? $"loads {_character.Defs.ItemName(LoadedOf(weapon))} on the next reload" : "fitted parts updated";
                string line = _gunsmith.OnResult(r.Seq, r.Opcode, true, okWords);
                if (line != okWords) { _interact.Notice = line; _noticeUntil = Clock.Now + 3; } // a swap's step: said even with the panel shut
                GD.Print($"p32: {(r.Opcode == Op.Ammo ? "ammo" : "mod")} ok weapon={weapon} fitted=[{string.Join(",", Character.FittedIds(FindInst(weapon)))}] ammo {before}->{after}");
            }
            else
            {
                string words = _gunsmith.OnResult(r.Seq, r.Opcode, false, ModWords(ReasonCode(r.Body)));
                _interact.Notice = words;
                _noticeUntil = Clock.Now + 2;
                GD.Print($"p32: {(r.Opcode == Op.Ammo ? "ammo" : "mod")} refused {ReasonCode(r.Body)}");
            }
        }

        private ItemStack FindInst(long uid)
        {
            if (_character.Inventory != null) foreach (ItemStack st in _character.Inventory) if (st.uid == uid) return st;
            return null;
        }

        private string LoadedOf(long uid)
        {
            ItemStack st = FindInst(uid);
            return st == null ? "" : !string.IsNullOrEmpty(st.ammo) ? st.ammo : _character.Defs.Item(st.item)?.Weapon?.AmmoItem ?? "";
        }

        // ---- the frame -------------------------------------------------------

        /// <summary>Our own gun's fitted ids: the worn instance's mods, else our `equipped` tail (the join replay, before the worn map).</summary>
        private string[] OwnFitted()
        {
            if (_character.Held != _character.Primary) return Array.Empty<string>();
            ItemStack st = _character.EquippedInst.TryGetValue("primary", out ItemStack p) ? p : null;
            if (st != null) return Character.FittedIds(st);
            return _fittedById.TryGetValue(_net?.EntityId ?? 0, out string[] ids) ? ids : Array.Empty<string>();
        }

        /// <summary>The session a pending swap's replies belong to (#155): a new client or a new join drops it.</summary>
        private NetClient _p32Net;
        private uint _p32Entity;

        private readonly List<(Node3D, Vector3, Vector3)> _lasers = new();
        private readonly List<Vector3> _laserStops = new();

        private void Phase32Frame()
        {
            if (_gunsmith == null) return;
            if (_gunsmith.AwaitingReply && (_net != _p32Net || _net.EntityId != _p32Entity || _net.State != LinkState.Joined))
            {
                GD.Print($"p32: gunsmith wait dropped: link {_net.State}");
                _gunsmith.LinkLost();
            }
            _gunsmith.Expire();
            _p32Net = _net;
            _p32Entity = _net.EntityId;
            if (_gunsmith.Open) _gunsmith.Tick((float)Clock.Dt);
            Defs defs = _character.Defs;
            string[] own = OwnFitted();

            // First person: the parts, the sight line, the muzzle tip, zoom and ADS rate.
            Node3D fp = _viewModel.FpGun;
            if (fp != null && WeaponMods.Fit(_assets, defs, fp, own, WeaponMods.FpStyle(_viewModel.Layers)))
            {
                if (WeaponMods.TryOpticLine(fp, out Vector3 s, out Vector3 f)) _viewModel.SetAdsSight(s, f);
                else _viewModel.SetAdsSight(null, null);
                _viewModel.MuzzleOverride = WeaponMods.MuzzleTip(fp);
                GD.Print($"p32: fp {fp.Name} fitted [{string.Join(",", own)}] optic={(WeaponMods.Fitted(fp, "optic") != null)} tip={(_viewModel.MuzzleOverride != null)}");
            }
            if (fp == null) _viewModel.MuzzleOverride = null;
            WeaponDef pw = _character.Held == _character.Primary ? _character.PrimaryWeapon : null;
            double zoom = pw?.Zoom ?? 0;
            _viewModel.AdsFovOverride = zoom > 1 ? ZoomFov(zoom) : 0f;
            _viewModel.AdsTimeScale = pw != null && pw.AdsTime > 0 ? (float)(pw.AdsTime / WeaponFold.DefaultAdsTime) : 1f;
            // A scope turns the view slower by the FOV ratio, so a pixel of mouse is the same share of the picture.
            float baseSens = FpsController.BaseSensitivity * _settings.MouseSensitivity;
            if (zoom > 1)
            {
                _fps.Sensitivity = baseSens * Mathf.Tan(Mathf.DegToRad(_camera.Fov / 2f)) / Mathf.Tan(Mathf.DegToRad(ViewModel.BaseFov / 2f));
                _zoomSens = true;
            }
            else if (_zoomSens) { _fps.Sensitivity = baseSens; _zoomSens = false; }

            // The body's shadow gun, the doll's, other players'.
            if (_viewModel.BodyGun is Node3D bg) WeaponMods.Fit(_assets, defs, bg, own, WeaponMods.ShadowStyle);
            if (Doll.Gun != null && GodotObject.IsInstanceValid(Doll.Gun)) WeaponMods.Fit(_assets, defs, Doll.Gun, own);
            List<(Node3D, Vector3, Vector3)> lasers = _lasers;
            lasers.Clear();
            Vector3 eye = _camera.GlobalPosition;
            List<Vector3> bodies = _laserStops;
            bodies.Clear();
            foreach (EntityView v in _views.All)
            {
                if (v.Root == null || v.Dead || v.Id == _net.EntityId) continue;
                if (v.Type == EntityType.Player || v.Type == EntityType.Npc) bodies.Add(v.Root.GlobalPosition + Frame.Up(v.Root.GlobalPosition) * 1.1f);
                if (v.Held == null || !GodotObject.IsInstanceValid(v.Held)) continue;
                string[] ids = _fittedById.TryGetValue(v.Id, out string[] x) ? x : Array.Empty<string>();
                WeaponMods.Fit(_assets, defs, v.Held, ids, WeaponMods.WorldStyle);
                if (WeaponMods.HasLaser(defs, ids) && WeaponMods.Beam(v.Held) is Node3D beam && v.Root.Visible)
                    lasers.Add((beam, WeaponMods.BoreDir(v.Held), eye));
            }
            if (pw != null && pw.Laser && fp != null && _seat == 0 && WeaponMods.Beam(fp) is Node3D ownBeam)
                lasers.Add((ownBeam, WeaponMods.BoreDir(fp), eye));
            _laserDots.Update(lasers, (from, dir) => WeaponMods.Ray(from, dir, LaserDots.Reach, _colliders, _terrain, bodies));
        }

        /// <summary>The aimed FOV for a zoom: tan(fov/2) = tan(BaseFov/2) / zoom.</summary>
        public static float ZoomFov(double zoom) =>
            Mathf.RadToDeg(2f * Mathf.Atan(Mathf.Tan(Mathf.DegToRad(ViewModel.BaseFov / 2f)) / (float)zoom));

        // ---- the rig ---------------------------------------------------------

        /// <summary>Sends `cmd` and waits (≤ secs) until `done` holds.</summary>
        private async Task<bool> SendAndWait(byte[] cmd, Func<bool> done, double secs = 3)
        {
            _net.Send(cmd);
            for (double t = 0; t < secs; t += 0.1)
            {
                await Wait(0.1);
                if (done()) return true;
            }
            return done();
        }

        private ItemStack HeldInst => _character.EquippedInst.TryGetValue("primary", out ItemStack p) ? FindInst(p.uid) ?? p : null;

        private async Task RigEquip(string item)
        {
            ItemStack st = null;
            if (_character.Inventory != null) foreach (ItemStack s in _character.Inventory) if (s.IsInstance && s.item == item) { st = s; break; }
            if (st == null) { GD.Print($"p32 rig: no {item} carried"); return; }
            await SendAndWait(_character.EquipCmd(NextCmdSeq(), "primary", st), () => HeldInst?.uid == st.uid);
            await Wait(0.8); // the gun comes up
            GD.Print($"p32 rig: equipped {item} uid={st.uid} held={_character.Held}");
        }

        private async Task RigStrip()
        {
            ItemStack w = HeldInst;
            if (w?.mods == null) return;
            foreach (ItemStack m in new List<ItemStack>(w.mods))
            {
                string slot = m.slot;
                await SendAndWait(Character.StripCmd(NextCmdSeq(), w.uid, slot), () => GunsmithView.FittedIn(HeldInst, slot) == null);
            }
        }

        private async Task RigFit(IEnumerable<string> ids)
        {
            ItemStack w = HeldInst;
            if (w == null) { GD.Print("p32 rig: no gun held to fit"); return; }
            foreach (string id in ids)
            {
                string slot = WeaponMods.SlotOf(_character.Defs, id);
                ItemStack att = null;
                if (_character.Inventory != null) foreach (ItemStack s in _character.Inventory) if (s.IsInstance && s.item == id) { att = s; break; }
                if (att == null || !WeaponFold.Fits(_character.Defs, w.item, slot, id)) { GD.Print($"p32 rig: {id} not carried or does not fit {w.item}"); continue; }
                if (GunsmithView.FittedIn(HeldInst, slot) != null)
                    await SendAndWait(Character.StripCmd(NextCmdSeq(), w.uid, slot), () => GunsmithView.FittedIn(HeldInst, slot) == null);
                await SendAndWait(Character.ModCmd(NextCmdSeq(), w.uid, slot, att.uid), () => GunsmithView.FittedIn(HeldInst, slot)?.item == id);
            }
            await Wait(0.3);
            GD.Print($"p32 rig: fitted [{string.Join(",", Character.FittedIds(HeldInst))}] on {HeldInst?.item}");
        }

        /// <summary>Every slot of the held gun: the first bag attachment that fits it.</summary>
        private List<string> FitAllIds()
        {
            var ids = new List<string>();
            ItemStack w = HeldInst;
            if (w == null || _character.Inventory == null) return ids;
            foreach (string slot in WeaponFold.SlotsOf(_character.Defs, w.item))
                foreach (ItemStack s in _character.Inventory)
                    if (s.IsInstance && WeaponFold.Fits(_character.Defs, w.item, slot, s.item)) { ids.Add(s.item); break; }
            return ids;
        }

        private async Task SaveShot(string path)
        {
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            await ToSignal(RenderingServer.Singleton, RenderingServerInstance.SignalName.FramePostDraw);
            Image img = GetViewport().GetTexture().GetImage();
            Error err = img.SavePng(path);
            GD.Print($"uiShot: {path} {img.GetWidth()}x{img.GetHeight()} {err} fov={_camera.Fov:F1} lasers={_laserDots.Last.Count}");
        }

        private async Task Phase32Rig()
        {
            // -rigSideStep <secs>: strafe right that long, then face the nearest other player's chest (a third-person look at their gun).
            if (Arg("-rigSideStep") is string ss && double.TryParse(ss, NumberStyles.Float, CultureInfo.InvariantCulture, out double secs))
            {
                _rigStrafe = true;
                await Wait(secs);
                _rigStrafe = false;
                await Wait(0.6);
                EntityView near = null; float nd = float.MaxValue;
                foreach (EntityView v in _views.All)
                {
                    if (v.Root == null || v.Id == _net.EntityId || v.Type != EntityType.Player) continue;
                    float dd = v.Root.GlobalPosition.DistanceTo(Eye);
                    if (dd < nd) { nd = dd; near = v; }
                }
                if (near != null)
                {
                    Vector3 feet = near.Root.GlobalPosition;
                    _fps.FaceToward(Eye, feet + Frame.Up(feet) * 1.25f);
                    await Wait(0.4);
                    GD.Print($"p32 rig: side-stepped, facing player {near.Id} at {nd:F1} m, their fitted [{string.Join(",", _fittedById.TryGetValue(near.Id, out string[] f) ? f : Array.Empty<string>())}]");
                }
            }
            if (Arg("-rigEquip") is string eq) await RigEquip(eq);
            if (Flag("-rigStrip")) await RigStrip();
            if (Flag("-rigFit"))
            {
                string list = Arg("-rigFit");
                await RigFit(list == null || list == "all" || list.StartsWith("-") ? FitAllIds() : new List<string>(list.Split(',', StringSplitOptions.RemoveEmptyEntries)));
            }
            if (Arg("-rigAmmo") is string ammo && HeldInst is ItemStack hw)
            {
                await SendAndWait(Character.AmmoCmd(NextCmdSeq(), hw.uid, ammo), () => HeldInst?.ammo == ammo || (ammo == _character.Defs.Item(hw.item)?.Weapon?.AmmoItem && string.IsNullOrEmpty(HeldInst?.ammo)));
                _net.Send(Character.ReloadCmd(NextCmdSeq()));
                await Wait(0.5);
                GD.Print($"p32 rig: ammo {ammo}: loaded={HeldInst?.ammo} mag={_character.Magazine} reserve={_character.Reserve}");
            }
            if (Flag("-uiGunsmith"))
            {
                OpenGunsmith(null);
                await Wait(0.6);
                ItemStack w = _gunsmith.Weapon();
                string want = Arg("-uiGunsmith");
                string slot = null;
                if (w != null)
                    foreach (string s in WeaponFold.SlotsOf(_character.Defs, w.item))
                        if ((want == null || want.StartsWith("-") ? _gunsmith.Candidates(w, s).Count > 0 : s == want)) { slot = s; break; }
                if (slot != null)
                {
                    List<ItemStack> c = _gunsmith.Candidates(w, slot);
                    _gunsmith.Select(slot, c.Count > 0 ? c[0].uid : 0);
                }
                await Wait(0.4);
                GD.Print($"p32 rig: gunsmith on {w?.item} slot={slot} pick={_gunsmith.SelAttach}");
            }
            if (Arg("-uiFitSheet") is string prefix)
            {
                string cfg = Arg("-uiFitConfigs") ??
                    "bare=;reflex=att.optic.reflex;scope=att.optic.scope4;suppressor=att.muzzle.suppressor;grip=att.under.grip;laser=att.under.laser;"
                    + "comp=att.muzzle.comp;extmag=att.mag.ext;quickmag=att.mag.quick;@weapon.sidearm;pistol=att.optic.reflex+att.muzzle.suppressor";
                foreach (string part in cfg.Split(';', StringSplitOptions.RemoveEmptyEntries))
                {
                    if (part.StartsWith("@")) { await RigEquip(part.Substring(1)); continue; }
                    string[] kv = part.Split('=');
                    string name = kv[0];
                    await RigStrip();
                    if (kv.Length > 1 && kv[1] != "") await RigFit(kv[1].Split('+'));
                    _rigAim = false;
                    await Wait(1.0);
                    await SaveShot($"{prefix}-{name}-hip.png");
                    _rigAim = true;
                    await Wait(1.2);
                    await SaveShot($"{prefix}-{name}-ads.png");
                    GD.Print($"fp: {_viewModel.FpAudit()}");
                    _rigAim = false;
                    await Wait(0.6);
                }
            }
        }

        // ---- the selftest ----------------------------------------------------

        /// <summary>server/data/items.json beside art/ (the repo), as the defs payload carries it.</summary>
        private static Defs LoadRepoItems(string artRoot)
        {
            string path = Path.Combine(artRoot ?? "", "..", "server", "data", "items.json");
            if (!File.Exists(path)) return null;
            var j = Newtonsoft.Json.Linq.JObject.Parse(File.ReadAllText(path));
            var map = new Dictionary<string, ItemDef>();
            foreach (var row in (Newtonsoft.Json.Linq.JArray)j["items"])
            {
                ItemDef it = row.ToObject<ItemDef>();
                if (string.IsNullOrEmpty(it?.Id)) continue;
                WeaponFold.ApplyDefaults(it.Weapon);
                map[it.Id] = it;
            }
            return new Defs { Items = map };
        }

        private static void Phase32Checks(Action<string, bool> Check)
        {
            // The equipped tail.
            string data = "weapon.pulse\0dune\u0001att.optic.scope4,att.muzzle.suppressor";
            WeaponFold.SplitFitted(data, out string[] tail);
            Check("p32: the equipped tail is split before the skin", SkinnedId(data) == "weapon.pulse.dune" && tail.Length == 2 && tail[1] == "att.muzzle.suppressor");
            Check("p32: no tail reads as before", SkinnedId("weapon.pulse") == "weapon.pulse" && SkinnedId("weapon.sidearm\u0001att.mag.ext") == "weapon.sidearm");
            Check("p32: a 4x zoom's FOV has tan(fov/2) = tan(30°)/4", Mathf.Abs(Mathf.Tan(Mathf.DegToRad(ZoomFov(4) / 2)) - Mathf.Tan(Mathf.DegToRad(30f)) / 4f) < 1e-5f);

            var assets = new AssetRegistry(new StandardMaterial3D());
            Defs d = LoadRepoItems(assets.Root);
            Check("p32: server/data/items.json loads beside art/", d != null);
            if (d == null) return;
            // The fold against hand numbers.
            WeaponDef ext = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, new List<FittedMod> { new FittedMod("att.mag.ext", 50, "magazine") }, "ammo.cell.ap");
            Check("p32: fold: ext mag 45 rounds 2.5 s, AP 20 dmg", ext.Magazine == 45 && Math.Abs(ext.ReloadTime - 2.5) < 1e-12 && ext.Damage == 20);
            WeaponDef sc = WeaponFold.Fold(d, "weapon.pulse", 50, 100, 100, 1, new List<FittedMod> { new FittedMod("att.optic.scope4", 100, "optic") }, "");
            Check("p32: fold: a q100 scope: zoom 4 unscaled, spread_ads 0.2 × (1 − 0.4·1.15)", sc.Zoom == 4 && Math.Abs(sc.SpreadAds - 0.2 * (1 - 0.4 * 1.15)) < 1e-12);

            // Every attachment model loads; every gun has every slot's socket; every fitting part lands there.
            var bin = new Node3D();
            var atts = new List<string>();
            foreach (var kv in d.Items) if (kv.Value.Attach != null) atts.Add(kv.Key);
            atts.Sort(string.CompareOrdinal);
            foreach (string a in atts)
            {
                Node3D got = null;
                assets.Attach(d.ItemAsset(a) is string asset && asset != "" ? asset : a, bin, n => got = n);
                Check($"p32: {a} model loads ({d.ItemAsset(a)})", got != null && AssetRegistry.Descendants<MeshInstance3D>(got).GetEnumerator().MoveNext());
                if (a.StartsWith("att.optic")) Check($"p32: {a} carries sight + front", got != null && AssetRegistry.FindNode(got, "sight") != null && AssetRegistry.FindNode(got, "front") != null);
                if (a.StartsWith("att.muzzle")) Check($"p32: {a} carries its muzzle tip", got != null && AssetRegistry.FindNode(got, "muzzle") != null);
                if (a == "att.under.laser") Check("p32: the laser carries its beam", got != null && AssetRegistry.FindNode(got, "beam") != null);
            }
            foreach (var kv in d.Items)
            {
                if (kv.Value.Weapon == null || kv.Value.Slots == null || kv.Value.Slots.Count == 0) continue;
                var assetsOf = new List<string> { kv.Value.Asset };
                foreach (SkinDef sk in kv.Value.Skins ?? new List<SkinDef>()) if (!string.IsNullOrEmpty(sk.Asset)) assetsOf.Add(sk.Asset);
                foreach (string gunAsset in assetsOf)
                {
                    Node3D gun = null;
                    assets.Attach(gunAsset, bin, n => gun = n);
                    if (gun == null) { Check($"p32: {gunAsset} loads", false); continue; }
                    Node3D irons = AssetRegistry.FindNode(gun, "irons");
                    // At the hip the bore runs through the crosshair, with the arms at full reach and pulled in.
                    if (AssetRegistry.FindNode(gun, "sight") is Node3D rear && AssetRegistry.FindNode(gun, "front") is Node3D post && AssetRegistry.FindNode(gun, "muzzle") is Node3D bore)
                        foreach (float pull in new[] { 0f, 0.15f })
                        {
                            float miss = ViewModel.HipMiss(WeaponMods.RelTo(gun, rear).Origin, WeaponMods.RelTo(gun, post).Origin, WeaponMods.RelTo(gun, bore).Origin, d.HoldSuffix(kv.Key) == "_pistol", pull);
                            Check($"p32: {gunAsset} at the hip points at the crosshair ({miss:F2} deg off, pulled in {pull:F2} m)", miss < 0.1f);
                        }
                    foreach (string slot in kv.Value.Slots)
                    {
                        Node3D socket = WeaponMods.Socket(gun, slot);
                        Check($"p32: {gunAsset} has {WeaponMods.SocketOf(slot)}", socket != null);
                        if (socket == null) continue;
                        Vector3 want = WeaponMods.RelTo(gun, socket).Origin;
                        foreach (string a in atts)
                        {
                            if (!WeaponFold.Fits(d, kv.Key, slot, a)) continue;
                            WeaponMods.Fit(assets, d, gun, new[] { a });
                            Node3D on = WeaponMods.Fitted(gun, slot);
                            // The part's glb origin (inside its flip) sits on the socket, same orientation as the gun.
                            Transform3D glb = on != null ? WeaponMods.RelTo(gun, on) * new Transform3D(Frame.ModelFlip, Vector3.Zero) : default;
                            Transform3D sock = WeaponMods.RelTo(gun, socket);
                            if (irons != null) Check($"p32: {gunAsset}'s own sights {(slot == "optic" ? "hide under" : "stay with")} {a}", irons.Visible == (slot != "optic"));
                            Check($"p32: {a} on {gunAsset} sits on {WeaponMods.SocketOf(slot)}",
                                on != null && glb.Origin.DistanceTo(want) < 1e-5f && (glb.Basis.X - sock.Basis.X).Length() < 1e-4f && (glb.Basis.Y - sock.Basis.Y).Length() < 1e-4f);
                        }
                        WeaponMods.Fit(assets, d, gun, Array.Empty<string>());
                        if (irons != null) Check($"p32: {gunAsset}'s own sights are back without parts", irons.Visible);
                    }
                }
            }
            bin.Free();
            Phase32SwapChecks(Check, d, assets);
        }

        /// <summary>
        /// #155: the gunsmith's SWAP on the real panel, replies fed by hand:
        /// a slow strip with an ammo reply and a weapon switch in between, a
        /// refused fit, a reopen, the part gone, a lost link, a refused strip.
        /// Every cmd the panel sends is recorded with its seq.
        /// </summary>
        private static void Phase32SwapChecks(Action<string, bool> Check, Defs d, AssetRegistry assets)
        {
            const long A = 101, B = 202, Reflex = 500, Scope = 900;
            string Rifle(long uid, bool reflexOn) => $"{{\"item\":\"weapon.pulse\",\"qty\":1,\"uid\":{uid},\"quality\":50,\"dur\":100,\"dur_max\":100"
                + (reflexOn ? $",\"mods\":[{{\"item\":\"att.optic.reflex\",\"qty\":1,\"uid\":{(uid == A ? Reflex : Reflex + 1)},\"quality\":50,\"slot\":\"optic\"}}]" : "") + "}";
            string Part(string item, long uid) => $"{{\"item\":\"{item}\",\"qty\":1,\"uid\":{uid},\"quality\":60}}";
            string Bag(params string[] rows) => "{\"inventory\":[" + string.Join(",", rows) + "]}";
            // Before: A and B both carry a reflex; a scope in the bag.
            string before = Bag(Rifle(A, true), Rifle(B, true), Part("att.optic.scope4", Scope));
            // After A's strip: A bare, its reflex back in the bag, the scope still there.
            string stripped = Bag(Rifle(A, false), Rifle(B, true), Part("att.optic.reflex", Reflex), Part("att.optic.scope4", Scope));

            var root = new Control();
            double clock = 0;
            (GunsmithView v, Character ch, List<(ushort seq, string body)> sent) Make()
            {
                var c = new Character { Defs = d };
                c.OnWallet(before);
                var log = new List<(ushort, string)>();
                ushort seq = 0;
                ushort last = 0;
                var view = new GunsmithView(root, c, null, assets, () => last = ++seq, bytes => log.Add((last, System.Text.Encoding.UTF8.GetString(bytes))));
                view.Now = () => clock;
                view.WeaponUid = A;
                view.SelSlot = "optic";
                view.SelAttach = Scope;
                return (view, c, log);
            }
            bool Names(string body, long weapon) => body.Contains($"\"weapon\":{weapon},");

            // 1. Slow strip; B picked and FIT / AMMO pressed meanwhile; an unrelated ammo reply; then the strip lands.
            var (g, chr, cmds) = Make();
            g.SwapIn();
            bool stripOut = cmds.Count == 1 && Names(cmds[0].body, A) && cmds[0].body.Contains("\"strip\":true") && g.Swap.Pending;
            Check("p32 swap: SWAP sends A's strip only, and waits", stripOut);
            ushort stripSeq = cmds.Count > 0 ? cmds[0].seq : (ushort)0;
            g.WeaponUid = B; g.SelSlot = "optic"; g.SelAttach = Scope; // the player switches to B mid-swap
            g.Fit(); g.Strip(); g.SwapIn(); g.LoadAmmo("ammo.cell.ap");
            Check("p32 swap: FIT / STRIP / SWAP / AMMO on B while it runs are refused and say why", cmds.Count == 1 && g.Status == GunsmithView.SwapBusy);
            g.OnResult((ushort)(stripSeq + 50), Op.Ammo, true, "loads AP on the next reload");
            g.OnResult(stripSeq, Op.Ammo, true, "loads AP on the next reload");
            g.OnResult((ushort)(stripSeq + 51), Op.Mod, false, "nothing fitted there");
            Check("p32 swap: unrelated ammo / mod replies send nothing and keep it pending", cmds.Count == 1 && g.Swap.Pending && g.Swap.State == GunsmithSwap.Step.Stripping);
            chr.OnWallet(stripped);
            g.OnResult(stripSeq, Op.Mod, true, "fitted parts updated");
            bool fitA = cmds.Count == 2 && Names(cmds[1].body, A) && cmds[1].body.Contains("\"slot\":\"optic\"") && cmds[1].body.Contains($"\"attach\":{Scope}");
            Check("p32 swap: the strip's own reply fits the scope into A (the recorded gun), though B is on screen", fitA);
            Check("p32 swap: nothing ever names B", !cmds.Exists(x => Names(x.body, B)));
            ushort fitSeq = cmds.Count > 1 ? cmds[1].seq : (ushort)0;
            g.OnResult(fitSeq, Op.Mod, true, "fitted parts updated");
            Check("p32 swap: the fit's reply ends it: 'fitted …', idle", !g.Swap.Pending && g.Status.StartsWith("fitted ") && cmds.Count == 2);

            // 2. A rejected fit: the partial result, plainly.
            (g, chr, cmds) = Make();
            g.SwapIn();
            chr.OnWallet(stripped);
            g.OnResult(cmds[0].seq, Op.Mod, true, "fitted parts updated");
            g.OnResult(cmds.Count > 1 ? cmds[1].seq : (ushort)0, Op.Mod, false, "does not fit this gun");
            Check($"p32 swap: a refused fit says the old part is off and the new NOT fitted ('{g.Status}')", !g.Swap.Pending && g.Status.StartsWith("partial swap")
                && g.Status.Contains("NOT fitted") && g.Status.Contains("does not fit this gun") && !g.Status.StartsWith("fitted"));

            // 3. Close and reopen mid-swap: the line and the gun are kept, the strip's reply still fits A.
            (g, chr, cmds) = Make();
            g.SwapIn();
            g.OpenOn(null);
            g.Show(false);
            g.WeaponUid = B;
            g.OpenOn(null);
            bool kept = g.Swap.Pending && g.WeaponUid == A && g.Status.StartsWith("swap: stripping");
            g.Show(false);
            chr.OnWallet(stripped);
            g.OnResult(cmds[0].seq, Op.Mod, true, "fitted parts updated");
            Check($"p32 swap: reopened mid-swap it shows A and its line; the strip's reply still fits A ('{g.Status}')", kept && cmds.Count == 2 && Names(cmds[1].body, A));

            // 4. The part left the bag before the strip landed: no fit, the partial said.
            (g, chr, cmds) = Make();
            g.SwapIn();
            chr.OnWallet(Bag(Rifle(A, false), Rifle(B, true), Part("att.optic.reflex", Reflex)));
            g.OnResult(cmds[0].seq, Op.Mod, true, "fitted parts updated");
            Check($"p32 swap: the scope gone: no fit sent, the partial said ('{g.Status}')", cmds.Count == 1 && !g.Swap.Pending && g.Status.StartsWith("partial swap") && g.Status.Contains("no longer in the bag"));

            // 5. The link drops mid-swap: cleared, a late reply sends nothing.
            (g, chr, cmds) = Make();
            g.SwapIn();
            g.LinkLost();
            string lost = g.Status;
            g.OnResult(cmds[0].seq, Op.Mod, true, "fitted parts updated");
            Check($"p32 swap: a lost link clears it and says check the gun; a late reply sends nothing ('{lost}')", !g.Swap.Pending && cmds.Count == 1 && lost.StartsWith("connection lost"));

            // 6. A refused strip: nothing changed, said so.
            (g, chr, cmds) = Make();
            g.SwapIn();
            g.OnResult(cmds[0].seq, Op.Mod, false, "no room in the bag");
            Check($"p32 swap: a refused strip sends no fit and says nothing changed ('{g.Status}')", cmds.Count == 1 && !g.Swap.Pending && g.Status.Contains("nothing changed"));

            // 7. Any gunsmith cmd in flight serializes the next: a plain FIT unanswered, SWAP waits; the FIT's reply frees it.
            (g, chr, cmds) = Make();
            g.SelSlot = "muzzle"; g.SelAttach = Scope; // a plain FIT (here into a slot the server would refuse: the reply is what matters)
            g.Fit();
            ushort plain = cmds.Count == 1 ? cmds[0].seq : (ushort)0;
            g.SelSlot = "optic"; g.SelAttach = Scope;
            g.SwapIn(); g.Strip(); g.LoadAmmo("ammo.cell.ap");
            Check($"p32 wait: SWAP / STRIP / AMMO while a plain FIT is unanswered send nothing ('{g.Status}')", cmds.Count == 1 && g.AwaitingReply && !g.Swap.Pending && g.Status == GunsmithView.WaitBusy);
            g.OnResult(plain, Op.Ammo, true, "x");
            g.OnResult((ushort)(plain + 7), Op.Mod, true, "x");
            g.SwapIn();
            Check("p32 wait: a reply with another opcode or seq does not free it", cmds.Count == 1 && g.AwaitingReply);
            g.OnResult(plain, Op.Mod, false, "that slot does not take it");
            g.SwapIn();
            Check("p32 wait: the FIT's own reply frees it, and SWAP then sends A's strip", g.Swap.Pending && cmds.Count == 2 && Names(cmds[1].body, A) && cmds[1].body.Contains("\"strip\":true"));

            // 8. A lost reply cannot lock the panel: ReplyTimeout frees a plain wait and a swap.
            clock = 0;
            (g, chr, cmds) = Make();
            g.Fit();
            clock = GunsmithView.ReplyTimeout - 0.5;
            g.SwapIn();
            bool held = cmds.Count == 1 && g.Status == GunsmithView.WaitBusy;
            clock = GunsmithView.ReplyTimeout + 0.5;
            g.Expire();
            string freed = g.Status;
            g.SwapIn();
            Check($"p32 wait: held at {GunsmithView.ReplyTimeout - 0.5:0.0} s, freed after {GunsmithView.ReplyTimeout:0} s with a line, then SWAP sends ('{freed}')",
                held && freed.StartsWith("no reply to the last change") && cmds.Count == 2 && g.Swap.Pending);
            clock += GunsmithView.ReplyTimeout + 0.5;
            g.Expire();
            Check($"p32 wait: a swap with no reply is given up after {GunsmithView.ReplyTimeout:0} s ('{g.Status}')", !g.AwaitingReply && g.Status.StartsWith("no reply to the swap"));
            clock = 0;
            (g, chr, cmds) = Make();
            g.LoadAmmo("ammo.cell.ap");
            g.LinkLost();
            Check($"p32 wait: a lost link frees an unanswered ammo cmd ('{g.Status}')", !g.AwaitingReply && g.Status.StartsWith("connection lost"));
            root.Free();
        }
    }
}
