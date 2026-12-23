using Godot;

namespace SpaceAdventure.Game;

public partial class Station
{
    // Metres from the habitat's top left in the #192 drawing. The lanes extend into -Z.
    private void Part(float x,float y,float z,float w,float h,float d,Color c,
        float roll = 0, bool glow = false, float yaw = 0)
    {
        (glow ? lamps : panels).Add(new Box(new(x,y,z),new(w,h,d),c,new(0,yaw,roll)));
    }

    private void Block(float x,float y,float z,float w,float h,float d)
        => shell.AddChild(new CollisionShape3D { Position = new(x,y,z),
            Shape = new BoxShape3D { Size = new(w,h,d) } });

    private void Sign(string text,float x,float y,float z,float yaw,float scale,Color tint)
    {
        AddChild(new Label3D { Text = text, Position = new(x,y,z), RotationDegrees = new(0,yaw,0),
            FontSize = 96, PixelSize = scale / 96, Modulate = tint, OutlineSize = 0 });
    }

    private void Wall(float x,float z,float length,bool vertical = false,bool glass = false)
    {
        Vector3 Size(float a,float b) => vertical ? new(b,0,a) : new(a,0,b);
        void Strip(float u,float y,float w,float h,float t,Color color)
        {
            var p = Size(u,0);
            var s = Size(w,t);
            Part(x+p.X,y,z+p.Z,s.X,h,s.Z,color);
        }
        var size = Size(length,.24f);
        Block(x,2.5f,z,size.X,5,size.Z);
        Strip(0,.4f,length,.8f,.32f,Navy);
        Strip(0,.08f,length,.16f,.4f,Black);
        Strip(0,.76f,length,.06f,.38f,Orange);
        Strip(0,4.65f,length,.7f,.36f,Black);
        Strip(0,4.28f,length,.08f,.4f,Yellow);
        if (!glass)
        {
            Strip(0,2.5f,length,3.5f,.19f,Black);
            int n = Mathf.CeilToInt(length / 2.5f);
            float width = length / n;
            for (int i=0;i<n;i++)
            {
                float u = (i+.5f)*width - length/2;
                Strip(u,2.5f,width-.024f,3.5f,.24f,Cream);
                Strip(u,1.11f,width-.024f,.52f,.26f,Navy);
                Strip(u,1.5f,width-.024f,.06f,.26f,Navy);
                Strip(u,4.08f,width-.024f,.28f,.26f,Steel);
                Strip(u,3.68f,width-.024f,.025f,.265f,Steel);
                foreach (int side in new[]{-1,1})
                {
                    float latch = u + side*(width/2-.13f);
                    Strip(latch,3.49f,.07f,.16f,.28f,Steel);
                    Strip(latch,1.78f,.07f,.16f,.28f,Steel);
                }
                if (i%3 == 0)
                    for (int j=0;j<5;j++) Strip(u,.31f+j*.058f,width*.55f,.028f,.36f,Black);
            }
            return;
        }
        Strip(0,.88f,length,.14f,.66f,Black);
        for (float u = -length/2; u<=length/2; u+=length/3)
        {
            Strip(u,2.55f,.25f,3.6f,.58f,Black);
            Strip(u,2.55f,.11f,3.6f,.62f,Steel);
            Strip(u,1.12f,.35f,.35f,.7f,Orange);
        }
    }

    // A 3 m opening. The jambs sit outside its clear width.
    private void Door(float x,float z,bool vertical,string minus,string plus,Color trim)
    {
        void Bar(float u,float y,float w,float h,float t,Color c)
        {
            if (vertical) Part(x,y,z+u,t,h,w,c);
            else Part(x+u,y,z,w,h,t,c);
        }
        foreach (int side in new[]{-1,1})
        {
            Bar(side*1.72f,1.7f,.44f,3.4f,.58f,Black);
            Bar(side*1.6f,1.7f,.16f,3.4f,.64f,trim);
            Bar(side*1.8f,1.6f,.06f,1.3f,.65f,Light);
            Bar(side*1.75f,.33f,.53f,.66f,.73f,Steel);
            if (!vertical) Part(x+side*1.36f,3.13f,z,.71f,.2f,.6f,trim,-side*45);
            Bar(side*1.72f,2.7f,.44f,.11f,.7f,Steel);
            Bar(side*1.72f,.78f,.44f,.12f,.7f,Black);
            Sign(side<0 ? minus : plus,x+(vertical ? side*.36f : 0),3.81f,z+(vertical ? 0 : side*.36f),
                vertical ? 90*side : side==1 ? 0 : 180, .384f,Light);
        }
        Bar(0,4.14f,3.95f,1.72f,.55f,Black);
        Bar(0,3.32f,3.85f,.16f,.65f,trim);
        Bar(0,4.25f,3.6f,.055f,.59f,trim);
    }

