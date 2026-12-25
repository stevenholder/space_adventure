using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

// Local prediction for a single shooter. Both the deck and planet use the same
// cadence, muzzle effects, camera kick and cone. Their network messages differ.
internal sealed class Gunplay
{
    private readonly ConeOfFire cone = new();
    private readonly System.Random rng = new();
    private string primary;
    private double bias;
    internal double NextFireAt;

    private void Select(string id)
    {
        if (primary == id) return;
        primary = id;
        cone.Reset();
    }

    internal bool Trigger(WeaponDef weapon, int magazine, bool raised, bool reloading, Sfx sound)
    {
        if (Clock.Now < NextFireAt) return false;
        if (magazine == 0)
        {
            NextFireAt = Clock.Now + .3;
            sound?.DryFire();
            return false;
        }
        if (!raised || reloading) return false;
        NextFireAt = Clock.Now + (weapon?.FireInterval > 0 ? weapon.FireInterval : .15);
        return true;
    }

    internal void Fire(string id, WeaponDef weapon, bool aimed, double stance,
        FpsController controller, ViewModel arms, CombatFx effects)
    {
        if (weapon?.NoFlash != true) effects.OnLocalFire(arms.Muzzle, arms.Layers);
        const double pulseRecoil = .32;
        arms.Fire(weapon?.RecoilV > 0 ? (float)(weapon.RecoilV / pulseRecoil) : 1f);
        if (weapon == null) return;
        if (controller != null)
        {
            bool first = controller.Recoil.BurstOver(Clock.Now);
            if (first) bias = (rng.Next(2) == 0 ? -1 : 1) * (.5 + .5 * rng.NextDouble());
            var (up,side) = ViewRecoil.ShotKick(weapon,first,aimed,bias,rng.NextDouble()*2-1);
            controller.Kick((float)up,(float)side,ViewRecoil.SettleDelay(weapon.FireInterval),weapon.RecoilRecover);
        }
        Select(id);
        cone.Shot(weapon,Clock.Now,stance);
    }

    internal (float gap,float opacity) Sight(string id, WeaponDef weapon, double stance,
        ViewModel arms, float fov, float height)
    {
        Select(id);
        double degrees = cone.Next(weapon,Clock.Now,stance);
        return ((float)ConeOfFire.GapPixels(degrees,fov,height),1f-arms.AdsWeight);
    }
}
