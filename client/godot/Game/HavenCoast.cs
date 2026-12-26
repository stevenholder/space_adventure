using Godot;
using SpaceAdventure.Sim;
using System.Collections.Generic;

namespace SpaceAdventure.Game;

// Haven's local north is +Z. Arc coordinates match GenerateHaven on the server.
// Render dressing only. The existing radius mesh remains the walkable surface.
internal static class HavenCoast
{
    private const string Noise = """
        vec2 cloud_plane(vec3 pt, vec3 up) {
            vec3 east=normalize(cross(up,abs(up.z)<.99 ? vec3(0.,0.,1.) : vec3(0.,1.,0.)));
            return vec2(dot(pt,east),dot(pt,cross(east,up)));
        }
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
        // The sky's clouds. SolarSystem.cs hides the planets behind the same ones.
        vec2 cloud_uv(vec3 ray, vec3 up) { return cloud_plane(ray/(max(0.,dot(ray,up)+.075)+.14),up); }
        float cloud_noise(vec2 uv) { return field(uv*2.2)+.12*field(uv*13.); }
        float cloud_cover(float thick, float high) { return smoothstep(.535,.685,thick)*smoothstep(.0,.21,high); }
        """;

    /// <summary>Lights that stand for the sun's: they go with it (Daylight).</summary>
    internal const string ByDay = "by_day";

    internal static ShaderMaterial Paint(string source) =>
        new() { Shader = Look.Shader(source.Replace("// NOISE", Noise)) };

    internal const string Atmosphere = """
        shader_type sky;
        // NOISE
        // 1 on the ground, 0 out in space, where only the stars are left (Travel.cs).
        uniform float air = 1.;
        uniform sampler2D stars : source_color, filter_linear, repeat_enable, hint_default_black;
        uniform mat3 star_axes = mat3(1.); // from the picture to the stars
        uniform vec3 sun_way = vec3(.6269,.5975,.4996);
        uniform vec3 moon_way = vec3(0.,-1.,0.);
        uniform vec3 zenith : source_color = vec3(.045,.255,.59);
        uniform vec3 haze : source_color = vec3(.71,.85,.94);
        uniform vec3 bank_day : source_color = vec3(.46,.64,.76);
        vec3 night_sky(vec3 ray) {
            vec3 s=star_axes*ray;
            return texture(stars,vec2(atan(s.x,-s.z)/6.2831853+.5,acos(clamp(s.y,-1.,1.))/3.1415927)).rgb;
        }
        void sky() {
            vec3 up=normalize(POSITION+vec3(0,.001,0));
            vec3 ray=EYEDIR;
            float horizon=dot(ray,up);
            float h=max(0.,horizon+.075);
            float high=dot(sun_way,up);
            // From full day at 10 degrees to full night at 12 below: Daylight.cs has the same.
            float day=smoothstep(-.12,.174,high);
            float dark=1.-smoothstep(-.208,-.02,high);
            float dusk=exp(-pow((high+.01)/.1,2.));
            // 1 on the side of the sun, 0 across from it.
            float side=.5+.5*dot(normalize(ray-up*horizon+1e-4),normalize(sun_way-up*high+1e-4));
            float sun=max(dot(ray,sun_way),0.);
            vec3 low=mix(vec3(.47,.36,.53),mix(vec3(.93,.5,.36),vec3(1.,.66,.36),pow(sun,7.)),side*side);
            vec3 c=mix(vec3(.052,.085,.17),haze,day);
            c=mix(c,low,dusk*.9);
            vec3 top=mix(mix(vec3(.01,.022,.066),zenith,day),vec3(.13,.15,.34),dusk*.62);
            c=mix(c,top,pow(h,mix(.39,.52,dusk)));
            // The clouds: white by day, lit from below as the sun goes, a shade against the stars.
            vec2 uv=cloud_uv(ray,up);
            float n=cloud_noise(uv);
            float clouds=cloud_cover(n,h);
            float body=smoothstep(.56,.81,n+.07*grain(uv*8.+.09));
            vec3 white=mix(vec3(.57,.69,.82),vec3(1.,.98,.93),body);
            vec3 glow=mix(vec3(.42,.31,.45),mix(vec3(.93,.5,.45),vec3(1.,.7,.4),side*side),body*(.35+.65*side));
            float moon=max(dot(ray,moon_way),0.);
            vec3 shade=mix(vec3(.05,.075,.135),vec3(.12,.16,.25),body)+vec3(.16,.19,.24)*pow(moon,18.)*(1.-.5*body);
            vec3 cloud=mix(mix(shade,white,day),glow,dusk*.9);
            float veil=clouds*mix(.8,1.,day);
            float dim=dark*(1.-clouds)*smoothstep(.03,.33,horizon);
            c+=night_sky(ray)*1.5*dim;
            // The moon: a disc with its seas, and a ring of light in the haze.
            float disc=smoothstep(.99958,.99966,moon);
            vec2 face=cloud_plane((ray-moon_way*moon)*62.,moon_way);
            float seas=smoothstep(.38,.66,field(face*1.35+4.));
            float shown=(1.-smoothstep(-.02,.12,high))*(1.-.86*clouds)*smoothstep(-.02,.03,horizon);
            c=mix(c,mix(vec3(.97,.97,.91),vec3(.66,.7,.74),seas),disc*shown);
            c+=vec3(.6,.72,.95)*(.05*pow(moon,14.)+.16*pow(moon,420.))*(1.-disc)*shown;
            c=mix(c,cloud,veil);
            vec3 warm=mix(vec3(1.,.56,.26),vec3(1.,.87,.61),day);
            c+=warm*(.25*pow(sun,15.)+.54*pow(sun,160.)+smoothstep(.99955,.9997,sun))*smoothstep(-.09,.03,high);
            // A low bank of marine haze softens the short horizon of the sphere.
            float bank=field(ray.xz*7.+ray.y*vec2(1.7,6.1));
            vec3 mist=mix(mix(vec3(.04,.068,.13),bank_day,day),low*.8,dusk*.85);
            c=mix(mist,c,smoothstep(-.19,.04,horizon+.09*(bank-.5)));
            c+=vec3(.062,.058,.051)*mix(.35,1.,day)*smoothstep(.39,.72,bank)*(1.-smoothstep(.0,.13,abs(horizon+.035)));
            COLOR=air<1. ? mix(1.44*night_sky(ray),c,air) : c;
        }
        """;

