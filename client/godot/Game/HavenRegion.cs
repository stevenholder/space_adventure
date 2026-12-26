using Godot;
using SpaceAdventure.Sim;
using System;
using System.Collections.Generic;
using System.Text.Json;

namespace SpaceAdventure.Game;

// Same file as terrain.Southeast. All model geometry comes from Blender. No physics here.
internal static class HavenRegion
{
    internal record Model(string Asset,float[] P,float Scale,float Yaw);
    internal record Sign(float[] P,string Text);
    internal record Site(string Name, string Biome, float Level, float[] Up, Sign[] Signs, Model[] Models);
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

    // Keep a stand in one cull cell, with one MultiMesh per mesh level.
    internal sealed class Woodland
    {
        private readonly Dictionary<string, Dictionary<Vector3I,List<Transform3D>>> _lots = new();

        internal void Add(string id, Basis frame, Vector3 foot, float scale)
        {
            var cell = (Vector3I)(foot/96).Floor();
            if (!_lots.TryGetValue(id,out var cells)) _lots[id] = cells = new();
            if (!cells.TryGetValue(cell,out var lot)) cells[cell] = lot = new();
            lot.Add(new Transform3D(frame.ScaledLocal(Vector3.One*scale),foot));
        }

        internal IEnumerable<int> Install(Node3D root, AssetRegistry assets)
        {
            var library = new LandPlants.FloraLibrary();
            foreach (var (id, cells) in _lots)
            {
                bool grass = id.StartsWith("veg.");
                var meshes = library.Levels(assets,id,grass);
                foreach (var lot in cells.Values)
                {
                    float start = 0;
                    for (int level = 0; level < meshes.Length; level++)
                    {
                        if (meshes[level] == null) continue;
                        float end = grass ? 175 : level == 0 ? 125 : level == 1 ? 335 : 610;
                        var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D,
                            UseCustomData = true, Mesh = meshes[level], InstanceCount = lot.Count };
                        for (int i = 0; i < lot.Count; i++)
                        {
                            many.SetInstanceTransform(i,lot[i]);
                            float tint = .39f + .035f*(i%6);
                            many.SetInstanceCustomData(i,new Color(tint,tint*1.07f,tint*.94f));
                        }
                        root.AddChild(new MultiMeshInstance3D { Multimesh = many,
                            VisibilityRangeBegin = start, VisibilityRangeEnd = end,
                            CastShadow = grass || level > 0 ? GeometryInstance3D.ShadowCastingSetting.Off :
                                GeometryInstance3D.ShadowCastingSetting.On });
                        start = end;
                    }
                }
                yield return 42;
            }
        }
    }

    internal static IEnumerable<int> Build(Node3D root,TerrainField field,AssetRegistry assets)
    {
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
            yield return 42;
        }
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
                var post=new Node3D{Transform=new Transform3D(facing,foot)};
                root.AddChild(post);
                assets.Attach("struct.reed.waypost",post,model=>{
                    foreach(var child in model.FindChildren("*","GeometryInstance3D",true,false))
                        if(child is GeometryInstance3D geometry) geometry.VisibilityRangeEnd=110;
                });
                root.AddChild(new Label3D{Text=$"{way.Name.ToUpperInvariant()}   {Math.Round(length-at)} m",
                    FontSize=36,PixelSize=.008f,OutlineSize=10,VisibilityRangeEnd=48,
                    Transform=new Transform3D(new Basis(-across,d,-forward),foot+d*1.7f-forward*.15f)});
            }
            var (tile, span) = way.Width switch {
                >= 12 => ("freight",12f), >= 10 => ("paved",10f),
                >= 4 => ("track",8f), _ => ("trail",3f)
            };
            assets.Mesh("struct.reed."+tile,mesh => Drape(mesh,way,path,field,root,way.Width/span));
            yield return 42;
        }
    }

    // The authored tile is 12 m long, with rows every 2 m. Keep its UVs,
    // materials and triangles. Clamp the final partial tile to the endpoint.
    private static void Drape(Mesh tile, Way way, List<Vector3> path, TerrainField field, Node3D root, float stretch)
    {
        var across = new Vector3[path.Count];
        for (int i=0; i<path.Count; i++)
        {
            var tangent = path[Math.Min(i+1,path.Count-1)]-path[Math.Max(0,i-1)];
            across[i] = path[i].Cross(tangent).Normalized();
        }
        var road = new ArrayMesh();
        for (int face=0; face<tile.GetSurfaceCount(); face++)
        {
            var arrays = tile.SurfaceGetArrays(face);
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var uv = arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            var batch = new SurfaceTool();
            batch.Begin(Mesh.PrimitiveType.Triangles);
            batch.SetMaterial(tile.SurfaceGetMaterial(face));
            for (int at=0; at<path.Count-1; at+=6)
            {
                foreach (int k in indices)
                {
                    var v = vertices[k];
                    int row = Math.Min(at+Mathf.RoundToInt(-v.Z*.5f),path.Count-1);
                    var dir = (path[row]-across[row]*(v.X*stretch/1500)).Normalized();
                    batch.SetNormal(dir);
                    batch.SetUV(uv[k]);
                    batch.AddVertex(dir*((float)field.SampleRadius(Frame.ToSim(dir))+.065f));
                }
            }
            batch.Index();
            batch.GenerateTangents();
            batch.Commit(road);
        }
        root.AddChild(new MeshInstance3D { Name=way.Name, Mesh=road,
            CastShadow=GeometryInstance3D.ShadowCastingSetting.Off, VisibilityRangeEnd=850 });
    }
}
