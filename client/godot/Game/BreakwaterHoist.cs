using Godot;

namespace SpaceAdventure.Game;

// The crew in server/internal/server/residents.go and the lift share the
// snapshot clock. Evaluate absolute poses so late joins and dropped frames
// don't restart a lift or accumulate errors between cycles.
internal sealed class BreakwaterHoist
{
    private Node3D boom, launch, strops;
    private readonly System.Collections.Generic.List<Label3D> displays=new();
    private int lastSecond=-1;

    // Synthetic radar echoes for the sweep. The adjacent instrument is
    // driven by the same shift clock and hoist pose as the vessel.
    private const string RadarCode = """
        shader_type spatial;
        render_mode unshaded;
        void fragment(){
            vec2 p=(UV-.5)*vec2(3.12,2.);
            float r=length(p);
            float sweep=TIME*1.5;
            vec2 dir=vec2(cos(sweep),sin(sweep));
            vec3 col=vec3(.002,.025,.04);
            vec3 green=vec3(.03,1.,.64);
            float grid=min(abs(p.x),abs(p.y));
            float ring=abs(fract(r*4.+.5)-.5);
            if(r<.96){
                col+=green*(.17*(1.-smoothstep(.01,.045,ring))+.12*(1.-smoothstep(.004,.017,grid)));
                float tail=mod(sweep-atan(p.y,p.x)+6.28319,6.28319);
                col+=green*(.39*exp(-tail*3.)+.66*exp(-tail*65.));
                for(int j=0;j<6;j++){
                    float a=float(j)*2.37+TIME*.014;
                    vec2 contact=vec2(cos(a),sin(a))*(.22+.119*float(j));
                    col+=vec3(.78,1.,.33)*(1.-smoothstep(.021,.052,distance(contact,p)));
                }
            }else{
                float ticks=step(.5,fract(p.y*12.));
                col+=green*.53*ticks*step(1.23,abs(p.x))*step(abs(p.x),1.34+.09*dir.x);
            }
            ALBEDO=col;
        }
        """;

    private void Instruments(Node3D anchor)
    {
        var glass=new QuadMesh { Size=new(1.18f,.76f) };
        anchor.AddChild(new MeshInstance3D { Mesh=glass, Position=new(-.647f,1.53f,-.175f),
            MaterialOverride=new ShaderMaterial { Shader=Look.Shader(RadarCode) } });
        anchor.AddChild(new MeshInstance3D { Mesh=glass, Position=new(.647f,1.53f,-.175f),
            MaterialOverride=new StandardMaterial3D { AlbedoColor=new Color("062130"),
                ShadingMode=BaseMaterial3D.ShadingModeEnum.Unshaded } });
        Label3D Text(string text,float y,float size,string color) {
            var label=new Label3D { Text=text, Position=new(.647f,y,-.161f), FontSize=70,
                PixelSize=size/70, Modulate=new Color(color), OutlineSize=0, VisibilityRangeEnd=16 };
            anchor.AddChild(label);
            return label;
        }
        anchor.AddChild(new OmniLight3D { Position=new(0,1.58f,.34f), LightColor=new Color("56e9ff"),
            LightEnergy=.75f, OmniRange=2.4f, DistanceFadeEnabled=true, DistanceFadeBegin=12 });
        if(HavenPort.Near(Frame.Site(anchor)))
        {
            // The port's watchtowers: the pad and the yard on the outer desks, the row between them.
            float x=Frame.Site(anchor).X;
            Text(x>0 ? "HAVEN TOWER   /   WEST" : "HAVEN TOWER   /   EAST",1.8f,.082f,"73efee");
            if(x>14)
            {
                Text("SHUTTLE PAD",1.6f,.1f,"fff1d2");
                Text("NO SERVICE",1.42f,.074f,"ffcc6c").AddToGroup("ferry_status"); // as on the departures boards
            }
            else Text(x<-14 ? "CARGO YARD\nBAYS  01 - 06" : "SHIP ROW\nBERTHS  01 - 04",1.51f,.1f,"ffcc6c");
            Text("FIELD WATCH",1.24f,.063f,"85bfc9");
            return;
        }
        string station = Frame.Site(anchor).X switch {
            < -2 => "DISPATCH   /   01", < 5 => "DISPATCH   /   02",
            > 34 => "BREAKWATER   /   02", _ => "BREAKWATER   /   01"
        };
        Text(station,1.8f,.082f,"73efee");
        displays.Add(Text("",1.51f,.116f,"ffcc6c"));
        Text("RESCUE    •    LIFT LINK",1.24f,.063f,"85bfc9");
    }
    private MeshInstance3D cable;
    private Transform3D home;
    private float mastScale;

