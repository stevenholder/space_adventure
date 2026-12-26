// Orthographic reference renderer for the checked-in meshes, in their rest pose.
const {NodeIO}=require('@gltf-transform/core'),sharp=require('sharp')
async function load(file){
 const doc=await new NodeIO().read(file),faces=[],textures=new Map()
 for(const node of doc.getRoot().listNodes()){
 const mesh=node.getMesh()
 if(!mesh)continue
 const m=node.getWorldMatrix()
 for(const p of mesh.listPrimitives()){
 const mat=p.getMaterial(),tex=mat?.getBaseColorTexture(),base=mat?.getBaseColorFactor()||[1,1,1,1]
 if(tex&&!textures.has(tex))textures.set(tex,await sharp(tex.getImage()).removeAlpha().toColourspace('srgb').raw().toBuffer({resolveWithObject:true}))
 const image=textures.get(tex),pos=p.getAttribute('POSITION'),uv=p.getAttribute('TEXCOORD_0'),inds=p.getIndices()?.getArray()
 const pts=[]
 for(let j=0;j<pos.getCount();j++){
 const [x,y,z]=pos.getElement(j,[])
 const xyz=[0,1,2].map(i=>m[i]*x+m[i+4]*y+m[i+8]*z+m[i+12])
 pts.push([...xyz,...(uv?uv.getElement(j,[]):[0,0])])
 }
 for(let i=0;i<(inds?.length||pts.length);i+=3){
 const [a,b,c]=[0,1,2].map(j=>pts[inds?inds[i+j]:i+j])
 const u=b.map((v,k)=>v-a[k]),v=c.map((v,k)=>v-a[k])
 const [x,y,z]=[0,1,2].map(k=>u[(k+1)%3]*v[(k+2)%3]-v[(k+1)%3]*u[(k+2)%3])
 const lum=.78+.42*(-.45*x+.83*y-.3*z)/(Math.hypot(x,y,z)||1)
 const tint=base[3]<.7?[.11,.37,.53]:base
 faces.push({a,b,c,image,mul:tint.slice(0,3).map(f=>Math.pow(f,1/2.2)*lum)})
 }
 }
 }
 return faces
}
function project(faces,w,h,scale,side){
 const rgba=Buffer.alloc(w*h*4),depth=new Float32Array(w*h).fill(-Infinity)
 function at([x,y,z,u,v]){
 return side?[w/2+z*scale,h*.87-y*scale,-x,u,v]:[w/2+x*scale,h/2+z*scale,y,u,v]
 }
 for(const f of faces){
 const a=at(f.a),b=at(f.b),c=at(f.c)
 const x0=Math.max(0,Math.floor(Math.min(a[0],b[0],c[0]))),x1=Math.min(w-1,Math.ceil(Math.max(a[0],b[0],c[0])))
 const y0=Math.max(0,Math.floor(Math.min(a[1],b[1],c[1]))),y1=Math.min(h-1,Math.ceil(Math.max(a[1],b[1],c[1])))
 const dx=b[0]-a[0],dy=b[1]-a[1],ex=c[0]-a[0],ey=c[1]-a[1],det=dx*ey-dy*ex
 if(Math.abs(det)<.00001)continue
 for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){
 const s=((x-a[0])*ey-(y-a[1])*ex)/det,t=((y-a[1])*dx-(x-a[0])*dy)/det,r=1-s-t
 if(s<0||t<0||r<0)continue
 const i=y*w+x,z=r*a[2]+s*b[2]+t*c[2]
 if(z<=depth[i])continue
 depth[i]=z
 let offset=0
 if(f.image){
 const {width,height}=f.image.info
 const u=r*a[3]+s*b[3]+t*c[3],v=r*a[4]+s*b[4]+t*c[4]
 offset=3*(Math.floor((u-Math.floor(u))*width)+width*Math.floor((v-Math.floor(v))*height))
 }
 for(let k=0;k<3;k++)rgba[4*i+k]=Math.min(255,(f.image?f.image.data[offset+k]:192)*f.mul[k]+12)
 rgba[4*i+3]=255
 }
 }
 return sharp(rgba,{raw:{width:w,height:h,channels:4}}).png().toBuffer()
}
module.exports={load,project}
