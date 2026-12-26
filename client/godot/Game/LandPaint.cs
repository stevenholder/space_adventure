// How the ground and the water of the Contested Frontier look (Land.cs). The colour
// comes from the map -- how wet, how red, how cold, how high, how steep -- and the
// photo textures (art/tools/ground_tex.mjs) give it its grain and relief.

using System.IO;
using System.Threading.Tasks;
using Godot;

namespace SpaceAdventure.Game;

internal sealed class LandPaint
{
    // The order is the shader's.
    private static readonly string[] Sheets = { "steppe", "moss", "litter", "sand", "red", "rock", "cliff", "gravel", "snow", "asphalt" };

    private const string GroundCode = """
        shader_type spatial;
        uniform sampler2DArray skin : repeat_enable, filter_linear_mipmap_anisotropic;
        uniform sampler2DArray relief : repeat_enable, filter_linear_mipmap_anisotropic;
        uniform vec3 mean[10];          // of each skin
        uniform sampler2D ways : repeat_disable, filter_linear;
        uniform float has_ways = 0.;
        uniform float reach = 7.;
        uniform vec3 middle;            // of this piece, on the planet
        uniform float datum = 5000.;
        varying vec3 spot;
        varying vec3 lie;               // the normal, on the planet
        varying float away;
        // GRAIN
        void vertex(){
            spot=VERTEX+middle;
            lie=NORMAL;
            away=length((MODELVIEW_MATRIX*vec4(VERTEX,1.)).xyz);
        }
        // One skin on the two planes that the ground faces most. rgb over its own mean, a its height.
        void lay(int k, float size, vec3 p, vec3 px, vec3 py, vec3 w, out vec4 c, out vec3 bend){
            vec3 q=p/size; px/=size; py/=size;
            c=vec4(0.); bend=vec3(0.);
            float l=float(k);
            if(w.x>0.){ vec3 d=textureGrad(relief,vec3(q.yz,l),px.yz,py.yz).rgb; c+=w.x*vec4(textureGrad(skin,vec3(q.yz,l),px.yz,py.yz).rgb,d.b); bend+=w.x*vec3(0.,d.rg*2.-1.); }
            if(w.y>0.){ vec3 d=textureGrad(relief,vec3(q.xz,l),px.xz,py.xz).rgb; c+=w.y*vec4(textureGrad(skin,vec3(q.xz,l),px.xz,py.xz).rgb,d.b); bend+=w.y*vec3(d.r*2.-1.,0.,d.g*2.-1.); }
            if(w.z>0.){ vec3 d=textureGrad(relief,vec3(q.xy,l),px.xy,py.xy).rgb; c+=w.z*vec4(textureGrad(skin,vec3(q.xy,l),px.xy,py.xy).rgb,d.b); bend+=w.z*vec3(d.rg*2.-1.,0.); }
            c.rgb/=max(mean[k],vec3(.02));
        }
        void fragment(){
            vec3 up=normalize(spot), n=normalize(lie);
            float y=length(spot)-datum, wet=COLOR.r, red=COLOR.g, cold=COLOR.b;
            float broad=field3(spot*.011), mid=field3(spot*.09), small=field3(spot*.8);
            float slope=1.-dot(up,n);

            // What lies here, by weight.
            float w[10];
            for(int i=0;i<10;i++) w[i]=0.;
            float lush=clamp(wet+.5*(broad-.5)+.25*(mid-.5),0.,1.);
            float rust=smoothstep(.36,.82,red+.3*(mid-.5));
            float forest=smoothstep(.62,.86,lush);
            w[0]=(1.-smoothstep(.5,.75,lush))*(1.-rust*.75);
            w[1]=smoothstep(.42,.7,lush)*(1.-.55*forest);
            w[2]=forest*smoothstep(.38,.62,mid);
            w[3]=smoothstep(.56,.72,1.-lush)*smoothstep(.5,.75,mid+.2*(broad-.5))*.6;
            w[4]=rust*(.55+.8*small);
            float steep=smoothstep(.055,.17,slope+.07*(mid-.5)+.04*(small-.5));
            float stone=max(steep,.8*smoothstep(170.,330.,y+90.*(broad-.5))*smoothstep(.4,.62,mid));
            for(int i=0;i<5;i++) w[i]*=1.-stone;
            w[5]=stone*(1.-rust);
            w[6]=stone*rust;
            float over=(COLOR.a-.5)*16.; // metres over the water beside it
            float shoal=1.-smoothstep(-.4,1.3,over+1.2*(small-.5));
            float scree=smoothstep(.028,.06,slope)*(1.-steep)*smoothstep(.55,.7,mid);
            for(int i=0;i<7;i++) w[i]*=1.-shoal;
            w[7]=max(scree*.8,shoal*smoothstep(.35,.6,mid));
            w[3]=max(w[3],shoal*.7);
            float ice=max(smoothstep(.62,.95,cold+.18*(mid-.5)),smoothstep(125.,205.,y+80.*(broad-.5)+40.*(mid-.5)+110.*cold));
            ice*=1.-smoothstep(.16,.34,slope+.30*(mid-.5)+.16*(small-.5)-.0013*max(y-170.,0.));
            for(int i=0;i<8;i++) w[i]*=1.-ice;
            w[8]=ice;

            vec3 dry=mix(vec3(.60,.47,.22),vec3(.45,.40,.20),smoothstep(.3,.7,broad));
            dry=mix(dry,vec3(.36,.37,.17),smoothstep(.52,.74,mid*.55+(1.-broad)*.45));  // greener in the hollows
            dry=mix(dry,vec3(.50,.34,.19),.6*smoothstep(.62,.8,small*.35+mid*.65));     // and russet where it is dead
            vec3 green=mix(vec3(.31,.35,.16),vec3(.17,.25,.12),lush);
            vec3 tint=mix(dry,green,smoothstep(.3,.72,lush));
            tint=mix(tint,mix(vec3(.52,.31,.21),vec3(.45,.25,.17),broad),rust*.85);
            float bare=max(stone,scree*.7);
            tint=mix(tint,mix(mix(vec3(.25,.255,.27),vec3(.37,.35,.32),smoothstep(.35,.65,broad+.3*(small-.5))),vec3(.45,.25,.17),rust)*(.7+.6*mid),bare);
            tint=mix(tint,vec3(.60,.65,.71),ice);
            tint=mix(tint,mix(vec3(.50,.45,.35),vec3(.47,.31,.22),rust),shoal*.85);
            tint*=.86+.28*mid;

            // Roads, tracks, paths and yards: how far this is outside the edge of each.
            float line=0., rut=0., worn=0.;
            if(has_ways>0.){
                vec4 e=(texture(ways,UV)*2.-1.)*reach;
                float soft=max(.22,fwidth(e.r));
                // Never so ragged that what is out of reach counts as inside.
                vec4 rag=e+vec4(.25,.9,.7,1.5)*(small-.5)*2.;
                rag.a+=5.*(mid-.5);
                float yard=1.-smoothstep(-4.,3.,rag.a);
                float track=1.-smoothstep(-soft-.35,soft+.35,rag.g);
                float foot=1.-smoothstep(-soft-.3,soft+.3,rag.b);
                float verge=1.-smoothstep(.6,2.2+soft,rag.r);
                float road=1.-smoothstep(-soft,soft,e.r+.12*(small-.5));
                worn=max(max(yard*.8,track),max(foot*.85,verge));
                for(int i=0;i<9;i++) w[i]*=1.-worn;
                w[7]=max(w[7],worn*(.5+.5*track+.3*verge)*smoothstep(.3,.6,mid+.25*track));
                w[3]=max(w[3],worn*.72*(1.-rust));
                w[4]=max(w[4],worn*.72*rust);
                vec3 earth=mix(mix(vec3(.43,.36,.27),vec3(.32,.28,.22),wet),vec3(.45,.27,.18),rust);
                tint=mix(tint,mix(earth,vec3(.7,.73,.76),ice*.6)*(.75+.5*mid),worn);
                rut=track*exp(-pow((e.g+1.45)/.34,2.));
                for(int i=0;i<9;i++) w[i]*=1.-road;
                w[9]=road;
                tint=mix(tint,vec3(.21,.21,.215)*(.72+.56*mid),road);
                float wear=smoothstep(.3,.5,small*.6+mid*.4);
                line=road*wear*smoothstep(.09,.04,abs(e.r+.72))*(1.-smoothstep(40.,140.,away));
            }

            // The two heaviest, and the higher of them where they meet.
            int a=0, b=1; float wa=-1., wb=-1.;
            for(int i=0;i<10;i++){
                if(w[i]>wa){ b=a; wb=wa; a=i; wa=w[i]; }
                else if(w[i]>wb){ b=i; wb=w[i]; }
            }
            vec3 side=pow(abs(n),vec3(6.)); side=max(side/(side.x+side.y+side.z)-.12,vec3(0.)); side/=side.x+side.y+side.z;
            vec3 px=dFdx(spot), py=dFdy(spot);
            float far=smoothstep(18.,70.,away);
            float big=(a==5||a==6) ? 7. : 3.2;
            vec4 ca, cb; vec3 na, nb;
            lay(a,big,spot,px,py,side,ca,na);
            if(far>0.){ vec4 c2; vec3 n2; lay(a,big*6.3,spot,px,py,side,c2,n2); ca=mix(ca,c2,far*.8); na=mix(na,n2,far*.8); }
            float t=0.;
            if(wb>.02){
                lay(b,(b==5||b==6) ? 7. : 3.2,spot,px,py,side,cb,nb);
                float ha=wa+.45*ca.a, hb=wb+.45*cb.a;
                t=smoothstep(-.16,.16,hb-ha);
                ca=mix(ca,cb,t); na=mix(na,nb,t);
            }
            vec3 c=tint*mix(vec3(dot(ca.rgb,vec3(.333))),ca.rgb,.55);
            c*=1.-.32*rut;
            c=mix(c,vec3(.80,.77,.66)*(.8+.3*small),line);
            // Wet ground by the water, and darker under it.
            float damp=1.-smoothstep(.0,.7,over+.4*(small-.5));
            ALBEDO=c*(1.-.42*damp);
            float strong=mix(1.,.35,smoothstep(30.,160.,away))*(1.-.4*rut);
            vec3 m=normalize(n+na*strong*.9);
            NORMAL=normalize((VIEW_MATRIX*vec4(m,0.)).xyz);
            ROUGHNESS=mix(.94,.8,w[9]);
            ROUGHNESS=mix(ROUGHNESS,.55,max(ice*.6,damp*.7));
            SPECULAR=.25;
            AO=.6+.4*smoothstep(.0,.5,ca.a);
            AO_LIGHT_AFFECT=.25;
        }
        """;

