// Phase 31 (PvP and soft death), the client half: kept out of Boot.cs, which
// only calls in at a handful of hooks (the snapshot row loop, the event and
// cmd_result switches, the frame, SendTick and OnInteract).
//
//   downed      our own row's 0x20 flag: the downed screen (UI/DownedView),
//               the predictor crawls (Load.Downed), the eye on the ground,
//               no gun / hotbar / interact; hold G 2 s gives up
//   remote      a downed body plays its death clip held (EntityView.RigDead:
//               the -uiDie hook, so Entities.cs is untouched) and the cone
//               offers hold F revive / hold G execute; the bar is the HUD's
//               channel bar; letting go sends gather_cancel
//   security    safe / contested from defs `security`, flashed on crossing
//   plates      party members' names in green, downed bodies' in red
//   bag / bank  the chest panel: a bag is take-only, the bank 60 slots
//
// Rig (-uiPanel tokens, Boot.OpenUiPanel's default case after Phase 30's):
//   downeddemo     the local downed screen, faked LOCALLY (no server state)
//   downnpc        the nearest NPC drawn downed LOCALLY, faced, prompt up
//   bank           the chest panel on the nearest Bank Terminal
//   bagdemo        the chest panel as a dropped bag, faked LOCALLY
//   bag            the chest panel on the nearest real bag.body structure
//   secflash       flip the security tag for the shot (display only)
//   grab           REAL: face the nearest downed player and take hold of them
//   waitdown       REAL: when our row goes downed, save -uiShotDown <png> (2 s later)

