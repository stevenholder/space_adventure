const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const system=require('../../../../server/data/frontier/system.json'),world=require('../world.json')
const ships=require('../../../../server/data/vehicles.json').vehicles,planet=system.places.find(p=>p.id==='frontier')
const data=world.nodes.filter(n=>n.type==='station').map(n=>{
 const station=planet.stations.find(s=>s.id===n.station),h=system.hulls[station.hull]
 const f=system.ferries.find(f=>f.far.station===station.id),ship=ships.find(v=>v.id===f.vehicle)
 const row=ships.find(v=>v.id===ship.like),pad=h.pads[f.far.pad],port=world.nodes.find(p=>p.id===n.id[0]+'0')
 const crew={CS:['Rescue desk','Account for cold cases at the wall. Leave the ramp foot clear for returning medics.'],LS:['Returns clerk','Match the incoming shift to the cage count. Keep the ore racks outside pad access.'],AS:['Sample desk','Separate returned trays from sealed samples. Keep waiting staff beside the rear wall.']}[n.id]
 assert.deepEqual(pad,[0,6]);assert.deepEqual(h.half,[30,24]);assert.equal(h.height,14)
 return {id:n.id,name:n.name,owner:n.owner,station:station.id,origin:station.pos,altitude:Math.round(Math.hypot(...station.pos)-planet.radius),port:port.name,zone:f.port.zone,ground:f.port.at,vehicle:f.vehicle,passengers:row.seats.length-row.crew,flight:f.flight,stand:f.stand,offset:f.offset,pad:f.far.pad,pads:h.pads,arrival:h.arrive,kiosk:h.kiosks[0].at,overflow:[pad[0],pad[1]-13.5],crew}
})
fs.writeFileSync('lines.json',JSON.stringify(data,null,2)+'\n')
const ink='#091e2b',paper='#fff1d6',cyan='#85e4e7',gold='#ffcb73',salmon='#fd9278'
const text=(x,y,v,n=24,c=paper,w=500,a='start')=>'<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+n+'" font-weight="'+w+'" fill="'+c+'" text-anchor="'+a+'">'+v+'</text>'
const box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
const X=x=>614+x*18,Y=z=>640-z*18
const path=(p,c,w,d='none')=>'<polyline fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-dasharray="'+d+'" points="'+p.map(([x,z])=>X(x)+','+Y(z)).join(' ')+'"/>'
function mark([x,z],i,c){
 return '<circle cx="'+X(x)+'" cy="'+Y(z)+'" r="19" fill="'+c+'" stroke="'+ink+'" stroke-width="3"/>'+text(X(x),Y(z)+7,i,21,ink,700,'middle')
}
async function draw(r){
 const h=system.hulls[r.owner],pad=h.pads[r.pad],tag={CS:'#3973cd',LS:'#c25737',AS:'#369c82'}[r.id]
 let s=box(0,0,1900,1200,ink)+box(48,39,13,103,tag)+text(83,64,'FRONTIER    /    '+r.id+'    /    PASSENGER DECK',22,cyan,700)+text(81,133,r.name,58,paper,700)
 s+=text(1840,80,r.port+'    ↔    '+r.name,31,gold,650,'end')+text(1840,126,r.altitude+' m altitude    •    '+r.vehicle,23,paper,500,'end')
 s+=box(X(-30),Y(24),1080,864,'#214451')
 for(let k=-30;k<=30;k+=5)s+=box(X(k),Y(24),1,864,'#41616a')
 for(let k=-20;k<=20;k+=5)s+=box(X(-30),Y(k),1080,1,'#41616a')
 s+=text(614,193,'OPEN MOUTH    /    +Z     ↑',22,cyan,700,'middle')
 s+='<clipPath id="deck"><rect x="56" y="208" width="1116" height="882"/></clipPath><g clip-path="url(#deck)">'
 for(const [x,y,z,w,a,b] of h.solids)if(y+a>0&&y-a<2.4&&Math.abs(x)-w<31&&Math.abs(z)-b<25)
 s+=box(X(x-w),Y(z+b),w*36,b*36,'#526470')
 s+='</g>'
 s+=box(X(-4.2),Y(14),8.4*18,20*18,'#937c4b')
 for(const [i,[x,z]] of h.pads.entries()){
 const c=i===r.pad?gold:paper
 s+='<circle cx="'+X(x)+'" cy="'+Y(z)+'" r="77" stroke="'+c+'" fill="none" stroke-width="3" stroke-dasharray="12 10"/>'
 s+=text(X(x),Y(z)+10,'P'+i,29,c,750,'middle')
 }
 s+=path([[0,24],[0,15]],gold,4,'11 8')+path([[-.9,16],[0,15],[.9,16]],gold,4)
 s+=path([[-1.7,-6],[0,-3],[1.7,-6]],gold,5)
 s+=path([r.arrival,[0,-12],r.overflow],cyan,6,'9 6')
 s+=path([[0,-12],[2,-12.6]],cyan,4)
 s+=path([[-10,-17],r.arrival],paper,4,'7 8')
 s+=box(X(-15),Y(-15.7),114,58,tag)
 ;[[r.arrival,1,cyan],[r.kiosk,2,gold],[r.overflow,3,salmon],[[-12,-17],4,paper]].forEach(a=>s+=mark(...a))
 s+=text(614,1134,'REAR WALL    /    −Z      •      +X RIGHT      •      5 m GRID',21,cyan,650,'middle')
 s+=text(1220,216,'DECK REFERENCE    /    X, Z METRES',22,cyan,700)
 const lines=[['1    General arrival',r.arrival,'Keep the central aisle open.'],['2    Kiosk',r.kiosk,'Step aside to check the board.'],['3    Overflow return',r.overflow,'Allow room for a free spawn nearby.'],['4    Proposed waiting area',[-12,-17],'Keep crew and cases off the apron.']]
 lines.forEach(([t,p,m],i)=>{
 let y=285+i*129
 s+=text(1220,y,t,26,paper,650)+text(1850,y,p.join(' , '),25,gold,650,'end')+text(1220,y+43,m,23)
 })
 s+=text(1220,826,'ORBITAL STOP    /    LOCAL CYCLE',22,cyan,700)+text(1220,885,'60–116 s     Boarding open',26,paper,650)+text(1220,932,'116–120 s    Ramp closed',26,salmon,650)
 s+=text(1220,1000,'Offset   +'+r.offset+' s     /     '+r.passengers+' passenger seats',25,gold,650)
 s+=text(1220,1052,'P1 reserved for the public shuttle.',23)
 s+=text(1220,1093,'Pad circles indicate centres only.',23)
 s+=text(1220,1134,'Dashed routes are proposals.',23)
 await sharp(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1900" height="1200">'+s+'</svg>')).webp({quality:94}).toFile(r.id+'-access.webp')
}
Promise.all(data.map(draw)).catch(e=>{console.error(e);process.exitCode=1})
