// From this directory run node draw.cjs with Sharp on NODE_PATH.
const sharp=require('sharp')
const assert=require('node:assert/strict')
process.argv.push('--crossings')
const {check,sites,find,routes,dist}=require('../approaches/check.cjs')
const {sin,cos,abs,round,min,max,hypot,floor,PI}=Math
const dark='#0a202b',ivory='#fff6de',gold='#ffd277',blue='#84e7eb',grey='#a4bcc6'
const W=1800,H=1260
const palette={Y0:[192,175,147],Y1:[171,93,58],Y2:[183,116,71],Z0:[65,97,68],Z1:[101,120,80],Z2:[143,142,76]}
function verify(id,site,roads){
 assert.equal(find(id).owner,null)
 assert.equal(find(id).type,'front')
 const vehicles=roads.filter(r=>r.width>3&&!r.key.startsWith('lane'))
 assert.equal(vehicles.length,2)
 const [west,east]=vehicles
 assert.deepEqual(west.points.at(-1),east.points.at(-1))
 const path=west.points.concat(east.points.slice(0,-1).reverse())
 for(const [i,p] of path.entries()){
  if(i)assert(p[0]>path[i-1][0])
 }
 for(const {points,width} of roads){
  for(let i=1;i<points.length;i++){
   const [x,y,h]=points[i-1],[a,b,c]=points[i]
   assert(abs(c-h)/hypot(x-a,y-b)<(width>3 ? .12 : .4),id+' grade')
  }
 }
 for(const [x,y] of site.bays)assert(abs(dist(x,y,path)-6)<1,id+' bay')
 return path
}
async function draw(id,site){
 const roads=routes(id),path=verify(id,site,roads),n=find(id)
 const k=W/site.span,X=x=>900+x*k,Y=y=>630-y*k
 let seed=id.charCodeAt(0)*33+Number(id[1])
 const rand=()=> (seed=seed*16807%2147483647)/2147483647
 const noise=Array.from({length:65536},()=>rand()-.5)
 function f(x,y,r){
  const i=floor(x/r),j=floor(y/r),a=x/r-i,b=y/r-j
  const v=(i,j)=>noise[(i&255)+256*(j&255)]
  return (v(i,j)*(1-a)+v(i+1,j)*a)*(1-b)+(v(i,j+1)*(1-a)+v(i+1,j+1)*a)*b
 }
 const land=palette[id],raw=Buffer.alloc(W*H*3),prev=new Float32Array(W)
 const wet=(x,y,t)=>id==='Z1'?abs(x)<137+9*sin(y*.067)+t*16:
   id==='Z2'&&(abs(y+86-19*sin(x*.05))<15+t*13||abs(x-51*sin(y*.044)+23)<12+t*17||abs(y-86-24*cos(x*.03))<13+t*12)
 for(let j=0;j<H;j++){
  let last=0
  for(let i=0;i<W;i++){
   const x=(i-900)/k,y=(630-j)/k
   const t=f(i,j,184)+.5*f(i,j,64)+.23*f(i,j,21)+.14*f(i,j,6)+.06*f(i,j,2)
   const water=wet(x,y,t)
   let z=t*16+sin(y*.08+x*.035)*2
   if(id==='Y0')z+=floor(min(7,abs(y+12*sin(x*.04))/14))*2
   if(id==='Y1')z+=floor(min(6,max(0,abs(x+10*sin(y*.06))-80)/9))*2
   if(id==='Y2')z+=floor(min(5,max(0,abs(x+18*sin(y*.05))-64)/12))*1.5
   let lum=1+min(.29,max(-.34,(2*z-prev[i]-last)*.1))+t*.23
   prev[i]=last=z
   if(abs(z-round(z/2)*2)<.055)lum*=.77
   let col=land
   if(id==='Y0'){
    const face=abs(y+10*sin(x*.038))-t*4
    if(face<12)col=[147,124,100]
    else if(face<19||face>67&&face<78||face>96&&face<108)
      col=y>0?[224,213,186]:[115,100,91]
   }
   if(id==='Y1'||id==='Y2'){
    const edge=abs(x+9*sin(y*.065)+t*21)
    if(edge<78)col=[197,145,99]
    else if(edge<125)col=(floor(edge/10)%2)?[129,66,44]:[104,50,34]
    else if(edge<135)col=[222,153,93]
   }
   if(id==='Y2'&&y< -86+18*cos(x*.05)+24*t&&abs(x)<86+t*37)col=[214,177,131]
   if(water){
    col=id==='Z1'&&abs(x)>72+sin(y*.05)*27+t*31?[85,130,118]:[46,112,133]
    lum=.95+t*.25
   }
   for(let c=0;c<3;c++)raw[(j*W+i)*3+c]=min(255,col[c]*lum)
  }
 }
 let svg='<svg xmlns="http://www.w3.org/2000/svg" width="2400" height="1840" font-family="Segoe UI,sans-serif">'
 const rect=(x,y,w,h,c,r=0)=>svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
 const txt=(x,y,t,size=23,c=ivory,anchor='start')=>svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+size+'" font-weight="600" text-anchor="'+anchor+'">'+t+'</text>'
 const dot=(x,y,r,c)=>svg+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>'
 const poly=(pts,w,c,dash='none',fill='none')=>svg+='<polyline points="'+pts.map(p=>p.join(',')).join(' ')+'" fill="'+fill+'" stroke="'+c+'" stroke-width="'+w+'" stroke-dasharray="'+dash+'" stroke-linejoin="round"/>'
 const line=(pts,w,c,dash)=>poly(pts.map(([a,b])=>[X(a),Y(b)]),w,c,dash)
 function tag(x,y,t,color=ivory){
  const w=t.length*14+32
  x=min(W-w/2-12,max(w/2+12,x));y=min(H-30,max(30,y))
  rect(x-w/2,y-21,w,42,dark,7);txt(x,y+8,t,23,color,'middle')
 }
 svg+='<g transform="translate(0 150)"><clipPath id="map"><rect width="1800" height="1260"/></clipPath><g clip-path="url(#map)">'
 for(let j=0;j<3500;j++){
  const a=rand()*W,b=rand()*H,x=(a-900)/k,y=(630-b)/k
  if((wet(x,y,f(a,b,184))&&!(id==='Z1'&&abs(x)>77))||roads.some(r=>dist(x,y,r.points)<r.width/2+5))continue
  const r=rand()*14+4
  if(id==='Z0'||(id==='Z1'&&abs(x)>160)){
   dot(a+6,b+9,r,'#172b29');dot(a,b,r,'#1b3c2f');dot(a-2,b-4,r*.63,'#497452')
  }else if(id==='Z2'||id==='Z1'){
   poly([[a-6,b-9],[a,b+4],[a+2,b-13]],3,'#d8c883')
  }else if(rand()<.4){
   poly([[a-r,b],[a,b-r*.7],[a+r,b],[a,b+r*.6],[a-r,b]],1,'#43383077','#36282155')
   poly([[a-r,b],[a,b-r*.7],[a+r,b]],2,'#eed6a289','#edd0b05c')
  }
 }
 for(let i=-5;i<=5;i++){
  line([[50*i,-180],[50*i,180]],1.5,'#ffffff55')
  line([[-250,50*i],[250,50*i]],1.5,'#ffffff55')
 }
 const feature=(type)=>site.features.filter(([t])=>t===type).map(p=>p.slice(1))
 if(id==='Y1'){
  line([[-127,-6],[128,-6]],k*18,'#38241fc0')
  for(const x of [-75,0,75])line([[x,-16],[x,10]],k*8,'#352d27')
 }
 for(const pts of feature('wash')){line(pts,22*k,'#a26647');line(pts,16*k,'#d7a674')}
 for(const pts of feature('stream')){line(pts,12*k,dark);line(pts,9*k,'#4ca2b8')}
 for(const pts of feature('levee')){line(pts,22*k,'#776c52');line(pts,17*k,'#c2ad7b')}
 for(const pts of feature('pipe'))line(pts,5*k,dark)
 if(id==='Z1'){
  rect(X(-77),Y(82),154*k,90*k,dark,9)
  rect(X(-75),Y(80),150*k,86*k,'#998f79',6)
  for(let i=-70;i<=70;i+=10)line([[i,0],[i,80]],2,'#c4bba3')
 }
 for(const [, ...pts] of site.features.filter(([t])=>['causeway','truss','logs'].includes(t))){
  line(pts,k*18,dark);line(pts,k*16,gold);line(pts,k*15,'#485057')
 }
 for(const [x,y,w,h,angle] of site.bays){
  svg+='<g transform="translate('+X(x)+' '+Y(y)+') rotate('+(-angle)+')">'
  rect(-w*k/2,-h*k/2,w*k,h*k,gold,3);rect(-w*k/2+3,-h*k/2+3,w*k-6,h*k-6,'#af8560')
  svg+='</g>'
 }
 for(const {points,width} of roads.filter(r=>r.width>3)){
  line(points,width*k+7,dark);line(points,width*k+3,ivory)
 }
 for(const {points,width} of roads.filter(r=>r.width>3)){
  line(points,width*k,width===12?'#626866':'#ac855c')
  line(points,3,width===12?gold:ivory,'23 19')
 }
 for(const kind of ['walk','gallery','stairs'])for(const pts of feature(kind)){
  line(pts,k*5,dark);line(pts,k*4,'#b99056');line(pts,k*4,ivory,'3 8')
 }
 for(const {points,width} of roads.filter(r=>r.width<3)){
  line(points,k*width+5,dark);line(points,k*width,blue);line(points,3,dark,'6 10')
 }
 site.pads.forEach(([name,east,north,w,h],i)=>{
  const x=X(east),y=Y(north),a=k*w,b=k*h
  rect(x-a/2+6,y-b/2+8,a,b,'#12202d99',4)
  rect(x-a/2,y-b/2,a,b,dark,4)
  rect(x-a/2+4,y-b/2+4,a-8,b-8,ivory,3)
  for(let u=10;u<a-6;u+=12)rect(x-a/2+u,y-b/2+4,3,b-8,'#929d97')
  rect(x-a*.45,y+b*.26,a*.9,7,'#bb7031')
  dot(x,y,21,dark);txt(x,y+8,i+1,24,ivory,'middle')
 })
 for(const r of roads.filter(r=>!r.key.startsWith('lane'))){
  const [x,y]=r.points[0]
  tag(X(x),Y(y),r.key+'  '+find(r.key).name,r.width<3?blue:gold)
 }
 const labels={
  Y0:[[-54,72,'WEST GALLERY'],[63,63,'EAST GALLERY']],
  Y1:[[0,24,'TRUSS  +32 m'],[-21,-130,'SALVAGE FLOOR']],
  Y2:[[34,-105,'SALT PAN'],[-66,86,'CUT BANK']],
  Z0:[[0,-16,'CULVERT'],[45,-84,'FERN TRAIL']],
  Z1:[[26,101,'FREIGHT DECK'],[-25,-62,'LOW WALK']],
  Z2:[[-61,-90,'SLUICE WALK'],[67,49,'TIDAL CHANNEL']]
 }
 for(const [x,y,t] of labels[id])tag(X(x),Y(y),t,ivory)
 site.looks.forEach(([a,b],i)=>{
  dot(X(a),Y(b),26,dark);dot(X(a),Y(b),21,gold)
  txt(X(a),Y(b)+9,'AB'[i],25,dark,'middle')
 })
 svg+='</g></g>'
 txt(32,52,'SUNWARD DIVIDE     /     NEUTRAL CROSSING     •     '+id,25,blue)
 txt(31,122,n.name,63)
 txt(1750,111,site.cue,31,ivory,'end')
 rect(1800,150,4,H,gold)
 const row=(y,t,v='',c=ivory)=>{txt(1845,y,t,25,c);txt(2350,y,v,24,blue,'end')}
 row(58,'NORTH   ↑',site.span+' × '+round(site.span*.7)+' m')
 row(115,abs(n.lat)+'° '+(n.lat<0?'S':'N'),abs(n.lon)+'° '+(n.lon<0?'W':'E'))
 row(202,'FOOTPRINTS','W × D   /   m',gold)
 site.pads.forEach(([name,x,y,w,h],i)=>row(270+i*61,(i+1)+'   '+name,w+' × '+h))
 row(800,'MOVEMENT','CLEAR WIDTH',gold)
 row(862,site.bays.length?'Truck track':'Highway',site.bays.length?'7 m':'12 m')
 row(920,site.bays.length?'Gold pullouts':'Freight lanes',site.bays.length?'5 m extra':'2 × 6 m')
 row(978,'Cyan footpath','2.5 m')
 row(1060,'CAMERAS','CONCEPT ART',gold)
 row(1119,'A   Road approach','B   On foot')
 row(1220,'Grid interval','50 m')
 for(let i=0;i<4;i++)rect(1846+i*k*12.5,1270,k*12.5,13,i%2?gold:ivory)
 row(1365,'PROPOSED','LOCAL METRES',gold)
 txt(34,1482,'WEST → EAST    /    ROAD PROFILE',28,gold)
 txt(1755,1482,site.key,26,ivory,'end')
 const high=max(...path.map(p=>p[2]))+4
 const px=x=>70+(x/site.span+.5)*1650,py=h=>1750-h*205/high
 const deck=path.map(([x,,h])=>[px(x),py(h)])
 const ground=site.bays.length&&id!=='Z0'?deck:site.base.map(([x,h])=>[px(x),py(h)])
 poly([[70,1750],...ground,[1720,1750]],2,'#846e54','#544738')
 for(let h=0;h<high;h+=high>25?10:5){
  poly([[70,py(h)],[1720,py(h)]],1,'#91a9bb88','10 8')
  txt(52,py(h)+6,h,18,grey,'end')
 }
 if(id==='Y1')for(const x of [-75,0,75])poly([[px(x-30),py(32)],[px(x),py(0)],[px(x+30),py(32)]],11,grey)
 if(id==='Y0')for(const x of [-55,49])poly([[px(x-5),py(14)],[px(x+5),py(14)]],12,blue)
 if(id==='Z1')for(let x=-120;x<=120;x+=30)poly([[px(x),py(7)],[px(x),py(0)]],7,grey)
 poly(deck,6,gold)
 for(const [x,y] of deck)dot(x,y,7,gold)
 for(let i=-2;i<=2;i++)txt(px(i*site.span/4),1786,i*site.span/4,20,ivory,'middle')
 txt(886,1822,'Easting (m)    •    Vertical scale exaggerated    •    Gold line follows road height at each bend',20,grey,'middle')
 row(1540,'ZERO HEIGHT','LOCAL DATUM',gold)
 row(1600,site.datum)
 row(1690,'ROUTE ENDS','ATLAS LINKS',gold)
 row(1756,Object.keys(site.links).join('   /   '))
 await sharp({create:{width:2400,height:1840,channels:3,background:dark}})
  .composite([{input:raw,raw:{width:W,height:H,channels:3},top:150,left:0},{input:Buffer.from(svg+'</svg>')}])
  .webp({quality:92}).toFile(id+'-plan.webp')
}
async function main(){
 check()
 for(const [id,s] of Object.entries(sites))await draw(id,s)
}
main().catch(e=>{console.error(e);process.exitCode=1})
