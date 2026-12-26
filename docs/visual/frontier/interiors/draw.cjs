const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const teams=require('./life.json'),system=require('../../../../server/data/frontier/system.json')
const lines=require('../stations/lines.json'),keys=['hangar','market','exchange','commons','home','service']
const ink='#091e2a',paper='#fff4dc',ice='#88e4e7',gold='#ffcd74',salmon='#fd9677'
const text=(x,y,v,n=23,c=paper,w=500,a='start')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+a+'" font-family="Segoe UI" font-size="'+n+'" font-weight="'+w+'" fill="'+c+'">'+v+'</text>'
function wrap(x,y,v,chars=43){
 let a=['']
 for(let w of v.split(' ')){
 if((a.at(-1)+w).length>chars)a.push('')
 a[a.length-1]+=w+' '
 }
 return a.map((v,i)=>text(x,y+i*34,v,24)).join('')
}
const box=(x,y,w,h,c,b='none',r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+b+'" stroke-width="2"/>'
const dot=(x,y,r,c,b=ink)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+b+'" stroke-width="3"/>'
const path=(ps,c,w,d='none')=>'<polyline points="'+ps.map(p=>p.join(',')).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-dasharray="'+d+'"/>'
const save=(name,s)=>sharp(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1200">'+box(0,0,1800,1200,ink)+s+'</svg>')).webp({quality:93}).toFile(name+'.webp')
const frame=(t,title,sub)=>box(40,38,14,97,t.color)+text(78,66,t.name.toUpperCase()+'    /    '+t.id,23,ice,700)+text(76,129,title,53,paper,700)+text(1750,97,sub,22,gold,700,'end')
function spaces(t){
 const m=t.side
 return [
 ['hangar',0,0,60,48],['market',20.5*m,-54.5,19,13],['exchange',0,-54.5,18,13],
 ['commons',0,-75.5,20,17],['home',-20,-75.5,20,17],['home',20,-75.5,20,17],['service',-20.5*m,-54.5,19,13]]
}
function layout(t,k){
 const C=t.id==='CS',L=t.id==='LS'
 const [_,a,b,w,h]=spaces(t).find(r=>r[0]===k)
 let fixtures=[],walk=[],posts=[],doors=[]
 const add=(label,x,z,width,depth,kind='counter')=>fixtures.push([label,x,z,width,depth,kind])
 const pair=(...args)=>{add(...args);let copy=[...args];copy[1]*=-1;add(...copy)}
 if(k==='hangar'){
 const l=lines.find(x=>x.id===t.id),hull=system.hulls[l.owner]
 assert.deepEqual(l.pads,hull.pads)
 add('Kiosk',...l.kiosk,2,.8)
 const sign=L?1:-1
 add('Tool trolley',sign*26.4,5,1.3,2.4,'store')
 add('Wall recess',sign*26.4,16,1.4,4,'store')
 posts=[['General arrival',...l.arrival],['Ramp foot',...l.overflow],['Waiting',-12,-17],['Service crew',sign*26,10]]
 walk=[[...l.arrival],[0,-12],[...l.overflow]]
 doors=[[-20,-24],[20,-24]]
 }else if(k==='market'){
 doors=[[0,-6.5]]
 pair('Wall stock',8.65,1,1.1,9,'store')
 pair('Display',4.5,-1.7,2,L?4:3)
 add('Service counter',-3,3.4,5,1.1)
 add('Fitting bench',5,3.8,3.6,1.2,'seat')
 posts=[['Clerk',-3,4.9],['Customer',-3,2.1],['Fitting',5,2.4],['Pickup',-6.7,-3.7]]
 walk=[[0,-6.5],[0,2.1],[-3,2.1]]
 }else if(k==='exchange'){
 doors=[[0,-6.5]]
 pair('Broker',5.6,1.1,1.4,7.2)
 pair('Samples',4.1,5.6,5,1,'store')
 pair('Queue rail',2.45,-2.1,.35,4.5,'rail')
 add('Status board',0,6,2,.45,'store')
 posts=[['Registrar',-7,1],['Seller',-4,1],['Buyer',4,1],['Receipt',7,1]]
 walk=[[0,-6.5],[0,1],[-4,1]]
 }else if(k==='commons'){
 doors=[[0,8.5]]
 pair('Serving',6,6,5.5,1.2)
 pair('Window seat',5,-7.4,6,1.1,'seat')
 for(let z of [1.8,-3]){
 pair(L?'Trestle':'Table',5.3,z,L?6:3.8,1.5)
 for(let dz of [-1.25,1.25])pair('Bench',5.3,z+dz,3.5,.6,'seat')
 }
 posts=[['Steward',-5.4,7.45],['Queue',-5.4,4.55],['Resident',1.4,-3],['Window',0,-6.8]]
 walk=[[0,8.5],[0,4.55],[-5.4,4.55]]
 }else if(k==='home'){
 doors=[[0,8.5]]
 for(let z of [1.8,-4.3]){
 pair('Bunk',7.75,z,3.6,2,'seat')
 pair('Desk',4.55,z-1.75,1.9,.75)
 pair('Screen',6.9,z+1.6,5.6,.2,'rail')
 }
 pair('Locker',5.5,7.45,6,1,'store')
 add(C?'Dry rack':L?'Boot rack':'Herb shelf',0,-7.5,4,1,'store')
 posts=[['Entry locker',-5,6],['Desk',4.55,.98],['Curtain',-5,-4.3],['Window',0,-6.1]]
 walk=[[0,8.5],[0,6],[-5,6]]
 }else{
 doors=[[0,-6.5]]
 pair('Rack',8.45,0,1.15,10,'store')
 pair(C?'Drying bench':L?'Repair bench':'Tray bench',4.65,1,2.2,6)
 add('Return desk',-4.6,-4.3,5,1)
 add('Pickup desk',4.6,-4.3,5,1)
 posts=[['Return',-4.6,-5.5],['Attendant',-4.6,-3.05],['Service',3,1],['Pickup',4.6,-5.5]]
 walk=[[0,-6.5],[0,-5.5],[-4.6,-5.5]]
 }
 return {id:k,centres:spaces(t).filter(r=>r[0]===k).map(r=>r.slice(1,3)),size:[w,h],doors,fixtures,walk,posts}
}
function room(t,r){
 const k=r.id,q=t.rooms[k],[w,h]=r.size
 const z0=k==='hangar',scale=Math.min(995/w,823/h),X=x=>567+x*scale,Y=z=>634-z*scale,xy=([x,z])=>[X(x),Y(z)]
 const area=(x,z,u,v,c,b='none',radius=0)=>box(X(x-u/2),Y(z+v/2),u*scale,v*scale,c,b,radius)
 let s=frame(t,q.title,z0?'EXISTING DECK    /    PROPOSED ACTIVITY':'PROPOSED ANNEX    /    '+k.toUpperCase())
 s+=box(38,162,1058,946,'#102c3a')+area(0,0,w,h,'#204351',paper)
 const grid=z0?5:1
 for(let x=0;x<w/2;x+=grid)for(let sign of [-1,1])s+=path([xy([x*sign,-h/2]),xy([x*sign,h/2])],'#365663',1)
 for(let z=0;z<h/2;z+=grid)for(let sign of [-1,1])s+=path([xy([-w/2,z*sign]),xy([w/2,z*sign])],'#365663',1)
 if(z0){
 const l=lines.find(l=>l.id===t.id)
 s+=area(0,4,8.4,20,'#786440')
 l.pads.forEach(([x,z],i)=>{
 s+=dot(X(x),Y(z),scale*4.5,'none',i===1?gold:'#88a5b3')+text(X(x),Y(z)+8,'P'+i,24,paper,700,'middle')
 })
 for(const x of [-20,20])s+=path([[x,-24],[x,-17],[0,-17]].map(xy),gold,4,'8 8')
 }
 for(const [x,z] of r.doors)s+=area(x,z,z0?4:2.4,z0?.42:.18,gold)
 for(const [name,x,z,u,v,kind] of r.fixtures){
 const c={counter:t.color,store:'#516979',rail:'#bb9160',seat:'#7dabb0'}[kind]
 const radius=t.id==='AS'?Math.min(u,v)*scale*.42:t.id==='CS'?5:0
 s+=area(x,z,u,v,c,ink,radius)
 if(u*scale>name.length*9+10&&v*scale>23)s+=text(X(x),Y(z)+6,name,17,paper,650,'middle')
 else if(v*scale>name.length*9+10&&u*scale>23)s+='<g transform="translate('+X(x)+' '+Y(z)+') rotate(-90)">'+text(0,6,name,17,paper,650,'middle')+'</g>'
 }
 s+=path(r.walk.map(xy),ice,5,'9 6')
 for(const [i,[label,x,z]] of r.posts.entries()){
 s+=dot(X(x),Y(z),18,gold)+text(X(x),Y(z)+7,i+1,20,ink,800,'middle')
 s+=text(1154,279+i*52,(i+1)+'     '+label,25,paper,600)+text(1743,279+i*52,x+' , '+z,23,gold,600,'end')
 }
 s+=text(1154,215,'ACTIVITY    /    LOCAL X , Z',22,ice,700)
 s+=text(1154,530,q.staff,34,paper,700)
 ;[['BETWEEN FLIGHTS',q.quiet],['ARRIVAL WAVE',q.busy],['NIGHT SHIFT',q.late]].forEach(([l,m],i)=>{
 s+=text(1154,590+i*173,l,20,ice,700)+wrap(1154,632+i*173,m)
 })
 s+=text(58,1159,w+' × '+h+' m    /    '+grid+' m grid    /    +Z up    /    Yellow thresholds    /    Dashed cyan visitor route',22,ice)
 s+=text(1740,1159,'Origin at room centre',22,gold,500,'end')
 return save(t.id+'-'+k,s)
}
function overview(t){
 const X=x=>470+x*8.5,Y=z=>382-z*8.5,xy=([x,z])=>[X(x),Y(z)]
 const area=(x,z,u,v,c,b=ink)=>box(X(x-u/2),Y(z+v/2),u*8.5,v*8.5,c,b)
 let s=frame(t,'Station overview','EXISTING HANGAR    +    PROPOSED ANNEX')
 s+=box(42,169,858,975,'#122d3a')+area(0,-64,60,40,'#59747e')
 for(let x of [-20,20])s+=area(x,-34,4,20,'#88663f',gold)
 for(const [k,x,z,w,h] of spaces(t)){
 s+=area(x,z,w,h,k==='hangar'?'#204756':t.color)
 if(k!=='hangar'){
 const n=keys.indexOf(k)+1
 s+=text(X(x),Y(z)-4,'0'+n,24,paper,750,'middle')+text(X(x),Y(z)+23,k.toUpperCase(),16,paper,650,'middle')
 }
 }
 const l=lines.find(l=>l.id===t.id)
 for(const [i,[x,z]] of l.pads.entries())s+=dot(X(x),Y(z),33,i===1?'#8d6939':ink)+text(X(x),Y(z)+6,'P'+i,18,paper,650,'middle')
 s+=text(470,Y(18),'01   HANGAR    /    MOUTH +Z',19,paper,650,'middle')
 s+=path([[-20,-24],[-20,-17],[20,-17],[20,-24]].map(xy),gold,4,'7 6')
 s+=text(470,Y(-35),'PROPOSED LINKS',17,gold,650,'middle')
 s+=path([[-20,-24],[-20,-46],[-10,-46],[-10,-64],[10,-64],[10,-46],[20,-46],[20,-24]].map(xy),ice,4,'7 5')
 s+=path([[-28,-64],[28,-64]].map(xy),ice,4,'7 5')
 for(let x of [-20,0,20])s+=path([[x*1.025,-61],[x,-67]].map(xy),ice,3)
 s+=text(470,1122,'10 m',19,paper,600,'middle')+box(427,1130,85,4,paper)
 s+=text(965,227,'ROOM INDEX    /    +X RIGHT',22,ice,700)
 keys.forEach((k,i)=>{
 let z=301+i*113,r=t.rooms[k]
 s+=text(966,z,'0'+(i+1),25,gold,750)+text(1030,z,r.title,32,paper,700)+text(1030,z+40,r.staff+'    /    '+r.audio,22,ice)
 })
 s+=wrap(966,1001,t.cue,60)
 s+=text(968,1134,'Both quarters use the same four-berth plan.',22,gold)
 return save(t.id+'-overview',s)
}
function freight(t){
 const side=-t.side,l=lines.find(a=>a.id===t.id)
 let s=frame(t,'Heavy freight pier','PROPOSED   /   '+l.port.toUpperCase()+'   /   +Z UP')
 const X=x=>580+side*(x-96)*5.5,Y=z=>320-z*5.5
 function bay(x,z,w,d,label,c){
  s+=box(X(x)-w*2.75,Y(z)-d*2.75,w*5.5,d*5.5,c,ice,3)
  if(label)s+=text(X(x),Y(z)+6,label,17,paper,600,'middle')
 }
 bay(0,-64,60,40,'ANNEX','#244052')
 bay(48,-64,36,6,'Crew lock','#275560')
 bay(96,-64,60,80,'','#173948')
 bay(96,-126,180,28,'HOME FREIGHTER   /   BROADSIDE CARGO DOOR','#374555')
 bay(96,-108,16,8,'Seal','#755332')
 bay(96,-90,20,28,'Receive','#325669')
 bay(96,-61,20,28,'Transfer','#325669')
 bay(96,-32,20,28,'Load','#325669')
 bay(96,4,36,44,'HEAVY FERRY','#805737')
 for(const [x,z,label] of [[76,-87,'Control'],[76,-41,'Hold'],[116,-87,'Armor'],[116,-61,'Weapons'],[116,-35,'Ammo']])bay(x,z,16,20,label,'#384951')
 s+=path([[X(96),Y(-112)],[X(96),Y(-18)]],gold,3,'6 8')
 s+=text(580,1160,'20 m',19,paper,600,'middle')+box(525,1170,110,4,paper)
 s+=text(1150,224,'HOME WORLD  →  '+l.port.toUpperCase(),26,t.color,700)
 const notes=[
 ['01   Berth', 'Match the side hatch to the collar at X '+(96*side)+', Z −112. Seal and verify the manifest.'],
 ['02   Receive', 'Keep the 16 m throat clear. Route sealed pallets into separate side stores.'],
 ['03   Stage', 'Move one vehicle cradle straight through. Hold exceptions off the transfer line.'],
 ['04   Load', 'Align the stern at Z −18. Confirm restraint and the capital freight apron reservation.'],
 ['05   Dispatch', 'Depart toward +Z on a separate axis. Release stock only after ground receipt.']]
 notes.forEach(([a,b],i)=>{s+=text(1150,315+i*172,a,27,gold,700)+wrap(1150,352+i*172,b,44)})
 return save(t.id+'-freight',s)
}
async function draw(){
 let plans={}
 for(let t of teams){
 plans[t.id]=keys.map(k=>layout(t,k))
 await overview(t)
 await freight(t)
 for(let r of plans[t.id])await room(t,r)
 }
 fs.writeFileSync('plans.json',JSON.stringify(plans,null,1)+'\n')
}
draw().catch(e=>{console.error(e);process.exitCode=1})
