using System.Linq;
using Godot;
using static Godot.Mathf;

namespace SpaceAdventure.Game;

// Civilian movement in colonist bind space (+Y up, -Z forward).
// Phase follows actual distance drawn rather than elapsed animation time.
internal sealed class HavenMotion
{
    private readonly Skeleton3D rig;
    private readonly Transform3D[] rest;
    private readonly Quaternion[] basis;
    private readonly int pelvis,spine,neck,head;
    private readonly Limb[] sides;
    private readonly float stride,tempo;
    private float phase,walk,time,attention;
    private readonly bool attendant;
    private readonly HavenActivity activity;
    private sealed record Limb(int Side,int Thigh,int Knee,int Foot,int Arm,int Elbow,int Wrist);

    public static HavenMotion Create(Node3D model,float stride,float tempo,string role)
    {
        var rig=AssetRegistry.Descendants<Skeleton3D>(model).FirstOrDefault();
        if(rig==null) return null;
        foreach(string bone in new[]{"pelvis","spine_01","neck_01","head","thigh_l","calf_l","foot_l",
            "thigh_r","calf_r","foot_r","upperarm_l","lowerarm_l","hand_l","upperarm_r","lowerarm_r","hand_r"})
            if(BoneMirror.Find(rig,bone)<0) return null;
        foreach(var player in AssetRegistry.Descendants<AnimationPlayer>(model)) player.Stop();
        rig.ResetBonePoses();
        return new HavenMotion(rig,stride,tempo,role);
    }

    private HavenMotion(Skeleton3D skeleton,float stride,float tempo,string role)
    {
        rig=skeleton;
        attendant=role is "npc.nera" or "npc.mira" or "npc.quartermaster" or "npc.dispatcher";
        if(!attendant) activity=new HavenActivity(rig,role);
        this.stride=stride;
        this.tempo=tempo;
        time=tempo*39;
        phase=tempo%1;
        rest=Enumerable.Range(0,rig.GetBoneCount()).Select(rig.GetBoneGlobalRest).ToArray();
        basis=rest.Select(t=>t.Basis.GetRotationQuaternion()).ToArray();
        pelvis=BoneMirror.Find(rig,"pelvis");
        spine=BoneMirror.Find(rig,"spine_01");
        neck=BoneMirror.Find(rig,"neck_01");
        head=BoneMirror.Find(rig,"head");
        Limb Side(string s,int sign) => new(sign,BoneMirror.Find(rig,"thigh_"+s),BoneMirror.Find(rig,"calf_"+s),
            BoneMirror.Find(rig,"foot_"+s),BoneMirror.Find(rig,"upperarm_"+s),BoneMirror.Find(rig,"lowerarm_"+s),BoneMirror.Find(rig,"hand_"+s));
        sides=new[]{Side("l",-1),Side("r",1)};
        RelaxHand("l",1);
        RelaxHand("r",-1);
    }

    private void RelaxHand(string side,int inward)
    {
        // Curl the fingers slightly into the palm, increasing toward the
        // little finger. Articulate each joint in its own local frame.
        string[] fingers={"index","middle","ring","pinky"};
        for(int f=0;f<fingers.Length;f++)
        for(int j=1;j<=3;j++)
        {
            int id=BoneMirror.Find(rig,$"{fingers[f]}_0{j}_{side}");
            if(id<0) continue;
            Vector3 local=basis[id].Inverse()*(Vector3.Right*inward);
            var axis=Vector3.Up.Cross(local).Normalized();
            if(!axis.IsNormalized()) continue;
            var curl=new Quaternion(axis,(.18f+.043f*f)*(j==2 ? 1.25f : .77f));
            rig.SetBonePoseRotation(id,rig.GetBoneRest(id).Basis.GetRotationQuaternion()*curl);
        }
    }

    // Express a bind-space rotation in the moving parent's frame.
    private void Pose(int bone,Quaternion delta,Quaternion parent)
    {
        var q=basis[rig.GetBoneParent(bone)].Inverse()*parent.Inverse()*delta*basis[bone];
        rig.SetBonePoseRotation(bone,q.Normalized());
    }

