using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

// All route graphics use server-authored tangent frames. No local placement
// guesses, teleport triggers, faction assignments or invisible walls.
internal static class Haven
{
    internal static bool PestTarget(EntityView v) =>
        v.Type == EntityType.Npc && v.Label == "mob.blob.green_blob" && !v.Dead && v.Health > 0;

    internal static string PestAction(Character player)
    {
        static string Key(string id) => $"[{Binds.Name(Binds.Of(id))}]";
        if (player.Primary == "") return $"{Key("bags")} Backpack • Equip a gun";
        if (player.Held != player.Primary) return $"{Key("swap")} Switch to your gun";
        if (player.Magazine == 0)
        {
            if (player.Reserve > 0) return $"{Key("reload")} Reload";
            string ammo = player.PrimaryWeapon?.AmmoItem;
            return ammo == "ammo.cell" ? "Buy cells from Vex" :
                string.IsNullOrEmpty(ammo) ? "Find ammunition" : $"Find {player.Defs.ItemName(ammo)}";
        }
        return "Hunt marked blobs • 80 m east of the mast";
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
            "market" => ("MARKET", "VEX    /    JOBS + TRADE"),
            "shop" => ("FOUNDRY", "WORKBENCH    /    FORGE"),
            "salvage" => ("WEST YARD", "W  SALVAGE   /   SW  CANOPY"),
            "quarry" => ("EAST MINE", "E  ORE + HERD   /   SE  KILN"),
            "compact" => ("BREAKWATER COMPACT", "N    /    RESCUE DEPOT"),
            "league" => ("KILN LEAGUE", "SE    /    METALWORKS"),
            "assembly" => ("CANOPY ASSEMBLY", "SW    /    SURVEY LAB"),
            _ => ("HAVEN", "")
        };
        bool trail = asset.StartsWith("haven.trail.");
        bool gate = color != Amber && !trail;
        if (trail)
        {
            Bar(node,new(0,.8f,0),new(.18f,1.9f,.18f),Ink);
            Bar(node,new(0,1.6f,0),new(.42f,.8f,.24f),color);
            Bar(node,new(0,2.08f,0),new(.4f,.12f,.24f),Cream,0,true);
            Type(node,1.62f,.13f,id switch { "compact"=>"N", "league"=>"SE", _=>"SW" },.21f,Cream);
            Type(node,1.62f,-.13f,id switch { "compact"=>"S", "league"=>"NW", _=>"NE" },.21f,Cream);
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
            "causeway" => ("HAVEN PORT", "LANDING PAD   01"),
            "compact" => ("HAVEN PORT","S    /    RETURN TRAIL"),
            "league" => ("HAVEN PORT","NW    /    RETURN TRAIL"),
            "assembly" => ("HAVEN PORT","NE    /    RETURN TRAIL"),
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
    private string HavenHint()
    {
        if (_character.Defs?.Planet?.Id != "haven" || ModalOpen || _map.Open || _seat != 0 || _selfDowned || _hud.Dead)
            return "";
        if (_missionLog.State.TryGetValue("mission.cull.wild", out var pest) && pest.active)
        {
            return $"PEST CONTROL   {pest.count} / 4   •   {Haven.PestAction(_character)}   •   200 CR on fourth kill";
        }
        if (_missionLog.State.TryGetValue("mission.first_scrap", out var job) && job.active)
        {
            int n = _character.Count("mat.scrap");
            return n >= 10 ? $"FIRST SCRAP    [{Binds.Name(Binds.Of("journal"))}] Turn in at Vex or Oru" :
                $"FIRST SCRAP    {n} / 10    •    Salvage wrecks in the west yard";
        }
        if (NearestBoard() != 0)
            return $"[{Binds.Name(Binds.Of("journal"))}] Open the journal and accept an optional job";
        return "";
    }
}
