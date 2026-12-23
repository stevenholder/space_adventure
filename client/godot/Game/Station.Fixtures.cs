using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private void Furnish()
    {
        Lounge();
        // Recessed deck grilles flank the clear path to the pressure door.
        foreach (float x in new[]{6.78f,9.22f})
        {
            Part(x,.006f,14.98f,.31f,.012f,5.78f,Black);
            for (int i=0;i<58;i++) Part(x,.015f,12.13f+i*.1f,.29f,.02f,.04f,Steel);
        }

        SalvageBay();

        FabricationBay();
        Range();
        ShuttleDock();
    }
}
