// The hour of the day where we stand (docs/SOLAR-SYSTEM.md "The sky"): one light that is the sun's
// or the moon's, and the colours of the air. Everything comes from the height of
// the sun over the horizon here, so the far side of a planet is dark while the port is light.
//
// The sky's shader works its colours out by itself, from sun_way. What is painted
// with a sky of its own in it, as the water is, takes these three globals.

using System;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game;

internal static class Daylight
{
    // Heights of the sun, as sines.
    private const float Up = .174f, Down = -.208f; // 10 degrees over the horizon and 12 under it: from full day to full night
    private const float SunGone = -.02f, MoonOn = -.05f; // between the two nobody casts a shadow, and the light changes sides

    private static readonly StringName KeyWay = "key_way", KeyLight = "key_light", SkyLight = "sky_light", SunWay = "sun_way", MoonWay = "moon_way";
    private static bool _known;
    private static Vector3 _way, _key, _sky;

    /// <summary>The light on what has the sky in its own shader. Before the first of them is made.</summary>
    internal static void Declare()
    {
        if (_known) return;
        _known = true;
        foreach (var (name, value) in new[] { (KeyWay, HavenSun), (KeyLight, Vector3.One), (SkyLight, Vector3.One) })
            RenderingServer.GlobalShaderParameterAdd(name, RenderingServer.GlobalShaderParameterType.Vec3, value);
        (_way, _key, _sky) = (HavenSun, Vector3.One, Vector3.One);
    }

    /// <summary>Where Haven's sun stood while Haven stood still.</summary>
    internal static readonly Vector3 HavenSun = new Vector3(.64f, .61f, .51f).Normalized();

    internal static void Globals(Vector3 way, Vector3 key, Vector3 sky)
    {
        Declare();
        void Tell(StringName name, ref Vector3 had, Vector3 now)
        {
            if (had.DistanceSquaredTo(now) < 1e-7f) return;
            RenderingServer.GlobalShaderParameterSet(name, had = now);
        }
        Tell(KeyWay, ref _way, way);
        Tell(KeyLight, ref _key, key);
        Tell(SkyLight, ref _sky, sky);
    }

    /// <summary>1 by day, 0 by night, by the sine of the sun's height.</summary>
    internal static float Day(float high) => Mathf.SmoothStep(-.12f, Up, high);

    /// <summary>1 as the sun touches the horizon, less on either side.</summary>
    internal static float Dusk(float high) => Mathf.Exp(-Mathf.Pow((high + .01f) / .1f, 2));

    /// <summary>The moon: opposite the sun and 20 degrees aside, towards the pole, so it is up before the sun is down.</summary>
    internal static Vector3 Moon(Vector3 sun, Vector3 pole)
    {
        Vector3 aside = (pole - sun * pole.Dot(sun)).Normalized();
        return (-sun * Mathf.Cos(Mathf.DegToRad(20)) + aside * Mathf.Sin(Mathf.DegToRad(20))).Normalized();
    }

    /// <summary>What the light is where the sun stands that high, over the ground and in its air.</summary>
    internal readonly record struct Shine(bool Moonlit, float Energy, Color Key, Color Ambient, float AmbientEnergy, Color Fog, Vector3 Sky);

    private static readonly Color Noon = new("ffebc8"), Low = new("ff8f4a"), MoonTint = new("9fbcff"),
        AmbientDay = new("b8d5ef"), AmbientDusk = new("c3a0b6"), AmbientNight = new("6d8fd6"),
        FogDay = new("93bed7"), FogDusk = new("b98583"), FogNight = new("101d34");

    internal static Shine At(float high)
    {
        float day = Day(high), dusk = Dusk(high);
        bool moon = high < (SunGone + MoonOn) / 2;
        float energy = moon ? .17f * Mathf.SmoothStep(MoonOn, Down, high) : .9f * Mathf.SmoothStep(SunGone, .2f, high);
        Color Mix(Color night, Color noon, Color red, float much) => night.Lerp(noon, day).Lerp(red, dusk * much);
        Color sky = Mix(new Color(.085f, .12f, .2f), Colors.White, new Color(.74f, .5f, .5f), .7f);
        return new Shine(moon, energy, moon ? MoonTint : Low.Lerp(Noon, Mathf.SmoothStep(0, .28f, high)),
            Mix(AmbientNight, AmbientDay, AmbientDusk, .6f), Mathf.Lerp(.21f, .32f, day), Mix(FogNight, FogDay, FogDusk, .75f), new Vector3(sky.R, sky.G, sky.B));
    }

