using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game;

// Dress the server's relay transforms. The same generic structures elsewhere
// retain their original skins. All local offsets are in metres.
internal sealed class HavenPort
{
    private readonly Shader shader = new() { Code = Station.FinishCode };
    // The awning and pennants are single sheets and can be seen from either side.
    private readonly Shader cloth = new() { Code = Station.FinishCode.Replace("shader_type spatial;",
        "shader_type spatial; render_mode cull_disabled;") };
    private readonly ImageTexture tile = Station.SurfaceMap();
    private readonly Dictionary<(string,bool),ShaderMaterial> finishes = new();

    public static string Model(string asset, Vector3 origin)
    {
        if (origin.DistanceTo(new Vector3(0,150,0)) > 31) return null;
        return asset switch {
            "haven.port" => "gateway", "haven.market" => "market", "haven.shop" => "foundry",
            "struct.hab.colony" => "hab", "struct.mast.colony" => "beacon",
            "haven.cart" => "cart", "haven.watch" => "watch", "haven.cargo" => "cargo",
            "struct.wall4.colony" => "wall", "struct.corner.colony" => "post",
            "haven.build" or "haven.quarry" or "haven.salvage" or "haven.causeway" => "bulkhead",
            "station.landing" => "pad", _ => null
        };
    }

    internal void Finish(Node3D holder, bool floor)
    {
        foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(holder))
        {
            if (floor) { mi.ExtraCullMargin=2; mi.CastShadow=GeometryInstance3D.ShadowCastingSetting.Off; }
            for(int i=0;i<mi.Mesh.GetSurfaceCount();i++)
            {
                // The inset lamps must curve with the apron and pad.
                if(mi.GetActiveMaterial(i) is not BaseMaterial3D mat || (mat.EmissionEnabled && !floor)) continue;
                var key=(mat.ResourceName,floor);
                if(!finishes.TryGetValue(key,out var surface))
                {
                    bool canvas = mat.ResourceName=="Saffron canvas";
                    surface=new ShaderMaterial { Shader=canvas ? cloth : shader };
                    surface.SetShaderParameter("swatch",tile);
                    surface.SetShaderParameter("paint",mat.AlbedoColor);
                    surface.SetShaderParameter("metal",mat.Metallic);
                    surface.SetShaderParameter("rough",mat.Roughness);
                    surface.SetShaderParameter("exterior",true);
                    surface.SetShaderParameter("enamel",mat.ResourceName is "Porcelain enamel" or "Sandstone enamel");
                    surface.SetShaderParameter("tarmac",floor && mat.ResourceName is ("Tarmac" or "Aged aluminium"));
                    surface.SetShaderParameter("port_floor",floor);
                    if (floor && mat.EmissionEnabled)
                    {
                        Color glow = mat.Emission.SrgbToLinear();
                        surface.SetShaderParameter("floor_glow",new Vector3(glow.R,glow.G,glow.B)*mat.EmissionEnergyMultiplier);
                    }
                    surface.SetShaderParameter("fabric",canvas);
                    finishes.Add(key,surface);
                }
                mi.SetSurfaceOverrideMaterial(i,surface);
            }
        }
    }

    public void Place(AssetRegistry assets,Node3D anchor,string model,string asset)
    {
        void Attach(string key) => assets.Attach("struct.haven."+key,anchor,
            holder => Finish(holder,key is "pad" or "apron"));
        if (model=="gateway") Attach("apron");
        var pivot=new Node3D();
        anchor.AddChild(pivot);
        void Sign(string text,float height,float depth,float size,string color="202c37")
        {
            pivot.AddChild(new Label3D { Text=text, Position=new(0,height,depth), FontSize=112,
                RotationDegrees=new(0,depth<0 ? 180 : 0,0),
                PixelSize=size/112, OutlineSize=0,Modulate=new Color(color),VisibilityRangeEnd=64 });
        }
        void Light(Vector3 p,string hex,float power,float range)
        {
            pivot.AddChild(new OmniLight3D { Position=p,LightColor=new Color(hex),LightEnergy=power,
                OmniRange=range, DistanceFadeEnabled=true, DistanceFadeBegin=26,DistanceFadeLength=12 });
        }
        switch(model)
        {
            case "bulkhead":
                var (title,route) = asset switch {
                    "haven.quarry" => ("EAST MINE", "E   ORE + HERD     /     SE   KILN"),
                    "haven.salvage" => ("WEST YARD", "W   SALVAGE     /     SW   CANOPY"),
                    "haven.causeway" => ("NORTH CAUSEWAY", "N   BREAKWATER COMPACT"),
                    _ => ("SOUTH COMMON", "S   OPEN BUILDING PLOTS")
                };
                Sign(title,3.58f,1.17f,.30f,"fff1d2");
                Sign(route,3.27f,1.17f,.15f,"ffc36c");
                Sign("HAVEN PORT",3.58f,-1.17f,.30f,"fff1d2");
                Sign(asset=="haven.causeway" ? "LANDING PAD   01" : "MARKET    /    FOUNDRY",3.27f,-1.17f,.15f,"ffc36c");
                Light(new(0,2.52f,0),"ffe3ad",1.15f,3.5f);
                break;
            case "hab":
                string block = anchor.GlobalPosition.X < 0 ? "HAB   01" : "HAB   02";
                foreach(float side in new[]{-1f,1f})
                {
                    Sign(block,2.91f,3.75f*side,.23f,"ffe6af");
                    Light(new(0,2.26f,4.18f*side),"ffce85",.85f,3.6f);
                }
                break;
            case "beacon":
                pivot.Scale=new(1,.246f,1);
                break;
            case "gateway":
                Sign("LANDING PAD   01",4.39f,-.852f,.52f);
                Sign("<   FOUNDRY              MARKET   >",4.02f,-.852f,.246f);
                foreach(float side in new[]{-1f,1f})
                    Light(new(side*1.8f,4.51f,-2.8f),"ffe8bc",1.65f,5.5f);
                foreach(float side in new[]{-1f,1f})
                    Light(new(side*2.4f,3.13f,.45f),"ffbd69",1.5f,4.1f);
                Sign("HAVEN PORT",4.26f,.59f,.65f);
                Light(new(0,4.45f,3.5f),"fff2da",.74f,7);
                break;
            case "market":
                foreach(float side in new[]{-1f,1f})
                    Light(new(side*1.65f,2.23f,.95f),"ffb45a",1.15f,3.15f);
                Sign("MARKET",3.55f,.46f,.52f);
                Light(new(0,3.84f,-3.82f),"ffe8bc",1.5f,5.2f);
                Sign("MARKET",3.68f,-1.93f,.47f);
                Sign("VEX   /   TRADE",3.37f,-1.93f,.175f);
                Light(new(0,2.18f,-.29f),"ffc777",.85f,3.4f);
                Light(new(0,2.12f,1.57f),"ffc777",.75f,5.4f);
                Light(new(0,4,2.64f),"ffeed6",.48f,5);
                break;
            case "foundry":
                Light(new(-1,2.89f,.41f),"ffcf88",1.35f,4.6f);
                Sign("FOUNDRY",3.88f,2.29f,.6f);
                Light(new(0,4.1f,-4.32f),"ffe8bc",1.8f,6.5f);
                Sign("FOUNDRY",4,-2.31f,.51f);
                Sign("WORKBENCH   /   FORGE",3.66f,-2.31f,.18f);
                Light(new(0,3.45f,4.12f),"ffdfab",1.5f,6);
                Light(new(2,1.15f,1.94f),"ff731b",1.52f,3.4f);
                break;
        }
        assets.Attach("struct.haven."+model,pivot,holder=>Finish(holder,model=="pad"));
    }
}
