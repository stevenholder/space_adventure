using Godot;
using SpaceAdventure.Sim;
using System.Collections.Generic;

namespace SpaceAdventure.Game;

// Haven's local north is +Z. Arc coordinates match GenerateHaven on the server.
// Render dressing only. The existing radius mesh remains the walkable surface.
internal static class HavenCoast
{
    private const string Noise = """
        float hash21(vec2 p) {
            vec3 h=fract(p.xyx*vec3(.1031,.1030,.0973));
            h+=dot(h,h.yzx+33.33);
            return fract((h.x+h.y)*h.z);
        }
        float grain(vec2 p) {
            vec2 a=floor(p), f=fract(p);
            f=f*f*(3.-2.*f);
            return mix(mix(hash21(a),hash21(a+vec2(1,0)),f.x),
                       mix(hash21(a+vec2(0,1)),hash21(a+vec2(1)),f.x),f.y);
        }
        float field(vec2 p) {
            return .54*grain(p)+.27*grain(p*2.13)+.13*grain(p*4.37)+.06*grain(p*9.15);
        }
        """;

    private static ShaderMaterial Paint(string source) =>
        new() { Shader = new Shader { Code = source.Replace("// NOISE", Noise) } };

    private const string Atmosphere = """
        shader_type sky;
        // NOISE
        // 1 on the ground, 0 out in space, where only the stars are left (Travel.cs).
        uniform float air = 1.;
        uniform sampler2D stars : source_color, filter_linear, repeat_enable, hint_default_black;
        void sky() {
            vec3 up=normalize(POSITION+vec3(0,.001,0));
            vec3 ray=EYEDIR;
            float h=max(0.,dot(ray,up)+.075);
            vec3 c=mix(vec3(.71,.85,.94),vec3(.045,.255,.59),pow(h,.39));
            float sun=max(dot(ray,normalize(vec3(.64,.61,.51))),0.);
            vec3 pt=ray/(h+.14);
            vec2 uv=vec2(pt.x+.27*pt.y,pt.z+.55*pt.y);
            float n=field(uv*2.2)+.12*field(uv*13.);
            float clouds=smoothstep(.535,.685,n)*smoothstep(.0,.21,h);
            c=mix(c,mix(vec3(.57,.69,.82),vec3(1.,.98,.93),smoothstep(.56,.81,n+.07*grain(uv*8.+.09))),clouds);
            c+=vec3(1.,.87,.61)*(.25*pow(sun,15.)+.54*pow(sun,160.)+smoothstep(.99955,.9997,sun));
            // A low bank of marine haze softens the short horizon of the sphere.
            float bank=field(ray.xz*7.+ray.y*vec2(1.7,6.1));
            float horizon=dot(ray,up);
            c=mix(vec3(.46,.64,.76),c,smoothstep(-.19,.04,horizon+.09*(bank-.5)));
            c+=vec3(.062,.058,.051)*smoothstep(.39,.72,bank)*(1.-smoothstep(.0,.13,abs(horizon+.035)));
            COLOR=air<1. ? mix(1.44*texture(stars,SKY_COORDS).rgb,c,air) : c;
        }
        """;

