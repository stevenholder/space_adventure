// Design diagrams. Draw local pads and lanes in the generator's layout frame.
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const {nodes,edges}=require('../world.json'),layout=require('../../../../server/data/frontier/layouts.json')
const {factions,activity}=require('./routines.json')
const node=id=>nodes.find(n=>n.id===id),ink='#081d2a',panel='#143641',white='#fff3d9',cyan='#87e5e7',gold='#ffce72',red='#ff907d'
const palette=[cyan,gold,red],{max,min,round,hypot}=Math
const box=(x,y,w,h,c,stroke='none')=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+stroke+'" stroke-width="2"/>'
const circle=(x,y,r,c,b=ink)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" stroke="'+b+'" stroke-width="4" fill="'+c+'"/>'
const txt=(x,y,v,size=24,c=white,b=500,anchor='start')=>'<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+size+'" fill="'+c+'" font-weight="'+b+'" text-anchor="'+anchor+'">'+v+'</text>'
const line=(p,c,w,d='none')=>'<polyline points="'+p.map(z=>z.join(',')).join(' ')+'" stroke="'+c+'" stroke-width="'+w+'" fill="none" stroke-linejoin="round" stroke-dasharray="'+d+'"/>'
const save=(id,s)=>sharp(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1200">'+box(0,0,1800,1200,ink)+s+'</svg>')).webp({quality:93}).toFile(id+'.webp')
function lines(x,y,v,len,size=24){
 let a=['']
 for(let word of v.split(' ')){
 if((a.at(-1)+word).length>len)a.push('')
 a[a.length-1]+=word+' '
 }
 return a.map((w,i)=>txt(x,y+i*(size+8),w,size)).join('')
}
function local(id){
 const o=node(id),a=layout[id],jobs=activity[id],links=Object.entries(a.links||{}),f=factions.find(f=>f.id===id[0])
 const pts=[...links.flatMap(([,p])=>p),...a.lanes.flatMap(p=>p.slice(1))]
 const bounds=max(a.span/2,...pts.flatMap(([x,y])=>[Math.abs(x),Math.abs(y)]),...a.pads.flatMap(([,x,y,w,h])=>[Math.abs(x)+w/2,Math.abs(y)+h/2]))
 const scale=445/bounds,xy=([x,y])=>[540+x*scale,640-y*scale]
 let s=txt(45,55,'SUNWARD DIVIDE    /    '+id+'    /    '+o.type.toUpperCase(),23,cyan,700)+txt(42,125,o.name,57,white,700)
 s+=txt(1750,86,(f?.name||'Shared crossing').toUpperCase(),25,f?.color||gold,700,'end')
 s+=box(40,148,1000,982,panel)
 for(let i=-4;i<=4;i++)s+=box(540+i*100,148,1,982,'#26505a')+box(40,640+i*100,1000,1,'#26505a')
 for(let [w,...p] of a.lanes)s+=line(p.map(xy),'#74949b',max(3,w*scale))
 for(let [k,p] of links){
 const e=edges.find(q=>[q.a,q.b].includes(id)&&[q.a,q.b].includes(k))
 s+=line(p.map(xy),'#b5c6bd',max(4,scale*({road:12,track:7,trail:2.5}[e?.type]||4)),e?.type==='trail'?'10 8':'none')
 }
 a.pads.forEach(([name,e,n,w,h],i)=>{
 const [x,y]=xy([e,n]),j=jobs.findIndex(a=>a.padIndex===i)
 s+=box(x-w*scale/2,y-h*scale/2,w*scale,h*scale,'#35586a',j<0?'#93b3b5':palette[j])
 })
 for(const [k,p] of links){
 const [x,y]=xy(p[0])
 s+=box(x-29,y-18,58,36,ink)+txt(x,y+8,k,21,white,700,'middle')
 }
 jobs.forEach(({padIndex:i,action,role},j)=>{
 const [name,e,n]=a.pads[i],[x,y]=xy([e,n]),v=250+j*219
 const offset=id==='X1'?[44,-38,0][j]:0
 if(offset)s+=line([[x,y],[x+offset,y]],palette[j],4)
 s+=circle(x+offset,y,23,palette[j])+txt(x+offset,y+9,j+1,26,ink,800,'middle')
 s+=txt(1100,v,(j+1)+'    /    '+role.toUpperCase(),22,palette[j],700)+txt(1100,v+48,name,36,white,650)
 s+=lines(1100,v+96,action+'.',45,25)
 })
 const bar=[100,50,25,10].find(m=>m*scale<=185)||10
 s+=box(55,1038,223,75,ink)+txt(72,1072,bar+' m',22)+box(72,1088,bar*scale,6,white)
 s+=txt(992,195,'N ↑',22,white,700,'middle')+txt(1100,958,'WHEN THE APPROACH CLOSES',21,gold,700)
 s+=lines(1100,1005,o.type==='front'?'Recall workers behind the last safe approach. Hold freight until the receiving side confirms access.':({town:'Finish the current batch. Close the outbound queue and post a delayed pickup at dispatch.',camp:'Report the last clear junction. Keep the relief team at camp until the return route is confirmed.',outpost:'Warn arriving drivers and hold them at the previous safe bay. Keep an evacuation lane clear.',capital:'Update arrival boards. Keep local services open and separate the shuttle queue from delayed freight.'}[o.type]||f.shortage),47,24)
 s+=txt(42,1174,'North up    /    Layout footprints and lanes    •    Numbers identify work areas    •    Doors, vertical access and actor positions require a walk test.',22,cyan)
 return save('maps/'+id,s)
}
function regional(f){
 const u=f.id,west={C:'Z',L:'X',A:'Y'}[u],east={C:'X',L:'Y',A:'Z'}[u]
 const pos={}
 ;[[570,631],[340,348],[800,348],[800,903],[340,903],[340,631],[800,631],[570,934],[570,318],[190,631],[950,631]].forEach((p,i)=>pos[u+i]=p)
 for(let [k,x] of [[west,90],[east,1050]])[240,631,1030].forEach((y,i)=>pos[k+i]=[x,y])
 let s=txt(42,58,'SUNWARD DIVIDE    /    LOGISTICS',22,cyan,700)+txt(40,125,f.name,54,f.color,700)
 s+=box(35,165,1070,950,panel)+txt(1750,86,'SERVICE GRAPH    /    BOTH BORDERS',23,white,650,'end')
 const routes=[f.main,f.alternate,f.secondary,f.local,f.foot],colors=[gold,cyan,'#aab8ff','#8dd69e',red]
 const pts=(a,b)=>{
 let path=[pos[a],pos[b]]
 if(a[0]!==u&&b[0]!==u)path.splice(1,0,[a[0]===west?50:1090,(pos[a][1]+pos[b][1])/2])
 return path
 }
 for(let e of edges.filter(e=>pos[e.a]&&pos[e.b])){
 s+=line(pts(e.a,e.b),'#688995',e.type==='road'?8:4,e.type==='trail'?'9 9':'none')
 }
 for(let [j,r] of routes.entries()){
 r.slice(1).forEach((b,i)=>{
 const a=r[i],p=pts(a,b)
 s+=line(p,colors[j],j===0?12:7,j===1||j===4?'14 9':'none')
 })
 }
 for(let [id,[x,y]] of Object.entries(pos)){
 const p=node(id),c=p.type==='front'?white:f.color
 s+=circle(x,y,28,c)+txt(x,y+8,id,21,ink,700,'middle')
 const tw=p.name.length*11+18
 s+=box(x-tw/2,y+33,tw,30,ink)+txt(x,y+55,p.name,18,white,600,'middle')
 }
 const titles=['PRODUCTION AND DISPATCH','IF THE OUTPOST CLOSES','OTHER BORDER','LOCAL RELIEF','FOOT PATROL']
 const hints=[f.input+' to the depot. Release '+f.cargo.toLowerCase()+' from existing stock.', 'Stage at the northern crossing. No automatic credit at the original destination.','Backhaul empties to the capital. Recheck the last gate before departure.','Carry maintenance supplies by track only when the front can receive them.','Walk the trail and return with a status report. Keep vehicles on truck links.']
 routes.forEach((r,i)=>{
 let y=213+i*185
 s+=txt(1150,y,titles[i],21,colors[i],700)+txt(1150,y+43,r.join('  →  '),30,white,700)
 s+=lines(1150,y+85,hints[i],48,22)
 })
 s+=txt(40,1164,'Schematic    /    Grey lines show other links    •    Dotted red is foot only    •    Cyan marks a diversion    •    Crossings require current access.',22,cyan)
 return save('network-'+u,s)
}
async function draw(){
 fs.mkdirSync('maps',{recursive:true})
 for(const id of Object.keys(activity))await local(id)
 for(const f of factions)await regional(f)
}
draw().catch(e=>{console.error(e);process.exitCode=1})
