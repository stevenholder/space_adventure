using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game;

// Dress the server's relay transforms. The same generic structures elsewhere
// retain their original skins. All local offsets are in metres.
internal sealed class HavenPort
{
    private readonly Shader shader = Look.Shader(Station.FinishCode);
    // The awning and pennants are single sheets and can be seen from either side.
    private readonly Shader cloth = Look.Shader(Station.FinishCode.Replace("shader_type spatial;",
        "shader_type spatial; render_mode cull_disabled;"));
    private readonly ImageTexture tile = Station.SurfaceMap();
    private readonly Dictionary<(string,bool),ShaderMaterial> finishes = new();

    /// <summary>The port square and the landing field north of it (docs/SHUTTLE.md "Where").</summary>
    internal static bool Near(Vector3 origin) => origin.DistanceTo(new Vector3(0,1500,0)) <= 90;

    public static string Model(string asset, Vector3 origin)
    {
        if (!Near(origin)) return null;
        return asset switch {
            "haven.port" => "gateway", "haven.market" => "market", "haven.shop" => "foundry",
            "struct.hab.colony" => "hab", "struct.mast.colony" => "beacon",
            "haven.cart" => "cart", "haven.cargo" => "cargo",
            "struct.wall4.colony" => "wall", "struct.corner.colony" => "post",
            "haven.build" or "haven.quarry" or "haven.salvage" or "haven.causeway" or
                "haven.gate.field" or "haven.gate.shuttle" or "haven.gate.cargo" => "bulkhead",
            "station.landing" => "pad", _ => null
        };
    }

    private readonly ShaderMaterial fallingWater=CanopyFalls.Curtain(false);
    private readonly ShaderMaterial whiteWater=CanopyFalls.Curtain(true);
    private readonly ShaderMaterial leavesMaterial = HavenCoast.UmbrellaLeaves();
    private readonly StandardMaterial3D glazing = new() {
        Transparency=BaseMaterial3D.TransparencyEnum.Alpha,
        CullMode=BaseMaterial3D.CullModeEnum.Disabled,
        AlbedoColor=new Color(.42f,.77f,.76f,.22f),
        Metallic=.21f, Roughness=.13f, RimEnabled=true, Rim=.47f
    };

    private readonly ShaderMaterial hearth = new() { Shader = Look.Shader("""
        shader_type spatial;
        render_mode unshaded;
        varying vec3 local_pos;
        void vertex(){ local_pos=VERTEX; }
        void fragment(){
            vec2 q=vec2(local_pos.x,local_pos.y+0.4*local_pos.z);
            float flow=sin(11.0*q.x+3.0*q.y-TIME*2.0)+0.45*sin(21.0*q.x-8.0*q.y+TIME*3.5);
            float heat=clamp(1.0-abs(q.x)*0.76+0.18*flow-0.35*max(0.0,local_pos.y-1.5),0.0,1.0);
            ALBEDO=mix(vec3(0.46,0.016,0.003),vec3(1.0,0.29,0.014),heat)+vec3(0.62,0.55,0.12)*smoothstep(0.75,1.0,heat);
        }
        """) };

