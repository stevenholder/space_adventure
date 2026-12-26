using Godot;
using SpaceAdventure.Sim;
using SpaceAdventure.Net;
using SpaceAdventure.Game.UI;
using System;
using Action = System.Action;
using System.Collections.Generic;

namespace SpaceAdventure.Game;

// Both charts use the same port-centred surface arcs as Haven's roads.
// The relief is baked once per field. Pins and player bearings stay live.
internal partial class HavenAtlas : Control
{
    internal Action Exit;
    /// <summary>Back to the planet's own map, where it has one instead of our two sheets.</summary>
    internal Action Planet;
    /// <summary>Our vehicles and where each is, in words (Boot.Vehicles.cs).</summary>
    internal List<(string name, string where)> Garage = new();
    internal HavenStop? Pin { get; private set; }
    private readonly List<HavenStop> stops = new();
    private readonly List<(Rect2 area,Action press)> hits = new();
    private readonly ImageTexture[] sheets = new ImageTexture[2];
    private TerrainField field;
    private Vector3 here, heading, system; // here on the planet; system: from the middle of open space
    private string world = "haven", worldName = "Haven";
    private bool home => world == "haven";
    private float radius, scale;
    private Vector2 origin, cursor;
    private int level = 1; // 0 the port, 1 the region, 2 the system (SystemChart.cs)
    private bool region => level == 1;
    private IEnumerable<MapMarker> entities;
    private static readonly Color Ink = new("08151f"), Paper = new("f8f4e7"), Dust = new("b0c7cd"),
        Gold = new("ffc16b"), Cyan = new("60e7ee"), Rule = new("294351");
    private static readonly Rect2 Chart = new(38,113,864,624);
    private float Metres => region ? (home?5.65f:4.25f) : home ? .24f : .56f;
    // The port sheet reaches from South Common to the end of the landing field (z 72).
    private Vector2 Center => region ? new(0,home?-150:95) : new(0,home?14:-18);

    internal void Reset()
    {
        Pin = null;
        stops.Clear();
        hits.Clear();
        level = 1;
        ChosenBody = null;
        field = null;
    }

    internal void UpdateStops(IEnumerable<HavenStop> items, Vector3 player, float datum, Vector3? far = null, PlaceDef on = null)
    {
        here = player;
        system = far ?? player;
        radius = datum;
        if (on != null && on.Id != world)
        {
            (world, worldName) = (on.Id, on.Name);
            Pin = null;
            stops.Clear();
        }
        if (stops.Count != 0) return;
        stops.AddRange(items);
        string[] order = ["Haven Port","Old scrapyard","Abandoned camp","Breakwater Compact","Canopy Assembly","Kiln League","Survey dispatch","Reedmarket","High Leaf","Spore","Sluice Nine"];
        stops.Sort((a,b) => Array.IndexOf(order,a.Name).CompareTo(Array.IndexOf(order,b.Name)));
    }

    internal void Refresh(TerrainField ground, Vector3 facing, IEnumerable<MapMarker> markers)
    {
        if (field != ground)
        {
            field = ground;
            Array.Clear(sheets);
        }
        heading = facing;
        entities = markers;
        QueueRedraw();
    }

    internal void SelectStop(string name)
    {
        if (name == Port_) { level=0; return; }
        if (name == Region_) { level=1; return; }
        if (name == System_) { level=HasSystem?2:1; return; }
        var stop = stops.Find(s=>s.Name==name);
        if (stop.Name == null) throw new ArgumentException(name);
        TogglePin(stop);
    }

    internal void TogglePin(HavenStop stop)
    {
        level = stop.Regional ? 1 : 0;
        Pin = Pin?.Name == stop.Name ? null : stop;
        QueueRedraw();
    }

    public override void _GuiInput(InputEvent e)
    {
        if (e is not InputEventMouseButton { Pressed:true } mouse || scale<=0) return;
        if (mouse.ButtonIndex is MouseButton.WheelUp or MouseButton.WheelDown)
        {
            if (Planet!=null) { if (mouse.ButtonIndex==MouseButton.WheelUp) Planet(); AcceptEvent(); return; }
            level = Mathf.Clamp(level + (mouse.ButtonIndex == MouseButton.WheelDown ? 1 : -1), 0, HasSystem ? 2 : 1);
        }
        else if (mouse.ButtonIndex == MouseButton.Left)
        {
            Vector2 point = (mouse.Position-origin)/scale;
            foreach (var h in hits)
                if (h.area.HasPoint(point)) { h.press(); break; }
        }
        AcceptEvent();
    }