    private void Deck(float x,float z,int w,int d)
    {
        Part(x,-.12f,z,w,.2f,d,Black);
        Part(x,5.1f,z,w,.2f,d,Black);
        for (int i=1;i<w;i+=2)
        for (int j=1;j<d;j+=2)
        {
            float u=x-w/2+i, v=z-d/2+j;
            Part(u,-.04f,v,1.982f,.08f,1.982f,(i+j)%6==0 ? new("556778") : new("596c7c"));
            Part(u,4.99f,v,1.96f,.06f,1.96f,Navy);
            if (i%4==1 && j%4==1)
            {
                Part(u,4.9f,v,1.85f,.14f,.42f,Black);
                Part(u,4.82f,v,1.62f,.04f,.21f,Light,glow:true);
            }
        }
        for (int j=0;j<=d;j+=4) Part(x,4.72f,z-d/2+j,w,.38f,.23f,Steel);
    }

    private void Habitat()
    {
        Deck(20,12,40,24);
        Deck(32,-9,12,18);
        Wall(13,0,26); Wall(39,0,2);
        Wall(0,6,12,true); Wall(0,18,12,true,true);
        Wall(40,8.25f,16.5f,true); Wall(40,21.75f,4.5f,true);
        Wall(2,24,4); Wall(10,24,12,glass:true); Wall(20,24,8);
        Wall(30,24,12,glass:true); Wall(38,24,4);
        foreach (int x in new[]{14,26})
        {
            Wall(x,2.25f,4.5f,true); Wall(x,9.75f,4.5f,true);
        }
        Wall(3.25f,12,6.5f); Wall(22,12,25); Wall(39.25f,12,1.5f);
        Wall(20,14.25f,4.5f,true); Wall(20,21.75f,4.5f,true);
        Door(8,12,false,"01   ARRIVALS","02   SALVAGE",Orange);
        Door(14,6,true,"03   FABRICATION","02   SALVAGE",Orange);
        Door(26,6,true,"04   RANGE","03   FABRICATION",Orange);
        Door(36,12,false,"05   SHUTTLE","04   RANGE",Orange);
        Door(20,18,true,"SKIP   /   DOCK","01   ARRIVALS",Teal);
        Door(40,18,true,"BOARD","05   SHUTTLE",Teal);
        skip = new StaticBody3D { Position = new(20,1.62f,18) };
        AddChild(skip);
        var size = new Vector3(.28f,3.3f,3);
        skip.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size } });
        skip.AddChild(new MeshInstance3D { Mesh = new Godot.BoxMesh { Size = size },
            MaterialOverride = new StandardMaterial3D { AlbedoColor = Navy } });
        Deck(42,18,4,4);
        Wall(42,16,4); Wall(42,20,4); Wall(44,18,4,true);
        Sign("COLONY   /   01",43.8f,2.1f,18,-90,.32f,Navy);

        // Twin orange stripe, broken cyan direct route.
        foreach (float offset in new[]{-.105f,.105f})
        {
            void Line(float x,float z,float w,float d) => Part(x,.006f,z,w,.012f,d,Orange);
            Line(8+offset,12,.09f,12);
            Line(20,6+offset,24,.09f);
            Line(32+offset,3.25f,.09f,5.5f);
            Line(34,.5f+offset,4,.09f);
            Line(36+offset,9.25f,.09f,17.5f);
            Line(40,18+offset,8,.09f);
        }
        for (int i=9;i<36;i++) Part(i,.004f,18,.56f,.008f,.095f,Teal);
    }
}
