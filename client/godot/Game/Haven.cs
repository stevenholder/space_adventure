using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

// All route graphics use server-authored tangent frames. No local placement
// guesses, teleport triggers, faction assignments or invisible walls.
internal readonly record struct HavenStop(string Name, string Activity, Vector3 Pos, bool Regional = false)
{
    public float Distance(Vector3 from, float radius) => from.AngleTo(Pos) * radius;
}

internal static class Haven
{
    internal static string WorkshopHint(DrillGuide? plan, int held, bool job, string bags, string interact, bool yard)
    {
        if (job && held >= 10)
            return $"FIRST SCRAP   /   [{interact}] Turn in 10 scrap at Vex or Oru before crafting";
        if (job)
            return $"FIRST SCRAP   /   {held} / 10   •   Recover red-striped engines for Vex or Oru";
        if (plan is not { Equipped: false } guide) return "";
        if (guide.Owned) return $"[{bags}] Backpack   /   Equip the drill in TOOL";
        if (!guide.Ready) return yard
            ? $"SALVAGE YARD   /   Recover red-striped engines   •   {guide.Scrap} more scrap for a drill"
            : $"Optional drill   /   {guide.Scrap} more scrap from the east salvage yard";
        return yard ? $"[{bags}] Backpack → Craft   /   {guide.Next}" : $"Optional drill   /   {guide.Next}";
    }

    internal static bool PestTarget(EntityView v) =>
        v.Type == EntityType.Npc && v.Label == "mob.blob.green_blob" && !v.Dead && v.Health > 0;

    internal static string PestAction(Character player, bool markers = true)
    {
        static string Key(string id) => $"[{Binds.Name(Binds.Of(id))}]";
        if (player.Primary == "") return $"{Key("bags")} Backpack • Equip a gun";
        if (player.Held != player.Primary) return $"{Key("swap")} Switch to your gun";
        if (player.Magazine == 0)
        {
            if (player.Reserve > 0) return $"{Key("reload")} Reload";
            string ammo = player.PrimaryWeapon?.AmmoItem;
            return ammo == "ammo.cell" ? "Buy cells from Mira" :
                string.IsNullOrEmpty(ammo) ? "Find ammunition" : $"Find {player.Defs.ItemName(ammo)}";
        }
        return markers ? "Hunt BLOB ▼ targets • 80 m west of the mast" : "Hunt blobs • 80 m west of the mast";
    }

    private const string Ink = "162631", Steel = "475463", Cream = "f5eed6", Amber = "ffa637";
    private static MeshInstance3D Bar(Node3D parent, Vector3 pos, Vector3 size, string tint, float slope = 0, bool lit = false)
    {
        var m = new StandardMaterial3D { AlbedoColor = new Color(tint), Roughness = .62f, Metallic = .3f };
        if (lit) { m.EmissionEnabled = true; m.Emission = new Color(tint); m.EmissionEnergyMultiplier = .8f; }
        var part = new MeshInstance3D { Mesh = new Godot.BoxMesh { Size = size }, Position = pos,
            RotationDegrees = new(0,0,slope), MaterialOverride = m, VisibilityRangeEnd = 95 };
        parent.AddChild(part);
        return part;
    }

    private static void Type(Node3D node, float y, float z, string text, float height, string tint)
    {
        node.AddChild(new Label3D { Position = new(0,y,z), RotationDegrees = new(0,z < 0 ? 180 : 0,0), Text = text, FontSize = 64,
            PixelSize = height/64, OutlineSize = 0, Modulate = new Color(tint), VisibilityRangeEnd = 48 });
    }

