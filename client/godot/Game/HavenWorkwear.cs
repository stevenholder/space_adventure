using Godot;
using System.Linq;
using static Godot.Mathf;

namespace SpaceAdventure.Game;

// Tailor the garment in the colonist's bind pose so it keeps all of the
// original joint weights, including the twist bones at the cuff.
internal static class HavenWorkwear
{
    // UV.x is the distance from the hem in metres, measured before
    // skinning. Crisp borders stay fixed to the cloth as joints bend.
    private static readonly Shader Fabric = Look.Shader("""
        shader_type spatial;
        uniform vec4 base : source_color;
        uniform vec4 edge : source_color;
        uniform vec4 skin : source_color;
        uniform bool pants;
        uniform bool tape;
        void fragment() {
            float u=UV.x;
            float aa=clamp(fwidth(u),.0007,.008);
            float band=pants ? abs(u-.295)-.014 : abs(u-.017)-.012;
            float seam=1.-smoothstep(-aa,aa,band);
            float weave=sin(950.*u)*sin(UV.y*1150.)*(1.-smoothstep(.001,.004,aa));
            vec3 dye=mix(base.rgb*(.96+.04*weave),edge.rgb,seam*(tape ? .93 : 0.));
            float coverage=pants ? 1. : smoothstep(-aa,aa,u);
            ALBEDO=mix(skin.rgb,dye,coverage);
            ROUGHNESS=mix(.63,.85,coverage);
        }
        """);

