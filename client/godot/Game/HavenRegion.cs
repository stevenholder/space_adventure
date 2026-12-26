using Godot;
using SpaceAdventure.Sim;
using System;
using System.Collections.Generic;
using System.Text.Json;

namespace SpaceAdventure.Game;

// Same file as terrain.Southeast. Batch by settlement and shape. No physics here.
internal static class HavenRegion
{
    internal record Part(float[] P, float[] Size, string Color, string Kind, string Shape);
    internal record Model(string Asset,float[] P,float Scale,float Yaw);
    internal record Sign(float[] P,string Text);
    internal record Site(string Name, string Biome, float Level, float[] Up, Part[] Parts, Sign[] Signs, Model[] Models);
    internal record Way(string Name, float Width, float[][] Path);
    private record Survey(Site[] Sites, Way[] Roads);
    private static readonly Survey Data = Load();
    internal static IEnumerable<Way> Roads => Data.Roads;
    internal static IEnumerable<Site> Sites => Data.Sites;
    internal static Vector3 V(float[] a) => new(a[0],a[1],a[2]);

    private static Survey Load()
    {
        using var stream=typeof(HavenRegion).Assembly.GetManifestResourceStream("Haven.Southeast");
        return JsonSerializer.Deserialize<Survey>(stream,new JsonSerializerOptions{PropertyNameCaseInsensitive=true});
    }

    internal static bool Clear(Vector3 d)
    {
        if(d.X>-.23f) return false;
        foreach(var site in Sites)
            if(d.DistanceSquaredTo(V(site.Up))*2250000 < (site.Name=="Sluice Nine"?130*130:70*70)) return true;
        foreach(var road in Roads)
        {
            Vector3 a=V(road.Path[0]);
            for(int i=1;i<road.Path.Length;i++)
            {
                var b=V(road.Path[i]);
                var v=b-a;
                float t=Mathf.Clamp((d-a).Dot(v)/v.LengthSquared(),0,1);
                if(d.DistanceSquaredTo((a+t*v).Normalized())*2250000 < 144) return true;
                a=b;
            }
        }
        return false;
    }