    public static void Build(Node3D node, string asset)
    {
        var id = asset.Split('.')[^1];
        string color = id switch {
            "compact" => "2458b8", "league" => "bc442b", "assembly" => "17664f", _ => Amber
        };
        var (title, sub) = id switch {
            "port" => ("HAVEN   /   01", "PUBLIC LANDING   •   PEACE ZONE"),
            "build" => ("SOUTH COMMON", "OPEN BUILDING PLOTS"),
            "causeway" => ("NORTH CAUSEWAY", "N    /    BREAKWATER COMPACT"),
            "market" => ("MARKET", "VEX • JOBS   /   MIRA • TRADE"),
            "shop" => ("FOUNDRY", "WORKBENCH    /    FORGE"),
            "salvage" => ("EAST YARD", "E  SALVAGE   /   SE  CANOPY"),
            "quarry" => ("WEST MINE", "W  ORE + HERD   /   SW  KILN"),
            "compact" => ("BREAKWATER COMPACT", "N    /    RESCUE DEPOT"),
            "league" => ("KILN LEAGUE", "SW    /    METALWORKS"),
            "assembly" => ("CANOPY ASSEMBLY", "SE    /    SURVEY LAB"),
            _ => ("HAVEN", "")
        };
        bool trail = asset.StartsWith("haven.trail.");
        bool gate = color != Amber && !trail;
        if (trail)
        {
            Bar(node,new(0,.8f,0),new(.18f,1.9f,.18f),Ink);
            Bar(node,new(0,1.6f,0),new(.42f,.8f,.24f),color);
            Bar(node,new(0,2.08f,0),new(.4f,.12f,.24f),Cream,0,true);
            Type(node,1.62f,.13f,id switch { "compact"=>"N", "league"=>"SW", _=>"SE" },.21f,Cream);
            Type(node,1.62f,-.13f,id switch { "compact"=>"S", "league"=>"NE", _=>"NW" },.21f,Cream);
            return;
        }
        if (id is "market" or "port" or "shop")
            node.AddChild(new OmniLight3D { Position = new(0,2.4f,.9f), LightEnergy = .68f,
                LightColor = new Color("ffdfa8"), OmniRange = 8, ShadowEnabled = false,
                DistanceFadeEnabled = true, DistanceFadeBegin = 25, DistanceFadeLength = 10 });
        float w = gate ? 7 : id == "port" ? 4.4f : 3.25f;
        float y = gate ? 4.9f : id == "port" ? 3.6f : 2.65f;
        foreach (float side in new[]{-1f,1f})
        {
            float x = (w/2-.18f)*side;
            Bar(node,new(x,y/2-.1f,0),new(.22f,y+.28f,.3f),Steel);
            Bar(node,new(x,.44f,0),new(.34f,1.1f,.42f),Ink);
            Bar(node,new(x,1.08f,0),new(.28f,.2f,.38f),color);
            Bar(node,new(x,y-.82f,0),new(.24f,.42f,.32f),color,0,true);
            if (gate)
            {
                Bar(node,new(x,y*.5f,-1.4f),new(.44f,y,.55f),color);
                Bar(node,new(x,y-.7f,-.72f),new(.37f,.22f,1.65f),Steel);
                if (id == "league")
                    Bar(node,new(x*.79f,y+.96f,0),new(.31f,2.2f,.32f),color,-36);
            }
        }
        if (id == "compact")
            Bar(node,new(0,y+.89f,0),new(w+.85f,.55f,.95f),color);
        if (id == "assembly")
            for (int i=0;i<16;i++)
            {
                float angle = i*Mathf.Pi/16;
                Bar(node,new(3.35f*Mathf.Cos(angle+Mathf.Pi/32),y+.5f+1.6f*Mathf.Sin(angle+Mathf.Pi/32),0),
                    new(.72f,.2f,.35f),color,-Mathf.RadToDeg(Mathf.Atan2(1.6f*Mathf.Cos(angle+Mathf.Pi/32),3.35f*Mathf.Sin(angle+Mathf.Pi/32))));
            }
        Bar(node,new(0,y,0),new(w+.15f,1.18f,.38f),Steel);
        Bar(node,new(0,y,.21f),new(w,1.08f,.09f),Ink);
        Bar(node,new(0,y+.55f,.22f),new(w,.095f,.12f),color,0,true);
        Bar(node,new(0,y-.52f,.22f),new(w,.065f,.12f),color);
        Type(node,y+.14f,.28f,title,gate ? .42f : .32f,Cream);
        Type(node,y-.25f,.28f,sub,gate ? .22f : .156f,Amber);
        var (backTitle,backSub) = id switch {
            "shop" or "market" => (title,sub),
            "port" => ("LANDING PAD   01", "FOUNDRY   /   MARKET"),
            "causeway" => ("HAVEN PORT", "LANDING FIELD"),
            "compact" => ("HAVEN PORT","S    /    RETURN TRAIL"),
            "league" => ("HAVEN PORT","NE    /    RETURN TRAIL"),
            "assembly" => ("HAVEN PORT","NW    /    RETURN TRAIL"),
            _ => ("HAVEN PORT","MARKET   /   FOUNDRY")
        };
        Bar(node,new(0,y,-.21f),new(w,1.08f,.09f),Ink);
        Bar(node,new(0,y+.55f,-.22f),new(w,.095f,.12f),color,0,true);
        Type(node,y+.14f,-.28f,backTitle,gate ? .42f : .32f,Cream);
        Type(node,y-.25f,-.28f,backSub,gate ? .22f : .156f,Amber);
    }
}

