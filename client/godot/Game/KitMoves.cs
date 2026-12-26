// What moves in a frontier town by itself: water that falls and runs, a lake behind a
// weir, and parts that turn. The town's own shader does all of it from numbers on a
// model's corners, so that it costs nothing more to draw. Only what is seen moves:
// the server's solids stand still, so a part with a solid is not to be marked.

using System;
using System.Collections.Generic;
using System.Globalization;
using Godot;

namespace SpaceAdventure.Game;

internal static class KitMoves
{
    // ---- water, by the name of its finish --------------------------------------

    /// <summary>The numbers a corner carries where the others have their sheet.</summary>
    internal const byte White = 255, Runs = 254, Still = 253;

    private static readonly Dictionary<string, byte> Waters = new()
    {
        ["White water"] = White,   // what falls, and where it lands
        ["Running water"] = Runs,  // in a channel, along the model's front
        ["Channel water"] = Still, // in a basin; down a slope it falls as well
    };

    internal static byte? Water(string finish) => Waters.TryGetValue(finish ?? "", out byte k) ? k : null;

    /// <summary>Water as the planet's: a skin of its own, painted by LandPaint.</summary>
    internal static bool IsLake(string finish) => finish == "Lake water";

    /// <summary>What the planet's water reads as its depth, a sixteenth of the metres: from afar, and at the least.</summary>
    internal static readonly Color LakeDepth = new(.45f, .38f, 0);

    // ---- parts that move, by the name of their node ------------------------------

    /// <summary>
    /// go_turn_z_x_y_z_40: 40 degrees a second round the upright through x y z.
    /// go_swing_z_x_y_z_70: 70 degrees to and fro. go_step_x_0.42_0_0_20: 20 cm a second
    /// along x and back again after .42 m, for things in a row on a belt.
    /// work_... is the same, but only while the place has work (WarState.Works).
    /// stock_raw_3 is the third case of the raw freight in store, stock_supply_ of the supplies, and
    /// stock_work_1 lies there while the place works: drawn when there are as many (KitFlags.cs).
    /// Metres and axes as in the kit's scripts (art/tools/bpy/frontier_kit.py, "moving").
    /// </summary>
    internal static Vector4? Going(string node)
    {
        string[] s = (node ?? "").Split('_');
        if (s.Length == 3 && s[0] == "stock")
        {
            int good = Array.IndexOf(Goods, s[1]);
            return good >= 0 && int.TryParse(s[2], NumberStyles.None, CultureInfo.InvariantCulture, out int n) && n is > 0 and < 1000 ? new Vector4(0, 0, 0, Stock + good * 1000 + n) : null;
        }
        if (s.Length != 7 || s[0] != "go" && s[0] != "work") return null;
        int how = Array.IndexOf(Hows, s[1]), axis = "xyz".IndexOf(s[2], StringComparison.Ordinal);
        if (how < 0 || axis < 0) return null;
        float F(int i) => float.Parse(s[i], CultureInfo.InvariantCulture);
        float x = F(3), y = F(4), z = F(5), much = Math.Clamp(F(6), -499, 499);
        // A model's own metres: x to its left, y up, z to its front (KitTown turns the file about).
        return new Vector4(how == 2 ? x : -x, z, y, (how * 3 + axis + 1) * 1000 + 500 + much + (s[0] == "work" ? Work : 0));
    }

    private const int Work = 10000, Stock = 20000; // on top of a code, for the shader below
    private static readonly string[] Goods = { "raw", "supply", "work" };

    /// <summary>Whether a code depends on what the place has, and which case of raw freight or supplies it is: the shader reads both from the copy.</summary>
    internal static (bool Store, int Raw, int Supply) Needs(Vector4 going)
    {
        int code = (int)going.W, n = code % 1000;
        return code < Work ? default : (true, code / 1000 == Stock / 1000 ? n : 0, code / 1000 == Stock / 1000 + 1 ? n : 0);
    }

    private static readonly string[] Hows = { "turn", "swing", "step" };

    // ---- the shader ----------------------------------------------------------------

    private const string Flow = """
        varying vec3 spot;      // on the model, metres
        varying vec3 lies;      // and how the water lies there
        float dot_of(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
        float grain_of(vec2 p){
            vec2 a=floor(p), f=fract(p);
            f=f*f*(3.-2.*f);
            return mix(mix(dot_of(a),dot_of(a+vec2(1,0)),f.x),mix(dot_of(a+vec2(0,1)),dot_of(a+vec2(1)),f.x),f.y);
        }
        """;