    private const string WaterCode = """
        shader_type spatial;
        render_mode cull_back, depth_draw_never, specular_disabled;
        // NOISE
        uniform sampler2D bed : hint_depth_texture, filter_nearest, repeat_disable;
        uniform vec3 planet; // where its middle is drawn
        uniform vec3 sun_way = vec3(0.,1.,0.);
        varying vec3 p;
        varying float away;
        vec2 flat_of(vec3 q, vec3 up){ vec3 a=abs(up); return a.x>a.y&&a.x>a.z ? q.yz : a.y>a.z ? q.xz : q.xy; }
        void vertex(){ p=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz-planet; away=length((MODELVIEW_MATRIX*vec4(VERTEX,1.)).xyz); }
        void fragment(){
            float d=textureLod(bed,SCREEN_UV,0.).r;
            vec3 ndc=vec3(SCREEN_UV,d)*2.-1.;
            if (CLIP_SPACE_FAR==0.) ndc.z=d;
            vec4 scene=INV_PROJECTION_MATRIX*vec4(ndc,1.);
            vec3 up=normalize(p);
            float slant=clamp(dot(NORMAL,VIEW),.12,1.);
            float through=max(0.,VERTEX.z-scene.z/scene.w);   // along the look
            float depth=mix(through*mix(slant,1.,.35),COLOR.r*16.,smoothstep(60.,260.,away));
            depth=max(depth,COLOR.g*16.); // a lake in a town, where the ground under it is not its bed (KitTown.cs)
            vec2 x=flat_of(p,up);
            float t=TIME*.4;
            vec2 swell=vec2(grain(x*.35+t*.5),grain(x*.31-t*.4));
            vec2 uv=x+swell*.6;
            float a=grain(uv*vec2(1.6,2.3)+t*1.3), b=grain(uv*vec2(2.6,1.7)-t*1.1), c=grain(uv*6.1+t*2.);
            float calm=1.-smoothstep(60.,420.,away);
            vec3 side=vec3(a-.5+(c-.5)*.4,b-.5-(c-.5)*.4,a-b);
            vec3 ripple=normalize(up+(side-up*dot(side,up))*mix(.03,.085,calm));
            NORMAL=mat3(VIEW_MATRIX)*ripple;
            float angle=clamp(dot(NORMAL,VIEW),0.,1.);
            float fresnel=.03+.97*pow(1.-angle,4.);
            vec3 sea=mix(vec3(.17,.47,.45),vec3(.025,.21,.30),smoothstep(.1,7.,depth));
            float foam=(1.-smoothstep(.02,.3,depth))*smoothstep(.7,1.2,a+b+.3*sin(t*4.+x.x*.6))*calm*.7;
            vec3 look=reflect(-VIEW,NORMAL);
            vec3 ray=mat3(INV_VIEW_MATRIX)*look;
            float toward=max(dot(ray,normalize(sun_way)),0.);
            float sun=pow(toward,340.)*(.35+1.3*smoothstep(.5,.75,c))+.10*pow(toward,24.);
            float h=clamp(dot(ray,up),0.,1.);
            vec3 sky=mix(vec3(.70,.74,.77),vec3(.26,.42,.62),pow(h,.45));
            ALBEDO=mix(sea,vec3(.84,.9,.88),foam);
            EMISSION=sky*fresnel*.8*(1.-foam)+vec3(1.,.93,.78)*min(sun,1.)*.7*calm;
            float shore=smoothstep(.0,.3,depth);
            ALPHA=clamp(shore*(mix(.42,.97,smoothstep(.2,3.4,depth))+fresnel*.4)+foam*.5,0.,1.);
            ROUGHNESS=.12;
            SPECULAR=.4;
        }
        """;