    private const string Land = """
        shader_type spatial;
        // NOISE
        varying vec3 p;
        uniform sampler2D contacts : hint_default_black, filter_linear_mipmap, repeat_disable;
        varying float slope;
        // Mirror LaneDistance in port-centred arc metres. Side roads fork
        // outside the walls and meet the great-circle trails at radius 40.
        float lane_distance(vec2 q){
            q.x=abs(q.x);
            float axis=min(length(vec2(q.x,min(q.y+24.,0.))),length(vec2(max(q.x-28.,0.),q.y)));
            vec2 start=vec2(22.,0.);
            vec2 dir=vec2(.8660254,-.5);
            vec2 leg=40.*dir-start;
            vec2 v=q-start;
            float fork=length(v-leg*clamp(dot(v,leg)/dot(leg,leg),0.,1.));
            return min(axis,min(fork,length(q-dir*max(40.,dot(q,dir)))));
        }
        void vertex(){
            p=VERTEX;
            slope=1.-dot(normalize(p),NORMAL);
        }
        void fragment(){
            vec3 u=normalize(p);
            vec2 q=u.xz*150.*acos(clamp(u.y,-1.,1.))/max(length(u.xz),.0001);
            float r=length(q);
            float y=length(p)-150.;
            vec2 surface=p.xz+vec2(.46,.87)*p.y;
            float mottling=field(surface*.39);
            float fleck=.64*grain(surface*16.)+.36*grain(surface*77.);
            float n=field(surface*.071);
            vec3 meadow=mix(vec3(.17,.29,.08),vec3(.64,.57,.22),smoothstep(.24,.79,n*.74+mottling*.26));
            vec3 stone=mix(vec3(.34,.35,.37),vec3(.74,.69,.56),mottling);
            float crack=field(vec2(q.x+q.y*.78,y*.32)*1.8);
            float strata=fract(y*.93+n+.31*crack);
            stone*=.62+.24*smoothstep(.0,.16,strata)+.24*crack;
            stone*=.68+.32*smoothstep(.12,.31,crack);
            vec3 c=mix(meadow,stone,smoothstep(.095,.31,slope+.12*(mottling-.5)));
            float dist=min(lane_distance(q)-1.4, r-10.);
            float path=1.-smoothstep(-.48,.52,dist+(mottling-.5)*1.6);
            vec3 dust=mix(vec3(.52,.37,.23),vec3(.78,.65,.47),mottling);
            c=mix(c,dust,max(path*(1.-smoothstep(88.,101.,r)),1.-smoothstep(-1.2,-.53,y)));
            float wet=1.-smoothstep(-1.18,-.87,y+.13*fleck);
            ALBEDO=c*(.61+.4*mottling+.31*fleck)*(1.-wet*.38);
            float shade=texture(contacts,p.xz/256.+.5).r*smoothstep(.12,.4,u.y);
            ALBEDO*=1.-shade;
            NORMAL=normalize(NORMAL+vec3(dFdx(fleck),dFdy(fleck),0.)*.17);
            ROUGHNESS=.91;
        }
        """;

    private const string Tide = """
        shader_type spatial;
        render_mode cull_back, depth_draw_never;
        // NOISE
        uniform sampler2D bed : hint_depth_texture, filter_nearest, repeat_disable;
        varying vec3 p;
        void vertex(){ p=VERTEX; }
        void fragment(){
            float d=textureLod(bed,SCREEN_UV,0.).r;
            vec3 ndc=vec3(SCREEN_UV,d)*2.-1.;
            if (CLIP_SPACE_FAR==0.) ndc.z=d;
            vec4 scene=INV_PROJECTION_MATRIX*vec4(ndc,1.);
            float depth=max(0.,VERTEX.z-scene.z/scene.w);
            vec2 x=p.xz;
            float t=TIME*.46;
            vec2 current=vec2(x.x+.23*x.y,x.y-.27*x.x);
            vec2 swell=vec2(grain(current*.85+t*.32),grain(current*1.5-t*.24));
            vec2 uv=current+swell*.22;
            float a=grain(uv*vec2(2.,8.)+t);
            float b=grain(uv*vec2(6.,3.)-t);
            vec3 up=normalize(p);
            vec3 ripple=normalize(up+vec3(a-.5,0.,b-.5)*.19+vec3(swell.x-.5,0.,swell.y-.5)*.12);
            NORMAL=mat3(VIEW_MATRIX)*ripple;
            float angle=clamp(dot(NORMAL,VIEW),0.,1.);
            float fresnel=pow(1.-angle,3.);
            vec3 sea=mix(vec3(.085,.56,.5),vec3(.013,.24,.36),smoothstep(.05,2.,depth));
            float caustic=pow(1.-abs(a-b),12.);
            sea+=vec3(.09,.13,.105)*caustic*(1.-smoothstep(.25,2.,depth));
            float foam=(1.-smoothstep(.0,.16,depth))*smoothstep(.5,1.3,a+b+.26*sin(t*3.+x.x));
            vec3 reflection=reflect(-VIEW,NORMAL);
            float sun=pow(max(dot(reflection,mat3(VIEW_MATRIX)*normalize(vec3(.64,.61,.51))),0.),220.);
            ALBEDO=mix(sea,vec3(.82,.95,.91),foam);
            // Reproject the sky through the wave normal. Keep the shore transparent.
            vec3 ray=mat3(INV_VIEW_MATRIX)*reflection;
            float h=max(0.,dot(ray,up)+.075);
            vec3 pt=ray/(h+.14);
            vec2 skyUV=vec2(pt.x+.27*pt.y,pt.z+.55*pt.y);
            float footprint=length(fwidth(skyUV));
            float cloud=mix(smoothstep(.39,.78,field(skyUV*2.2)),.32,smoothstep(.12,1.1,footprint));
            vec3 sky=mix(vec3(.12,.36,.61),vec3(.57,.76,.92),cloud);
            EMISSION=sky*(.085+.53*fresnel)+vec3(1.,.94,.74)*sun;
            float fade=smoothstep(.0,.19,depth+.025*(a+b-1.));
            ALPHA=min(1.,fade*(mix(.26,.95,smoothstep(.0,1.25,depth))+foam*.43));
            ROUGHNESS=.16;
        }
        """;

