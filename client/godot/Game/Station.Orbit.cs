using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private void Lighting()
    {
        var shader = Look.Shader(Orbit);
        var sky = new Godot.Sky { SkyMaterial = new ShaderMaterial { Shader = shader } };
        AddChild(new WorldEnvironment { Environment = new Godot.Environment {
            BackgroundMode = Godot.Environment.BGMode.Sky, Sky = sky,
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("d5dded"), AmbientLightEnergy = .49f,
            FogEnabled = true, FogLightColor = new Color("c0cbd5"),
            FogDensity = .006f, FogLightEnergy = .65f, FogSkyAffect = 0f,
            FogSunScatter = .24f,
            GlowEnabled = true, GlowIntensity = .38f, GlowBloom = .018f,
            GlowHdrThreshold = .82f, GlowBlendMode = Godot.Environment.GlowBlendModeEnum.Softlight,
            ReflectedLightSource = Godot.Environment.ReflectionSource.Disabled } });
        // Capture the interior once. Box projection keeps the overhead bars and
        // windows aligned with the lounge rather than reflecting the bare sky.
        AddChild(new ReflectionProbe {
            Position = new(10,2.5f,18), Size = new(20.4f,5.5f,12.5f),
            OriginOffset = new(-3,0,0), BoxProjection = true, Intensity = 1.05f,
            AmbientMode = ReflectionProbe.AmbientModeEnum.Environment,
            CullMask = 1, // Keep the glass out of its own reflection.
            EnableShadows = true, UpdateMode = ReflectionProbe.UpdateModeEnum.Once });
        var sun = new DirectionalLight3D {
            RotationDegrees = new(-18,-67,0), LightColor = new Color("ffd49e"),
            LightEnergy = .59f, LightSpecular = .39f, ShadowEnabled = true,
            ShadowBlur = 2.8f, DirectionalShadowMaxDistance = 44 };
        Look.Sun(sun);
        AddChild(sun);
        void WorkLight(float x,float z,float radius,Color tint,float energy)
        {
            AddChild(new OmniLight3D { Position = new(x,3.72f,z),
                LightColor = tint, LightEnergy = energy, OmniRange = radius, OmniAttenuation = .54f,
                LightSpecular = .38f, LightCullMask = 1 });
        }
        WorkLight(8,6,9,new Color("ffd3a0"),1.64f);
        WorkLight(2.6f,5,7,new Color("a3d8ff"),1.38f);
        WorkLight(11.5f,3,6,new Color("ffcf97"),1.15f);
        WorkLight(19,6,9,new Color("ffdbad"),2.07f);
        WorkLight(23.8f,5,7,new Color("ffc68d"),1.39f);
        WorkLight(20,9,8,new Color("bddfff"),1.57f);
        WorkLight(18,2,6,Light,1.19f);
        WorkLight(31,5,10,new Color("a9ddff"),1.5f);
        WorkLight(32,-12,9,Light,1.54f);
        WorkLight(32,-5.5f,8,new Color("b8daff"),1.22f);
        foreach (float x in new[] { 28.1f, 35.9f })
            WorkLight(x,-7.4f,8,new Color("ffd4a3"),1.93f);
        WorkLight(28.7f,1.6f,7,new Color("ffcf93"),1.75f);
        WorkLight(35.4f,1.6f,7,new Color("ffcf93"),1.75f);
        WorkLight(37,6.7f,6,Light,1.62f);
        WorkLight(33,10,7,new Color("ffdab3"),1.24f);
        WorkLight(7,14,8,new Color("ffd5a6"),.92f);
        WorkLight(2.8f,17,8,new Color("ffdbb4"),1.23f);
        WorkLight(4,21,7,new Color("b3ddff"),1.07f);
        // Warm floor bounce under the glazing fills the ceiling and the seat fronts.
        AddChild(new OmniLight3D { Position = new(3.6f, .69f, 15.6f),
            LightColor = new Color("ffc07c"), LightEnergy = .49f, LightCullMask = 1,
            OmniRange = 8, OmniAttenuation = .39f, LightSpecular = .09f });
        WorkLight(10,21,10,new Color("ffe7c6"),1.18f);
        WorkLight(16,18,9,new Color("c1f1ec"),1.23f);
        WorkLight(36,15,9,Light,1.8f);
        WorkLight(26,16,9,new Color("ffdeb2"),1.62f);
        WorkLight(28,21,9,new Color("aedfff"),1.36f);
        WorkLight(34,21,8,new Color("ffc48f"),1.82f);
        WorkLight(38,18,6,new Color("a7f4f3"),.92f);
        WorkLight(42,18,5,Light,1.61f);
    }

    // Procedural orbital panorama. No reference image or external texture imports.
    private const string Orbit = """
        shader_type sky;
        float hash(vec2 p) {
            vec3 q = fract(p.xyx * vec3(.1031,.1030,.0973));
            q += dot(q, q.yzx + 33.33);
            return fract((q.x + q.y) * q.z);
        }
        float noise2d(vec2 v) {
            vec2 p = floor(v), f = fract(v);
            f = f*f*(3.0-2.0*f);
            return mix(mix(hash(p),hash(p+vec2(1,0)),f.x),
                       mix(hash(p+vec2(0,1)),hash(p+vec2(1)),f.x), f.y);
        }
        float terrain(vec2 p) {
            float value = 0.0;
            float amplitude = .51;
            for (int i=0;i<7;i++) {
                value += amplitude * noise2d(p);
                p = mat2(vec2(1.65,1.21),vec2(-1.21,1.65))*p + 3.7;
                amplitude *= .5;
            }
            return value;
        }
        void sky() {
            vec3 d = EYEDIR;
            vec3 center = normalize(vec3(-.41,-1.,.12));
            float limb = dot(d,center)-.119;
            float sun = max(dot(d,normalize(vec3(-.91,.223,-.39))),0.);
            vec3 color = vec3(.012,.028,.071) + .52 * step(.9986,hash(floor(d.xz*953.+d.y*901.)));
            if(limb>0.) {
                // Project onto the tangent plane of the planet instead of stretching
                // continents vertically at the limb. Upper clouds drift above the ground.
                vec3 east = normalize(cross(center,vec3(0.,0.,1.)));
                vec2 p = vec2(dot(d,east),dot(d,cross(east,center))) *
                         (limb+.119-sqrt(limb*(limb+.238)))*143. + vec2(2.7,1.4);
                float rock = terrain(p + .46*vec2(terrain(p*1.7),terrain(p*1.7-4.)));
                float land = smoothstep(.578,.591,rock);
                vec3 sea = mix(vec3(.017,.145,.27),vec3(.09,.62,.68),smoothstep(.395,.586,rock));
                vec3 dry = mix(vec3(.96,.70,.41),vec3(.25,.33,.23),smoothstep(.583,.715,rock));
                float ridge = abs(terrain(p*5.)-.5);
                dry *= .78 + 1.12*ridge;
                color = mix(sea,dry,land);
                vec2 wind = p*vec2(1.7,2.5)+vec2(1.8,.7)*rock;
                wind += .83*terrain(wind*1.6);
                float cloud = terrain(wind);
                float shadow = terrain(wind+vec2(.061,-.044));
                color *= 1.-.29*smoothstep(.53,.73,shadow);
                color = mix(color,vec3(.97,.94,.90),smoothstep(.54,.72,cloud));
                float high = terrain(p*vec2(1.24,6.1)+rock*2.3);
                color = mix(color,vec3(.91,.95,1.),.36*smoothstep(.49,.67,high));
                color = mix(color,vec3(.53,.74,.91),.70*exp(-limb*7.2));
            }
            float dusk = pow(sun, 6.);
            color = mix(color,vec3(.98,.61,.36),.48*dusk*exp(-abs(limb)*7.5));
            color += mix(vec3(.35,.66,1.),vec3(1.,.72,.36),dusk) * exp(-abs(limb)*48.);
            color += vec3(1.,.67,.34) * (pow(sun,20.)*.29 + pow(sun,210.)*.54);
            color += vec3(1.,.89,.69)*smoothstep(.99945,.99965,sun);
            COLOR = color;
        }
        """;
}