    private const string Wet = """
        if(layer>252.5){
            float now=TIME, far=smoothstep(40.,220.,length(VERTEX));
            c=vec4(1.);                                     // no sheet of its own
            vec3 l=normalize(lies);
            float steep=1.-smoothstep(.55,.93,abs(l.y));
            // Down a fall: long streaks, that break up into small ones.
            float aside=abs(l.x)>abs(l.z)?spot.z:spot.x;
            aside+=.07*sin(spot.y*1.7+now*2.3);
            float down=spot.y+now*5.2;
            float streak=.5*grain_of(vec2(aside*3.3,down*.55))+.32*grain_of(vec2(aside*11.,down*.9+7.))+.18*grain_of(vec2(aside*27.,down*2.1));
            // Where it lies flat: swell to and fro, or down the channel.
            vec2 q=spot.xz;
            if(layer<254.5&&layer>253.5) q.y-=now*.9;
            vec2 bend=vec2(grain_of(q*.8+now*.35),grain_of(q*.7-now*.3));
            float wa=grain_of((q+bend*.5)*vec2(3.1,2.3)+now*.5), wb=grain_of((q+bend*.5)*vec2(2.4,3.7)-now*.45);
            vec3 tilt=vec3(wa-.5,0.,wb-.5)*.16*(1.-steep)+vec3(streak-.5,0.,streak-.5)*.35*steep;
            NORMAL=normalize(n+mat3(VIEW_MATRIX)*mat3(MODEL_MATRIX)*tilt*(1.-far*.7));
            if(layer>254.5){
                float churn=grain_of(q*2.6+vec2(now*.7,-now*.9))*.6+grain_of(q*6.3-vec2(now*1.3,now*.8))*.4;
                float white=smoothstep(.26,.66,mix(churn,streak,steep));
                ALBEDO=mix(vec3(.20,.42,.42),tint.rgb,mix(white,.75,far));
                shown=mix(.42+.62*white,1.,far*.5);
                ROUGHNESS=mix(.12,.55,white);
            }else{
                float white=steep*smoothstep(.52,.74,streak);
                ALBEDO=mix(tint.rgb,vec3(.72,.84,.82),white*.8+.05*smoothstep(.3,1.1,wa+wb-.4)*(1.-steep));
                ROUGHNESS=.07+.4*white;
            }
            METALLIC=0.; AO=1.; EMISSION=vec3(0.); SPECULAR=.5;
        }
        """;

    // A corner's own sum: where it turns round, and 1000 for the way of it + 500 + how much.
    private const string Turning = """
        if(CUSTOM2.w>19999.5){
            float good=floor(CUSTOM2.w/1000.)-20., have=good<.5?INSTANCE_CUSTOM.x:good<1.5?INSTANCE_CUSTOM.y:INSTANCE_CUSTOM.w;
            if(mod(CUSTOM2.w,1000.)>have+.5) VERTEX=vec3(0.);  // all its corners in one point: nothing
        }else if(CUSTOM2.w>.5){
            float now=CUSTOM2.w>9999.5?TIME*INSTANCE_CUSTOM.w:TIME;
            float code=mod(floor(CUSTOM2.w/1000.),10.)-1., much=mod(CUSTOM2.w,1000.)-500., way=floor(code/3.);
            int axis=int(code-way*3.+.5);
            vec3 u=axis==0?vec3(-1.,0.,0.):axis==1?vec3(0.,0.,1.):vec3(0.,1.,0.);
            if(way>1.5) VERTEX+=u*mod(now*much*.01,max(CUSTOM2.x,.01));
            else{
                float a=radians(way<.5?mod(now*much,360.):much*sin(now*.11)), s=sin(a), c=cos(a);
                vec3 v=VERTEX-CUSTOM2.xyz;
                VERTEX=CUSTOM2.xyz+v*c+cross(u,v)*s+u*dot(u,v)*(1.-c);
                NORMAL=NORMAL*c+cross(u,NORMAL)*s+u*dot(u,NORMAL)*(1.-c);
            }
        }
        """;

    internal static string Shade(string code, bool turning) => code
        .Replace("// WATER", Flow)
        .Replace("GO", "spot=VERTEX; lies=NORMAL;" + (turning ? Turning : ""))
        .Replace("WET", Wet);
}
