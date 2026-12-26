// The client's side of the supply war (docs/FRONTIER-WAR.md): the messages, the map
// of the planet, what the HUD shows of it, its counters, and where one comes back.
// What is known is in client/shared/Core/War.cs.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private const float CounterReach = 5, VehicleReach = 30;
    private const double NearPlaces = 1600, SightReach = 110;

    private WarState _war;      // null on a planet without places
    private WorldPack _warPack; // of which it is
    private WarFeed _feed;
    private FrontierMap _warMap;
    private WarStanding _standing = new();
    private readonly List<WarMsg> _warEarly = new(); // came before the ground did
    private FreightView _freight;
    private RecruitView _recruit;
    private StoreView _store;
    private readonly Dictionary<uint, List<ItemStack>> _holds = new();
    private readonly FrontierHud.WarView _warHud = new();
    private readonly List<(uint id, Stance side)> _seenBodies = new();
    private double _lookedAround, _enteredAt;
    private WarState _arrivedAt; // whose planet's name was shown since we came to it
    private string _respawnAsked = "", _tradeAsked = "";
    private WarLine _lastLine;

    private bool WarPanelOpen => _freight?.Open == true || _recruit?.Open == true || _store?.Open == true;
    /// <summary>Dead, and there is a choice of where to come back.</summary>
    private bool Returning => _hud.Dead && _war is { On: true } && _war.Mine != "" && _warMap != null;

    private void WarClose()
    {
        foreach (ModalView v in new ModalView[] { _freight, _recruit, _store })
            if (v?.Open == true) v.Show(false);
    }

    /// <summary>After the ground came: a war where its file has places.</summary>
    private void StandWar()
    {
        WorldPack pack = _file?.Pack;
        if (pack != null && pack == _warPack) return;
        WarClose();
        _warMap?.Finish();
        _warMap?.QueueFree();
        (_war, _warPack, _feed, _warMap, _freight, _recruit, _store) = (null, pack, null, null, null, null, null);
        _hudView.SetWar(null);
        _map.War = null;
        _views.MapCivil = false;
        if (pack == null || pack.Map.Nodes.Length == 0) { _warEarly.Clear(); return; }
        _war = new WarState(pack.Map, pack.Ground.Datum);
        _feed = new WarFeed();
        _war.Apply(_standing);
        _warMap = new FrontierMap(_war, _feed, pack) { Visible = false, ZIndex = 80, Pin = PinPlace, Respawn = AskRespawn, StanceOf = m => StanceOf(m.Label) };
        _ui.Root.AddChild(_warMap);
        _warMap.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        _map.War = _warMap;
        _views.MapCivil = true;
        LoadFound();
        _freight = new FreightView(_ui.Root, _war, _character, Loads, Trade, def => _net.Send(Freight.Draw(NextCmdSeq(), _freight.Place.Id, def)), PinPlace) { NameOf = VehicleName };
        _recruit = new RecruitView(_ui.Root, _war, join => _net.Send(Freight.Pledge(NextCmdSeq(), _recruit.Npc, join)));
        _store = new StoreView(_ui.Root, _war, _character, _icons, (item, n) => _net.Send(Freight.Buy(NextCmdSeq(), _store.Npc, item, n)));
        foreach (WarMsg m in _warEarly) OnWar(m);
        _warEarly.Clear();
    }

    // ---- what the server says --------------------------------------------------

    private void OnWar(WarMsg m)
    {
        if (_war == null)
        {
            if (m.Full) _warEarly.Clear();
            if (_warEarly.Count < 500) _warEarly.Add(m);
            return;
        }
        _war.Apply(m, Clock.Now);
        if (m.News != null) foreach (WarNews n in m.News) _feed.Add(_war, n, WarSpot(), Clock.Now);
        if (_freight.Open && m.Places?.ContainsKey(_freight.Place.Id) == true) _freight.Rebuild();
    }

    private void OnStanding(byte[] data)
    {
        _standing = WarStanding.Parse(data);
        _war?.Apply(_standing);
        _net.Send(Interaction.InventoryCmd(NextCmdSeq())); // a place taken pays credits too, and nothing else says so
        foreach (ModalView v in new ModalView[] { _freight, _recruit, _store })
            if (v?.Open == true) v.Rebuild();
    }

    private void WarResult(CmdResult r)
    {
        if (_war == null || r.Opcode is < Op.Pledge or > Op.FactionStore) return;
        string no = r.Ok ? "" : WarRefusals.Text(Refusals.CodeOf(r.Body));
        if (r.Ok && r.Opcode is Op.Freight or Op.FactionStore) _character.OnWallet(r.Body);
        switch (r.Opcode)
        {
            case Op.Freight:
                if (r.Ok) Traded(Freight.Parse<FreightReply>(r.Body, "freight"));
                else _freight.Say(no, true);
                break;
            case Op.Draw:
                _freight.Say(r.Ok ? "It stands ready in a bay. Get in and drive." : no, !r.Ok);
                break;
            case Op.Pledge:
                _recruit.Say(!r.Ok ? no : Freight.Parse<WarStanding>(r.Body, "pledge").Faction is { Length: > 0 } f ? $"Welcome to the {Factions.Short(f)}." : "You belong to nobody now.");
                break;
            case Op.FactionStore:
                if (r.Ok) _store.Rows = Freight.Parse<StoreReply>(r.Body, "faction_store").Rows;
                _store.Say(no);
                break;
            case Op.RespawnAt:
                if (r.Ok) _warMap.RespawnAt = _respawnAsked;
                _warMap.Refused = r.Ok ? "" : $"{(_war.Places.TryGetValue(_respawnAsked, out WarPlace there) ? there.Name + ": " : "")}{no}";
                break;
        }
    }

    private void Tell(string text)
    {
        _interact.Notice = text;
        _noticeUntil = Clock.Now + 3;
    }

    // ---- freight ---------------------------------------------------------------

    /// <summary>The bag, and each vehicle by the counter whose hold we may open.</summary>
    private List<Cargo> Loads()
    {
        var all = new List<Cargo> { new() { Name = "Your bag", In = _character.Inventory?.ToList() ?? new(), Kg = _character.Gear.Kg, Cap = _character.Gear.Cap } };
        if (_freight?.Place is not { } place || !place.Marks.TryGetValue("counter", out Vec3 counter)) return all;
        foreach (EntityView v in _views.All)
        {
            if (v.Type != EntityType.Vehicle || v.Root == null || CargoOf(v) <= 0 || (Frame.Where(v.Root.GlobalPosition) - counter).Length > VehicleReach) continue;
            VehicleSight s = SightOf(v);
            if (!s.HoldOpens || s.LockedOut) continue;
            _holds.TryGetValue(v.Id, out List<ItemStack> held);
            all.Add(new Cargo { Vehicle = v.Id, Name = (s.Whose == Whose.Mine ? "Your " : s.Whose == Whose.Party ? s.Owner + "'s " : "") + VehicleName(v.Label), In = held, Cap = CargoOf(v),
                Kg = held?.Sum(i => (_character.Defs.Item(i.item)?.Weight ?? 0) * Math.Max(1, i.qty)) ?? 0 });
        }
        return all;
    }

    /// <summary>good null: only ask what is in the chosen hold.</summary>
    private void Trade(string good, int n)
    {
        if (_freight.Place is not { } p) return;
        if (good == null && _freight.Vehicle == 0) return;
        _tradeAsked = good ?? Freight.Supply;
        if (WarMarket.Holds(_war.Rules, p, _tradeAsked) <= 0) _tradeAsked = Freight.Raw;
        _tradeVehicle = _freight.Vehicle;
        _net.Send(Freight.Trade(NextCmdSeq(), p.Id, _tradeAsked, n, _tradeVehicle));
    }

    private uint _tradeVehicle;

    private void Traded(FreightReply r)
    {
        if (_freight.Place == null) return;
        if (_tradeVehicle != 0) _holds[_tradeVehicle] = r.Hold is Newtonsoft.Json.Linq.JArray list ? list.ToObject<List<ItemStack>>() : new List<ItemStack>();
        _war.Stocked(_freight.Place.Id, _tradeAsked, r.Stock);
        string what = _tradeAsked == Freight.Supply ? "supply" : "raw freight";
        _freight.Say(r.Cases == 0 ? "" : $"{(r.Cases > 0 ? "Bought" : "Sold")} {Math.Abs(r.Cases)} {(Math.Abs(r.Cases) == 1 ? "case" : "cases")} of {what}", false);
        if (r.Cases != 0) _sfx.Play("ui.notify");
    }

    private void OpenFreight(WarPlace p)
    {
        CloseAllPanels();
        _holds.Clear();
        _freight.Vehicle = 0;
        _freight.OpenOn(p);
        _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
        foreach (Cargo l in Loads())
            if (l.Vehicle != 0) { _freight.Vehicle = l.Vehicle; Trade(null, 0); break; }
    }

    /// <summary>F: true if it was for one of the war's counters.</summary>
    private bool WarInteract()
    {
        if (_war == null) return false;
        if (WarPanelOpen) { WarClose(); return true; }
        if (_interact.TargetType == EntityType.Npc && _views.TryGet(_interact.Target, out EntityView v) && WarService(v.Label) is { } job)
        {
            CloseAllPanels();
            string f = Factions.OfNpc(v.Label);
            if (job == "recruiter") _recruit.OpenOn(v.Id, f);
            else { _store.OpenOn(v.Id, f); _net.Send(Freight.Store(NextCmdSeq(), v.Id)); }
            return true;
        }
        if (_interact.Target != 0 || CounterHere() is not { } p) return false;
        OpenFreight(p);
        return true;
    }

    /// <summary>"recruiter" or "quartermaster" of a faction, null for anybody else.</summary>
    internal static string WarService(string label) =>
        Factions.Is(Factions.OfNpc(label)) && label.Substring(label.LastIndexOf('.') + 1) is "recruiter" or "quartermaster" ? label.Substring(label.LastIndexOf('.') + 1) : null;

    private WarPlace CounterHere() => _war is { On: true } && _seat == 0 && !InSpace ? _war.NearMark("counter", _predictor.State.Pos, CounterReach) : null;

    // ---- coming back -----------------------------------------------------------

    /// <summary>What a member who has said nothing gets on top of the usual delay (docs/FRONTIER-WAR.md), s.</summary>
    private const double ChooseMore = 10;

    /// <summary>place "": the capital of one's faction.</summary>
    private void AskRespawn(string place)
    {
        _respawnAsked = place;
        _net.Send(Freight.RespawnAt(NextCmdSeq(), place));
    }

    /// <summary>Keys while dead: the number of a place in the list.</summary>
    private void ReturnKeys()
    {
        if (!Returning) return;
        List<WarPlace> all = _war.Respawns(WarSpot());
        for (int i = 0; i < Math.Min(FrontierMap.ReturnRows, all.Count); i++)
            if (_input.Pressed(Key.Key1 + i) || _input.Pressed(Key.Kp1 + i)) AskRespawn(all[i].Id);
        if (_input.Pressed(Key.Key0) || _input.Pressed(Key.Kp0)) AskRespawn("");
    }

    // ---- small places one was near ---------------------------------------------

    private string FoundKey => _here?.Id ?? "frontier";

    private void LoadFound()
    {
        var file = new ConfigFile();
        if (file.Load("user://sa.cfg") != Error.Ok) return;
        var ids = new HashSet<string>(file.GetValue("found", FoundKey, "").AsString().Split(' '));
        foreach (SmallPlace s in _war.Small) s.Found = ids.Contains(s.Id);
        _warMap.Found();
    }

    private void SaveFound()
    {
        _warMap.Found();
        if (Arg("-token") != null) return; // a rig's run finds nothing for the player
        var file = new ConfigFile();
        file.Load("user://sa.cfg");
        file.SetValue("found", FoundKey, string.Join(" ", _war.Small.Where(s => s.Found).Select(s => s.Id)));
        file.Save("user://sa.cfg");
    }

    // ---- each frame ------------------------------------------------------------

    /// <summary>Where we are, from the planet's middle.</summary>
    private Vec3 WarSpot() => Viewer.Pos - MiddleOf(_drawn);

    private void PinPlace(WarPlace p) => _map.TogglePin(new HavenStop(p.Name, WarPlace.KindName(p.Kind), Frame.ToGodot(p.Dir * _war.Datum), true));

    /// <summary>What another body is to us: null for one the war says nothing about.</summary>
    private Stance? SideOf(EntityView v)
    {
        if (_war == null) return null;
        string theirs = v.Type == EntityType.Npc ? Factions.OfNpc(v.Label) : v.Type == EntityType.Player ? v.Worn.TryGetValue("faction", out string f) ? f : "" : null;
        if (theirs == null || theirs == "" && v.Type == EntityType.Npc) return null;
        return _war.Toward(theirs);
    }

    private Stance StanceOf(string player)
    {
        foreach (EntityView v in _views.All)
            if (v.Type == EntityType.Player && v.Label == player) return SideOf(v) ?? Stance.Neutral;
        return Stance.Neutral;
    }

    private void WarFrame()
    {
        bool shown = _war is { On: true } && !InSpace && !_hud.Dead && !_map.Open;
        _hudView.SetWar(shown ? _warHud : null);
        if (_war == null || !_worldBuilt) return;
        _structures.Flags?.Follow(_war, (float)Clock.Dt);
        double now = Clock.Now;
        Vec3 at = WarSpot();
        if (_warMap.Visible && !Returning && !_map.Open) _warMap.Visible = false;
        if (Returning)
        {
            if (!_warMap.Visible) { (_warMap.RespawnAt, _warMap.Refused) = (null, ""); _warMap.Zoom(9); _warMap.Opened(); CloseAllPanels(); }
            _warMap.Visible = true;
            _warMap.Back = _warMap.RespawnAt == null ? Math.Max(0, Hud.RespawnDelay + ChooseMore - (Clock.Now - _hud.DeadSince)) : _hud.RespawnIn;
            _warMap.Refresh(at, Viewer.Facing, MapMarkers());
        }
        else _warMap.Back = -1;
        if (InSpace) { _arrivedAt = null; return; }
        if (_war.Find(at) is { Count: > 0 } found)
        {
            SaveFound();
            Tell($"Found: {_war.Small.First(s => s.Id == found[0]).Name}");
        }
        if (_freight.Open && CounterHere() != _freight.Place) _freight.Show(false);
        if (_recruit.Open && OutOfCounterRange(_recruit.Npc)) _recruit.Show(false);
        if (_store.Open && OutOfCounterRange(_store.Npc)) _store.Show(false);
        if (!shown) return;

        _warHud.Bar = _war.Bar(at, out WarBar bar) ? bar : null;
        if (_arrivedAt != _war) (_arrivedAt, _warHud.Planet, _enteredAt) = (_war, _drawn?.Name is { Length: > 0 } planet ? planet : null, now);
        else if (_warHud.Planet == null && _war.Entered(at, now) is { } entered) (_warHud.Entered, _enteredAt) = (entered, now);
        _warHud.EnteredFor = now - _enteredAt;
        if (_warHud.EnteredFor > FrontierHud.EnteredShows) (_warHud.Entered, _warHud.Planet) = (null, null);
        _warHud.Line = ModalOpen ? null : _feed.Now(now, out _warHud.LineFor);
        if (_warHud.Line != _lastLine && (_lastLine = _warHud.Line) is { Side: Stance.Enemy }) _sfx.Play("ui.notify");

        _warHud.Places.Clear();
        foreach (WarPlace p in _war.Places.Values.Where(p => _war.Metres(at, p) is var m && m < NearPlaces && m > p.Reach).OrderByDescending(p => _war.Metres(at, p)))
            _warHud.Places.Add((Bearing.To(at, Viewer.Facing, p.Dir * _war.Datum), p.Owner, _war.Metres(at, p)));
        if (now - _lookedAround > .3)
        {
            _lookedAround = now;
            Vector3 eye = _camera.GlobalPosition;
            _seenBodies.Clear();
            foreach (var (v, side) in _views.All.Where(v => v.Root != null && v.Root.Visible && !v.Dead && !v.IsSelf && (v.ParentId == 0 || v.Seat == 1)).Select(v => (v, side: SideOf(v)))
                .Where(b => b.side != null && b.v.Root.GlobalPosition.DistanceTo(eye) < SightReach).OrderBy(b => b.v.Root.GlobalPosition.DistanceTo(eye)).Take(14))
                if (!Sfx.Occluded(eye, v.Root.GlobalPosition + Frame.Up(v.Root.GlobalPosition) * .6f, _colliders, _terrain)) _seenBodies.Add((v.Id, side.Value));
        }
        _warHud.Bodies.Clear();
        foreach (var (id, side) in _seenBodies)
            if (_views.TryGet(id, out EntityView v) && v.Root != null) _warHud.Bodies.Add((Bearing.To(Viewer.Pos, Viewer.Facing, Frame.Where(v.Root.GlobalPosition)), side));
    }

    /// <summary>The counters' icons, as the vendors have them; the one we stand at with its key's note.</summary>
    private void WarIcons(List<FrontierHud.Service> services)
    {
        if (_war is not { On: true } || InSpace || _seat != 0) return;
        WarPlace here = CounterHere();
        foreach (WarPlace p in _war.Places.Values)
        {
            if (!p.Marks.TryGetValue("counter", out Vec3 mark) || (mark - _predictor.State.Pos).Length is var far && far > 26) continue;
            Vector3 at = Frame.Draw(mark);
            Vector3 top = at + Frame.Up(at) * 1.7f;
            bool focused = p == here && _interact.Target == 0;
            if (_camera.IsPositionBehind(top)) continue;
            Vector2 on = _camera.UnprojectPosition(top);
            string note = !WarMarket.Serves(p, _war.Mine) ? WarRefusals.Text(p.Owner == "" ? "not_yours" : "enemy") : "Buy and sell cases";
            services.Add(new(on, new(FrontierHud.Glyph.Chest, "Freight", 1.7f, 26, true, "Counter"), (float)far, focused, focused ? note : ""));
        }
    }

    /// <summary>-selftest: flags take the owner's colours, every kit's flag has a cloth, and each refusal has words.</summary>
    private static void WarChecks(Action<string, bool> check)
    {
        var plan = Newtonsoft.Json.JsonConvert.DeserializeObject<WorldPack.Plan>("""{"nodes":[{"id":"C5","type":"depot","lon":10,"lat":0,"owner":"compact","name":"Davit"}],"sites":[],"ways":[]}""");
        var war = new WarState(plan, 5000);
        void Held(string by, bool all) => war.Apply(new WarMsg { Full = all, Places = new() { ["C5"] = new WarPlaceRow { Owner = by } } }, 0);
        Held("compact", true);
        var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, InstanceCount = 2 };
        Vector3 at = Frame.ToGodot(war.Places["C5"].Dir * 5000);
        var flags = new KitFlags();
        flags.Stand(many, [new Transform3D(Basis.Identity, at), new Transform3D(Basis.Identity, -at)], "struct.compact.flagpole", true, false, 0, 0);
        flags.Follow(war, .1f);
        bool before = flags.Flown("C5").SequenceEqual([1f]);
        Held("league", false);
        flags.Follow(war, .1f);
        check("war: a flag in a place takes its new owner's colours, one far from any keeps its own", before && flags.Flown("C5").SequenceEqual([2f]) && flags.Count == 2);
        Held("", false);
        flags.Follow(war, .1f);
        check("war: nobody's place flies the grey one", flags.Flown("C5").SequenceEqual([0f]));

        // A yard: two stillages, one of them twice (its lod1), in a town and beside a machine.
        plan = Newtonsoft.Json.JsonConvert.DeserializeObject<WorldPack.Plan>("""{"nodes":[{"id":"C2","type":"town","lon":10,"lat":0,"owner":"compact","name":"Sailbank"}],"sites":[],"ways":[]}""");
        war = new WarState(plan, 5000);
        var rules = new WarRules { Kinds = new() {
            ["town"] = new WarRules.Kind { Raw = 12, Turns = 40, HoldsSupply = 200, HoldsRaw = 200 }, ["camp"] = new WarRules.Kind { Raw = 30, HoldsSupply = 40, HoldsRaw = 90 },
            ["depot"] = new WarRules.Kind { HoldsSupply = 400 }, ["capital"] = new WarRules.Kind { Supply = 30, HoldsSupply = 600, HoldsRaw = 600 } } };
        at = Frame.ToGodot(war.Places["C2"].Dir * 5000);
        Vector3 aside = at + new Vector3(3, 0, 0);
        flags = new KitFlags();
        foreach (var (spot, raw, supply) in new[] { (at, 48, 0), (at, 48, 0), (aside, 16, 0), (aside + Vector3.Up, 0, 48), (at + Vector3.Up, 0, 0) })
            flags.Stand(new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, InstanceCount = 1 }, [new Transform3D(Basis.Identity, spot)], "struct.common.stillage", false, true, raw, supply);
        (int, int, bool) Yard(double raw, double supply)
        {
            war.Apply(new WarMsg { Full = true, Rules = rules, Places = new() { ["C2"] = new WarPlaceRow { Owner = "compact", Raw = raw, Supply = supply } } }, 0);
            flags.Follow(war, .1f);
            return flags.Shown("C2");
        }
        check("war: a yard shows what is in store, and its machines turn while there is raw freight and room", Yard(100, 50) == (32, 12, true) && Yard(1, 199) == (1, 48, false) && Yard(0, 0) == (0, 0, false) && Yard(200, 200) == (64, 48, false) && Yard(80, 0) == (26, 0, true));
        check("war: a store is shared among the stillages to the last case", KitFlags.Share([16, 16, 48], 80, 80).SequenceEqual([16, 16, 48]) && KitFlags.Share([16, 16, 48], 60, 80).Sum() == 60 && KitFlags.Share([16, 16], 0, 80).Sum() == 0 && KitFlags.Share([], 5, 80).Length == 0 && KitFlags.Share([16], 5, 0)[0] == 0);
        bool Works(string kind, double supply, double raw) { var p = new WarPlace { Kind = kind, Now = new WarPlaceRow { Raw = raw, Supply = supply } }; return war.Works(p); }
        check("war: a place works when the server says so (war.TestWorks)", Works("town", 100, 1) && !Works("town", 100, .9) && !Works("town", 199, 50) && Works("town", 198.9, 50) && Works("camp", 0, 88.9) && !Works("camp", 40, 89)
            && Works("capital", 598, 0) && !Works("capital", 599, 600) && Works("depot", 1, 0) && !Works("depot", .5, 0));
        check("war: the cases and machines of a yard read by their names", KitMoves.Going("stock_raw_3") == new Vector4(0, 0, 0, 20003) && KitMoves.Going("stock_supply_48") == new Vector4(0, 0, 0, 21048) && KitMoves.Needs(new Vector4(0, 0, 0, 21048)) == (true, 0, 48)
            && KitMoves.Going("work_turn_x_0_1_2_30") == KitMoves.Going("go_turn_x_0_1_2_30") + new Vector4(0, 0, 0, 10000) && KitMoves.Going("stock_gold_1") == null && KitMoves.Needs(KitMoves.Going("go_turn_x_0_1_2_30").Value) == default);

        var assets = new AssetRegistry(new StandardMaterial3D());
        string dir = System.IO.Path.Combine(assets.Root ?? "", "structs");
        (string id, KitMarks marks)[] all = !System.IO.Directory.Exists(dir) ? [] : System.IO.Directory.GetFiles(dir, "*.glb")
            .Select(f => (f, n: System.IO.Path.GetFileNameWithoutExtension(f).Split('_', 2))).Where(q => q.n.Length == 2 && Factions.All.Contains(q.n[0])).Select(q =>
            {
                byte[] file = System.IO.File.ReadAllBytes(q.f);
                var doc = KitTown.Header(file, out int body);
                return ($"struct.{q.n[0]}.{q.n[1]}", KitTown.Marks($"struct.{q.n[0]}.{q.n[1]}", file, doc, body));
            }).ToArray();
        string[] bare = all.Where(q => KitFlags.Is(q.id) && !q.marks.Any).Select(q => q.id).ToArray();
        check($"war: every kit's flags and banners have a cloth{(bare.Length == 0 ? "" : ": not " + string.Join(", ", bare))}", all.Length > 0 && bare.Length == 0);
        string[] plain = Factions.All.Where(f => all.Count(q => q.id.StartsWith($"struct.{f}.") && !KitFlags.Is(q.id) && q.marks.Any) < 5).ToArray();
        check($"war: signs and banners on every kit's buildings change with the owner{(plain.Length == 0 ? "" : ": not " + string.Join(", ", plain))}", plain.Length == 0);
        string[] codes = ["out_of_range", "wrong_npc", "standing", "too_soon", "already", "not_yours", "enemy", "no_stock", "no_room", "no_money", "not_owned", "short", "no_bay", "one_only", "out", "cut", "not_dead", "no_war", "not_here"];
        string[] mute = codes.Where(c => WarRefusals.Text(c) == c).ToArray();
        check($"war: each refusal of the contract has words{(mute.Length == 0 ? "" : ": not " + string.Join(", ", mute))}", mute.Length == 0);
    }

    /// <summary>The playtest's hand on the map and the counters (Boot.Playtest.cs).</summary>
    private void PtWar(string[] a)
    {
        switch (a[1])
        {
            case "place": _warMap.ToPlace(a[2]); break;
            case "me": _warMap.ToMe(); break;
            case "far": _warMap.ToFarSide(); break;
            case "zoom": _warMap.Zoom(double.Parse(a[2], System.Globalization.CultureInfo.InvariantCulture)); break;
            case "count": _freight.Count(int.Parse(a[2])); break;
            case "lend": _freight.Lend(); break;
            case "hurt": foreach (EntityView v in _views.All.Where(v => SideOf(v) != null)) v.MaxHealth = (ushort)(v.Health * 3 / 2); break; // their bars show
            case "feed": FeedLine("you died"); break;
            case "pledge": _recruit.Go?.Invoke(); break;
            case "trade": Trade(a[2], int.Parse(a[3])); break;
            case "bag": _freight.Vehicle = 0; _freight.Rebuild(); break;
            case "borrow": _net.Send(Freight.Draw(NextCmdSeq(), _freight.Place.Id, a[2])); break;
            case "store": _net.Send(Freight.Buy(NextCmdSeq(), _store.Npc, a[2], int.Parse(a[3]))); break;
            case "back": AskRespawn(a.Length > 2 ? a[2] : ""); break;
            case "dead": _rigDeathDemo = _hud.Dead = true; _hud.DeadSince = Clock.Now + 5; break; // held there
        }
    }
}