    private Vector2 Arc(Vector3 v)
    {
        var flat = new Vector2(v.X,v.Z);
        return flat.Normalized() * (radius*Mathf.Atan2(flat.Length(),v.Y));
    }
    // Seen from above with north (+Z) up, +X is on the left: a map is drawn as the ground is.
    private Vector2 Screen(Vector2 arc) => Chart.GetCenter() - (arc-Center)/Metres;
    internal static void SelfCheck(Action<string,bool> check)
    {
        foreach (int sheet in new[]{0,1})
        {
            using var map=new HavenAtlas { radius=1500, level=sheet };
            bool right=true, ahead=true, pinned=true;
            foreach (double turn in new[]{0,.7,2.1,3.5,5.2})
            {
                Vec3 pos=new Vec3(.004,1,.006).Normalized()*1500, facing=new Vec3(Math.Sin(turn),0,Math.Cos(turn)).RejectFrom(pos.Normalized()).Normalized();
                Vec3 beside=Vec3.Cross(facing,pos.Normalized());
                Vector2 me=map.At(Frame.ToGodot(pos)), nose=map.At(Frame.ToGodot(pos+facing*20))-me, hand=map.At(Frame.ToGodot(pos+beside*20))-me;
                right &= nose.Cross(hand)>0 && Math.Abs(nose.Normalized().Dot(hand.Normalized()))<.01 && Bearing.To(pos,facing,pos+beside*20)>0;
                // The compass and the sheet agree: north is up, east on the right.
                var card=Bearing.Cardinals(pos,facing);
                ahead &= Math.Abs(DashRules.Wrap(Math.Atan2(nose.X,-nose.Y)+card.north))<.01 && Math.Abs(DashRules.Wrap(Math.Atan2(nose.X,-nose.Y)+card.east-Math.PI/2))<.01;
                pinned &= map.Ground(map.At(Frame.ToGodot(pos))).DistanceTo(map.Arc(Frame.ToGodot(pos)))<.01f;
            }
            string name=sheet==0?"port":"region";
            check($"map: on the {name} sheet what is at one's right hand is to the right of the arrow",right);
            check($"map: the {name} sheet and the compass have the same north and east",ahead);
            check($"map: the {name} sheet's relief lies under its marks",pinned);
        }
    }

    // The ground under a point of the chart.
    private Vector2 Ground(Vector2 at) => Center + (Chart.GetCenter()-at)*Metres;
    private Vector2 At(Vector3 world) => Screen(Arc(world));
    private static Color Accent(string name) => name switch {
        "Canopy Assembly"=>new("a8dc84"), "Kiln League"=>new("ff9264"),
        "Breakwater Compact"=>new("73caff"), "Haven Port"=>Paper, _=>Gold
    };
    private void Type(float x,float y,string text,int size,Color ink,bool title=false)
    {
        Font f = title ? Styles.Display ?? GetThemeDefaultFont() : GetThemeDefaultFont();
        DrawString(f,new(x,y),text,HorizontalAlignment.Left,-1,size,ink);
    }
    private void Route(Color color, params Vector2[] points)
    {
        var p=Array.ConvertAll(points,Screen);
        DrawPolyline(p,new Color("071822bb"),region?6:11,true);
        DrawPolyline(p,color,region?2:5,true);
    }

