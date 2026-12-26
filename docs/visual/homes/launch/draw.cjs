// Run in docs/visual/homes/launch with Sharp available.
const sharp=require('sharp'),ports=require('../stations/ports.json'),system=require('../../../../server/data/haven/system.json')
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
 txt(100,78,'SUNWARD DIVIDE    /    LAUNCH YARDS     •     0'+(i+1)+'   '+q.side,25,tone,700,'start',3)
 txt(97,151,title,66,white,700)
 txt(2530,81,k,27,tone,700,'end',3);txt(2530,143,sub,29,white,500,'end')
}

async function save(key){
 const svg=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="2600" height="'+H+'">'+s+'</svg>')
 await sharp(svg).webp({quality:95,smartSubsample:true}).toFile(q.home+'-'+key+'.webp')
}
function frame(n,title,subtitle,scale,x,y){
 begin(q.terminal+'   /   '+title,'0'+n+'    •    '+q.side.toUpperCase(),subtitle,1860)
 X=x;Y=y;L=scale
 rect(66,204,1660,1510,dark,12,grid,2)
 for(let k=0;k<32;k++){
   let a=80+k*52
   path([[a,213],[a,1704]],'#203944',1)
   if(k<29)path([[74,a+143],[1719,a+143]],'#203944',1)
 }
 txt(102,1778,n===1?'+N ↑      +E →     /     Capital frame':n===4?'V →     /     Height ↑     •     Same scale':'+V ↑      +U →     /     Yard frame',28,dim,600)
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

const plans=require('../sites.json'),yards=require('./yards.json'),field=require('../terrain.cjs')
const {hypot,cos,sin,round,PI}=Math
const rad=PI/180
let plan,yard,angle,fn
const polar=(r,a)=>[r*cos(a*rad),r*sin(a*rad)]
const world=(u,v)=>[(268+v)*cos(angle)+u*sin(angle),(268+v)*sin(angle)-u*cos(angle)]
const loc=([a,b])=>'E '+round(a)+'    N '+round(b)
function region(){
 frame(1,'Dispatch route',q.city+'    •    Site 3 to site 4    /    Home orbit',1.87,890,961)
 const [,,a,b]=plan.angles
 const zone=require('../../../../server/data/'+q.home+'/zones/capital.json')
 dot(X,Y,290*L,'#263a43',dim,2)
 for(let c of zone.colliders){
   const [x,,z]=c.pos,[w,,h]=c.half
   s+='<g transform="rotate('+c.yaw+' '+pt(x,z).join(' ')+')">'
   box(x,z,2*w,2*h,'#617985',ink,1,1);s+='</g>'
 }
 dot(X,Y,242*L,'none',ink,24)
 dot(X,Y,242*L,'none',dim,5)
 const end=b>a?b:b+360,delta=end-a>180?end-a-360:end-a
 walk(Array.from({length:81},(_,j)=>polar(242,a+delta*j/80)),gold,14)
 for(let p of zone.entities.filter(p=>p.def.startsWith('node.')))dot(...pt(p.pos[0],p.pos[2]),9,tone,ink,2)
 for(let [k,t] of plan.angles.entries()){
   let [x,y]=pt(...polar(268,t))
   s+='<g transform="translate('+x+' '+y+') rotate('+(90-t)+')">'
   if(k===3){
     rect(-36*L,-100*L,72*L,82*L,'#655339',5,gold,3)
     rect(-18*L,-86*L,36*L,44*L,ink,10,white,3)
     path([[0,-42*L],[0,-18*L]],gold,10)
   }
   rect(-36*L,-18*L,72*L,36*L,floor,3,k>=2?gold:tone,3);s+='</g>'
   badge(x,y,k+1,k>=2?gold:tone)
 }
 mark(-34,60,'P',mint);mark(0,0,'S',white)
 const m=polar(242,a+delta/2)
 mark(...m,'R',gold)
 note(251,'01    /    CAPITAL RING',plan.shops[2]+' to '+q.terminal,'Gold arc    •    '+round(Math.abs(delta)*rad*242)+' m on the centreline','Use the 10 m two-way haul reserve.','Keep the return cart out of the queue.')
 note(522,'02    /    FOUR WORKS',q.city,...plan.shops.map((n,j)=>(j+1)+'    '+n+'     /     '+loc(polar(268,plan.angles[j]))))
 note(830,'03    /    LAUNCH AXIS',plan.angles[3]+'° from local east','Hall    '+loc(world(0,0)),'Pad     '+loc(world(0,64)),'V points outward. U runs clockwise.')
 note(1091,'04    /    KEEP CLEAR','Public transport and nodes','P    Passenger stand at −34, +60','S    Capital square    •    16 field nodes','Pale ring    •    290 m level boundary')
 note(1362,'05    /    DESTINATION',st.name,'Dedicated freight berth X '+q.pier+' m','P1 stays available to passengers.','Line freighter    •    '+q.carrier)
 return save('route')
}
function hall(){
 frame(2,'Intake hall','72 × 36 m   /   Factory carts, seals and lift transfer',20.5,890,893)
 box(0,-26,78,10,'#34454c',dim)
 walk([[-38,-26],[38,-26]],gold,4,'24 14')
 label(0,-29,'RING ROAD    /    LOCAL TANGENT',23,white)
 box(0,0,72,36,floor,white,4)
 for(let d of [-1,1]){
   box(d*28,-19.5,8,3,grid,gold)
   box(d*28,-9,8,18,grid,dim)
   walk([[28*d,-23],[28*d,-6]],gold,5,'9 8')
   label(d*28,-16,d<0?'IN':'OUT',21,white)
 }
 walk([[-28,-11],[-28,-3],[-15,-3],[-15,-15],[21,-15],[21,-3],[28,-3],[28,-11]],gold,6)
 for(let p of [[-28,-4],[-15,-14],[21,-14],[28,-4]])dot(...pt(...p),8,gold,ink,2)
 box(-27,6,14,10,dark,tone)
 label(-27,6,yard.receive,24)
 box(-14,6,9,10,'#633837',red)
 label(-14,6,'HOLD',22,red)
 for(let k=0;k<3;k++){
   box(14,8-k*7,9,5,grid,tone)
   label(14,8-k*7,'Lot '+(k+1),22)
 }
 box(27,6,14,10,dark,tone);label(27,6,'Dispatch',24)
 box(0,2,16,28,ink,gold,4)
 box(0,2,12,24,'#594a30',gold,3)
 for(let j=-8;j<=12;j+=2)walk([[-5.6,j],[5.6,j]],'#94815b',4)
 box(0,2,11,4,ink,ink)
 label(0,2,'HOIST',26)
 walk([[-26,0],[-6,0]],tone,5,'9 7')
 walk([[11,0],[6,0]],tone,5,'9 7')
 for(let d of [-1,1])box(d*22,14.5,24,2.5,mint,ink)
 label(-22,14.5,'STAFF',20,ink);label(22,14.5,'STAFF',20,ink)
 label(0,30,'OUTWARD   /   LAUNCH DECK ABOVE',29,tone)
 label(0,25,'Loaded platform rises here before the bridge extends',24,white)
 note(254,'01    /    PROCESS','From '+plan.shops[2],'Enter at U −28 m, stop at the desk.','Match the lot ID, class and quantity.','Reject    •    '+yard.reject)
 note(530,'02    /    SECURE','Dispatch and quarantine','Tinted line    •    Controlled transfer','Red cage    •    No departure credit','Three ready lanes    •    One lot each')
 note(803,'03    /    ELEVATE','16 × 28 m platform','Centre U 0, V +2 m   /   deck +'+yard.height+' m','Maximum cradle    •    12 × 24 × 8 m','Keep the access gates interlocked.')
 note(1072,'04    /    EMPTY CART','One-way return','Gold    •    Small carts only','Stop both lanes for a pallet crossing.','Leave at U +28 m after release.')
 note(1346,'05    /    PEOPLE','Control from the side','Mint    •    Protected staff galleries','Keep both sides out of the hoist shaft.','Close off the public approach.')
 return save('intake')
}
function pad(){
 frame(3,'Loading deck','Elevated deck +'+yard.height+' m   /   '+yard.structure+'    •    Nose outward',11,890,1408)
 box(0,65,72,70,floor,tone,4)
 for(let u of [-31,31])for(let v=36;v<=96;v+=10)dot(...pt(u,v),7,tone)
 for(let d of [-1,1]){
   box(d*26,64,3,57,ink,dim)
   for(let k=0;k<8;k++)walk([[d*24.7,39+7*k],[d*27.3,42+7*k]],gold,3)
 }
 dot(...pt(0,64),313,'none',dim,3)
 box(0,64,36,44,'#526972',white,4,50)
 for(let d of [-1,1]){
   box(d*13,64,7,29,ink,dim,2,24)
   for(let k=0;k<3;k++)dot(...pt(d*13,55+k*9),22,grid,tone,3)
 }
 box(0,59,16,34,ink,gold,3)
 for(let k=0;k<3;k++){
   box(0,49+10*k,12,8,grid,tone)
   label(0,49+10*k,'LOT '+(3-k),21)
 }
 label(0,81,'NOSE',22)
 box(0,30,16,24,'#4f4837',gold,4)
 for(let k=0;k<12;k++)walk([[-7.5,19+2*k],[7.5,19+2*k]],'#b69a62',4)
 box(0,2,16,28,grid,gold)
 box(0,17,16,2,gold,ink)
 box(0,2,12,24,ink,gold)
 label(0,2,'HOIST',21)
 for(let d of [-1,1]){
   box(d*21,6,18,12,dark,tone)
   label(d*21,6,d<0?'OBSERVE':'CONTROL',21,tone)
 }
 walk([[-8,42],[-16,36],[-33,36]],gold,3)
 label(-25,33,'STERN   V 42',21,gold)
 walk([[8,18],[14,23],[33,23]],gold,3)
 label(24,26,'BRIDGE   24 m',21,gold)
 label(0,-19,'FROM DISPATCH    /    U 0',22,tone)
 note(251,'01    /    ALIGN','Single cargo shuttle','Centre (0, 64)    •    36 × 44 m','Stern V 42    •    Nose V 86','Gear locked and engines stopped.')
 note(524,'02    /    LEVEL TRANSFER','Hoist to hold','V 16–18    •    Fixed sill','V 18–42    •    Retractable bridge','16 m wide    •    10 m headroom')
 note(800,'03    /    PALLET MODE','Load nose first','Three marked restraint zones.','One pallet per lot, up to six crates.','Check mass and tie-downs separately.')
 note(1070,'04    /    HEAVY TEST','One cradle alone','Clear the three pallet positions.','Centre a 12 × 24 × 8 m load at V 59.','Keep the slide straight throughout.')
 note(1340,'05    /    LAUNCH','Close and clear',yard.launch+'    •    Check locks','Bridge home, door shut, deck empty.','Keep public shuttle operations separate.')
 return save('pad')
}
function section(){
 frame(4,'Side elevation','Centreline U 0    /    Proposed structure    •    '+yard.structure,10,530,1445)
 const h=yard.height
 for(let k=0;k<=100;k+=10){
   walk([[-28,k],[108,k]],grid,2,'5 8')
   label(-34,k,k+' m',21,dim)
 }
 for(let k=0;k<=100;k+=20)label(k,-19,'V '+k,20,dim)
 function ground(v){
   let [x,y]=world(0,v),r=hypot(x,y),t=r/1500
   return fn([x/r*sin(t),cos(t),y/r*sin(t)])
 }
 for(let v=-27;v<108;v+=.5){
   walk([[v,-14],[v,ground(v)]],['#435c5d','#935339','#42665c'][i],6)
   if(i!==1&&ground(v)<-1.24)walk([[v,ground(v)],[v,-1.24]],'#469cce',6)
 }
 walk(Array.from({length:136},(_,k)=>[k-27,ground(k-27)]),white,3)
 box(2,h/2,28,h,grid,tone,3)
 for(let v=39;v<100;v+=14){
   walk([[v,ground(v)],[v,h-1]],tone,6)
   if(i===1&&v<94)walk([[v,ground(v)],[v+14,h-1],[v,h-1],[v+14,ground(v+14)]],tone,3)
 }
 box(65,h-1,70,2,ink,tone)
 box(64,h+8,44,16,floor,white,4,18)
 box(59,h+5,34,10,ink,gold)
 box(59,h+4,24,8,grid,gold)
 box(29,h-.5,26,1,gold,gold)
 label(59,h+4,'LOAD',20)
 label(2,h/2,'HOIST',19)
 walk([[42,h+16],[42,h+21],[86,h+21],[86,h+16]],white,3)
 label(64,h+25,'44 m SHUTTLE',23)
 label(27,h+8,'24 m',21,gold)
 label(2,h+9,'+ '+h+' m',24,tone)
 let k=i===1?60:94
 label(18,k,'PROFILE   /   '+yard.structure.toUpperCase(),25,tone)
 label(18,k-5,'Height above local datum',22,white)
 if(i!==1){
   label(42,59,'16 m clear width    /    10 m clear height',25)
   label(42,53,'Sill 2 m    +    Level bridge 24 m',24,dim)
 }
 note(250,'01    /    TERRAIN','Capital edge','White    •    Seeded source profile','V 22    •    Level zone ends on axis','Survey the entire 72 m span in engine.')
 note(516,'02    /    DATUM HEIGHTS','Continuous sample',...[18,64,100].map(v=>'V '+v+' m    /    '+ground(v).toFixed(1)+' m'))
 note(783,'03    /    STRUCTURE',yard.structure,'Transfer deck proposed at +'+h+' m.',yard.test+'.','Use a rigid frame across the threshold.')
 note(1054,'04    /    HEAVY LOAD','Level crossing only','Lift the secured cradle vertically.','Lock the sill before opening the door.','No contact loss at either bridge seam.')
 note(1328,'05    /    SURVEY CHECK','Before placing foundations','Allow for curvature and actual terrain.','Verify column footings and underside.','Recheck approach and departure arcs.')
 return save('section')
}
async function run(){
 for([i,q] of ports.entries()){
   plan=plans.find(p=>p.key===q.home);yard=yards[i];angle=plan.angles[3]*rad
   line=system.ferries.find(f=>f.id===q.home)
   st=system.places.find(p=>p.id===q.home).stations.find(t=>t.id===line.far.station)
   tone=q.color;fn=field(i,require('../../../../server/data/'+q.home+'/planets.json').planets[0].seed)
   await region();await hall();await pad();await section()
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
