// The sun and the planets as they look from here (docs/SERVER-MESH.md "Places").
// system.json says where they are. A closed one is only this: a ball to see and
// fly up to. Haven is its own terrain until it is too far away to draw.
//
// The camera ends at 10 km and they are hundreds away, so each is drawn on its
// true line of sight at a shorter distance, and smaller by as much: the picture
// is the same, and what is nearer still hides what is farther.

using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

/// <summary>What is known of a body besides where it is.</summary>
internal sealed record SkyBody(string Id, string Owner, string Text, Color Tint, Color Ink)
{
    // The factions' colours are docs/visual/FACTIONS.md's; the lighter ink is for words on dark.
    private static readonly SkyBody[] All =
    {
        new("haven", "Open to everyone", "The settled world. Safe ground.", new("d9a441"), new("ffc16b")),
        new("tidemark", "Breakwater Compact", "Basalt coasts and storm harbours.", new("2458b8"), new("73caff")),
        new("cinderbank", "Kiln League", "Quarry terraces and foundries.", new("bc442b"), new("ff9264")),
        new("ilex", "Canopy Assembly", "Deep forest and survey stations.", new("17664f"), new("a8dc84")),
        new("conflict", "Claimed by all three", "Rich ground that nobody holds.", new("7d3fc4"), new("c79bff")),
        new("sun", "Star", "The light over every world here.", new("ffb545"), new("ffd58a")),
    };
    private static readonly SkyBody Unknown = new("", "", "", new("8a8f98"), new("d0d4da"));
    internal static SkyBody Of(string id) => System.Array.Find(All, b => b.Id == id) ?? Unknown;

    internal static string Distance(double metres) =>
        metres >= 9950 ? $"{metres / 1000:0} km" : metres >= 1000 ? $"{metres / 1000:0.0} km" : $"{metres:0} m";
}

internal partial class SolarSystem : Node3D
{
    private static readonly StringName Solid = "solid", Strength = "strength", LimbName = "limb", Air = "air", Dark = "dark", Sun = "sun"; // set in every frame
    private const float Near = 6000, Far = 9500; // drawn at its true distance up to Near, never beyond Far
    private const float GroundFrom = 6000, GroundTo = 7200; // where Haven's terrain gives way to its ball

    private sealed record Body(PlaceDef Place, MeshInstance3D Ball, ShaderMaterial Paint, MeshInstance3D Glow)
    {
        internal Vec3 At => Place.Middle;
    }
    private readonly List<Body> _bodies = new();
    private readonly Body _sun;
    private Body _home; // whose ground is drawn
    private readonly Tags _tags = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
    private readonly List<(StationDef Def, PlaceDef Of)> _stations = new();

    /// <summary>Where a station is now: it goes round with its planet, over one spot of it.</summary>
    private Vec3 Now((StationDef Def, PlaceDef Of) s) => s.Of.InSystem(At(s.Def.Pos), _time);

    private double _time; // of the picture: the servers', but for -uiHour
    private readonly double? _hour = double.TryParse(Boot.Arg("-uiHour"), NumberStyles.Float, CultureInfo.InvariantCulture, out double h) ? h : null;

    /// <summary>The way to the sun from the planet that is drawn, or from us far out, and that planet's pole; as they are drawn.</summary>
    internal Vector3 Sunwards { get; private set; } = Vector3.Up;
    internal Vector3 Pole { get; private set; } = Vector3.Up;
    /// <summary>From the picture's axes to the stars'.</summary>
    internal Basis ToStars { get; private set; } = Basis.Identity;
    private readonly DayDef _year;
    private bool _away;

    /// <summary>The body chosen on the map: its tag is drawn brighter.</summary>
    internal string Chosen;

    internal SolarSystem(List<PlaceDef> places, Control hud)
    {
        Name = "SolarSystem";
        foreach (PlaceDef p in places.Where(p => !p.Space))
        {
            bool star = p.Closed == PlaceDef.Hot;
            SkyBody look = SkyBody.Of(p.Id);
            ShaderMaterial paint = HavenCoast.Paint((star ? Star : Planet).Replace("// GRAIN", Grain));
            if (!star) paint.SetShaderParameter("tint", Game.Look.Value(look.Tint));
            if (p.Closed == null)
            {
                (string sea, string land) = WorldLook.Globe(p.Id);
                paint.SetShaderParameter("tint", Game.Look.Value(new Color(sea)));
                paint.SetShaderParameter("land", Game.Look.Value(new Color(land)));
                var c = new Color(land); // and where it is dry
                paint.SetShaderParameter("dry", Game.Look.Value(p.Id == "haven" ? new Color(c.G * 1.05f, c.R * .72f, c.B * .8f)
                    : new Color(Mathf.Min(1, c.R * 1.3f), c.G * 1.03f, c.B * .85f)));
                paint.SetShaderParameter("has_land", 1f);
            }
            var ball = Mesh(new SphereMesh { Radius = 1, Height = 2, RadialSegments = 96, Rings = 48 }, paint);
            MeshInstance3D glow = star ? Mesh(new QuadMesh { Size = new(2, 2) }, HavenCoast.Paint(Corona)) : null;
            if (star) glow.MaterialOverride.RenderPriority = -1; // behind its own disc
            var body = new Body(p, ball, paint, glow);
            _bodies.Add(body);
            if (star) _sun = body;
            if (p.Id == "haven") _home = body;
        }
        foreach (PlaceDef p in places)
            foreach (StationDef s in p.Stations) _stations.Add((s, p));
        _year = places.Find(p => p.Space)?.Year;
        hud.AddChild(_tags);
        hud.MoveChild(_tags, 0);
        _tags.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        TreeExiting += _tags.QueueFree;
    }