    private const string Foliage = """
        shader_type spatial;
        render_mode cull_disabled;
        // NOISE
        varying vec3 pos;
        varying float height;
        void vertex(){
            height=VERTEX.y;
            pos=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
            float wind=sin(dot(pos.xz,vec2(.72,.21))+TIME*1.45);
            VERTEX.x+=.036*wind;
        }
        void fragment(){
            vec2 q=pos.xz+vec2(.42,.77)*pos.y;
            float clusters=grain(q*3.8);
            float leaf=grain(q*17.);
            float detail=clusters*.45+leaf*.33+.22*grain(pos.xy*vec2(12.,20.)+pos.z*.7);
            float rim=abs(dot(NORMAL,VIEW));
            if(detail<.48-.32*rim) discard;
            float scatter=grain((pos.zy+pos.x*.29)*vec2(19.,32.));
            vec3 olive=mix(COLOR.rgb,vec3(.73,.69,.17),smoothstep(.39,.89,detail)*.68);
            olive*=.66+.5*scatter+.22*clusters;
            ALBEDO=olive*(.54+.58*detail+.22*height);
            EMISSION=olive*.032;
            ROUGHNESS=.92;
        }
        """;

    private const string Timber = """
        shader_type spatial;
        // NOISE
        void fragment(){
            vec2 p=UV*vec2(47.,5.);
            float furrow=grain(p+field(p*.32)*2.);
            float v=grain(p*vec2(3.,2.));
            float split=smoothstep(.16,.36,furrow);
            ALBEDO=COLOR.rgb*(.43+.42*furrow+.18*v+.24*split);
            NORMAL=normalize(NORMAL+vec3(dFdx(furrow),dFdy(furrow),0.)*.41);
            ROUGHNESS=.95;
        }
        """;

    private const string Basalt = """
        shader_type spatial;
        // NOISE
        varying vec3 pos;
        void vertex(){ pos=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz; }
        void fragment(){
            vec2 q=pos.xz+vec2(.48,.85)*pos.y;
            float v=field(q*4.);
            float seam=fract(length(pos)*4.+.38*v);
            vec3 rock=COLOR.rgb*(.68+.44*v+.2*grain(q*55.));
            rock*=.76+.24*smoothstep(.0,.12,seam);
            float moss=smoothstep(.54,.77,v)*max(0.,dot(NORMAL,mat3(VIEW_MATRIX)*normalize(pos)));
            ALBEDO=mix(rock,vec3(.4,.44,.19),moss*.71);
            float wet=1.-smoothstep(148.79,149.1,length(pos)+.06*v);
            ALBEDO*=1.-.35*wet;
            float relief=grain(q*24.)+.27*seam;
            NORMAL=normalize(NORMAL+vec3(dFdx(relief),dFdy(relief),0.)*.35);
            ROUGHNESS=mix(.88,.27,wet);
        }
        """;

