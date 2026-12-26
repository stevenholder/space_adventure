const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const base='../../../../server/data/frontier/',world=require(base+'world.json'),layouts=require(base+'layouts.json')
const fleet=require('../fleet/fleet.json'),camps=require('./camps.json')
const kit=Object.assign({},...['common','compact','league','assembly'].map(k=>require(base+'solids/'+k+'.json')))
const bg='#091a26',gold='#ffd17f',ice='#85e6da',paper='#faf2da',grey='#aec5cf',blue='#263f50'
function data(t){
 const id=t.id,site=require(base+'sites/'+id+'.json'),layout=layouts[id]
 const node=k=>world.nodes.find(n=>n.id===k)
 assert.equal(node(id).name,t.name)
 const towns=Object.keys(layout.links).filter(k=>node(k).type==='town').sort((a,b)=>node(a).lon-node(b).lon)
 assert.equal(towns.length,2)
 const kind=k=>world.edges.find(e=>[e.a,e.b].includes(id)&&[e.a,e.b].includes(k))?.type
 for(const k of towns)assert.equal(kind(k),'track')
 const points=t.stops.map(([k,label])=>{
 const o=site.put.find(a=>a.id.endsWith('.'+k))
 return [label,o.east,o.north]
 })
 return {...t,points,site,layout,towns,kind,node,color:fleet.find(f=>f.id===id[0]).color}
}
async function plate(d,type){
 const {id,color,site,layout}=d
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1280">'
 function rect(x,y,w,h,c,b=c,r=0){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+b+'" stroke-width="2" rx="'+r+'"/>'}
 function txt(x,y,v,n=24,c=paper,a='start'){s+='<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+n+'" font-weight="600" fill="'+c+'" text-anchor="'+a+'">'+v+'</text>'}
 const mid=(x,y,v,n,c)=>txt(x,y,v,n,c,'middle')
 function line(ps,c,w=4,dash='none'){s+='<polyline points="'+ps.map(([x,y])=>x+','+y).join(' ')+'" stroke="'+c+'" stroke-width="'+w+'" fill="none" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>'}
 rect(0,0,1800,1280,bg);rect(58,53,12,98,color)
 txt(96,82,id+'    /    '+'RAW FREIGHT    /    '+d.towns.map(k=>d.node(k).name.toUpperCase()).join('    OR    '),24,color)
 txt(94,151,d.name+'    /    '+(type==='yard'?'Gathering grounds':'Storage and loading'),53)
 txt(1730,132,type==='yard'?'01    /    NORTH ↑':'02    /    LOCAL DETAIL   /   NORTH ↑',26,gold,'end')
 rect(59,201,1000,988,'#112b38')
 function solids(X,Y,scale){
 for(const o of site.put){
 const a=o.yaw*Math.PI/180
 for(const [kind,x,y,z,w,h,l,qx,qy,qz,qw] of kit[o.id].solids||[]){
 if(kind||Math.abs(qx)+Math.abs(qz)>.001||Math.abs(y-1.25)>h)continue
 const u=X(o.east+x*Math.cos(a)+z*Math.sin(a)),v=Y(o.north+z*Math.cos(a)-x*Math.sin(a))
 if(u<-120||u>1250||v<0||v>1400)continue
 s+='<g transform="translate('+u+' '+v+') rotate('+(a+2*Math.atan2(qy,qw))*180/Math.PI+')"><rect x="'+(-w*scale)+'" y="'+(-l*scale)+'" width="'+(2*w*scale)+'" height="'+(2*l*scale)+'" fill="#49687b" stroke="#8da7b4" stroke-width="0.9"/></g>'
 }
 }
 }

 const wide=type==='yard',m=wide?5.75:9.6,X=x=>559+x*m,Y=z=>682-z*m,pt=([x,z])=>[X(x),Y(z)]
 s+='<defs><clipPath id="site"><rect x="60" y="202" width="998" height="986"/></clipPath></defs><g clip-path="url(#site)">'
 for(let i=-80;i<=80;i+=wide?10:5){
 line([[X(i),210],[X(i),1180]],'#213c49',1)
 line([[60,Y(i)],[1058,Y(i)]],'#213c49',1)
 }
 for(const r of site.roads)line(r.points.map(pt),'#4b6471',m*r.width)
 for(const [dest,ps] of Object.entries(layout.links)){
 const track=d.kind(dest)==='track'
 const col=dest===d.towns[0]?gold:dest===d.towns[1]?ice:grey
 line(ps.map(pt),col,track?7:4,track?'none':'8 7')
 if(wide){
 const [x,z]=ps.reduce((a,b)=>Math.hypot(...a)>Math.hypot(...b)?a:b)
 const u=X(x),v=Y(z)+(z>=0?-26:26)+(id==='C8'&&dest==='C2'?53:0)
 rect(u-71,v-19,142,38,bg,col,5);mid(u,v+7,d.node(dest).name,19,col)
 }
 }
 solids(X,Y,m)
 if(wide){
 site.nodes.forEach(({east:x,north:z},i)=>{
 const u=X(x),v=Y(z)
 rect(u-17,v-17,34,34,color,bg,17);mid(u,v+7,String.fromCharCode(65+i),20,bg)
 })
 }else{
 for(const [i,[,x,z]] of d.points.entries()){
 const u=X(x),v=Y(z)-(site.marks.some(a=>Math.hypot(a.east-x,a.north-z)<3.5)?52:0)
 if(v!==Y(z))line([[u,v],[u,Y(z)]],gold,3)
 rect(u-20,v-20,40,40,gold,bg,20);mid(u,v+7,i+1,22,bg)
 }
 for(const a of site.marks){
 const u=X(a.east),v=Y(a.north),c=a.id==='capture'?'#ffa3a0':ice
 rect(u-7,v-7,14,14,c,bg)
 }
 }
 s+='</g>'
 rect(82,1109,360,58,bg)
 txt(95,1148,'10 m',19);rect(157,1139,10*m,4,ice)
 txt(280,1148,(wide?'10':'5')+' m grid',20,grey)
 txt(1110,263,'WEST    /    '+d.node(d.towns[0]).name,26,gold)
 txt(1110,317,'EAST    /    '+d.node(d.towns[1]).name,26,ice)
 if(wide){
 site.nodes.forEach((n,i)=>{
 let y=420+i*138
 txt(1110,y,String.fromCharCode(65+i)+'    /    '+n.def.split('.').pop().toUpperCase(),27,color)
 txt(1110,y+43,'Grade '+n.grade+'     E '+n.east+'     N '+n.north+' m',23)
 })
 txt(1110,1016,'Solid lines    /    cargo tracks',23,grey)
 txt(1110,1061,'Dashed lines    /    foot trails',23,grey)
 txt(1110,1106,'Blue outlines    /    structures and terrain props',23,grey)
 }else{
 d.points.forEach(([label,x,z],i)=>{
 let y=416+171*i
 txt(1110,y,'0'+(i+1)+'    '+label,28,color)
 txt(1110,y+40,'E '+x+'     N '+z+' m',22,grey)
 txt(1110,y+81,d.actions[i],22)
 })
 site.marks.forEach((a,i)=>{
 const c=a.id==='capture'?'#ffa3a0':ice
 rect(1110,950+i*54,14,14,c)
 txt(1140,965+i*54,a.id.toUpperCase()+'    '+a.east+' , '+a.north,22)
 })
 txt(1110,1110,'Keep the two town tracks open.',24,grey)
 }
 txt(59,1240,wide?'Local metres    /    node locations from Frontier site data':'Proposed activity at existing landmarks    /    check vehicle clearance on site',22,grey)
 txt(1730,1240,'SUNWARD DIVIDE    /    FRONTIER',22,color,'end')
 await sharp(Buffer.from(s+'</svg>')).webp({quality:94}).toFile(id+'-'+type+'.webp')
}
async function run(){
 const info=[]
 for(const t of camps){
 const d=data(t)
 await plate(d,'yard');await plate(d,'load')
 info.push({...t,points:d.points,nodes:d.site.nodes,marks:d.site.marks,towns:d.towns.map(k=>({id:k,name:d.node(k).name}))})
 }
 fs.writeFileSync('locations.json',JSON.stringify(info,null,2)+'\n')
}
run().catch(e=>{console.error(e);process.exitCode=1})
