using Godot;

namespace SpaceAdventure.Game;

// The spillway lip and sheet geometry live in canopy.py. Local metres keep
// the flow vertical regardless of the shore segment's orientation.
internal static class CanopyFalls
{
    internal static ShaderMaterial Curtain(bool pool)
    {
        var material=HavenCoast.Paint("""
            shader_type spatial;
            render_mode cull_disabled, unshaded, depth_draw_never;
            // NOISE
            uniform bool pool;
            varying vec3 p;
            void vertex(){
                p=VERTEX;
                if(!pool){
                    float drift=1.-smoothstep(0.,16.23,VERTEX.y);
                    VERTEX.x+=.13*drift*sin(TIME*2.4+VERTEX.x*5.+VERTEX.y*.8);
                }
            }
            void fragment(){
                if(pool) {
                    vec2 q=vec2(p.x,abs(p.z)-5.56);
                    float r=length(q*vec2(.71,1.));
                    float n=field(q*2.+vec2(TIME*.34,TIME*.61));
                    float edge=r+.86*n;
                    float wave=.5+.5*cos(edge*14.-TIME*6.);
                    ALBEDO=mix(vec3(.16,.58,.55),vec3(.93,1.,.98),smoothstep(.22,.73,n+.25*wave));
                    ALPHA=(1.-smoothstep(1.4,3.83,edge))*(.26+.65*n+.24*wave);
                }else{
                    // Free-fall time from the lip accelerates streaks toward the pool.
                    float flight=sqrt(max(0.,(16.25-p.y)/4.905));
                    float phase=flight-TIME;
                    float x=p.x+.082*sin(6.*flight+TIME*2.);
                    float spray=field(vec2(3.5*x,phase*3.4));
                    float stream=grain(vec2(x*18.,phase*5.));
                    float strands=grain(vec2(x*51.,phase*13.));
                    float density=.49*spray+.34*stream+.17*strands;
                    float froth=1.-smoothstep(.2,4.1,p.y);
                    float white=smoothstep(.24,.77,density+.13*froth);
                    ALBEDO=mix(vec3(.17,.44,.53),vec3(.95,1.,1.),white);
                    ALPHA=clamp(.22+.69*white+.09*strands+.12*froth,.1,.98);
                }
            }
            """);
        material.SetShaderParameter("pool",pool);
        return material;
    }

    internal static void Spray(Node3D pivot)
    {
        var mist=HavenCoast.Paint("""
            shader_type spatial;
            render_mode unshaded, cull_disabled, depth_draw_never;
            // NOISE
            void vertex(){
                float size=length(MODEL_MATRIX[0].xyz);
                MODELVIEW_MATRIX=VIEW_MATRIX*mat4(INV_VIEW_MATRIX[0]*size,INV_VIEW_MATRIX[1]*size,
                    INV_VIEW_MATRIX[2]*size,MODEL_MATRIX[3]);
            }
            void fragment(){
                float n=field(UV*4.+vec2(.23*TIME,.34*TIME));
                ALBEDO=vec3(.78,.92,.94);
                ALPHA=(1.-smoothstep(.02,.5,length(UV-.5)))*n*.35;
            }
            """);
        pivot.AddChild(new GpuParticles3D {
            Position=new(0,.17f,5.48f), Amount=82, Lifetime=2.5, Preprocess=2.5, LocalCoords=true,
            VisibilityRangeEnd=164, VisibilityAabb=new Aabb(new(-9,-3,-6),new(18,11,14)),
            CastShadow=GeometryInstance3D.ShadowCastingSetting.Off,
            ProcessMaterial=new ParticleProcessMaterial {
                EmissionShape=ParticleProcessMaterial.EmissionShapeEnum.Box,EmissionBoxExtents=new(3,.15f,.89f),
                Direction=new(0,1,.46f),Spread=52,InitialVelocityMin=.65f,InitialVelocityMax=1.96f,
                Gravity=new(0,-.62f,.23f),ScaleMin=.61f,ScaleMax=1.34f },
            DrawPass1=new QuadMesh { Size=new(3.1f,2.4f), Material=mist }
        });
    }
}
