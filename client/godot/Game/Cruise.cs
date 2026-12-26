// The pilot's side of the cruise drive (GDD "Cruise drive"): its key and why it
// will not start, the screen, the light and the sound. The rule is
// Flight.Apply's and the server's; nothing here changes how a ship flies.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private bool _cruiseOn;           // the key: a level in every input until the ship drops out
    private CruiseView _cruiseView;
    private CruiseStreaks _streaks;
    private Node _cruiseHum, _cruiseRise;
    private bool _heardCruise, _heardCharge;
    private Vec3 _rodeAt;             // a passenger's ship last frame, and how fast that makes it
    private double _rodeSpeed, _chargeSeen, _timeLeft = double.NaN, _timeLeftAt;

    /// <summary>Why the drive will not start here, or null. The same conditions as Flight.Apply's, in words.</summary>
    internal static string WhyNoCruise(PlaceDef here, List<PlaceDef> places, in ShipSimState s, double thrust)
    {
        CruiseZone[] zones = PlaceDef.CruiseZones(places, here);
        if (zones == null && here == null) return "There is nowhere to cruise to here";
        if (zones == null || !s.Space) return "Fly out to open space first";
        int i = 0;
        foreach (PlaceDef p in places)
            if (!p.Space && (s.Pos - zones[i++].At).Length <= zones[i - 1].R) return $"Too close to {p.Name}";
        if (i < zones.Length && (s.Pos - zones[i].At).Length <= zones[i].R) return $"Too close to {here.Stations[0].Name}";
        if (CruiseZone.Room(zones, s.Pos, Quat.Rotate(s.Quat, new Vec3(0, 0, 1))) <= 0) return "Nothing lies out there: turn around";
        return thrust < 0 ? "Not in reverse" : null;
    }

    private static void CruiseChecks(System.Action<string, bool> check)
    {
        var haven = new PlaceDef { Id = "haven", Name = "Haven", Origin = [0, 0, 0], Radius = 1500, Leave = 2850, Enter = 2750 };
        var tide = new PlaceDef { Id = "tidemark", Name = "Tidemark", Origin = [0, 0, 150000], Radius = 1500, Enter = 2750, Closed = PlaceDef.Yet };
        var space = new PlaceDef { Id = "space", Origin = [0, 0, 0], Stations = [new StationDef { Id = "st", Name = "Haven Station", Pos = [0, 5350, 0] }] };
        var places = new List<PlaceDef> { haven, tide, space };
        string Why(PlaceDef here, double z, double y = 0, bool sky = true, double thrust = 0) =>
            WhyNoCruise(here, places, new ShipSimState { Pos = new Vec3(0, y, z), Quat = Quat.Identity, Space = sky }, thrust);
        check("cruise: it says why it will not start", Why(space, 3500) == "Too close to Haven" && Why(space, 147000) == "Too close to Tidemark"
            && Why(space, 300, 5350) == "Too close to Haven Station" && Why(haven, 2000) == "Fly out to open space first"
            && Why(space, 9000, 0, false) == "Fly out to open space first" && Why(null, 9000) == "There is nowhere to cruise to here"
            && Why(space, 401000) == "Nothing lies out there: turn around" && Why(space, 9000, 0, true, -1) == "Not in reverse");
        check("cruise: and starts where nothing is near", Why(space, 9000) == null);
        var size = new Vector2(1920, 1080);
        check("cruise: the mark is on the world, or shows the way to turn",
            CruiseView.Place(new(0, 0, -9), new(960, 540), size) == (true, new Vector2(960, 540))
            && CruiseView.Place(new(9, 0, -1), new(9000, 540), size) == (false, Vector2.Right)
            && CruiseView.Place(new(0, 5, 9), new(960, 500), size) == (false, Vector2.Up)
            && CruiseView.Place(new(0, 0, 9), new(960, 540), size) == (false, Vector2.Right));
        check("cruise: the time left", CruiseView.Clocked(72.9) == "1:12" && CruiseView.Clocked(5) == "0:05");
    }

    /// <summary>The pilot's key: on, or off again.</summary>
    private void CruiseKey(double thrust)
    {
        if (!_ship.Ready) return;
        if (_cruiseOn) { _cruiseOn = false; return; }
        if (WhyNoCruise(_here, _character.Defs.Places, _ship.State, thrust) is string why) { TravelNotice(why); _sfx.Play("ui.error"); }
        else _cruiseOn = true;
    }

    /// <summary>After a predicted tick: a ship that neither charges nor cruises has dropped out, and the key with it.</summary>
    private void CruiseStepped(double thrust)
    {
        if (!_cruiseOn || _ship.State.Cruising || _ship.State.Charge > 0) return;
        _cruiseOn = false;
        if (thrust >= 0 && WhyNoCruise(_here, _character.Defs.Places, _ship.State, thrust) is string why) TravelNotice(why);
    }

    /// <summary>Per frame, after the ships and the camera have their places.</summary>
    private void CruiseFrame(float dt)
    {
        if (!Piloting) _cruiseOn = false;
        if (_solar == null) return; // no system, no cruise
        if (_cruiseView == null)
        {
            _cruiseView = new CruiseView { MouseFilter = Control.MouseFilterEnum.Ignore };
            _ui.Root.AddChild(_cruiseView);
            _ui.Root.MoveChild(_cruiseView, 1); // under every panel, as the names of the planets are
            _cruiseView.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            AddChild(_streaks = new CruiseStreaks());
        }

        EntityView ours = null;
        bool aboard = SeatKind == EntityType.Ship && _views.TryGet(_seatVehicle, out ours) && ours.Root != null;
        bool cruising = false;
        double charge = 0, speed = 0;
        Vec3 at = default, nose = new(0, 0, 1);
        if (aboard)
        {
            at = Frame.Where(ours.Root.GlobalPosition);
            nose = Frame.Sense(ours.Root.GlobalBasis.Z.Normalized());
            if (Piloting && _ship.Ready)
            {
                cruising = _ship.State.Cruising;
                charge = _ship.State.Charge == 0 ? 0 : Math.Min(1, (_ship.State.Charge + _tickAccumulator / Rules.DT) / CruiseRules.Charge);
                speed = _ship.State.Vel.Length;
            }
            else
            {
                cruising = ours.Cruising;
                charge = ours.Charging ? Math.Min(1, (Clock.Now - _chargeSeen) / (CruiseRules.Charge * Rules.DT)) : 0;
                if (_rodeAt.Length == 0) _rodeSpeed = 0; // just got in
                else if (dt > 0) _rodeSpeed += ((at - _rodeAt).Length / dt - _rodeSpeed) * (1 - Math.Exp(-dt / .15));
                speed = _rodeSpeed;
            }
            if (!ours.Charging) _chargeSeen = Clock.Now;
        }
        _rodeAt = at;

        // ---- the screen
        var target = aboard && _air <= 0 ? _solar.Target : null;
        if (target is { } goal && cruising)
        {
            if (Clock.Now - _timeLeftAt > .25)
            {
                _timeLeftAt = Clock.Now;
                // Only while the nose is on it: any other way it is no time at all.
                Vec3 way = goal.At - at;
                _timeLeft = Vec3.Dot(way.Normalized(), nose) < .995 ? double.NaN : CruiseZone.Seconds(_ship.Zones, at, goal.At, goal.Stop, speed);
            }
        }
        else _timeLeft = double.NaN;
        bool hidden = ModalOpen || _map.Open || !aboard || _here?.Space != true;
        bool ready = !hidden && Piloting && !_enginesOff && _ship.Ready && !cruising && charge == 0 && WhyNoCruise(_here, _character.Defs.Places, _ship.State, 0) == null;
        _cruiseView.Show(new CruiseView.State(hidden, cruising, (float)charge, speed, ready ? Binds.Name(Binds.Of("ship_cruise")) : null,
            Binds.Name(Binds.Of("map")), target?.Name, target is { } t ? (t.At - at).Length : 0, _timeLeft,
            target is { } m ? (float)m.Radius : 0, target?.Ink ?? Colors.White),
            GetViewport().GetCamera3D(), target is { } g ? g.At : null);

        // ---- the light: past the canopy, and at the engines of every ship that charges or cruises
        _streaks.Fly(_camera.GlobalPosition, Frame.Way(nose), aboard ? (float)speed : 0, dt);
        foreach (EntityView v in _views.All)
            if (v.Type == EntityType.Ship && v.Root != null) EngineGlow.Tend(v, dt, v == ours && Piloting ? cruising : v.Cruising, v == ours && Piloting ? charge > 0 : v.Charging, _sfx, v == ours);

        // ---- the sound aboard
        if (charge > 0 != _heardCharge)
        {
            _heardCharge = charge > 0;
            if (_heardCharge) _cruiseRise = _sfx.CruiseCharge(this);
            else Sfx.Stop(_cruiseRise, cruising ? .4f : .12f);
        }
        if (cruising != _heardCruise)
        {
            _heardCruise = cruising;
            if (cruising) { _sfx.CruiseLeap(); _cruiseHum = _sfx.CruiseHum(this); }
            else { Sfx.Stop(_cruiseHum, .5f); if (aboard) _sfx.CruiseDrop(); }
        }
    }
}

