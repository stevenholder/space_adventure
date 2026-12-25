shader_type spatial;
render_mode cull_disabled;
uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D gold : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D barknormal : hint_normal, filter_linear_mipmap_anisotropic;
uniform vec4 tint : source_color = vec4(1.);
uniform float rough;
uniform int kind;
uniform int tier;
uniform vec3 offset;
uniform bool batched;
instance uniform float variant;
uniform vec2 eye;
uniform float phase;
uniform float elapsed;
uniform vec3 viewer;
varying flat float golden;
varying flat float clip_at;
varying flat float outgoing;
varying float local_h;
void vertex(){
 local_h=VERTEX.y+offset.y;
 VERTEX+=offset;
 if(kind>=2){
  vec3 wp=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
  vec2 origin=MODEL_MATRIX[3].xz;
  float seed=dot(origin,vec2(1.237,2.218));
  float gust=sin(dot(wp.xz,vec2(.62,.27))-elapsed*1.47);
  float detail=sin(elapsed*3.27+dot(wp,vec3(4.21,2.8,3.15))+seed);
  float flex=kind==2 ? (.18+.82*smoothstep(.02,.98,UV.y)) : .64;
  float sway=.057*gust+.028*detail+.024*sin(elapsed*1.72+seed);
  vec3 motion=vec3(sway,.026*detail,.48*sway)*flex;
  if(tier==0){
   vec3 delta=wp-viewer;
   float contact=(1.-smoothstep(.48,1.6,length(delta*vec3(1.,1.25,1.))));
   vec2 pull=normalize(origin-viewer.xz+vec2(.001));
   motion+=vec3(.83*pull.x,.84,.83*pull.y)*contact*(.78+.22*flex);
  }
  VERTEX+=(motion*mat3(MODEL_MATRIX))/dot(MODEL_MATRIX[0].xyz,MODEL_MATRIX[0].xyz);
 }
 golden=batched ? INSTANCE_CUSTOM.r : variant;
 float d=length(eye-MODEL_MATRIX[3].xz);
 float a=smoothstep(5.80,6.60,d);
 float b=smoothstep(11.86,12.94,d);
 outgoing=tier==0 || (tier==1 && d>9.)?1.:0.;
 clip_at=tier==0 || (tier==1 && d<9.) ? a:b;
}
void fragment(){
 float noise=fract(phase+52.982*fract(dot(floor(FRAGCOORD.xy),vec2(.06711056,.00583715))));
 if(outgoing>.5 ? noise<clip_at : noise>=clip_at) discard;
 vec4 tex=tint;
 if(kind>0)tex=texture(paint,UV);
 if(kind==3 && golden>.5)tex=texture(gold,UV);
 if(kind==3 && tex.a<.43)discard;
 if(kind==1){
  vec3 grain=texture(paint,UV*5.3).rgb;
  tex.rgb*=clamp(.84+grain*.65,.82,1.22);
  tex.rgb*=mix(.65,1.,smoothstep(0.,.16,local_h));
 }
 if(kind==2){
  float axis=abs(UV.x-.5);
  float rib=abs(fract((UV.y-axis*.63)*18.)-.5);
  float vein=(1.-smoothstep(.015,.07,rib))*.15+(1.-smoothstep(.002,.015,axis))*.26;
  tex.rgb*=1.+vein*(1.-smoothstep(.001,.018,fwidth(UV.y)));
 }
 ALBEDO=tex.rgb;
 ROUGHNESS=rough;
 SPECULAR=kind>=2?.12:.35;
 if(kind==1)NORMAL_MAP=mix(texture(barknormal,UV).rgb,texture(barknormal,UV*5.3).rgb,.29);
 if(kind>=2){
  if(!FRONT_FACING) NORMAL=-NORMAL;
  BACKLIGHT=tex.rgb*vec3(.46,.4,.24);
  EMISSION=tex.rgb*(FRONT_FACING?.035:.105);
 }
}
