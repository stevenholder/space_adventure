using Godot;
using SpaceAdventure.Net;
using System.Buffers.Binary;
using System.Text.Json;
using Input = Godot.Input;

namespace SpaceAdventure.Game;

// The public world stays outside this viewport, even if a previous character
// visited the planet. The connection keeps its normal ping and reconnect loop.
public partial class Boot
{
    private Station privateStation;
    private SubViewportContainer stationScreen;

    private void StationFrame(byte[] frame)
    {
        if (privateStation?.Descending == true) CloseStation();
        if (privateStation == null)
        {
            _ui.Root.Visible = false;
            stationScreen = new SubViewportContainer { Stretch = true };
            AddChild(stationScreen);
            stationScreen.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            var view = new SubViewport { OwnWorld3D = true };
            stationScreen.AddChild(view);
            privateStation = new Station {
                Link = _net,
                BoardCheck = Flag("-stationBoardCheck") && new System.Uri(_serverUrl).IsLoopback,
                SessionCheck = (Flag("-stationSessionCheck") || Flag("-stationBoardCheck")) && new System.Uri(_serverUrl).IsLoopback
            };
            view.AddChild(privateStation);
        }
        privateStation.Receive(frame);
    }

    private void CloseStation()
    {
        if (privateStation == null) return;
        _landingWork?.Dispose();
        _landingWork = null;
        stationScreen.QueueFree();
        privateStation = null;
        stationScreen = null;
        _ui.Root.Visible = true;
    }
}

public partial class Station
{
    public NetClient Link;
    public bool SessionCheck, BoardCheck;
    private bool boardConfirm, boarding;
    private int starterCells;
    private string boardNotice;
    private double boardWait;
    private string step, busy;
    private double nextAction;

    // Loopback-only two-client smoke check. Walk the real capsule and submit
    // ordinary actions. There are no test grants or special server commands.
    private void CheckSession(double delta)
    {
        if (step == "qualified" && hits == 7 && loaded + reserve == 0)
        {
            if (BoardCheck && AtDock)
            {
                if (!boarding) { OnlineKey(Key.E); OnlineKey(Key.Enter); }
                return;
            }
            GD.Print("PRIVATE STATION PASS: salvage, craft, equip, reload, three targets and qualification");
            SetPhysicsProcess(false);
            GetTree().Quit();
            return;
        }
        Vector3 target = step switch {
            "salvage" => Route[0],
            "range" => walker.Position.X < 31.99f ? Route[2] : Route[3],
            _ => Route[1]
        };
        var diff = target - walker.Position;
        if (diff.Length() > .01f)
        {
            Walk(diff.LimitLength(Speed * (float)delta));
            nextAction = .42;
            return;
        }
        nextAction -= delta;
        if (nextAction <= 0 && busy == "")
        {
            if (step != "range" || loaded + reserve == 0) OnlineKey(Key.E);
            else if (loaded == 0) OnlineKey(Key.R);
            else
            {
                int lane = (hits & 1) == 0 ? 0 : (hits & 2) == 0 ? 1 : 2;
                eye.LookAt(new Vector3(28.25f + lane * 3.75f, 2, -14.68f));
                SendStation("fire");
            }
            nextAction = .6;
        }
    }
    private bool replay;
    private int loaded, reserve, hits;
    private double sendAfter;
    private Vector3 lastSent;
    private Label sight;