using System.Collections.Generic;
using Godot;
using Newtonsoft.Json.Linq;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private DownedView _downedView;

        /// <summary>Bodies whose last snapshot row (or downed event) says downed.</summary>
        private readonly HashSet<uint> _downedIds = new HashSet<uint>();
        /// <summary>Views this file set RigDead on, so a revive puts them back (and -uiDie's own stays).</summary>
        private readonly HashSet<uint> _downPosed = new HashSet<uint>();
        /// <summary>Rig: bodies held downed against the snapshots.</summary>
        private readonly HashSet<uint> _rigDowned = new HashSet<uint>();

        private sealed class DownInfo
        {
            public int BleedLeft, BleedMax, ChannelTicks;
            public uint Actor;
            public byte Channel, LastChannel;
            public double At;
        }
        private readonly Dictionary<uint, DownInfo> _downInfo = new Dictionary<uint, DownInfo>();
        /// <summary>Bodies that stopped being downed, waiting for the row that says dead or up (the feed line).</summary>
        private readonly Dictionary<uint, byte> _downEnded = new Dictionary<uint, byte>();

        private bool _selfDowned, _rigSelfDowned;
        private double _giveUpStart = -1;
        private bool _gaveUp;
        private int _rigSecFlip; // secflash: 1 = show the other side

        // A revive / execute: the key went down on _rvTarget at _rvHoldStart;
        // _rvSent once the cmd is out, _rvChannel once its reply started the bar.
        private uint _rvTarget;
        private string _rvKind = "";
        private double _rvHoldStart;
        private bool _rvSent, _rvChannel;

        /// <summary>Seconds G is held before give_up goes (contract: 2 s, client-side).</summary>
        public const double GiveUpHold = 2.0;
        /// <summary>Downed, the eye sits this far under a standing one (~0.5 m off the ground).</summary>
        public const float DownedEyeDrop = 1.2f;
        /// <summary>Name plates draw out to this range.</summary>
        private const float PlateRange = 60f;

        private void Phase31Init()
        {
            _downedView = new DownedView(_ui.Root);
            _interact.DownedPrompt = DownedPromptFor;
        }

        /// <summary>What the predictor feeds Input.Load: crawl while our row says downed, else the gear event's.</summary>
        internal static int PredictedLoad(bool selfDowned, int gearLoad, bool still = false, bool drags = false) =>
            selfDowned ? (still ? SpaceAdventure.Sim.Load.Pinned : SpaceAdventure.Sim.Load.Downed)
            : drags && gearLoad != SpaceAdventure.Sim.Load.Pinned ? SpaceAdventure.Sim.Load.Drag : gearLoad;

        /// <summary>Bleed ticks left now: the event's count, less one per 20 Hz tick since it landed.</summary>
        internal static int BleedTicksNow(int left, double at, double now) =>
            System.Math.Max(0, left - (int)System.Math.Floor((now - at) / DownedEvent.TickSeconds));

        // ---- the wire ---------------------------------------------------------

        /// <summary>Every snapshot row, before Boot's own handling.</summary>
        private void Phase31Row(in EntityRow row)
        {
            bool down = row.Downed || _rigDowned.Contains(row.Id);
            if (down) _downedIds.Add(row.Id);
            else _downedIds.Remove(row.Id);
            if (!down && _downEnded.TryGetValue(row.Id, out byte last))
            {
                _downEnded.Remove(row.Id);
                string n = NameOf(row.Id);
                bool self = row.Id == _net.EntityId;
                FeedLine(row.Dead ? (last == DownedEvent.ChannelExecute ? (self ? "you were executed" : $"{n} was executed") : (self ? "you died" : $"{n} died"))
                                  : (self ? "you are back up" : $"{n} is back up"));
            }
            if (row.Id != _net.EntityId) return;
            bool was = _selfDowned;
            _selfDowned = row.Downed || _rigSelfDowned;
            _selfStill = row.Incap || row.Held;
            if (_selfDowned && !was)
            {
                // Down: no panel stays open over a body on the ground, no channel survives.
                CloseAllPanels();
                RvReset(true);
                _channelStart = _channelEnd = -1;
            }
            if (!_selfDowned) { _giveUpStart = -1; _gaveUp = false; }
        }

        private void OnDownedEvent(EventMsg ev)
        {
            if (!DownedEvent.TryParse(ev, out DownedEvent d)) return;
            bool self = d.Body == _net.EntityId;
            _views.OnTend(d.Body, d.Down && d.Channel != DownedEvent.ChannelNone && d.Actor != _net.EntityId ? d.Actor : 0);
            bool had = _downInfo.TryGetValue(d.Body, out DownInfo old);
            if (d.Down)
            {
                if (!had) FeedLine(self ? "you are down" : $"{NameOf(d.Body)} is down");
                _downInfo[d.Body] = new DownInfo
                {
                    BleedLeft = d.BleedLeft, BleedMax = d.BleedMax, Actor = d.Actor, Channel = d.Channel, ChannelTicks = d.ChannelTicks,
                    LastChannel = d.Channel != 0 ? d.Channel : old?.LastChannel ?? 0, At = Clock.Now,
                };
                _downedIds.Add(d.Body); // ahead of the row
                _downEnded.Remove(d.Body);
                return;
            }
            // Up or dead: the next row's dead flag says which (Phase31Row writes the line).
            // ponytail: "executed" = the last channel on it was an execute; a give-up reads "died".
            _downInfo.Remove(d.Body);
            _downedIds.Remove(d.Body);
            if (had) _downEnded[d.Body] = old.LastChannel;
        }

        /// <summary>channel_end (0x0016): our revive / execute is over.</summary>
        private void OnReviveChannelEnd(string json)
        {
            uint target = 0; string kind = "", reason = "";
            try
            {
                var o = JObject.Parse(string.IsNullOrEmpty(json) ? "{}" : json);
                target = (uint?)o["target"] ?? 0;
                kind = (string)o["kind"] ?? "";
                reason = (string)o["reason"] ?? "";
            }
            catch (System.Exception e) when (e is Newtonsoft.Json.JsonException || e is System.FormatException || e is System.InvalidCastException || e is System.ArgumentException || e is System.OverflowException) { }
            string n = NameOf(target);
            _interact.Notice = reason == "done" ? (kind == "execute" ? $"executed {n}" : $"revived {n}") : ReviveEndWords(reason);
            _noticeUntil = Clock.Now + 2;
            if (_rvChannel) _channelStart = _channelEnd = -1;
            RvReset(false);
            // A medkit or stim was spent: recount the bag.
            if (reason == "done" && kind == "revive") _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
        }

        internal static string ReviveEndWords(string reason) => reason switch
        {
            "moved" => "you moved",
            "hit" => "interrupted",
            "range" => "too far away",
            "gone" => "they're gone",
            "downed" => "you went down",
            "cancel" => "cancelled",
            _ => (reason ?? "").Replace('_', ' '),
        };

        /// <summary>revive / execute / give_up replies.</summary>
        private void OnReviveResult(CmdResult r)
        {
            if (!r.Ok)
            {
                if (r.Opcode == Op.GiveUp) _gaveUp = false;
                else RvReset(false);
                _interact.Notice = r.StatusCode == Status.NotFound ? "they're gone" : ReviveRefusal(ReasonCode(r.Body)) ?? Reason(r.Body);
                _noticeUntil = Clock.Now + 2;
                return;
            }
            if (r.Opcode == Op.GiveUp) return;
            double secs = 0; string item = "";
            try
            {
                var o = JObject.Parse(string.IsNullOrEmpty(r.Body) ? "{}" : r.Body);
                secs = (double?)o["seconds"] ?? 0;
                item = (string)o["item"] ?? "";
            }
            catch (System.Exception e) when (e is Newtonsoft.Json.JsonException || e is System.FormatException || e is System.InvalidCastException || e is System.ArgumentException) { }
            if (_rvTarget == 0 || secs <= 0) return; // let go before the reply: the cancel is on its way
            _rvChannel = true;
            _channelStart = Clock.Now;
            _channelEnd = Clock.Now + secs;
            string n = NameOf(_rvTarget).ToUpperInvariant();
            _channelLabel = r.Opcode == Op.Execute ? $"EXECUTING {n}"
                : item != "" ? $"REVIVING {n}  ·  {_character.Defs.ItemName(item).ToUpperInvariant()}" : $"REVIVING {n}";
        }

        internal static string ReviveRefusal(string code) => code switch
        {
            "downed" => "you are down",
            "dead" => "they're dead",
            "not_downed" => "they're not down",
            "out_of_range" => "get closer",
            "busy" => "someone else is on them",
            "self" => "not yourself",
            "safe_zone" => "no executions in a safe zone",
            "not_owned" => "you don't have that",
            _ => null,
        };

        // ---- the frame ------------------------------------------------------

        /// <summary>OnInteract's first question: is this F ours (downed, or a downed body in the cone)?</summary>
        private bool Phase31Swallows() =>
            _selfDowned || (_interact.Target != 0 && _downedIds.Contains(_interact.Target));

        /// <summary>Per frame, before the views render: poses, the eye, the holds.</summary>
        private void Phase31Frame(LocalInput li)
        {
            // Remote downed bodies: the death clip, held (RigDead is the -uiDie hook).
            // ponytail: no crawl clip yet -- a downed body lies in its death pose and slides when it crawls (art task).
            foreach (EntityView v in _views.All)
            {
                bool down = _downedIds.Contains(v.Id) && !v.Dead;
                if (down && !v.RigDead) { v.RigDead = true; _downPosed.Add(v.Id); }
                else if (!down && _downPosed.Remove(v.Id)) v.RigDead = false;
            }
            double now = Clock.Now;

            if (_selfDowned)
            {
                // Hold G: give up (the server's verdict is the dead flag).
                bool g = _input.Held(Binds.Of("execute")) || _rigHoldG;
                if (!g) _giveUpStart = -1;
                else if (_giveUpStart < 0) _giveUpStart = now;
                else if (!_gaveUp && now - _giveUpStart >= GiveUpHold)
                {
                    _gaveUp = true;
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.GiveUp, "{}"));
                }
                return;
            }
            if (_seat != 0 || _dragging != 0) { RvReset(true); return; }

            bool fHeld = li.InteractHeld || _rigHoldF;
            bool gHeld = _input.Held(Binds.Of("execute")) || _rigHoldG;
            if (_rvTarget == 0)
            {
                uint t = _interact.Target;
                if (t == 0 || !_downedIds.Contains(t) || ModalOpen || _map.Open) return;
                if (_views.TryGet(t, out EntityView tv) && tv.Root != null
                    && tv.Root.GlobalPosition.DistanceTo(Frame.Draw(_predictor.State.Pos)) > ReviveReach) return; // the line says step closer
                if (li.InteractPressed) { _rvTarget = t; _rvKind = "revive"; _rvHoldStart = now; }
                else if (_input.Pressed(Binds.Of("execute")) && CanExecute(t)) { _rvTarget = t; _rvKind = "execute"; _rvHoldStart = now; }
                return;
            }
            bool held = _rvKind == "revive" ? fHeld : gHeld;
            if (!held) { RvReset(true); return; }
            if (!_rvSent && now - _rvHoldStart >= StructureRules.HoldSeconds)
            {
                _rvSent = true;
                _net.Send(_rvKind == "revive"
                    ? Encode.Cmd(NextCmdSeq(), Op.Revive, Newtonsoft.Json.JsonConvert.SerializeObject(new { target = _rvTarget, item = "" }))
                    : Encode.Cmd(NextCmdSeq(), Op.Execute, $"{{\"target\":{_rvTarget}}}"));
            }
        }

        /// <summary>Ends the hold; `cancel` sends gather_cancel when a cmd already went out.</summary>
        private void RvReset(bool cancel)
        {
            if (cancel && _rvSent) _net?.Send(Encode.Cmd(NextCmdSeq(), Op.GatherCancel, "{}"));
            if (cancel && _rvChannel) _channelStart = _channelEnd = -1;
            _rvTarget = 0; _rvKind = ""; _rvSent = false; _rvChannel = false;
        }

        /// <summary>After UpdateHudView: the downed screen, the security tag, the plates.</summary>
        private void Phase31Hud()
        {
            double now = Clock.Now;
            uint self = _net.EntityId;
            if (_selfDowned && !_hud.Dead)
            {
                _downInfo.TryGetValue(self, out DownInfo me);
                // ponytail: no event yet = a full 60 s bar; the next event corrects it.
                int max = me?.BleedMax > 0 ? me.BleedMax : 1200;
                int left = me != null ? BleedTicksNow(me.BleedLeft, me.At, now) : max;
                string actor = "";
                bool hostile = false;
                if (me != null && me.Actor != 0 && me.Channel != DownedEvent.ChannelNone)
                {
                    hostile = me.Channel == DownedEvent.ChannelExecute;
                    actor = $"{NameOf(me.Actor).ToUpperInvariant()} IS {(hostile ? "EXECUTING" : "REVIVING")} YOU";
                }
                else if (_views.DraggerOf(self) is uint by and not 0) actor = $"{NameOf(by).ToUpperInvariant()} HAS HOLD OF YOU";
                float give = _giveUpStart >= 0 ? (float)((now - _giveUpStart) / GiveUpHold) : 0f;
                _downedView.SetDowned(true, (float)left / max, left * DownedEvent.TickSeconds, actor, hostile, give, Binds.Name(Binds.Of("execute")),
                    DeathRule.Of(_character, SafeAt(_predictor.State.Pos)), _selfStill); // the body's spot decides, as the server's does
            }
            else _downedView.SetDowned(false, 0, 0, "", false, 0, "");

            bool known = _character.Defs.Security != null && _character.Defs.Security.Count > 0 || _rigSecFlip != 0;
            bool safe = _seat == 0 ? SafeAt(_predictor.State.Pos) : SafeAt(Viewer.Pos);
            if (_rigSecFlip != 0) safe = !safe;
            _downedView.SetSecurity(known, safe, now);

            _downedView.SetPlates(_camera, Plates(now));
        }

        /// <summary>The server's rule: a station's deck is safe, the open space round it is not, whatever lies below.</summary>
        private bool SafeAt(Vec3 p) => _terrain?.At(p).Deck != null || _here?.Space != true && _character.Defs.IsSafe(p.X, p.Y, p.Z);

        // ponytail: plates only for party members and downed bodies; nobody else has one yet.
        private IEnumerable<(uint, Vector3, string, Color)> Plates(double now)
        {
            if (_camera == null || ModalOpen || _map.Open) yield break;
            Vector3 eye = _camera.GlobalPosition;
            foreach (EntityView v in _views.All)
            {
                if (v.Root == null || !v.Root.Visible || v.IsSelf || v.Id == _net.EntityId || v.Dead || v.ParentId != 0) continue;
                if (v.Type != EntityType.Player && v.Type != EntityType.Npc) continue;
                bool down = _downedIds.Contains(v.Id);
                bool party = v.Type == EntityType.Player && InParty(v.Id);
                if (!down && !party) continue;
                Vector3 pos = v.Root.GlobalPosition;
                Vector3 above = pos + Frame.Up(pos) * (down ? 0.9f : 2.1f);
                if (eye.DistanceTo(above) > PlateRange) continue;
                if (Sfx.Occluded(eye, above, _colliders, _terrain)) continue;
                string n = NameOf(v.Id).ToUpperInvariant();
                if (down)
                {
                    string secs = _downInfo.TryGetValue(v.Id, out DownInfo di) && di.BleedMax > 0
                        ? $"  ·  {System.Math.Ceiling(BleedTicksNow(di.BleedLeft, di.At, now) * DownedEvent.TickSeconds):0} S" : "";
                    yield return (v.Id, above, $"{n}  ·  DOWN{secs}", party ? Styles.Good : Styles.Danger);
                }
                else yield return (v.Id, above, n, Styles.Good);
            }
        }

        private bool InParty(uint id)
        {
            foreach (var m in _partyState.Members) if (m.id == id) return true;
            return false;
        }

        /// <summary>The cone's prompt for a downed body (null: not downed).</summary>
        private string DownedPromptFor(EntityView v)
        {
            if (v == null || !_downedIds.Contains(v.Id) || (v.Type != EntityType.Player && v.Type != EntityType.Npc)) return null;
            string n = NameOf(v.Id);
            if (_selfDowned || _dragging != 0) return $"{n}  ·  down";
            float d = v.Root == null ? 0f : v.Root.GlobalPosition.DistanceTo(Frame.Draw(_predictor.State.Pos));
            return DownedLine(n, d, ReviveWith(), CanExecute(v.Id), _interact.InteractKey, Binds.Name(Binds.Of("execute")),
                v.Type == EntityType.Player && _views.DraggerOf(v.Id) == 0 ? Binds.Name(Binds.Of("grab")) : "");
        }

        /// <summary>Server's reviveReach (softdeath.go, 2.0 m feet to feet) plus slack: the lying
        /// pose's root is not exactly the server's feet, so this only catches the clearly-too-far case.</summary>
        internal const float ReviveReach = 2.4f;

        /// <summary>
        /// The downed body's line. Playtest 2026-12-20: the cone offered "hold F · revive"
        /// at 2.3 m, the server refused past 2.0 m, and the 2 s "get closer" notice was
        /// easy to miss while the body bled out. Out of reach the line says so instead.
        /// </summary>
        internal static string DownedLine(string n, float dist, string with, bool exec, string f, string g, string drag = "")
        {
            if (dist > ReviveReach) return $"{n}  ·  down  ·  step closer to revive";
            string line = $"hold {f}  ·  revive {n} ({with})";
            if (exec) line += $"  ·  hold {g}  ·  execute";
            if (drag != "") line += $"  ·  {drag}  ·  drag";
            return line;
        }

        /// <summary>What the server will revive with (medkit, then stim, then bare hands) and how long.</summary>
        // ponytail: mirrors the server's pick (medkit > stim > hands) for the prompt only; the reply's item/seconds win.
        private string ReviveWith()
        {
            foreach (var (id, fallback) in new[] { ("consumable.medkit", 2.0), ("consumable.stim", 1.0) })
                if (_character.Count(id) > 0)
                {
                    double s = _character.Defs.Item(id)?.Consumable?.Revive?.Seconds ?? fallback;
                    return $"{_character.Defs.ItemName(id).ToLowerInvariant()}, {s:0.#} s";
                }
            return "bare hands, 4 s";
        }

        /// <summary>Execute is offered on any downed NPC, and on a player when both of you are in contested space.</summary>
        private bool CanExecute(uint id)
        {
            if (!_views.TryGet(id, out EntityView v)) return false;
            if (v.Type == EntityType.Npc) return true;
            if (v.Type != EntityType.Player || v.Root == null) return false;
            return !SafeAt(_predictor.State.Pos) && !SafeAt(Frame.Where(v.Root.GlobalPosition));
        }

        /// <summary>A player's name, an NPC's display name, "you", or the id.</summary>
        private string NameOf(uint id)
        {
            if (id == 0) return "";
            if (id == _net.EntityId) return "you";
            if (_views.TryGet(id, out EntityView v))
            {
                if (v.Type == EntityType.Npc)
                {
                    string nn = _character.Defs.Npc(v.Label)?.Name;
                    return string.IsNullOrEmpty(nn) ? v.Label : nn;
                }
                if (!string.IsNullOrEmpty(v.Label)) return v.Label;
            }
            string l = _views.LabelOf(id);
            return l != "" ? l : $"#{id}";
        }

        /// <summary>A combat line in the chat feed (the feed players already read).</summary>
        // ponytail: the chat feed, not a kill feed of its own.
        private void FeedLine(string text) => _chat.Push("COMBAT", text, Clock.Now);

        // ---- interaction hooks ------------------------------------------------

        /// <summary>F on an NPC whose def kind is "bank": the chest panel, 60 slots.</summary>
        private bool IsBank(string npcDef) => _character.Defs.Npc(npcDef)?.Kind == "bank";

        /// <summary>The panel for a bank NPC.</summary>
        private void OpenBank(uint npc)
        {
            _chestView.OpenOn(npc, 0, "Bank", BankSlots);
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
        }

        public const int BankSlots = 60;

        /// <summary>A dropped bag's panel: take only, titled with the dead player's name.</summary>
        private bool OpenBag(EntityView v)
        {
            if (v.Def != "bag.body") return false;
            _chestView.OpenOn(v.Id, 0, BagTitle(v.Label), 0, true);
            _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
            return true;
        }

        internal static string BagTitle(string owner) => string.IsNullOrEmpty(owner) ? "Dropped bag" : $"{owner}'s bag";

        // ---- rig ------------------------------------------------------------

        private bool OpenPhase31Panel(string name)
        {
            switch (name)
            {
                case "downeddemo":
                {
                    // LOCAL fake: our own row's flag and a downed event, 41 s of 60 left, an NPC reviving.
                    _rigSelfDowned = _selfDowned = true;
                    CloseAllPanels();
                    uint actor = 0;
                    foreach (EntityView v in _views.All) if (v.Type == EntityType.Npc && v.Root != null) { actor = v.Id; break; }
                    _downInfo[_net.EntityId] = new DownInfo { BleedLeft = 820, BleedMax = 1200, Actor = actor, Channel = DownedEvent.ChannelRevive, ChannelTicks = 80, At = Clock.Now };
                    GD.Print($"ui: downed demo (local), reviver {actor} {NameOf(actor)}");
                    return true;
                }
                case "downnpc":
                {
                    EntityView best = Nearest(v => v.Type == EntityType.Npc || (v.Type == EntityType.Player && v.Id != _net.EntityId));
                    if (best == null) { GD.Print("ui: downnpc: no body in view"); return true; }
                    _rigDowned.Add(best.Id);
                    _downedIds.Add(best.Id);
                    _downInfo[best.Id] = new DownInfo { BleedLeft = 140, BleedMax = 160, At = Clock.Now };
                    Vector3 p = best.Root.GlobalPosition;
                    _fps.FaceToward(Eye, p + Frame.Up(p) * 0.3f);
                    GD.Print($"ui: downnpc (local) {best.Id} {NameOf(best.Id)} at {Eye.DistanceTo(p):0.0} m");
                    return true;
                }
                case "bank":
                {
                    EntityView best = Nearest(v => v.Type == EntityType.Npc && IsBank(v.Label));
                    if (best == null) { GD.Print("ui: bank: no Bank Terminal in view"); return true; }
                    OpenBank(best.Id);
                    GD.Print($"ui: bank {best.Id} at {Eye.DistanceTo(best.Root.GlobalPosition):0.0} m");
                    return true;
                }
                case "bag":
                {
                    EntityView best = Nearest(v => v.Type == EntityType.Structure && v.Def == "bag.body");
                    if (best == null) { GD.Print("ui: bag: no bag in view"); return true; }
                    OpenBag(best);
                    GD.Print($"ui: bag {best.Id} ({best.Label})");
                    return true;
                }
                case "bagdemo":
                    // LOCAL fake: id 0 (every take is refused), the stacks a dead player might drop.
                    _chestView.OpenOn(0, 0, BagTitle("Kade"), 0, true);
                    _chestView.OnChest(new List<ItemStack>
                    {
                        new ItemStack { item = "ammo.cell", qty = 84 },
                        new ItemStack { item = "consumable.medkit", qty = 2 },
                        new ItemStack { item = "mat.ore.iron", qty = 17 },
                        new ItemStack { item = "mat.plate.steel", qty = 6 },
                    });
                    _locker?.Refresh();
                    GD.Print("ui: bag demo (local)");
                    return true;
                case "waitdown":
                    // REAL: wait (up to 90 s) for our own row's downed flag, then save -uiShotDown <png>.
                    _ = WaitDownShot(Arg("-uiShotDown") ?? "/tmp/sa-p31-down.png");
                    return true;
                case "secflash":
                    _rigSecFlip = 1;
                    GD.Print("ui: security flipped for the shot (display only)");
                    return true;
            }
            return false;
        }

        private async System.Threading.Tasks.Task WaitDownShot(string path)
        {
            double until = Clock.Now + 90;
            while (!_selfDowned && Clock.Now < until) await Wait(0.25);
            GD.Print($"ui: waitdown: downed={_selfDowned} health={_hud.Health} bleed={(_downInfo.TryGetValue(_net.EntityId, out DownInfo me) ? $"{me.BleedLeft}/{me.BleedMax}" : "no event")}");
            if (!_selfDowned) return;
            await Wait(2.0);
            Image img = GetViewport().GetTexture().GetImage();
            GD.Print($"uiShot: {path} {img.GetWidth()}x{img.GetHeight()} {img.SavePng(path)}");
            // -uiShotBag <png>: give up, then open the bag the body dropped and save that too.
            if (Arg("-uiShotBag") is not string bagPath) return;
            _net.Send(Encode.Cmd(NextCmdSeq(), Op.GiveUp, "{}"));
            EntityView bag = null;
            for (double t = Clock.Now + 4; bag == null && Clock.Now < t;) { await Wait(0.25); bag = Nearest(v => v.Type == EntityType.Structure && v.Def == "bag.body"); }
            GD.Print($"ui: give up -> dead={_hud.Dead} bag={(bag == null ? "none" : $"{bag.Id} owner '{bag.Label}' at {Eye.DistanceTo(bag.Root.GlobalPosition):0.0} m")}");
            if (bag == null) return;
            OpenBag(bag);
            await Wait(1.0);
            img = GetViewport().GetTexture().GetImage();
            GD.Print($"uiShot: {bagPath} {img.GetWidth()}x{img.GetHeight()} {img.SavePng(bagPath)} chest={_chestView.Stacks?.Count ?? -1} open={_chestView.Open}");
            // -uiShotBagAlive <png>: respawn, walk -uiRoute back, open the bag alive and save that.
            if (Arg("-uiShotBagAlive") is not string alivePath || Arg("-uiRoute") is not string route) return;
            Vector3 bagAt = bag.Root.GlobalPosition;
            uint bagId = bag.Id;
            for (double t = Clock.Now + 15; _hud.Dead && Clock.Now < t;) await Wait(0.25);
            await Wait(1.0);
            _rigWalk = true;
            foreach (float[] wp in ParseWaypoints(System.IO.File.ReadAllText(route)))
            {
                var goal = new Vector3(wp[0], wp[1], wp[2]);
                double legEnd = Clock.Now + 22, lastMove = Clock.Now;
                Vector3 lastEye = Eye;
                while (Clock.Now < legEnd && (goal - Eye).Length() >= 6f)
                {
                    if ((Eye - lastEye).Length() > 0.3f) { lastEye = Eye; lastMove = Clock.Now; }
                    _rigJump = Clock.Now - lastMove > 0.7;
                    _fps.FaceToward(Eye, goal);
                    await Wait(0.2);
                }
            }
            _rigWalk = false; _rigJump = false;
            await ApproachTo(bagAt, 1.3f);
            _fps.FaceToward(Eye, bagAt);
            if (!_views.TryGet(bagId, out EntityView again)) { GD.Print("ui: the bag is gone"); return; }
            OpenBag(again);
            await Wait(1.5);
            img = GetViewport().GetTexture().GetImage();
            GD.Print($"uiShot: {alivePath} {img.GetWidth()}x{img.GetHeight()} {img.SavePng(alivePath)} chest={_chestView.Stacks?.Count ?? -1} status='{_chestView.Status}' downed={_selfDowned}");
        }

        private EntityView Nearest(System.Func<EntityView, bool> want)
        {
            EntityView best = null;
            float bestD = float.MaxValue;
            foreach (EntityView v in _views.All)
            {
                if (v.Root == null || !want(v)) continue;
                float d = v.Root.GlobalPosition.DistanceTo(Eye);
                if (d < bestD) { bestD = d; best = v; }
            }
            return best;
        }

        /// <summary>-selftest: the downed decoder, the security rule, the predictor's load, the countdown.</summary>
        private static void Phase31Checks(System.Action<string, bool> Check)
        {
            var w = new WireWriter(16).U16(900).U16(1200).U32(77).U8(DownedEvent.ChannelRevive).U16(80);
            byte[] data = w.ToArray();
            Check("downed: the event decodes (bleed 900/1200, actor 77, revive, 80 ticks)",
                data.Length == 11 && DownedEvent.TryParse(new EventMsg { EntityId = 5, EventId = EventId.Downed, Data = data }, out DownedEvent d)
                && d.Body == 5 && d.BleedLeft == 900 && d.BleedMax == 1200 && d.Actor == 77 && d.Channel == 1 && d.ChannelTicks == 80 && d.Down);
            Check("downed: bleed_max 0 = up or dead; short data is refused",
                DownedEvent.TryParse(new EventMsg { EntityId = 5, Data = new byte[11] }, out DownedEvent up) && !up.Down
                && !DownedEvent.TryParse(new EventMsg { EntityId = 5, Data = new byte[10] }, out _));
            Check("downed: flag 0x20 reads, dead stays clear", new EntityRow { Flags = 0x21 }.Downed && !new EntityRow { Flags = 0x21 }.Dead && !new EntityRow { Flags = 0x04 }.Downed);
            Check("downed: the bleed counts down a tick per 50 ms, floored at 0",
                BleedTicksNow(100, 10.0, 11.0) == 80 && BleedTicksNow(100, 10.0, 10.04) == 100 && BleedTicksNow(5, 0, 99) == 0);

            Check("predictor: downed feeds Load.Downed, else the gear event's load",
                PredictedLoad(true, 1) == SpaceAdventure.Sim.Load.Downed && PredictedLoad(false, 1) == 1 && PredictedLoad(false, 0) == 0);
            Check("predictor: past crawling or held it lies still; dragging somebody it walks slowly, unless it is pinned",
                PredictedLoad(true, 0, still: true) == SpaceAdventure.Sim.Load.Pinned && PredictedLoad(false, 1, drags: true) == SpaceAdventure.Sim.Load.Drag
                && PredictedLoad(false, SpaceAdventure.Sim.Load.Pinned, drags: true) == SpaceAdventure.Sim.Load.Pinned && PredictedLoad(true, 0, drags: true) == SpaceAdventure.Sim.Load.Downed);
            Check("downed: the row says past crawling and held, and neither on somebody who stands",
                new EntityRow { Flags = 0x31 } is { Incap: true, Held: false } && new EntityRow { Flags = 0x61 } is { Incap: false, Held: true }
                && new EntityRow { Flags = 0x51 } is { Incap: false, Held: false, Move: Sim.Move.None });
            Check("drag: the one who walks steps backward, and forward when it walks to the body",
                CharacterAnim.DragRate(1.6f) == 1f && CharacterAnim.DragRate(-1.6f) == -1f);
            // The crawl the predictor then runs: capped at CrawlSpeed, sprint ignored.
            var t = TerrainField.FromWire(new ushort[6 * 65 * 65], 150, 150);
            State s = Step.SpawnState(t);
            Vec3 look = s.Facing;
            var inp = new Sim.Input { MoveY = 1, LookDir = s.Facing, ActionMask = Net.Action.Sprint, SprintMult = 1, Load = PredictedLoad(true, 0) };
            for (int i = 0; i < 40; i++) look = Step.Apply(ref s, inp, look, t, Rules.DT);
            Vec3 upv = s.Pos.Normalized();
            double hs = (s.Vel - upv * Vec3.Dot(s.Vel, upv)).Length;
            Check($"predictor: a downed body crawls ({hs:0.00} m/s <= {Rules.CrawlSpeed})", hs > 0.1 && hs <= Rules.CrawlSpeed + 1e-6);

            var defs = Defs.Parse("{\"planet\":{\"radius\":1000},\"security\":[{\"zone\":\"spawn\",\"security\":\"safe\",\"dir\":[0,1,0],\"radius\":40}," +
                "{\"zone\":\"camp\",\"security\":\"contested\",\"dir\":[1,0,0],\"radius\":0}]}");
            double a30 = 30.0 / 1000, a50 = 50.0 / 1000;
            Check("security: 30 m of arc from the spawn dir is safe", defs.IsSafe(1000 * System.Math.Sin(a30), 1000 * System.Math.Cos(a30), 0));
            Check("security: 50 m of arc is contested (radius 40)", !defs.IsSafe(1000 * System.Math.Sin(a50), 1000 * System.Math.Cos(a50), 0));
            Check("security: a contested row is never safe; height does not matter (it is an angle)",
                !defs.IsSafe(1000, 0, 0) && defs.IsSafe(0, 1060, 0));
            Check("security: no table = everywhere contested", !Defs.Parse("{}").IsSafe(0, 1000, 0));

            Check("bag: the title is the owner's", BagTitle("Kade") == "Kade's bag" && BagTitle("") == "Dropped bag");
            Check("revive: refusals read as words", ReviveRefusal("safe_zone") != null && ReviveRefusal("busy") != null && ReviveRefusal("zzz") == null
                && ReviveEndWords("range") == "too far away");
        }
    }
}
