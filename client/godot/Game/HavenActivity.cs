using Godot;
using SpaceAdventure.Net;
using static Godot.Mathf;

namespace SpaceAdventure.Game;

// The server chooses the activity and faces the resident toward the stop.
// Everything below is visual, in the skeleton's rest space (-Z forward).
internal sealed class HavenActivity
{
    private readonly string role;
    private readonly Node3D prop=new(), extra=new();
    private readonly MeshInstance3D[] sparks=new MeshInstance3D[7];
    private readonly Label3D speech;
    private float age,weight;
    private byte current,previous;
    private Vector3 left,right;
    private float l,r;
    public float Lean {get;private set;}
    public float Nod {get;private set;}
    public float Turn {get;private set;}
    private const byte Active=EntityFlags.ResidentActive, Carry=EntityFlags.ResidentCarrying, Exchange=EntityFlags.ResidentExchange;

    private static MeshInstance3D Part(Node3D parent,Mesh mesh,Vector3 pos,string tint,bool glow=false)
    {
        var mat=new StandardMaterial3D { AlbedoColor=new Color(tint),Roughness=.64f };
        if(glow) {mat.EmissionEnabled=true;mat.Emission=mat.AlbedoColor;mat.EmissionEnergyMultiplier=2.3f;}
        var piece=new MeshInstance3D { Mesh=mesh,MaterialOverride=mat,Position=pos,VisibilityRangeEnd=34 };
        parent.AddChild(piece);
        return piece;
    }
    private static MeshInstance3D Box(Node3D p,Vector3 pos,Vector3 size,string tint,bool glow=false) =>
        Part(p,new Godot.BoxMesh {Size=size},pos,tint,glow);
    private static void Fruit(Node3D p,Vector3 pos,string tint)
    {
        Part(p,new SphereMesh {Radius=.054f,Height=.103f,RadialSegments=10,Rings=6},pos,tint);
        Box(p,pos+Vector3.Up*.053f,new(.014f,.024f,.012f),"486039");
    }

    public HavenActivity(Skeleton3D rig,string id)
    {
        role=id switch {
            "npc.haven.breaker" => "npc.haven.quarryman",
            "npc.haven.sorter" => "npc.haven.orehand",
            "npc.haven.stevedore" => "npc.haven.porter",
            "npc.haven.bosun" or "npc.haven.yardmaster" or "npc.haven.ranger" => "npc.haven.marshal",
            _ => id
        };
        rig.AddChild(prop);
        rig.AddChild(extra);
        prop.Visible=extra.Visible=false;
        OneBody.KeepApart(prop);
        OneBody.KeepApart(extra);
        switch(role)
        {
            case "npc.haven.orehand":
                Box(prop,Vector3.Zero,new(.47f,.28f,.34f),"424451");
                Box(prop,new(0,.103f,0),new(.502f,.053f,.364f),"f3ab43");
                for(int j=0;j<6;j++)
                    Part(prop,new SphereMesh { Radius=.089f,Height=.17f,RadialSegments=6,Rings=3 },
                        new((j%3-1)*.14f,.13f,(j/3-.5f)*.135f),j%3==0 ? "925631" : "39333a");
                break;
            case "npc.haven.sampler":
            case "npc.haven.loader":
            case "npc.haven.handler":
            case "npc.haven.porter":
                Box(prop,Vector3.Zero,new(.47f,.318f,.34f),"b5824f");
                foreach(int s in new[]{-1,1})
                {
                    Box(prop,new(s*.147f,0,0),new(.036f,.335f,.353f),"304052");
                    Box(prop,new(0,s*.141f,0),new(.485f,.034f,.35f),"e7c28a");
                    Box(prop,new(s*.239f,.016f,0),new(.026f,.052f,.141f),"34291f");
                }
                Box(prop,new(0,.016f,-.172f),new(.184f,.124f,.009f),"f5e1b7");
                for(int i=0;i<5;i++) Box(prop,new(-.056f+.024f*i,.018f,-.18f),new(.009f,.068f,.005f),"343234");
                break;
            case "npc.haven.botanist":
            case "npc.haven.grower":
            case "npc.haven.trader":
                Fruit(extra,Vector3.Zero,"d73520");
                Box(prop,new(0,-.185f,0),new(.235f,.211f,.19f),"b57d42");
                Box(prop,new(0,-.105f,0),new(.245f,.04f,.2f),"efd29b");
                for(int i=-1;i<=1;i++) Fruit(prop,new(.071f*i,-.078f,.023f*i),i==0?"b8c347":"e16b22");
                foreach(int s in new[]{-1,1})
                    Box(prop,new(s*.067f,-.048f,0),new(.014f,.153f,.014f),"634027");
                Box(prop,new(0,.025f,0),new(.144f,.015f,.015f),"634027");
                break;
            case "npc.haven.quarryman":
            case "npc.haven.smelter":
            case "npc.haven.millwright":
            case "npc.haven.caster":
            case "npc.haven.tech":
                Box(prop,new(0,.106f,0),new(.038f,.358f,.035f),"9e6026");
                Box(prop,new(0,.263f,0),new(.096f,.11f,.2f),"434c56");
                Box(prop,new(0,.263f,-.096f),new(.101f,.116f,.035f),"98acb5");
                if(role=="npc.haven.quarryman")
                    Box(extra,Vector3.Zero,new(.24f,.18f,.24f),"664738");
                else
                    Box(extra,Vector3.Zero,new(.36f,.075f,.138f),"fb6126",true);
                for(int i=0;i<sparks.Length;i++)
                    sparks[i]=Box(extra,Vector3.Zero,new(.009f,.039f,.009f),"ffbc39",true);
                break;
            case "npc.haven.belttech":
            case "npc.haven.surveyor":
            case "npc.haven.analyst":
            case "npc.haven.fitter":
            case "npc.haven.rigger":
                Box(prop,new(0,0,-.125f),new(.043f,.042f,.36f),"586976");
                Box(prop,new(0,0,-.293f),new(.123f,.04f,.063f),"cb962b");
                foreach(int s in new[]{-1,1})
                    Box(prop,new(s*.048f,0,-.35f),new(.028f,.04f,.071f),"c9c9bc");
                break;
            case "npc.haven.marshal":
                // A lit wand in each hand.
                foreach(var wand in new[]{prop,extra})
                {
                    Box(wand,Vector3.Zero,new(.038f,.13f,.038f),"25252b");
                    Box(wand,new(0,.2f,0),new(.046f,.28f,.046f),"ff8a1e",true);
                }
                break;
            default:
                speech=new Label3D { FontSize=36,PixelSize=.0035f,Position=new(0,2.06f,0),
                    Billboard=BaseMaterial3D.BillboardModeEnum.Enabled,OutlineSize=9,
                    Modulate=new Color("fff0ce"),VisibilityRangeEnd=10,Visible=false };
                rig.AddChild(speech);
                break;
        }
    }

