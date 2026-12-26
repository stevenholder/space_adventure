const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const base='../../../../server/data/frontier/',world=require(base+'world.json'),layouts=require(base+'layouts.json')
const fleet=require('../fleet/fleet.json'),outposts=require('./outposts.json')
const kit=Object.assign({},...['common','compact','league','assembly'].map(k=>require(base+'solids/'+k+'.json')))
const bg='#091a26',gold='#ffd17f',ice='#85e6da',paper='#faf2da',grey='#aec5cf',blue='#263f50'
function data(t){
 const {id,from,front}=t,site=require(base+'sites/'+id+'.json'),layout=layouts[id]
 const name=k=>world.nodes.find(n=>n.id===k).name
 assert.equal(name(id),t.name)
 for(const k of [from,front])assert(world.edges.some(e=>[e.a,e.b].includes(k)&&[e.a,e.b].includes(id)&&e.type==='road'))
 const points=t.stops.map(([k,label,i=0])=>{
 const o=site.put.filter(a=>a.id.endsWith('.'+k))[i]
 return [label,o.east,o.north]
 })
 const bays=site.put.flatMap(o=>(kit[o.id].points||[]).filter(q=>/^bay(\\.|$)/.test(q.name)).map(q=>{
 const [x,,z]=q.pos,r=o.yaw*Math.PI/180,c=Math.cos(r),s=Math.sin(r)
 return [o.id.split('.').pop(),+(o.east+x*c+z*s).toFixed(2),+(o.north+z*c-x*s).toFixed(2)]
 }))
 assert(bays.length&&bays.every(b=>b.slice(1).every(Number.isFinite)))
 return {...t,depot:name(from),crossing:name(front),color:fleet.find(f=>f.id===id[0]).color,points,site,layout,nameFn:name,bays}
}
async function plate(d,type){
 const {id,color,site,layout}=d
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1280">'
 function rect(x,y,w,h,c,b=c,r=0){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+b+'" stroke-width="2" rx="'+r+'"/>'}
 function txt(x,y,v,n=24,c=paper,a='start'){s+='<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+n+'" font-weight="600" fill="'+c+'" text-anchor="'+a+'">'+v+'</text>'}
 const mid=(x,y,v,n,c)=>txt(x,y,v,n,c,'middle')
 function line(ps,c,w=4,dash='none'){s+='<polyline points="'+ps.map(([x,y])=>x+','+y).join(' ')+'" stroke="'+c+'" stroke-width="'+w+'" fill="none" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>'}
 rect(0,0,1800,1280,bg);rect(58,53,12,98,color)
 txt(96,82,id+'    /    '+d.depot.toUpperCase()+'    →    '+d.name.toUpperCase()+'    →    '+d.crossing.toUpperCase(),24,color)
 txt(94,151,d.name+'    /    '+(type==='yard'?'Supply access':'Issue and vehicle bays'),53)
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
 if(type==='yard'){
 const m=890/layout.span,X=x=>559+x*m,Y=z=>694-z*m,pt=([x,z])=>[X(x),Y(z)]
 for(let h=-layout.span/2;h<=layout.span/2;h+=20){
 line([[X(h),255],[X(h),1133]],'#1c3847',1)
 line([[114,Y(h)],[1004,Y(h)]],'#1c3847',1)
 }
 for(const [,x,z,w,h] of layout.pads)rect(X(x-w/2),Y(z+h/2),w*m,h*m,blue,'#577388',3)
 for(const r of site.roads)line(r.points.map(pt),r.width<4?'#829197':'#506675',r.width*m)
 for(const [dest,ps] of Object.entries(layout.links)){
 const kind=world.edges.find(e=>[e.a,e.b].includes(id)&&[e.a,e.b].includes(dest))?.type
 const col=dest===d.from?gold:dest===d.front?ice:grey
 line(ps.map(pt),col,kind==='road'?7:4,kind==='road'?'none':'9 8')
 let [x,z]=ps.reduce((a,b)=>Math.hypot(...a)>Math.hypot(...b)?a:b)
 let x0=Math.min(970,Math.max(148,X(x))),y0=Y(z)+(z>=0?-31:31)
 rect(x0-77,y0-20,154,38,bg,col,8);mid(x0,y0+7,d.nameFn(dest),20,col)
 }
 s+='<defs><clipPath id="site"><rect x="60" y="202" width="998" height="986"/></clipPath></defs><g clip-path="url(#site)">'
 solids(X,Y,m)
 s+='</g>'
 for(const [i,[,x,z]] of d.points.entries()){
 const cx=X(x),cy=Y(z)
 rect(cx-19,cy-19,38,38,gold,bg,19);mid(cx,cy+8,i+1,23,bg)
 }
 txt(93,1154,'20 m',19);rect(153,1146,20*m,4,ice)
 txt(1024,1154,'20 m grid    /    east →',20,grey,'end')
 txt(1110,255,'DEPOT   /   '+d.depot,26,gold)
 txt(1110,310,'CROSSING   /   '+d.crossing,26,ice)
 d.points.forEach(([label,x,z],i)=>{
 let y=421+190*i
 txt(1110,y,'0'+(i+1)+'    '+label,29,color)
 txt(1110,y+41,'E '+x+'     N '+z+' m',22,grey)
 txt(1110,y+84,d.actions[i],22)
 })
 txt(1110,1010,'Dark blocks show atlas footprints.',23,grey)
 txt(1110,1052,'Wide grey lines follow local site lanes.',23,grey)
 txt(1110,1094,'See sheet 02 for counters and bays.',23,grey)
 }else{
 const marks=site.marks.filter(a=>['counter','capture'].includes(a.id))
 const pts=[...marks.map(a=>[a.id,a.east,a.north]),...d.bays]
 const xs=pts.map(p=>p[1]),zs=pts.map(p=>p[2])
 const mx=(Math.max(...xs)+Math.min(...xs))/2,mz=(Math.max(...zs)+Math.min(...zs))/2
 const scale=Math.min(25,820/(Math.max(...xs)-Math.min(...xs)+18),680/(Math.max(...zs)-Math.min(...zs)+18))
 const X=x=>559+(x-mx)*scale,Y=z=>680-(z-mz)*scale
 s+='<defs><clipPath id="frame"><rect x="60" y="205" width="997" height="980"/></clipPath></defs><g clip-path="url(#frame)">'
 for(let i=-100;i<=100;i+=5){
 line([[X(i),210],[X(i),1182]],'#203e4e',1);line([[61,Y(i)],[1056,Y(i)]],'#203e4e',1)
 }
 for(const r of site.roads)line(r.points.map(([x,z])=>[X(x),Y(z)]),'#395566',r.width*scale)
 for(const ps of Object.values(layout.links))line(ps.map(([x,z])=>[X(x),Y(z)]),grey,4,'8 7')
 solids(X,Y,scale)
 s+='</g>'
 const rows=[...marks.map(a=>[a.id==='counter'?'Q':'C',a.id==='counter'?'Supply counter':'Capture point',a.east,a.north,a.id==='counter'?ice:'#ff8892']),...d.bays.map(([n,x,z],i)=>['V'+(i+1),n,x,z,gold])]
 rows.forEach(([tag,label,x,z,c],i)=>{
 const y=303+i*111
 const px=X(x),py=Y(z)
 rect(px-21,py-21,42,42,c,bg,21);mid(px,py+7,tag,18,bg)
 txt(1110,y,tag+'    /    '+label.toUpperCase(),27,c)
 txt(1110,y+40,'E '+x+'     N '+z+' m',23,grey)
 })
 rect(82,1113,402,52,bg)
 txt(98,1148,'5 m',20);rect(161,1137,5*scale,4,ice)
 txt(313,1148,'5 m grid',20,grey)
 txt(1110,804,'TROOPS    /    '+d.kit.toUpperCase(),25,ice)
 txt(1110,850,d.actions[1],23)
 txt(1110,905,'VEHICLES    /    '+d.bays.length+' BAY'+(d.bays.length===1?'':'S'),25,gold)
 txt(1110,951,d.actions[2],23)
 txt(1110,1036,'Keep every marked bay clear of props.',22,grey)
 txt(1110,1078,'The server selects an available bay.',22,grey)
 txt(1110,1120,'Blue outlines show low walls and fixtures.',22,grey)
 }
 txt(59,1242,type==='yard'?'Site metres    /    reference objects for proposed activity':'Local plan    /    heights omitted    /    verify walkable surfaces and vehicle clearance in game',22,grey)
 txt(1730,1242,'SUNWARD DIVIDE    /    FRONTIER',22,color,'end')
 await sharp(Buffer.from(s+'</svg>')).webp({quality:94}).toFile(id+'-'+type+'.webp')
}
async function run(){
 const info=[]
 for(const t of outposts){
 const d=data(t)
 await plate(d,'yard');await plate(d,'bays')
 info.push({id:t.id,depot:d.depot,crossing:d.crossing,points:d.points,bays:d.bays,marks:d.site.marks})
 }
 fs.writeFileSync('locations.json',JSON.stringify(info,null,2)+'\n')
}
run().catch(e=>{console.error(e);process.exitCode=1})
