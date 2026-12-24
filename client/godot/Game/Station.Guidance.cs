using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using Goal = SpaceAdventure.Game.UI.FrontierHud.Objective;

namespace SpaceAdventure.Game;

public partial class Station
{
    private FrontierHud guidance;
    private bool expanded;
    private static readonly Vector3[] Doors = { new(8,0,12), new(14,0,6), new(26,0,6), new(36,0,12) };

    // Travel through the bulkhead openings in route order, including backtracking.
    private static int Bay(Vector3 pos) => pos.Z >= 12 ? (pos.X < 20 ? 0 : 4)
        : pos.X < 14 ? 1 : pos.X < 26 ? 2 : 3;

    private Vector3 Waypoint(int destination)
    {
        var pos = walker.Position;
        int here = Bay(pos);
        if (step == "skipped" && here == 0) return new(21,0,18);
        if (here != destination)
        {
            int direction = here < destination ? 1 : -1;
            int door = direction > 0 ? here : here-1;
            var point = Doors[door];
            // Aim beyond the threshold so the bearing never flips while crossing.
            if (point.DistanceTo(pos) < 1.35f)
                point += direction * (door == 0 ? Vector3.Forward : door == 3 ? Vector3.Back : Vector3.Right);
            return point;
        }
        return destination switch {
            1 => new(8,0,3.8f), 2 => new(20,0,3.8f), 3 => new(32,0,1), _ => new(39,0,18)
        };
    }

    private string PartsSummary(string bag)
    {
        if (recipe == null) return "Parts recovered.";
        int owned = 0, required = 0;
        foreach (var part in recipe.Inputs)
        {
            required += part.Qty;
            owned += Mathf.Min(part.Qty,trainee.Count(part.Item));
        }
        return $"{owned} / {required} parts in your backpack  [{bag}]";
    }

    public bool HideMarkers;
    private string RouteHint(string place) => HideMarkers
        ? $"Find the {place}." : $"Follow the diamond to the {place}.";

    private Goal CurrentGoal()
    {
        string bag = Bind("bags");
        if (workshop != null && step == "salvage")
            return new(1,"02   /   SALVAGE BAY","Recover pistol parts",
                $"Close the backpack with {bag}.",RouteHint("motor"),"","");
        if (step == "salvage")
            return new(1, "02   /   SALVAGE BAY", "Recover pistol parts",
                NearMotor ? $"Press {UseKey} to reclaim the components." : RouteHint("motor"),
                "Collect four parts for a Pocket Pulser.", NearMotor ? UseKey : "", "Reclaim parts");
        if (step is "bench" or "crafting")
            return new(2, "03   /   FABRICATION BAY", "Craft the Pocket Pulser",
                step == "crafting" ? "Stay close while the bench runs." :
                workshop != null && craftButton != null ? "Click Craft on the pistol recipe." :
                NearBench ? $"Press {UseKey} to use the workbench." : RouteHint("workbench"),
                step == "crafting" ? "Your pistol will go into your backpack." : PartsSummary(bag),
                NearBench && step == "bench" ? UseKey : "", "Open workbench");
        if (step == "equip")
            return new(3, "03   /   FABRICATION BAY", "Equip your pistol",
                locker != null ? "Find the pistol in your backpack." : recipe != null ? $"Open your backpack with {bag}." : $"Press {UseKey} to equip the pistol.",
                recipe != null ? "Right-click the Pocket Pulser icon." : "The Pocket Pulser is in your backpack.",
                recipe != null ? bag : UseKey, recipe != null ? "Open backpack" : "Equip pistol");
        if (step == "range")
        {
            int count = System.Numerics.BitOperations.PopCount((uint)hits);
            bool empty = loaded+reserve == 0;
            return new(4, "04   /   FIRING RANGE", $"Hit all three targets   {count} / 3",
                !AtLine ? RouteHint("firing line") :
                empty ? $"Press {UseKey} for free practice cells." :
                loaded == 0 ? $"Press {Bind("reload")} to load your pistol." : "Hold right click to aim. Left click fires.",
                !AtLine ? "Pocket Pulser equipped." : "Hit each target once and reload once.",
                !AtLine ? "" : empty ? UseKey : loaded == 0 ? Bind("reload") : "",
                empty ? "Collect practice cells" : "Reload Pocket Pulser");
        }
        if (replay)
            return new(5,"TRAINING REPLAY","Practice complete","Your colony gear is unchanged.",
                "Leave the station to return.","F10","Leave station",step == "qualified");
        return new(5,"05   /   SHUTTLE DOCK","Board the shuttle",
            !AtDock ? RouteHint("shuttle") : starterCells == 0 ? "Press P to preview your descent." :
            boardConfirm ? "Press Enter to confirm boarding." : $"Press {UseKey} to review your starter kit.",
            "Destination   /   Colony 01", AtDock && starterCells > 0 ? UseKey : "", "Review kit and board",step == "qualified");
    }

    private void UpdateGuidance(bool free)
    {
        if (guidance == null)
        {
            guidance = new FrontierHud();
            AddChild(guidance);
            guidance.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        }
        guidance.Visible = locker == null && cue != SceneCue.Approach && !Descending;
        if (!guidance.Visible) return;
        var goal = CurrentGoal();
        bool offline = Link != null && Link.State != LinkState.Joined;
        string status = offline ? "Reconnecting to training station…" :
            volumeShown > 0 ? $"Volume  {Volume(0)*100:0}%    /    -  +  Change" :
            free && workshop == null ? "Click to resume    /    -  +  Volume    /    F5  Recover    /    F10  Leave" :
            CanReviewRecipe && workshop == null ? $"{UseKey}  Review pistol recipe" :
            CanSkip ? (confirm ? "Enter  Confirm skip to dock    /    Esc  Cancel" : $"{UseKey}  Skip training") :
            busy switch {
                "gather" => "Reclaiming parts…",
                "craft" => "Fabricating Pocket Pulser…",
                "reload" => "Reloading…",
                _ when AtDock && !replay => boardNotice == null ? DockHint : boardNotice + "\n" + DockHint,
                _ => ""
            };

        int bay = HideMarkers ? 0 : step switch {
            "salvage" when !NearMotor => 1,
            "bench" when !NearBench => 2,
            "range" when !AtLine => 3,
            "qualified" or "skipped" when !AtDock && !replay => 4,
            _ => 0
        };
        Vector3 offset = bay == 0 ? Vector3.Zero : Waypoint(bay)-walker.Position;
        float? heading = bay == 0 ? null : Mathf.RadToDeg(Mathf.Atan2(offset.X,-offset.Z));
        string destination = bay switch { 1 => "Salvage", 2 => "Fabrication", 3 => "Range", _ => "Shuttle" };
        if (bay != 0 && Bay(walker.Position) != bay) destination += " route";
        int magazine = recipe == null ? 0 : trainee.Defs.Item(recipe.Output.Item)?.Weapon?.Magazine ?? 0;
        guidance.Present(new(goal, Mathf.PosMod(-walker.RotationDegrees.Y,360),heading,destination,
            offset.Length(),expanded,workshop != null,step == "range",loaded,reserve,magazine,hits,reloaded,status,
            $"{Bind("forward")} {Bind("left")} {Bind("back")} {Bind("right")}",Bind("bags"),Bind("journal")));
    }
}