    private const string Stems = """
        shader_type spatial;
        render_mode cull_disabled;
        varying float tip;
        varying float blossom;
        varying vec3 up;
        void vertex(){
            up=normalize(MODEL_MATRIX[3].xyz);
            tip=UV.y;
            blossom=UV.x;
            vec3 p=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
            float wind=sin(TIME*1.8+p.x*.72+p.z*.43)+.36*sin(TIME*3.45-p.z*2.);
            VERTEX+=transpose(mat3(MODEL_MATRIX))*vec3(.135,.0,.055)*wind*tip*tip;
        }
        void fragment(){
            vec3 blade=mix(vec3(.105,.15,.03),COLOR.rgb,tip*.85+.15);
            blade=mix(blade,vec3(.91,.76,.38),smoothstep(.72,1.,tip)*.43);
            vec3 petals=mix(vec3(.38,.15,.026),COLOR.rgb*.88,smoothstep(.05,.76,blossom));
            ALBEDO=mix(blade*.78,petals,step(.01,blossom));
            EMISSION=ALBEDO*(.014+.03*tip);
            NORMAL=normalize(mat3(VIEW_MATRIX)*up+.27*NORMAL);
            ROUGHNESS=.94;
        }
        """;

    private static float LaneDistance(float x, float z)
    {
        var p = new Vector2(Mathf.Abs(x),z);
        var start = new Vector2(22,0);
        var dir = new Vector2(.8660254f,-.5f);
        var bend = Geometry2D.GetClosestPointToSegment(p,start,dir*40);
        var trail = dir*Mathf.Max(40,p.Dot(dir));
        var north = new Vector2(0,Mathf.Max(-24,z));
        var east = new Vector2(Mathf.Min(28,p.X),0);
        return Mathf.Min(Mathf.Min(p.DistanceTo(north),p.DistanceTo(east)),
                         Mathf.Min(p.DistanceTo(bend),p.DistanceTo(trail)));
    }

