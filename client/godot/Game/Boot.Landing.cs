using Godot;
using System.Collections.Generic;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game;

public partial class Boot
{
    private IEnumerator<int> _landingWork;
    private int _landingProgress;
    private bool _landed;
    private CanvasLayer _startupLayer;
    private UI.StartupView _startup;
    private bool _startupRendered;
    private bool LoadingSurface => privateStation?.Descending == true || _startup != null;

    private void BeginStartup()
    {
        if (DisplayServer.GetName() == "headless") return;
        _startupRendered = false;
        _landingProgress = 0;
        _landed = false;
        if (_startup != null) return;
        _startupLayer = new CanvasLayer { Layer = 200, Name = "Startup" };
        AddChild(_startupLayer);
        _startup = new UI.StartupView();
        _startupLayer.AddChild(_startup);
        _startup.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
    }

    private void EndStartup()
    {
        _startupLayer?.QueueFree();
        _startupLayer = null;
        _startup = null;
    }

    private bool WaitingForWorld()
    {
        if (_startup == null) return false;
        if (_net.State is LinkState.Reconnecting or LinkState.Failed)
        {
            string message = _net.State == LinkState.Failed ? "Connection failed" : "Reconnecting…";
            _startup.ShowStage(message + (CanLeaveToSelect() ? "   Esc to return to characters" : "   Esc to quit"),0);
            if (Godot.Input.IsKeyPressed(Key.Escape))
            {
                if (CanLeaveToSelect()) LeaveToSelect();
                else GetTree().Quit();
            }
            return true;
        }
        bool ready = privateStation != null || (_landed && _landingWork == null && _worldBuilt);
        if (ready && _startupRendered)
        {
            EndStartup();
            return false;
        }
        _startupRendered = ready;
        _startup.ShowStage(ready ? "Ready" : _landingProgress switch {
            0 => "Connecting to server…",
            < 20 => "Preparing the sky…",
            < 35 => "Building terrain…",
            < 42 => "Placing surface details…",
            < 65 => "Loading settlements…",
            _ => "Preparing crew and equipment…"
        }, ready ? 100 : _landingProgress);
        return !ready;
    }

    // Preserve wire order. Godot scene mutations must stay on the main thread.
    // Visible logins use the same incremental preparation as shuttle arrivals.
    private void LoadStage(IEnumerable<int> work)
    {
        if (LoadingSurface)
            _landingWork = work.GetEnumerator();
        else
            foreach (int _ in work) { }
    }

    private bool PumpLanding()
    {
        if (_landingWork == null) return true;
        ulong start = Time.GetTicksUsec();
        while (_landingWork.MoveNext())
        {
            // -1 waits for an in-flight parse without advancing the bar.
            if (_landingWork.Current == -1) return false;
            _landingProgress = System.Math.Max(_landingProgress, _landingWork.Current);
            if (_landingProgress < 42 || Time.GetTicksUsec() - start >= 7000) return false;
        }
        _landingWork.Dispose();
        _landingWork = null;
        return true;
    }

    private IEnumerable<int> PrepareArrival(Snapshot snapshot)
    {
        for (int i = 0; i < snapshot.Entities.Length; i++)
        {
            var row = snapshot.Entities[i];
            if (row.Id != _net.EntityId || row.ParentId != 0)
            {
                foreach (string model in _views.ArrivalModels(row.Id))
                {
                    foreach (bool _ in _assets.PrepareModel(model)) yield return -1;
                    _assets.MakeFirst(model);
                }
                ulong start = Time.GetTicksMsec();
                _views.PrepareArrival(row.Id);
                if (_boardCheck && Time.GetTicksMsec() - start > 80)
                    GD.Print($"Descent model {_views.LabelOf(row.Id)}: {Time.GetTicksMsec()-start} ms");
            }
            yield return 65 + 32 * (i+1) / snapshot.Entities.Length;
        }
        // Let the public camera and the first weapon render under cover before revealing them.
        if (CanShoot && !string.IsNullOrEmpty(_character.Held))
        {
            string held = _character.Held;
            string asset = _views.Defs.ItemAsset(held);
            foreach (bool _ in _assets.PrepareModel(asset)) yield return -1;
            _viewModel.Hold(asset, _views.Defs.HoldSuffix(held));
        }
        _fps.PlaceCamera(_predictor.Smooth.Pos);
        for (bool more = true; more;)
        {
            more = _views.ReadNear(snapshot, _camera);
            yield return 98;
        }
        _views.Render(_timeline,_net.EntityId,_camera);
        _views.PlaceSeated();
        yield return 100;
    }

    private bool FinishLanding(double delta)
    {
        if (_net.State != LinkState.Joined)
        {
            CloseStation();
            return false;
        }
        return privateStation.AdvanceFlight(delta,_landingProgress) && _landingWork == null && _landed;
    }
}