    private MeshInstance3D Mesh(Mesh mesh, Material paint)
    {
        var node = new MeshInstance3D { Mesh = mesh, MaterialOverride = paint, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
        AddChild(node);
        return node;
    }

    /// <summary>What is chosen: its name, where it is, how large, and how near a cruising ship comes to it before it is there.</summary>
    internal (string Name, Vec3 At, double Radius, double Stop, Color Ink)? Target
    {
        get
        {
            if (Chosen == null) return null;
            if (_bodies.Find(b => b.Place.Id == Chosen) is { } b) return (b.Place.Name, b.At, b.Place.Radius, b.Place.Enter, SkyBody.Of(Chosen).Ink);
            // A cruise ends at the border of the planet a station is over.
            return _stations.Find(s => s.Def.Id == Chosen) is { Def: not null } st
                ? (st.Def.Name, Now(st), 60, st.Of.Space ? CruiseRules.Station : st.Of.Enter + CruiseRules.Clear, new Color("fff0cf")) : null;
        }
    }

    internal static Vec3 At(double[] v) => new(v[0], v[1], v[2]);

    /// <summary>How far away a body at distance d is drawn: always nearer than one behind it.</summary>
    internal static float Drawn(float d) => d <= Near ? d : Far - (Far - Near) * Near / d;

    /// <summary>
    /// Per frame. air is 1 under a planet's sky and 0 in space (Boot.AirAt).
    /// ground is the terrain of the planet that is drawn, light the one sunlight there is.
    /// Everything in here counts as the system does, whatever place we are in, and
    /// is drawn along the axes of drawnOf, as all of the picture is (Frame.Turn).
    /// </summary>
    internal void Look(Camera3D eye, float air, Node3D ground, DirectionalLight3D light, bool tags, PlaceDef here, PlaceDef drawnOf)
    {
        if (drawnOf != null && _home?.Place.Id != drawnOf.Id) { _home = _bodies.Find(b => b.Place.Id == drawnOf.Id); _away = true; }
        if (eye == null) return;
        Vector3 drawn = eye.GlobalPosition;
        _time = Frame.Time;
        if (_hour is double asked && drawnOf?.Day != null && here == drawnOf && _sun != null)
            _time = Daylight.When(drawnOf, new Vec3(0, 1, 0), (_sun.At - drawnOf.Middle).Normalized(), _time, asked);
        Vec3 from = here?.InSystem(Frame.Where(drawn), _time) ?? Frame.Where(drawn); // in 64 bits: these are far away
        Quat axes = drawnOf == null ? Quat.Identity : drawnOf.Turn(_time).Back;
        Vector3 Drawing(Vec3 v) => Frame.ToGodot(Quat.Rotate(axes, v));
        bool away = _home != null && (from - _home.At).Length > GroundTo;
        if (_sun != null) Sunwards = Drawing((_sun.At - (away || _home == null ? from : _home.At)).Normalized());
        Pole = drawnOf?.Day == null ? Vector3.Up : Frame.ToGodot(At(drawnOf.Day.Pole));
        ToStars = Frame.BasisOf(PlaceDef.Turn(_year, _time).Back * axes.Back);
        // The other worlds are pale by day and themselves at night.
        float dark = drawnOf?.Day == null ? 0 : 1 - Daylight.Day(Sunwards.Dot(Drawing((from - drawnOf.Middle).Normalized())));
        foreach (Body b in _bodies)
        {
            Vector3 way = Drawing(b.At - from);
            float d = way.Length();
            if (d < 1) continue;
            float k = Drawn(d) / d, size = (float)b.Place.Radius * k;
            float solid = b == _home ? Mathf.SmoothStep(GroundFrom, GroundTo, d) : 1;
            if (solid < 1) { k *= .9f; size *= .9f; } // as large, but clear of the terrain it fades over
            b.Ball.Visible = solid > 0 && (b != _sun || air < 1); // by day the sky draws the sun
            b.Ball.GlobalTransform = new Transform3D(Frame.BasisOf(axes * b.Place.Turn(_time)).Scaled(Vector3.One * size), drawn + way * k);
            b.Paint.SetShaderParameter(Solid, b == _sun ? 1 - air : solid);
            if (b.Glow != null)
            {
                b.Glow.Visible = b.Ball.Visible;
                Basis face = eye.GlobalBasis.Orthonormalized();
                b.Glow.GlobalTransform = new Transform3D(face.Scaled(Vector3.One * size * 6), drawn + way * k);
                ((ShaderMaterial)b.Glow.MaterialOverride).SetShaderParameter(Strength, 1 - air);
                ((ShaderMaterial)b.Glow.MaterialOverride).SetShaderParameter(LimbName, Limb((float)b.Place.Radius, d));
                continue;
            }
            b.Paint.SetShaderParameter(Air, air);
            b.Paint.SetShaderParameter(Dark, dark);
            if (_sun != null) b.Paint.SetShaderParameter(Sun, Frame.ToGodot(Quat.Rotate(b.Place.Turn(_time).Back, (_sun.At - b.At).Normalized()))); // along its own axes
        }

        // Out here the terrain is a speck that the depth buffer cannot sort,
        // and the light is on us, no longer on the ground.
        if (ground != null) ground.Visible = !away;
        if (_sun != null && light != null && _home != null && drawnOf?.Day == null && (away || _away || _home.Place.Id != "haven"))
        {
            Vector3 way = Sunwards;
            if (!away && _home.Place.Id != "haven")
                way = WorldLook.Sunlight(way, Drawing((from - _home.At).Normalized()), air, ground);
            light.LookAtFromPosition(Vector3.Zero, -way, Mathf.Abs(way.Y) > .99f ? Vector3.Right : Vector3.Up);
        }
        _away = away;

        _tags.Names.Clear();
        if (tags && air <= 0)
        {
            foreach (Body b in _bodies)
                Tag(b.Place.Name, b.At, (float)b.Place.Radius, SkyBody.Of(b.Place.Id).Ink, b.Place.Id == Chosen);
            foreach (var s in _stations)
                if (s.Of.Space || (Now(s) - from).Length < 30000) Tag(s.Def.Name, Now(s), 60, new("fff0cf"), s.Def.Id == Chosen);
        }
        _tags.QueueRedraw();

        void Tag(string name, Vec3 at, float radius, Color ink, bool chosen)
        {
            Vector3 way = Drawing(at - from);
            float d = way.Length();
            // Beside you it needs no name, and behind Haven it is not seen.
            if (d < radius * 2.2f + 300 || eye.IsPositionBehind(drawn + way / d) || Hidden(from, at)) return;
            Vector2 p = eye.UnprojectPosition(drawn + way / d * 100);
            Vector2 edge = eye.UnprojectPosition(drawn + way / d * 100 + eye.GlobalBasis.Y.Normalized() * (-100 * radius / d * Limb(radius, d)));
            _tags.Names.Add((new(p.X, Mathf.Max(edge.Y, p.Y + 6) + 8), $"{name.ToUpperInvariant()}   {SkyBody.Distance(d)}", ink, chosen));
        }
    }

    /// <summary>How much wider than its radius a ball looks from this near.</summary>
    private static float Limb(float radius, float d) => 1 / Mathf.Sqrt(Mathf.Max(.02f, 1 - radius * radius / (d * d)));

    private bool Hidden(Vec3 from, Vec3 at)
    {
        if (_home == null || (at - _home.At).Length < _home.Place.Radius) return false;
        Vec3 way = at - from;
        double k = System.Math.Clamp(Vec3.Dot(_home.At - from, way) / Vec3.Dot(way, way), 0, 1);
        return (from + way * k - _home.At).Length < _home.Place.Radius;
    }

    private partial class Tags : Control
    {
        internal readonly List<(Vector2 at, string text, Color ink, bool chosen)> Names = new();
        public override void _Draw()
        {
            Font font = Styles.Display ?? GetThemeDefaultFont();
            var taken = new List<Rect2>();
            foreach (var (at, text, ink, chosen) in Names.OrderByDescending(n => n.chosen))
            {
                int size = chosen ? 20 : 16;
                Vector2 wide = font.GetStringSize(text, fontSize: size);
                var box = new Rect2(at.X - wide.X / 2, at.Y, wide);
                while (taken.Exists(t => t.Intersects(box))) box.Position += new Vector2(0, 6);
                taken.Add(box);
                Vector2 line = box.Position + new Vector2(0, font.GetAscent(size));
                DrawStringOutline(font, line, text, fontSize: size, size: 6, modulate: new Color("06101acc"));
                DrawString(font, line, text, fontSize: size, modulate: chosen ? new Color("60e7ee") : ink);
            }
        }
    }

    internal const string Grain = """
        float hash31(vec3 p) {
            p=fract(p*vec3(.1031,.1030,.0973));
            p+=dot(p,p.yxz+33.33);
            return fract((p.x+p.y)*p.z);
        }
        float grain3(vec3 p) {
            vec3 a=floor(p), f=fract(p);
            f=f*f*(3.-2.*f);
            return mix(mix(mix(hash31(a),hash31(a+vec3(1,0,0)),f.x),mix(hash31(a+vec3(0,1,0)),hash31(a+vec3(1,1,0)),f.x),f.y),
                       mix(mix(hash31(a+vec3(0,0,1)),hash31(a+vec3(1,0,1)),f.x),mix(hash31(a+vec3(0,1,1)),hash31(a+vec3(1,1,1)),f.x),f.y),f.z);
        }
        float field3(vec3 p) { return .55*grain3(p)+.28*grain3(p*2.1+7.)+.17*grain3(p*4.3+3.); }
        """;

    // The colour is the whole design until somebody builds the planet.
    private const string Planet = """
        shader_type spatial;
        render_mode unshaded, fog_disabled, shadows_disabled, depth_draw_never;
        uniform vec3 tint : source_color;
        uniform vec3 land : source_color;
        uniform vec3 dry : source_color;
        uniform float has_land = 0.;
        uniform vec3 sun = vec3(0.,1.,0.);
        uniform float air = 0.;
        uniform float dark = 0.; // 1 at night
        uniform float solid = 1.;
        varying vec3 n;
        varying vec3 world;
        // NOISE
        // GRAIN
        void vertex(){ n=VERTEX; world=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz; }
        void fragment(){
            vec3 u=normalize(n);
            float v=field3(u*3.+tint*9.);
            vec3 c=tint*(.55+.8*v);
            vec3 ground=mix(land,dry,smoothstep(.42,.62,field3(u*2.+5.)))*(.6+.8*field3(u*11.));
            c=mix(c,ground,has_land*smoothstep(.34,.4,v));
            float lit=smoothstep(-.1,.45,dot(u,sun));
            float rim=pow(1.-clamp(dot(NORMAL,VIEW),0.,1.),2.6);
            ALBEDO=c*(.05+lit)+(tint+.05)*rim*(.05+.6*lit);
            // By day only its lit side shows, pale as a moon.
            float day=1.;
            if(air>0.){
                vec3 up=normalize(CAMERA_POSITION_WORLD), ray=normalize(world-CAMERA_POSITION_WORLD);
                day=mix(.55*lit,1.,dark)*(1.-cloud_cover(cloud_noise(cloud_uv(ray,up)),max(0.,dot(ray,up)+.075)));
            }
            ALPHA=solid*mix(1.,day,air);
        }
        """;

    private const string Star = """
        shader_type spatial;
        render_mode unshaded, fog_disabled, shadows_disabled, depth_draw_never;
        uniform float solid = 1.;
        varying vec3 n;
        // GRAIN
        void vertex(){ n=VERTEX; }
        void fragment(){
            vec3 u=normalize(n);
            float t=TIME*.045;
            float cells=field3(u*14.+vec3(t,-t,t*.6)+2.*field3(u*4.-t));
            float spots=smoothstep(.66,.78,field3(u*5.+vec3(9.,t*.3,2.)));
            float mu=clamp(dot(NORMAL,VIEW),0.,1.);
            // The cooler grains turn orange, never grey.
            vec3 c=mix(vec3(1.,.42,.09),vec3(1.12,.88,.5),smoothstep(.12,.72,cells)*(.35+.65*mu));
            c=mix(vec3(.95,.3,.05),c,smoothstep(0.,.55,mu));
            c=mix(c,vec3(.7,.2,.04),spots*.5);
            ALBEDO=c;
            ALPHA=solid;
        }
        """;

    private const string Corona = """
        shader_type spatial;
        render_mode unshaded, fog_disabled, shadows_disabled, depth_draw_never, blend_add, cull_disabled;
        uniform float strength = 1.;
        uniform float limb = 1.;
        void fragment(){
            vec2 q=(UV-.5)*2.;
            float q_r=length(q)*6.;
            float r=q_r/limb;
            float a=atan(q.y,q.x);
            float rays=.86+.08*sin(a*7.+TIME*.11)+.06*sin(a*13.-TIME*.07);
            float glow=.62*exp(-1.15*max(r-1.,0.))*rays+.10*exp(-.5*max(r-1.,0.));
            glow*=smoothstep(6.,3.5,q_r);
            ALBEDO=mix(vec3(1.,.4,.12),vec3(1.,.72,.36),exp(-1.6*max(r-1.,0.)))*glow*strength;
        }
        """;
}