    public void Bind(string model, Node3D anchor)
    {
        switch(model)
        {
            case "breakwater.console": Instruments(anchor); break;
            case "breakwater.davit":
                boom=anchor;
                home=anchor.Transform;
                mastScale=home.Basis.X.Length();
                cable=new MeshInstance3D {
                    Name="WinchLine",
                    Mesh=new CylinderMesh { Height=1, TopRadius=.042f, BottomRadius=.042f, RadialSegments=8 },
                    MaterialOverride=new StandardMaterial3D { AlbedoColor=new Color("232833"), Metallic=.7f }
                };
                anchor.GetParent().AddChild(cable);
                break;
            case "breakwater.launch": launch=anchor; break;
            case "breakwater.strops": strops=anchor; break;
        }
    }

    public void Pose(double serverSeconds)
    {
        if(boom==null || launch==null || strops==null) return;
        // One transfer per five minutes. Reverse the same motion on departure.
        float t=(float)(serverSeconds%600);
        if(lastSecond!=(int)t) {
            lastSecond=(int)t;
            string state=t switch {
                <3 or >=325 => "AFLOAT", <25 or >=303 => "IN TRANSIT",
                <40 => "UNHOOKING", <288 => "DRY DOCK", _ => "RIGGING"
            };
            int remaining=(int)Mathf.Ceil(t<3 ? 3-t : t<303 ? 303-t : 603-t);
            string status=$"{state}\n{remaining/60:00} : {remaining%60:00}";
            foreach(var screen in displays) screen.Text=status;
        }
        float transfer=Mathf.Min(t,328-t);
        float travel=Mathf.SmoothStep(9,19,transfer);
        float lift=Mathf.SmoothStep(3,9,transfer)-Mathf.SmoothStep(19,25,transfer);
        float release=Mathf.SmoothStep(26,32,transfer);
        float park=Mathf.SmoothStep(32,40,transfer);
        float wet=-.24f+.046f*Mathf.Sin(t*Mathf.Tau/4);
        // Keel above the 4.18 m lamps, block below the 9.06 m sheave.
        float height=Mathf.Lerp(Mathf.Lerp(wet,.36f,travel),5.12f,lift);
        Basis Slew(float angle) => home.Basis.Orthonormalized()*new Basis(Vector3.Up,angle);
        float bearing=(.5f-travel)*Mathf.Pi;
        var rotation=Slew(bearing+park*.86f);
        boom.Transform=new Transform3D(rotation.Scaled(Vector3.One*mastScale),home.Origin);
        // Registry import reverses model X. Dimensions follow breakwater.py.
        var axis=home.Origin-rotation.X*(4.57f*mastScale);
        var hull=Slew(bearing);
        var keel=home.Origin-hull.X*(4.57f*mastScale)+hull.Y*(height-.91f);
        launch.Transform=new Transform3D(hull,keel);
        // Unhook, draw the empty bridle up past the cabin, then park offshore.
        float rigHeight=height+release*4.64f;
        float spread=1-.86f*Mathf.SmoothStep(.46f,1,release);
        var slingBase=axis+rotation.Y*(rigHeight-.91f);
        strops.Transform=new Transform3D(new Basis(rotation.X*spread,rotation.Y,rotation.Z*spread),slingBase);
        var sheave=axis+rotation.Y*(5.74f*mastScale);
        var hook=slingBase+rotation.Y*3.29f;
        cable.Transform=new Transform3D(new Basis(rotation.X,sheave-hook,rotation.Z),(sheave+hook)*.5f);
    }
}
