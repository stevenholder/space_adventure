using Godot;

namespace SpaceAdventure.Game;

// One plate bundle shuttles between the guarded hoppers. The shared server
// timeline keeps the lift in phase for late arrivals. Never move a gather node.
internal sealed class ReclaimCrane
{
    private readonly Node3D bridge, trolley = new(), magnet = new(), bale = new();
    private readonly Node3D[] lines = new Node3D[4];
    private readonly OmniLight3D lamp = new() { OmniRange=3.2f, LightEnergy=1.35f };

    public ReclaimCrane(Node3D parent, AssetRegistry assets, HavenPort port)
    {
        bridge=parent;
        void Fit(Node3D part,string name)
        {
            bridge.AddChild(part);
            assets.Attach("struct.reclaim."+name, part, holder => port.Finish(holder,false));
        }
        Fit(trolley,"trolley");
        Fit(magnet,"magnet");
        Fit(bale,"bale");
        var cable = new CylinderMesh { Height=1, TopRadius=.027f, BottomRadius=.027f, RadialSegments=6,
            Material=new StandardMaterial3D { AlbedoColor=new Color("252e38"), Metallic=.55f } };
        for (int i=0;i<lines.Length;i++)
        {
            lines[i]=new MeshInstance3D { Mesh=cable };
            bridge.AddChild(lines[i]);
        }
        lamp.Position=new(.72f,.54f,0);
        magnet.AddChild(lamp);
        Pose(0);
    }

    public void Pose(double seconds)
    {
        if (bridge.GetViewport().GetCamera3D() is Camera3D eye &&
            eye.GlobalPosition.DistanceSquaredTo(bridge.GlobalPosition)>180*180) return;
        float t=(float)(seconds%40);
        float side=t<20 ? 1 : -1;
        t%=20;
        // Approach, energise, raise, traverse, set down, release and retract.
        float z=side*5.85f*(1-2*Mathf.SmoothStep(6,13,t));
        float lift=Mathf.SmoothStep(2.8f,5.8f,t)-Mathf.SmoothStep(13.2f,16.2f,t);
        float cargoTop=1.96f+3.81f*lift;
        float head=cargoTop+2.38f*(1-Mathf.SmoothStep(0,2,t)+Mathf.SmoothStep(17,19,t));
        trolley.Position=new(0,7.34f,z);
        magnet.Position=new(0,head,z);
        bale.Position=new(0,cargoTop,z);
        lamp.LightColor=t is >=2 and <17 ? new Color("ffc04a") : new Color("74efce");
        float bottom=head+.73f;
        for(int i=0;i<lines.Length;i++)
        {
            lines[i].Position=new(i<2 ? -.5f : .5f,(bottom+7.33f)*.5f,z+(i%2==0 ? -.43f : .43f));
            lines[i].Scale=new(1,7.33f-bottom,1);
        }
    }
}