    public void Advance(float distance,float speed,float dt,byte state)
    {
        time+=dt*tempo;
        phase=(phase+Min(distance,2*dt)/stride)%1;
        walk=Lerp(walk,SmoothStep(.08f,.88f,speed),1-Exp(-12*dt));
        float step=Tau*phase;
        float breath=Sin(time*1.67f), settle=Sin(time*1.13f);
        float sway=Lerp(.028f*settle,.027f*Sin(step),walk);
        float drop=Lerp(.019f+.002f*breath,.027f+.024f*Cos(2*step),walk);
        activity?.Update(state,dt,.018f-drop);
        float action=activity?.Weight ?? 0;
        var offset=new Vector3(sway,-drop,0);
        var parent=rig.GetBoneParent(pelvis);
        rig.SetBonePosePosition(pelvis,rig.GetBoneRest(pelvis).Origin+basis[parent].Inverse()*offset);
        var hips=new Quaternion(Vector3.Up,-.085f*Cos(step)*walk)*new Quaternion(Vector3.Back,sway*.85f);
        var chest=new Quaternion(Vector3.Up,.103f*Cos(step)*walk+.032f*settle)*
            new Quaternion(Vector3.Right,-.052f*walk+.013f*breath)*new Quaternion(Vector3.Back,-sway*.94f);
        if(action>0)
            chest=new Quaternion(Vector3.Right,activity.Lean*action)*chest;
        Pose(pelvis,hips,Quaternion.Identity);
        Pose(spine,chest,hips);
        // Staff acknowledge an approaching player without spinning to follow
        // someone who has already passed behind the counter.
        float yaw=0;
        if(attendant && rig.GetViewport()?.GetCamera3D() is Camera3D eye)
        {
            var p=rig.ToLocal(eye.GlobalPosition);
            if(p.Z<-.2f && p.LengthSquared()<20) yaw=Clamp(Atan2(-p.X,-p.Z),-.77f,.77f);
        }
        attention=Lerp(attention,yaw,1-Exp(-4*dt));
        float glance=SmoothStep(.2f,.9f,Sin(time*.81f))*Sin(time*1.55f)*(.34f-.25f*walk);
        var look=new Quaternion(Vector3.Up,attention+glance*(1-Abs(attention))+.035f*settle)*new Quaternion(Vector3.Right,-.038f+.035f*Sin(time*1.24f));
        if(action>0)
            look=look.Slerp(new Quaternion(Vector3.Up,activity.Turn)*new Quaternion(Vector3.Right,activity.Nod),action);
        var half=chest.Slerp(look,.48f);
        Pose(neck,half,chest);
        Pose(head,look,half);
        foreach(var leg in sides)
        {
            float side=leg.Side;
            float t=(phase+(side>0 ? .5f : 0))%1;
            float swing=Clamp((t-.5f)*2,0,1);
            float lift=Sin(Pi*swing);
            // The planted foot travels backwards at ground speed for half
            // a stride. Roll the trailing heel, then lift and pass the shin.
            float z=t<.5f ? t-.25f : .25f-.5f*SmoothStep(0,1,swing);
            float roll=walk*(-.42f*lift*(1-swing)+.095f*Cos(Tau*t));
            var hip=rest[pelvis].Origin+offset+hips*(rest[leg.Thigh].Origin-rest[pelvis].Origin);
            var ankle=new Vector3(side*Lerp(.128f,.086f,walk),
                rest[leg.Foot].Origin.Y+walk*(.088f*lift+.013f*Abs(Cos(Tau*t))),stride*z*walk);
            var upper=rest[leg.Knee].Origin-rest[leg.Thigh].Origin;
            var lower=rest[leg.Foot].Origin-rest[leg.Knee].Origin;
            var axis=(ankle-hip).Normalized();
            float length=Min(hip.DistanceTo(ankle),upper.Length()+lower.Length()-.0002f);
            float along=(upper.LengthSquared()-lower.LengthSquared()+length*length)/(2*length);
            var bend=new Vector3(side*.08f,0,-1).Slide(axis).Normalized();
            var knee=hip+axis*along+bend*Sqrt(Max(0,upper.LengthSquared()-along*along));
            var thigh=new Quaternion(upper.Normalized(),(knee-hip).Normalized());
            var shin=new Quaternion(lower.Normalized(),(ankle-knee).Normalized());
            Pose(leg.Thigh,thigh,hips);
            Pose(leg.Knee,shin,thigh);
            Pose(leg.Foot,new Quaternion(Vector3.Right,roll),shin);
            float armSwing=.265f*Cos(t*Tau-.23f)*walk;
            float restArm=(1-walk)*SmoothStep(.24f,.89f,side*Sin(time*.93f))*(attendant ? .65f : .26f);
            var armDir=new Vector3(side*(.156f+.02f*breath),-1,.086f+armSwing);
            var arm=new Quaternion((rest[leg.Elbow].Origin-rest[leg.Arm].Origin).Normalized(),armDir.Normalized());
            var forearm=rest[leg.Wrist].Origin-rest[leg.Elbow].Origin;
            var target=new Vector3(-side*(.008f+.52f*restArm),-1+restArm,-.24f+armSwing+.033f*settle-.49f*restArm);
            var elbow=new Quaternion(forearm.Normalized(),target.Normalized());
            if(action>0)
            {
                float amount=activity.Hand(leg.Side,out var wrist);
                if(amount>0)
                {
                    var mid=rest[pelvis].Origin+offset+hips*(rest[spine].Origin-rest[pelvis].Origin);
                    var shoulder=mid+chest*(rest[leg.Arm].Origin-rest[spine].Origin);
                    var bicep=rest[leg.Elbow].Origin-rest[leg.Arm].Origin;
                    // Solve the two-link reach with elbows down and out, then
                    // ease in from the gait rather than snapping a hand to a tool.
                    Vector3 direction=(wrist-shoulder).Normalized();
                    float reach=Clamp(shoulder.DistanceTo(wrist),.09f,bicep.Length()+forearm.Length()-.001f);
                    float proj=(bicep.LengthSquared()-forearm.LengthSquared()+reach*reach)/(2*reach);
                    var pole=new Vector3(side*.58f,-1,.22f).Slide(direction).Normalized();
                    Vector3 hinge=direction*proj+pole*Sqrt(Max(0,bicep.LengthSquared()-proj*proj));
                    arm=arm.Slerp(new Quaternion(bicep.Normalized(),hinge.Normalized()),amount);
                    elbow=elbow.Slerp(new Quaternion(forearm.Normalized(),(direction*reach-hinge).Normalized()),amount);
                }
            }
            Pose(leg.Arm,arm,chest);
            Pose(leg.Elbow,elbow,arm);
        }
    }
}