    private const string Land = """
        shader_type spatial;
        // NOISE
        varying vec3 p;
        uniform sampler2D contacts : hint_default_black, filter_linear_mipmap, repeat_disable;
        varying float slope;
        // Mirror LaneDistance in port-centred arc metres. Side roads fork
        // beyond the yards and meet the great-circle trails.
        float lane_distance(vec2 q){
            float end=q.x<0.?1400.:1500.;
            vec2 spur=q.x<0.?vec2(-.8660254,.5):vec2(.848048,.529919);
            float fork_x=q.x<0.?34.:22.;
            float bend_end=q.x<0.?60.:40.;
            vec2 base=vec2(sign(q.x)*fork_x,0.);
            vec2 leg2=spur*(q.x<0.?420.:520.)-base;
            float scout=length(q-base-leg2*clamp(dot(q-base,leg2)/dot(leg2,leg2),0.,1.));
            q.x=abs(q.x);
            float axis=min(length(q-vec2(0.,clamp(q.y,-24.,1200.))),length(vec2(max(q.x-max(28.,fork_x),0.),q.y)));
            vec2 start=vec2(fork_x,0.);
            vec2 dir=vec2(.8660254,-.5);
            vec2 leg=bend_end*dir-start;
            vec2 v=q-start;
            float fork=length(v-leg*clamp(dot(v,leg)/dot(leg,leg),0.,1.));
            return min(scout,min(axis,min(fork,length(q-dir*clamp(dot(q,dir),bend_end,end)))));
        }
        void vertex(){
            p=VERTEX;
            slope=1.-dot(normalize(p),NORMAL);
        }
        void fragment(){
            vec3 u=normalize(p);
            vec2 q=u.xz*1500.*atan(length(u.xz),u.y)/max(length(u.xz),.0001);
            float r=length(q);
            float y=length(p)-1500.;
            vec2 surface=q;
            float mottling=field(surface*.39);
            float fleck=.64*grain(surface*16.)+.36*grain(surface*77.);
            float n=field(surface*.071);
            vec3 meadow=mix(vec3(.17,.29,.08),vec3(.64,.57,.22),smoothstep(.24,.79,n*.74+mottling*.26));
            vec3 stone=mix(vec3(.34,.35,.37),vec3(.74,.69,.56),mottling);
            float crack=field(vec2(q.x+q.y*.78,y*.32)*1.8);
            float strata=fract(y*.93+n+.31*crack);
            stone*=.62+.24*smoothstep(.0,.16,strata)+.24*crack;
            stone*=.68+.32*smoothstep(.12,.31,crack);
            meadow=mix(meadow,vec3(.43,.235,.12)*(.75+.45*n),smoothstep(280.,980.,q.x-q.y*.28));
            meadow*=mix(vec3(1.),vec3(.58,.89,.85),smoothstep(245.,840.,-q.x));
            vec3 c=mix(meadow,stone,smoothstep(.095,.31,slope+.12*(mottling-.5)));
            // Aggregate service yard joins the walkway to the depots and rear wall.
            vec2 yard=abs(vec2(p.x,q.y-1207.))-vec2(16.9,17.6);
            vec2 quay=abs(vec2(p.x-27.5,q.y-1219.))-vec2(15.,12.);
            float apron=min(max(yard.x,yard.y),max(quay.x,quay.y));
            float paved=1.-smoothstep(-.6,.3,apron+.55*(mottling-.5));
            c=mix(c,vec3(.29,.275,.244)*(.62+.71*mottling),paved);
            // The Kiln gate lies on the great-circle approach from the port.
            vec2 kiln=vec2(dot(p,vec3(-.5,0.,-.8660254)),dot(p,vec3(.4679155,-.841471,-.2701512)));
            float nearKiln=step(1400.,dot(p,vec3(.728735,.540302,-.420735)));
            vec2 lot=abs(kiln+vec2(8.,0.))-vec2(25.,17.);
            // Its landing yard lies to the south of the works.
            vec2 landing=abs(kiln-vec2(38.,4.))-vec2(22.,19.);
            // The annex of the vehicle lift, beside the yard.
            vec2 annex=abs(kiln-vec2(43.,26.))-vec2(11.,9.);
            float slag=nearKiln*(1.-smoothstep(-2.,4.,min(max(annex.x,annex.y),min(max(lot.x,lot.y),max(landing.x,landing.y)))+3.*(mottling-.5)));
            float wheels=1.-smoothstep(.09,.3,abs(abs(kiln.x+.16*sin(kiln.y*.34))-1.24));
            vec3 clay=mix(vec3(.24,.114,.067),vec3(.65,.39,.21),mottling);
            c=mix(c,clay*(1.-wheels*.26),slag);
            float dist=min(lane_distance(q)-1.4, r-10.);
            // Widen the dirt track into the quay. Wear two tyre paths across
            // the gravel shoulder, then carry the hardstand under the panels.
            float merge=smoothstep(1157.,1174.,q.y)*(1.-smoothstep(1179.,1187.,q.y));
            dist-=merge*2.15;
            float path=1.-smoothstep(-.48,.52,dist+(mottling-.5)*1.6);
            vec3 dust=mix(vec3(.52,.37,.23),vec3(.78,.65,.47),mottling);
            float tracks=1.-smoothstep(.09,.29,abs(abs(p.x)-1.06+.04*sin(q.y*.74)));
            dust*=1.-merge*(.14*tracks+.19*smoothstep(1168.,1176.,q.y));
            dust=mix(dust,clay*(1.-wheels*.26),slag);
            c=mix(c,dust,max(path,1.-smoothstep(-1.2,-.53,y)));
            vec2 works=abs(q-vec2(-26.5,0.))-vec2(7.7,10.6);
            float hardstand=1.-smoothstep(-.36,.59,max(works.x,works.y)+.37*(mottling-.5));
            float rut=1.-smoothstep(.08,.25,abs(abs(q.y)-1.06+.065*sin(q.x*1.25)));
            c=mix(c,mix(vec3(.20,.21,.20),vec3(.51,.44,.35),mottling)*(1.-.25*rut),hardstand);
            // The landing field: gravel under the paving and for a metre or two around it.
            vec2 row=abs(q-vec2(0.,49.6))-vec2(8.4,27.6);
            vec2 yardland=abs(q-vec2(-19.2,40.))-vec2(10.8,18.);
            vec2 court=abs(q-vec2(19.2,28.))-vec2(10.8,6.);
            vec2 pad=abs(q-vec2(17.,44.));
            float field_edge=min(min(max(row.x,row.y),max(yardland.x,yardland.y)),
                min(max(court.x,court.y),max(max(pad.x,pad.y),(pad.x+pad.y)*.72)-13.6));
            // Pad 02 and the paving between the two pads.
            vec2 pad2=abs(q-vec2(20.4,63.))-vec2(12.,15.);
            field_edge=min(field_edge,max(pad2.x,pad2.y));
            // Trodden along the foot of the outer wall.
            vec2 wall=abs(q-vec2(0.,50.))-vec2(34.,28.);
            field_edge=min(field_edge,abs(max(wall.x,wall.y))-.4);
            // The floor of the two watchtowers and the ground at their doors.
            field_edge=min(field_edge,length(vec2(abs(q.x)-13.9,q.y-17.))-4.2);
            float shoulder=(1.-smoothstep(.2,1.9,field_edge+1.7*(mottling-.5)))*step(0.,p.y);
            c=mix(c,mix(vec3(.27,.255,.225),vec3(.56,.49,.38),mottling),shoulder);
            float wet=1.-smoothstep(-1.18,-.87,y+.13*fleck);
            ALBEDO=c*(.61+.4*mottling+.31*fleck)*(1.-wet*.38);
            float shade=texture(contacts,p.xz/256.+.5).r*smoothstep(.12,.4,u.y);
            ALBEDO*=1.-shade;
            NORMAL=normalize(NORMAL+vec3(dFdx(fleck),dFdy(fleck),0.)*.17);
            ROUGHNESS=.91;
        }
        """;