    public static void Fit(EntityView view,HavenLook look,AssetRegistry assets)
    {
        var model=view.Model;
        string role=view.Label;
        var jacket=new Color(look.Jacket);
        var trim=new Color(look.Trim);
        var dark=new Color(look.Trousers);
        bool female=(string)model.GetMeta("asset")=="char.player.f";
        float sleeve=role switch {
            "npc.haven.tech" or "npc.haven.rigger" or "npc.quartermaster" => .46f,
            "npc.dispatcher" or "npc.haven.trader" => .32f,
            "npc.haven.runner" => 0,
            _ => .153f
        };
        bool cargo=role is "npc.haven.porter" or "npc.quartermaster" or "npc.haven.tech";
        foreach(var mi in AssetRegistry.Descendants<MeshInstance3D>(model).ToArray())
        {
            string part=mi.Name;
            if(part is not ("legs" or "arms" or "chest") || (part!="legs" && sleeve==0)) continue;
            var names=assets.Surfaces((string)model.GetMeta("asset"),part);
            if(names==null || mi.Mesh is not ArrayMesh source) continue;
            int index=System.Array.IndexOf(names,"skin");
            if(index<0 || mi.GetActiveMaterial(index) is not BaseMaterial3D skin) continue;
            mi.Mesh=AssetRegistry.Cut(source,$"work {part} {sleeve} {cargo} {female}",()=>
            {
            var mesh=new ArrayMesh();
            for(int i=0;i<source.GetSurfaceCount();i++)
            {
                var data=source.SurfaceGetArrays(i);
                if(i==index)
                {
                    var points=data[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var normals=data[(int)Mesh.ArrayType.Normal].AsVector3Array();
                    var uv=new Vector2[points.Length];
                    for(int k=0;k<points.Length;k++)
                    {
                        var p=points[k];
                        float x=Abs(p.X);
                        if(part=="legs")
                        {
                            float cuff=SmoothStep(.14f,.24f,p.Y)*(1-SmoothStep(.69f,.744f,p.Y));
                            points[k]+=normals[k]*cuff*(cargo ? .017f : .009f);
                            uv[k]=new(p.Y,p.Z);
                        }
                        else
                        {
                            float length=(x-(female?.156f:.183f))*.65f+(1.41f-p.Y)*.75f+Max(0,-p.Z-.04f)*.39f;
                            float seam=sleeve-length;
                            float coverage=part=="chest" ? SmoothStep(.058f,.081f,x) : SmoothStep(-.006f,.004f,seam);
                            uv[k]=new(part=="chest" ? x-.064f : seam,p.Z);
                            if(part=="arms") points[k]+=normals[k]*.011f*coverage*SmoothStep(.04f,.15f,length);
                        }
                    }
                    data[(int)Mesh.ArrayType.Vertex]=points;
                    data[(int)Mesh.ArrayType.TexUV]=uv;
                }
                mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles,data,flags:source.SurfaceGetFormat(i)&Mesh.ArrayFormat.FlagUse8BoneWeights);
                mesh.SurfaceSetMaterial(i,source.SurfaceGetMaterial(i));
                AssetRegistry.Keep(mesh,i,data);
            }
            return mesh;
            });
            var cloth=new ShaderMaterial {Shader=Fabric};
            cloth.SetShaderParameter("base",Look.Value(part=="legs" || sleeve<=.4f ? dark : jacket));
            cloth.SetShaderParameter("edge",Look.Value(trim));
            cloth.SetShaderParameter("skin",Look.Value(skin.AlbedoColor));
            cloth.SetShaderParameter("pants",part=="legs");
            cloth.SetShaderParameter("tape",part=="legs" ? cargo : part=="arms");
            mi.SetSurfaceOverrideMaterial(index,cloth);
            mi.SetMeta("sa_base_"+index,cloth);
        }
        var rig=AssetRegistry.Descendants<Skeleton3D>(model).FirstOrDefault();
        if(rig==null) return;
        Node3D Mount(string bone)
        {
            int id=BoneMirror.Find(rig,bone);
            var node=new BoneAttachment3D();
            rig.AddChild(node);
            node.BoneIdx=id;
            var frame=new Node3D {Transform=rig.GetBoneGlobalRest(id).AffineInverse()};
            node.AddChild(frame);
            return frame;
        }
        void Part(Node3D mount,Mesh geometry,Vector3 position,Color color,Vector3 scale,float tilt=0)
        {
            mount.AddChild(new MeshInstance3D { Mesh=geometry,Position=position,Scale=scale,
                Rotation=new(tilt,0,0),MaterialOverride=new StandardMaterial3D {AlbedoColor=color,Roughness=.66f} });
        }
        void Band(Node3D mount,Vector3 at,Vector3 size,Color color,float tilt=0) =>
            Part(mount,new CylinderMesh { TopRadius=1,BottomRadius=1,Height=1,RadialSegments=24,Rings=1 },at,color,size,tilt);
        void Box(Node3D mount,Vector3 at,Vector3 size,Color color) =>
            Part(mount,new Godot.BoxMesh {Size=size},at,color,Vector3.One);
        var ink=new Color("25252b");
        if(!view.Worn.ContainsKey("legs"))
        {
            var waist=Mount("pelvis");
            float w=female?.17f:.178f;
            Band(waist,new(0,.997f,-.014f),new(w,.066f,.148f),ink);
            Box(waist,new(0,.998f,-.166f),new(.079f,.048f,.018f),trim);
            for(int i=0;i<(cargo?2:1);i++)
            {
                float side=i==0?1:-1;
                Box(waist,new(side*.125f,.973f,-.112f),new(.086f,.113f,.062f),dark);
                Box(waist,new(side*.125f,1.005f,-.147f),new(.091f,.052f,.014f),ink);
                Box(waist,new(side*.125f,.994f,-.156f),new(.021f,.016f,.005f),trim);
            }
        }
        if(role is "npc.nera" or "npc.mira" or "npc.haven.trader" or "npc.haven.runner" or "npc.dispatcher" or "npc.quartermaster")
        {
            var collar=Mount("spine_03");
            Color fabric=role=="npc.dispatcher" ? dark : trim;
            for(int i=0;i<3;i++)
                Part(collar,new TorusMesh {InnerRadius=.058f,OuterRadius=.106f,Rings=24,RingSegments=8},
                    new(0,1.483f+i*.019f,-.029f),i==1 ? fabric.Darkened(.18f) : fabric,
                    new(1.14f-i*.078f,.78f,1.05f-i*.062f),-.16f+.09f*i);
        }
        if(role is "npc.quartermaster" or "npc.haven.tech")
        {
            var glasses=Mount("head");
            float z=female?-.15f:-.157f;
            for(int s=-1;s<=1;s+=2)
            {
                Part(glasses,new TorusMesh {InnerRadius=.024f,OuterRadius=.028f,Rings=24,RingSegments=6},
                    new(.033f*s,1.65f,z),ink,new(1.09f,1,.86f),Pi/2);
                Box(glasses,new(s*.068f,1.654f,z+.047f),new(.005f,.006f,.099f),ink);
                Box(glasses,new(s*.064f,1.654f,z),new(.014f,.007f,.006f),trim);
            }
            Box(glasses,new(0,1.656f,z-.002f),new(.018f,.004f,.006f),ink);
        }
    }
}
