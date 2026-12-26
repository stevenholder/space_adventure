// How the planets beside Haven look (docs/WORLDS.md): the land by height, slope
// and the ground around its cities, the sea, the sky, and what grows. All of it
// is dressing: the ground one walks on is the terrain the server sends.

using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal static class WorldLook
{
    private static readonly StringName SunWay = "sun_way"; // set in every frame
    private static readonly NodePath LandPath = "Land";

    /// <summary>The colours of one planet. City is how far out its streets reach; Sea 0 for a dry one. Quay is the
    /// angle of its launch yard, 0 for none, Road and End those of the haul road, East and North where a street meets it
    /// (tools/gen_worlds.py).</summary>
    private sealed record Kind(string Low, string High, string Rock, string Vein, string Yard, string Shore,
        string Zenith, string Haze, string Fog, float FogDensity, float City, float Sea, string Deep, string Shoal,
        string Plant, string Bloom, float Tall, int Plants, float Quay = 0, float Road = 0, float End = 0, float East = 0, float North = 0);

    private static readonly Dictionary<string, Kind> Kinds = new()
    {
        ["tidemark"] = new("4d6a35", "8b8a45", "3f444b", "23272d", "74767a", "8f8a76", "2a5f9e", "b9d2df", "9dbfd2", .0017f, 205, 1498.8f, "0b3f63", "2f98a0",
            "7f8f3a", "e0c04a", .5f, 7000, 343, 280, 356, 240, -30),
        ["cinderbank"] = new("a8623c", "c98c4e", "7a3626", "3c2a2b", "8a6b55", "a8623c", "2f6db0", "ecc9a2", "d9ab84", .0015f, 205, 0, "", "",
            "a99a4a", "c8402a", .55f, 4200, 278, 107, 299, 96, -222),
        ["ilex"] = new("33602b", "6f8f3b", "5b5a55", "39433c", "a39a80", "b5a67c", "2b74a6", "cfe6d2", "a9cfc0", .0016f, 212, 1498.8f, "0f5a5c", "4fc0ad",
            "3f86b8", "f2efdc", .75f, 9000),
        ["conflict"] = new("6d6a48", "9a7f56", "514c57", "2d2a35", "6f675f", "6d6a48", "3b4f8f", "d8c3c9", "b7a6b8", .0014f, 96, 0, "", "",
            "8a8650", "9d5fc0", .5f, 6000),
        ["frontier"] = new("9a8455", "7d7445", "5c5a58", "3a3836", "6f5f4a", "7d7258", "3a78bd", "cfe2ee", "b4cbdd", .00036f, 0, 0, "", "",
            "8a8650", "9d5fc0", 0, 0), // its land is Land.cs
    };

    /// <summary>Its sea and land from far away.</summary>
    internal static (string sea, string land) Globe(string id) => id switch
    {
        "tidemark" => ("164a7c", "5b6a44"),
        "cinderbank" => ("8f4a2c", "c08250"),
        "ilex" => ("1d6f6a", "3f6f31"),
        "conflict" => ("5b5148", "8f7a63"),
        "frontier" => ("1f5a70", "8a7a4c"),
        _ => ("1c5f7d", "5d7038"),
    };

    internal static bool Wet(string id) => !Kinds.TryGetValue(id, out Kind k) || k.Sea > 0;

    private const string Land = """
        shader_type spatial;
        varying vec3 spot;
        varying float slope;
        uniform vec3 low : source_color;
        uniform vec3 high : source_color;
        uniform vec3 rock : source_color;
        uniform vec3 vein : source_color;
        uniform vec3 yard : source_color;
        uniform vec3 shore : source_color;
        uniform float datum = 1500.;
        uniform float city = 200.;
        uniform float sea = 0.;
        uniform vec3 sites[3];
        // GRAIN
        void vertex(){ spot=VERTEX; slope=1.-dot(normalize(spot),NORMAL); }
        void fragment(){
            vec3 u=normalize(spot);
            float y=length(spot)-datum;
            float broad=field3(spot*.017), mottling=field3(spot*.31), fleck=grain3(spot*7.);
            vec3 c=mix(low,high,smoothstep(.36,.66,broad*.72+mottling*.28));
            c*=.74+.5*mottling;
            float strata=fract(y*.115+.6*broad+.12*mottling);
            vec3 stone=mix(rock,vein,smoothstep(.0,.12,strata)*(1.-smoothstep(.3,.42,strata))*.75);
            stone*=.62+.62*field3(spot*vec3(.7,.7,.7)+strata);
            c=mix(c,stone,smoothstep(.07,.2,slope+.09*(mottling-.5)));
            if(sea>0.) {
                float beach=1.-smoothstep(-.6,1.6,y+1.2*(mottling-.5));
                c=mix(c,shore*(.7+.5*fleck),beach);
                c*=1.-.35*(1.-smoothstep(-1.7,-.9,y));
            }
            // Around the buildings the ground is trodden and paved, and thins out into the land.
            float d=1e5;
            for(int i=0;i<3;i++) d=min(d,distance(u,sites[i])*datum);
            float trodden=1.-smoothstep(city-26.,city+22.,d+34.*(broad-.5)+14.*(mottling-.5));
            float slabs=smoothstep(.42,.6,field3(spot*.09));
            c=mix(c,yard*(.42+.5*mottling+.34*field3(spot*1.7)+.2*fleck),trodden*mix(.58,.92,slabs));
            ALBEDO=c*(.8+.28*fleck);
            NORMAL=normalize(NORMAL+vec3(dFdx(fleck),dFdy(fleck),0.)*.14);
            ROUGHNESS=.93;
            SPECULAR=.2;
        }
        """;

    private static ShaderMaterial _sky, _sea; // of the planet drawn last: the sun moves in them

    private const string HavenSun = "vec3(.64,.61,.51)";

    internal static IEnumerable<int> Install(string id, MeshInstance3D planet, TerrainField ground, Godot.Environment env,
        DirectionalLight3D sun, uint seed, Defs defs, PlaceDef place, AssetRegistry assets)
    {
        Kind k = Kinds.GetValueOrDefault(id) ?? Kinds["conflict"];
        Air(k, env, sun);

        Vector3[] sites = Sites(defs);
        var land = new ShaderMaterial { Shader = Look.Shader(Land.Replace("// GRAIN", SolarSystem.Grain)) };
        foreach (var (name, tint) in new[] { ("low", k.Low), ("high", k.High), ("rock", k.Rock), ("vein", k.Vein), ("yard", k.Yard), ("shore", k.Shore) })
            land.SetShaderParameter(name, new Color(tint));
        land.SetShaderParameter("datum", ground.Datum);
        land.SetShaderParameter("city", k.City);
        land.SetShaderParameter("sea", k.Sea);
        land.SetShaderParameter("sites", new[] { sites[0], sites[1 % sites.Length], sites[2 % sites.Length] });
        planet.MaterialOverride = land;

        // Its name is how Boot knows that the planet is dressed.
        var water = new MeshInstance3D { Name = "TidalFlats", CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
        _sea = null;
        if (k.Sea > 0)
        {
            water.Mesh = new SphereMesh { Radius = k.Sea, Height = k.Sea * 2, RadialSegments = 512, Rings = 256 };
            water.MaterialOverride = _sea = HavenCoast.Paint(HavenCoast.Tide.Replace(HavenSun, "sun_way")
                .Replace("uniform bool harbour=false;", "uniform bool harbour=false;\nuniform vec3 sun_way=vec3(0.,1.,0.);\nuniform vec3 deep : source_color;\nuniform vec3 shoal : source_color;")
                .Replace("mix(vec3(.085,.56,.5),vec3(.013,.24,.36),", "mix(shoal,deep,"));
            _sea.SetShaderParameter("deep", new Color(k.Deep));
            _sea.SetShaderParameter("shoal", new Color(k.Shoal));
        }
        planet.AddChild(water);
        CityKit.Signs(planet, ground, defs, place);
        yield return 60;
        foreach (int step in Grow(k, planet, ground, seed, sites)) yield return step;
    }

    private const string BroadSky = """
        shader_type sky;
        // NOISE
        uniform float air = 1.;
        uniform sampler2D stars : source_color, filter_linear, repeat_enable, hint_default_black;
        uniform vec3 sun_way = vec3(0.,1.,0.);
        uniform vec3 zenith : source_color;
        uniform vec3 haze : source_color;
        mat2 turn(float a){ return mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a))); }
        float heap(vec2 p){
            float s=0., a=.5;
            for(int i=0;i<6;i++){ s+=a*grain(p); p=turn(.63)*p*2.07+3.7; a*=.5; }
            return s;
        }
        // How much cloud stands at p of the cloud plane.
        float thick(vec2 p){
            vec2 q=p*.62;
            q+=.55*vec2(heap(p*.9+9.),heap(p*.9-5.));
            float big=grain(p*.23+2.)*.5+grain(p*.41)*.5;
            return heap(q)+.34*(big-.5);
        }
        void sky() {
            vec3 up=normalize(POSITION+vec3(0,.001,0));
            vec3 ray=EYEDIR;
            float rise=dot(ray,up), h=max(rise,0.);
            float sun=max(dot(ray,sun_way),0.);
            vec3 c=mix(haze,zenith,1.-exp(-3.4*h));
            c=mix(c,zenith*.76,smoothstep(.45,1.,h));
            c+=vec3(1.,.86,.62)*(.20*pow(sun,6.)*(1.-.5*h)+.35*pow(sun,60.));
            vec2 p=cloud_plane(ray/(h+.11),up);
            float n=thick(p);
            float cover=smoothstep(.50,.66,n)*smoothstep(.015,.16,rise);
            // Darker where there is more of it between here and the sun.
            vec2 to=cloud_plane(sun_way,up);
            float shade=clamp((thick(p+normalize(to+1e-4)*.16)-n)*3.6+.45+.9*(n-.58),0.,1.);
            vec3 cloud=mix(vec3(1.,.985,.95),vec3(.60,.68,.78),shade);
            cloud+=vec3(.35,.28,.16)*pow(sun,8.)*(1.-shade);
            cloud=mix(haze*1.02,cloud,smoothstep(.0,.3,rise));
            c=mix(c,cloud,cover*.94);
            c+=vec3(1.,.93,.78)*smoothstep(.99955,.9997,sun)*(1.-cover);
            c=mix(haze*.93,c,smoothstep(-.05,.05,rise));
            COLOR=air<1. ? mix(1.44*texture(stars,SKY_COORDS).rgb,c,air) : c;
        }
        """;

    /// <summary>The sky and the light over a planet whose land is a Land.</summary>
    internal static void Over(string id, Godot.Environment env, DirectionalLight3D sun)
    {
        _sea = null;
        Kind k = Kinds.GetValueOrDefault(id) ?? Kinds["frontier"];
        Air(k, env, sun);
        Variant stars = _sky.GetShaderParameter("stars");
        _sky = HavenCoast.Paint(BroadSky);
        _sky.SetShaderParameter("stars", stars);
        _sky.SetShaderParameter("zenith", new Color(k.Zenith));
        _sky.SetShaderParameter("haze", new Color(k.Haze));
        env.Sky.SkyMaterial = _sky;
        env.BackgroundEnergyMultiplier = 1;
        env.AmbientLightColor = new Color("a9c4e4");
        env.AmbientLightEnergy = Look.Forward ? .72f : .4f;
        env.FogAerialPerspective = .35f;
        env.FogSunScatter = .12f;
        sun.LightColor = new Color("fff0d8");
        sun.DirectionalShadowMaxDistance = 220;
        if (!Look.Forward) return;
        env.TonemapMode = Godot.Environment.ToneMapper.Aces;
        env.TonemapExposure = .92f;
        env.TonemapWhite = 5;
        env.SsaoEnabled = true;
        env.SsaoRadius = 1.6f;
        env.SsaoIntensity = 1.6f;
    }

    private static void Air(Kind k, Godot.Environment env, DirectionalLight3D sun)
    {
        // Haven's coast sets up the light, the exposure and the shadows. Only then is it another planet.
        HavenCoast.Weather(env, sun);
        _sky = HavenCoast.Paint(HavenCoast.Atmosphere.Replace(HavenSun, "sun_way").Replace("uniform float air = 1.;",
                "uniform float air = 1.;\nuniform vec3 sun_way = vec3(0.,1.,0.);\nuniform vec3 zenith : source_color;\nuniform vec3 haze : source_color;")
            .Replace("mix(vec3(.71,.85,.94),vec3(.045,.255,.59),pow(h,.39))", "mix(haze,zenith,pow(h,.39))")
            .Replace("mix(vec3(.46,.64,.76),c,", "mix(haze*.82,c,"));
        _sky.SetShaderParameter("zenith", new Color(k.Zenith));
        _sky.SetShaderParameter("haze", new Color(k.Haze));
        if (env.Sky?.SkyMaterial is ShaderMaterial old && old.GetShaderParameter("stars").AsGodotObject() is Texture2D stars) _sky.SetShaderParameter("stars", stars);
        env.Sky = new Godot.Sky { SkyMaterial = _sky, RadianceSize = Godot.Sky.RadianceSizeEnum.Size64 };
        env.FogLightColor = new Color(k.Fog);
        env.FogDensity = k.FogDensity;
    }

    /// <summary>Where its cities and outposts are.</summary>
    internal static Vector3[] Sites(Defs defs)
    {
        Vector3[] at = (defs?.Security ?? new()).Where(s => s.Dir is { Length: 3 })
            .Select(s => Frame.ToGodot(new Vec3(s.Dir[0], s.Dir[1], s.Dir[2]).Normalized())).ToArray();
        return at.Length > 0 ? at : new[] { Vector3.Up };
    }

    private const float Lowest = .42f; // the sine of how high the sun stands at the least, under any sky

    /// <summary>
    /// Where the light comes from at up. The planets do not turn, so some ground
    /// would never see the sun: under a sky it stands 25 degrees up at the least.
    /// Out of the air it is where it is.
    /// </summary>
    internal static Vector3 Sunlight(Vector3 sun, Vector3 up, float air, Node3D ground)
    {
        Vector3 way = sun;
        float high = sun.Dot(up);
        if (air > 0 && high < Lowest)
        {
            Vector3 flat = sun - up * high;
            flat = flat.Length() < .05f ? up.Cross(Mathf.Abs(up.Z) < .9f ? Vector3.Back : Vector3.Right).Normalized() : flat.Normalized();
            Vector3 day = flat * Mathf.Sqrt(1 - Lowest * Lowest) + up * Lowest;
            way = sun.Lerp(day, air);
            way = way.Length() < .05f ? day : way.Normalized();
        }
        _sky?.SetShaderParameter(SunWay, way);
        _sea?.SetShaderParameter(SunWay, way);
        ground?.GetNodeOrNull<Land>(LandPath)?.Sunlight(way);
        return way;
    }

    /// <summary>Whether a point east and north of a home capital is in its launch yard or on the way there
    /// (tools/gen_worlds.py): nothing grows through a floor or a road.</summary>
    private static bool Trodden(Kind k, double e, double n)
    {
        double r = Math.Sqrt(e * e + n * n), angle = (Math.Atan2(n, e) * 180 / Math.PI + 360) % 360;
        double q = (angle - k.Quay) * Math.PI / 180, v = r * Math.Cos(q) - 268, u = r * Math.Sin(q);
        return v > -30 && v < 102 && Math.Abs(u) < 42
            || r > 233 && r < 249 && angle > k.Road && angle < k.End
            || r < 240 && (Math.Abs(k.East) > Math.Abs(k.North) ? Math.Abs(n - k.North) < 7 && e * k.East > 0 : Math.Abs(e - k.East) < 7 && n * k.North > 0);
    }

    /// <summary>Tufts and flowers around the cities, thinner with the distance. Nobody stops at one.</summary>
    private static IEnumerable<int> Grow(Kind k, Node3D planet, TerrainField ground, uint seed, Vector3[] sites)
    {
        Func<double> rand = Rng.Mulberry32(seed ^ 0x51ed270b);
        var cells = new Dictionary<(int, int, int), List<Transform3D>>();
        int each = k.Plants / sites.Length;
        for (int s = 0; s < sites.Length; s++)
        {
            Deck.Tangent(Frame.ToSim(sites[s]), out Vec3 east, out Vec3 up, out Vec3 north);
            for (int i = 0; i < each; i++)
            {
                double a = rand() * Math.Tau, r = k.City - 12 + 330 * Math.Pow(rand(), 1.6);
                Vec3 dir = (up * Math.Cos(r / ground.Datum) + (east * Math.Cos(a) + north * Math.Sin(a)) * Math.Sin(r / ground.Datum)).Normalized();
                double size = (.6 + .9 * rand()) * k.Tall, turn = rand() * Math.Tau;
                if (k.Quay != 0 && Trodden(k, r * Math.Cos(a), r * Math.Sin(a))) continue;
                double at = ground.SampleRadius(dir);
                if (at < ground.Datum - .4 || ground.Slope(dir) > .5) continue;
                Vector3 y = Frame.ToGodot(dir), x = y.Cross(new Vector3((float)Math.Cos(turn), .3f, (float)Math.Sin(turn))).Normalized();
                var basis = new Basis(x, y, x.Cross(y)).Scaled(Vector3.One * (float)size);
                var spot = new Transform3D(basis, Frame.ToGodot(dir * (at - .03)));
                var cell = (s, (int)Math.Floor(r * Math.Cos(a) / 90), (int)Math.Floor(r * Math.Sin(a) / 90));
                if (!cells.TryGetValue(cell, out var list)) cells[cell] = list = new();
                list.Add(spot);
                if (i % 700 == 699) yield return 70;
            }
        }
        ArrayMesh tuft = Tuft(new Color(k.Plant), new Color(k.Bloom));
        foreach (var list in cells.Values)
        {
            var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = tuft, InstanceCount = list.Count };
            Vector3 middle = list[0].Origin;
            for (int i = 0; i < list.Count; i++) many.SetInstanceTransform(i, new Transform3D(list[i].Basis, list[i].Origin - middle));
            planet.AddChild(new MultiMeshInstance3D { Multimesh = many, Position = middle, VisibilityRangeEnd = 190,
                VisibilityRangeFadeMode = GeometryInstance3D.VisibilityRangeFadeModeEnum.Self, VisibilityRangeEndMargin = 40,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        }
        yield return 80;
    }

    /// <summary>Eleven bent blades and two flowers, a metre high.</summary>
    private static ArrayMesh Tuft(Color leaf, Color bloom)
    {
        var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        void Blade(float a, float lean, float high, float wide, Color low, Color top)
        {
            var o = new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a));
            var w = new Vector3(-o.Z, 0, o.X) * wide;
            Vector3 b = o * .06f, m = o * lean * .45f + Vector3.Up * high * .62f, t = o * lean + Vector3.Up * high;
            void V(Vector3 v, Color c) { tool.SetColor(c); tool.SetNormal((Vector3.Up + o * .35f).Normalized()); tool.AddVertex(v); }
            V(b - w, low); V(b + w, low); V(m + w * .8f, top); V(b - w, low); V(m + w * .8f, top); V(m - w * .8f, top);
            V(m - w * .8f, top); V(m + w * .8f, top); V(t, top);
        }
        for (int i = 0; i < 11; i++)
            Blade(i * 2.4f, .25f + .4f * (i % 4) / 3f, .55f + .45f * (i * 7 % 5) / 4f, .055f, leaf.Darkened(.45f), leaf.Lightened(.06f * (i % 3)));
        for (int i = 0; i < 2; i++) Blade(1 + i * 2.9f, .2f, 1.05f, .05f, leaf, bloom);
        ArrayMesh mesh = tool.Commit();
        mesh.SurfaceSetMaterial(0, new StandardMaterial3D { VertexColorUseAsAlbedo = true, VertexColorIsSrgb = true, CullMode = BaseMaterial3D.CullModeEnum.Disabled, Roughness = .95f });
        return mesh;
    }
}
