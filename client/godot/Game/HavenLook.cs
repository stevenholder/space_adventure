using Godot;
using System.Linq;

namespace SpaceAdventure.Game;

// Appearance is keyed by occupation, not spawn order. Equipment still comes
// from the server. Never recolor the mesh shared by other players.
internal sealed record HavenLook(string Hair, string Dye, string Skin, string Jacket,
    string Trousers, string Trim, float Jaw, float Nose, float Stride, float Tempo, bool Beard=false)
{
    public static HavenLook For(string role) => role switch
    {
        "npc.quartermaster" => new("sweep","746357","04","255857","43332b","efa442",1.14f,1.14f,1.33f,.81f,true),
        "npc.nera" => new("waves","452622","05","22645b","473b32","e7bb6c",1.1f,1.08f,1.22f,.85f),
        "npc.mira" => new("crop","713920","03","4e396e","352838","fec660",.96f,1.04f,1.28f,.93f),
        "npc.dispatcher" => new("high_bun","241919","06","cb6432","2a4053","f2e3bc",.91f,.96f,1.3f,1.05f),
        "npc.haven.stevedore" => new("crop","5b3421","04","a8402c","334054","ffc36c",1.05f,1.02f,1.36f,.95f),
        "npc.haven.marshal" => new("sweep","211817","06","f0a02c","202e43","fff2c6",.98f,1,1.28f,.96f),
        "npc.haven.guard" => new("fade","281e19","05","20425a","1d2b3a","ffb547",1.08f,1.05f,1.3f,.86f),
        "npc.haven.sentry" => new("crop","6b3a22","03","20425a","1d2b3a","ffb547",.95f,.98f,1.22f,.9f),
        "npc.haven.steward" => new("high_bun","49372c","05","d4b454","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.custodian" => new("crop","49372c","03","477f80","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.breaker" => new("crop","332622","05","e29522","354a57","ffefd1",1.06f,1.1f,1.32f,.92f,true),
        "npc.haven.sorter" => new("high_bun","5c3322","03","247978","353f50","ffbc38",.97f,1,1.24f,1.06f),
        "npc.haven.quarryman" => new("crop","281e19","06","e3ab41","344752","fff2c6",1.07f,1.09f,1.3f,.91f,true),
        "npc.haven.orehand" => new("fade","573826","03","bb5525","393f47","edcf6b",1,.95f,1.22f,.97f),
        "npc.haven.belttech" => new("high_bun","1e1712","04","c28c32","2f4446","f8db8e",.91f,1,1.26f,.93f),
        "npc.haven.botanist" => new("high_bun","382519","02","eddfbb","334a51","57c9ac",1,.98f,1.23f,.98f),
        "npc.haven.grower" => new("sweep","382519","03","488378","334a51","57c9ac",1,.98f,1.23f,.98f),
        "npc.haven.sampler" => new("fade","382519","04","d4cda5","334a51","57c9ac",1,.98f,1.23f,.98f),
        "npc.haven.analyst" => new("crop","382519","05","e1e6d2","334a51","57c9ac",1,.98f,1.23f,.98f),
        "npc.haven.surveyor" => new("high_bun","382519","06","e3d9bf","334a51","57c9ac",1,.98f,1.23f,.98f),
        "npc.haven.smelter" => new("crop","49372c","05","b24e26","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.millwright" => new("sweep","49372c","04","d18729","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.loader" => new("fade","49372c","02","9c4632","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.fitter" => new("high_bun","49372c","06","d77b28","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.caster" => new("crop","49372c","07","c03e24","263744","f7c676",1,.98f,1.23f,.98f),
        "npc.haven.porter" => new("fade","271c19","07","e29d28","334054","f5e8bd",1.09f,1.05f,1.41f,.93f),
        "npc.haven.courier" => new("crop","733b2a","02","26748a","222c45","e4ce87",.96f,.94f,1.27f,1.16f),
        "npc.haven.trader" => new("waves","452622","05","93394b","473b32","e7bb6c",1.1f,1.08f,1.22f,.85f),
        "npc.haven.tech" => new("high_bun","914727","03","be5025","443b36","ffca53",1.04f,1.12f,1.34f,1.01f),
        "npc.haven.runner" => new("crop","211817","05","547948","273a39","ecddaa",.88f,.92f,1.43f,1.2f),
        "npc.haven.medic" => new("high_bun","5b3421","06","e9ede3","206268","e95a32",.96f,1.08f,1.24f,1.12f),
        "npc.haven.handler" => new("crop","302622","07","e58532","243849","a0e3ed",1.1f,1.03f,1.23f,.95f),
        "npc.haven.planner" => new("sweep","b7aea3","02","284d73","1b293f","f9bd52",1.03f,1.12f,1.32f,.83f,true),
        "npc.haven.yardmaster" => new("fade","1f1814","06","bc442b","2f3138","ffb547",1.06f,1.05f,1.32f,.95f),
        "npc.haven.ranger" => new("waves","2b1c14","05","17664f","3b3a33","ffb856",.97f,1.03f,1.28f,1),
        "npc.haven.bosun" => new("high_bun","8a4a26","04","fa701d","1d3557","f2c01f",.95f,1.02f,1.3f,.98f),
        "npc.haven.controller" => new("high_bun","38291f","04","235589","202e43","ffd578",1,.99f,1.1f,1.03f),
        "npc.haven.pilot" => new("sweep","3a2b22","05","24465c","2b3440","efa442",1.04f,1.02f,1,1,true),
        "npc.haven.copilot" => new("high_bun","7a3f22","03","24465c","2b3440","efa442",.94f,.98f,1,1),
        "npc.haven.rigger" => new("fade","514645","02","465883","443936","ffa54a",1.12f,1.08f,1.38f,.87f,true),
        _ => null
    };

    public void Prepare(EntityView view,AssetRegistry assets)
    {
        var body=view.Model;
        view.Worn["hair"]="hair."+Hair;
        if(Beard) view.Worn["beard"]="hair.beard";
        if(view.Label=="npc.quartermaster") view.Worn["feet"]="armor.boots.scout";
        var head=AssetRegistry.Descendants<MeshInstance3D>(body).FirstOrDefault(m=>m.Name=="head");
        if(head!=null) ShapeFace(head);
        assets.TintSlot(body,"skin","skin."+Skin);
        assets.Tint(body,"linen",new Color(Jacket),false);
        assets.Tint(body,"amber",new Color(Trim),false);
        assets.Tint(body,"binding",new Color(Trousers),false);
        assets.Tint(body,"suit",new Color(Trousers),false);
        HavenWorkwear.Fit(view,this,assets);
        view.Motion=HavenMotion.Create(body,Stride,Tempo,view.Label);
    }

    // Adjust the lower face in bind space. Keep the orbital sockets, brows,
    // hairline and neck seam fixed, along with the original skinning weights.
    private void ShapeFace(MeshInstance3D head)
    {
        if(head.Mesh is ArrayMesh source) head.Mesh=AssetRegistry.Cut(source,$"face {Jaw} {Nose}",()=>Shaped(source));
    }

    private ArrayMesh Shaped(ArrayMesh source)
    {
        var mesh=new ArrayMesh();
        for(int i=0;i<source.GetSurfaceCount();i++)
        {
            var data=source.SurfaceGetArrays(i);
            if(i==0)
            {
                var verts=data[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                for(int v=0;v<verts.Length;v++)
                {
                    var p=verts[v];
                    float face=Mathf.SmoothStep(.04f,.115f,-p.Z);
                    float jaw=face*Mathf.SmoothStep(1.505f,1.55f,p.Y)*(1-Mathf.SmoothStep(1.58f,1.644f,p.Y));
                    float nose=Mathf.SmoothStep(.125f,.158f,-p.Z)*(1-Mathf.SmoothStep(.005f,.029f,Mathf.Abs(p.X)))
                        *(1-Mathf.SmoothStep(.009f,.036f,Mathf.Abs(p.Y-1.61f)));
                    p.X*=1+jaw*(Jaw-1);
                    p.Y-=jaw*(Jaw-1)*.027f;
                    p.Z-=nose*(Nose-1)*.054f;
                    verts[v]=p;
                }
                data[(int)Mesh.ArrayType.Vertex]=verts;
            }
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles,data,flags:source.SurfaceGetFormat(i)&Mesh.ArrayFormat.FlagUse8BoneWeights);
            mesh.SurfaceSetMaterial(i,source.SurfaceGetMaterial(i));
            AssetRegistry.Keep(mesh,i,data);
        }
        return mesh;
    }

    public void Finish(EntityView v)
    {
        foreach(var (slot,node) in v.WornNodes)
        {
            if(node.HasMeta("haven_color")) continue;
            node.SetMeta("haven_color",true);
            foreach(var mi in AssetRegistry.Descendants<MeshInstance3D>(node))
            for(int i=0;i<mi.Mesh.GetSurfaceCount();i++)
            {
                var mat=mi.GetActiveMaterial(i);
                if(mat==null) continue;
                string color=slot is "hair" or "beard" ? Dye : mat.ResourceName switch {
                    "armor_plate" or "armor_heavy" => slot=="legs" ? Trousers : Jacket,
                    "armor_trim" or "armor_decal" => Trim,
                    _ => null
                };
                if(color!=null && AssetRegistry.Tinted(mat,new Color(color),false) is Material copy)
                    mi.SetSurfaceOverrideMaterial(i,copy);
            }
        }
    }
}
