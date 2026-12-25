// Grab and drag (docs/MOVES.md): V takes hold of the downed player in front of
// us and lets go again. The server says who has whom; while we drag, both
// hands are full and we walk at its drag speed.

using System.Buffers.Binary;
using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private uint _dragging;     // whom we drag, 0 for nobody
        private bool _selfStill;    // down, and past crawling or in somebody's hands
        private bool _rigGrab;      // the rig presses V

        private void OnDragEvent(EventMsg ev)
        {
            if (ev.Data == null || ev.Data.Length < 4) return;
            uint held = BinaryPrimitives.ReadUInt32LittleEndian(ev.Data);
            _views.OnDrag(ev.EntityId, held);
            if (ev.EntityId != _net.EntityId) return;
            _dragging = held;
            if (held == 0) return;
            CloseAllPanels();
            RvReset(true);
        }

        /// <summary>-uiPanel grab.</summary>
        private async System.Threading.Tasks.Task GrabNearest()
        {
            EntityView v = null;
            for (double until = Clock.Now + 20; v == null && Clock.Now < until; await Wait(0.25)) v = Nearest(b => b.Type == EntityType.Player && _downedIds.Contains(b.Id));
            if (v == null) { GD.Print("ui: grab: nobody is down"); return; }
            Vector3 p = v.Root.GlobalPosition;
            _fps.FaceToward(Eye, p + Frame.Up(p) * 0.3f);
            await Wait(1.0);
            _rigGrab = true;
            await Wait(1.0);
            GD.Print($"ui: grab: target {_interact.Target}, dragging {_dragging}, '{DragLine() ?? _interact.Notice}'");
        }

        private void DragInput(ref LocalInput li)
        {
            bool key = _input.Pressed(Binds.Of("grab")) || _rigGrab;
            _rigGrab = false;
            if (key && _seat == 0 && !_selfDowned && !_hud.Dead && !ModalOpen && !_map.Open)
            {
                if (_dragging != 0) _net.Send(Encode.Cmd(NextCmdSeq(), Op.LetGo, "{}"));
                else if (_interact.Target is uint t and not 0 && _downedIds.Contains(t) && _views.TryGet(t, out EntityView v) && v.Type == EntityType.Player)
                    _net.Send(Encode.Cmd(NextCmdSeq(), Op.Grab, $"{{\"target\":{t}}}"));
            }
            if (_dragging == 0) return;
            li.FirePressed = false;
            li.RollPressed = false;
            li.InteractPressed = false;
            li.InteractHeld = false;
        }

        /// <summary>The line under the reticle while we drag somebody; null: we do not.</summary>
        private string DragLine() => _dragging == 0 ? null : _interact.Notice != "" && Clock.Now <= _noticeUntil ? _interact.Notice
            : $"{Binds.Name(Binds.Of("grab"))}  ·  let go of {NameOf(_dragging)}";
    }
}
