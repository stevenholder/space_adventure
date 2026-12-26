// Lights to carry (docs/SOLAR-SYSTEM.md): a flashlight on foot, the headlights of
// what one drives or flies. One switch for both. Ours goes out in every input;
// that of somebody else comes as a `worn` event of the slot "lamp".

using System.Collections.Generic;
using System.Linq;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Game.UI;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private const float LampSight = 120f; // past that nobody sees what a lamp of somebody else lights
    private const int LampsAtOnce = 8;    // the nearest: each costs what it lights

    private bool _lampOn = Flag("-uiLamp");
    private LampSet _lamps;
    private bool _dark;     // it is night where we are (SkyFrame)
    private bool _lampTold; // of its key, once

    /// <summary>What goes out with every input, whatever we do.</summary>
    private ushort LampBit => _lampOn ? Net.Action.Lamp : (ushort)0;

    private void LampKey()
    {
        if (!_input.Pressed(Binds.Of("lamp")) || _hud.Dead || _seat > 1) return;
        _lampOn = !_lampOn;
        _lampTold = true;
        _sfx.LampSwitch();
    }

    /// <summary>Per frame, after everybody and everything stands where it is drawn.</summary>
    private void LampFrame()
    {
        if (_lamps == null) AddChild(_lamps = new LampSet { Name = "Lamps" });
        if (_dark && !_lampTold && _seat <= 1 && !_hud.Dead && _worldBuilt && _startup == null)
        {
            _lampTold = true;
            Tell($"It is dark. {Binds.Name(Binds.Of("lamp"))} switches your light");
        }
        _lamps.Begin();
        if (_lampOn && !_hud.Dead)
        {
            Transform3D eye = _camera.GlobalTransform;
            // At the right shoulder, so that the hands and what they hold cast no light of their own.
            if (_seat == 0) _lamps.Hand(new Transform3D(eye.Basis.Orthonormalized(), eye * new Vector3(.24f, -.16f, -.1f)), true);
            else if (_seat == 1) Head(Seen(_seatVehicle), true);
        }
        Vector3 from = _camera.GlobalPosition;
        foreach (EntityView v in _views.All.Where(v => !v.IsSelf && !v.Dead && v.Root != null && v.Worn.GetValueOrDefault("lamp") == "on")
            .Select(v => (v, at: v.ParentId != 0 ? Seen(v.ParentId)?.Root : v.Root)).Where(p => p.at != null)
            .Select(p => (p.v, d: p.at.GlobalPosition.DistanceSquaredTo(from))).Where(p => p.d < LampSight * LampSight)
            .OrderBy(p => p.d).Take(LampsAtOnce).Select(p => p.v))
        {
            if (v.ParentId != 0) { if (v.Seat == 1) Head(Seen(v.ParentId), false); continue; }
            Transform3D body = v.Root.GlobalTransform.Orthonormalized();
            // A light looks along its -Z, a body along its +Z.
            Basis way = body.Basis * new Basis(Vector3.Right, -Mathf.DegToRad(v.Anim?.Pitch ?? 0)) * Frame.ModelFlip;
            _lamps.Hand(new Transform3D(way, body * new Vector3(-.2f, 1.35f, .3f)), false);
        }
        _lamps.End();

        EntityView Seen(uint id) => _views.TryGet(id, out EntityView v) ? v : null;

        void Head(EntityView vehicle, bool ours)
        {
            if (vehicle?.Root == null || _character.Defs.Vehicle(vehicle.Label)?.Hull?.Box is not { } box) return;
            Transform3D hull = vehicle.Root.GlobalTransform.Orthonormalized();
            bool ship = vehicle.Type == EntityType.Ship;
            Vector3 nose = new((float)box.Center[0], (float)(box.Center[1] - box.Half[1] * .15), (float)(box.Center[2] + box.Half[2] + .1));
            _lamps.Head(new Transform3D(hull.Basis * Frame.ModelFlip * new Basis(Vector3.Right, Mathf.DegToRad(ship ? 0 : -3)), hull * nose), ship, ours);
        }
    }

    private static void LampChecks(System.Action<string, bool> Check)
    {
        var set = new LampSet();
        set.Begin();
        set.Hand(Transform3D.Identity, true);
        set.Head(Transform3D.Identity, false, false);
        set.End();
        Check("lamp: a hand and a car light what they face", set.Lit == 2);
        set.Begin();
        set.Hand(Transform3D.Identity, false);
        set.End();
        Check("lamp: one goes off, the other is used again", set.Lit == 1 && set.GetChildCount() == 2);
        set.Free();
        Check("lamp: a key of its own", Binds.Table.Count(k => k.Default == Key.Y) == 1);
    }
}

/// <summary>The lamps that are lit, from frame to frame the same nodes.</summary>
internal partial class LampSet : Node3D
{
    private static readonly Color Warm = new("fff0d2"), White = new("eaf2ff");

    private sealed class Lamp
    {
        public SpotLight3D Light;
        public MeshInstance3D Glass; // what one sees of a hand's; a vehicle has lamps of its own
    }

    private readonly List<Lamp> _all = new();
    private int _used;
    private static Material _shine;

    internal int Lit => _all.Count(l => l.Light.Visible);

    internal void Begin() => _used = 0;

    internal void End()
    {
        for (int i = _used; i < _all.Count; i++) _all[i].Light.Visible = false;
    }

    internal void Hand(Transform3D at, bool ours) => Put(at, Warm, ours ? 45 : 36, 24, ours ? 1.8f : 1.6f, ours, !ours);

    internal void Head(Transform3D at, bool ship, bool ours) => Put(at, White, ship ? 110 : 65, ship ? 24 : 33, ship ? 5 : 4, ours, false);

    private void Put(Transform3D at, Color ink, float far, float wide, float power, bool shadow, bool seen)
    {
        if (_used == _all.Count) _all.Add(Make());
        Lamp l = _all[_used++];
        SpotLight3D s = l.Light;
        s.Transform = at;
        s.Visible = true;
        if (s.SpotRange != far) s.SpotRange = far;
        if (s.SpotAngle != wide) s.SpotAngle = wide;
        if (s.LightEnergy != power) s.LightEnergy = power;
        if (s.LightColor != ink) s.LightColor = ink;
        if (s.ShadowEnabled != shadow) s.ShadowEnabled = shadow;
        l.Glass.Visible = seen;
    }

    private Lamp Make()
    {
        _shine ??= new StandardMaterial3D { ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = new Color(3, 2.9f, 2.6f), DisableReceiveShadows = true };
        var light = new SpotLight3D { SpotAngleAttenuation = .7f, SpotAttenuation = .28f, ShadowBias = .06f, // a slow falloff: a wall at arm's length stays short of white
            LightCullMask = ~(1u << 1) }; // not the first-person hands: they have a light of their own
        AddChild(light);
        var lamp = new Lamp { Light = light, Glass = new MeshInstance3D { Mesh = new SphereMesh { Radius = .035f, Height = .07f, RadialSegments = 10, Rings = 5 }, MaterialOverride = _shine, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off } };
        light.AddChild(lamp.Glass);
        return lamp;
    }
}