    public void Update(byte state,float dt,float bob)
    {
        if(state!=current)
        {
            previous=current;
            current=state;
            age=0;
        }
        age+=dt;
        bool continuing=previous!=0 && current!=0;
        float start=continuing || state==Carry ? 0 : .25f;
        weight=MoveToward(weight,state!=0 && age>start ? 1:0,dt*4);
        if(speech!=null) speech.Visible=false;
        if(state==0 && weight>0)
        {
            if(previous==Active && role=="npc.haven.tech") extra.Visible=false;
            prop.Visible=false;
            return;
        }
        prop.Visible=extra.Visible=false;
        Lean=Nod=Turn=l=r=0;
        if(state==0 || weight==0) return;
        float cycle=age*Tau;
        float ease=SmoothStep(.52f,1.64f,age);
        switch(role)
        {
            case "npc.haven.orehand":
            case "npc.haven.sampler":
            case "npc.haven.loader":
            case "npc.haven.handler":
            case "npc.haven.porter":
                float reach=state==Carry ? 0 : state==Active ? 1-ease : ease;
                Lean=-.29f*reach-.046f;
                Nod=-.32f*reach;
                prop.Position=new(0,1.066f+bob+reach*(state==Exchange?.271f:.218f),-.34f-.31f*reach);
                prop.Visible=state==Carry || (state==Exchange ? age<1.93f : age>.44f);
                left=prop.Position+new Vector3(-.248f,.019f,.067f);
                right=prop.Position+new Vector3(.248f,.019f,.067f);
                l=r=state==Exchange ? 1-SmoothStep(1.76f,2.25f,age):1;
                break;
            case "npc.haven.botanist":
            case "npc.haven.grower":
            case "npc.haven.trader":
                bool shop=state==Active;
                float examine=SmoothStep(.87f,1.72f,age);
                float pack=SmoothStep(3.6f,4.56f,age);
                float bagUp=shop ? 1-SmoothStep(4.82f,5.84f,age) : 0;
                Lean=shop ? -.24f*(1-examine)-.08f*bagUp : 0;
                Nod=-.27f*bagUp;
                right=new Vector3(.13f,1.35f,-.587f).Lerp(new(.139f,1.49f,-.31f),examine);
                right=right.Lerp(new(-.14f,1.22f,-.332f),pack);
                left=new Vector3(-.329f,.836f+bob,-.064f).Lerp(new(-.202f,1.149f,-.328f),bagUp);
                extra.Visible=shop && age>.81f && age<4.47f;
                extra.Position=right+new Vector3(-.031f,.03f,-.065f);
                prop.Visible=true;
                prop.Position=left+new Vector3(0,-.082f,-.021f);
                l=1; r=shop ? 1-SmoothStep(4.56f,5.22f,age):0;
                break;
            case "npc.haven.quarryman":
            case "npc.haven.smelter":
            case "npc.haven.millwright":
            case "npc.haven.caster":
            case "npc.haven.tech":
                float beat=age%1.25f;
                float strike=SmoothStep(.61f,.84f,beat)*(1-SmoothStep(.93f,1.24f,beat));
                Lean=-.26f-.16f*strike;
                Nod=-.51f;
                right=new(.123f,1.44f-.286f*strike,-.35f-.105f*strike);
                left=new(-.186f,1.09f,-.49f);
                prop.Position=right+new Vector3(0,-.045f,-.043f);
                prop.Rotation=new(-.39f-1.17f*strike,0,0);
                extra.Position=new(0,.972f,-.761f);
                prop.Visible=true;
                extra.Visible=true;
                if(prop.GlobalPosition.Z>900) {
                    // The hull supplies the work surface at the marine berth.
                    extra.GetChild<MeshInstance3D>(0).Visible=false;
                    extra.Position=new(0,1.04f,-.87f);
                }
                for(int i=0;i<sparks.Length;i++)
                {
                    var spark=sparks[i];
                    float t=beat-.814f;
                    spark.Visible=t>=0 && t<.26f;
                    if(!spark.Visible) continue;
                    spark.Position=new(.098f+t*Cos(i*2.4f),.04f+t*(1.24f+.14f*i)-5*t*t,t*Sin(i*2.4f));
                    spark.Rotation=new(t*14,0,i);
                }
                l=r=1;
                break;
            case "npc.haven.marshal":
                // Both forearms swing up together: come ahead.
                float beckon=.5f+.5f*Sin(cycle*.62f);
                Nod=.05f;
                left=new Vector3(-.43f,1.24f,-.42f).Lerp(new(-.38f,1.68f,-.2f),beckon);
                right=new Vector3(.43f,1.24f,-.42f).Lerp(new(.38f,1.68f,-.2f),beckon);
                prop.Position=right; extra.Position=left;
                prop.Rotation=extra.Rotation=new(-1.15f*(1-beckon),0,0);
                prop.Visible=extra.Visible=true;
                l=r=1;
                break;
            case "npc.haven.steward":
            case "npc.haven.custodian":
            case "npc.haven.medic":
                Lean=-.25f-.09f*Sin(cycle*.46f);
                Nod=-.47f;
                left=new(-.21f,1.11f,-.49f);
                right=new(.13f+.12f*Sin(cycle*.34f),1.14f+.075f*Sin(cycle*.72f),-.62f);
                l=r=1;
                break;
            case "npc.haven.guard":
            case "npc.haven.sentry":
            case "npc.haven.planner":
            case "npc.haven.controller":
                float scan=Sin(cycle*.119f);
                Lean=-.14f;
                Nod=-.19f+.13f*scan;
                Turn=.33f*scan;
                left=new(-.24f,1.1f+.024f*Sin(cycle*2.2f),-.59f);
                right=new(.24f+.14f*scan,1.12f+.05f*Sin(cycle*.89f),-.57f);
                l=r=1;
                break;
            case "npc.haven.belttech":
            case "npc.haven.surveyor":
            case "npc.haven.analyst":
            case "npc.haven.fitter":
            case "npc.haven.rigger":
                // Breakwater's rigger works twin sticks instead of a wrench.
                if(prop.GlobalPosition.Z>900) {
                    Lean=-.14f; Nod=-.26f;
                    left=new(-.38f,1.38f,-.54f);
                    right=new(.38f,1.39f,-.55f+.045f*Sin(cycle*.45f));
                    l=r=1;
                    break;
                }
                Lean=-.36f; Nod=-.43f;
                left=new(-.18f,1.21f,-.545f);
                right=new(.144f,1.146f+.06f*Sin(cycle),-.5f);
                prop.Position=right;
                prop.Rotation=new(.08f-.17f*Sin(cycle),0,Sin(cycle)*.81f);
                prop.Visible=true;
                l=r=1;
                break;
            default:
                bool courier=role=="npc.haven.courier";
                bool speaking=courier ? age<2.9f : age>=2.9f;
                Nod=speaking ? .024f*Sin(cycle) : .088f*Sin(cycle*1.24f);
                Turn=.087f*Sin(cycle*.42f);
                right=new(.278f+.113f*Sin(cycle*.54f),1.268f+.11f*Sin(cycle),-.34f);
                r=speaking ? .94f : .18f;
                speech.Visible=speaking && age>.59f && age<5.76f;
                speech.Text=courier ? "Parts for the foundry?" : "On the cart by the gate.";
                break;
        }
    }

    public float Hand(int side,out Vector3 position)
    {
        position=side<0 ? left : right;
        return weight*(side<0 ? l:r);
    }
    public float Weight=>weight;
}
