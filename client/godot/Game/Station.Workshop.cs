using Godot;
using SpaceAdventure.Game.UI;
using SpaceAdventure.Net;
using System.Text.Json;
using Input = Godot.Input;

namespace SpaceAdventure.Game;

public partial class Station
{
    public Icons WorkshopIcons;
    public System.Func<Camera3D, Node, ViewModel> MakeArms;
    private ViewModel pistol;
    // Never attach the player's public inventory, drop handlers or shop to this panel.
    private readonly Character trainee = new();
    private RecipeDef recipe;
    private RecipeDef SuggestedRecipe => trainee.Defs.Recipes?.Find(r =>
        r.Id.StartsWith("training.") && trainee.Count(r.Output.Item) == 0) ?? recipe;
    private string OrderName => trainee.Defs.Recipes?.Find(r => r.Id == order?.Recipe)?.Name ?? "order";
    private Control workshop;
    private Button craftButton;
    public AssetRegistry WorkshopAssets;
    public Character Pilot;
    private EquipmentLocker locker;
    private bool reloaded;

    private void ReadWorkshop(JsonElement state, string previous)
    {
        bool reset = state.GetProperty("Reset").GetBoolean();
        if (reset)
        {
            trainee.Name = Pilot?.Name ?? "";
            trainee.Body = Pilot?.Body ?? "char.player";
            trainee.Skin = Pilot?.Skin ?? "";
            trainee.Suit = Pilot?.Suit ?? "";
            trainee.Hair = Pilot?.Hair ?? "";
            trainee.Defs = state.TryGetProperty("Workshop", out var data) ? Defs.Parse(data.GetRawText()) : Defs.Empty;
            recipe = trainee.Defs.Recipes?.Find(r => r.Id == "recipe.weapon.sidearm");
        }
        reloaded = state.GetProperty("Reloaded").GetBoolean();
        if (!reset && step == previous && step != "salvage") return;
        if (reset || step != previous) CloseWorkshop();
        if (recipe == null) return;
        trainee.Primary = "";
        var bag = state.GetProperty("Bag");
        trainee.OnWallet("{\"inventory\":" + (bag.ValueKind == JsonValueKind.Array ? bag.GetRawText() : "[]") + "}");
        if (step is "range" or "qualified" && trainee.Inventory?.Length == 1)
        {
            trainee.Primary = trainee.Inventory[0].Display;
            trainee.EquippedInst["primary"] = trainee.Inventory[0];
        }
    }

    private void CloseWorkshop()
    {
        if (workshop == null) return;
        Sound?.Play("ui.close");
        workshop.Hide();
        workshop.QueueFree();
        workshop = null;
        craftButton = null;
        locker = null;
        Input.MouseMode = Input.MouseModeEnum.Captured;
    }

    private bool CanReviewRecipe => recipe != null && NearBench && busy == "" &&
        step is "equip" or "range" or "qualified";

    private void ShowWorkshop(bool bench)
    {
        if (workshop != null || recipe == null) return;
        Sound?.Play("ui.open");
        confirm = false;
        ShowCue(SceneCue.None);
        Input.MouseMode = Input.MouseModeEnum.Visible;
        if (!bench)
        {
            locker = new EquipmentLocker(this,trainee,WorkshopIcons,WorkshopAssets) {
                Recipe = step == "bench" ? SuggestedRecipe : recipe, Close = CloseWorkshop,
                Goal = step switch {
                    "salvage" => "Reclaim the missing parts at 02 Salvage.",
                    "bench" => $"Use the workbench at 03 Fabrication  [{UseKey}].",
                    "crafting" => $"Collect the {OrderName} from the green tray when ready.",
                    "equip" => "Equip the Pocket Pulser in your Primary slot.",
                    "qualified" or "skipped" => "Board the shuttle at 05 Dock.",
                    _ => "Pocket Pulser equipped. Head to 04 Range."
                },
                Equip = (item,slot) => {
                    if (step != "equip" || busy != "" || slot != "primary" || item.item != recipe.Output.Item) return;
                    SendStation("equip");
                    CloseWorkshop();
                }
            };
            workshop = locker.Root;
            locker.Show(false);
            return;
        }
        bool review = CanReviewRecipe;
        if (review && LogWalk) Note($"Recipe reviewed, step={step}");
        workshop = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        AddChild(workshop);
        workshop.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
        var selected = step == "bench" ? SuggestedRecipe : recipe;
        var benchView = new BenchView(workshop, trainee, new SkillSheet(), WorkshopIcons, null, null) {
            Focus = selected, Review = review, CloseFocus = CloseWorkshop,
            CraftFocus = () => {
                if (step == "bench" && NearBench && busy == "") SendStation("craft", selected.Id);
                CloseWorkshop();
            },
            Status = review ? $"Assembly time   {CraftRules.Seconds(recipe.Seconds)}    /    Craft another at a surface workbench." :
                step == "salvage" ? $"Missing parts   /   Return to the {SalvageName} in 02 Salvage." :
                "Collect your pistol from the green output tray."
        };
        if (step == "bench" && selected != recipe)
        {
            benchView.Status = "Training press   /   1 scrap per part. Collect each part from the green tray.";
            benchView.FocusChoices = trainee.Defs.Recipes.FindAll(r => r.Id.StartsWith("training."));
            benchView.SelectFocus = part => {
                selected = benchView.Focus = part;
                Sound?.Play("ui.click");
                benchView.Rebuild();
                craftButton = benchView.FocusButton;
            };
        }
        var bag = new EquipmentLocker(workshop, trainee, WorkshopIcons, WorkshopAssets) {
            Recipe = selected, Paired = true, Close = CloseWorkshop,
            Goal = "Select a recipe at the workbench to check its materials."
        };
        bag.Show(false);
        benchView.ShowFocus();
        craftButton = benchView.FocusButton;
    }
}
