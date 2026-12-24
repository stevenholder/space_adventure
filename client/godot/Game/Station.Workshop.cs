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
    private PanelContainer workshop;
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
        if (!reset && step == previous) return;
        CloseWorkshop();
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

    private void ShowWorkshop(bool bench, bool inspect = false)
    {
        if (workshop != null || recipe == null) return;
        Sound?.Play("ui.open");
        confirm = false;
        ShowCue(SceneCue.None);
        Input.MouseMode = Input.MouseModeEnum.Visible;
        if (!bench)
        {
            locker = new EquipmentLocker(this,trainee,WorkshopIcons,WorkshopAssets) {
                Recipe = recipe, Close = CloseWorkshop,
                Goal = step switch {
                    "salvage" => "Reclaim the missing parts at 02 Salvage.",
                    "bench" => $"Use the workbench at 03 Fabrication  [{UseKey}].",
                    "equip" => "Equip the Pocket Pulser in your Primary slot.",
                    _ => "Pocket Pulser equipped. Head to 04 Range."
                },
                Equip = (item,slot) => {
                    if (step != "equip" || busy != "" || slot != "primary" || item.item != recipe.Output.Item) return;
                    SendStation("equip");
                    CloseWorkshop();
                }
            };
            workshop = locker.Root;
            locker.Show(inspect);
            return;
        }
        workshop = Styles.Panel(0);
        workshop.AddThemeStyleboxOverride("panel", FrontierHud.Surface());
        workshop.CustomMinimumSize = new(750, 0);
        AddChild(workshop);
        workshop.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center);
        workshop.GrowHorizontal = workshop.GrowVertical = Control.GrowDirection.Both;
        var body = Styles.Body(workshop);
        body.AddThemeConstantOverride("separation", 17);
        var top = Styles.Row();
        top.AddChild(Styles.Grow(FrontierHud.Line("03    /    Workbench", 29)));
        var close = new Button { Text = "Close   [Esc]" };
        close.Pressed += CloseWorkshop;
        close.AddThemeFontSizeOverride("font_size",17);
        close.CustomMinimumSize = new(126,40);
        top.AddChild(close);
        body.AddChild(top);
        body.AddChild(Styles.Rule());
        bool review = CanReviewRecipe;
        if (review && LogWalk) Note($"Recipe reviewed, step={step}");
        body.AddChild(FrontierHud.Line(review ? $"{recipe.Name}   /   Recipe" : "Craft the Pocket Pulser", 22, true));
        if (review || step is "bench" or "salvage")
        {
            var parts = new GridContainer { Columns = 2 };
            parts.AddThemeConstantOverride("h_separation", 12);
            parts.AddThemeConstantOverride("v_separation", 12);
            foreach (var part in recipe.Inputs)
            {
                int have = trainee.Count(part.Item);
                var tile = new PanelContainer();
                tile.AddThemeStyleboxOverride("panel",FrontierHud.Surface(false));
                var row = Styles.Row(12);
                row.AddChild(Styles.Grow(FrontierHud.Line(trainee.Defs.ItemName(part.Item),19)));
                row.AddChild(FrontierHud.Line(review ? $"× {part.Qty}" : $"{have} / {part.Qty}",19,review || have >= part.Qty));
                tile.AddChild(row);
                parts.AddChild(Styles.Grow(tile));
            }
            body.AddChild(parts);
            if (!review)
            {
                var list = new CraftList(trainee, new SkillSheet(), WorkshopIcons, null, null);
                var card = list.RecipeCard(recipe, "bench", () => {
                    if (step == "bench" && NearBench && busy == "") SendStation("craft");
                    CloseWorkshop();
                }, out craftButton);
                body.AddChild(card);
                if (craftButton != null)
                {
                    craftButton.AddThemeFontSizeOverride("font_size", 22);
                    craftButton.CustomMinimumSize = new(112, 54);
                }
            }
        }
        body.AddChild(FrontierHud.Line(review
            ? $"Assembly time   {CraftRules.Seconds(recipe.Seconds)}    /    Craft another at a surface workbench."
            : $"The finished pistol goes to your backpack  [{Bind("bags")}]", 17));
    }
}