    private readonly Shader _ground = Look.Shader(GroundCode.Replace("// GRAIN", SolarSystem.Grain));
    private readonly Texture2DArray _skin, _relief;
    private readonly Vector3[] _mean = new Vector3[Sheets.Length];
    private readonly ShaderMaterial _water = HavenCoast.Paint(WaterCode);

    internal LandPaint(AssetRegistry assets)
    {
        _skin = Stack(assets, "", _mean);
        _relief = Stack(assets, ".d", null);
        Lake = _water;
    }

    private static Texture2DArray Stack(AssetRegistry assets, string tail, Vector3[] mean)
    {
        string[] files = System.Array.ConvertAll(Sheets, n => assets.FileOf($"tex.ground.{n}{tail}"));
        var read = new Image[Sheets.Length];
        Parallel.For(0, read.Length, i =>
        {
            Image image = files[i] != null && File.Exists(files[i]) ? Image.LoadFromFile(files[i]) : null;
            if (image == null || image.IsEmpty() || image.GetWidth() != 1024)
            {
                GD.PushWarning($"land: no texture {Sheets[i]}{tail}");
                image = Image.CreateEmpty(1024, 1024, false, Image.Format.Rgba8);
                image.Fill(new Color(.5f, .5f, .5f));
            }
            image.Convert(Image.Format.Rgba8); // Direct3D has no format of three bytes
            image.GenerateMipmaps();
            if (mean != null) mean[i] = Mean(image);
            // Only an engine with its editor can. OpenGL over Direct3D (WSL) takes minutes for the plain ones.
            if (!Look.Forward) image.Compress(Image.CompressMode.S3Tc);
            read[i] = image;
        });
        var stack = new Texture2DArray();
        stack.CreateFromImages(new Godot.Collections.Array<Image>(read));
        foreach (Image image in read) image.Dispose();
        return stack;
    }

    private static Vector3 Mean(Image image)
    {
        byte[] all = image.GetData(); // the smallest copy, one pixel, comes last
        return new Vector3(all[^4], all[^3], all[^2]) / 255f;
    }

    internal ShaderMaterial Ground(Vector3 middle, Texture2D ways, float reach)
    {
        var m = new ShaderMaterial { Shader = _ground };
        m.SetShaderParameter("skin", _skin);
        m.SetShaderParameter("relief", _relief);
        m.SetShaderParameter("mean", _mean);
        m.SetShaderParameter("middle", middle);
        if (ways == null) return m;
        m.SetShaderParameter("ways", ways);
        m.SetShaderParameter("has_ways", 1f);
        m.SetShaderParameter("reach", reach);
        return m;
    }

    internal ShaderMaterial Water => _water;

    /// <summary>The water of the land made last, for what lies in a town beside it (KitTown.cs).</summary>
    internal static ShaderMaterial Lake { get; private set; }

    /// <summary>Per frame: where the light comes from, and where the planet's middle is drawn.</summary>
    internal void Sunlight(Vector3 way, Vector3 planet)
    {
        _water.SetShaderParameter("sun_way", way);
        _water.SetShaderParameter("planet", planet);
    }
}
