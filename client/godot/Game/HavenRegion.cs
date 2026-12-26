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

    // Keep a spherical cap around each chord so points near Port need only test
    // their own road. Do the final comparison on the sphere, including junctions.
    private readonly record struct Segment(Vector3 A, Vector3 Delta, Vector3 Normal, Vector3 Mid, float Limit2, float Width);
    private static readonly Segment[] Lanes = Segments();

    private static Segment[] Segments()
    {
        var result = new List<Segment>();
        foreach (var road in Roads)
            for (int i = 1; i < road.Path.Length; i++)
            {
                var a = V(road.Path[i-1]);
                var b = V(road.Path[i]);
                var mid = (a+b).Normalized();
                float limit = mid.DistanceTo(a) + (road.Width/2+8)/1500;
                result.Add(new(a,b-a,a.Cross(b).Normalized(),mid,limit*limit,road.Width));
            }
        return result.ToArray();
    }

    internal static bool InLane(Vector3 d, float shoulder)
    {
        foreach (var lane in Lanes)
        {
            if (d.DistanceSquaredTo(lane.Mid) > lane.Limit2) continue;
            float radius = (lane.Width/2+shoulder)/1500;
            if (Mathf.Abs(d.Dot(lane.Normal)) >= radius) continue;
            var b = lane.A+lane.Delta;
            if (d.DistanceSquaredTo(lane.A)<radius*radius || d.DistanceSquaredTo(b)<radius*radius ||
                lane.A.Cross(d).Dot(lane.Normal)>=0 && d.Cross(b).Dot(lane.Normal)>=0) return true;
        }
        return false;
    }

    internal static bool Clear(Vector3 d)
    {
        foreach (var site in Data.Sites)
            if (d.DistanceSquaredTo(V(site.Up))*2250000 < (site.Name=="Sluice Nine"?130*130:70*70)) return true;
        return InLane(d,7);
    }

    // Cultivated strips on the long approach between the Port spurs and the
    // lagoon. Coordinates are distances along and across the road in metres.
    private readonly record struct Plot(Vector3 Up, Vector3 Along, Vector3 Side, float Inward, string Crop);
    private static readonly Plot[] Fields = PlanFields();

    private static Plot[] PlanFields()
    {
        var path = Array.Find(Data.Roads,way => way.Name=="Port road").Path;
        Vector3 a = V(path[1]), b = V(path[2]), side = a.Cross(b).Normalized();
        var fields = new List<Plot>();
        foreach (int distance in new[]{ 178, 238, 310, 410, 472, 534, 660, 728, 804 })
        {
            var centre = a.Slerp(b,distance/(1500*a.AngleTo(b))).Normalized();
            float sign = distance is 310 or 410 or 472 or 728 ? -1 : 1;
            var up = (centre*1500 + side*sign*30).Normalized();
            var along = side.Cross(centre).Normalized();
            fields.Add(new(up,along,up.Cross(along),-sign,distance is 238 or 410 or 728 ? "veg.grass.green" : "veg.grass.gold"));
        }
        return fields.ToArray();
    }

    internal static bool Cropland(Vector3 d)
    {
        foreach (var plot in Fields)
            if (plot.Up.DistanceSquaredTo(d) < .00065f && Mathf.Abs(d.Dot(plot.Along))*1500 < 27 &&
                Mathf.Abs(d.Dot(plot.Side))*1500 < 18) return true;
        return false;
    }

    internal static IEnumerable<int> Sow(Woodland lots, TerrainField field, uint seed)
    {
        using var rng = new RandomNumberGenerator { Seed=seed+792 };
        foreach (var plot in Fields)
        {
            // Leave two wheel tracks and a grass buffer between rows and road.
            for (int row=-10; row<=10; row++)
            {
                if (Math.Abs(row)==3) continue;
                bool edge = Math.Abs(row)==10;
                for (int i=-24; i<=24; i++)
                {
                    float u = i*.94f+rng.RandfRange(-.11f,.11f);
                    float v = row*1.42f+rng.RandfRange(-.07f,.07f);
                    Vector3 d = (plot.Up*1500+u*plot.Along+v*plot.Side).Normalized();
                    var axis = Frame.ToSim(d).Normalized();
                    float h = (float)field.SampleRadius(axis);
                    if (h<1499.55f || Vec3.Dot(axis,field.SurfaceNormal(axis))<.985 || Clear(d)) continue;
                    string crop = edge ? i%5==0 ? "veg.flower" : "veg.grass.green" : plot.Crop;
                    var turn = new Basis(new Quaternion(Vector3.Up,d))*new Basis(Vector3.Up,rng.RandfRange(0,Mathf.Tau));
                    lots.Add(crop,turn,d*(h-.035f),rng.RandfRange(1.25f,1.62f)*(edge ? .73f : 1));
                }
            }
            yield return 42;
        }
    }

    // Follow the sampled shoreline instead of assuming a level or circular pond.
    // Leave the inner berth and the southern flatboat run free of tall stems.
    internal static IEnumerable<int> Margins(Woodland lots, TerrainField field, uint seed)
    {
        using var rng = new RandomNumberGenerator { Seed=seed+793 };
        void Patch(Vector3 centre, Vector3 along, Vector3 side, string species, int count)
        {
            for (int i=0; i<count; i++)
            {
                Vector3 d = (centre*1500 + along*rng.RandfRange(-6,6)+side*rng.RandfRange(-1.6f,1.6f)).Normalized();
                if (InLane(d,2.5f) || Cropland(d)) continue;
                var axis = Frame.ToSim(d).Normalized();
                float h = (float)field.SampleRadius(axis);
                if (h<1498.28f || Vec3.Dot(axis,field.SurfaceNormal(axis))<.955) continue;
                string asset = h<1499.6f ? "veg.reed" : species;
                float size = rng.RandfRange(.75f,1.48f);
                var basis = new Basis(new Quaternion(Vector3.Up,d))*new Basis(Vector3.Up,rng.RandfRange(0,Mathf.Tau));
                lots.Add(asset,basis,d*(h-.03f),size);
            }
        }
        foreach (var plot in Fields)
        {
            // One flowering verge between the crop and the gravel shoulder.
            for (int j=-2; j<=2; j++)
            {
                var at = plot.Up*1500+plot.Along*(j*9);
                Patch((at+plot.Side*plot.Inward*19).Normalized(),plot.Along,plot.Side,
                    j==1 ? "veg.flower" : "veg.grass.green",26);
            }
        }
        yield return 42;
        foreach (var site in Sites)
        {
            if (site.Biome is not ("Lantern" or "Mistwood")) continue;
            var up = V(site.Up);
            Vector3 west = up.Cross(Vector3.Back).Normalized(), north = west.Cross(up);
            if (site.Biome=="Lantern")
            {
                // Probe shoreward from the inlet centre. Keep the landing to
                // the east open, with a break in the reeds for flatboats.
                for (int j=-16; j<=16; j++)
                {
                    if (Math.Abs(j)<=2 || j==-12) continue;
                    float angle = j*.095f;
                    var radial = west*Mathf.Cos(angle)+north*Mathf.Sin(angle);
                    for (int distance=12; distance<55; distance++)
                    {
                        var at = (up*1500 + west*52 - north*28 + radial*distance).Normalized();
                        if (field.SampleRadius(Frame.ToSim(at).Normalized())<1498.9) continue;
                        Patch(at,up.Cross(radial),radial,"veg.grass.gold",45);
                        break;
                    }
                }
            }
            for (int j=0; j<115; j++)
            {
                float angle = rng.RandfRange(0,Mathf.Tau);
                var radial = west*Mathf.Cos(angle)+north*Mathf.Sin(angle);
                var at = (up*1500+radial*rng.RandfRange(80,185)).Normalized();
                if (site.Biome=="Lantern")
                {
                    float h = (float)field.SampleRadius(Frame.ToSim(at).Normalized());
                    if (h is <1498.15f or >1500.4f) continue;
                    Patch(at,up.Cross(radial),radial,"veg.grass.gold",36);
                }
                else if (j%3==0)
                    Patch(at,up.Cross(radial),radial,j%2==0 ? "veg.fern" : "veg.bush",18);
            }
            yield return 42;
        }
    }

    internal static void SelfCheck(Action<string,bool> check)
    {
        bool open = true;
        foreach (var lane in Lanes)
        {
            var across = lane.A.Cross(lane.Delta).Normalized();
            for (int i=0; i<=20; i++)
            {
                var at = (lane.A+lane.Delta*(i/20f)).Normalized();
                foreach (int side in new[]{-1,1})
                    open &= InLane((at*1500 + across*side*(lane.Width/2+.9f)).Normalized(),1);
            }
        }
        check("Haven: both shoulders excluded for the full length of every road", open);
        check("Haven: crops beyond both shoulders, clear of service areas", Fields.Length>0 &&
            Array.TrueForAll(Fields,plot => Cropland(plot.Up) && !Clear(plot.Up)));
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
            var library = new LandPlants.FloraLibrary { TintByIndex = true };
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
                            Mesh = meshes[level], InstanceCount = lot.Count };
                        for (int i = 0; i < lot.Count; i++)
                            many.SetInstanceTransform(i,lot[i]);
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