/// <summary>The drive's part of the screen: the marked world, the ring that fills, speed and time left.</summary>
internal partial class CruiseView : Control
{
    internal readonly record struct State(bool Hidden, bool Cruising, float Charge, double Speed, string Key, string MapKey,
        string Name, double Distance, double Seconds, float Radius, Color Ink);

    private static readonly Color Cyan = new("60e7ee"), Paper = new("f8f4e7"), Dust = new("b0c7cd"), Dark = new("06101acc");
    private State _now;
    private Vector2 _mark;     // on the screen, or the way to turn
    private bool _inView;
    private float _size;       // of the world on the screen, in pixels

    internal void Show(State now, Camera3D eye, Vec3? at)
    {
        Visible = !now.Hidden;
        _now = now;
        if (now.Hidden || eye == null) return;
        if (at is Vec3 where)
        {
            Vector3 way = Frame.Way((where - Frame.Where(eye.GlobalPosition)).Normalized()) * 100;
            (_inView, _mark) = Place(eye.GlobalTransform.AffineInverse().Basis * way, eye.UnprojectPosition(eye.GlobalPosition + way), Size);
            _size = (float)(now.Radius / Math.Max(1, now.Distance)) * Size.Y / (2 * Mathf.Tan(Mathf.DegToRad(eye.Fov) / 2));
        }
        QueueRedraw();
    }

