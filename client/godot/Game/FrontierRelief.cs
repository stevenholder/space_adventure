// The picture under the frontier's map: the ground of a world file as six sheets,
// painted once off the frame's thread, and the shader that lays them out round any
// point (client/shared/Core/GlobeView.cs has the same sums).

using System;
using System.Threading.Tasks;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal static class FrontierRelief
{
    internal const int Side = 1024; // texels along a face: 7.7 m each

    private const string Code = """
        shader_type canvas_item;
        uniform sampler2DArray sheets : source_color, filter_linear_mipmap, repeat_disable;
        uniform vec3 middle; uniform vec3 east; uniform vec3 north;
        uniform vec2 size;              // of this rectangle, in the map's units
        uniform float metres;           // for each of them
        uniform float east_is;          // 1 on the right, -1 on the left
        uniform float radius;
        uniform float edge;             // radians
        uniform vec4 beyond : source_color;
        void fragment(){
            vec2 at=(UV-.5)*size*vec2(east_is,-1.)*metres;
            float far=length(at), a=far/radius;
            vec2 way=far<.001?vec2(0.,1.):at/far;
            vec3 d=middle*cos(a)+(east*way.x+north*way.y)*sin(a);
            vec3 s=abs(d);
            float face; vec2 q;
            if(s.x>=s.y&&s.x>=s.z){ face=d.x>0.?0.:1.; q=d.yz/s.x; }
            else if(s.y>=s.z){ face=d.y>0.?2.:3.; q=d.xz/s.y; }
            else { face=d.z>0.?4.:5.; q=d.xy/s.z; }
            // How fine: from the scale, not from neighbours, which are of another sheet at an edge.
            float lod=max(0.,log2(metres*float(textureSize(sheets,0).x)/(radius*1.5708)));
            vec3 c=textureLod(sheets,vec3(q*.5+.5,face),lod).rgb;
            c*=1.-.45*smoothstep(1.45,edge,a);     // the far side lies darker
            float px=metres/radius;
            COLOR=vec4(mix(c,beyond.rgb,smoothstep(edge-px,edge+px,a)),1.);
        }
        """;

    internal static ShaderMaterial Material() => new() { Shader = new Shader { Code = Code } };

    internal static void Turn(ShaderMaterial m, in GlobeView view, double metres, Vector2 size, int eastIs)
    {
        m.SetShaderParameter("middle", Frame.ToGodot(view.Middle));
        m.SetShaderParameter("east", Frame.ToGodot(view.East));
        m.SetShaderParameter("north", Frame.ToGodot(view.North));
        m.SetShaderParameter("radius", (float)view.Radius);
        m.SetShaderParameter("metres", (float)metres);
        m.SetShaderParameter("east_is", (float)eastIs);
        m.SetShaderParameter("size", size);
        m.SetShaderParameter("edge", (float)GlobeView.Edge);
    }

    /// <summary>The six sheets. Slow: a second or two, on other threads.</summary>
    internal static Task<Image[]> Paint(WorldPack pack) => Task.Run(() =>
    {
        var sheets = new Image[Face.Count];
        Parallel.For(0, Face.Count, new ParallelOptions { MaxDegreeOfParallelism = 3 }, face => sheets[face] = Sheet(pack, face));
        return sheets;
    });

    internal static Texture2DArray Bind(Image[] sheets)
    {
        var all = new Texture2DArray();
        all.CreateFromImages(new Godot.Collections.Array<Image>(sheets));
        return all;
    }

    private static readonly Vector3 Grass = new(.50f, .46f, .29f), Lush = new(.27f, .38f, .24f), Rust = new(.55f, .31f, .20f),
        Stone = new(.52f, .49f, .45f), Snow = new(.86f, .89f, .92f), Deep = new(.06f, .22f, .32f), Shoal = new(.19f, .43f, .50f);

    private static Image Sheet(WorldPack pack, int face)
    {
        const int n = Side, w = n + 2;
        double Coord(int i) => (i - .5) / n * 2 - 1; // texel centres, one more on each side for the slope
        double datum = pack.Ground.Datum;
        var spot = new Vector3[w * w];
        for (int r = 0; r < w; r++)
        for (int c = 0; c < w; c++)
        {
            Vec3 d = TerrainField.DirOf(face, Coord(c), Coord(r));
            spot[r * w + c] = Frame.ToGodot(d * pack.Ground.Sample(d));
        }
        var rgb = new byte[n * n * 3];
        for (int r = 0; r < n; r++)
        for (int c = 0; c < n; c++)
        {
            int i = (r + 1) * w + c + 1;
            Vec3 d = TerrainField.DirOf(face, Coord(c + 1), Coord(r + 1));
            Vector3 up = Frame.ToGodot(d), at = spot[i];
            float high = at.Length() - (float)datum;
            Vector3 lie = (spot[i + 1] - spot[i - 1]).Cross(spot[i + w] - spot[i - w]).Normalized();
            if (lie.Dot(up) < 0) lie = -lie;
            var view = new GlobeView(d, datum); // the light comes from the map's upper left everywhere
            Vector3 light = (Frame.ToGodot(view.North - view.East) * .5f + up * .75f).Normalized();
            float shade = lie.Dot(light) / up.Dot(light), slope = 1 - lie.Dot(up);
            (float wet, float red, float cold) = pack.Cover(d);

            Vector3 ink = Grass.Lerp(Lush, Mathf.SmoothStep(.3f, .8f, wet)).Lerp(Rust, Mathf.SmoothStep(.3f, .8f, red) * .85f);
            ink = ink.Lerp(Stone, Mathf.Clamp(Mathf.SmoothStep(.04f, .2f, slope) * .7f + Mathf.SmoothStep(170, 330, high) * .6f, 0, .85f));
            ink = ink.Lerp(Snow, Mathf.Max(Mathf.SmoothStep(.6f, .95f, cold), Mathf.SmoothStep(130, 215, high + 110 * cold)));
            ink *= Mathf.Clamp(.25f + .75f * shade, .35f, 1.35f);
            double sea = pack.Ground.WaterAt(d);
            float deep = sea == 0 ? 0 : (float)sea - at.Length();
            if (deep > 0) ink = Shoal.Lerp(Deep, Mathf.SmoothStep(0, 9, deep));
            else ink *= .86f; // roads and marks stand out over it
            int o = (r * n + c) * 3;
            for (int k = 0; k < 3; k++) rgb[o + k] = (byte)(Mathf.Clamp(ink[k], 0, 1) * 255);
        }
        var sheet = Image.CreateFromData(n, n, false, Image.Format.Rgb8, rgb);
        sheet.GenerateMipmaps();
        return sheet;
    }
}