    internal void Finish(Node3D holder, bool floor, bool marine=false, bool kiln=false, bool canopy=false)
    {
        foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(holder))
        {
            if (floor) { mi.ExtraCullMargin=2; mi.CastShadow=GeometryInstance3D.ShadowCastingSetting.Off; }
            for(int i=0;i<mi.Mesh.GetSurfaceCount();i++)
            {
                if(mi.GetActiveMaterial(i) is BaseMaterial3D heat && heat.ResourceName=="Molten charge")
                {
                    mi.SetSurfaceOverrideMaterial(i,hearth);
                    continue;
                }
                if(mi.GetActiveMaterial(i) is BaseMaterial3D pane && pane.ResourceName=="Botanical glazing")
                {
                    mi.SetSurfaceOverrideMaterial(i,glazing);
                    continue;
                }
                // The inset lamps must curve with the apron and pad.
                if(mi.GetActiveMaterial(i) is not BaseMaterial3D mat || (mat.EmissionEnabled && !floor)) continue;
                var key=(canopy ? "canopy/"+mat.ResourceName : marine ? "marine/"+mat.ResourceName : kiln ? "kiln/"+mat.ResourceName : mat.ResourceName,floor);
                if(!finishes.TryGetValue(key,out var surface))
                {
                    bool canvas = mat.ResourceName is "Saffron canvas" or "Fire orchid" || mat.ResourceName.StartsWith("Leaf ");
                    surface=new ShaderMaterial { Shader=canvas ? cloth : shader };
                    surface.SetShaderParameter("swatch",tile);
                    // The port's watchtowers wear its own navy instead of the coastguard's blue.
                    surface.SetShaderParameter("paint",Look.Value(!marine && mat.ResourceName=="Coastguard cobalt" ? new Color("20425a") : mat.AlbedoColor));
                    surface.SetShaderParameter("metal",mat.Metallic);
                    surface.SetShaderParameter("rough",mat.Roughness);
                    surface.SetShaderParameter("exterior",true);
                    surface.SetShaderParameter("enamel",mat.ResourceName is "Porcelain enamel" or "Sandstone enamel" or "Coastguard cobalt" or "Kiln oxide");
                    surface.SetShaderParameter("tarmac",floor && mat.ResourceName is ("Tarmac" or "Aged aluminium" or "Pad concrete" or "Yard aggregate"));
                    surface.SetShaderParameter("marine",marine);
                    surface.SetShaderParameter("kiln",kiln);
                    surface.SetShaderParameter("assembly",canopy);
                    surface.SetShaderParameter("crag",mat.ResourceName.StartsWith("Lagoon ") && mat.ResourceName!="Lagoon teak");
                    surface.SetShaderParameter("teak",mat.ResourceName is "Lagoon teak" or "Oiled decking");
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
        void Sign(string text,float height,float depth,float size,string color="202c37",bool interior=false)
        {
            pivot.AddChild(new Label3D { Text=text, Position=new(0,height,depth), FontSize=112,
                RotationDegrees=new(0,depth<0 && !interior ? 180 : 0,0),
                PixelSize=size/112, OutlineSize=0,Modulate=new Color(color),VisibilityRangeEnd=64 });
        }
        // One line for the ferry's countdown (docs/SHUTTLE.md); whoever knows it writes to the whole group.
        // Line is one of the lines to the bases; none means the station's.
        void Status(float height,float depth,float size,string route=null)
        {
            Sign("NO SERVICE",height,depth,size,"ffc36c");
            var line=pivot.GetChild<Label3D>(-1);
            line.AddToGroup("ferry_status");
            line.VisibilityRangeEnd=90;
            if (route!=null) line.SetMeta("line",route);
        }
        void Light(Vector3 p,string hex,float power,float range)
        {
            pivot.AddChild(new OmniLight3D { Position=p,LightColor=new Color(hex),LightEnergy=power,
                OmniRange=range, DistanceFadeEnabled=true, DistanceFadeBegin=26,DistanceFadeLength=12 });
        }
        switch(model)
        {
            case "field.departures":
                foreach (int face in new[]{-1,1})
                {
                    Sign("HAVEN STATION SHUTTLE",5.92f,.62f*face,.38f,"fff1d2");
                    Status(5.08f,.62f*face,.56f);
                }
                break;
            case "field.lines":
                // Large and in the narrow face of the paint, to be read from the shuttle gate, 50 m away.
                Sign("PAD   02     /     SHUTTLES TO THE BASES",4.62f,.72f,.56f,"fff1d2");
                pivot.GetChild<Label3D>(-1).Font=UI.Styles.Display;
                float row=3.72f;
                foreach (var (name,far) in new[]{("BREAKWATER","compact"),("KILN","league"),("CANOPY","assembly")})
                {
                    Sign(name,row,.72f,.64f,"fff1d2");
                    Status(row,.72f,.64f,far); // "BOARDING  0:54" just fits
                    for (int i=-2;i<0;i++)
                    {
                        var label=pivot.GetChild<Label3D>(i);
                        label.Font=UI.Styles.Display;
                        label.HorizontalAlignment=HorizontalAlignment.Left;
                        label.Position=label.Position with { X=i<-1 ? -3.5f : 0 };
                        label.VisibilityRangeEnd=110;
                    }
                    row-=1;
                }
                foreach (int side in new[]{-1,1}) Light(new(2.2f*side,4.6f,1.9f),"ffe2ae",1.6f,5);
                break;
            case "field.portal":
                foreach (int face in new[]{-1,1})
                {
                    Sign("CARGO YARD",5.44f,.21f*face,.52f,"fff1d2");
                    Sign("S T A G I N G     0 1   -   0 6",5.03f,.21f*face,.2f,"ffc36c");
                }
                Light(new(0,4.5f,0),"ffdfa4",1.5f,5.5f);
                break;
            case "field.lamp":
                foreach (int side in new[]{-1,1})
                    Light(new(side*1.1f,4.7f,0),"ffe2ae",1.7f,7);
                break;
            case "field.shelter":
                Light(new(0,2.6f,.2f),"ffe0ac",1.6f,5);
                break;
            case "field.carrier":
                foreach (int side in new[]{-1,1})
                    Light(new(0,4.95f,1.5f*side),"ffdfa4",1.2f,4.5f);
                break;
            case "reclaim.bridge":
                foreach (float s in new[]{-1f,1f})
                {
                    pivot.AddChild(new Label3D { Text=s>0 ? "SALVAGE  YARD" : "HAVEN  PORT", FontSize=112,
                        DoubleSided=false, Position=new(s>0 ? .99f : .752f,8.78f,0), RotationDegrees=new(0,s*90,0), PixelSize=.0083f,
                        OutlineSize=0, Modulate=new Color("fff1d0"), VisibilityRangeEnd=100 });
                    Light(new(0,7.42f,3*s),"ffdfa4",2,8);
                }
                break;
            case "reclaim.cab":
                pivot.Position=new(.96f,5.46f,-.68f);
                break;
            case "reclaim.lockups":
                Sign("R E C L A I M     0 3",2.72f,-1.06f,.34f,"ffefc6");
                break;
            case "breakwater.arch":
                Sign("BREAKWATER",5.41f,1.235f,.86f,"fff1d8");
                Sign("HAVEN PORT   /   1.2 KM",5.41f,-1.235f,.52f,"fff1d8");
                foreach (int side in new[]{-1,1})
                    foreach (int face in new[]{-1,1})
                        Light(new(side*4.26f,4.1f,face*1.86f),"ff9e38",1.55f,2.7f);
                Light(new(0,4.3f,0),"ffdfa6",1.2f,5);
                break;
            case "breakwater.seagate":
                Sign("HARBOUR LANDING",4.68f,-1.13f,.5f,"fff1d8");
                Sign("BREAKWATER",4.68f,1.13f,.5f,"fff1d8");
                Light(new(0,3.7f,0),"ffdfa6",1.9f,5.5f);
                foreach (int side in new[]{-1,1}) Light(new(2.98f*side,5.6f,0),"ff9e38",1.3f,3);
                break;
            case "breakwater.departures":
                foreach (int face in new[]{-1,1})
                {
                    Sign("HAVEN PORT SHUTTLE",2.86f,.255f*face,.3f,"fff1d8");
                    Status(2.46f,.255f*face,.25f,"compact");
                }
                break;
            case "breakwater.towerboard":
                Sign("HAVEN PORT SHUTTLE",4.68f,3.83f,.28f,"fff1d8");
                Status(4.21f,3.83f,.31f,"compact");
                Light(new(0,5,4.6f),"ffdfa6",1.4f,4);
                break;
            case "breakwater.refuge":
                Sign("ALL ABOARD, NO ONE LEFT",3.1f,2.13f,.3f,"fff1d8");
                foreach (int side in new[]{-1,1}) Light(new(1.9f*side,2.5f,.3f),"ffe0ac",1.7f,4.6f);
                break;
            case "breakwater.rescue":
                Light(new(0,2.1f,.5f),"ffe7bc",1.4f,4);
                break;
            case "breakwater.beacon":
                Light(new(0,3,0),"ffb04a",1.5f,5);
                break;
            case "breakwater.glazing":
                assets.Attach("struct."+model,pivot,holder=>{
                    var glass=new StandardMaterial3D {
                        Transparency=BaseMaterial3D.TransparencyEnum.Alpha,
                        CullMode=BaseMaterial3D.CullModeEnum.Disabled,
                        AlbedoColor=new Color(.3f,.63f,.82f,.095f), Roughness=.15f };
                    foreach(var pane in AssetRegistry.Descendants<MeshInstance3D>(holder)) {
                        pane.MaterialOverride=glass;
                        pane.CastShadow=GeometryInstance3D.ShadowCastingSetting.Off;
                    }
                });
                return;
            case "breakwater.watch":
                pivot.AddChild(new Label3D { Text="LOOKOUT", Position=new(3.53f,3.22f,0),
                    RotationDegrees=new(0,90,0), FontSize=96, PixelSize=.0041f,
                    OutlineSize=0,Modulate=new Color("fff1d8"),VisibilityRangeEnd=65 });
                Light(new(3.31f,2.7f,0),"ffcb80",1.6f,4);
                break;
            case "breakwater.flight":
                for(int j=0;j<4;j++)
                {
                    float a=j*Mathf.Pi*.5f;
                    Light(new(2.29f*Mathf.Cos(a),j*1.28f+2.26f,-2.29f*Mathf.Sin(a)),"ffda98",1.55f,4);
                }
                break;
            case "breakwater.gallery":
                Light(new(0,2.62f,0),"ffe3b5",2.6f,6);
                break;
            case "canopy.falls":
                assets.Attach("struct."+model,pivot,holder=>{
                    foreach(var sheet in AssetRegistry.Descendants<MeshInstance3D>(holder)) {
                        sheet.CastShadow=GeometryInstance3D.ShadowCastingSetting.Off;
                        for(int i=0;i<sheet.Mesh.GetSurfaceCount();i++)
                            sheet.SetSurfaceOverrideMaterial(i,sheet.GetActiveMaterial(i).ResourceName=="Canopy froth" ? whiteWater : fallingWater);
                    }
                });
                CanopyFalls.Spray(pivot);
                return;
            case "canopy.crown":
                assets.Attach("struct."+model,pivot,holder=>{
                    foreach(var leaves in AssetRegistry.Descendants<MeshInstance3D>(holder))
                        leaves.MaterialOverride=leavesMaterial;
                });
                return;
            case "canopy.crest":
                Sign("C A N O P Y",4.02f,.59f,.375f,"fff0cb");
                Sign("HAVEN PORT",4.02f,-.59f,.322f,"fff0cb");
                break;
            case "canopy.portal":
                foreach(int s in new[]{-1,1}) Light(new(1.86f*s,1.69f,.68f),"ffb653",.85f,4.3f);
                Light(new(0,2.82f,.32f),"ffe0a1",1.42f,4.7f);
                break;
            case "canopy.house":
                Light(new(0,3.21f,0),"ffefb5",3.1f,6.7f);
                break;
            case "canopy.stall":
                Light(new(0,2.03f,.63f),"ffbc66",1.85f,4.35f);
                break;
            case "canopy.moonboard":
                foreach (int face in new[]{-1,1})
                {
                    Sign("HAVEN PORT SHUTTLE",4.77f,.55f*face,.34f,"fff0cb");
                    Status(4.2f,.57f*face,.39f,"assembly");
                }
                Light(new(0,3.4f,0),"ffe0a1",1.6f,5);
                break;
            case "canopy.seedhouse":
                Light(new(0,2.5f,0),"ffe0a1",2.2f,5);
                break;
            case "canopy.reed":
                Light(new(0,4.5f,-.8f),"ffba62",1.8f,6);
                break;
            case "canopy.pod":
                Light(new(0,1.2f,0),"d9ffb0",.8f,1.8f);
                break;
            case "canopy.lab":
                Light(new(0,2.66f,0),"ffedca",2.75f,6);
                pivot.AddChild(new Label3D { Text="SURVEY LAB", Position=new(-3.06f,3.02f,0), RotationDegrees=new(0,-90,0), FontSize=112, PixelSize=.0023f, OutlineSize=0,Modulate=new Color("fff2d4"),VisibilityRangeEnd=54 });
                Sign("SURVEY   /   03",.64f,2.953f,.275f,"1a4944");
                break;
            case "canopy.rail":
                Light(new(0,1.31f,0),"ffba62",1.32f,2.79f);
                break;
            case "kiln.elevator":
                Sign("K  /  01",6.29f,1.08f,.29f,"ffedca");
                Light(new(0,2.48f,1.77f),"ffc057",2.25f,4.8f);
                Light(new(0,9.23f,1.76f),"ffad46",2.4f,4.2f);
                break;
            case "kiln.bunker":
                Light(new(0,3.09f,1.39f),"ffb64e",2.08f,4.6f);
                break;
            case "kiln.shade":
                Light(new(0,2.81f,0),"ffc47d",2.1f,5.2f);
                break;
            case "kiln.gate":
                bool quarryGate=Frame.Site(anchor).DistanceTo(new Vector3(.72873525f,.5403023f,-.4207355f)*1500)>18;
                bool landingGate=Frame.Site(anchor).Dot(new(-.5f,0,-.8660254f))>10;
                foreach(int face in new[]{-1,1})
                {
                    // The landing yard's gate carries the departures board instead (kiln.gateboard).
                    if(!landingGate) pivot.AddChild(new Label3D { Text=quarryGate ? (face>0 ? "KILN YARD" : "QUARRY") : (face>0 ? "KILN" : "HAVEN PORT"), FontSize=112,
                        PixelSize=face>0 && !quarryGate ? .008f : .0044f, Position=new(-1.24f,5.47f,face*1.24f),
                        RotationDegrees=new(0,face>0 ? 0 : 180,0),OutlineSize=0,Modulate=new Color("ffedc3"),
                        VisibilityRangeEnd=110 });
                    Light(new(2.12f*face,4.26f,1.16f),"ffae4b",2.32f,5.1f);
                }
                break;
            case "kiln.gateboard":
                foreach (int face in new[]{-1,1})
                {
                    Sign(face>0 ? "LANDING YARD" : "HAVEN PORT SHUTTLE",6.14f,1.38f*face,face>0 ? .56f : .4f,"ffedc3");
                    pivot.GetChild<Label3D>(-1).Position+=new Vector3(-1.72f,0,0);
                    Status(5.1f,1.38f*face,.5f,"league");
                    pivot.GetChild<Label3D>(-1).Position+=new Vector3(-1.45f,0,0);
                }
                break;
            case "kiln.sawshed":
                foreach (int side in new[]{-1,1}) Light(new(1.7f*side,2.5f,.4f),"ffc47d",1.9f,4.6f);
                Light(new(-2.5f,.8f,-.1f),"ff6412",2.2f,2.6f);
                break;
            case "kiln.slagpot":
                Light(new(0,2.3f,0),"ff6412",3.4f,5.5f);
                break;
            case "kiln.crane":
                foreach (int side in new[]{-1,1}) Light(new(2.6f*side,4.9f,0),"ffc47d",2,6.5f);
                break;
            case "kiln.buttress":
                Light(new(0,4.9f,.6f),"ffc47d",2.2f,7);
                break;
            case "kiln.works":
                Sign("KILN   /   METALWORKS",4.23f,4.55f,.36f,"fff0c9");
                foreach(int side in new[]{-1,1}) {
                    Light(new(side*2.32f,3.42f,3.95f),"ffb661",2.65f,5.8f);
                    Light(new(side*3.12f,3.82f,-1.36f),"ffce89",2.13f,5.2f);
                }
                break;
            case "kiln.furnace":
                Light(new(0,1.48f,1.72f),"ff6412",5.35f,5.4f);
                Light(new(0,2.38f,1.31f),"ffb224",2.9f,3.8f);
                pivot.AddChild(new GpuParticles3D {
                    Position=new(0,1.08f,1.49f), Amount=68, Lifetime=1.28, VisibilityRangeEnd=60,
                    ProcessMaterial=new ParticleProcessMaterial {
                        EmissionShape=ParticleProcessMaterial.EmissionShapeEnum.Box,
                        EmissionBoxExtents=new(.98f,.04f,.23f),Direction=Vector3.Up,Spread=27,
                        InitialVelocityMin=1.4f,InitialVelocityMax=3.4f, Gravity=new(0,-3.7f,0),
                        ScaleMin=.45f, ScaleMax=1.1f },
                    LocalCoords=true,
                    DrawPass1=new Godot.BoxMesh { Size=new(.015f,.054f,.014f),
                        Material=new StandardMaterial3D { AlbedoColor=new Color("ffdf72"),
                            EmissionEnabled=true, Emission=new Color("ff7619"),EmissionEnergyMultiplier=3.8f } }
                });
                break;
            case "port.residence":
                foreach (int side in new[]{-1,1}) {
                    Sign(Frame.Site(anchor).X<0 ? "BUNKHOUSE" : "CREW MESS",2.91f,side*3.76f,.33f,"ffeed7");
                    Light(new(0,2.27f,side*4.13f),"ffc782",1.05f,3.6f);
                    Light(new(side*1.52f,2.38f,0),"ffe0ac",1.85f,5.25f);
                }
                break;
            case "breakwater.flood":
                Light(new(0,3.52f,0),"ffe7bc",2.65f,6.6f);
                break;
            case "breakwater.davit":
                // The GLB import flips the model's X axis relative to this anchor.
                Light(new(-3.71f,5.13f,0),"ffd88d",3.1f,6.7f);
                foreach (int face in new[]{-1,1})
                    pivot.AddChild(new Label3D { Text="SWL   04 T", Position=new(-1.96f,5.87f,face*.417f),
                        RotationDegrees=new(0,face<0 ? 180 : 0,0), FontSize=80, PixelSize=.19f/80,
                        OutlineSize=0,Modulate=new Color("fff1d8"),VisibilityRangeEnd=50 });
                break;
            case "breakwater.cradle":
                Sign("DOCK   01",.38f,3.22f,.26f,"ffbf49");
                break;
            case "breakwater.depot":
                Sign(Frame.Site(anchor).X switch { < -5 => "MARINE RESCUE", > 5 => "COLD STORAGE",
                    _ => "HARBOUR OPS" },4.03f,3.53f,.46f,"fff1d8");
                Light(new(0,2.85f,4.45f),"ffbb65",1.65f,5);
                string tint=Frame.Site(anchor).X switch { < -5 => "eafffa", > 5 => "9ddcff", _ => "ffe4b5" };
                Light(new(0,2.63f,1.49f),tint,1.8f,4.6f);
                foreach (int side in new[]{-1,1})
                    Light(new(side*2.9f,2.65f,-.69f),tint,2.22f,5);
                if(Frame.Site(anchor).X<5)
                    Sign(Frame.Site(anchor).X < -5 ? "TRIAGE    /    01" : "PORT CONTROL",2.66f,-2.997f,.37f,"192f50",true);
                break;
            case "bulkhead":
                var (title,route) = asset switch {
                    "haven.quarry" => ("EAST MINE", "E   ORE + HERD     /     SE   KILN"),
                    "haven.salvage" => ("SALVAGE YARD", "W   RECLAIM     /     SW   CANOPY"),
                    "haven.causeway" => ("NORTH CAUSEWAY", "N   BREAKWATER COMPACT"),
                    "haven.gate.field" => ("LANDING FIELD", "SHIP BERTHS     /     N   CAUSEWAY"),
                    "haven.gate.shuttle" => ("<     PAD 01   STATION", "^     PAD 02   BASES"),
                    "haven.gate.cargo" => ("CARGO YARD", "STAGING BAYS   01 - 06"),
                    _ => ("SOUTH COMMON", "S   OPEN BUILDING PLOTS")
                };
                Sign(title,3.58f,1.17f,.30f,"fff1d2");
                Sign(route,3.27f,1.17f,.15f,"ffc36c");
                if (asset=="haven.gate.shuttle")
                    // Finger board for the two pads: 02 is straight on, 01 to the left.
                    for (int i=-2;i<0;i++)
                    {
                        var label=pivot.GetChild<Label3D>(i);
                        (label.PixelSize,label.Position)=(.27f/112,new(0,i<-1 ? 3.63f : 3.29f,1.17f));
                    }
                Sign("HAVEN PORT",3.58f,-1.17f,.30f,"fff1d2");
                Sign(asset=="haven.causeway" ? "LANDING FIELD" : asset=="haven.gate.field" ? "LANDING PAD   01" : "MARKET    /    FOUNDRY",3.27f,-1.17f,.15f,"ffc36c");
                Light(new(0,2.52f,0),"ffe3ad",1.15f,3.5f);
                break;
            case "hab":
                string block = Frame.Site(anchor).X < 0 ? "HAB   01" : "HAB   02";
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
                Sign("LANDING PAD   01     /     SHUTTLE",4.39f,-.852f,.42f);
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
                Sign("VEX • JOBS   /   MIRA • TRADE",3.37f,-1.93f,.175f);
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
        string prefix=model.Contains('.') ? "struct." : "struct.haven.";
        assets.Attach(prefix+model,pivot,holder=>Finish(holder,model is "pad" or "breakwater.quay" or "field.deck" or "field.row" or "field.ways" or "field.way2" or "field.pad" or "field.pad2" or "field.bays" or "kiln.landing" or "kiln.markings" or "kiln.way" or "kiln.bays",model.StartsWith("breakwater.") && !Near(Frame.Site(anchor)),model.StartsWith("kiln."),model.StartsWith("canopy.")));
    }
}