    public void Receive(byte[] frame)
    {
        using var doc = JsonDocument.Parse(new System.ReadOnlyMemory<byte>(frame, 2, frame.Length - 2));
        var state = doc.RootElement;
        string next = state.GetProperty("Step").GetString();
        if (step != next) GD.Print($"Private station checkpoint: {next}");
        string previous = step;
        step = next;
        busy = state.GetProperty("Busy").GetString();
        loaded = state.GetProperty("Loaded").GetInt32();
        reserve = state.GetProperty("Reserve").GetInt32();
        hits = state.GetProperty("Hits").GetInt32();
        replay = state.GetProperty("Replay").GetBoolean();
        starterCells = state.TryGetProperty("StarterCells", out var kit) ? kit.GetInt32() : 0;
        if (boarding && state.TryGetProperty("Notice",out var message) && message.GetString() is { Length: > 0 } notice)
        {
            boardNotice = notice;
            boarding = false;
        }
        if (state.GetProperty("Reset").GetBoolean())
        {
            lastSent = walker.Position = new(state.GetProperty("X").GetSingle(), 0, state.GetProperty("Z").GetSingle());
            walker.RotationDegrees = new(0, step switch {
                "salvage" => 80, "skipped" or "qualified" => -90, _ => 0 }, 0);
            eye.Rotation = Vector3.Zero;
            confirm = boardConfirm = boarding = false;
            boardNotice = null;
        }
        if (previous != step || (cue == SceneCue.Approach && !AtDock))
        {
            ShowCue(step switch {
                "salvage" when previous == null => SceneCue.Arrival,
                "qualified" when previous == "range" => SceneCue.Certified,
                _ => SceneCue.None
            });
        }
        bypass = step == "skipped";
        if (sight == null)
        {
            sight = new Label { Text = "+", HorizontalAlignment = HorizontalAlignment.Center };
            sight.AddThemeFontSizeOverride("font_size", 29);
            sight.AddThemeConstantOverride("outline_size", 5);
            AddChild(sight);
            sight.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center);
        }
        sight.Visible = step == "range";
    }

    private void SendStation(string action)
    {
        if (Link.State != LinkState.Joined) return;
        Vector3 look = -eye.GlobalBasis.Z;
        byte[] body = JsonSerializer.SerializeToUtf8Bytes(new {
            Action = action, X = walker.Position.X, Z = walker.Position.Z,
            Aim = new[] { look.X, look.Y, look.Z }
        });
        var frame = new byte[body.Length + 2];
        BinaryPrimitives.WriteUInt16LittleEndian(frame, Msg.Station);
        body.CopyTo(frame, 2);
        Link.Send(frame);
    }

    private bool AtLine => walker.Position.Z < 2.4f && walker.Position.X > 26.5f && walker.Position.X < 37.5f;
    private bool CanSkip => AtGate && step is not ("skipped" or "qualified");

    private void OnlineKey(Key key)
    {
        if (boarding) return;
        if (key == Key.Escape) { confirm = boardConfirm = false; return; }
        if (AtDock && !replay && starterCells > 0)
        {
            if (key == Key.E) { boardNotice = null; boardConfirm = true; }
            if (key == Key.Enter && boardConfirm)
            {
                boardConfirm = false;
                boarding = true;
                boardWait = 6;
                SendStation("board");
            }
            return;
        }
        if (key == Key.Enter && confirm && CanSkip)
        {
            SendStation("skip");
            confirm = false;
        }
        if (key == Key.R && step == "range") SendStation("reload");
        if (key == Key.F5) SendStation("recover");
        if (key != Key.E || busy != "") return;
        if (CanSkip) { confirm = true; return; }
        if (step == "salvage") SendStation("gather");
        if (step == "bench") SendStation("craft");
        if (step == "equip") SendStation("equip");
        if (step == "range" && AtLine) SendStation("refill");
    }

    private const string SalvageHint = "WASD  Move    /    Mouse  Look    /    Find 02 Salvage";

    private string OnlineHint(double delta, bool free)
    {
        if (Link.State != LinkState.Joined) return "Reconnecting to training station…";
        if (!AtDock) { boardConfirm = false; boardNotice = null; }
        if (boarding && (boardWait -= delta) <= 0) boarding = false;
        sendAfter -= delta;
        if (sendAfter <= 0)
        {
            sendAfter = .18;
            if (walker.Position != lastSent)
            {
                lastSent = walker.Position;
                SendStation("move");
            }
            else if (busy != "") SendStation("poll");
        }
        if (cue == SceneCue.Approach) return "";
        if (free) return "Click to resume    /    F5  Recover    /    F10  Leave";
        if (CanSkip) return confirm ? "Enter  Confirm skip to dock    /    Esc  Cancel" : "E  Skip training";
        bool Near(float x) => walker.Position.DistanceTo(new Vector3(x,0,3.8f)) <= 3.5f;
        return busy switch {
            "gather" => "Reclaiming parts…",
            "craft" => "Fabricating Pocket Pulser…",
            "reload" => "Reloading…",
            _ => step switch {
                "salvage" => Near(8) ? "E  Reclaim four parts from the motor" : SalvageHint,
                "bench" => Near(20) ? "4/4 parts    /    E  Craft Pocket Pulser" : "4/4 parts    /    Go to 03 Fabrication",
                "equip" => "Pocket Pulser in bag    /    E  Equip",
                "range" when !AtLine => "Go to the firing line in 04 Range",
                "range" when loaded + reserve == 0 => "E  Collect practice cells",
                "range" when loaded == 0 => "R  Reload Pocket Pulser",
                "range" => $"Click to shoot    /    Targets {System.Numerics.BitOperations.PopCount((uint)hits)}/3    /    Cells {loaded} + {reserve}",
                _ when replay => "Replay complete    /    F10  Leave",
                _ => boardNotice == null ? DockHint : boardNotice + "\n" + DockHint
            }
        };
    }
}
