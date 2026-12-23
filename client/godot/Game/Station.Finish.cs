using Godot;
using System.Collections.Generic;

namespace SpaceAdventure.Game;

public partial class Station
{
    private const string Glazing = """
        shader_type spatial;
        render_mode shadows_disabled, depth_draw_never;
        void fragment() {
            float grazing = pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),3.);
            vec2 edge = min(UV,1.-UV);
            float seal = 1.-smoothstep(.04,.095,min(edge.x,edge.y));
            ALBEDO = vec3(.58,.73,.81);
            METALLIC = .92;
            ROUGHNESS = .27+.15*seal;
            ALPHA = .095+.5*grazing+.17*seal;
        }
        """;

    // A single mipmapped swatch for the entire kit. Red is fine grain, green is
    // a field of directional scratches and blue is a repeating twill weave.
    internal static ImageTexture SurfaceMap()
    {
        const int n = 512;
        byte[] pixels = new byte[n * n * 3];
        var rng = new System.Random(192);
        for (int y = 0; y < n; y++)
        for (int x = 0; x < n; x++)
        {
            int k = (y * n + x) * 3;
            pixels[k] = (byte)rng.Next(256);
            pixels[k + 2] = (byte)(((x + y * 2) & 7) * 32);
        }
        for (int i = 0; i < 720; i++)
        {
            float x = rng.Next(n), y = rng.Next(n);
            float angle = rng.NextSingle() * Mathf.Pi;
            int length = rng.Next(3, i < 70 ? 135 : 22);
            for (int j = 0; j < length; j++)
            {
                int k = (((int)y & (n-1)) * n + ((int)x & (n-1))) * 3;
                pixels[k+1] = (byte)(rng.Next(96,256) * Mathf.Sin(Mathf.Pi*j/length));
                x += Mathf.Cos(angle);
                y += Mathf.Sin(angle);
            }
        }
        using var image = Image.CreateFromData(n, n, false, Image.Format.Rgb8, pixels);
        image.GenerateMipmaps();
        return ImageTexture.CreateFromImage(image);
    }

    private void FinishLounge()
    {
        var shader = new Shader { Code = FinishCode };
        var tile = SurfaceMap();
        var finishes = new Dictionary<(string, bool), ShaderMaterial>();
        foreach (var (part, root) in modules)
        foreach (var mesh in AssetRegistry.Descendants<MeshInstance3D>(root))
        for (int i = 0; i < mesh.Mesh.GetSurfaceCount(); i++)
        {
            if (mesh.GetActiveMaterial(i) is not BaseMaterial3D original ||
                original.EmissionEnabled || part == "foliage") continue;
            string name = original.ResourceName;
            bool deck = part == "deck";
            if (!finishes.TryGetValue((name, deck), out var finish))
            {
                finish = new ShaderMaterial { Shader = shader };
                finish.SetShaderParameter("swatch", tile);
                finish.SetShaderParameter("paint", original.AlbedoColor);
                finish.SetShaderParameter("metal", original.Metallic);
                finish.SetShaderParameter("rough", original.Roughness);
                finish.SetShaderParameter("deck", deck);
                finish.SetShaderParameter("fabric", name is "Saddle cloth" or "Burnt leather");
                finishes.Add((name, deck), finish);
            }
            mesh.SetSurfaceOverrideMaterial(i, finish);
        }
        GD.Print($"Station: {finishes.Count} surface finishes");
    }