    public override void _Draw()
    {
        if (field==null || radius<=0) return;
        DrawRect(new Rect2(Vector2.Zero,Size),new Color("030b14d9"));
        scale=Mathf.Min(Size.X/1330,Size.Y/813);
        origin=(Size-new Vector2(1300,790)*scale)/2;
        DrawSetTransform(origin,0,Vector2.One*scale);
        cursor=(GetLocalMousePosition()-origin)/scale;
        hits.Clear();
        DrawRect(new Rect2(0,0,1300,790),Ink);
        DrawRect(new Rect2(0,0,1300,790),Rule,false,2);
        DrawRect(new Rect2(38,29,5,58),Gold);
        Type(59,44,$"S U N W A R D    /    {(level==2?"S Y S T E M   C H A R T":"S U R F A C E   A T L A S")}",14,Gold);
        Type(57,87,level==2?"SUNWARD    /    THE SYSTEM":!home?worldName.ToUpperInvariant()+(region?"    /    REGION":"    /    THE CITY"):region?"HAVEN    /    SETTLEMENT REGION":"HAVEN PORT    /    LOCAL SERVICES",40,Paper,true);
        string[] sheet=Planet!=null?["SYSTEM","PLANET"]:HasSystem?["SYSTEM","REGION","PORT"]:["REGION","PORT"];
        for(int i=0;i<sheet.Length;i++)
        {
            int to=Planet!=null?2-i:sheet.Length-1-i;
            var box=new Rect2(904-sheet.Length*110+i*110,43,104,42);
            DrawRect(box,level==to ? Gold : box.HasPoint(cursor)?Rule:new Color("172d3a"));
            Type(box.Position.X+16,71,sheet[i],21,level==to?Ink:Paper,true);
            hits.Add((box,Planet!=null&&to!=2?Planet:()=>level=to));
        }
        Type(934,44,"NAVIGATION",16,Cyan,true);
        Type(932,84,"DESTINATIONS",36,Paper,true);
        var close=new Rect2(1194,34,80,47);
        DrawRect(close,close.HasPoint(cursor)?Rule:Ink);
        Type(1202,65,$"[{Binds.Name(Binds.Of("map"))}]  ×",19,Dust);
        hits.Add((close,Exit));
        if (level==2)
        {
            DrawSystem();
            MouseDefaultCursorShape=hits.Exists(h=>h.area.HasPoint(cursor))?CursorShape.PointingHand:CursorShape.Arrow;
            return;
        }
        DrawTextureRect(sheets[region?0:1] ??= Relief(),Chart,false);
        int interval=region?500:home?20:50;
        for(int i=-5;i<=5;i++)
        {
            var p=Screen(new Vector2(i,i)*interval);
            var line=new Color("d5f3fa18");
            if (p.X>Chart.Position.X && p.X<Chart.End.X) DrawLine(new(p.X,113),new(p.X,737),line);
            if (p.Y>113 && p.Y<737) DrawLine(new(38,p.Y),new(902,p.Y),line);
        }
        if (region)
        {
            foreach(var s in stops)
            {
                if(!home || !s.Regional || s.Name is not ("Old scrapyard" or "Abandoned camp" or "Kiln League" or "Breakwater Compact")) continue;
                Route(Accent(s.Name),Vector2.Zero,Arc(s.Pos));
            }
            if (home)
            {
                if(stops.Exists(s=>s.Name=="Sluice Nine"))
                foreach(var way in HavenRegion.Roads)
                    Route(way.Width<4?Paper:Gold,Array.ConvertAll(way.Path,p=>Arc(HavenRegion.V(p)*1500)));
                Type(700,233,"R I V E R    V A L L E Y",13,Dust);
                Type(330,699,"B A S A L T    R I D G E",13,Dust);
                Type(565,200,"I N L E T",14,new Color("a4d9eb"));
            }
        }
        else if (home) Port();
        else City();
        int index=0;
        // Rows close up when a sheet has more places than fit above the pin box.
        float pitch=Mathf.Min(90,545f/Math.Max(1,stops.FindAll(s=>s.Regional==region).Count)), high=pitch-Mathf.Min(8,pitch*.1f);
        foreach(var s in stops)
        {
            if(s.Regional!=region) continue;
            var p=At(s.Pos);
            var row=new Rect2(927,113+index*pitch,347,high);
            bool chosen=Pin==s;
            var accent=chosen?Cyan:Accent(s.Name);
            Vector2 shift=s.Name switch {
                "Old scrapyard"=>new(-157,-30), "Abandoned camp"=>new(18,-20),
                "Kiln League"=>new(-115,19), "Canopy Assembly"=>new(-52,20),
                "Vex  /  Missions"=>new(-172,-54), "Mira  /  Market"=>new(-112,24), "Foundry"=>new(8,-68),
                "South Common"=>new(-58,18), "Shuttle Pad"=>new(26,16), "Pad 02"=>new(26,-16), "Cargo Yard"=>new(-150,-15), "Salvage Yard"=>new(-151,12),
                "West mine"=>new(-16,25), "Western herd"=>new(-123,-52), _=>new(18,-17)
            };
            string label=s.Name.ToUpperInvariant();
            Font font=Styles.Display ?? GetThemeDefaultFont();
            float wide=font.GetStringSize(label,fontSize:20).X+22;
            if(home) shift.X=-shift.X-wide; // the shifts are for the other side
            var tag=new Rect2(p+shift,new Vector2(wide,31));
            var pinHit=new Rect2(p-new Vector2(14,14),new Vector2(28,28));
            bool hot=row.HasPoint(cursor)||tag.HasPoint(cursor)||pinHit.HasPoint(cursor);
            foreach(var hit in new[]{row,tag,pinHit}) hits.Add((hit,()=>SelectStop(s.Name)));
            DrawRect(row,chosen?new("164351"):hot?new("213d4c"):new Color("112532"));
            DrawRect(new Rect2(row.Position,new(4,high)),accent);
            float y=row.Position.Y;
            Type(945,y+high*.4f,s.Name,24,Paper,true);
            float d=s.Distance(here,radius);
            Type(1198,y+high*.38f,d>=1000?$"{d/1000:0.00} km":$"{d:0} m",15,accent);
            Type(945,y+high*.77f,s.Activity,15,Dust);
            DrawLine(p,tag.GetCenter(),accent,1,true);
            DrawRect(tag,Ink);
            Type(tag.Position.X+11,tag.Position.Y+22,label,20,accent,true);
            if(chosen||hot) DrawArc(p,19,0,Mathf.Tau,44,accent,2,true);
            DrawCircle(p,11,Ink);
            DrawCircle(p,8,accent);
            DrawCircle(p,3,Ink);
            index++;
        }
        VehiclesAndCraftSource();
        DrawGarage();
        Vector2 player=At(here);
        if (here.Length()>radius+300) Type(55,142,"ORBIT    /    SURFACE PROJECTION",18,Cyan,true);
        else if (Chart.Grow(-10).HasPoint(player))
        {
            var dir=(At(here+heading*2)-player).Normalized();
            Vector2 side=new(-dir.Y,dir.X);
            DrawCircle(player,12,Ink);
            DrawColoredPolygon([player+dir*14,player-dir*9+side*9,player-dir*5,player-dir*9-side*9],Cyan);
        }
        else Type(55,142,"YOU ARE OUTSIDE THIS CHART",18,Cyan,true);
        Type(849,148,"N",23,Paper,true);
        DrawColoredPolygon([new(855,155),new(846,180),new(855,174),new(864,180)],Paper);
        float bar=interval/Metres;
        DrawLine(new(60,709),new(60+bar,709),Paper,3);
        Type(60,698,$"{interval} m",16,Paper);
        Type(39,769,"▲  YOU",16,Cyan);
        Type(136,769,"NORTH UP     /     Scroll to switch scale     /     Click a place to pin it on your compass",16,Dust);
        var pinBox=new Rect2(927,664,347,73);
        DrawRect(pinBox,Pin==null?Rule:new Color("143e4b"));
        if (Pin is { } pin)
        {
            Type(946,695,"PINNED    /    "+pin.Name,22,Cyan,true);
            Type(946,721,"Click here to clear the compass pin",15,Paper);
            hits.Add((pinBox,()=>Pin=null));
        }
        else
        {
            Type(946,695,"NO ACTIVE PIN",21,Gold,true);
            Type(946,720,"Exploring does not accept a job.",15,Paper);
        }
        MouseDefaultCursorShape=hits.Exists(h=>h.area.HasPoint(cursor))?CursorShape.PointingHand:CursorShape.Arrow;
    }