public partial class Boot
{
    private readonly bool _logHavenWalk = Flag("-havenLog");
    private double _walkStart = -1, _walkSample;
    private Vector3 _walkLast;
    private bool _nearVex, _nearWreck;
    private int _walkScrap;

    private void LogHavenWalk()
    {
        if (_character.Defs?.Planet == null || _here?.Space == true || Clock.Now < _walkSample) return;
        _walkSample = Clock.Now + .1;
        var p = Viewer.Pos;
        var feet = Frame.ToGodot(p);
        if (feet.Length() < 1) return;
        void Log(string entry) => GD.Print(System.FormattableString.Invariant(
            $"Haven walk {Clock.Now - _walkStart:F2}s  {entry}  x={p.X:F1} z={p.Z:F1}"));
        int scrap = _character.Count("mat.scrap");
        if (_walkStart < 0)
        {
            _walkStart = Clock.Now;
            _walkLast = feet;
            _walkScrap = scrap;
            Log($"Start seed={_net.WorldSeed} markers={!Flag("-uiNoMarkers")}");
        }
        if (_walkLast.DistanceTo(feet) >= 2)
        {
            Log("Position");
            _walkLast = feet;
        }
        bool vex = false, wreck = false;
        foreach (var v in _views.All)
        {
            if (v.Root == null || !v.Root.Visible) continue;
            if (v.Label == "npc.quartermaster") vex |= feet.DistanceTo(v.Root.GlobalPosition) <= 3;
            if (v.Label == "node.wreck" && p.X < -18 && p.X > -40 && Mathf.Abs((float)p.Z) < 15)
                wreck |= feet.DistanceTo(v.Root.GlobalPosition) <= 3;
        }
        if (vex != _nearVex) Log(vex ? "Within 3 m of Vex" : "Left Vex");
        if (wreck != _nearWreck) Log(wreck ? "Within 3 m of yard wreck" : "Left wreck");
        _nearVex = vex;
        _nearWreck = wreck;
        if (_walkScrap != scrap) Log($"Scrap in bag={scrap}");
        _walkScrap = scrap;
    }