    internal const string FinishCode = """
        shader_type spatial;
        uniform sampler2D swatch : repeat_enable, filter_linear_mipmap_anisotropic;
        uniform vec4 paint : source_color;
        uniform float metal;
        uniform float rough;
        uniform bool fabric;
        uniform bool deck;
        uniform bool port_floor;
        uniform bool exterior;
        uniform bool enamel;
        uniform bool tarmac;
        varying vec3 world;
        varying vec3 axis;
        void vertex() {
            world = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
            if (port_floor) {
                world = normalize(world)*(150.+VERTEX.y);
                VERTEX = (inverse(MODEL_MATRIX)*vec4(world,1.)).xyz;
            }
            axis = abs(MODEL_NORMAL_MATRIX * NORMAL);
        }

        float shadow_box(vec2 p, vec2 center, vec2 radius) {
            vec2 delta = max(abs(p-center)-radius,vec2(0.));
            return exp(-length(delta)*4.);
        }

        void fragment() {
            // Lock the grain to the deck instead of repeating it on every panel.
            vec2 p = axis.y > max(axis.x,axis.z) ? world.xz :
                     (axis.x > axis.z ? world.zy : world.xy);
            vec3 fine = texture(swatch,p*.68).rgb;
            float mottle = texture(swatch,p*.028).r*.55 + texture(swatch,p*.009).r*.45;
            float dust = texture(swatch,p*.135).r;
            float grit = fine.r-.5;
            float arc = texture(swatch,mat2(vec2(.72,.67),vec2(-.67,.72))*p*.29).g;
            // glTF flips Blender's vertical texture coordinate on export.
            vec2 sides = min(vec2(UV.x,1.-UV.y),vec2(UV2.x,1.-UV2.y));
            float dist = max(0.,min(sides.x,sides.y));
            float edge = 1.-smoothstep(.0,.026,dist);
            float fleck = smoothstep(.64,.81,.43*dust+.28*fine.r+.29*mottle);
            float wear = clamp(fleck*(.09+1.2*edge)+max(arc,fine.g)*(.24+.35*edge),0.,1.);
            float contact = .78+.22*smoothstep(0.,.32,world.y);
            vec3 base = paint.rgb;
            float shine = rough;
            float metallic = metal;
            if (deck) {
                float shade = max(shadow_box(p,vec2(1.,18.),vec2(.53,5.55)),
                                  shadow_box(p,vec2(5.,23.),vec2(2.67,.55)));
                shade = max(shade,shadow_box(p,vec2(14.,23.),vec2(2.67,.55)));
                shade = max(shade,shadow_box(p,vec2(10.,12.),vec2(10.,.23)) *
                                         smoothstep(1.1,1.65,abs(p.x-8.)));
                if (p.y > 12. && p.x > 20.) {
                    shade = max(shade,shadow_box(p,vec2(26.,23.),vec2(2.67,.55)));
                    shade = max(shade,shadow_box(p,vec2(35.,23.),vec2(2.67,.55)));
                    shade = max(shade,shadow_box(p,vec2(27.46,14.16),vec2(1.23,.51)));
                    shade = max(shade,shadow_box(vec2(p.x,abs(p.y-18.)),vec2(38.54,1.62),vec2(.37)));
                    shade = max(shade,shadow_box(p,vec2(32.42,21.91),vec2(.32,.21)));
                    shade = max(shade,shadow_box(p,vec2(31.54,13.35),vec2(.32,.21)));
                } else if (p.y < 12. && p.x >= 26.) {
                    shade = max(shade,shadow_box(p,vec2(32.,-1.75),vec2(5.84,.4)));
                    shade = max(shade,shadow_box(p,vec2(39.,6.),vec2(.69,3.2)));
                    if (p.y < 0.) shade = max(shade,smoothstep(4.94,5.75,abs(p.x-32.)));
                } else if (p.y < 12. && p.x >= 14.) {
                    shade = max(shade,shadow_box(p,vec2(20.,3.8),vec2(2.63,.8)));
                    shade = max(shade,shadow_box(p,vec2(20.,11.16),vec2(4.55,.57)));
                } else if (p.y < 12.) {
                    shade = max(shade,shadow_box(p,vec2(8.,3.8),vec2(2.47,.95)));
                    shade = max(shade,shadow_box(p,vec2(1.2,6.27),vec2(.53,1.39)));
                    shade = max(shade,shadow_box(p,vec2(3.4,10.91),vec2(1.39,.53)));
                    shade = max(shade,shadow_box(p,vec2(12.2,10.),vec2(1.2,.54)));
                    shade = max(shade,shadow_box(p,vec2(2.24,3.31),vec2(.42)));
                    shade = max(shade,shadow_box(vec2(abs(p.x-7.),p.y),vec2(5.,1.06),vec2(1.5,.6)));
                }
                contact = 1.-.44*shade;
                float path = 1.-smoothstep(.18,1.45,abs(p.x-8.));
                shine = .395-.09*path;
                metallic = .29;
                base *= vec3(1.23,1.21,1.18);
                wear += path*(arc*.67+.04*dust);
                // Short pools from the recessed reading strips at the foot of each seat.
                float side = shadow_box(p,vec2(1.57,18.),vec2(.0,2.35));
                float front = max(shadow_box(p,vec2(5.,22.43),vec2(2.35,.0)),
                                  shadow_box(p,vec2(14.,22.43),vec2(2.35,.0)));
                vec2 bulb = .5+.5*cos(6.283185*p);
                EMISSION = vec3(.17,.122,.066)*(side*bulb.y+front*bulb.x);
            }
            if (exterior) {
                float h = length(world)-150.;
                float foot = 1.-smoothstep(.0,.67,h);
                contact = 1.-.36*foot;
                // Long rain deposits on vertical enamel, short chips at joints.
                if(enamel) {
                    float runoff = texture(swatch,p*vec2(.123,.0035)).r;
                    float rust = smoothstep(.64,.88,.53*runoff+.3*dust+.17*fine.r);
                    float nicks = smoothstep(.69,.85,.57*fine.r+.43*dust);
                    float stain = clamp(rust*(1.-axis.y)*.39+nicks*(.1+edge)+foot*.23,0.,1.);
                    base = mix(base,vec3(.19,.065,.023),stain);
                    wear += .16*edge;
                    shine += .2;
                    base *= .86;
                }
                if(port_floor) {
                    // Rotate into the landing lane. Twin tyre marks, patched
                    // slabs and inset drain shadows follow the dock grid.
                    vec2 lane = vec2(2.*p.x+p.y,2.*p.y-p.x)*.4472136;
                    float track = abs(abs(lane.x)-1.47+.13*sin(lane.y*.77));
                    float rubber = 1.-smoothstep(.09,.27,track+.1*grit);
                    float drain = 1.-smoothstep(.11,.38,abs(abs(lane.x)-3.66));
                    float stain = smoothstep(.52,.77,.46*dust+.29*mottle+.25*fine.r);
                    contact = .93-.21*drain-.15*rubber;
                    wear *= .54;
                    metallic = min(metallic,.08);
                    if(tarmac) {
                        shine = .71+.12*stain-.12*rubber;
                        base *= (.81+.32*mottle-.28*stain);
                        base += vec3(.044,.027,.014)*dust;
                    }
                }
            }
            if (fabric) {
                float weave = texture(swatch,p*1.63).b;
                base *= .88+.16*weave-.07*edge;
                // Seat backs shade the join to the lower cushion.
                if (!exterior) base *= .76+.24*smoothstep(.0,.15,abs(world.y-.6));
                base += vec3(.095,.058,.03)*mottle;
                shine = .84;
                wear = .0;
            } else {
                // Dark dirt collects between plates. Sparse chips expose the substrate.
                base *= 1.-edge*(.055+.21*dust);
                base = mix(base,vec3(.47,.43,.38),min(1.,wear)*.8);
                metallic = mix(metallic,.68,clamp(wear,0.,1.));
            }
            ALBEDO = base*contact*(1.+.135*(mottle-.5)+.085*grit+.065*(dust-.5));
            ROUGHNESS = clamp(shine+.23*(mottle-.5)+.085*grit+.19*wear,.27,.95);
            METALLIC = metallic;
            vec2 slope = vec2(dFdx(dust+.3*grit),dFdy(dust+.3*grit));
            NORMAL = normalize(NORMAL + vec3(slope*(exterior ? .105 : .042),0.));
        }
        """;
}