    /// <summary>Ours on the chart: a rover is a box and a ship a chevron, as on the other map.</summary>
    private void VehiclesAndCraftSource()
    {
        var tags=new List<Rect2>();
        foreach(var m in entities)
        {
            if(m.Label=="" || m.Icon is not ("rover" or "ship" or "craft")) continue;
            var p=At(m.Pos);
            if(!Chart.Grow(-10).HasPoint(p)) continue;
            if(region && Arc(m.Pos).Length()<150) continue; // in the port: its own sheet shows them apart
            DrawCircle(p,12,Ink);
            DrawArc(p,12,0,Mathf.Tau,32,Cyan,2,true);
            if(m.Icon=="craft") DrawCircle(p,6,Gold);
            else if(m.Icon=="ship") DrawColoredPolygon([p+new Vector2(0,-8),p+new Vector2(6,6),p+new Vector2(0,3),p+new Vector2(-6,6)],Paper);
            else { DrawRect(new Rect2(p-new Vector2(6,2),new(12,7)),Paper); DrawRect(new Rect2(p-new Vector2(4,6),new(8,4)),Paper); }
            string name=m.Label.ToUpperInvariant();
            var tag=new Rect2(p+new Vector2(17,-12),new(GetThemeDefaultFont().GetStringSize(name,fontSize:14).X+14,24));
            if(tag.End.X>Chart.End.X-6) tag.Position=new(p.X-17-tag.Size.X,tag.Position.Y);
            for(int i=0;i<5 && tags.Exists(t=>t.Intersects(tag));i++) tag.Position+=new Vector2(0,26);
            tags.Add(tag);
            DrawRect(tag,Ink);
            Type(tag.Position.X+7,tag.Position.Y+17,name,14,m.Icon=="craft" ? Gold : Cyan);
        }
    }