    private System.Collections.Generic.IEnumerable<HavenStop> HavenStops()
    {
        // Site centres come from the server. Local activities use the same tangent
        // coordinates as relay.json, projected onto the surface.
        HavenStop Local(string name, string activity, double x, double z)
        {
            var axis = new SpaceAdventure.Sim.Vec3(x, _character.Defs.Planet.Radius, z).Normalized();
            return new(name, activity, Frame.ToGodot(axis * _drawnField.SampleRadius(axis)));
        }
        if (_drawn != null && _drawn.Id != "haven")
        {
            // Every city and outpost is laid out alike (tools/gen_worlds.py), its landing field to the north.
            yield return Local("Market and bank", "Quartermaster, bank, bench and forge.", 0, -12.5);
            yield return Local("Shuttle Pad", "Free shuttle to the station overhead.", -34, 46);
            yield return Local("Landing field", "Where ships are parked.", 0, 25);
            if (_character.Defs.Security.Exists(s => s.Zone == "capital")) yield return Local("Seat of the council", "The great hall on the square.", 0, -90);
            foreach (var site in _character.Defs.Security)
            {
                if (site.Dir is not { Length: 3 }) continue;
                var up = new SpaceAdventure.Sim.Vec3(site.Dir[0], site.Dir[1], site.Dir[2]).Normalized();
                (string name, string about) = PlaceNames.Of(_drawn.Id, site.Zone);
                yield return new(name, about, Frame.ToGodot(up * _drawnField.SampleRadius(up)), true);
            }
            yield break;
        }
        yield return Local("Vex  /  Missions", $"[{Binds.Name(Binds.Of("interact"))}] View starter missions.", -3.76, 4.55);
        yield return Local("Mira  /  Market", "Trade scrap for credits, buy gear and cells.", -6.65, 6.05);
        yield return Local("Foundry", "Craft gear at the bench and forge.", 5.5, 5.9);
        yield return Local("Salvage Yard", "First Scrap  /  Gather 10 scrap.", -27, 0);
        yield return Local("West mine", "Ore for the foundry.", 26, 0);
        // docs/SHUTTLE.md "Where": the foot of the shuttle's ramp and the middle of the bays.
        yield return Local("Shuttle Pad", "Free shuttle to Haven Station.", 17, 32);
        yield return Local("Pad 02", "Free shuttles to the three bases.", 8, 68);
        yield return Local("Cargo Yard", "Staging bays for freight.", -18.6, 42);
        yield return Local("South Common", "Build beyond the south gate.", 0, -22);
        foreach (var site in _character.Defs.Security)
        {
            if (site.Dir is not { Length: 3 }) continue;
            var axis = new SpaceAdventure.Sim.Vec3(site.Dir[0],site.Dir[1],site.Dir[2]).Normalized();
            var pos = Frame.ToGodot(axis * _terrain.SampleRadius(axis));
            switch (site.Zone)
            {
                case "relay": yield return new("Haven Port","Market, landing pad and workshops",pos,true); break;
                case "outpost": yield return new("Old scrapyard","Lost Freight  /  Collect 10 scrap",pos,true); break;
                case "camp": yield return new("Abandoned camp","Silent Relay  /  Scout the ruins",pos,true); break;
                case "compact": yield return new("Breakwater Compact","North inlet  /  Rescue depot and ice",pos,true); break;
                case "assembly": yield return new("Canopy Assembly","River valley  /  Resin and workbench",pos,true); break;
                case "league": yield return new("Kiln League","Basalt ridge  /  Iron and forge",pos,true); break;
            }
        }
        double radius = _character.Defs.Planet.Radius;
        if (System.Linq.Enumerable.Any(_character.Defs.Security,s=>s.Zone=="south00"))
        foreach(var district in HavenRegion.Sites)
            yield return new(district.Name,district.Biome,HavenRegion.V(district.Up)*(1500+district.Level),true);
        yield return Local("Western herd", "Pest Control  /  Accept at Vex or Oru first.", radius * System.Math.Tan(80/radius), 0);
    }

    private string HavenWorkshopHint(bool yard)
    {
        if (_handbook?.Tracking == true && !yard) return "";
        if ((!_skills.XP.TryGetValue("construction", out long xp) || xp == 0 || _character.Count("structure.fieldbench") > 0) &&
            !(_missionLog.State.TryGetValue("mission.first_scrap", out var delivery) && delivery.active))
        {
            int scrap = _character.Count("mat.scrap");
            string action = _character.Count("structure.fieldbench") > 0 ? "Place your Field Workbench" :
                scrap >= 6 ? "Make a Field Workbench by hand" : $"Gather {6 - scrap} more Scrap for a Field Workbench";
            return $"[{Binds.Name(Binds.Of("bags"))}] Handbook   /   {action}";
        }
        var plan = DrillGuide.Plan(_character.Defs.Recipes, _character.Count,
            _character.Equipped.TryGetValue("tool", out var tool) && DrillGuide.Worn(tool));
        return Haven.WorkshopHint(plan, _character.Count("mat.scrap"),
            _missionLog.State.TryGetValue("mission.first_scrap", out var job) && job.active,
            Binds.Name(Binds.Of("bags")), Binds.Name(Binds.Of("interact")), yard);
    }

    private FrontierHud.SurfaceGoal HavenHuntHint(int kills) =>
        new("Pest Control", Haven.PestAction(_character, !Flag("-uiNoMarkers")), "200 CR paid on the fourth kill", kills, 4);

