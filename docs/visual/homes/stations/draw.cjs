// Run in docs/visual/homes/stations with Sharp available.
const sharp=require('sharp'),ports=require('./ports.json'),system=require('../../../../server/data/haven/system.json')
const ink='#0c1c24',dim='#9eb4bd',white='#f3efe0',gold='#ffd077',grid='#38505a'
const floor='#203b46',dark='#112731',red='#fa9187',mint='#98ecc7'
let s,q,i,tone,H,hull,st,line,L,X,Y,side
function rect(x,y,w,h,c,r=0,line='none',t=1){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+line+'" stroke-width="'+t+'"/>'}
function dot(x,y,r,c,l='none',w=1){s+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+l+'" stroke-width="'+w+'"/>'}
function path(points,c,w,d=''){s+='<polyline points="'+points.map(p=>p.join(',')).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="'+d+'"/>'}
function txt(x,y,v,n=26,c=white,b=500,a='start',ls=0){
 s+='<text x="'+x+'" y="'+y+'" font-family="Arial, sans-serif" fill="'+c+'" font-size="'+n+'" font-weight="'+b+'" letter-spacing="'+ls+'" text-anchor="'+a+'">'+v+'</text>'
}
function badge(x,y,v,c=gold,r=24){dot(x,y,r,c,ink,4);txt(x,y+8,v,22,ink,800,'middle')}
function begin(title,k,sub,h=1820){
 H=h;s='';rect(0,0,2600,H,ink);rect(68,55,8,99,tone)
 txt(100,78,'SUNWARD DIVIDE    /    HOME ORBIT     •     0'+(i+1)+'   '+q.side,25,tone,700,'start',3)
 txt(97,151,title,66,white,700)
 txt(2530,81,k,27,tone,700,'end',3);txt(2530,143,sub,29,white,500,'end')
}

async function save(key){
 const svg=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="2600" height="'+H+'">'+s+'</svg>')
 await sharp(svg).webp({quality:95,smartSubsample:true}).toFile(q.home+'-'+key+'.webp')
}
function frame(n,title,subtitle,scale,x,y){
 begin(st.name+'   /   '+title,'0'+n+'    •    '+q.side.toUpperCase(),subtitle,1860)
 X=x;Y=y;L=scale
 rect(66,204,1660,1510,dark,12,grid,2)
 for(let k=0;k<32;k++){
   let a=80+k*52
   path([[a,213],[a,1704]],'#203944',1)
   if(k<29)path([[74,a+143],[1719,a+143]],'#203944',1)
 }
 txt(102,1778,'+Z ↑      +X →     /     Deck Y = 0',28,dim,600)
 let m=L>18?5:L>9?10:25
 path([[1130,1779],[1130,1760],[1130+m*L,1760],[1130+m*L,1779]],white,4)
 txt(1140+m*L,1780,m+' m',25)
 txt(2520,1778,'BLOCKOUT STUDY    /    '+st.id,24,tone,700,'end',2)
}
function pt(x,z){return [X+L*x,Y-L*z]}
function box(x,z,w,h,c=floor,l=dim,b=2,r=3){rect(X+L*(x-w/2),Y-L*(z+h/2),w*L,h*L,c,r,l,b)}
function mark(x,z,v,c=gold){badge(...pt(x,z),v,c)}
function label(x,z,v,n=25,c=white){txt(X+L*x,Y-L*z+n*.34,v,n,c,700,'middle')}
function walk(ps,c=gold,w=6,d=''){path(ps.map(p=>pt(...p)),c,w,d)}
function note(y,k,title,...lines){
 const x=1794
 txt(x,y,k,23,tone,700,'start',2)
 txt(x,y+54,title,36,white,700)
 lines.forEach((v,j)=>txt(x,y+106+j*41,v,27,dim))
}
function overview(){
 const a=q.pier,b=side,mid=(a+6*b)/2
 frame(1,'Dock plan','1,000 m above '+q.city+'    /    '+q.signal,b<0?4.5:5,b<0?1160:580,540)
 // Projection of existing hull solids at all elevations.
 for(let [x,,z,u,,v] of hull.solids)box(x,z,u*2,v*2,'#344956','#59727c',1)
 box(0,0,60,48,floor,white,3)
 for(let [j,[x,z]] of hull.pads.entries())dot(...pt(x,z),19,j===1?mint:dim,ink,3)
 for(let x of [-12,12])box(x,-34,6,20,tone,ink)
 box(0,-79,76,70,floor,tone,4)
 for(let x of [-24,0,24])for(let z of [-61,-97])box(x,z,21,26,'#355764',tone)
 walk([[-35,-79],[35,-79]],tone,5)
 box(mid,-79,Math.abs(a)-70,6,gold,ink)
 box(a,-87,64,86,floor,gold,3)
 box(a,-87,16,86,'#654d30',gold)
 for(let j of [-1,1])for(let z of [-60,-87,-114])box(a+j*20,z,18,22,'#455960',dim)
 box(a,-22,36,44,'#456371',gold,3,26)
 box(a,-27,16,34,ink,gold)
 box(a,-134,16,8,gold,ink)
 box(a,-152,176,28,'#3c525c',gold,4,26)
 for(let j of [-1,1])for(let n=1;n<=4;n++)box(a+j*16*n,-152,12,24,'#223744',white)
 for(let x of [0,a])walk([[x,54],[x,26]],x?gold:mint,6,'10 9')
 walk([[a,-212],[a,-169]],gold,6,'10 9')
 label(0,63,'PASSENGERS',23,mint);label(a,63,'HOME LIFT',23,gold)
 label(a,-224,q.carrier.toUpperCase()+'   /   BROADSIDE',25,gold)
 mark(0,-15,1,mint);mark(0,-79,2,tone);mark(mid,-79,3);mark(a,-22,4);mark(a,-87,5);mark(a,-152,6)
 label(-b*10,-134,'PROPOSED',21,tone)
 note(263,'01    /    EXISTING DECK','Passenger arrival',q.city+' to P1    •    '+line.flight+' s flight','White outline shows the open hangar.','Slate projects the hull at all heights.')
 note(530,'02 — 03    /    PROPOSED','Public annex and crew link','Twin rear doors lead into the hall.','Only staff cross the gold bridge.','Both links need new enclosed floors.')
 note(795,'04    /    INBOUND','From '+q.terminal,'Stern first at X '+a+' m, facing +Z.','Keep public boarding independent.','Reserve a receiving slot before ascent.')
 note(1060,'05    /    ORIGIN STORE','Inspection and staging','One straight lane through the pier.','Cradles slide without turning.','Hold disputed lots outside the lane.')
 note(1328,'06    /    OUTBOUND',q.carrier+' to '+q.dest,'176 × 28 m hull    •    centre Z −152','Hatch Z −138    •    collar to −130','Book ship and destination separately.')
 return save('dock')
}
function publicDeck(){
 frame(2,'Passenger deck','Live pad centres    /    '+line.vehicle+'    /    Public service',23,896,935)
 box(0,0,60,48,floor,white,4)
 for(let [x,y,z,u,v,w] of hull.solids)if(y-v<2&&y+v>0&&Math.abs(x)<31&&Math.abs(z)<25)box(x,z,2*u,2*w,dim,ink)
 for(let [j,[x,z]] of hull.pads.entries()){
   dot(...pt(x,z),96,ink,j===1?mint:dim,4)
   dot(...pt(x,z),77,dark,j===1?mint:grid,2)
   label(x,z,'P'+j,36,j===1?mint:white)
   for(let d of [-1,1])box(x+4.6*d,z,.32,1.6,j===1?mint:dim,ink)
 }
 walk([[0,29],[0,11]],mint,8,'15 11')
 label(0,31,'OPEN HANGAR    /    SHUTTLE APPROACH',24,mint)
 walk([[0,-17],[0,-7.5],[0,1]],mint,8,'14 10')
 for(let d of [-1,1]){
   walk([[0,-17],[12*d,-17],[12*d,-26]],tone,5,'9 10')
   box(d*12,-25.6,6,3.2,tone,ink)
   label(d*12,-25.6,'LINK '+(d>0?'B':'A'),21,ink)
 }
 mark(...hull.arrive,'A',mint);mark(0,-7.5,'O',mint);mark(...hull.kiosks[0].at,'K',gold)
 label(0,-30,'REAR BULKHEAD    /    PROPOSED OPENINGS',23,tone)
 note(263,'P1    /    RESERVED','From '+q.city,'Home pad (−34, +60)   →   P1 (0, +6)','Keep P0, P2, P3 and P4 available.','Rings locate centres only.')
 note(526,'A    /    ARRIVAL','Welcome point    (0, −17)','Face the passenger shuttle.','Maintain the centre sightline.','Keep baggage clear of moving craft.')
 note(790,'O   +   K    /    SERVICES','Overflow and kiosk','O     (0, −7.5)     Keep the lane clear.','K     (+3.6, −12.6)     Preserve access.','Use the live ramp and boarding rules.')
 note(1054,'LINKS    /    PROPOSED','Rear doors at X ±12 m','Two six-metre enclosed passages.','Cut and rebuild the solid rear wall.','Keep both doors shut until validated.')
 note(1320,'LINE    /    '+line.id.toUpperCase(),'240-second passenger cycle','60 s at home   •   60 s ascent','60 s on P1   •   60 s descent','Offset '+line.offset+' s    /    Independent of freight')
 return save('passenger')
}
function annex(){
 frame(3,'Life aboard','Proposed public annex   /   76 × 70 m    •    Eight crew berths',19,892,-486)
 box(0,-79,76,70,floor,tone,4)
 for(let d of [-1,1]){
   box(12*d,-41,6,6,grid,tone)
   label(12*d,-41,d<0?'A':'B',27,tone)
   walk([[12*d,-44],[12*d,-79]],tone,5,'11 9')
 }
 walk([[-35,-79],[35,-79]],tone,5)
 box(36*side,-79,4,6,gold,ink)
 for(let j=0;j<6;j++){
   const x=(j%3-1)*24,z=j<3?-61:-97,dir=j<3?-1:1
   box(x,z,20,26,dark,dim)
   box(x,z+dir*13,4,.45,tone,tone)
   walk([[x,z+dir*13],[x,-79]],tone,4,'10 7')
   if(j===3||j===5){
     for(let d of [-1,1])for(let k of [-1,1]){
       box(x+6*d,z+k*6,5,7,grid,dim)
       box(x+6*d,z+k*6-2,4,1.8,tone,ink)
       box(x+6*d,z+k*6+2.6,4,1,dim,ink)
     }
   }else if(j===4){
     for(let d of [-1,1])for(let k of [-1,1]){
       dot(...pt(x+d*5.6,z+k*6.6),32,grid,tone,2)
       for(let t=0;t<4;t++)dot(...pt(x+d*5.6+2.45*Math.cos(t*Math.PI/2),z+k*6.6+2.45*Math.sin(t*Math.PI/2)),9,dim)
     }
     box(x,z-12,15,1,tone)
   }else{
     for(let d of [-1,1])for(let k of [-1,1]){
       box(x+6.6*d,z+6.4*k,4.4,7.4,grid,tone,2,i===2?28:3)
       for(let t=-2;t<=2;t+=2)box(x+6.6*d,z+6.4*k+t,3.3,1.1,dim,ink)
     }
     box(x,z+10,10,2.2,tone,ink)
   }
   box(x,z,18.8,4.3,ink,grid)
   label(x,z,q.rooms[j],24,white)
   mark(x,z-dir*5.6,j+1,tone)
 }
 label(0,-112,'OBSERVATION WINDOWS',20,tone)
 note(260,'01 — 03    /    PUBLIC COUNTERS','Market, exchange and service','A and B connect to the passenger deck.','Each room opens onto the cross hall.','Leave both approaches free of queues.')
 note(532,'04 — 06    /    OFF DUTY','Two quiet rooms and a café','Four sleeping places per end room.','Keep through traffic outside cabins.','Use the café for waiting passengers.')
 note(798,'GOLD    /    CONTROLLED DOOR','Staff only    •    '+(side>0?'east':'west'),'Check permissions at the threshold.','Enclose the bridge to the origin pier.','Send a read-only status feed to room 2.')
 note(1065,'SHIFT    /    LOCAL TASKS',q.rooms[1],...q.duty)
 note(1330,'LAYOUT    /    DIMENSIONS','Deck coordinates','Room centres X −24, 0, +24 m','Public row Z −61    •    Quiet row −97','Cross hall Z −79    •    Links X ±12')
 return save('annex')
}
function pier(){
 frame(4,'Export pier','Proposed origin store   /   '+q.terminal+' to '+q.carrier,9,895,207)
 // X in this inset is relative to the cargo axis.
 box(0,-87,64,86,floor,gold,3)
 box(0,-22,36,44,grid,gold,4,34)
 box(0,-27,16,34,ink,gold)
 label(0,-20,'LIFT',25)
 box(0,-31,12,18,'#4d5144',gold)
 label(0,-31,'IN',22,gold)
 box(0,-87,16,86,'#514932',gold)
 walk([[0,-41],[0,-150]],gold,5,'12 10')
 for(let z of [-54,-86,-119,-143])walk([[-1.8,z+2],[0,z],[1.8,z+2]],gold,5)
 const a=side*20,b=-side*20
 for(let [j,n] of ['ARMOR','AMMO','WEAPON'].entries()){
   const z=-58-28*j
   box(a,z,20,24,ink,dim)
   for(let r=0;r<2;r++)for(let k=0;k<4;k++)box(a+(k-1.5)*4,z+4-r*10,3,6,tone,ink)
   label(a,z,n,18)
 }
 box(b,-59,20,24,'#462e36',red)
 label(b,-59,'HOLD',21,red)
 box(b,-79,20,10,ink,tone)
 label(b,-79,'TALLY',20,tone)
 box(-side*44,-79,24,6,grid,tone)
 label(-side*44,-79,'STAFF',20,tone)
 box(b,-109,20,32,ink,gold)
 box(b,-109,12,24,grid,gold)
 label(b,-109,'HV',22,gold)
 walk([[b,-109],[0,-109]],gold,4,'6 8')
 box(0,-134,16,8,'#644e26',gold)
 box(0,-152,176,28,grid,white,4,35)
 for(let d of [-1,1])for(let j=1;j<=4;j++){
   box(d*j*16,-152,12,24,ink,gold)
   label(d*j*16,-152,(d<0?'A':'B')+j,23,white)
 }
 mark(0,-152,'H')
 for(let d of [-1,1]){
   label(d*54,-29,d===-1?'FROM HOME':'STERN FIRST',22,tone)
   label(d*54,-134,d===-1?'8 m COLLAR':'16 m OPENING',22,gold)
 }
 label(0,-9,'36 × 44 m',21,white)
 note(255,'AXIS    /    X '+q.pier+' m','Home lift    •    60 s','Centre Z −22    /    Stern −44','Reserve the receiving lane first.','Hold on board if storage is full.')
 note(515,'STORAGE    /    24 LOTS TOTAL','Three eight-position banks','Keep classes and lot IDs separate.','HOLD and HV count toward the cap.','HV    •    Heavy cradle, 12 × 24 × 8 m')
 note(776,'ACCESS    /    CREW BRIDGE','Tally at Z −79','Scan seals from the protected side.','Slide the heavy load sideways.','Keep the centre lane free for transfer.')
 note(1044,'OUTBOUND    /    HATCH H',q.carrier+'   •   300 s','Load outer positions first, in pairs.','Three pallets or one heavy per slot.','Never obstruct the middle hatch.')
 note(1310,'DESTINATION    /    FRONTIER',q.dest,'Confirm the seal before transfer.','Keep both ends open for a long load.','One receipt per change of custody.')
 return save('pier')
}
async function run(){
 for([i,q] of ports.entries()){
   tone=q.color;side=Math.sign(q.pier)
   line=system.ferries.find(f=>f.id===q.home)
   st=system.places.find(p=>p.id===q.home).stations.find(t=>t.id===line.far.station)
   hull=system.hulls[st.hull]
   await overview();await publicDeck();await annex();await pier()
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
