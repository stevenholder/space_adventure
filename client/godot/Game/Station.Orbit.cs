using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private void Lighting()
    {
        var shader = new Shader { Code = Orbit };
        var sky = new Godot.Sky { SkyMaterial = new ShaderMaterial { Shader = shader } };
        AddChild(new WorldEnvironment { Environment = new Godot.Environment {
            BackgroundMode = Godot.Environment.BGMode.Sky, Sky = sky,
            AmbientLightSource = Godot.Environment.AmbientSource.Color,
            AmbientLightColor = new Color("c8dbfa"), AmbientLightEnergy = .46f,
            ReflectedLightSource = Godot.Environment.ReflectionSource.Disabled } });
        AddChild(new DirectionalLight3D {
            RotationDegrees = new(-23,-58,0), LightColor = new Color("ffdda6"),
            LightEnergy = 1.03f, ShadowEnabled = true, DirectionalShadowMaxDistance = 70 });
        void WorkLight(float x,float z,float radius,Color tint,float energy)
        {
            AddChild(new OmniLight3D { Position = new(x,3.72f,z),
                LightColor = tint, LightEnergy = energy, OmniRange = radius, OmniAttenuation = .68f });
        }
        WorkLight(8,6,9,Light,2);
        WorkLight(19,6,9,Light,1.85f);
        WorkLight(31,5,10,new Color("a9ddff"),1.5f);
        WorkLight(32,-12,9,Light,2.6f);
        WorkLight(7,14,8,Light,1.3f);
        WorkLight(2.8f,17,8,new Color("ffcf97"),1.85f);
        WorkLight(10,21,10,new Color("ffe7c6"),1.45f);
        WorkLight(16,18,9,Teal,.8f);
        WorkLight(36,15,9,Light,1.8f);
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
            vec3 center = normalize(vec3(-.47,-1.,.19));
            float limb = dot(d,center)-.119;
            float sun = max(dot(d,normalize(vec3(-.91,.244,-.34))),0.);
            vec3 color = vec3(.012,.028,.071) + .52 * step(.9986,hash(floor(d.xz*953.+d.y*901.)));
            if(limb>0.) {
                vec2 p = (d.xz * (1.1 - sqrt(limb*(limb+.238))))*12.;
                float rock = terrain(p);
                float land = smoothstep(.53,.55,rock);
                vec3 sea = mix(vec3(.018,.17,.36),vec3(.09,.76,.81),smoothstep(.345,.55,rock));
                vec3 dry = mix(vec3(.97,.69,.36),vec3(.23,.32,.18),smoothstep(.54,.73,rock));
                color = mix(sea,dry,land);
                float cloud = terrain(p*1.9+vec2(2.0,1.1)*rock);
                color = mix(color,vec3(.99,.96,.9),smoothstep(.49,.68,cloud));
                color = mix(color,vec3(.43,.76,1.),.68*exp(-limb*9.));
            }
            float dusk = pow(sun, 6.);
            color = mix(color,vec3(.96,.53,.29),.53*dusk*exp(-abs(limb)*6.));
            color += mix(vec3(.35,.66,1.),vec3(1.,.72,.36),dusk) * exp(-abs(limb)*65.);
            color += vec3(1.,.59,.23) * (pow(sun,30.)*.38 + pow(sun,500.)*1.15);
            COLOR = color;
        }
        """;
}