    /// <summary>The list says where each is that no mark can show: towed, adrift, in another place.</summary>
    private void DrawGarage()
    {
        if(Garage.Count==0) return;
        const float width=290, row=21;
        float high=30+Garage.Count*row;
        // Where each sheet has nothing to cover.
        Vector2 at=level switch { 0=>new(50,Chart.End.Y-62-high), 1=>new(600,200), _=>new(570,300) };
        DrawRect(new Rect2(at,width,high),new Color("08151fdd"));
        DrawRect(new Rect2(at,3,high),Cyan);
        Type(at.X+13,at.Y+19,"YOUR VEHICLES",13,Cyan);
        for(int i=0;i<Garage.Count;i++)
        {
            Type(at.X+13,at.Y+39+i*row,Garage[i].name,14,Paper);
            Right(at.X+width-10,at.Y+39+i*row,Garage[i].where,14,Dust);
        }
    }

    /// <summary>What stands in a city of another world, from the props the server sent.</summary>
    internal Vector3[] Buildings = System.Array.Empty<Vector3>(), Streets = System.Array.Empty<Vector3>();
    private void City()
    {
        void Box(Vector3 at,float half,Color c)
        {
            var p=At(at);
            if(at.Length()>0 && Chart.Grow(-half).HasPoint(p)) DrawRect(new Rect2(p-Vector2.One*half,Vector2.One*half*2),c);
        }
        foreach(var s in Streets) Box(s,10.8f,new Color("5b6a70"));
        foreach(var b in Buildings) Box(b,9,new Color("d8d2bd"));
        foreach(var m in entities)
            if(((m.Icon is "rover" or "ship") && m.Label=="" || m.Type==EntityType.Player) && Chart.Grow(-10).HasPoint(At(m.Pos))) DrawCircle(At(m.Pos),5,Cyan);
    }

