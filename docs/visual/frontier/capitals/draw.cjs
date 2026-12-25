// Run from capitals/ with Sharp available on NODE_PATH.
const sharp = require('sharp')
const assert = require('node:assert/strict')
const districts = require('./districts.json')
const world = require('../world.json')
const system = require('../../../../server/data/haven/system.json')
const {min,max,round,hypot,sin,cos,PI} = Math
const ink='#0b212b', paper='#fff6df', gold='#ffce73', cyan='#81e7f4', grey='#9eb7bf'
const name=id=>world.nodes.find(n=>n.id===id).name
async function render(letter,d,mode){
 const station=mode==='deck', core=mode==='landing'
 const id=letter+(station?'S':'0'), accent=d.color
 const zone=require('../../../../server/data/conflict/zones/'+d.zone+'.json')
 const ferry=system.ferries.find(f=>f.port.zone===d.zone)
 const hull=system.hulls[d.owner], k=station?17:core?4.55:1.63
 const X=x=>630+x*k, Y=z=>685-z*k
 let svg='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1300" font-family="Segoe UI, sans-serif">'
 const rect=(x,y,w,h,c,s='none',b=1,r=0)=>svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+s+'" stroke-width="'+b+'"/>'
 const txt=(x,y,t,size=20,c=paper,a='start',bold=600)=>svg+='<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="'+bold+'" text-anchor="'+a+'" fill="'+c+'">'+t+'</text>'
 function box(x,z,w,h,c,s,b,r){rect(X(x-w/2),Y(z+h/2),w*k,h*k,c,s,b,r)}
 const dot=(x,z,r,c,s='none',b=1,dash='none')=>svg+='<circle cx="'+X(x)+'" cy="'+Y(z)+'" r="'+r+'" fill="'+c+'" stroke="'+s+'" stroke-width="'+b+'" stroke-dasharray="'+dash+'"/>'
 const line=(pts,w,c,dash='none',fill='none')=>svg+='<polyline points="'+pts.map(([x,z])=>X(x)+','+Y(z)).join(' ')+'" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-dasharray="'+dash+'" fill="'+fill+'"/>'
 function tag(x,z,t,c=paper){
  const w=22+t.length*11
  rect(X(x)-w/2,Y(z)-16,w,32,ink,c,1,6)
  txt(X(x),Y(z)+6,t,17,c,'middle')
 }
 let sidebar=''
 function row(y,t,v='',c=paper){
  const saved=svg
  svg=''
  txt(1260,y,t,21,c)
  txt(1745,y,v,19,grey,'end')
  sidebar+=svg
  svg=saved
 }
 function grid(step){
  for(let i=-10;i<=10;i++){
   const q=i*step
   line([[q,-400],[q,400]],1,'#fff6df35')
   line([[-400,q],[400,q]],1,'#fff6df35')
   if(Math.abs(k*q)<515) txt(X(q),173,q,16,paper,'middle')
   if(Math.abs(k*q)<495) txt(50,Y(q)+6,q,16,paper)
  }
 }
 rect(0,0,1800,1300,ink)
 rect(36,32,88,75,accent)
 txt(80,82,id,33,paper,'middle',800)
 txt(150,85,name(id),52)
 txt(1745,57,'SUNWARD DIVIDE     /     '+d.owner.toUpperCase()+'     •     '+d.zone.toUpperCase(),19,cyan,'end')
 txt(1745,96,station?'ORBIT    /    DECK + HULL SURVEY':core?'SURFACE    /    LANDING SURVEY':'SURFACE    /    DISTRICT PROPOSAL',24,paper,'end')
 svg+='<clipPath id="map"><rect x="36" y="140" width="1188" height="1090"/></clipPath><g clip-path="url(#map)">'
 rect(36,140,1188,1090,station?'#152f3c':d.land)
 let seed=43
 const rand=()=> (seed=seed*16807%2147483647)/2147483647
 if(!station){
  for(let i=0;i<5000;i++){
   let x=rand()*740-370,z=rand()*680-340
   if(hypot(x,z)>116)dot(x,z,2+rand()*11,i%3?'#021b2828':'#fff4bc21')
  }
  for(let r=135;r<550;r+=9){
   const pts=Array.from({length:181},(_,i)=>{
    const a=i*PI/90,rr=r+(sin(a*7+r/80)+cos(a*13))*r*.035
    return [rr*cos(a),rr*sin(a)]
   })
   line(pts,1.6,'#ffe7bd40')
  }
 }
 if(!core&&!station){
  const channel=letter==='C'?[...d.bank,[-380,-350],[390,-350],[390,71]]:d.bank
  const water=letter==='L'?'#472f30':'#13657a'
  if(letter==='C'){
   line(channel,10,'#c6b38c','none',water)
   line([[399,5],[321,-6],[316,-99],[379,-159],[399,5]],9,'#c6b38c','none',d.land)
  }else for(const [w,c] of [[126,'#c6ae83'],[111,water],[78,'#06223648'],[56,'#06223636']])line(channel,w,c)
  grid(50)
  function road(points,width){
   for(const [w,c] of [[width+3,'#26373b'],[width,'#adb1a4'],[width-2,'#485861']])line(points,k*w,c)
   line(points,2,gold,'12 12')
  }
  const [bx,bz,bw,bh]=d.spanBox
  box(bx,bz,bw,bh,accent,ink,4)
  for(let j=-4;j<=4;j++)box(bx+j*bw/10,bz,3,bh+4,paper,ink)
  road(d.road,13)
  line(d.trail,9,ink)
  line(d.trail,4,gold,'9 6')
  const ring=Array.from({length:49},(_,i)=>[131*cos(i*PI/24),131*sin(i*PI/24)])
  road(ring,8)
  const resources=zone.entities.filter(e=>e.type==='node')
  // Try adjacent exits on the loop until the footpath clears every resource.
  function access(x,z){
   for(let i=0;i<=16;i++){
    const angle=Math.atan2(z,x)+(i%2?1:-1)*Math.ceil(i/2)*PI/72
    const u=131*cos(angle),v=131*sin(angle),dx=x-u,dz=z-v
    if(resources.every(({pos:[a,,b]})=>{
     const t=min(1,max(0,((a-u)*dx+(b-v)*dz)/(dx*dx+dz*dz)))
     return hypot(a-u-dx*t,b-v-dz*t)>8
    }))return [[u,v],[x,z]]
   }
   throw Error('Blocked path to '+x+', '+z)
  }
  for(const [i,[label,x,z,w,h,n,m,type]] of d.blocks.entries()){
   const r=hypot(x,z)
   assert(r>150)
   const path=access(x,z)
   line(path,10,ink)
   line(path,6,'#ebddbd')
   box(x,z,w,h,'#29394199',ink,2,6)
   for(let a=0;a<n;a++)for(let b=0;b<m;b++){
    const u=x+w*((a+.5)/n-.5), v=z+h*((b+.5)/m-.5), dx=w/n-5,dz=h/m-5
    if(type==='tank'){
     dot(u,v,k*min(dx,dz)/2,paper,ink,3)
     dot(u,v,k*min(dx,dz)/3,grey,accent,3)
    }else{
     box(u,v,dx,dz,paper,ink,2,3)
     box(u,v,dx*.8,dz*.68,grey,accent,2)
     box(u,v,dx*.24,dz*.68,accent)
     if(type==='rail')line([[u-dx*.4,v-dz*.4],[u+dx*.4,v+dz*.4]],4,gold)
    }
   }
   tag(x,z,String(i+1),gold)
   row(246+i*53,(i+1)+'   '+label,w+' × '+h+' m')
  }
  assert.equal(resources.length,12)
  for(const {pos:[x,,z]} of resources){
   for(const [,u,v,w,h] of d.blocks)assert(hypot(max(0,Math.abs(x-u)-w/2),max(0,Math.abs(z-v)-h/2))>3)
   dot(x,z,8,gold,ink,3)
  }
  for(const e of world.edges.filter(e=>e.a===id&&e.type!=='shuttle')){
   const [u,v]={5:[-318,letter==='L'?69:24],6:[307,letter==='C'?-17:letter==='A'?43:24],7:[-54,-301],8:[70,292]}[e.b[1]]
   tag(u,v,e.b+'  '+name(e.b),gold)
  }
  tag(bx,bz-29,d.span)
  tag(letter==='C'?0:letter==='L'?280:-292,letter==='C'?-306:176,d.water,cyan)
  row(185,'01   /   DISTRICT PARCELS','W × D',gold)
  row(768,'02   /   MOVEMENT','PROPOSED',gold)
  row(821,d.span,bw+' m deck')
  row(870,'Through road','13 m')
  row(919,'Distributor loop','R 131 m')
  row(968,'Dashed trail','on foot')
  row(1040,'03   /   EXISTING','LIVE ZONE',cyan)
  row(1093,'Gold points','12 resources')
  row(1142,'Cyan boundary','safe 110 m')
  row(1191,'Central compound','see landing')
 }
 if(!station){
  assert.equal(zone.safe_radius,110)
  dot(0,0,110*k,'#30454c',cyan,4,'13 6')
  dot(0,0,98*k,'#576663')
  if(core)grid(20)
  for(const {asset,pos:[x,,z]} of zone.props){
   const t=asset.split('.').pop()
   if(['street','paving'].includes(t))box(x,z,12,12,grey,ink,.6)
   if(t==='pad'){
    dot(x,z,12*k,ink,x===0?paper:gold,2)
    dot(x,z,10*k,accent,grey,1,'6 4')
    if(core)tag(x,z,x===0?'SHIP':'FERRY',x===0?paper:gold)
   }
   if(t==='lamp')dot(x,z,k,gold)
  }
  for(const {pos:[x,,z],half:[a,,b],yaw} of zone.colliders){
   svg+='<g transform="rotate('+yaw+' '+X(x)+' '+Y(z)+')">'
   box(x,z,2*a,2*b,paper,ink,1.2)
   box(x,z,a*1.6,b*1.55,accent)
   svg+='</g>'
  }
  if(core){
   row(186,'01   /   LANDMARKS','X, Z  •  m',gold)
   zone.props.slice(20,28).forEach(({asset,pos:[x,,z]},i)=>{
    tag(x,z,String(i+1))
    row(235+i*46,(i+1)+'   '+asset.split('.').pop().toUpperCase(),x+', '+z)
   })
   row(642,'02   /   SERVICE ROW','Z −12.5 m',cyan)
   zone.entities.slice(0,5).forEach(({def,pos:[x,,z]},i)=>{
    dot(x,z,12,ink,cyan,2)
    txt(X(x),Y(z)+5,'ABCDE'[i],14,cyan,'middle')
    row(692+i*44,'ABCDE'[i]+'   '+def.split('.').pop(),'X '+x)
   })
   row(937,'03   /   TRANSFER',letter+'S',gold)
   row(990,'Shuttle centre',ferry.port.at.join(', '))
   row(1038,'Suggested queue','−34, 44.5')
   row(1086,'Ship pads','X 0 • Z 31 / 61 / 91')
   row(1134,'Safe radius','110 m')
   row(1182,'Grid interval','20 m')
   line([[0,0],[-24,10],[-34,44.5]],4,gold,'7 5')
   dot(-34,44.5,6,gold,ink,2)
   tag(-57,60,'Shelter')
   tag(0,-86,'South gate')
  }else tag(0,3,d.zone.toUpperCase(),cyan)
 }else{
  assert.deepEqual(hull.half,[30,24])
  assert.deepEqual(hull.pads[ferry.far.pad],[0,6])
  box(0,0,60,48,'#40545d',paper,3)
  for(let x of [-31,31])box(x,0,2,48,accent,paper,2)
  box(0,-25,64,2,accent,paper,2)
  grid(5)
  line([[-30,24],[30,24]],6,cyan,'18 9')
  tag(0,26,'OPEN MOUTH   /   +Z',cyan)
  for(const x of [-20,0,20]){
   line([[x,23],[x,12]],3,gold,'10 6')
   line([[x-1,14],[x,12],[x+1,14]],3,gold)
  }
  hull.pads.forEach(([x,z],i)=>{
   const c=i===ferry.far.pad?gold:paper
   dot(x,z,5*k,ink,c,3)
   dot(x,z,4.5*k,accent,c,1,'10 6')
   txt(X(x),Y(z)-8,i===1?'P1  FERRY':'P'+i,21,c,'middle')
   txt(X(x),Y(z)+24,x+' , '+z,17,paper,'middle')
  })
  line([hull.arrive,[0,1]],4,gold,'7 6')
  dot(...hull.arrive,9,gold)
  tag(0,-19.5,'ARRIVAL   '+hull.arrive.join(' , '),gold)
  tag(0,-27.6,'AFT BULKHEAD')
  svg+='</g><g>'
  for(const [axis,cy] of [[2,340],[1,710]]){
   const S=hull.solids.slice().sort((a,b)=>a[3-axis]-b[3-axis])
   const lo=i=>min(...S.map(p=>p[i]-p[i+3])), hi=i=>max(...S.map(p=>p[i]+p[i+3]))
   const w=hi(0)-lo(0),h=hi(axis)-lo(axis),scale=min(471/w,250/h)
   row(cy-152,axis===2?'HULL   /   TOP':'HULL   /   FRONT',round(w)+' × '+round(h)+' m',gold)
   for(const p of S){
    rect(1500+(p[0]-p[3]-(hi(0)+lo(0))/2)*scale,cy+((hi(axis)+lo(axis))/2-p[axis]-p[axis+3])*scale,
     2*p[3]*scale,2*p[axis+3]*scale,p[3-axis]>0?accent:grey,paper,1)
   }
  }
  row(897,'Collision boxes',String(hull.solids.length))
  row(946,'Deck footprint','60 × 48 m')
  row(995,'Clear height',hull.height+' m')
  row(1044,'Grid interval','5 m')
  row(1093,'Shuttle phase',ferry.offset+' s')
  row(1142,'Flight / stop','60 s / 60 s')
  row(1191,'Surface',name(letter+'0'),cyan)
 }
 svg+='</g>'+sidebar
 const scale=station?10:core?40:100
 rect(36,1258,scale*k,7,paper)
 txt(54+scale*k,1271,scale+' m',18)
 txt(630,1271,station?'PAD CENTRES    /    DECK METRES':'NORTH  ↑     /     EAST  →     /     LOCAL METRES',18,grey,'middle')
 txt(1745,1271,station?'HULL INSETS   /   INDEPENDENT SCALES':'LAT  0°     /     LON  '+world.nodes.find(n=>n.id===id).lon+'°',18,grey,'end')
 await sharp(Buffer.from(svg+'</svg>')).webp({lossless:true}).toFile(id+'-'+mode+'.webp')
}
async function main(){
 for(const [letter,d] of Object.entries(districts))
  for(const mode of ['plan','landing','deck'])await render(letter,d,mode)
}
main().catch(e=>{console.error(e);process.exitCode=1})