    public static IEnumerable<int> Install(MeshInstance3D planet, TerrainField ground,
        Godot.Environment env, DirectionalLight3D sun, uint seed)
    {
        env.BackgroundMode = Godot.Environment.BGMode.Sky;
        env.BackgroundEnergyMultiplier = .94f;
        ShaderMaterial sky = Paint(Atmosphere);
        if (env.Sky?.SkyMaterial is PanoramaSkyMaterial night) sky.SetShaderParameter("stars", night.Panorama);
        env.Sky = new Godot.Sky { SkyMaterial = sky, RadianceSize = Godot.Sky.RadianceSizeEnum.Size64 };
        env.AmbientLightSource = Godot.Environment.AmbientSource.Color;
        env.AmbientLightColor = new Color("b8d5ef");
        env.AmbientLightEnergy = .32f;
        env.ReflectedLightSource = Godot.Environment.ReflectionSource.Disabled;
        env.FogEnabled = true;
        env.FogLightColor = new Color("93bed7");
        env.FogDensity = .00195f;
        env.FogSkyAffect = .025f;
        sun.LightColor = new Color("ffebc8");
        sun.LightEnergy = .9f;
        sun.DirectionalShadowMaxDistance = 105f;
        sun.ShadowNormalBias = .7f;
        sun.ShadowBias = .045f;
        sun.LookAtFromPosition(Vector3.Zero,new Vector3(-.64f,-.61f,-.51f),Vector3.Up);
        planet.MaterialOverride = Paint(Land);
        planet.AddChild(new MeshInstance3D { Name="TidalFlats",
            Mesh=new SphereMesh { Radius=148.8f, Height=297.6f, RadialSegments=256, Rings=128 },
            MaterialOverride=Paint(Tide), CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        yield return 42;
        foreach (int step in Scatter(planet, ground, seed)) yield return step;
    }

    // Bake local contact darkening once. The populated cap lies on +Y.
    // Match the land shader's planar UVs without a screen-space render pass.
    private static ImageTexture ContactMap(List<Transform3D> trunks, List<Transform3D> rocks, List<Transform3D> tufts)
    {
        const int side=1024, perMetre=4;
        var shade=new byte[side*side];
        void Stamp(Vector3 pos,float size,float opacity)
        {
            float x=pos.X*perMetre+side/2f-.5f, y=pos.Z*perMetre+side/2f-.5f;
            float radius=Mathf.Max(size*perMetre,1.1f);
            for (int j=Mathf.Max(0,(int)(y-radius));j<=Mathf.Min(side-1,y+radius);j++)
                for (int i=Mathf.Max(0,(int)(x-radius));i<=Mathf.Min(side-1,x+radius);i++)
                {
                    float weight=1-((x-i)*(x-i)+(y-j)*(y-j))/(radius*radius);
                    if (weight<=0) continue;
                    int index=j*side+i;
                    shade[index]=(byte)Mathf.Max(shade[index],opacity*255*weight*weight);
                }
        }
        foreach (var trunk in trunks)
        {
            Stamp(trunk.Origin,4.8f,.22f);
            Stamp(trunk.Origin,1.2f,.61f);
        }
        foreach (var rock in rocks) Stamp(rock.Origin,rock.Basis.X.Length()*1.65f,.56f);
        foreach (var tuft in tufts) Stamp(tuft.Origin,tuft.Basis.X.Length()*.61f,.28f);
        using var map=Image.CreateFromData(side,side,false,Image.Format.R8,shade);
        map.GenerateMipmaps();
        return ImageTexture.CreateFromImage(map);
    }

    // A handful of instanced meshes, rooted on the same sphere as movement.
    private static IEnumerable<int> Scatter(MeshInstance3D root, TerrainField field, uint seed)
    {
        var rng = new RandomNumberGenerator { Seed=seed };
        float Rand(float a,float b) => rng.RandfRange(a,b);
        var trunks = new List<Transform3D>();
        var bark = new List<Transform3D>();
        var rocks = new List<Transform3D>();
        var leaves = new List<Transform3D>();
        var grass = new List<Transform3D>();
        var flowers = new List<Transform3D>();
        void Branch(Transform3D frame, Vector3 a, Vector3 b, float width)
        {
            Vector3 axis = b-a;
            var basis = new Basis(new Quaternion(Vector3.Up,axis.Normalized()));
            bark.Add(frame * new Transform3D(basis.ScaledLocal(new(width,axis.Length(),width)),(a+b)/2));
        }
        void Tree(Transform3D frame)
        {
            trunks.Add(frame);
            Vector3 fork = new(Rand(-.69f,.69f),Rand(2.8f,3.7f),Rand(-.46f,.46f));
            Branch(frame,new(0,-.65f,0),fork,.39f);
            for (int j=0;j<7;j++)
            {
                float a = j*2.4f;
                Vector3 tip = new Vector3(Mathf.Cos(a),0,Mathf.Sin(a))*(j==0?0:Rand(2.5f,4.1f));
                tip.Y = j==0 ? 6.6f : Rand(5.35f,6.3f);
                var elbow = fork.Lerp(tip,.6f)-Vector3.Up*.55f;
                Branch(frame,fork,elbow,.18f);
                Branch(frame,elbow,tip,.11f);
                for (int k=0;k<6;k++)
                {
                    var p = tip + new Vector3(Rand(-1.3f,1.3f),Rand(.0f,.45f),Rand(-1.3f,1.3f));
                    if (k%2==0) Branch(frame,elbow,p,.057f);
                    var crown=new Basis(Vector3.Up,Rand(0,Mathf.Tau));
                    leaves.Add(frame * new Transform3D(crown.ScaledLocal(new(Rand(.91f,1.86f),Rand(.44f,.84f),Rand(.95f,1.76f))),p));
                }
            }
        }
        // Dense patches near paths, with bare ground around service counters and gates.
        for (int i=0;i<45000;i++)
        {
            if (i%5500==0) yield return 42;
            float r = Rand(11,132), az = Rand(0,Mathf.Tau);
            float x = r*Mathf.Sin(az), z = r*Mathf.Cos(az);
            if (Mathf.Abs(x)<19 && z is > -15 and < 23) continue;
            float lane = LaneDistance(x,z);
            if (lane<2.3f || (lane<17 && Mathf.Abs(r-96)<18)) continue;
            Vector3 up = new(Mathf.Sin(az)*Mathf.Sin(r/150),Mathf.Cos(r/150),Mathf.Cos(az)*Mathf.Sin(r/150));
            var dir = Frame.ToSim(up).Normalized();
            float h = (float)field.SampleRadius(dir);
            double flatness=Vec3.Dot(dir,field.SurfaceNormal(dir));
            var basis = new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,az+i);
            var point = up*h;
            if (r>18 && h>148.5 && (i%23==0 || (flatness<.88 && i%4==0) || (h<149.6 && i%5==0)))
            {
                float size=flatness<.88 ? Rand(.45f,2.15f) : h<149.6 ? Rand(.16f,.84f) : Rand(.06f,.34f);
                var scaleRock=new Vector3(size,size*Rand(.41f,.89f),size*Rand(.61f,1.25f));
                rocks.Add(new Transform3D(basis.ScaledLocal(scaleRock),point-up*(size*.16f)));
            }
            if (h<149 || h>165 || flatness<.85) continue;
            if (i<285 && lane>6 && r>27 && r<112 && h<159)
                Tree(new Transform3D(basis.ScaledLocal(Vector3.One*Rand(.58f,1.2f)),point));
            if (Mathf.Sin(.7f*x)+Mathf.Cos(.53f*z)+Rand(-1,1)<-.68f) continue;
            float scale = Rand(.69f,1.54f)*(r<26?.62f:1);
            grass.Add(new Transform3D(basis.ScaledLocal(Vector3.One*scale),point));
            if (i%7==0 && Mathf.Sin(x*.4f)+Mathf.Cos(z*.65f)>.15f) flowers.Add(new Transform3D(basis.ScaledLocal(Vector3.One*scale),point));
        }
        ((ShaderMaterial)root.MaterialOverride).SetShaderParameter("contacts",ContactMap(trunks,rocks,grass));
        yield return 42;
        Batch(root,"AcaciaBranches",new CylinderMesh { Height=1,BottomRadius=1,TopRadius=.57f,RadialSegments=8 },bark,"574133","986947",Timber);
        yield return 42;
        Batch(root,"UmbrellaCrowns",Cluster(rng,true),leaves,"446420","9ba72a",Foliage);
        Batch(root,"ShoreRock",Cluster(rng,false),rocks,"535457","b4a896",Basalt);
        yield return 42;
        Batch(root,"Meadow",Tuft(rng,false),grass,"608132","dab855",Stems,true);
        yield return 42;
        Batch(root,"Wildflowers",Tuft(rng,true),flowers,"ff532d","ffed9e",Stems,true);
        GD.Print($"Haven coast ready: {trunks.Count} trees, {grass.Count} meadow clumps, {rocks.Count} rocks");
    }

    // Keep dense ground cover in small cells so the renderer can cull the other
    // side of the globe. Crown and rock batches share one material per species.
    private static void Batch(Node3D parent,string name,Mesh mesh,List<Transform3D> transforms,
        string tint,string light,string shader,bool low=false)
    {
        var material=Paint(shader);
        var cells=new Dictionary<Vector3I,List<Transform3D>>();
        foreach (var t in transforms)
        {
            var cell=(Vector3I)(t.Origin/(low?18f:52f)).Floor();
            if (!cells.TryGetValue(cell,out var list)) cells[cell]=list=new();
            list.Add(t);
        }
        Color dark=new(tint), bright=new(light);
        foreach(var list in cells.Values)
        {
            var multi=new MultiMesh { TransformFormat=MultiMesh.TransformFormatEnum.Transform3D,
                UseColors=true, Mesh=mesh, InstanceCount=list.Count };
            for(int i=0;i<list.Count;i++)
            {
                multi.SetInstanceTransform(i,list[i]);
                multi.SetInstanceColor(i,dark.Lerp(bright,(i*97%113)/112f));
            }
            parent.AddChild(new MultiMeshInstance3D { Name=name,Multimesh=multi,MaterialOverride=material,
                VisibilityRangeEnd=low?51:135, ExtraCullMargin=.35f,
                CastShadow=low?GeometryInstance3D.ShadowCastingSetting.Off:GeometryInstance3D.ShadowCastingSetting.On });
        }
    }

    // Uneven concentric rings give broken stone shoulders or scalloped crown edges.
    private static ArrayMesh Cluster(RandomNumberGenerator rng,bool tree)
    {
        int sides=tree?12:8;
        var surface=new SurfaceTool();
        surface.Begin(Mesh.PrimitiveType.Triangles);
        var rows=new Vector3[5,sides];
        float[] radii=tree?[.01f,.68f,1,.81f,.01f]:[.7f,.98f,1,.69f,.01f];
        float[] heights=tree?[-.65f,-.39f,.03f,.66f,1]:[-.68f,-.3f,.4f,.87f,1];
        for(int i=0;i<sides;i++)
        {
            float theta=Mathf.Tau*i/sides;
            var radial=new Vector3(Mathf.Cos(theta),0,Mathf.Sin(theta))*rng.RandfRange(.76f,1.18f);
            for(int j=0;j<5;j++)
                rows[j,i]=radial*radii[j]*rng.RandfRange(.88f,1.14f)+Vector3.Up*
                    (heights[j]+rng.RandfRange(-.16f,.16f));
        }
        void Tri(Vector3 a,Vector3 b,Vector3 c)
        {
            var normal=(c-a).Cross(b-a).Normalized();
            void V(Vector3 p)
            {
                surface.SetNormal(tree?normal.Lerp(p.Normalized(),.67f).Normalized():normal);
                surface.AddVertex(p);
            }
            V(a); V(b); V(c);
        }
        for(int i=0;i<sides;i++)
            for(int j=0;j<4;j++)
            {
                int k=(i+1)%sides;
                Tri(rows[j,i],rows[j,k],rows[j+1,i]);
                Tri(rows[j,k],rows[j+1,k],rows[j+1,i]);
            }
        // Small angled leaf sprays break up the outline of the canopy lobes.
        if (tree)
        {
            for(int i=0;i<sides;i++)
            {
                var radial=new Vector3(Mathf.Cos(Mathf.Tau*i/sides),0,Mathf.Sin(Mathf.Tau*i/sides));
                var tangent=radial.Cross(Vector3.Up);
                for(int j=0;j<4;j++)
                {
                    var start=rows[2,i].Lerp(rows[2,(i+1)%sides],.21f*j);
                    var end=start+radial*rng.RandfRange(.10f,.24f)+Vector3.Up*rng.RandfRange(-.27f,.24f);
                    var edge=tangent*.063f+Vector3.Up*.044f;
                    var middle=(start+end)*.5f;
                    Tri(start,middle-edge,end);
                    Tri(start,end,middle+edge);
                }
            }
        }
        return surface.Commit();
    }

    private static Mesh Tuft(RandomNumberGenerator rng,bool flower)
    {
        var st=new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        void V(Vector3 p,float tip,float petal=0)
        {
            st.SetUV(new Vector2(petal,tip));
            st.SetNormal(Vector3.Up);
            st.AddVertex(p);
        }
        for(int j=0;j<(flower?5:26);j++)
        {
            float a=j*2.4f;
            var outward=new Vector3(Mathf.Cos(a),0,Mathf.Sin(a));
            var p=outward*rng.RandfRange(.025f,.47f)-Vector3.Up*.09f;
            var edge=outward.Cross(Vector3.Up)*(flower?.009f:rng.RandfRange(.014f,.032f));
            float height=rng.RandfRange(.34f,.76f);
            var lean=outward*rng.RandfRange(.07f,.28f)+Vector3.Right*.17f;
            var mid=p+Vector3.Up*height*.55f+lean*.22f;
            var tip=p+Vector3.Up*height+lean;
            V(p-edge,0); V(p+edge,0); V(mid+edge*.64f,.55f);
            V(p-edge,0); V(mid+edge*.64f,.55f); V(mid-edge*.64f,.55f);
            V(mid-edge*.64f,.55f); V(mid+edge*.64f,.55f); V(tip,1);
            if (!flower) continue;
            for(int k=0;k<6;k++)
            {
                float angle=k*Mathf.Pi/3;
                var petal=new Vector3(Mathf.Cos(angle),0,Mathf.Sin(angle))*.073f;
                var rim=petal.Cross(Vector3.Up)*.36f;
                var lift=Vector3.Up*(.022f+.016f*Mathf.Sin(a+angle));
                var left=tip+petal*.62f+lift-rim;
                var right=left+rim*2;
                V(tip,1,.04f); V(left,1,.84f); V(right,1,.84f);
                V(left,1,.84f); V(tip+petal+lift*1.22f,1,1); V(right,1,.84f);
            }
        }
        return st.Commit();
    }
}