    private void Port()
    {
        var road=new Color("d4b27c");
        // The landing field: paving, berths for player ships, the shuttle's pad and the staging bays.
        var paving=new Color("5b6a70");
        void Area(float x,float z,float w,float d,Color c,float line=-1)
        {
            Vector2 a=Screen(new(x+w/2,z+d/2)), b=Screen(new(x-w/2,z-d/2));
            DrawRect(new Rect2(a,b-a),c,line<0,line);
        }
        Area(0,49.6f,16.8f,55.2f,paving);
        Area(-19.2f,40,21.6f,36,paving.Darkened(.12f));
        Area(19.2f,28,21.6f,12,paving);
        DrawCircle(Screen(new(17,44)),13/Metres,paving);
        Area(20.4f,66.4f,24,20.4f,paving);
        Route(road,new(-82,31),new(-34,0),new(22,0),new(69,31));
        Route(road,new(-34,0),new(89,0));
        Route(road,new(0,88),new(0,77));
        Route(road,new(0,22),new(0,-36));
        foreach(int side in new[]{-1,1})
        {
            if (side<0) Route(road,new(-34,0),new(-51.96f,-30),new(-90,-52));
            else Route(road,new(22,0),new(34.64f,-20),new(90,-52));
            DrawLine(Screen(new(-34,10.5f*side)),Screen(new(-20,10.5f*side)),Gold,2);
            void Wall(params Vector2[] line) => DrawPolyline(Array.ConvertAll(line,p=>Screen(p*new Vector2(side,1))),Paper,3);
            // relay.json: one wall round the port and the field, open at its gates, and one between the two.
            Wall(new(2,-14),new(18,-14),new(18,-2));
            Wall(new(18,2),new(18,22),new(34,22),new(34,78),new(2,78));
            Wall(new(2,22),new(6,22));
            Wall(new(10,22),new(18,22));
        }
        for(int z=25;z<=65;z+=10) Area(0,z,7.6f,8.2f,Paper,1.5f);
        foreach(float x in new[]{-13.5f,-23.7f})
            for(int z=36;z<=48;z+=6) Area(x,z,5.4f,4.8f,Gold,1.5f);
        Area(20,68,21,12.8f,Gold,2);
        DrawArc(Screen(new(17,44)),10.5f/Metres,0,Mathf.Tau,48,Gold,2,true);
        DrawCircle(Screen(new(0,13.4f)),21,Rule);
        DrawArc(Screen(new(0,13.4f)),21,0,Mathf.Tau,40,Gold,2,true);
        foreach(var m in entities)
        {
            var p=At(m.Pos);
            if(!Chart.Grow(-10).HasPoint(p)) continue;
            if(m.Icon=="hostile") DrawColoredPolygon([p+new Vector2(0,-6),p+new Vector2(5,4),p+new Vector2(-5,4)],new Color("ff684e"));
            if(m.Type==EntityType.Node) DrawCircle(p,4,Paper);
            if((m.Icon is "rover" or "ship") && m.Label=="" || m.Type==EntityType.Player) DrawCircle(p,5,Cyan);
        }
        Type(461,434,"01",19,Paper,true);
        Type(705,270,"TO OLD SCRAPYARD",18,Gold,true);
        Type(175,270,"TO CAMP",18,Gold,true);
        Type(364,698,"●   RESOURCE     ▲   WILDLIFE",14,Paper);
    }

    // Sun from the northwest. Grid spacing in colour bands is ten metres.
    private ImageTexture Relief()
    {
        const int w=864,h=624;
        float[] z=new float[w*h];
        byte[] rgba=new byte[w*h*4];
        for(int y=0;y<h;y++)
        for(int x=0;x<w;x++)
        {
            var q=Ground(Chart.Position+new Vector2(x,y));
            double angle=q.Length()/radius;
            var v=q.Normalized()*Mathf.Sin((float)angle);
            z[y*w+x]=(float)(field.SampleRadius(new Vec3(v.X,Math.Cos(angle),v.Y))-radius);
        }
        Color sea=new("125373"), shore=new("52a5ad"), plain=new("3b6358"), dry=new("80583f"),
              hills=new("888760"), stone=new("ad9273");
        for(int y=0;y<h;y++)
        for(int x=0;x<w;x++)
        {
            int i=y*w+x;
            float level=z[i], west=z[x==0?i:i-1], north=z[y==0?i:i-w];
            float light=Mathf.Clamp((west+north-2*level)/Metres,-.65f,.65f);
            float warmth=Mathf.SmoothStep(510,830,w-x+.32f*(y-350));
            var c=plain.Lerp(dry,warmth*.84f).Lerp(hills,Mathf.SmoothStep(6,65,level)).Lerp(stone,Mathf.SmoothStep(60,135,level));
            if (level < -1.2f && WorldLook.Wet(world)) c=sea.Lerp(shore,Mathf.SmoothStep(-3,-1.2f,level));
            else if (level>3 && (Mathf.Floor(level/10)!=Mathf.Floor(north/10)||Mathf.Floor(level/10)!=Mathf.Floor(west/10))) c=c.Darkened(.18f);
            float grain=((x*113+y*73+x*y*37)%127)/127f;
            c*=.91f+light*.72f+grain*.065f;
            rgba[i*4]=(byte)c.R8; rgba[i*4+1]=(byte)c.G8; rgba[i*4+2]=(byte)c.B8; rgba[i*4+3]=255;
        }
        return ImageTexture.CreateFromImage(Image.CreateFromData(w,h,false,Image.Format.Rgba8,rgba));
    }
}