    private FrontierHud.SurfaceGoal HavenHint()
    {
        if (_here is { Id: not "haven" } || _character.Defs?.Planet == null || ModalOpen || _map.Open || _seat != 0 || _selfDowned || _hud.Dead)
            return default;
        var mapKey = Binds.Name(Binds.Of("map"));
        string tracked = _missionLog.Tracked;
        if (tracked == "mission.cull.wild" && _missionLog.State.TryGetValue("mission.cull.wild", out var pest) && pest.active)
        {
            return HavenHuntHint(pest.count);
        }
        if (tracked == "mission.first_scrap" && _missionLog.State.TryGetValue("mission.first_scrap", out var job) && job.active)
        {
            int n = _character.Count("mat.scrap");
            return new("First Scrap", n >= 10 ? "Turn in 10 scrap at Vex or Oru" :
                "Recover scrap at the Salvage Yard", "East gate • 180 CR on delivery", System.Math.Min(n, 10), 10);
        }
        if (tracked == "mission.scout.outpost" && _missionLog.State.TryGetValue("mission.scout.outpost", out var freight) && freight.active)
        {
            int n = _character.Count("mat.scrap");
            return new("Lost Freight", n >= 10 ? "Turn in 10 scrap at Vex or Oru" : "Collect 10 scrap at the old scrapyard",
                n >= 10 ? "200 CR on delivery" : $"East gate, then northeast • [{mapKey}] Pin site", System.Math.Min(n, 10), 10);
        }
        if (tracked == "mission.scout.camp" && _missionLog.State.TryGetValue("mission.scout.camp", out var relay) && relay.active)
            return new("Silent Relay", "Scout the abandoned camp northwest of port", $"[{mapKey}] Pin site");
        bool nearPort = Viewer.Pos.Y > 0 && Viewer.Pos.X*Viewer.Pos.X + Viewer.Pos.Z*Viewer.Pos.Z < 24*24 ||
            Viewer.Pos.Y > 0 && System.Math.Abs(Viewer.Pos.X) < 34 && Viewer.Pos.Z is > 22 and < 78; // the landing field
        if (Viewer.Pos.Y > 0 && Viewer.Pos.X is < -20 and > -34 && System.Math.Abs(Viewer.Pos.Z)<10.5)
        {
            string hint = _missionLog.State.TryGetValue("mission.first_scrap", out var scrap) && scrap.active ? "" : HavenWorkshopHint(true);
            return new("Salvage Yard", hint.Length > 0 ? hint : "Recover red-striped engines", $"{_character.Count("mat.scrap")} scrap in bag");
        }
        if (_map.Pin is { } pin && !Flag("-uiNoMarkers"))
        {
            float metres = pin.Distance(Frame.ToGodot(Viewer.Pos), (float)_character.Defs.Planet.Radius);
            if (pin.Name == "Western herd" && _missionLog.State.TryGetValue("mission.cull.wild", out var hunt) && hunt.active)
                return default;
            if (metres < 3 || (metres < 15 && pin.Name is "Old scrapyard" or "Abandoned camp"))
                return new(pin.Name, pin.Activity, $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name == "Canopy Assembly")
                return new(pin.Name, "East gate, then follow the southeast road through the river valley", $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name == "Kiln League")
                return new(pin.Name, "West gate, then follow the southwest road to the basalt ridge", $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name == "Breakwater Compact")
                return new(pin.Name, "Past the landing pad and the ship berths to the north gate, then follow the causeway", $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name is ("Shuttle Pad" or "Pad 02") && Viewer.Pos.Z < 22)
                return new(pin.Name, "Shuttle gate behind the landing pad, then along the lit path to the ramp", $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name == "Cargo Yard" && Viewer.Pos.Z < 22)
                return new(pin.Name, "Cargo gate behind the landing pad, then through the yellow portal", $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name == "Old scrapyard")
                return new(pin.Name, "Take the east gate past the market, then head northeast beyond the wrecks", $"[{mapKey}] Manage pin");
            if (nearPort && pin.Name == "Abandoned camp")
                return new(pin.Name, "Take the west gate past the foundry, then head northwest", $"[{mapKey}] Manage pin");
            if (pin.Name is "Old scrapyard" or "Abandoned camp")
                return new(pin.Name, "Look for the tower, wrecks and mineral deposits", $"[{mapKey}] Manage pin");
        }
        return default;
    }
}