    internal const string Tide = """
        shader_type spatial;
        render_mode cull_back, depth_draw_never;
        // NOISE
        // The light of the hour: Daylight.cs.
        global uniform vec3 key_way;
        global uniform vec3 key_light;
        global uniform vec3 sky_light;
        uniform sampler2D bed : hint_depth_texture, filter_nearest, repeat_disable;
        varying vec3 p;
        uniform bool harbour=false;
        uniform bool lagoon=false;
        void vertex(){
            if(harbour){
                // Local tangent metres at Compact. Keep the shallows below the
                // quay lip and blend back into the ocean beyond the causeway.
                vec2 q=VERTEX.xz+vec2(66.,-48.);
                vec3 axis=vec3(0.,.69670671,.71735609);
                // Protected working basin. Curve both beaches beyond the engineered quay.
                float outer=smoothstep(45.,71.,q.x);
                float beach=smoothstep(28.,65.,-q.y);
                float edge=min(q.x-3.-beach*(5.+4.*sin(q.y*.15)),
                               6.95-q.y+outer*(12.+6.*sin(q.x*.21)));
                float coast=min(126.-q.x,105.+q.y);
                float tide=smoothstep(-1.,.35,edge)*smoothstep(0.,22.,coast);
                VERTEX=normalize(axis*1500.+vec3(q.x,0.,0.)+vec3(0.,-axis.z,axis.y)*q.y)*(1498.76+1.35*tide);
            }
            if(lagoon){
                vec2 q=VERTEX.xz+vec2(-10.,-6.);
                vec3 axis=vec3(-.69594517,.5951586,-.40180413);
                vec3 across=vec3(-.5,0.,.8660254);
                float margin=length((q+vec2(10.,-2.))/vec2(36.,30.));
                // A second pool, under the landing.
                margin=min(margin,length(q-vec2(-18.,-24.))/20.);
                margin+=.034*sin(q.x*.5)+.033*cos(q.y*.61);
                float bank=smoothstep(.81,1.,margin);
                float trail=(1.-smoothstep(-23.,-21.,q.y))*(1.-smoothstep(3.,8.,abs(q.x)));
                VERTEX=normalize(axis*1500.+across*q.x+cross(across,axis)*q.y)*(1500.094-.35*max(bank,trail));
            }
            p=VERTEX;
        }
        void fragment(){
            float d=textureLod(bed,SCREEN_UV,0.).r;
            vec3 ndc=vec3(SCREEN_UV,d)*2.-1.;
            if (CLIP_SPACE_FAR==0.) ndc.z=d;
            vec4 scene=INV_PROJECTION_MATRIX*vec4(ndc,1.);
            float depth=max(0.,VERTEX.z-scene.z/scene.w);
            vec2 x=p.xz;
            float t=TIME*.46;
            if(lagoon) depth=(.56+.32*grain(x*.21))*smoothstep(1500.,1500.08,length(p));
            if(harbour) depth+=.8*smoothstep(1500.,1500.1,length(p));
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
            float sun=pow(max(dot(reflection,mat3(VIEW_MATRIX)*key_way),0.),220.);
            ALBEDO=mix(sea,vec3(.82,.95,.91),foam);
            // Reproject the sky through the wave normal. Keep the shore transparent.
            vec3 ray=mat3(INV_VIEW_MATRIX)*reflection;
            float h=max(0.,dot(ray,up)+.075);
            vec3 pt=ray/(h+.14);
            vec2 skyUV=cloud_plane(pt,up);
            float footprint=length(fwidth(skyUV));
            float cloud=mix(smoothstep(.39,.78,field(skyUV*2.2)),.32,smoothstep(.12,1.1,footprint));
            vec3 sky=mix(vec3(.12,.36,.61),vec3(.57,.76,.92),cloud)*sky_light;
            EMISSION=(lagoon ? sea*.19*sky_light : vec3(0.))+sky*(.085+.53*fresnel)+vec3(1.,.94,.74)*key_light*sun;
            float fade=smoothstep(.0,.19,depth+.025*(a+b-1.));
            ALPHA=min(1.,fade*(mix(.26,.95,smoothstep(.0,1.25,depth))+foam*.43));
            if(lagoon){
                // Shallow pools use sky reflection and transmitted light. The
                // grazing sun otherwise projects shadow-map bands across them.
                vec2 q=vec2(dot(p,vec3(-.5,0.,.8660254)),dot(p,vec3(-.51542247,-.80360826,-.2975793)));
                float splash=min(length(q-vec2(-35.5,-5.)),min(length(q-vec2(-17.33,19.54)),length(q-vec2(-27.46,15.79))));
                float rings=smoothstep(.79,.99,cos(splash*7.-TIME*3.2+.83*b))*(1.-smoothstep(2.,7.,splash));
                float shade=smoothstep(14.,25.,q.y)+smoothstep(30.,42.,-q.x);
                ALBEDO=sea*(.48+.24*angle+.13*a)*sky_light+sky*(.12+.52*fresnel)+vec3(.067*caustic+.12*rings)*sky_light;
                ALBEDO*=1.-.34*min(1.,shade);
                float reflectionWidth=2.76+1.64*a;
                float column=1.-smoothstep(0.,reflectionWidth,min(abs(q.x+17.33),abs(q.x+27.46))+.87*b);
                column*=smoothstep(3.,18.,q.y);
                column+=smoothstep(24.,36.,-q.x)*(1.-smoothstep(.34,reflectionWidth,abs(q.y+5.)+.8*a));
                ALBEDO=mix(ALBEDO,vec3(.63,.89,.93)*sky_light,column*(.14+.44*a));
                ALPHA=fade*.93;
            }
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

    internal static ShaderMaterial UmbrellaLeaves() => Paint(Foliage
        .Replace("height=VERTEX.y;", "height=(VERTEX.y-7.6)*.65;")
        .Replace("mix(COLOR.rgb,", "mix(vec3(.16,.34,.056),"));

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
            float wet=1.-smoothstep(1498.79,1499.1,length(pos)+.06*v);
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

    /// <summary>How far it is to the outer wall of the field (relay.json).</summary>
    private static float Wall(float x, float z) =>
        Mathf.Abs(Mathf.Max(Mathf.Abs(x)-34,Mathf.Abs(z-50)-28));

    /// <summary>The paved landing field north of the port (art/tools/bpy/field.py), its wall and the two watchtowers, and so many metres around them.</summary>
    private static bool Field(float x, float z, float margin)
    {
        if (Wall(x,z)<margin || new Vector2(Mathf.Abs(x)-13.9f,z-17).Length()<3.5f+margin) return true;
        if (z<19 || Mathf.Abs(x)>32.4f+margin || z>77.2f+margin) return false;
        return Mathf.Abs(x)<8.4f+margin || (x<0 ? z<58+margin : z<34+margin || z>48-margin ||
            Mathf.Max(Mathf.Abs(x-17),Mathf.Max(Mathf.Abs(z-44),(Mathf.Abs(x-17)+Mathf.Abs(z-44))*.72f))<13.8f+margin);
    }

    private static float LaneDistance(float x, float z)
    {
        var p = new Vector2(Mathf.Abs(x),z);
        var start = new Vector2(x<0 ? 34 : 22,0);
        float join=x<0 ? 60 : 40;
        var dir = new Vector2(.8660254f,-.5f);
        var bend = Geometry2D.GetClosestPointToSegment(p,start,dir*join);
        var trail = dir*Mathf.Max(join,p.Dot(dir));
        var spur = Geometry2D.GetClosestPointToSegment(p,start,x<0?new Vector2(363.73f,210):new Vector2(441,275.56f));
        if (p.DistanceTo(spur)<2.5f) return 0;
        var north = new Vector2(0,Mathf.Max(-24,z));
        var east = new Vector2(Mathf.Min(x<0 ? 34 : 28,p.X),0);
        return Mathf.Min(Mathf.Min(p.DistanceTo(north),p.DistanceTo(east)),
                         Mathf.Min(p.DistanceTo(bend),p.DistanceTo(trail)));
    }

    /// <summary>The sky, the light and the haze.</summary>
    internal static void Weather(Godot.Environment env, DirectionalLight3D sun)
    {
        env.BackgroundMode = Godot.Environment.BGMode.Sky;
        env.BackgroundEnergyMultiplier = .94f;
        // WorldLook.Over has its own.
        env.TonemapMode = Godot.Environment.ToneMapper.Linear;
        env.TonemapExposure = env.TonemapWhite = 1;
        env.SsaoEnabled = false;
        env.FogAerialPerspective = env.FogSunScatter = 0;
        Daylight.Declare();
        ShaderMaterial sky = Paint(Atmosphere);
        if (env.Sky?.SkyMaterial is PanoramaSkyMaterial night) sky.SetShaderParameter("stars", night.Panorama);
        else if (env.Sky?.SkyMaterial is ShaderMaterial old && old.GetShaderParameter("stars").AsGodotObject() != null) sky.SetShaderParameter("stars", old.GetShaderParameter("stars"));
        env.Sky = new Godot.Sky { SkyMaterial = sky, RadianceSize = Godot.Sky.RadianceSizeEnum.Size64 };
        env.AmbientLightSource = Godot.Environment.AmbientSource.Color;
        env.AmbientLightColor = new Color("b8d5ef");
        env.AmbientLightEnergy = .32f;
        env.ReflectedLightSource = Godot.Environment.ReflectionSource.Disabled;
        env.FogEnabled = true;
        env.FogLightColor = new Color("93bed7");
        env.FogDensity = .00195f;
        env.FogSkyAffect = .025f;
        // Halos on what shines brighter than white: lamps and beacons. Compatibility has no such values.
        env.GlowEnabled = Look.Forward;
        env.GlowIntensity = .7f;
        env.GlowHdrThreshold = 1.2f;
        sun.LightColor = new Color("ffebc8");
        sun.LightEnergy = .9f;
        Look.Sun(sun);
        sun.DirectionalShadowMaxDistance = 105f;
        sun.ShadowNormalBias = .7f;
        sun.ShadowBias = .045f;
        sun.LookAtFromPosition(Vector3.Zero,new Vector3(-.64f,-.61f,-.51f),Vector3.Up);
    }

    public static IEnumerable<int> Install(MeshInstance3D planet, TerrainField ground,
        Godot.Environment env, DirectionalLight3D sun, uint seed, HavenGrove grove = null, bool southeast = false, AssetRegistry assets = null)
    {
        Weather(env, sun);
        planet.MaterialOverride = Paint(Land);
        planet.AddChild(new MeshInstance3D { Name="TidalFlats",
            Mesh=new SphereMesh { Radius=1498.8f, Height=2997.6f, RadialSegments=512, Rings=256 },
            MaterialOverride=Paint(Tide), CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        var inlet=Paint(Tide);
        inlet.SetShaderParameter("harbour",true);
        planet.AddChild(new MeshInstance3D { Name="BreakwaterShallows",
            Mesh=new PlaneMesh { Size=new(132,120), SubdivideWidth=131, SubdivideDepth=119 },
            CustomAabb=new Aabb(new(-2,1010,980),new(140,120,120)),
            MaterialOverride=inlet, CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        var lagoon=Paint(Tide.Replace("cull_back, depth_draw_never", "unshaded, cull_back, depth_draw_never"));
        lagoon.SetShaderParameter("lagoon",true);
        var basin=new Vector3(-.69594517f,.5951586f,-.40180413f);
        planet.AddChild(new MeshInstance3D { Name="AssemblyLagoon",
            Mesh=new PlaneMesh { Size=new(80,84), SubdivideWidth=159, SubdivideDepth=167 },
            CustomAabb=new Aabb(basin*1500-Vector3.One*65,Vector3.One*130),
            MaterialOverride=lagoon, CastShadow=GeometryInstance3D.ShadowCastingSetting.Off });
        // The lagoon lies on the shaded slope. A broad warm fill lights the piers locally.
        var fill=new SpotLight3D { LightColor=new Color("ffe4b3"), LightEnergy=.96f,
            SpotRange=149,SpotAttenuation=0,SpotAngle=48,SpotAngleAttenuation=.45f,
            ShadowEnabled=true,ShadowBias=.025f,ShadowNormalBias=.72f };
        planet.AddChild(fill);
        fill.AddToGroup(ByDay);
        fill.SetMeta("noon", fill.LightEnergy);
        var reach=new Vector3(-.5f,0,.8660254f);
        fill.LookAtFromPosition(basin*1569+reach*39-reach.Cross(basin)*26,basin*1500-reach*7,basin);
        yield return 42;
        if (southeast) foreach (int step in HavenRegion.Build(planet,ground,assets)) yield return step;
        foreach (int step in Scatter(planet, ground, seed, grove, southeast ? assets : null)) yield return step;
        if (grove != null) planet.AddChild(grove);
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
    private static IEnumerable<int> Scatter(MeshInstance3D root, TerrainField field, uint seed, HavenGrove grove, AssetRegistry districtAssets)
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
            if (x is < -18 and > -35 && Mathf.Abs(z)<11.5f) continue;
            float lane = LaneDistance(x,z);
            if (lane<2.3f) continue;
            Vector3 up = new(Mathf.Sin(az)*Mathf.Sin(r/1500),Mathf.Cos(r/1500),Mathf.Cos(az)*Mathf.Sin(r/1500));
            var dir = Frame.ToSim(up).Normalized();
            float h = (float)field.SampleRadius(dir);
            double flatness=Vec3.Dot(dir,field.SurfaceNormal(dir));
            var basis = new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,az+i);
            var point = up*h;
            if (r>18 && h>1498.5 && (i%23==0 || (flatness<.88 && i%4==0) || (h<1499.6 && i%5==0)))
            {
                float size=flatness<.88 ? Rand(.45f,2.15f) : h<1499.6 ? Rand(.16f,.84f) : Rand(.06f,.34f);
                var scaleRock=new Vector3(size,size*Rand(.41f,.89f),size*Rand(.61f,1.25f));
                rocks.Add(new Transform3D(basis.ScaledLocal(scaleRock),point-up*(size*.16f)));
            }
            if (h<1499 || h>1515 || flatness<.85) continue;
            if (i<285 && lane>6 && r>27 && r<112 && h<1509)
            {
                int trunk=trunks.Count, wood=bark.Count, crown=leaves.Count;
                Tree(new Transform3D(basis.ScaledLocal(Vector3.One*Rand(.58f,1.2f)),point));
                // Drawn and taken back, so that every other plant stays where it was.
                if ((districtAssets != null && HavenRegion.InLane(up,5)) || Field(x,z,6) || (Mathf.Abs(x)<34 && z is > 22 and < 78) || (x is > 6 and < 28 && z>50))
                {
                    trunks.RemoveRange(trunk,trunks.Count-trunk);
                    bark.RemoveRange(wood,bark.Count-wood);
                    leaves.RemoveRange(crown,leaves.Count-crown);
                }
            }
            if (Mathf.Sin(.7f*x)+Mathf.Cos(.53f*z)+Rand(-1,1)<-.68f) continue;
            float scale = Rand(.69f,1.54f)*(r<26?.62f:1);
            grass.Add(new Transform3D(basis.ScaledLocal(Vector3.One*scale),point));
            if (i%7==0 && Mathf.Sin(x*.4f)+Mathf.Cos(z*.65f)>.15f) flowers.Add(new Transform3D(basis.ScaledLocal(Vector3.One*scale),point));
        }
        foreach (var low in new[]{grass,flowers,rocks}) low.RemoveAll(t => Field(t.Origin.X,t.Origin.Z,.7f));
        // Thin after all random draws to leave the rest of the starter area intact.
        if (districtAssets != null)
        {
            rocks.RemoveAll(t => HavenRegion.InLane(t.Origin.Normalized(),2.2f));
            grass.RemoveAll(t => HavenRegion.InLane(t.Origin.Normalized(),.8f));
            flowers.RemoveAll(t => HavenRegion.InLane(t.Origin.Normalized(),.8f));
        }
        ((ShaderMaterial)root.MaterialOverride).SetShaderParameter("contacts",ContactMap(trunks,rocks,grass));
        // Broader, cheaper silhouettes outside the landing basin. Place groves
        // along the five roads, keeping sightlines and settlement aprons open.
        Vector2[] routes = [new(0,1200),new(-1212.44f,-700),new(1299.04f,-750),new(-363.73f,210),new(441,275.56f)];
        var remote = new List<Transform3D>();
        var canopy = new List<Transform3D>();
        var brush = new List<Transform3D>();
        var basalt = new List<Transform3D>();
        for (int i=0;i<26000;i++)
        {
            if (i%3200==0) yield return 42;
            int route = i%routes.Length;
            var end=routes[route];
            var axis=end.Normalized();
            float reach=end.Length();
            float along=Rand(108,reach+95);
            float width=Rand(4, i%3==0 ? 25 : 160);
            Vector2 q = axis*along + axis.Orthogonal()*(i%2==0 ? width : -width);
            if (i%4==0) q=new(Rand(-1490,1490),Rand(-1100,1300));
            float arc=q.Length();
            if ((q.Y>1150 && q.Y<1242 && q.X>-22 && q.X<43) ||
                (q.Y>1095 && q.Y<1210 && q.X>2 && q.X<143)) continue;
            if (arc<117 || LaneDistance(q.X,q.Y)<4.5f || System.Array.Exists(routes,p=>q.DistanceSquaredTo(p)<30*30)) continue;
            float angle=arc/(float)field.Datum;
            Vector2 radial=q.Normalized()*Mathf.Sin(angle);
            var up=new Vector3(radial.X,Mathf.Cos(angle),radial.Y);
            float h=(float)field.SampleRadius(Frame.ToSim(up).Normalized());
            // Retain the original H1 draw sequence. The full lane check below runs
            // after the generator has consumed its random numbers for each stand.
            if (h<1499 || districtAssets != null && up.X<=-.23f && HavenRegion.Clear(up)) continue;
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            var point=up*h;
            bool dry=q.X>235 && q.Y<120;
            if (dry || h>1545 || i%6==0)
            {
                float size=Rand(.45f,dry || h>1545 ? 4.2f : 1.5f);
                basalt.Add(new(basis.ScaledLocal(new(size,size*Rand(.48f,1.45f),size*.79f)),point-up*(size*.28f)));
                if (dry || h>1545) continue;
            }
            if (i%3==0 || (q.X < -300 && i%2==0))
            {
                float s=Rand(.6f,1.47f);
                remote.Add(new(basis.ScaledLocal(new(.46f*s,6*s,.46f*s)),point+up*(2.45f*s)));
                for (int j=0;j<3;j++)
                {
                    float yaw=j*2.094f;
                    var tip=new Vector3(Mathf.Cos(yaw)*1.12f,5.6f+j*.42f,Mathf.Sin(yaw)*1.12f);
                    canopy.Add(new(basis.ScaledLocal(new(2.6f*s,1.34f*s,2.7f*s)),point+basis*(tip*s)));
                }
            }
            if(i%4!=0)
                for (int j=0;j<5;j++)
                    brush.Add(new(basis.ScaledLocal(Vector3.One*Rand(1.2f,2.7f)),point+basis*new Vector3(Rand(-1,1),-.06f,Rand(-1,1))));
        }
        // Scrub borders the Kiln road without intruding on the production floor.
        var ridge=new Vector3(.72873525f,.5403023f,-.4207355f);
        var across=new Vector3(-.5f,0,-.8660254f);
        var forward=across.Cross(ridge);
        for(int i=0;i<170;i++) {
            float x=Rand(3.5f,16);
            float z=Rand(-37,-20);
            if(i%2==0) { x=-x; z-=3; }
            var up=(ridge*1500+across*x+forward*z).Normalized();
            var point=up*(float)field.SampleRadius(Frame.ToSim(up).Normalized());
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            brush.Add(new(basis.ScaledLocal(Vector3.One*Rand(.7f,1.45f)),point));
            if(i%18==0)
                basalt.Add(new(basis.ScaledLocal(Vector3.One*Rand(.38f,1.12f)),point-up*.13f));
        }
        // Break up the quarry steps, keeping the conveyor slot clear.
        for(int i=0;i<148;i++)
        {
            int tier=i%6;
            float x=i<100 ? -35.45f-tier*2.1f+Rand(-.5f,.8f) : Rand(-24,32);
            float z=i<100 ? Rand(-9,25) : Rand(41,60);
            if(Mathf.Abs(z-9)<2) continue;
            float size=i<100 ? Rand(.58f,1.45f) : Rand(2,7);
            var up=(ridge*1500+across*x+forward*z).Normalized();
            var point=up*(float)field.SampleRadius(Frame.ToSim(up).Normalized());
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            basalt.Add(new(basis.ScaledLocal(new(size,size*1.54f,size*.94f)),point+up*(i<100 ? tier*2.13f+1.3f : 0)));
        }
        for(int i=0;i<56;i++)
        {
            float x=i<2 ? (i==0 ? 16 : -21) : i<11 ? Rand(-20,24) : Rand(5,16)*(i%2==0 ? 1 : -1);
            float z=i<2 ? -20 : i<11 ? Rand(25,32) : Rand(-22,-16);
            var up=(ridge*1500+across*x+forward*z).Normalized();
            var point=up*(float)field.SampleRadius(Frame.ToSim(up).Normalized());
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            if(i<11)
            {
                float h=Rand(5,9);
                remote.Add(new(basis.ScaledLocal(new(.64f,h,.64f)),point+up*(h*.47f)));
                for(int j=-1;j<=1;j++)
                    canopy.Add(new(basis.ScaledLocal(new(3.32f,1.45f,3.3f)),point+basis*new Vector3(j*1.9f,h-.82f*j*j,0)));
            }
            for(int j=0;j<4;j++)
                brush.Add(new(basis.ScaledLocal(Vector3.One*Rand(.56f,1.24f)),point+basis*new Vector3(Rand(-1,1),-.05f,Rand(-1,1))));
        }
        // A low line of armour stone protects the road and the outer berth.
        Vector3 compact=new(0,.69670671f,.71735609f);
        Vector3 north=Vector3.Right.Cross(compact);
        for(int i=0;i<100;i++)
        {
            float x=i<40 ? Rand(4.2f,5.1f) : i<70 ? Rand(12,44) : Rand(-27,-20);
            float z=i<40 ? Rand(-36,-13) : i<70 ? Rand(4.8f,6.6f) : Rand(-35,19);
            float size=i<70 ? Rand(.36f,1.1f) : Rand(1.1f,3.4f);
            if(i is >= 40 and < 70 && x is > 20.5f and < 27.5f) continue; // the causeway to the landing
            var up=(compact*1500+Vector3.Right*x+north*z).Normalized();
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            basalt.Add(new(basis.ScaledLocal(new(size,size*Rand(.55f,1.3f),size*.81f)),up*(1500-size*.17f)));
        }
        // Sheltered rear ridge, with trees above a rock toe and grass in the gaps.
        for(int i=0;i<94;i++)
        {
            float x=Rand(-25,35);
            float z=Rand(27.8f,36.5f)+(x>9 ? 6 : 0);
            var up=(compact*1500+Vector3.Right*x+north*z).Normalized();
            var point=up*1500;
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            float size=Rand(1.1f,3.4f);
            if (i%3==0)
                basalt.Add(new(basis.ScaledLocal(new(size,size*1.42f,size*.78f)),point-up*.46f));
            else
                brush.Add(new(basis.ScaledLocal(Vector3.One*size),point));
            if (i%13!=0) continue;
            float h=Rand(6,10);
            remote.Add(new(basis.ScaledLocal(new(.57f,h,.57f)),point+up*(h*.47f)));
            for(int j=-1;j<=1;j++)
                canopy.Add(new(basis.ScaledLocal(new(3.35f,1.55f,3.24f)),point+basis*new Vector3(j*1.9f,h-.82f*j*j,0)));
        }
        var marsh=new Vector3(-.69594517f,.5951586f,-.40180413f);
        var bank=new Vector3(-.5f,0,.8660254f);
        var pads=new List<Transform3D>();
        var rushes=new List<Transform3D>();
        var orchids=new List<Transform3D>();
        for(int i=0;i<590;i++) {
            float a=Rand(0,Mathf.Tau);
            float x=i<100 ? Rand(3.27f,5.7f)*(i%2==0 ? -1 : 1) : -10+Rand(10,37)*Mathf.Cos(a);
            float z=i<100 ? Rand(-21,-6) : 2+Rand(13,31)*Mathf.Sin(a);
            if(i>=100 && x< -3 && z< -4 && x> -25 && z> -23 && i%8!=0) continue;
            if((Mathf.Abs(x)<3.25f && z<19) || (Mathf.Abs(z-3)<3.2f && x>-27 && x<15)) continue;
            var up=(marsh*1500+bank*x+bank.Cross(marsh)*z).Normalized();
            var at=up*1500;
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            for(int j=0;j<5;j++) {
                var spot=at+basis*new Vector3(Rand(-.43f,.43f),.058f,Rand(-.43f,.43f));
                rushes.Add(new(basis.ScaledLocal(new(.72f,Rand(.46f,1.03f),.72f)),spot));
                if(j==1 || (i<100 && j==3)) orchids.Add(new(basis.ScaledLocal(Vector3.One*(i<100 ? 1.19f : .86f)),spot+up*.045f));
            }
        }
        for(int i=0;i<165;i++) {
            float t=Rand(0,Mathf.Tau);
            float x=-12+Rand(41,58)*Mathf.Cos(t);
            float z=3+Rand(31,49)*Mathf.Sin(t);
            if((Mathf.Abs(x)<6 && z<0) || z>13 || x< -32 || x>22) continue;
            var up=(marsh*1500+bank*x+bank.Cross(marsh)*z).Normalized();
            var at=up*(float)field.SampleRadius(Frame.ToSim(up).Normalized());
            var basis=new Basis(new Quaternion(Vector3.Up,up))*new Basis(Vector3.Up,Rand(0,Mathf.Tau));
            float h=Rand(5,14);
            if(i%3==0) {
                remote.Add(new(basis.ScaledLocal(new(.63f,h,.63f)),at+up*(h*.47f)));
                for(int j=-1;j<=1;j++)
                    canopy.Add(new(basis.ScaledLocal(new(4.5f,1.68f,4.5f)),at+basis*new Vector3(j*2.24f,h-.78f*j*j,0)));
            } else basalt.Add(new(basis.ScaledLocal(new(h*.45f,h*.69f,h*.49f)),at-up*1.42f));
        }
        for(int i=0;i<54;i++) {
            float x=Rand(-29,-4);
            float z=Rand(-19,-2);
            for(int j=0;j<6;j++) {
                var up=(marsh*1500+bank*(x+Rand(-1,1))+bank.Cross(marsh)*(z+Rand(-1,1))).Normalized();
                float radius=Rand(.084f,.237f);
                var leaf=new Basis(new Quaternion(Vector3.Up,up)).ScaledLocal(new(radius,1,radius*.8f));
                pads.Add(new(leaf,up*(1500.108f+j*.002f)));
            }
        }
        // Nothing grows or lies in Kiln's landing yard and its annex, and under Canopy's landing and the
        // deck of its vehicle lift. Trees stay
        // clear by the width of their crowns, and each goes with its three crowns.
        Vector3 pool=marsh*1500-bank*18-bank.Cross(marsh)*24, side=marsh*1500-bank*18-bank.Cross(marsh)*4.7f;
        // The lift's deck, (49.78, 5.08) in the base's frame (system.json, haven.canopy).
        Vector3 deck=marsh*1500-bank*11.4f-bank.Cross(marsh)*48.7f, walk=marsh*1500-bank*14.0f-bank.Cross(marsh)*39.1f;
        bool Landing(Vector3 at,float margin) =>
            at.Dot(ridge)>1400 && at.Dot(across)>19-margin && at.Dot(across)<58+margin && at.Dot(forward)>-12-margin && at.Dot(forward)<20+margin ||
            at.Dot(ridge)>1400 && at.Dot(across)>34-margin && at.Dot(across)<52+margin && at.Dot(forward)>19 && at.Dot(forward)<33+margin ||
            at.DistanceTo(pool)<15+margin || at.DistanceTo(side)<9+margin || at.DistanceTo(deck)<10+margin || at.DistanceTo(walk)<3+margin;
        bool Cultivated(Vector3 at) => districtAssets != null &&
            (HavenRegion.InLane(at.Normalized(),6) || HavenRegion.Cropland(at.Normalized()));
        for(int i=remote.Count-1;i>=0;i--)
            if(Cultivated(remote[i].Origin) || Landing(remote[i].Origin,remote[i].Origin.DistanceTo(pool)<60 ? 7.5f : 4)) { remote.RemoveAt(i); canopy.RemoveRange(3*i,3); }
        basalt.RemoveAll(t => Cultivated(t.Origin) || Landing(t.Origin,.5f+t.Basis.X.Length()));
        brush.RemoveAll(t => Cultivated(t.Origin));
        foreach (var low in new[]{brush,rushes,orchids}) low.RemoveAll(t => Landing(t.Origin,.6f));
        // After every draw, so that the rest of the planet stays as it was.
        if (grove != null)
        {
            foreach (var wild in new[]{remote,canopy,basalt}) wild.RemoveAll(t => HavenGrove.Covers(t.Origin));
            brush.RemoveAll(t => grove.InTheWay(t.Origin)); // the grass stays, between the trees
        }
        if (districtAssets != null)
        {
            var clusters = new HavenRegion.Woodland();
            foreach (int step in HavenRegion.Sow(clusters,field,seed)) yield return step;
            foreach (int step in HavenRegion.Margins(clusters,field,seed)) yield return step;
            // A separate stream keeps existing groves and seed-dependent dressing stable.
            var wild = new RandomNumberGenerator { Seed = seed+756 };
            foreach(var site in HavenRegion.Sites)
            {
                var centre=HavenRegion.V(site.Up);
                var west=centre.Cross(Vector3.Back).Normalized();
                var siteNorth=west.Cross(centre);
                var (patches, height, stone)=site.Biome switch {
                    "Gorge" => (200, 1.6f, .42f),
                    "Lantern" => (93, .8f, .06f),
                    "Mistwood" => (220, 1.85f, .18f),
                    _ => (0, 1f, .1f)
                };
                for(int j=0;j<patches;j++)
                {
                    float a=wild.RandfRange(0,Mathf.Tau);
                    var cluster=centre*1500+(west*Mathf.Cos(a)+siteNorth*Mathf.Sin(a))*wild.RandfRange(53,285);
                    for(int i=0;i<12;i++)
                    {
                        var d=(cluster+west*wild.RandfRange(-14,14)+siteNorth*wild.RandfRange(-14,14)).Normalized();
                        var axis=Frame.ToSim(d).Normalized();
                        float elevation=(float)field.SampleRadius(axis)-1500;
                        if(elevation < -1.6f || HavenRegion.InLane(d,2) || HavenRegion.Cropland(d)) continue;
                        var baseAt=d*(1500+elevation);
                        var turn=new Basis(new Quaternion(Vector3.Up,d))*new Basis(Vector3.Up,wild.RandfRange(0,Mathf.Tau));
                        float s=wild.RandfRange(.65f,1.42f)*height;
                        if(elevation < -.45f)
                        {
                            clusters.Add("veg.reed",turn,baseAt,s*1.25f);
                            continue;
                        }
                        if(HavenRegion.Clear(d)) continue;
                        double slope=Vec3.Dot(axis,field.SurfaceNormal(axis));
                        // Do not perch loose boulders on the near-vertical cut banks.
                        if(slope<.80) continue;
                        if(slope<.97 || wild.Randf()<stone)
                        {
                            float size=wild.RandfRange(1.5f,4.5f);
                            clusters.Add("flora.mossrock",turn,baseAt-d*.24f,size);
                            continue;
                        }
                        clusters.Add("veg.fern",turn,baseAt,1.3f*s);
                        if(i%3!=0 || elevation<0)continue;
                        string tree = site.Biome == "Lantern" ? "flora.mangrove"
                            : site.Biome == "Mistwood" && j%3 == 0 ? "flora.canopy" : "flora.broadleaf";
                        clusters.Add(tree,turn,baseAt-d*.22f,tree=="flora.canopy" ? s*.46f : s*.67f);
                    }
                }
                yield return 42;
            }
            foreach (var step in clusters.Install(root,districtAssets)) yield return step;
        }
        Batch(root,"Floating rosettes",new CylinderMesh { TopRadius=1,BottomRadius=.91f,Height=.012f, RadialSegments=10 },
            pads,"276447","b2cd47","shader_type spatial; void fragment(){ALBEDO=COLOR.rgb; ROUGHNESS=.43;}",true,true);
        Batch(root,"Lagoon rushes",Tuft(rng,false),rushes,"496d30","d6c65b",Stems,true,true);
        Batch(root,"Fire orchids",Tuft(rng,true),orchids,"e52c24","ff9771",Stems,true,true);
        Batch(root,"GroveTrunks",new CylinderMesh { Height=1,TopRadius=.28f,BottomRadius=.54f,RadialSegments=6 },remote,"483629","837553",Timber,regional:true);
        Batch(root,"Woodland",Cluster(rng,true),canopy,"21472f","92ac49",Foliage,regional:true);
        yield return 42;
        Batch(root,"Escarpment",Cluster(rng,false),basalt,"473c39","9f866f",Basalt,regional:true);
        Batch(root,"Roadside",Tuft(rng,false),brush,"537034","c3ab5c",Stems,true,true);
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
        string tint,string light,string shader,bool low=false,bool regional=false)
    {
        var material=Paint(shader);
        var cells=new Dictionary<Vector3I,List<Transform3D>>();
        foreach (var t in transforms)
        {
            var cell=(Vector3I)(t.Origin/(regional ? (low?80f:128f) : low?18f:52f)).Floor();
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
                VisibilityRangeEnd=regional ? (low?85:400) : low?51:135, ExtraCullMargin=.35f,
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
