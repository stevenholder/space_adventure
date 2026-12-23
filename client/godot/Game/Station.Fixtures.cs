using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    private void Drum(Vector3 at,float radius,float length,Color color,bool facePlayer)
    {
        AddChild(new MeshInstance3D { Position = at,
            RotationDegrees = facePlayer ? new(90,0,0) : new(0,0,90),
            Mesh = new CylinderMesh { TopRadius = radius, BottomRadius = radius, Height = length,
                RadialSegments = 32, Rings = 1 },
            MaterialOverride = new StandardMaterial3D { AlbedoColor = color } });
    }

    private void Furnish()
    {
        foreach (int x in new[]{5,14,26,35}) Seat(x);
        Seat(0,true);
        // Framed side bay and the planter at the end of the arrivals seating.
        foreach (int z in new[]{13,16,20,23})
        {
            Part(.38f,4.02f,z,1.55f,.31f,.35f,Black,42);
            Part(.43f,4.03f,z,1.55f,.16f,.38f,Yellow,42);
            Part(1.8f,4.57f,z,2.65f,.23f,.26f,Black);
            Part(1.8f,4.44f,z,1.94f,.03f,.11f,Light,glow:true);
        }
        Part(1,.44f,14,1.3f,.88f,2.5f,Cream);
        Part(1,.88f,14,1.36f,.11f,2.56f,Black);
        Block(1,.75f,14,1.36f,1.5f,2.56f);
        for (int i=0;i<31;i++)
            Part(1+.28f*Mathf.Sin(i*2),1.13f,13+i*.067f,.14f,.75f+.38f*Mathf.Sin(i),.035f,
                i%2==0 ? new("72904a") : new("aec971"),55*Mathf.Cos(i),yaw:i*73);
        for (int i=0;i<3;i++)
            Part(1.666f,.51f,13.3f+i*.18f,.035f,.41f,.082f,Orange,yaw:0);
        Sign("01",3.45f,2.55f,12.17f,0,1.12f,Navy);
        Sign("ARRIVALS",3.45f,1.84f,12.17f,0,.23f,Navy);
        for (int i=0;i<3;i++)
            Part(4.74f+i*.2f,2.53f,12.157f,.11f,.68f,.03f,Orange,-24);
        // Recessed deck grilles flank the clear path to the pressure door.
        foreach (float x in new[]{6.78f,9.22f})
        {
            Part(x,.006f,14.98f,.31f,.012f,5.78f,Black);
            for (int i=0;i<58;i++) Part(x,.015f,12.13f+i*.1f,.29f,.02f,.04f,Steel);
        }

        // Suspended motor. The high beam and ochre legs are visible from spawn.
        foreach (float x in new[]{5.8f,10.2f})
        {
            Part(x,1.94f,3.8f,.28f,3.88f,.38f,Yellow);
            Part(x,.28f,3.8f,.58f,.56f,1.5f,Black);
            Part(x,3.44f,3.8f,.28f,1.45f,.34f,Yellow,x<8?-45:45);
            Block(x,2,3.8f,.58f,4,1.5f);
        }
        Part(8,4,3.8f,5.6f,.38f,.48f,Yellow);
        Part(8,3.68f,3.8f,1.18f,.4f,.77f,Black);
        Part(8,3.54f,4.21f,.86f,.12f,.08f,Light,glow:true);
        foreach (float x in new[]{7.28f,8.72f})
            Part(x,2.75f,3.8f,.062f,1.72f,.08f,Orange,x<8?-17:17);
        Drum(new(8,1.49f,3.8f),.63f,2.7f,Black,false);
        for (int i=0;i<13;i++)
            Drum(new(6.8f+i*.2f,1.49f,3.8f),i%5==1?.79f:.69f,.11f,i%5==1?Orange:Steel,false);
        Part(8,.09f,3.8f,3.6f,.18f,2,Black);
        Block(8,1.4f,3.8f,3.6f,2.8f,2);
        Part(10.2f,2.67f,4.13f,2.9f,.64f,.18f,Black);
        Sign("03   FABRICATION   →",10.2f,2.67f,4.24f,0,.24f,Light);

        // Fabrication bench with gantry, clamps and illuminated pistol pictogram.
        Block(20,1.25f,3.8f,5.8f,2.5f,1.65f);
        Part(20,.54f,3.8f,5.8f,1.08f,1.6f,Navy);
        Part(20,1.1f,3.8f,6,.21f,1.68f,Steel);
        Part(20,2.07f,3.15f,5.8f,1.86f,.22f,Black);
        for (int i=0;i<6;i++)
        {
            float x=17.6f+.96f*i;
            Part(x,.57f,4.61f,.89f,.74f,.08f,Steel);
            Part(x,.79f,4.68f,.58f,.09f,.09f,Black);
            Part(x,2.05f,3.31f,.09f,.88f,.1f,Steel);
            Part(x,1.72f,3.31f,.13f,.35f,.14f,Orange);
        }
        foreach (float x in new[]{17.25f,22.75f})
        {
            Part(x,1.65f,3.55f,.32f,3.3f,.72f,Orange);
            Part(x,1.19f,4.34f,.42f,.48f,.58f,Yellow);
        }
        Part(20,3.24f,3.55f,5.9f,.33f,.75f,Orange);
        Part(20,3.05f,3.85f,5,.05f,.1f,Light,glow:true);
        Part(20,2.04f,3.65f,2.08f,1.32f,.19f,Navy);
        Part(20,2.26f,3.76f,1.14f,.19f,.05f,Teal,glow:true);
        Part(19.68f,2,3.76f,.24f,.49f,.05f,Teal,-16,true);
        Part(20.02f,2.07f,3.76f,.26f,.04f,.04f,Teal,glow:true);
        Part(20.15f,2.13f,3.76f,.04f,.15f,.04f,Teal,glow:true);
        Part(19.58f,2.39f,3.76f,.11f,.08f,.05f,Teal,glow:true);
        Sign("POCKET PULSER",20,1.58f,3.76f,0,.117f,Light);
        Part(20,1.23f,4.04f,2.15f,.065f,.9f,Black);
        for(int i=0;i<4;i++)
        {
            Drum(new(18.15f+i*.12f,1.36f,4.04f),.16f,.09f,Steel,false);
            Part(21.65f+i*.17f,1.27f,4.1f,.13f,.13f,.62f,i==0?Orange:Black);
        }
        foreach(float x in new[]{18.8f,21.2f})
        {
            Part(x,2.04f,3.53f,.075f,1.68f,.16f,Steel);
            Part(x,2.84f,3.71f,.45f,.31f,.42f,Yellow);
            Part(x,2.56f,3.83f,.17f,.29f,.15f,Black);
        }
        Sign("04    RANGE   →",20,3.65f,.17f,0,.45f,Navy);
        Range();
    }

    // The two cushion shapes are instanced across both observation bays.
    // Project the edge loops onto a rounded core and smooth only the seams.
    private static ArrayMesh Upholstery(Vector3 size,Color tint)
    {
        using var cube = new Godot.BoxMesh { SubdivideWidth = 4, SubdivideDepth = 4, SubdivideHeight = 4 };
        var data = cube.GetMeshArrays();
        var points = data[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var normals = data[(int)Mesh.ArrayType.Normal].AsVector3Array();
        const float radius = .067f;
        var core = size/2 - Vector3.One * radius;
        for (int i=0;i<points.Length;i++)
        {
            var p = points[i]*2;
            var axis = p.Sign();
            var n = ((p.Abs() - Vector3.One*.2f).Max(Vector3.Zero) * axis).Normalized();
            normals[i] = n;
            points[i] = core * axis + n * radius;
        }
        data[(int)Mesh.ArrayType.Vertex] = points;
        data[(int)Mesh.ArrayType.Normal] = normals;
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles,data);
        mesh.SurfaceSetMaterial(0,new StandardMaterial3D { AlbedoColor = tint, Roughness = .8f });
        return mesh;
    }

    private ArrayMesh pad, back;
    private void Seat(float x,bool side=false)
    {
        void Cushion(float u,float y,float z,float w,float h,float d,Color color)
        {
            if (side) Part(24-z,y,18+u,d,h,w,color);
            else Part(x+u,y,z,w,h,d,color);
        }
        Cushion(0,.18f,23,5,.36f,1,Black);
        Cushion(0,.34f,23,5.25f,.2f,1.15f,Cream);
        pad ??= Upholstery(new(.99f,.205f,.92f),new("df783d"));
        back ??= Upholstery(new(.99f,.78f,.22f),new("d26431"));
        for(int i=-2;i<=2;i++)
        {
            var seat = new Node3D { Position = side ? new(1,0,18+i) : new(x+i,0,23),
                RotationDegrees = new(0,side?-90:0,0) };
            AddChild(seat);
            seat.AddChild(new MeshInstance3D { Mesh = pad, Position = new(0,.52f,-.06f) });
            seat.AddChild(new MeshInstance3D { Mesh = back, Position = new(0,.92f,.37f),
                RotationDegrees = new(8,0,0) });
            Cushion(i,.33f,22.412f,.34f,.04f,.03f,Light);
        }
        foreach (float end in new[]{-2.58f,2.58f})
            Cushion(end,.55f,23,.17f,.65f,1.15f,Cream);
        if (side) Block(1,.6f,18,1.25f,1.2f,5.4f);
        else Block(x,.6f,23,5.4f,1.2f,1.25f);
    }

    private void Range()
    {
        Wall(26,-9,18,true); Wall(38,-9,18,true); Wall(32,-18,12);
        Part(32,2.4f,-17.6f,11.8f,4.8f,.55f,Black);
        for (int i=0;i<3;i++)
        {
            float x = 28.25f + 3.75f*i;
            Part(x,3.28f,-14.85f,.1f,2.74f,.12f,Steel);
            Part(x,2,-14.8f,2.2f,2.4f,.13f,Cream);
            for (int j=0;j<5;j++)
                Drum(new(x,2,-14.7f+j*.036f),.91f-j*.18f,.048f,
                    j==4?Orange:j%2==0?Black:Cream,true);
            Part(x,.02f,-8,.09f,.04f,12,Yellow);
        }
        Part(32,.51f,-1.75f,12,1.02f,.29f,Black);
        Part(32,1.03f,-1.75f,12,.085f,.33f,Yellow);
        Block(32,1,-1.75f,12,2,.33f);
        Sign("05   SHUTTLE   →",32,.72f,-1.56f,0,.18f,Light);
        Sign("←   04   TARGETS",39.83f,2.45f,5.5f,-90,.45f,Navy);
        Sign("←   BOARD",36.85f,2.45f,23.79f,180,.33f,Navy);
    }
}
