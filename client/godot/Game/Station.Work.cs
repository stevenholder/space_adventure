using Godot;
using System.Text.Json;

namespace SpaceAdventure.Game;

public partial class Station
{
    private const int Shelf = 3;
    private static readonly Vector3[] ModulePoints = {
        new(8,0,4.75f), new(2.34f,0,1.5f), new(11.28f,0,1.5f), new(12.66f,0,1.5f)
    };
    private static readonly string[] ModuleNames = { "motor", "satellite", "regulator", "magazine on the returns shelf" };
    private readonly Node3D[] covers = new Node3D[ModulePoints.Length];
    private readonly Label3D[] plaques = new Label3D[ModulePoints.Length];
    private int salvaged;
    private int ModuleIndex
    {
        get
        {
            if (busy == "gather") return workingModule;
            int nearest = 0;
            float best = float.PositiveInfinity;
            for (int i = 0; i < ModulePoints.Length; i++)
            {
                if ((salvaged & (1 << i)) != 0) continue;
                float distance = walker.Position.DistanceSquaredTo(ModulePoints[i]);
                if (distance >= best) continue;
                nearest = i;
                best = distance;
            }
            return nearest;
        }
    }
    private Vector3 SalvagePoint => ModulePoints[ModuleIndex];
    private string SalvageName => ModuleNames[ModuleIndex];
    private Control workBar;
    private WorkEffect effect;
    private BasicBench fabricator;
    private BenchOrder order;
    private string workNotice, workLabel;
    private float workNoticeTime;
    private int workingModule;
    private int shotSalvage;
    private string shotAssembly;
    private int shotReload;

    private void BuildModules()
    {
        ShelfSalvage(1);
        ShelfSalvage(2);
        // Rack R02, middle shelf. The magazine is ready to take.
        float sx = ModulePoints[Shelf].X;
        var mag = WorkEffect.Box(this,new(.24f,.42f,.16f),new Color("415468"),false);
        covers[Shelf] = mag;
        mag.Position = new(sx,1.46f,1.46f);
        WorkEffect.Box(mag,new(.24f,.05f,.17f),Navy,false).Position = new(0,-.185f,0);
        WorkEffect.Box(mag,new(.19f,.045f,.17f),Yellow,false).Position = new(0,.185f,0);
        for (int j = 0; j < 4; j++)
            WorkEffect.Box(mag,new(.11f,.02f,.014f),Navy,false).Position = new(0,.09f-j*.06f,.08f);
        InteractionOutline.Attach(mag,.007f);
        WorkEffect.Box(this,new(.82f,.12f,.04f),Navy,false).Position = new(sx,1.18f,1.68f);
        plaques[Shelf] = Sign("MAGAZINE",sx,1.18f,1.71f,0,.052f,Light);
    }

    private void SyncWork(JsonElement state, string oldBusy)
    {
        if (recipe == null) return;
        int prior = salvaged;
        salvaged = state.TryGetProperty("Salvaged", out var mask) ? mask.GetInt32()
            : (1 << Mathf.Min(trainee.UsedSlots, covers.Length)) - 1;
        for (int i = 0; i < covers.Length; i++)
        {
            bool active = step == "salvage" && (salvaged & (1 << i)) == 0;
            covers[i].Visible = active;
            foreach (var edge in edges[i]) edge.Visible = active;
            if (i == 0) continue;
            plaques[i].Modulate = active ? Light : new Color("8094a0");
            plaques[i].Text = !active ? (i == Shelf ? "EMPTY" : "STRIPPED") : i == Shelf ? "MAGAZINE" : ModuleNames[i].ToUpperInvariant();
        }
        if (((salvaged & ~prior) & (1 << Shelf)) != 0 && !state.GetProperty("Reset").GetBoolean())
        {
            Sound?.Play("ui.objective");
            workNotice = "Recovered  " + trainee.Defs.ItemName("comp.magazine");
            workNoticeTime = 2.4f;
            if (LogWalk) Note(workNotice);
        }
        if (step == "crafting" && state.TryGetProperty("Order",out var job))
        {
            if (order == null || state.GetProperty("Reset").GetBoolean() || (order.Ready && job.GetProperty("Remaining").GetDouble() > 0))
            {
                order = JsonSerializer.Deserialize<BenchOrder>(job.GetRawText());
                fabricator.Present(order,trainee.Defs,WorkshopAssets);
                if (LogWalk) Note("Bench order started or restored");
            }
        }
        else if (order != null)
        {
            order = null;
            fabricator.Present(null,trainee.Defs,WorkshopAssets);
            if (step == "equip" && LogWalk) Note("Pistol collected");
        }
        if (busy == oldBusy) return;
        if (oldBusy == "gather")
        {
            pistol?.StopGather();
            if (IsInstanceValid(effect)) effect.QueueFree();
            effect = null;
            bool collected = (salvaged & (1 << workingModule)) != 0;
            workNotice = collected ? "Recovered  Scrap   +1" :
                "Interrupted   /   Stand still and try again";
            workNoticeTime = 2.4f;
            if (LogWalk) Note(workNotice);
        }
        if (busy != "gather") return;
        workNoticeTime = 0;
        workBar ??= WorkBar.Create(this);
        float duration = state.GetProperty("Duration").GetSingle();
        workingModule = state.TryGetProperty("Module", out var target) && target.GetInt32() is >= 1 and <= 3
            ? target.GetInt32() - 1 : 0;
        workLabel = "SALVAGING   " + SalvageName.ToUpperInvariant();
        pistol?.StartGather(duration,null,ViewModel.BarWork.Pry);
        effect = WorkEffect.Start(this,StripPoint(workingModule),duration,pistol);
        if (LogWalk) Note(workLabel);
    }

    private void TickWork(float delta)
    {
        workNoticeTime -= delta;
        if (fabrication != null && (order == null || order.Ready))
        {
            Sfx.Stop(fabrication,.2f);
            fabrication=null;
            if (order?.Ready == true) Sound?.Play("ui.objective");
        }
        float u = order?.Progress ?? (IsInstanceValid(effect) ? effect.Progress : 1);
        if (SessionCheck && busy == "gather" && u is > .32f and < .72f && pistol?.Prying != true)
            Fail("salvage needs both hands on the pry bar");
        if (WorkshopShots != null && DisplayServer.GetName() != "headless" && u > .55f && u < .95f &&
            ((busy == "gather" && (shotSalvage & (1<<workingModule)) == 0) || (order != null && shotAssembly != order.Recipe)))
        {
            if (busy == "gather") shotSalvage |= 1<<workingModule;
            else shotAssembly = order.Recipe;
            using var image = GetViewport().GetTexture().GetImage();
            image.SavePng(System.IO.Path.Combine(WorkshopShots,(order == null ? ModuleNames[workingModule] : "craft-" + order.Recipe) + ".png"));
        }
        if (WorkshopShots != null && busy == "reload" && pistol != null && DisplayServer.GetName() != "headless")
        {
            float t = pistol.ReloadProgress;
            int phase = t switch { >= .41f and < .49f => 1, >= .595f and < .71f => 2, >= .76f and < .83f => 3, _ => 0 };
            if (phase > shotReload)
            {
                shotReload = phase;
                using var frame = GetViewport().GetTexture().GetImage();
                frame.SavePng(System.IO.Path.Combine(WorkshopShots, $"reload-{phase}.png"));
            }
        }
        WorkBar.Set(workBar,busy == "gather" ? u : -1,workLabel);
        for (int i = 0; i < Shelf; i++)
            covers[i].Position = Vector3.Back * (busy == "gather" && i == workingModule ? u * .095f : 0);
    }
}
