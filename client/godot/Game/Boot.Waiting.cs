using System;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

/// <summary>Waiting to log in, and being sent away for idling (docs/PLAYER-LIMITS.md).</summary>
public partial class Boot
{
    private Queue _queue;          // where we stand in the login line, null outside it
    private WaitingView _waiting;  // up while we do

    /// <summary>The waiting screen's frame. True: there is nothing else to draw.</summary>
    private bool WaitingInLine(double dt)
    {
        if (_net.Admitted) return _waiting != null; // the hello_ack ends the waiting (HandleFrame)
        bool refused = !_gotSnapshot && _net.LastCloseCode == CloseCode.TryLater;
        if (_queue == null && !refused) return _waiting != null;
        if (_waiting == null) BeginWaiting();
        if (refused) _waiting.Refused();
        else _waiting.Set(_queue, _net.LastCloseCode == 0 && _net.State != LinkState.Reconnecting);
        _stage.Frame(dt);
        if (Godot.Input.IsActionJustPressed("ui_cancel")) LeaveLine();
        return true;
    }

    private void BeginWaiting()
    {
        CloseStation();
        EndStartup();
        _ui.Root.Visible = false;
        Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Visible;
        _waiting = new WaitingView(this, _character.Name ?? "", CanLeaveToSelect() ? "BACK TO CHARACTERS" : "EXIT GAME", LeaveLine);
        _stage = new CharacterStage(this, _assets);
        _stage.Show(StageAsset(SelfBody), string.IsNullOrEmpty(_character.Hair) ? null : _character.Hair, _character.Skin, _character.Suit);
        _sun.Visible = false;
        GD.Print(_queue == null ? "line: no room, and none to wait" : $"line: {_queue.Position} of {_queue.Of} for {_queue.Place ?? _queue.For}");
    }

    /// <summary>The screen gone. play: it was our turn, so the world loads next.</summary>
    private void EndWaiting(bool play)
    {
        _queue = null;
        if (_waiting == null) return;
        _waiting.Free();
        _waiting = null;
        _stage?.Free();
        _stage = null;
        _sun.Visible = true;
        _camera.Current = true;
        _ui.Root.Visible = true;
        if (!play) return;
        GD.Print("line: our turn");
        BeginStartup();
        Godot.Input.MouseMode = Godot.Input.MouseModeEnum.Captured;
        DisplayServer.WindowRequestAttention(); // they may well be reading something else
    }

    private void LeaveLine()
    {
        if (CanLeaveToSelect()) LeaveToSelect();
        else GetTree().Quit();
    }

    /// <summary>4002: sent away for being idle. Back to the select, which says why.</summary>
    private bool SentAway()
    {
        if (_net.LastCloseCode != CloseCode.Idle || _selectUp) return false;
        GD.Print("line: sent away for being idle");
        if (!CanLeaveToSelect())
        {
            GetTree().Quit(); // a guest has no select
            return true;
        }
        _selectNotice = Characters.SentAwayIdle;
        _selectNoticeToken = Identity("token");
        LeaveToSelect();
        return true;
    }

    // ---- a full place ahead of our ship ------------------------------------------

    private Queue _berth;        // where our ship stands in the line of the place ahead, null outside it
    private string _turnPlace;   // it was our turn there,
    private double _turnUntil;   // and until when the room is kept; 0 = none

    private void AtTheBorder(Queue q)
    {
        bool waited = _berth != null;
        LeaveBerth();
        string name = _character.Defs?.Places?.Find(p => p.Id == q.Place)?.Name ?? WaitingView.PlaceName(q.Place);
        if (q.Position > 0) _berth = q;
        else if (q.Seconds > 0)
        {
            (_turnPlace, _turnUntil) = (name, Clock.Now + q.Seconds);
            _sfx.Play("ui.complete");
        }
        else if (waited) TravelNotice($"You left the line for {name}");
        GD.Print($"line: {q.Position} of {q.Of} into {q.Place}, {q.Seconds} s");
    }

    /// <summary>Across, sent away, or on another connection: no line and no turn any more.</summary>
    private void LeaveBerth()
    {
        _berth = null;
        _turnUntil = 0;
    }

    private string BerthBanner()
    {
        if (_berth != null)
        {
            string name = _character.Defs?.Places?.Find(p => p.Id == _berth.Place)?.Name ?? WaitingView.PlaceName(_berth.Place);
            string wait = WaitingView.Wait(_berth.Seconds);
            return $"{name} is full. You are {WaitingView.Nth(_berth.Position)} in line, stay near." + (wait == "" ? "" : $" {wait}.");
        }
        double left = _turnUntil - Clock.Now;
        return left > 0 ? $"{_turnPlace} is ready. Fly on within {left:F0} s." : null;
    }

    /// <summary>-uiChars waiting: the screen with a made-up place in the line.</summary>
    private void FakeWaiting(CharacterRow row)
    {
        CloseSelect();
        SelfBody = BodyBuild.PlayerId(row.Body);
        _character.Name = row.Name;
        _character.Hair = row.Hair;
        _queue = Arg("-uiQueue") is string json ? Newtonsoft.Json.JsonConvert.DeserializeObject<Queue>(json)
            : new Queue { For = Queue.OfPlace, Place = "haven", Position = 3, Of = 12, Seconds = 260 };
    }
}
