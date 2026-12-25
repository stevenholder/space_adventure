using Godot;

namespace SpaceAdventure.Game;

// The incline in kiln.py is 22 m across with a 1:4 fall. Use snapshot time
// for every charge so reconnects see the same delivery cycle as the crew.
internal sealed class KilnConveyor
{
    private readonly MultiMesh flights, rocks, dust;
    private readonly MultiMeshInstance3D line;
    private const int Loads = 16;
    private static readonly Basis Slope = new(Vector3.Back, Mathf.Atan(.25f));

    public KilnConveyor(Node3D parent)
    {
        MultiMeshInstance3D Batch(Mesh mesh, int count)
        {
            var batch = new MultiMeshInstance3D {
                Multimesh = new MultiMesh {
                    TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                    UseColors = true, Mesh = mesh, InstanceCount = count,
                    CustomAabb = new Aabb(new(-13,0,-2),new(26,11,4))
                },
                VisibilityRangeEnd = 160
            };
            parent.AddChild(batch);
            return batch;
        }
        line = Batch(new Godot.BoxMesh { Size = new(.14f,.29f,1.78f),
            Material = new StandardMaterial3D { VertexColorUseAsAlbedo=true, VertexColorIsSrgb=true, Metallic=.53f } }, Loads);
        flights = line.Multimesh;
        rocks = Batch(new SphereMesh { RadialSegments=6, Rings=3,
            Material = new StandardMaterial3D { VertexColorUseAsAlbedo=true, VertexColorIsSrgb=true, Roughness=.86f } }, Loads*3).Multimesh;
        for(int i=0;i<Loads;i++) {
            flights.SetInstanceColor(i,new Color("cc8231"));
            for(int j=0;j<3;j++)
                rocks.SetInstanceColor(i*3+j,new Color((i+j)%4==0 ? "86492e" : "433a37"));
        }
        dust = Batch(new SphereMesh { RadialSegments=5, Rings=3,
            Material = new StandardMaterial3D { VertexColorUseAsAlbedo=true, VertexColorIsSrgb=true,
                Transparency=BaseMaterial3D.TransparencyEnum.Alpha } }, 12).Multimesh;
        Pose(0);
    }

    public void Pose(double seconds)
    {
        if (line.IsInsideTree() && line.GetViewport().GetCamera3D() is Camera3D eye &&
            eye.GlobalPosition.DistanceSquaredTo(line.GlobalPosition)>180*180) return;
        // One short puff at the instant each batch hits the pile.
        float phase=(float)((seconds*1.6+.56-22-1.02)%1.5+1.5)%1.5f/1.5f;
        for(int i=0;i<12;i++) {
            float a=i*2.4f;
            float t=Mathf.Max(0,phase-.018f*i);
            float size=.12f+t*.64f;
            dust.SetInstanceColor(i,new Color(.73f,.52f,.35f,.28f*(1-t)));
            dust.SetInstanceTransform(i,new(Basis.Identity.ScaledLocal(Vector3.One*size),
                new(-11.41f+t*Mathf.Sin(a)*.67f,2.08f+t*(.79f+.07f*i),Mathf.Cos(a)*(.29f+.57f*t))));
        }
        for(int i=0;i<Loads;i++) {
            float run = (float)((seconds*1.6+i*1.5)%24);
            float x = 11-run;
            // Return behind the end rollers while the load falls free.
            flights.SetInstanceTransform(i,new(Slope,run<22 ? new(x,6.69f+.25f*x,0) : new(0,6,0)));
            for(int j=0;j<3;j++) {
                float travel=run+.47f+.09f*j;
                float fall=Mathf.Max(0,travel-22)/1.6f;
                float u=11-Mathf.Min(travel,22)-fall*.83f;
                float y=6.83f+.25f*u-4.9f*fall*fall;
                float scale=1-Mathf.SmoothStep(.62f,.74f,fall);
                var spin=new Basis(Vector3.Back,i*3.7f+j+fall*5);
                var size=new Vector3(.77f,.38f+.12f*Mathf.Sin(i+j),.55f);
                rocks.SetInstanceTransform(i*3+j,new(spin.ScaledLocal(size*scale),new(u,y,(j-1)*.51f)));
            }
        }
    }
}
