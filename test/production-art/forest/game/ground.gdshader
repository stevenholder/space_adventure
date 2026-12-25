shader_type spatial;
render_mode cull_disabled;
uniform vec4 tone:source_color;
varying vec3 wp;
float hash(vec2 a){return fract(sin(dot(a,vec2(12.9898,78.23)))*43758.5453);}
float n(vec2 p){vec2 f=smoothstep(0.,1.,fract(p));vec2 q=floor(p);return mix(mix(hash(q),hash(q+vec2(1,0)),f.x),mix(hash(q+vec2(0,1)),hash(q+vec2(1)),f.x),f.y);}
void vertex(){wp=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;}
void fragment(){vec2 p=wp.xz+wp.y*.41;float h=.35+.54*n(p*2.)+.3*n(p*12.)+.2*n(p*49.)+.24*n(p*230.);float shade=COLOR.r;
float patches=n(p*.85)*.58+n(p*3.8)*.26+n(p*27.)*.16;
float moss=smoothstep(.45,.71,patches)*shade;
vec3 soil=mix(tone.rgb,vec3(.17,.075,.033),shade*.84);
ALBEDO=mix(soil,vec3(.133,.145,.049),moss)*h;ROUGHNESS=.91;}