    /// <summary>
    /// Lights the picture for an eye at `from`, counted from the middle of a planet of that radius.
    /// air is how much of its sky is over the eye: without any, the sun shines until the planet is before it.
    /// </summary>
    internal static void Light(Vector3 from, Vector3 sun, Vector3 pole, float radius, float air, DirectionalLight3D light, Godot.Environment env)
    {
        Vector3 up = from.Normalized(), moon = Moon(sun, pole);
        float along = from.Dot(sun), high = Mathf.Lerp(1, up.Dot(sun), air);
        Shine now = At(high), under = At(up.Dot(sun)); // under: of the ground below, which is as dark from afar
        float lit = along > 0 ? 1 : Mathf.SmoothStep(radius - 30, radius + 90, (from - sun * along).Length());
        Vector3 way = now.Moonlit ? moon : sun;
        light.LightColor = now.Key;
        light.LightEnergy = now.Energy * Mathf.Lerp(lit, 1, air);
        Look.Sun(light);
        light.LookAtFromPosition(Vector3.Zero, -way, Mathf.Abs(way.Y) > .99f ? Vector3.Right : Vector3.Up);
        float gleam = now.Energy / .9f;
        Globals(way, new Vector3(now.Key.R, now.Key.G, now.Key.B) * Mathf.Sqrt(gleam), under.Sky);
        if (env == null) return;
        if (env.AmbientLightColor != under.Ambient) env.AmbientLightColor = under.Ambient;
        if (env.AmbientLightEnergy != under.AmbientEnergy) env.AmbientLightEnergy = under.AmbientEnergy;
        if (env.FogLightColor != now.Fog) env.FogLightColor = now.Fog;
        if (env.Sky?.SkyMaterial is not ShaderMaterial sky) return;
        sky.SetShaderParameter(SunWay, sun);
        sky.SetShaderParameter(MoonWay, moon);
    }

    // ---- the clock on the wall ------------------------------------------------

    /// <summary>The hour at a spot (its way up, along the planet's axes) of a planet that turns, 0 to 24; noon is when the sun stands highest.</summary>
    internal static double Hour(PlaceDef planet, Vec3 spot, Vec3 sun, double t)
    {
        Vec3 pole = SolarSystem.At(planet.Day.Pole), here = Quat.Rotate(planet.Turn(t).Back, sun);
        Vec3 noon = spot - pole * Vec3.Dot(spot, pole), now = here - pole * Vec3.Dot(here, pole);
        // The planet turns by the right hand, so its sun goes round by the left.
        double past = -Math.Atan2(Vec3.Dot(Vec3.Cross(noon, now), pole), Vec3.Dot(noon, now)) / (2 * Math.PI) * 24;
        return (past + 36) % 24;
    }

    /// <summary>-uiHour: the next time at which it is that hour over the port.</summary>
    internal static double When(PlaceDef planet, Vec3 spot, Vec3 sun, double t, double hour) =>
        t + (hour - Hour(planet, spot, sun, t) + 24) % 24 / 24 * planet.Day.Length;

    internal static void Checks(Action<string, bool> Check)
    {
        var haven = new PlaceDef { Id = "haven", Radius = 1500, Origin = new double[3], Day = new DayDef { Length = 5400, Pole = new[] { -.0022, .6428, -.7660 } } };
        Vec3 sun = new Vec3(188100.2, 179300.4, 149900.6).Normalized(), port = new(0, 1, 0);
        double t = 1798272000.25;
        double High(double hour) => Vec3.Dot(port, Quat.Rotate(haven.Turn(When(haven, port, sun, t, hour)).Back, sun));
        Check("hour: asked for, it is that hour", Math.Abs(Hour(haven, port, sun, When(haven, port, sun, t, 7.5)) - 7.5) < 1e-3);
        Check("hour: it goes on with the clock", Math.Abs(Hour(haven, port, sun, When(haven, port, sun, t, 7.5) + 225) - 8.5) < 1e-3);
        Check($"day: at noon the sun stands 50 degrees over Haven Port, at midnight as far below ({High(12):F2}, {High(0):F2})", Math.Abs(High(12) - .766) < .02 && Math.Abs(High(0) + .766) < .02);
        Check($"day: it rises about six and sets about six ({High(6):F2}, {High(18):F2})", Math.Abs(High(6)) < .02 && Math.Abs(High(18)) < .02);
        Vec3 dawn = Quat.Rotate(haven.Turn(When(haven, port, sun, t, 6.5)).Back, sun);
        Check("day: it comes up in the port's east", dawn.X > .8);
        bool up = true, calm = true;
        for (double h = 0; h < 24; h += .02)
        {
            Vector3 way = Frame.ToGodot(Quat.Rotate(haven.Turn(When(haven, port, sun, t, h)).Back, sun));
            Shine a = At(way.Y), b = At((float)High(h + .02));
            up &= way.Y > .02f || Moon(way, Frame.ToGodot(SolarSystem.At(haven.Day.Pole))).Y > .1f;
            calm &= a.Moonlit == b.Moonlit ? Mathf.Abs(a.Energy - b.Energy) < .03f : a.Energy < .01f && b.Energy < .01f;
        }
        Check("night: whenever the sun is down the moon is up", up);
        Check("night: the light changes sides when there is none of it, and never leaps", calm);
        Check("day: at 10 degrees it is as bright as at noon", Mathf.Abs(At(.2f).Fog.R - At(1).Fog.R) < .01f && !At(.2f).Moonlit && At(-.3f).Moonlit);
    }
}