    internal static IEnumerable<int> Build(Node3D root,TerrainField field)
    {
        var finish=new StandardMaterial3D{VertexColorUseAsAlbedo=true,Roughness=.79f};
        var box=new Godot.BoxMesh();
        var tank=new CylinderMesh{Height=1,TopRadius=.5f,BottomRadius=.5f,RadialSegments=18};
        foreach(var site in Sites)
        {
            var up=V(site.Up).Normalized();
            Vector3 x=up.Cross(Vector3.Back).Normalized(), z=x.Cross(up);
            // Offline art preview only. These flags never modify collision, supply or ownership.
            bool stopped=site.Name=="Sluice Nine" && OS.IsDebugBuild() && Array.Exists(OS.GetCmdlineUserArgs(),arg=>arg=="-sluiceDry");
            bool held=site.Name=="Sluice Nine" && OS.IsDebugBuild() && Array.Exists(OS.GetCmdlineUserArgs(),arg=>arg=="-sluiceHeld");
            foreach(var sign in site.Signs)
            {
                var d=(up*(1500+site.Level)+x*sign.P[0]+z*sign.P[2]).Normalized();
                var east=d.Cross(z).Normalized();
                foreach(int side in new[]{-1,1})
                {
                    var axis=east.Cross(d)*side;
                    string text=sign.Text switch {
                        "PUMP HOUSE" when stopped => "PUMP OFFLINE",
                        "SLUICE 09" when held => "FREEHOLD",
                        _=>sign.Text
                    };
                    root.AddChild(new Label3D{Text=text,FontSize=55,PixelSize=.011f,OutlineSize=4,
                        Modulate=held?new Color("ff9864"):new Color("fff4c3"),VisibilityRangeEnd=75,
                        Transform=new Transform3D(new Basis(east*side,d,axis),d*(1500+site.Level+sign.P[1])+axis*.13f)});
                }
            }
            foreach(bool round in new[]{false,true})
            {
                var parts=Array.FindAll(site.Parts,p=>p.Shape!="collision" && (p.Shape=="round")==round && (!stopped || p.Shape!="jet"));
                if(parts.Length==0) continue;
                var batch=new MultiMesh{TransformFormat=MultiMesh.TransformFormatEnum.Transform3D,
                    UseColors=true,Mesh=round?tank:box,InstanceCount=parts.Length};
                for(int i=0;i<parts.Length;i++)
                {
                    var p=parts[i];
                    float r=1500+site.Level;
                    var d=(up*r+x*p.P[0]+z*p.P[2]).Normalized();
                    var east=d.Cross(z).Normalized();
                    var basis=new Basis(east,d,east.Cross(d));
                    batch.SetInstanceTransform(i,new(basis.ScaledLocal(V(p.Size)),d*(r+p.P[1])));
                    batch.SetInstanceColor(i,new Color(held && p.Color=="ebac38"?"b73523":p.Color));
                }
                root.AddChild(new MultiMeshInstance3D{Name=site.Name,Multimesh=batch,MaterialOverride=finish,
                    VisibilityRangeEnd=570});
            }
            yield return 42;
        }
        var pavement=new StandardMaterial3D{VertexColorUseAsAlbedo=true,CullMode=BaseMaterial3D.CullModeEnum.Disabled};
        foreach(var way in Roads)
        {
            if(way.Name=="Deck") continue;
            var path=new List<Vector3>();
            for(int j=1;j<way.Path.Length;j++)
            {
                var a=V(way.Path[j-1]); var b=V(way.Path[j]);
                int count=Math.Max(1,Mathf.CeilToInt(a.AngleTo(b)*750));
                for(int k=0;k<count;k++)path.Add(a.Slerp(b,(float)k/count).Normalized());
            }
            path.Add(V(way.Path[^1]));
            float w=way.Width/2;
            bool trail=w<2;
            // A short post every 200 metres. Read distance along the actual centreline.
            float length=0;
            for(int j=1;j<path.Count;j++) length+=1500*path[j-1].AngleTo(path[j]);
            float at=0,next=100;
            for(int j=1;j<path.Count;j++)
            {
                var axis=path[j];
                at+=1500*axis.AngleTo(path[j-1]);
                if(at<next || length-at<70)continue;
                next+=200;
                var across=axis.Cross(axis-path[j-1]).Normalized();
                var d=(axis+across*((w+1.8f)/1500)).Normalized();
                var forward=across.Cross(d).Normalized();
                var facing=new Basis(across,d,forward);
                var foot=d*(float)field.SampleRadius(Frame.ToSim(d));
                var post=new MeshInstance3D{Mesh=box,VisibilityRangeEnd=110,
                    Transform=new Transform3D(facing.ScaledLocal(new(.21f,1.7f,.21f)),foot+d*.8f)};
                root.AddChild(post);
                root.AddChild(new Label3D{Text=$"{way.Name.ToUpperInvariant()}   {Math.Round(length-at)} m",
                    FontSize=44,PixelSize=.009f,OutlineSize=10,VisibilityRangeEnd=48,
                    Transform=new Transform3D(new Basis(-across,d,-forward),foot+d*1.7f-forward*.15f)});
            }
            var offsets=new[]{-w-1,-w,-w+.17f,-.09f,.09f,w-.17f,w,w+1};
            var surface=new SurfaceTool();
            surface.Begin(Mesh.PrimitiveType.Triangles);
            var prev=new Vector3[offsets.Length];
            var row=new Vector3[offsets.Length];
            for(int i=0;i<path.Count;i++)
            {
                var d=path[i];
                var tangent=path[Math.Min(i+1,path.Count-1)]-path[Math.Max(0,i-1)];
                var across=d.Cross(tangent).Normalized();
                for(int k=0;k<row.Length;k++)
                {
                    var p=(d+across*(offsets[k]/1500)).Normalized();
                    row[k]=p*((float)field.SampleRadius(Frame.ToSim(p))+.065f);
                }
                if(i>0)for(int k=0;k<row.Length-1;k++)
                {
                    string color=k is 0 or 6?"937956":trail?"bc9d69":k is 1 or 5?"d8c8a1":
                        k==3 && i%6<3?"efb553":w<5?"937354":"565959";
                    surface.SetColor(new Color(color));
                    surface.SetNormal(d);
                    surface.AddVertex(prev[k]);surface.AddVertex(row[k]);surface.AddVertex(row[k+1]);
                    surface.AddVertex(prev[k]);surface.AddVertex(row[k+1]);surface.AddVertex(prev[k+1]);
                }
                (row,prev)=(prev,row);
            }
            surface.Index();
            root.AddChild(new MeshInstance3D{Name=way.Name,Mesh=surface.Commit(),MaterialOverride=pavement,
                CastShadow=GeometryInstance3D.ShadowCastingSetting.Off,VisibilityRangeEnd=850});
            yield return 42;
        }
    }
}
