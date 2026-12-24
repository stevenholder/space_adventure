using Godot;
using System.Collections.Generic;

namespace SpaceAdventure.Game;

public partial class Station
{
    private readonly List<Node3D>[] edges = { new(), new(), new(), new() };
    private static readonly Color Copper = new("bd7046"), Alloy = new("acb9bd"), Rubber = new("15212b");
    private static Vector3 StripPoint(int i) => i == 0 ? new(8.14f,1.54f,4.53f) : ModulePoints[i] + new Vector3(0,1.65f,.13f);

    private static Node3D Mount(Node3D root, Vector3 pos)
    {
        var node = new Node3D { Position = pos };
        root.AddChild(node);
        return node;
    }

    private static MeshInstance3D Plate(Node3D parent, Vector3 pos, Vector3 size, Color paint)
    {
        var m = WorkEffect.Box(parent,size,paint,false);
        m.Position = pos;
        return m;
    }

    // Axial fittings face out of the rack, along local +Z.
    private static MeshInstance3D Drum(Node3D parent, Vector3 pos, float radius, float depth, Color paint, float back = -1)
    {
        var m = new MeshInstance3D {
            Mesh = new CylinderMesh { RadialSegments = 32, Rings = 1, Height = depth,
                TopRadius = radius, BottomRadius = back < 0 ? radius : back },
            MaterialOverride = new StandardMaterial3D { AlbedoColor = paint, Metallic = .55f, Roughness = .37f },
            Position = pos, RotationDegrees = new(90,0,0)
        };
        parent.AddChild(m);
        return m;
    }

    private void MotorSalvage(Node3D motor)
    {
        // Use the imported shell itself, including both end bells and sling collars.
        if (motor is MeshInstance3D mesh) edges[0].Add(InteractionOutline.Attach(mesh,.009f));
        foreach (var child in motor.FindChildren("*","MeshInstance3D",true,false))
            if (child is MeshInstance3D part && part.Name != "InteractionOutline")
                edges[0].Add(InteractionOutline.Attach(part,.009f));
        var shell = covers[0] = Mount(motor,Vector3.Zero);
        // Copper stator windings and two empty mounting rails behind the removable fins.
        for (int i=-10;i<=10;i++)
        {
            var coil = Drum(motor,new(i*.043f,0,0),.676f,.029f,i%4==0 ? Rubber : Copper);
            coil.RotationDegrees = new(0,0,90);
        }
        foreach (int side in new[]{-1,1})
        {
            Plate(motor,new(side*.475f,0,.67f),new(.053f,.41f,.055f),Rubber);
            foreach (float y in new[]{-.14f,.14f})
                Drum(motor,new(side*.475f,y,.704f),.021f,.02f,Alloy);
        }
        for (int i=-4;i<=4;i++)
        {
            float a=i*.155f;
            var strip = Mount(shell, new(0,.706f*Mathf.Sin(a),.706f*Mathf.Cos(a) + .053f));
            strip.Rotation = new(-a,0,0);
            Plate(strip,Vector3.Zero,new(1.016f,.108f,.026f),i==0 ? Yellow : Steel);
            Plate(strip,new(0,0,.025f),new(.94f,.027f,.044f),Navy);
        }
    }

    private void ShelfSalvage(int i)
    {
        float x=ModulePoints[i].X;
        var body=Mount(this,new(x,1.68f,1.18f));
        var removable=covers[i]=Mount(body,Vector3.Zero);
        bool dish=i==1;
        Plate(body,new(0,-.4f,0),new(.53f,.06f,.54f),Rubber);
        Plate(body,new(0,-.26f,0),new(.24f,.23f,.24f),Steel);
        var hub=Drum(body,Vector3.Zero,.247f,.38f,Navy);
        edges[i].Add(InteractionOutline.Attach(hub));
        Drum(body,new(0,0,.206f),.225f,.038f,Alloy);
        Drum(body,new(0,0,.228f),.189f,.016f,Rubber);
        for(int j=0;j<8;j++)
        {
            float a=j*Mathf.Tau/8;
            Drum(body,new(.144f*Mathf.Cos(a),.144f*Mathf.Sin(a),.248f),.024f,.042f,Copper);
        }
        if (dish)
        {
            // Folded solar wings, segmented dish and a removable feed horn.
            foreach(int side in new[]{-1,1})
            {
                var wing=Plate(body,new(side*.44f,0,0),new(.36f,.5f,.045f),Alloy);
                edges[i].Add(InteractionOutline.Attach(wing));
                for(int row=-1;row<=1;row++)
                for(int col=-1;col<=1;col++)
                    Plate(body,new(side*.44f+col*.112f,row*.156f,.028f),new(.102f,.145f,.014f),new Color("244e82"));
            }
            var rim=Drum(removable,new(0,0,.295f),.325f,.09f,Alloy,.211f);
            edges[i].Add(InteractionOutline.Attach(rim));
            Drum(removable,new(0,0,.343f),.304f,.009f,Steel);
            for(int j=0;j<3;j++)
            {
                var support=Mount(removable,Vector3.Zero);
                support.Rotation=new(0,0,j*Mathf.Tau/3);
                Plate(support,new(0,.141f,.414f),new(.017f,.309f,.02f),Alloy).RotationDegrees=new(-27,0,0);
            }
            Drum(removable,new(0,0,.49f),.065f,.116f,Yellow,.044f);
            Drum(removable,new(0,0,.553f),.039f,.015f,Rubber);
        }
        else
        {
            // Pressure regulator with side tanks, brass fittings and removable dial.
            foreach(int side in new[]{-1,1})
            {
                var tank=Drum(body,new(side*.333f,0,0),.104f,.65f,Steel);
                tank.Rotation=Vector3.Zero;
                edges[i].Add(InteractionOutline.Attach(tank));
                foreach(float y in new[]{-.23f,.23f})
                    Drum(body,new(side*.333f,y,0),.113f,.048f,Yellow).Rotation=Vector3.Zero;
                Plate(body,new(side*.22f,0,0),new(.22f,.115f,.11f),Copper);
            }
            var dial=Drum(removable,new(0,0,.292f),.228f,.13f,Copper);
            edges[i].Add(InteractionOutline.Attach(dial));
            Drum(removable,new(0,0,.36f),.201f,.013f,Cream);
            for(int j=-6;j<=6;j++)
            {
                var tick=Mount(removable,new(0,0,.371f));
                tick.Rotation=new(0,0,j*.345f);
                Plate(tick,new(0,.161f,0),new(.012f,.04f,.009f),j< -3 ? Copper : Navy);
            }
            Plate(removable,new(.043f,.055f,.38f),new(.018f,.17f,.012f),new Color("a3321b")).RotationDegrees=new(0,0,-38);
            Drum(removable,new(0,0,.39f),.027f,.021f,Navy);
        }
        Plate(this,new(x,1.18f,1.68f),new(.97f,.12f,.04f),Navy);
        plaques[i]=Sign(dish ? "SATELLITE" : "REGULATOR",x,1.18f,1.71f,0,.052f,Light);
    }
}
