const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const base='../../../../server/data/frontier/',world=require(base+'world.json'),layouts=require(base+'layouts.json')
const fleet=require('../fleet/fleet.json'),facilities=require('./facilities.json')
const kit=Object.assign({},...['common','compact','league','assembly'].map(k=>require(base+'solids/'+k+'.json')))
const bg='#091a26',gold='#ffd17f',ice='#85e6da',paper='#faf2da',grey='#aec5cf',blue='#263f50'
function data(t){
 const id=t.id,site=require(base+'sites/'+id+'.json'),layout=layouts[id]
 const node=k=>world.nodes.find(n=>n.id===k)
 assert.equal(node(id).name,t.name)
 const links=Object.keys(layout.links)
 const camp=links.find(k=>node(k).type==='camp'),depot=links.find(k=>node(k).type==='depot')
 const kind=k=>world.edges.find(e=>[e.a,e.b].includes(id)&&[e.a,e.b].includes(k))?.type
 assert.equal(kind(camp),'track');assert.equal(kind(depot),'road')
 const points=t.stops.map(([k,label])=>{
 const o=site.put.find(a=>a.id.endsWith('.'+k))
 return [label,o.east,o.north]
 })
 return {...t,points,site,layout,camp:node(camp),depot:node(depot),kind,node,color:fleet.find(f=>f.id===id[0]).color}
}
function survey(d){
 const [key]=d.stops[1],o=d.site.put.find(p=>p.id.endsWith('.'+key)),part=kit[o.id]
 const a=o.yaw*Math.PI/180,c=Math.cos(a),s=Math.sin(a)
 const turn=(x,z)=>[+(x*c+z*s).toFixed(3),+(z*c-x*s).toFixed(3)]
 const markers=part.points.filter(p=>/^(work|stock|door|bay)([.]|$)/.test(p.name)&&p.pos[1]<1.5).map(p=>{
 const [x,z]=turn(p.pos[0],p.pos[2])
 return {key:p.name,x,z,east:+(o.east+x).toFixed(3),north:+(o.north+z).toFixed(3),localHeight:p.pos[1]}
 })
 const shapes=[]
 for(const [kind,x,y,z,w,h,l,qx,qy,qz,qw] of part.solids){
 if(kind||Math.abs(qx)+Math.abs(qz)>.001)continue
 const wall=Math.abs(y-1.25)<=h,base=y+h>=-.4&&y+h<.5&&w*l>1
 if(!wall&&!base)continue
 const b=2*Math.atan2(qy,qw)
 const corners=[[-w,-l],[w,-l],[w,l],[-w,l]].map(([u,v])=>turn(x+u*Math.cos(b)+v*Math.sin(b),z+v*Math.cos(b)-u*Math.sin(b)))
 shapes.push({wall,corners})
 }
 return {asset:o.id,east:o.east,north:o.north,yaw:o.yaw,markers,shapes}
}
async function plate(d,type){
 const {id,color,site,layout}=d
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1280">'
 function rect(x,y,w,h,c,b=c,r=0){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+b+'" stroke-width="2" rx="'+r+'"/>'}
 function txt(x,y,v,n=24,c=paper,a='start'){s+='<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+n+'" font-weight="600" fill="'+c+'" text-anchor="'+a+'">'+v+'</text>'}
 const mid=(x,y,v,n,c)=>txt(x,y,v,n,c,'middle')
 function line(ps,c,w=4,dash='none'){s+='<polyline points="'+ps.map(([x,y])=>x+','+y).join(' ')+'" stroke="'+c+'" stroke-width="'+w+'" fill="none" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>'}
 rect(0,0,1800,1280,bg);rect(58,53,12,98,color)
 txt(96,82,id+'    /    '+d.camp.name.toUpperCase()+'    →    '+d.name.toUpperCase()+'    →    '+d.depot.name.toUpperCase(),24,color)
 txt(94,151,d.name+'    /    '+(type==='yard'?'Freight access':type==='hall'?'Building survey':'Production flow'),53)
 txt(1730,132,type==='yard'?'01    /    NORTH ↑':type==='hall'?'02    /    MEASURED PLAN':'03    /    PROPOSED LAYOUT',26,gold,'end')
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


 if(type==='yard'){
 const m=2.62,X=x=>559+x*m,Y=z=>682-z*m,pt=([x,z])=>[X(x),Y(z)]
 s+='<defs><clipPath id="site"><rect x="60" y="202" width="998" height="986"/></clipPath></defs><g clip-path="url(#site)">'
 for(let i=-180;i<=180;i+=20){
 line([[X(i),210],[X(i),1180]],'#213c49',1)
 line([[60,Y(i)],[1058,Y(i)]],'#213c49',1)
 }
 for(const r of site.roads)line(r.points.map(pt),'#4b6471',m*r.width)
 solids(X,Y,m)
 for(const [dest,ps] of Object.entries(layout.links)){
 const col=dest===d.camp.id?gold:dest===d.depot.id?ice:grey
 line(ps.map(pt),col,d.kind(dest)==='road'?8:5,d.kind(dest)==='track'?'10 6':'none')
 const [x,z]=ps.reduce((a,b)=>Math.hypot(...a)>Math.hypot(...b)?a:b)
 const u=Math.min(959,Math.max(150,X(x))),v=Y(z)+(z>=0?-28:28)
 rect(u-82,v-19,164,38,bg,col,5);mid(u,v+7,d.node(dest).name,19,col)
 }
 for(const [i,[,x,z]] of d.points.entries()){
 const u=X(x),v=Y(z)
 const off=site.marks.some(a=>Math.hypot(a.east-x,a.north-z)<13)?(z>0?-50:50):0
 if(off)line([[u,v],[u,v+off]],gold,3)
 rect(u-20,v+off-20,40,40,gold,bg,20);mid(u,v+off+7,i+1,22,bg)
 }
 for(const a of site.marks){
 const u=X(a.east),v=Y(a.north),c=a.id==='capture'?'#ffa3a0':ice
 rect(u-7,v-7,14,14,c,bg)
 }
 s+='</g>'
 txt(95,1148,'20 m',19);rect(162,1139,20*m,4,ice)
 txt(245,1148,'20 m grid    /    east →',20,grey)
 txt(1110,263,'RAW TRACK    /    '+d.camp.name,26,gold)
 txt(1110,317,'DEPOT ROAD    /    '+d.depot.name,26,ice)
 d.points.forEach(([label,x,z],i)=>{
 let y=416+171*i
 txt(1110,y,'0'+(i+1)+'    '+label,28,color)
 txt(1110,y+40,'E '+x+'     N '+z+' m',22,grey)
 txt(1110,y+81,d.notes[i],22)
 })
 site.marks.forEach((a,i)=>{
 const c=a.id==='capture'?'#ffa3a0':ice
 rect(1110,950+i*54,14,14,c)
 txt(1140,965+i*54,a.id.toUpperCase()+'    '+a.east+' , '+a.north,22)
 })
 txt(1110,1110,'Dashed tracks    /    solid depot road',23,grey)
 }else if(type==='hall'){
 const {shapes,markers,east,north,yaw,asset}=d.hall
 const coords=shapes.flatMap(b=>b.corners).concat(markers.map(p=>[p.x,p.z]))
 const xs=coords.map(p=>p[0]),zs=coords.map(p=>p[1])
 const lo=Math.min(...xs),hi=Math.max(...xs),bot=Math.min(...zs),top=Math.max(...zs)
 const scale=Math.min(880/(hi-lo+2),774/(top-bot+2))
 const X=x=>559+(x-(hi+lo)/2)*scale,Y=z=>680-(z-(top+bot)/2)*scale
 for(let i=Math.floor(lo);i<=hi;i++)line([[X(i),278],[X(i),1082]],'#1e3947',1)
 for(let i=Math.floor(bot);i<=top;i++)line([[95,Y(i)],[1021,Y(i)]],'#1e3947',1)
 for(const b of shapes.sort((a,b)=>a.wall-b.wall)){
 s+='<polygon points="'+b.corners.map(([x,z])=>X(x)+','+Y(z)).join(' ')+'" fill="'+(b.wall?'#52768b':'#183545')+'" stroke="'+(b.wall?'#a1bfcc':'#325469')+'" stroke-width="1.5"/>'
 }
 const legend=[['door','Doors',ice,'D'],['work','Work points',gold,'W'],['stock','Stock points','#c5b1ff','S'],['bay','Vehicle bays','#ff9a86','V']]
 for(const [i,[key,title,col,letter]] of legend.entries()){
 const list=markers.filter(m=>m.key.split('.')[0]===key)
 const row=440+80*i
 rect(1110,row-26,37,37,col,bg,6);mid(1128,row,letter,20,bg)
 txt(1170,row,title,25)
 txt(1700,row,list.length,26,col,'end')
 for(const {x,z,key:ref} of list){
 const u=X(x),v=Y(z)
 rect(u-12,v-12,24,24,col,bg,5);mid(u,v+5,letter+(ref.split('.')[1]||''),14,bg)
 }
 }
 mid(559,254,asset,22,grey)
 const bar=scale>55?2:5
 txt(96,1150,bar+' m',22,grey);rect(156,1140,scale*bar,4,ice)
 txt(1015,1150,'Local ground floor    /    north ↑',22,grey,'end')
 txt(1110,264,d.points[1][0].toUpperCase(),32,color)
 txt(1110,322,'Origin    E '+east+'    N '+north+' m    /    yaw '+yaw+'°',23)
 txt(1110,789,'PROPOSED WORK',24,color)
 txt(1110,842,d.notes[1],23)
 txt(1110,889,d.product,24,gold)
 txt(1110,975,'Keep doors and vehicle bays clear.',22)
 const off=!markers.some(p=>p.key.startsWith('stock'))
 txt(1110,1023,off?(id==='A1'?'Use the east shed for bulk storage.':'Stage bulk stock at the freight yard.'):'Check cart access before placing props.',22)
 txt(1110,1108,'Building markers only    /    see site for counter',21,grey)
 }else{
 const t=d.stations
 const box=(x,y,w,h,label,c=blue,b=color)=>{rect(x,y,w,h,c,b,6);mid(x+w/2,y+h/2+7,label,22)}
 const shelf=(x,y,w,h,label,c)=>{
 box(x,y,w,h,'',blue,c)
 mid(x+w/2,y+42,label,21,c)
 for(let j=0;j<3;j++)for(let i=0;i<4;i++)rect(x+17+i*(w-24)/4,y+62+j*37,(w-24)/4-9,28,c,bg,3)
 }
 mid(554,261,'RAW RECEIPT    /    '+d.points[0][0].toUpperCase(),22,gold)
 shelf(106,300,252,194,t[0],gold)
 box(428,300,260,194,'Lot check')
 box(762,300,248,194,'Review hold','#533b35','#f59d79')
 line([[358,396],[428,396]],gold,6)
 line([[688,396],[762,396]],grey,4,'7 7')
 line([[558,494],[558,548],[232,548],[232,593]],gold,6)
 const fill={C:'#204357',L:'#553e37',A:'#214b44'}[id[0]]
 for(let i=0;i<3;i++){
 let x=106+i*326
 box(x,592,252,178,'',fill)
 mid(x+126,640,t[i+1],24)
 if(i===1){
 for(let j=0;j<6;j++)rect(x+29+j*34,672,24,60,color,bg,5)
 }else{
 rect(x+32,674,188,54,bg,color,4)
 for(let j=0;j<4;j++)rect(x+43+j*43,685,32,32,color,bg,4)
 }
 if(i<2)mid(x+290,693,'→',39,gold)
 }
 line([[884,770],[884,884]],ice,6)
 line([[110,830],[800,830]],grey,4,'8 7')
 mid(444,812,'CREW AISLE',19,grey)
 shelf(758,883,252,194,t[4],ice)
 box(432,883,252,194,'Pack and seal')
 box(106,883,252,194,'Truck check','#214b44',ice)
 mid(721,992,'←',39,ice);mid(395,992,'←',39,ice)
 mid(557,1141,'OUTBOUND    /    '+d.points[2][0].toUpperCase()+'    →    '+d.depot.name.toUpperCase(),22,ice)
 txt(1110,270,'01    RECEIVE',28,gold)
 txt(1110,321,d.notes[0],23)
 txt(1110,366,'Hold disputed loads off the working line.',22,grey)
 txt(1110,469,'02    '+d.points[1][0].toUpperCase(),28,color)
 txt(1110,519,d.notes[1],23)
 txt(1110,564,'Move accepted batches to the supply side.',22,grey)
 txt(1110,666,'03    DISPATCH',28,ice)
 txt(1110,718,d.notes[2],23)
 txt(1110,763,'Confirm the destination before loading.',22,grey)
 txt(1110,872,'FINISHED LOAD',24,color)
 txt(1110,924,d.product,27)
 txt(1110,1036,'Each batch uses the shared supply inventory.',22,grey)
 txt(1110,1080,'The rack symbols do not set capacity.',22,grey)
 }
 txt(59,1240,type==='yard'?'Reference structures    /    local metres    /    check vehicle clearance on site':type==='hall'?'Plan projection of upright colliders    /    raised decks and slopes omitted':'Functional arrangement    /    fit to surveyed rooms    /    no fixed scale',22,grey)
 txt(1730,1240,'SUNWARD DIVIDE    /    FRONTIER',22,color,'end')
 await sharp(Buffer.from(s+'</svg>')).webp({quality:94}).toFile(id+'-'+type+'.webp')
}
async function run(){
 const info=[]
 for(const t of facilities){
 const d=data(t)
 d.hall=survey(d);await plate(d,'yard');await plate(d,'hall');await plate(d,'floor')
 delete d.hall.shapes
 info.push({...t,hall:d.hall,points:d.points,marks:d.site.marks,camp:d.camp.name,depot:d.depot.name,campId:d.camp.id,depotId:d.depot.id})
 }
 fs.writeFileSync('locations.json',JSON.stringify(info,null,2)+'\n')
}
run().catch(e=>{console.error(e);process.exitCode=1})
