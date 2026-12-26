const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const yards=require('./yards.json'),fleet=require('../fleet/fleet.json'),districts=require('../capitals/districts.json')
const world=require('../../../../server/data/frontier/world.json')
const ink='#091923',p='#f5f0db',gold='#ffcb6b',aqua='#7adfd7',blue='#234055',gray='#a8c0cf'
const node=id=>world.nodes.find(n=>n.id===id)
function route(id,n){
 const ids=[id+'0',id+n,id+(n+4)]
 for(let i=1;i<3;i++)assert(world.edges.some(e=>e.type==='road'&&e.a===ids[i-1]&&e.b===ids[i]))
 return ids.map(x=>node(x).name).join('  →  ')
}
async function draw(t,k){
 const {id,origin:[ox,oz],sign}=t,f=fleet.find(x=>x.id===id),d=districts[id],tone=f.color
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1280">'
 function box(x,y,w,h,c,b=c){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+b+'" stroke-width="2"/>'}
 function txt(x,y,v,n=24,c=p,a='start'){s+='<text font-family="Segoe UI" font-size="'+n+'" font-weight="600" fill="'+c+'" text-anchor="'+a+'" x="'+x+'" y="'+y+'">'+v+'</text>'}
 const mid=(x,y,v,n,c)=>txt(x,y,v,n,c,'middle')
 const info=(i,title,a,b)=>{let y=267+i*178;txt(1040,y,title,29,gold);txt(1040,y+46,a);txt(1040,y+83,b)}
 box(0,0,1800,1280,ink)
 box(55,52,12,98,tone)
 txt(95,80,f.capital.toUpperCase()+'    /    '+f.faction.toUpperCase()+'    /    '+id+'0',24,tone)
 txt(92,148,t.name,55)
 txt(1740,130,{plan:'01    /    HEAVY APRON',district:'02    /    ROAD ACCESS',store:'03    /    STORE AND DISPATCH'}[k],27,gold,'end')
 box(55,196,935,993,'#102633')
 let scale=4,cx=522,cy=690
 const X=x=>cx+x*scale,Y=z=>cy-z*scale
 function area(x,z,w,h,name,c,b=tone,n=19){
 box(X(x-w/2),Y(z+h/2),w*scale,h*scale,c,b)
 if(name)mid(X(x),Y(z)+7,name,n)
 }
 function path(points,c,w=4,dash='none'){
 s+='<polyline points="'+points.map(([x,z])=>X(x)+','+Y(z)).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>'
 }
 if(k==='plan'){
 area(0,0,168,240,'','#162f40',gray)
 area(0,82,80,72,'','#203d50',gray)
 area(0,82,36,44,f.ferry,'#375367',tone)
 area(0,48,16,24,'','#75552d',gold)
 area(0,18,26,36,'','#504332',gold)
 mid(X(0),Y(8),'01',18,gold)
 area(-46,10,52,44,'',blue)
 mid(X(-59),Y(5),'02',20)
 area(46,10,52,44,'03   '+t.store,blue,tone,18)
 area(15,-26,78,20,'04   Covered dispatch',blue)
 path([[0,58],[0,16],[-46,16],[-46,-40]],gold,5,'9 6')
 path([[0,20],[20,20]],gold,5,'9 6')
 path([[52,-12],[52,-18],[35,-18]],gold,5)
 path([[-70,-120],[-70,-68],[-64,-54],[-50,-48],[50,-48],[64,-54],[70,-68],[70,-120]],'#405361',44)
 path([[-70,-120],[-70,-68],[-64,-54],[-50,-48],[50,-48],[64,-54],[70,-68],[70,-120]],aqua,4,'9 6')
 for(let x of [-34,0,34])area(x,-48,18,6,'','#26645f',aqua)
 for(let z of [-74,-91,-108])area(70,z,5,13,'','#26645f',aqua)
 mid(X(0),Y(-73),'05    CONVOY   →',23,aqua)
 mid(X(-70),Y(-91),'↑',32,aqua)
 mid(X(0),Y(-102),'IN                            OUT',20,gray)
 mid(X(0),Y(110),'NOSE   /   +V',19)
 info(0,'01    Stern to receiving','36 × 44 m ferry. Stern at V +60.','16 × 24 m lift, then 36 m of clear floor.')
 info(1,'02    Heavy loads','Transfer sideways on the level bed.','Separate vehicle issue from ship inspection.')
 info(2,'03    '+t.store,t.cue,'Keep disputed loads behind the receipt desk.')
 info(3,'04    Covered dispatch','Pick sealed batches by destination.','Stop trucks before moving a load across.')
 info(4,'05    One-way truck loop','Enter left, load across, queue at right.','Release onto the '+t.gate+'.')
 }else if(k==='district'){
 scale=.97
 area(0,0,920,750,'','#193640',blue)
 for(const [name,x,z,w,h] of d.blocks){
 assert(Math.abs(ox-x)>84+w/2||Math.abs(oz-z)>120+h/2,name)
 area(x,z,w,h,'','#38505b',gray)
 }
 path(d.trail,gray,4,'6 7')
 path(d.road,gold,13)
 const [bx,bz,bw,bh]=d.spanBox
 area(bx,bz,bw,bh,'','#74592e',gold)
 area(ox,oz,168,240,'YARD',blue,tone,23)
 const [rx,rz]=d.road[sign===1?0:d.road.length-1]
 const q=oz-sign*120
 for(const x of [-70,70])path([[ox+sign*x,q],[ox+sign*x,q-sign*14],[rx,(q+rz)/2],[rx,rz]],aqua,6)
 area(-34,60,22,22,'',gold)
 mid(X(0),Y(96),'Passenger',18,gold)
 mid(X(0),Y(415),'NORTH  ↑     /     EAST  →',23,tone)
 mid(X(0),Y(-432),'Proposed district blocks    •    roads in gold',20,gray)
 info(0,'01    Yard centre','East '+ox+' m, north '+oz+' m from district zero.','Top of apron plan faces '+(sign===1?'north.':'south.'))
 info(1,'02    '+t.gate,'Join near ('+rx+', '+rz+') via a controlled spur.','Cyan lines show gate connections only.')
 info(2,'03    West dispatch',route(id,5),'Check ownership and capacity before release.')
 info(3,'04    East dispatch',route(id,6),'Hold at the yard if the route is cut.')
 info(4,'05    Survey before construction','Avoid passenger access and dashed trails.','Measure terrain, turns and bridge clearances.')
 }else{
 scale=15;cy=650
 area(0,0,52,44,'',blue)
 area(-18,11,12,14,'','#543f29',gold)
 mid(X(-18),Y(14),'01',20)
 area(-18,-9,12,12,'02','#513c39','#f99773')
 for(const [x,name] of [[-5,'Armor'],[6,'Weapons'],[17,'Ammo']]){
 area(x,10,9,18,name,'#305367',tone,19)
 for(let z of [3,6,14,17])path([[x-3,z],[x+3,z]],gray,2)
 }
 area(6,-13,32,10,'04    Pick and verify','#1c4a51',aqua)
 path([[-26,10],[-18,10],[-18,-1],[17,-1],[17,-7]],gold,4,'8 7')
 for(let x of [-5,6,17])path([[x,1],[x,-8]],gold,3)
 path([[6,-18],[6,-22]],aqua,5)
 mid(X(6),Y(-26),'↓    DISPATCH CANOPY',23,aqua)
 mid(X(0),Y(26),'03    CONTROLLED RACKS',24,tone)
 info(0,'01    Receipt','Verify lot, faction, destination and custody.','Stop new arrivals when storage is full.')
 info(1,'02    Exception cage','Isolate a disputed or damaged batch.','Leave its issue status blocked pending review.')
 info(2,'03    Separate storage','Keep all three classes behind access control.','Yellow marks pallet movement only.')
 info(3,'04    Truck handoff','Scan the outbound batch against the truck.','Close the manifest after the driver confirms.')
 info(4,'05    Local shift',t.cue,'Keep the crew outside the active forklift aisle.')
 }
 txt(61,1242,(k==='district'?'100':k==='plan'?'20':'5')+' m',21,tone)
 box(146,1231,scale*(k==='district'?100:k==='plan'?20:5),4,tone)
 txt(1740,1241,t.feature+'    /    PROPOSED',21,gray,'end')
 await sharp(Buffer.from(s+'</svg>')).webp({quality:94}).toFile(id+'-'+k+'.webp')
}
Promise.all(yards.flatMap(t=>['plan','district','store'].map(k=>draw(t,k)))).catch(e=>{console.error(e);process.exitCode=1})