    /// <summary>Where the mark is: on the world if it is well inside the screen, or the unit way to turn. local: the way to it, as the eye sees it (−Z ahead, +Y up).</summary>
    internal static (bool inView, Vector2 at) Place(Vector3 local, Vector2 screen, Vector2 size)
    {
        if (local.Z < 0 && new Rect2(Vector2.Zero, size).Grow(-70).HasPoint(screen)) return (true, screen);
        var turn = new Vector2(local.X, -local.Y);
        return (false, turn.Length() < 1e-3f ? Vector2.Right : turn.Normalized()); // right behind: either way will do
    }

    internal static string Clocked(double s) => $"{(int)s / 60}:{(int)s % 60:00}";

    public override void _Draw()
    {
        if (_now.Hidden) return;
        Vector2 c = Size / 2;
        if (_now.Name != null)
        {
            if (_inView && _size > Size.Y * .3f) { } // it fills the canopy: no mark needed
            else if (_inView)
            {
                // Four corners around it; its name stands below (SolarSystem.Tags).
                float r = Mathf.Clamp(_size + 8, 15, Size.Y * .4f), leg = Mathf.Min(r * .5f, 22);
                foreach (var (x, y) in new[] { (-1, -1), (1, -1), (1, 1), (-1, 1) })
                {
                    Vector2 p = _mark + new Vector2(x, y) * r;
                    DrawPolyline([p - new Vector2(x * leg, 0), p, p - new Vector2(0, y * leg)], Cyan, 2.5f, true);
                }
            }
            else
            {
                Vector2 p = c + _mark * new Vector2(Size.X * .30f, Size.Y * .30f), side = _mark.Orthogonal();
                DrawColoredPolygon([p + _mark * 26, p + side * 15 - _mark * 6, p - side * 15 - _mark * 6], Cyan);
                Words(p - _mark * 48, $"{_now.Name.ToUpperInvariant()}   {SkyBody.Distance(_now.Distance)}", 18, Cyan);
            }
        }
        if (_now.Charge > 0)
        {
            DrawArc(c, 118, 0, Mathf.Tau, 72, new Color(Dust, .28f), 5, true);
            DrawArc(c, 118, -Mathf.Pi / 2, -Mathf.Pi / 2 + Mathf.Tau * _now.Charge, 72, Cyan, 5, true);
            Words(c - new Vector2(0, 134), "CHARGING", 20, Paper);
        }
        var low = new Vector2(c.X, Size.Y * .735f);
        if (_now.Cruising)
        {
            Words(low, $"{_now.Speed:N0} M/S", 46, Paper);
            string rest = _now.Name == null ? $"{_now.MapKey}  ·  MARK A WORLD ON THE MAP"
                : $"{_now.Name.ToUpperInvariant()}   {SkyBody.Distance(_now.Distance)}{(double.IsNaN(_now.Seconds) ? "" : $"   {Clocked(_now.Seconds)}")}";
            Words(low + new Vector2(0, 38), rest, 24, _now.Name == null ? Dust : Cyan);
        }
        else if (_now.Key != null) Words(low + new Vector2(0, 38), $"{_now.Key}  ·  CRUISE DRIVE", 20, Dust);
    }

