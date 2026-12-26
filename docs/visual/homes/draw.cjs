// Run from docs/visual/homes with Sharp on NODE_PATH.
const sharp=require('sharp'), data=require('./sites.json'), field=require('./terrain.cjs')
const {cos,sin,PI,min,max,floor,round,hypot}=Math,rad=PI/180
const ink='#0c1c24',dim='#9eb4bd',white='#f3efe0',gold='#ffd077',grid='#38505a'
const rgb=c=>c.slice(1).match(/../g).map(x=>parseInt(x,16))
const blend=(a,b,t)=>a.map((v,k)=>v+(b[k]-v)*max(0,min(1,t)))
let s='',q,zone,i,tone,seed,H
function rect(x,y,w,h,c,r=0,line='none',t=1){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+line+'" stroke-width="'+t+'"/>'}
function dot(x,y,r,c,l='none',w=1){s+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+l+'" stroke-width="'+w+'"/>'}
function path(points,c,w,d=''){s+='<polyline points="'+points.map(p=>p.join(',')).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="'+d+'"/>'}
function txt(x,y,v,n=26,c=white,b=500,a='start',ls=0){
 s+='<text x="'+x+'" y="'+y+'" font-family="Arial, sans-serif" fill="'+c+'" font-size="'+n+'" font-weight="'+b+'" letter-spacing="'+ls+'" text-anchor="'+a+'">'+v+'</text>'
}
function badge(x,y,v,c=gold,r=24){dot(x,y,r,c,ink,4);txt(x,y+8,v,22,ink,800,'middle')}
function begin(title,k,sub,h=1820){
 H=h;s='';rect(0,0,2600,H,ink);rect(68,55,8,99,tone)
 txt(100,78,'SUNWARD DIVIDE    /    HOME WORLDS     •     0'+(i+1)+'   '+q.side,25,tone,700,'start',3)
 txt(97,151,title,66,white,700)
 txt(2530,81,k,27,tone,700,'end',3);txt(2530,143,sub,29,white,500,'end')
}
async function save(key,under){
 const svg=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="2600" height="'+H+'">'+s+'</svg>')
 let img=sharp(svg)
 if(under)img=sharp({create:{width:2600,height:H,channels:3,background:ink}}).composite([under,{input:svg}])
 await img.webp({quality:94,smartSubsample:true}).toFile(q.key+'-'+key+'.webp')
}
async function globe(){
 const w=1232,h=w/2,vals=new Float32Array(w*h),out=Buffer.alloc(w*h*3)
 const fn=field(i,seed),pal=q.land.map(rgb),deep=rgb('#12314d'),shore=rgb('#319fae')
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
   let u=(x/w-.5)*2*PI,v=(.5-y/h)*PI
   vals[y*w+x]=fn([sin(u)*cos(v),cos(u)*cos(v),sin(v)])
 }
 for(let j=0;j<w*h;j++){
   let a=vals[j],sea=i!==1&&a< -1.24,k=max(0,min(2.99,(a+14)/[38,39,25][i])),m=floor(k)
   let col=sea?blend(deep,shore,(a+14)/13):blend(pal[m],pal[m+1],k-m)
   let light=max(.52,min(1.45,1+((vals[j+1]??a)-(vals[j-1]??a)+(vals[j+w]??a)-(vals[j-w]??a))*.042))
   if(!sea&&a>5&&a%15<1.5)light*=.86
   if(i!==1&&absSea(j,vals,w))col=[170,229,202]
   for(let b=0;b<3;b++)out[j*3+b]=min(255,round(col[b]*light))
 }
 function absSea(j,v,w){return v[j]>=-1.24&&(v[j-1]<-1.24||v[j-w]<-1.24||v[j+1]<-1.24||v[j+w]<-1.24)}
 const input=await sharp(out,{raw:{width:w,height:h,channels:3}}).resize(2464,1232).png().toBuffer()
 begin(q.key[0].toUpperCase()+q.key.slice(1),'01   /   PLANETARY SURVEY','Radius 1,500 m    •    Seed '+seed+'    •    Proposed field network',1840)
 s=s.slice(s.indexOf('/>')+2)
 const xy=(a,b)=>[1300+a*2464/360,808-b*2464/360]
 s+='<g opacity=".27">'
 for(let a=-150;a<=150;a+=30)path([xy(a,-90),xy(a,90)],white,1.4,'6 8')
 for(let b=-60;b<=60;b+=30)path([xy(-180,b),xy(180,b)],white,1.4,'6 8')
 s+='</g>'
 for(let a=-150;a<=150;a+=30){let [x]=xy(a,0);rect(x-38,202,76,36,ink,6);txt(x,229,a+'°',22,white,600,'middle')}
 for(let b=-60;b<=60;b+=30){let [,y]=xy(0,b);rect(77,y-18,68,36,ink,6);txt(111,y+8,b+'°',21,white,600,'middle')}
 for(let [k,[name,a,b]] of q.places.entries()){
   let [x,y]=xy(a,b)
   let pts=[[1300,808],[1300+3*a,808-b*4-80*(k%2? -1:1)],[x,y]]
   path(pts,ink,8);path(pts,gold,4,'12 12')
   badge(x,y,k+1);let ly=y+(b>0?-66:66)
   rect(x-132,ly-25,264,50,ink,7);txt(x,ly+9,name,27,white,700,'middle')
 }
 dot(1300,808,41,'none',white,3);dot(1300,808,23,tone,ink,6)
 rect(1148,855,304,57,ink,7);txt(1300,894,q.city,31,tone,700,'middle')
 for(let [k,[name,a,b,g]] of q.places.entries()){
   let x=70+620*k;badge(x+24,1503,k+1);txt(x+68,1513,name,36,white,700)
   txt(x+68,1560,g,28,tone);txt(x+68,1605,a+'°  /  '+b+'°     •     '+q.sport,24,dim)
 }
 path([[70,1660],[2530,1660]],grid,2)
 txt(70,1717,'DASHED   /   Survey corridors only. Check terrain and crossings before routing vehicles.',29,white,600)
 txt(70,1773,'Capital-centred longitude and latitude   •   30° grid   •   785 m per division on the equator   •   Relief sampled before runtime smoothing',26,dim)
 await save('planet',{input,left:68,top:192})
}
function group(x,y,a=0){s+='<g transform="translate('+x+' '+y+') rotate('+a+')">'}
function end(){s+='</g>'}
async function city(){
 begin(q.city,'02   /   CAPITAL DISTRICT','Local metres    •    +X east    /    +Z north    •    Concept overlay',1990)
 const u=2.84,x=938,y=1060
 const polar=(r,a)=>[x+cos(a*rad)*r*u,y-sin(a*rad)*r*u]
 rect(68,195,1740,1740,['#194157','#532e26','#193b35'][i],14)
 for(let r=302;r>=290;r-=4)dot(x,y,r*u,[['#25627b','#34738a','#557b84','#344a53'],['#754634','#955338','#ba764f','#4d3833'],['#24695d','#3c805e','#73a46d','#294942']][i][(302-r)/4])
 for(let k=-250;k<=250;k+=50){
   let d=Math.sqrt(290**2-k*k)
   path([[x+k*u,y-d*u],[x+k*u,y+d*u]],'#617070',1,'4 8')
   path([[x-d*u,y+k*u],[x+d*u,y+k*u]],'#617070',1,'4 8')
 }
 for(let p of zone.props.filter(p=>p.asset.endsWith('.street')||p.asset.endsWith('.paving'))){
   group(x+p.pos[0]*u,y-p.pos[2]*u,p.yaw);rect(-17,-17,34,34,'#819194');end()
 }
 for(let c of zone.colliders){
   let [a,b,d]=c.half;group(x+c.pos[0]*u,y-c.pos[2]*u,c.yaw)
   rect(-a*u,-d*u,a*2*u,d*2*u,b>6?'#e5dcc7':'#b2bdb6',1,ink,1.6);end()
 }
 for(let r of [237,247])dot(x,y,r*u,'none',gold,2)
 dot(x,y,242*u,'none',ink,24);dot(x,y,242*u,'none',gold,3,'17 14')
 let names=[],colors=['#bbecfa','#e9c0ef','#ffa778','#d9e771']
 for(let p of zone.entities.filter(p=>p.type==='node'||p.def.startsWith('node.'))){
   let [a,,b]=p.pos,k=names.indexOf(p.def)
   if(k===-1)k=names.push(p.def)-1
   const A=Math.atan2(b,a)/rad
   path([polar(220,A),polar(237,A)],white,6,'5 7')
   badge(x+a*u,y-b*u,String.fromCharCode(65+k),colors[k],21)
 }
 for(let [k,a] of q.angles.entries()){
   group(...polar(268,a),90-a)
   rect(-102,-52,204,104,'#17323a',4,tone,3)
   for(let t=-86;t<85;t+=28)rect(t,-40,21,58,tone,2)
   path([[-94,31],[94,31]],gold,5)
   path([[0,32],[0,73]],gold,9)
   badge(0,0,k+1,gold,26);end()
 }
 // Service and passenger markers remain anchored to the live square.
 for(let p of zone.entities.slice(0,5))dot(x+p.pos[0]*u,y-p.pos[2]*u,7,gold,ink,2)
 for(let [a,b,l] of [[-34,60,'P'],[0,-114,'K'],[0,0,'S'],[0,50,'V']])badge(x+a*u,y-b*u,l,white,21)
 for(let [a,b,l] of [[125,80,'EAST'],[-125,80,'WEST']]){
   rect(x+a*u-59,y-b*u-20,118,40,ink,8);txt(x+a*u,y-b*u+8,l,21,dim,700,'middle',2)
 }
 txt(151,280,'N',34,white,700,'middle');path([[151,380],[151,309],[135,336],[151,309],[167,336]],white,5)
 rect(104,1840,345,73,ink,6);path([[128,1880],[128,1868],[412,1868],[412,1880]],white,5);txt(270,1902,'100 m',22,white,600,'middle')
 const l=1872
 txt(l,260,'EXISTING   /   PUBLIC CORE',26,tone,700,'start',2)
 for(let [k,[c,v]] of [['S','Square  •  five service desks'],['P','Passenger shuttle'],['V','Personal ship parking'],['K','Council citadel']].entries()){
   let yy=333+k*63;badge(l+20,yy,c,white,21);txt(l+65,yy+9,v,28)
 }
 txt(l,644,'GATHERING   /   16 NODES',26,tone,700,'start',2)
 names.forEach((name,k)=>{
   badge(l+21,718+63*k,String.fromCharCode(65+k),colors[k],21)
   txt(l+65,728+63*k,name.replace('node.','').replace('ore.','').toUpperCase()+'    ×  4',26)
 })
 txt(l,1020,'PROPOSED   /   WORKS',26,tone,700,'start',2)
 q.shops.forEach((name,k)=>{
   let a=q.angles[k]*rad
   badge(l+22,1096+k*99,k+1)
   txt(l+67,1107+k*99,name,32,white,700)
   txt(l+67,1143+k*99,'E '+round(268*cos(a))+'     N '+round(268*sin(a))+'     /     '+['Intake','Refinery','Factory','Cargo lift'][k],24,dim)
 })
 path([[l,1490],[2494,1490]],grid,2)
 txt(l,1560,'HAUL LOOP   /   242 m RADIUS',25,gold,700)
 txt(l,1623,'10 m reserved for two-way traffic.',29)
 txt(l,1668,'Short dotted lines mark cart links.',29)
 txt(l,1713,'Keep heavy freight outside the wall.',29)
 txt(l,1805,'Outer rim marks the 290 m level zone.',26,dim)
 txt(l,1850,'Pale shapes trace capital collisions.',26,dim)
 txt(l,1895,'Survey all gates and lift clearances.',26,dim)
 await save('capital')
}
async function works(){
 begin(q.city+'   /   Works','03   /   PRODUCTION FLOORS',q.focus,1940)
 for(let [j,steps] of q.flow.entries()){
   const y=217+525*j
   group(78,y)
   // 72 by 36 m concept envelope at 12 px per metre plus roadside.
   rect(0,0,864,432,'#243741',5,tone,4)
   rect(0,432,864,51,'#46525a')
   path([[0,459],[864,459]],gold,3,'16 12')
   path([[18,42],[846,42]],tone,21)
   txt(432,49,'STAFF    /    PROTECTED WALK',18,ink,700,'middle',4)
   for(let k=0;k<4;k++){
     let x=127+k*203
     rect(x-90,77,180,203,'#12232c',6,grid,2)
     if((j===1||i===2)&&k<3){
       for(let a of [-1,1])for(let b of [-1,1]){
         dot(x+a*40,175+b*43,34,tone,ink,4);dot(x+a*40,175+b*43,21,'#415c60',ink,2)
       }
       path([[x-40,133],[x+40,133],[x+40,218],[x-40,218]],gold,6)
     }else{
       for(let a=0;a<3;a++)for(let b=0;b<5;b++)rect(x-76+a*52,92+b*34,45,27,a===1?tone:'#a9b9b8',2,ink,2)
     }
     badge(x,175,k+1,gold,23)
     if(k<3)path([[x+82,174],[x+120,174],[x+109,162],[x+120,174],[x+109,186]],gold,5)
   }
   path([[127,425],[127,330],[736,330],[736,425]],gold,12)
   for(let x of [127,736])rect(x-49,402,98,31,gold)
   txt(127,425,'IN',21,ink,800,'middle');txt(736,425,'OUT',21,ink,800,'middle')
   txt(432,387,'CART AISLE    /    6 m',22,white,700,'middle',2);end()
   let l=1020
   txt(l,y+44,'0'+(j+1)+'    /    '+['GATHERING','REFINERY','FACTORY'][j],26,tone,700,'start',3)
   txt(l,y+119,q.shops[j],56,white,700)
   for(let [k,n] of steps.entries()){
     badge(l+24,y+203+k*70,k+1,gold,22);txt(l+72,y+213+k*70,n,31)
   }
   // Dock and receiving details shared down the right column.
   if(j===0){
     txt(1700,y+44,'04    /    CARGO TRANSFER',26,tone,700,'start',3)
     txt(1700,y+119,q.shops[3],56,white,700)
     group(1700,y+172)
     rect(0,0,820,297,'#233943',6,tone,3)
     for(let k=0;k<3;k++){
       rect(22+k*177,24,159,166,grid,5);txt(101+k*177,117,['Check','Hold','Ready'][k],26,white,700,'middle')
     }
     rect(569,24,228,247,ink,10,tone,3);dot(683,148,93,'none',tone,3)
     txt(683,157,'Lift',32,tone,700,'middle')
     path([[50,296],[50,239],[598,239],[581,222],[598,239],[581,256]],gold,7)
     end()
   }else{
     const notes=j===1?['ROAD TO ORBIT','1   Match the lot, seal and faction.','2   Quarantine disputed receipts.','3   Book the origin pier before release.','4   Raise one secured transfer at a time.','Keep the passenger pad independent.']:['BLOCKOUT KEY','Each floor occupies 72 × 36 m.','The protected walk faces outward.','Both doors open toward the haul loop.','The lift inset shows sequence only.','Confirm clearances with loaded carts.']
     notes.forEach((v,k)=>txt(1700,y+53+72*k,v,k?30:26,k?white:tone,k?500:700))
   }
   path([[78,y+502],[2522,y+502]],grid,2)
 }
 txt(78,1860,'LOCAL PLANS    /    Inbound at left    •    Loaded carts leave at right    •    Each line represents one work area. Check recipes separately.',28,dim)
 await save('floors')
}
async function region(){
 const w=660,vals=new Float32Array(w*w),out=Buffer.alloc(w*w*3),fn=field(i,seed),pal=q.land.map(rgb)
 const at=(x,y)=>{let r=hypot(x,y),a=r/1500;return fn([x/(r||1)*sin(a),cos(a),y/(r||1)*sin(a)])}
 for(let y=0;y<w;y++)for(let x=0;x<w;x++)vals[y*w+x]=at((x-330)*3,(330-y)*3)
 for(let j=0;j<w*w;j++){
   let h=vals[j],k=max(0,min(2.99,(h+14)/[45,40,28][i])),m=floor(k)
   let col=blend(pal[m],pal[m+1],k-m)
   let lum=max(.6,min(1.34,1+((vals[j+1]??h)-(vals[j-1]??h)+(vals[j+w]??h)-(vals[j-w]??h))*.12))
   if(h>1&&h%10<.85)lum*=.73
   if(i!==1&&h< -1.24)col=blend([14,43,68],[64,175,183],(h+14)/13)
   for(let b=0;b<3;b++)out[j*3+b]=min(255,round(col[b]*lum))
 }
 const input=await sharp(out,{raw:{width:w,height:w,channels:3}}).resize(1716,1716).png().toBuffer()
 begin(q.city+'   /   Approaches','04   /   LOCAL TRANSPORT','Proposed collection routes    •    Survey before construction',1970)
 s=s.slice(s.indexOf('/>')+2)
 const xy=([a,b])=>[926+a*13/15,1058-b*13/15]
 for(let n=-800;n<=800;n+=200){
   path([xy([n,-990]),xy([n,990])],'#ffffff64',1.4,'6 9')
   path([xy([-990,n]),xy([990,n])],'#ffffff64',1.4,'6 9')
 }
 dot(926,1058,210,ink,gold,6)
 dot(926,1058,161,'none',grid,4)
 txt(926,1044,q.city,40,white,700,'middle')
 txt(926,1100,'HAUL LOOP',21,tone,700,'middle',3)
 q.angles.forEach((a,k)=>badge(...xy([268*cos(a*rad),268*sin(a*rad)]),k+1,tone,24))
 txt(1845,261,'FIELD STUDIES    /    +Z NORTH',26,tone,700,'start',2)
 for(let [k,[name,job,pts]] of q.routes.entries()){
   let line=pts.map(xy),[x,y]=line.at(-1),[a,b]=pts.at(-1)
   let dist=0
   for(let n=1;n<pts.length;n++)dist+=hypot(pts[n][0]-pts[n-1][0],pts[n][1]-pts[n-1][1])
   path(line,ink,16);path(line,gold,7,'16 9')
   for(let p of line.slice(1,-1))dot(...p,8,ink,gold,3)
   let label=String.fromCharCode(65+k)
   badge(x,y,label,gold,33)
   let yy=350+242*k
   badge(1873,yy,label,gold,28);txt(1924,yy+12,name,38,white,700)
   txt(1924,yy+66,job,29,tone)
   txt(1924,yy+114,'E '+a+'    N '+b+'    /    '+round(dist)+' m approach',25,white)
   txt(1924,yy+156,'Model height   '+at(a,b).toFixed(1)+' m above datum',24,dim)
 }
 path([[1845,1307],[2528,1307]],grid,2)
 txt(1845,1380,'RING INTERCHANGES',25,tone,700,'start',2)
 q.shops.forEach((n,k)=>{badge(1870,1445+k*65,k+1,tone,22);txt(1924,1456+k*65,n,30)})
 txt(1845,1746,'Approach lengths follow plan bends.',27,white)
 txt(1845,1791,'Transfers and slopes add travel time.',27,white)
 txt(1845,1865,'200 m grid    /    10 m contour bands',26,dim)
 rect(111,244,92,85,ink,7);txt(157,301,'N ↑',30,white,700,'middle')
 await save('region',{input,left:68,top:200})
}
async function run(){
 for([i,q] of data.entries()){
   zone=require('../../../server/data/'+q.key+'/zones/capital.json')
   seed=require('../../../server/data/'+q.key+'/planets.json').planets[0].seed
   tone=q.tone
   await city();await works();await region();await globe()
   console.log(q.key)
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
