const fs=require('node:fs'),sharp=require('sharp'),{load,project}=require('./project.cjs')
const fleet=require('./fleet.json'),vehicles=require('../../../../server/data/vehicles.json').vehicles
const root='../../../../art/',ink='#0b1f2a',cream='#fff1d7',blue='#87e8ee',gold='#ffd17c'
const txt=(x,y,t,size=24,c=cream,b=500,a='start')=>'<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+size+'" font-weight="'+b+'" fill="'+c+'" text-anchor="'+a+'">'+t+'</text>'
const rect=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
const disk=(x,y,r,c)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+ink+'" stroke-width="3"/>'
const svg=(s)=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1310">'+s+'</svg>')
const fmt=n=>Number(n.toFixed(2)),stats=[]
function bounds(boxes){
 return [0,1,2].map(i=>[Math.min(...boxes.map(b=>b.center[i]-b.half[i])),Math.max(...boxes.map(b=>b.center[i]+b.half[i]))])
}
async function plate(f,v){
 const row=vehicles.find(x=>x.id===v.reference),r={...vehicles.find(x=>x.id===row.like),...row}
 const asset=r.moves==='air'?'ships/'+v.kind+'_'+f.brand+'.glb':'vehicles/'+r.asset.slice(8)+'.glb'
 const faces=await load(root+asset)
 const ext=[0,1,2].map(()=>[0,0])
 for(let face of faces)for(let p of [face.a,face.b,face.c])for(let k=0;k<3;k++){
 ext[k][0]=Math.min(ext[k][0],p[k]);ext[k][1]=Math.max(ext[k][1],p[k])
 }
 const boxes=r.hull.rooms?.length?r.hull.rooms:[r.hull.box]
 const h=bounds(boxes.map(b=>{
 const [x,y,z]=b.half,t=(b.pitch||0)*Math.PI/180,c=Math.abs(Math.cos(t)),s=Math.abs(Math.sin(t))
 return {center:b.center,half:[x,c*y+s*z,c*z+s*y]}
 }))
 const [width,height,length]=h.map(([a,b])=>fmt(b-a))
 const rx=Math.max(...ext[0].map(Math.abs),Math.abs(r.exit[0]),...h[0].map(Math.abs))
 const rz=Math.max(...ext[2].map(Math.abs),...h[2].map(Math.abs))
 const s=Math.floor(Math.min(345/rx,422/rz,365/ext[1][1],52/Math.max(.01,-ext[1][0])))
 if(s<1)throw Error(asset)
 const key=f.code+'-'+v.kind
 const top=await project(faces,780,910,s,false),side=await project(faces,930,460,s,true)
 stats.push({key,reference:r.id,asset,scale:s,width,height,length,upper:fmt(h[1][1]),seats:r.seats.length,crew:r.crew||0,cargo:r.cargo,clear:r.clear,exit:r.exit})
 let base=rect(0,0,1920,1310,ink)+rect(40,205,809,964,'#1a3642')+rect(883,205,992,503,'#1a3642')
 for(let i=-20;i<=20;i++){
 const x=444+i*s,y=685+i*s
 if(x>40&&x<849)base+=rect(x,205,1,964,'#2c4b57')
 if(y>205&&y<1169)base+=rect(40,y,809,1,'#2c4b57')
 }
 base+=rect(883,623,992,2,'#5a7e88')
 let t=rect(40,33,12,105,f.color)+txt(79,61,f.name.toUpperCase()+'     /     '+v.kind.toUpperCase(),22,blue,700)
 t+=txt(78,128,v.call,58,cream,700)+txt(1872,70,v.role,38,cream,700,'end')
 t+=txt(1872,121,v.proposal?'NEUTRAL TRUCK REFERENCE    /    PROPOSED BODY':'CURRENT MODEL    /    SERVICE CONCEPT',21,gold,700,'end')
 t+=txt(40,187,'PLAN    /    FRONT ↑     •     1 m GRID',21,blue,700)+txt(883,187,'PROFILE    /    FRONT LEFT     •     SAME SCALE',21,blue,700)
 const outline=(x,y,w,h)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="none" stroke="#95f9ff" stroke-dasharray="10 6" stroke-width="2"/>'
 t+=outline(444-h[0][1]*s,685-h[2][1]*s,width*s,length*s)
 t+=outline(1379-h[2][1]*s,623-h[1][1]*s,length*s,height*s)
 r.seats.forEach(({pos:p},i)=>{
 const x=444-s*p[0],y=685-s*p[2]
 t+=disk(x,y,15,i===0?gold:blue)+txt(x,y+6,i+1,16,ink,700,'middle')
 })
 const [x,,z]=r.exit
 t+=disk(444-s*x,685-s*z,15,'#ff9470')+txt(444-s*x,691-s*z,'E',16,ink,800,'middle')
 let bar=s<55?4:1
 t+=rect(61,1105,bar*s+29,53,ink)+rect(74,1143,bar*s,5,cream)+txt(74,1133,bar+' m',19)
 t+=txt(896,776,r.id,34,cream,700)+txt(897,821,asset,22,blue)
 const pairs=[['Hull extent    L × W × H',length+' × '+width+' × '+height+' m'],['Upper hull above origin',fmt(h[1][1])+' m'],['Seat count    /    hold',r.seats.length+'    /    '+r.cargo.toLocaleString('en-US')+' kg'],['Placement clearance',r.clear+' m'],['Exit point    X, Y, Z',r.exit.join(', ')+' m']]
 pairs.forEach(([l,m],i)=>{const y=897+i*61;t+=txt(897,y,l,25,cream)+txt(1855,y,m,26,gold,650,'end')})
 t+=txt(40,1230,'Numbered seats    /    E exit reference    /    Dashed bounds enclose collision boxes    /    Reference model in rest pose',24,blue)
 t+=txt(40,1275,v.proposal?'Study only. Seats, hold and clearance belong to the reference truck. No new vehicle definition.':'Check doors, deck contact, animation and actual clearance in the game.',22,cream)
 await sharp(svg(base)).composite([{input:top,left:54,top:230},{input:side,left:914,top:223},{input:svg(t)}]).webp({quality:94}).toFile('plans/'+key+'.webp')
}
async function run(){
 fs.mkdirSync('plans',{recursive:true})
 for(const f of fleet)for(const v of f.vehicles)await plate(f,v)
 fs.writeFileSync('references.json',JSON.stringify(stats,null,2)+'\n')
}
run().catch(e=>{console.error(e);process.exitCode=1})
