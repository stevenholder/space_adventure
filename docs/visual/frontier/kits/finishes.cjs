// Render fictional inventory thumbnails from existing unmodified game meshes.
const {load,project}=require('../fleets/project.cjs'),sharp=require('sharp')
const teams=require('./identity.json'),items=require('../../../../server/data/items.json').items
const bg='#0b202a',paper='#fff1d7',pale='#8ce3e7'
const svg=s=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1320">'+s+'</svg>')
const text=(x,y,t,n=24,c=paper,w=500)=>'<text font-family="Segoe UI" x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+n+'" font-weight="'+w+'">'+t+'</text>'
const box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
const rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16))
function mark(id,x,y,k){
 const m=id==='L'?'<path d="M0 35L16 0H27L11 35Z M20 35L36 0H47L31 35Z"/>':id==='C'?'<path d="M0 0H44V9H0Z M4 37V29A18 18 0 0 1 40 29V37H30V29A8 8 0 0 0 14 29V37Z"/>':'<circle cx="22" cy="18" r="16" stroke="#fff4de" stroke-width="5" fill="none"/><circle cx="22" cy="18" r="5"/>'
 return '<g transform="translate('+x+' '+y+') scale('+k+')" fill="#fff4de">'+m+'</g>'
}
async function run(){
 const models=[]
 for(let name of ['pulse','dmr','smg','sidearm']){
 const faces=await load('../../../../art/weapons/'+name+'.glb'),points=faces.flatMap(f=>[f.a,f.b,f.c])
 const limits=[0,1,2].map(k=>points.reduce(([a,b],p)=>[Math.min(a,p[k]),Math.max(b,p[k])],[Infinity,-Infinity]))
 const len=limits[2][1]-limits[2][0],height=limits[1][1]-limits[1][0]
 const scale=Math.min(745/len,289/height)
 for(const p of new Set(points)){
 p[2]-=(limits[2][0]+limits[2][1])/2
 p[1]+=(390*.37)/scale-(limits[1][0]+limits[1][1])/2
 }
 models.push({name,faces,len,height,scale})
 }
 for(const f of teams){
 const code=f.code,L=code==='L',A=code==='A',primary=f.palette[0],layers=[]
 let s=box(0,0,1920,1320,bg)+box(44,45,108,102,primary)+mark(code,66,67,1.45)+text(190,76,'SUNWARD DIVIDE    /    SERVICE COLOURS',23,pale,700)+text(186,139,f.name,58,paper,700)
 s+=text(1450,109,'PRIMARY   /   CHOOSE ONE',25,paper,650)
 for(const [i,m] of models.entries()){
 const x=44+928*(i%2),y=194+505*Math.floor(i/2),item=items.find(t=>t.id==='weapon.'+m.name)
 s+=box(x,y,900,478,A?'#d1dcd5':L?'#d8cab7':'#c8d7dc')+box(x,y,900,10,primary)
 s+=text(x+26,y+59,'0'+(i+1)+'    /    '+item.name.toUpperCase(),25,bg,700)
 s+=text(x+26,y+445,item.id,22,bg,600)+box(x+788,y+396,85,60,primary)+mark(code,x+809,y+410,.87)
 const width=1024,height=512,data=Buffer.alloc(width*height*3)
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
 const u=x/width,v=.5-y/height
 const stripe=L?u+v*.14:u
 const tag=L?(stripe>.47&&stripe<.49)||(stripe>.51&&stripe<.53):A?Math.abs(Math.hypot((u-.51)*m.len/m.height,v-.08)-.093)<.017||Math.hypot((u-.51)*m.len/m.height,v-.08)<.023:(u>.43&&u<.46||u>.47&&u<.50)&&v>.02&&v<.12
 const c=tag?'#fff3cf':stripe>.34&&stripe<.63&&v>-.13?primary:
 (u>.74&&v>.04||u>.21&&u<.33&&v>-.05)?(A?'#dfeddb':L?'#bc5034':'#d79e3c'):
 (v<-.16&&u>.5)?(L?'#ad855b':A?'#57776f':'#3f5f81'):(A?'#8ba7a2':'#465161')
 const color=rgb(c)
 for(let k=0;k<3;k++)data[(y*width+x)*3+k]=color[k]
 }
 const uv=p=>[...p.slice(0,3),.5+.999*p[2]/m.len,.5-.999*(p[1]-390*.37/m.scale)/m.height]
 const styled=m.faces.map(face=>{
 const lum=Math.max(.32,Math.min(1.22,Math.max(...face.mul)))
 return {a:uv(face.a),b:uv(face.b),c:uv(face.c),image:{info:{width,height},data},mul:[lum,lum,lum]}
 })
 layers.push({input:await project(styled,854,390,m.scale,true),left:x+23,top:y+47})
 }
 s+=text(45,1254,f.mark+'    /    '+f.detail,26,pale,650)+text(1010,1254,'Game models    •    Illustrative finishes    •    Independent scales',23)
 await sharp(svg(s)).composite(layers).webp({quality:94}).toFile('kit-'+code+'-arms.webp')
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