    /// <summary>Centred on at.</summary>
    private void Words(Vector2 at, string text, int size, Color ink)
    {
        Font font = Styles.Display ?? GetThemeDefaultFont();
        Vector2 p = at - new Vector2(font.GetStringSize(text, fontSize: size).X / 2, 0);
        DrawStringOutline(font, p, text, fontSize: size, size: 8, modulate: Dark);
        DrawString(font, p, text, fontSize: size, modulate: ink);
    }
}

/// <summary>Streaks of light along the way we fly, outside the hull and around the eye.</summary>
internal partial class CruiseStreaks : Node3D
{
    private const float Length = 320;
    private readonly List<ShaderMaterial> _paint = new();
    private float _phase, _strength;

    public CruiseStreaks()
    {
        Name = "CruiseStreaks";
        Visible = false;
        foreach (var (radius, cells, light) in new[] { (11f, 150f, .8f), (24f, 230f, .5f) })
        {
            ShaderMaterial paint = HavenCoast.Paint(Streaks);
            paint.SetShaderParameter("cells", cells);
            paint.SetShaderParameter("light", light);
            _paint.Add(paint);
            AddChild(new MeshInstance3D
            {
                Mesh = new CylinderMesh { TopRadius = radius, BottomRadius = radius, Height = Length, CapTop = false, CapBottom = false, RadialSegments = 48, Rings = 1 },
                MaterialOverride = paint, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
        }
    }

    internal void Fly(Vector3 eye, Vector3 way, float speed, float dt)
    {
        _strength = Mathf.Lerp(_strength, Mathf.SmoothStep(120, 1100, speed), 1 - Mathf.Exp(-6 * dt));
        Visible = _strength > .01f;
        if (!Visible) return;
        // Not as fast as they would really go by: a frame must not skip a streak.
        _phase = Mathf.PosMod(_phase + dt * (90 + .16f * speed), 7200);
        Vector3 side = (Mathf.Abs(way.Y) < .9f ? Vector3.Up : Vector3.Right).Cross(way).Normalized();
        GlobalTransform = new Transform3D(new Basis(side, way, side.Cross(way)), eye);
        foreach (ShaderMaterial p in _paint)
        {
            p.SetShaderParameter("strength", _strength);
            p.SetShaderParameter("phase", _phase);
        }
    }

    private const string Streaks = """
        shader_type spatial;
        render_mode unshaded, blend_add, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;
        uniform float cells = 150.;
        uniform float light = 1.;
        uniform float strength = 0.;
        uniform float phase = 0.;
        varying vec3 p;
        float hash21(vec2 q){ vec3 h=fract(vec3(q.xyx)*.1031); h+=dot(h,h.yzx+33.33); return fract((h.x+h.y)*h.z); }
        void vertex(){ p=VERTEX; }
        void fragment(){
            float a=(atan(p.z,p.x)/6.2831853+.5)*cells, id=floor(a), h=hash21(vec2(id,3.));
            float long=36.*floor(1.+h*4.);           // each divides the 7200 m after which phase begins again
            float y=(p.y+phase*(h>.5?1.:2.))/long+h*31., cell=floor(y), f=y-cell;
            float on=step(.80,hash21(vec2(id,mod(cell-floor(h*31.),7200./long)+11.)));
            float line=smoothstep(0.,.08,f)*smoothstep(.62,.12,f);
            float wide=1.-smoothstep(.12,.5,abs(fract(a)-.5));
            float ends=smoothstep(160.,60.,abs(p.y));
            ALBEDO=mix(vec3(.55,.86,1.),vec3(1.,.97,.9),h)*on*line*wide*ends*light*strength;
        }
        """;
}

/// <summary>Light at a ship's two engines while its drive charges or runs, and what others hear of it.</summary>
internal partial class EngineGlow : Node3D
{
    private const string Id = "cruise-glow";
    private static readonly NodePath Path = Id;
    private static readonly StringName Light = "light";
    private const float Hear = 160;
    private readonly ShaderMaterial _paint = HavenCoast.Paint(Glow);
    private readonly OmniLight3D _lamp = new() { LightColor = new Color("8fdcff"), OmniRange = 14, LightEnergy = 0, ShadowEnabled = false, Position = new Vector3(0, 1.8f, -4.8f) };
    private float _light;
    private bool _charging, _cruising;
    private Node _rise;

    private EngineGlow()
    {
        Name = Id;
        foreach (float x in new[] { -1.35f, 1.35f }) // the scout's engines (docs/SCOUT.md)
            AddChild(new MeshInstance3D
            {
                Mesh = new QuadMesh { Size = new(3.6f, 3.6f) }, MaterialOverride = _paint, Position = new Vector3(x, 1.85f, -4.5f),
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, CustomAabb = new Aabb(-Vector3.One * 60, Vector3.One * 120),
            });
        AddChild(_lamp);
    }

    internal static void Tend(EntityView v, float dt, bool cruising, bool charging, Sfx sfx, bool ours)
    {
        var glow = v.Root.GetNodeOrNull<EngineGlow>(Path);
        if (glow == null)
        {
            if (!cruising && !charging) return;
            v.Root.AddChild(glow = new EngineGlow());
        }
        // Charging it grows over the four seconds; the leap is a flash.
        float want = cruising ? 1.3f : charging ? 1.1f : 0;
        glow._light = charging ? Mathf.MoveToward(glow._light, want, dt * want / 4) : Mathf.Lerp(glow._light, want, 1 - Mathf.Exp(-5 * dt));
        if (cruising && !glow._cruising) glow._light = 2.4f;
        if (!ours) // aboard it is Boot.CruiseFrame's
        {
            if (charging && !glow._charging) glow._rise = sfx.CruiseCharge(glow, Hear);
            if (!charging && glow._charging) Sfx.Stop(glow._rise, cruising ? .4f : .12f);
            if (cruising && !glow._cruising) sfx.CruiseLeap(glow, Hear * 2);
        }
        glow._charging = charging;
        glow._cruising = cruising;
        glow._paint.SetShaderParameter(Light, glow._light);
        glow._lamp.LightEnergy = glow._light * 3;
        if (glow._light < .01f && want == 0) glow.QueueFree();
    }

    internal const string Glow = """
        shader_type spatial;
        render_mode unshaded, blend_add, cull_disabled, fog_disabled, shadows_disabled, depth_draw_never;
        uniform float light = 0.;
        void vertex(){
            // Faces the eye, wherever that is, and shrinks more slowly than what is
            // far: a ship that leaps away is seen to.
            float s=pow(max(1.,length((VIEW_MATRIX*MODEL_MATRIX[3]).xyz)/25.),.72);
            MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0]*s,INV_VIEW_MATRIX[1]*s,INV_VIEW_MATRIX[2]*s,MODEL_MATRIX[3]);
        }
        void fragment(){
            float r=length(UV-.5)*2.;
            float core=exp(-34.*r*r), halo=exp(-5.*r)*smoothstep(1.,.55,r);
            ALBEDO=(vec3(.95,1.,1.)*core+vec3(.25,.68,1.)*halo*.9)*light;
        }
        """;
}
