using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

/// <summary>What leaving the world costs just now.</summary>
public enum LeaveCost { None, Body, Bag }

/// <summary>
/// Leaving in a fight (GDD "Death and the bag"): the server keeps the body of who does for
/// 10 s, so the game says it first. It reads the fight from the hits it is told of anyway, as
/// the server does (softdeath.go inFight). Only words: the server decides.
/// </summary>
public partial class Boot
{
    /// <summary>softdeath.go fightSecs.</summary>
    private const double FightSecs = 10;
    private double _fightUntil;
    private LeaveView _leaveView;

    /// <summary>A hit that puts self in a fight: something else hurt us, or we hurt a player. A fall names nobody, or ourselves.</summary>
    internal static bool IsFight(uint self, in HitEvent hit, bool victimIsPlayer) =>
        self != 0 && hit.Shooter != 0 && hit.Shooter != hit.Victim &&
        (hit.Victim == self || hit.Shooter == self && victimIsPlayer);

    /// <summary>Who is down has nothing left to escape from, but out of a safe zone leaving is dying.</summary>
    internal static LeaveCost CostOf(bool fight, bool downed, bool dead, bool safe) =>
        dead ? LeaveCost.None : downed ? safe ? LeaveCost.None : LeaveCost.Bag : fight ? LeaveCost.Body : LeaveCost.None;

    private void FightHit(in HitEvent hit)
    {
        if (IsFight(_net.EntityId, hit, _views.TryGet(hit.Victim, out var v) && v.Type == EntityType.Player))
            _fightUntil = Clock.Now + FightSecs;
    }

    private LeaveCost LeavingCosts() => !_worldBuilt || _selectUp || privateStation != null || _waiting != null
        ? LeaveCost.None
        : CostOf(Clock.Now < _fightUntil, _selfDowned, _hud.Dead, SafeAt(_predictor.State.Pos));

    /// <summary>Goes, or asks first when that costs something.</summary>
    private void Leave(System.Action go)
    {
        LeaveCost cost = LeavingCosts();
        if (cost == LeaveCost.None) { go(); return; }
        _gameMenu.Show(false);
        _leaveView.Ask(go, cost, _fightUntil - Clock.Now);
    }

    private void LeavingFrame()
    {
        if (_leaveView.Open) _leaveView.Set(LeavingCosts(), _fightUntil - Clock.Now);
    }

    /// <summary>The window's X and Alt+F4 ask once; the second time they close it whatever is up.</summary>
    public override void _Notification(int what)
    {
        if (what != NotificationWMCloseRequest) return;
        if (_leaveView == null || _leaveView.Open) GetTree().Quit(0);
        else Leave(() => GetTree().Quit(0));
    }

    private static void LeaveChecks(System.Action<string, bool> Check)
    {
        static HitEvent Hit(uint victim, uint shooter) => new() { Victim = victim, Shooter = shooter };
        Check("leaving: a creature or a player that hurts us is a fight, and so is hurting a player",
            IsFight(7, Hit(7, 9), true) && IsFight(7, Hit(9, 7), true));
        Check("leaving: a fall, our own charge, hurting a creature and others' fights are none",
            !IsFight(7, Hit(7, 0), true) && !IsFight(7, Hit(7, 7), true) && !IsFight(7, Hit(9, 7), false) && !IsFight(7, Hit(9, 8), true));
        Check("leaving: a fight costs the body, down in contested space the bag, all else nothing",
            CostOf(true, false, false, false) == LeaveCost.Body && CostOf(true, false, false, true) == LeaveCost.Body &&
            CostOf(true, true, false, false) == LeaveCost.Bag && CostOf(true, true, false, true) == LeaveCost.None &&
            CostOf(true, false, true, false) == LeaveCost.None && CostOf(false, false, false, false) == LeaveCost.None);
        Check("leaving: the page counts down to 1 and never says 0 s",
            LeaveView.Words(LeaveCost.Body, 9.2).When.Contains(" 10 s") && LeaveView.Words(LeaveCost.Body, 0.01).When.Contains(" 1 s"));
    }
}
