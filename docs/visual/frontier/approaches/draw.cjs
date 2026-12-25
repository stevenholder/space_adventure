// Run from this folder with Sharp on the Node module path.
const sharp=require('sharp')
const {check,sites,find,routes,dist,folder}=require('./check.cjs')
const {floor,sin,cos,abs,min,max,round,hypot}=Math
const ink='#0b212b',paper='#fff6df',gold='#ffce73',cyan='#81e7f4'
const palettes={ice:[189,211,220],meadow:[178,150,89],lake:[164,137,82],forest:[100,128,77],quarry:[162,120,85],rust:[174,97,60],scree:[150,131,108]}
const W=1800,H=1260
async function draw(id,site){
 const n=find(id),name=n.name||site.name,roads=routes(id)
 const k=W/site.span,X=x=>900+k*x,Y=y=>630-k*y
 let seed=1234+Object.keys(sites).indexOf(id)*17
 const rand=()=> (seed=seed*16807%2147483647)/2147483647
 const noiseValues=Array.from({length:65536},()=>rand()-.5)
 function noise(x,y,scale){
   x/=scale;y/=scale
   let a=floor(x),b=floor(y),u=x-a,v=y-b
   const at=(i,j)=>noiseValues[(i&255)+256*(j&255)]
   return (at(a,b)*(1-u)+at(a+1,b)*u)*(1-v)+(at(a,b+1)*(1-u)+at(a+1,b+1)*u)*v
 }
 const raw=Buffer.alloc(W*H*3),prev=new Float64Array(W)
 const cold=site.terrain==='ice',red=['rust','quarry','scree'].includes(site.terrain)
 function water(x,y){
   if(id==='C7')return y< -21+1.5*sin(x*.18)
   if(id==='C9')return y< -52+4*cos(x*.09)
   if(id==='A10')return x> -33&&y< -41+2*cos(x*.15)
   if(id==='A7')return y< -18+2*sin(x*.31)
   if(id==='C10')return x>67+6*sin(y*.11)&&abs(y-(7+(x-72)*.18))>10
   if(['C3','A3','C4'].includes(id))return y< -69+3*sin(x*.06)
   if(id==='A2')return y>60+max(0,abs(x)-100)*1.2
   if(id==='C1')return x>104+sin(y*.06)*6&&y< -62
   if(id==='A4')return y< -108+5*sin(x*.07)
   return false
 }
 for(let j=0;j<H;j++){
   let last=0
   for(let i=0;i<W;i++){
     const x=(i-900)/k,y=(630-j)/k
     const f=noise(i,j,138)+.48*noise(i,j,61)+.25*noise(i,j,21)+.16*noise(i,j,8)+.09*noise(i,j,3)+.06*noise(i,j,1)
     const slope=(x*.34+y)*k/137+f*1.7
     let z=sin(slope)*2+f*10+3*cos(slope*1.9)
     let light=1+max(-.36,min(.35,(2*z-prev[i]-last)*.16))+f*.19
     prev[i]=last=z
     if(abs(z-round(z/2)*2)<.06)light*=.78
     let base=palettes[site.terrain]
     if(water(x,y))base=[40,119+f*44,142]
     else if(f>.32)base=cold?[148,175,191]:red?[176,140,106]:[143,145,102]
     for(let c=0;c<3;c++)raw[(j*W+i)*3+c]=min(255,base[c]*light)
   }
 }
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="2380" height="1480" font-family="Segoe UI,sans-serif">'
 const rect=(x,y,w,h,c,r=0)=>s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
 const text=(x,y,t,size,c=paper,a='start')=>s+='<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="650" text-anchor="'+a+'" fill="'+c+'">'+t+'</text>'
 const circle=(x,y,r,c)=>s+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>'
 const line=(pts,w,c,dash='none')=>s+='<polyline points="'+pts.map(([x,y])=>round(X(x))+','+round(Y(y))).join(' ')+'" stroke-width="'+w+'" fill="none" stroke="'+c+'" stroke-dasharray="'+dash+'" stroke-linejoin="round" stroke-linecap="round"/>'
 const tag=(x,y,t,c=paper,size=24)=>{
   const w=t.length*size*.59+26
   rect(x-w/2,y-20,w,40,ink,6);text(x,y+8,t,size,c,'middle')
 }
 s+='<g transform="translate(0 160)"><clipPath id="map"><rect width="1800" height="1260"/></clipPath><g clip-path="url(#map)">'
 for(let j=0;j<2100;j++){
   const i=rand()*W,b=rand()*H,x=(i-900)/k,y=(630-b)/k
   if(water(x,y)||site.pads.some(([,a,c,w,h])=>abs(x-a)<w/2+4&&abs(y-c)<h/2+4)||
      roads.some(r=>dist(x,y,r.points)<r.width/2+3)||site.walls&&abs(x)<56&&abs(y)<43)continue
   const r=3+rand()*15
   if(!cold&&!red&&noise(i,b,130)>.11){
     circle(i+r*.45,b+r*.52,r,'#26392f');circle(i,b,r,'#324f3e');circle(i-r*.2,b-r*.3,r*.66,'#607956')
   }else if(rand()>.58){
     s+='<path transform="translate('+i+' '+b+') scale('+r/10+')" d="M-9 -2L4 -8 13 -2 6 7 -7 6Z" fill="'+(red?'#764f3b':'#676b67')+'"/><path transform="translate('+i+' '+b+') scale('+r/10+')" d="M-9 -2L4 -8 6 0 -7 6Z" fill="'+(cold?'#f1f7f9':red?'#bf9271':'#b5ad99')+'"/>'
   }
 }
 const grid=site.span>=200?25:10
 for(let i=-16;i<=16;i++){
   line([[grid*i,-200],[grid*i,200]],1.4,'#ffffff50')
   line([[-200,grid*i],[200,grid*i]],1.4,'#ffffff50')
 }
 if(['C6','L5','L9','C10','checkpoint-08'].includes(id)){
   const w=id==='C10'||id==='L9'?102:id==='checkpoint-08'?68:131
   const h=id==='C10'||id==='L9'?74:id==='checkpoint-08'?55:108
   rect(X(-w/2),Y(h/2),w*k,h*k,'#918a7b',14)
   for(let t=-w/2+5;t<w/2;t+=5)rect(X(t),Y(h/2),1,h*k,'#47433c66')
   for(let t=-h/2+5;t<h/2;t+=5)rect(X(-w/2),Y(t),w*k,1,'#47433c66')
 }
 if(id==='C2'){
   const creek=[[160,-25],[118,-40],[101,-69],[81,-87],[61,-112]]
   line(creek,35,'#555d4f');line(creek,24,'#4697b1');line(creek,3,'#a2ddd9')
   line([[72,-87],[88,-101]],56,ink)
 }
 if(id==='L1'){
   for(let j=0;j<3;j++)line([[-132,98+j*7],[-37,96+j*7],[84,83+j*7],[145,52+j*9]],18,'#775039')
 }
 if(site.walls){
   const j=site.walls.indexOf(null)
   for(let path of [site.walls.slice(0,j),site.walls.slice(j+1)]){
     line(path,k*3,ink);line(path,k*2.3,'#9c9a92');line(path,k*1.6,'#e1d7bd','13 6')
     for(let p of [path[0],path.at(-1)])circle(X(p[0]),Y(p[1]),10,gold)
   }
 }
 if(['A3','C3','C4'].includes(id)){
   line([[-118,-66],[112,-66]],17,'#36464d')
   for(const x of [-90,-63,5,86]){
     line([[x,-66],[x,-94]],40,'#29383e')
     line([[x,-66],[x,-94]],34,'#cfac79','6 3')
   }
   if(id==='C4')line([[59,-63],[59,-93]],104,'#959896')
 }
 if(id==='A2'){
   line([[-98,60],[102,60]],30,ink)
   line([[-98,60],[102,60]],23,'#c5b69e','34 3')
   line([[72,61],[72,29],[109,29],[160,12]],59,'#509cb5')
   line([[72,61],[72,29],[109,29],[160,12]],32,'#ace4ea','8 9')
 }
 if(folder==='../posts'){
   if(id==='C7'||id==='A10')for(let i=0;i<460;i++){
     const x=rand()*site.span-site.span/2,y=-(id==='C7'?20:41)+3*rand()
     if(!water(x,y))continue
     line([[x,y],[x+.4,y+1.3]],4,'#b8b17a')
   }
   if(id==='L8'||id==='C8'||id==='A8')for(let i=0;i<3;i++){
     const path=[[-45,35+i*2],[-15,32+i*2],[11,32+i*2],[44,35+i*2]]
     line(path,32,red?'#683c2a':'#50616d')
     line(path,16,red?'#b68b66':'#bbc8c5')
   }
 }
 for(let r of roads.filter(r=>r.width>3)){
   line(r.points,k*r.width+9,'#534736')
   line(r.points,k*r.width+4,'#ded0ad')
 }
 for(let {points,width} of roads.filter(r=>r.width>3))line(points,k*width,width>=10?'#676861':'#ae8d68')
 for(let {points,width} of roads){
   if(width<3){line(points,width*k+3,ink);line(points,width*k,'#ffe3ab');line(points,4,ink,'7 11')}
   else line(points,3,width>=10?gold:paper,'24 18')
 }
 for(const [kind,...pts] of site.details||[]){
   if(kind==='row')continue
   const [width,color]={
     lift:[2,'#f0b754'],gate:[3,'#ffcf64'],wall:[2,'#dbd2bd'],
     belt:[5,'#e2944d'],ditch:[4,'#87c5b8'],trench:[4,'#80adc4'],steps:[4,'#d8e8ea'],
     slip:[7,'#dbb27e'],walk:[4,'#9be6da'],pit:[4,'#ec997b'],berm:[8,'#b07651'],
     ramp:[9,'#d9c190'],fence:[1,'#fae88b']
   }[kind]
   line(pts,k*width+5,ink)
   line(pts,k*width,color)
   line(pts,k*width*.68,kind==='berm'?'#e0ab7f':ink)
   line(pts,3,color,kind==='steps'?'3 6':'11 6')
 }
 if(id==='L5'||id==='mine-10')line(site.pads.slice(0,2).map(p=>p.slice(1,3)),k*2.5,ink)
 for(let i=0;i<site.pads.length;i++){
   const [label,a,b,w,h]=site.pads[i],x=X(a),y=Y(b),u=w*k,v=h*k
   let field=/plots|Market|Drums|Terraces|houses|slabs|Grazing|Reeds|Grove|Staging|Freight|Bales/.test(label)
   let tint=/Fibre plots|Bales/.test(label)?'#9f76bb':/Grazing|Grove|Reeds/.test(label)?'#788f55':red?'#c36b48':'#6d91a7'
   if(site.details)tint=id[0]==='A'?'#37896b':red?'#bd5030':'#3865b0'
   if(!/fin|Boulder|cut|Ridge|Tailings|Grove|Grazing|Reeds|Pool/.test(label))rect(x-u/2+6,y-v/2+8,u,v,'#1d221ca8',4)
   if(/fin|Boulder|cut|Ridge|Tailings|Grove|Grazing|Reeds|Pool/.test(label)){
     const col=/Pool/.test(label)?'#468c9f':/Grove|Grazing|Reeds/.test(label)?'#808753':'#676765'
     s+='<g transform="translate('+x+' '+y+') scale('+u/100+' '+v/100+')">'
     s+='<rect x="-51" y="-51" width="108" height="109" fill="#958e7155"/>'
     s+='<path d="M-49 17 L-37 -15 -18 -42 20 -50 47 -35 49 6 26 40 -17 50 -46 41Z" fill="'+col+'" stroke="#27353c" stroke-width="1.3"/>'
     s+='<path d="M-49 17 L-37 -15 -18 -42 20 -50 47 -35 19 -29 -8 8 -36 24Z" fill="#f1e9dc55"/>'
     s+='<path d="M-17 50L31 -29 17 4 26 40Z" fill="#1f2f3933"/></g>'
     if(label==='Grove')for(let j=0;j<45;j++)circle(x+(rand()-.5)*u*.84,y+(rand()-.5)*v*.85,11,'#314f3b')
   }else if(/Tank|Radome/.test(label)){
     s+='<ellipse cx="'+x+'" cy="'+y+'" rx="'+u/2+'" ry="'+v/2+'" fill="'+(label==='Pool'?'#4e9aa5':'#dedcc9')+'" stroke="'+ink+'" stroke-width="4"/>'
   }else if(field){
     rect(x-u/2,y-v/2,u,v,'#514c41',4)
     const nx=/houses|Terraces/.test(label)?6:4,ny=/houses|Terraces/.test(label)?2:3
     for(let l=0;l<nx;l++)for(let t=0;t<ny;t++)rect(x-u/2+l*u/nx+3,y-v/2+t*v/ny+3,u/nx-6,v/ny-6,tint,3)
   }else{
     rect(x-u/2,y-v/2,u,v,ink,5)
     rect(x-u/2+3,y-v/2+3,u-6,v-6,/fin|Boulder|cut|Ridge|Tailings/.test(label)?'#7a7876':'#e2dccb',3)
     for(let z=15;z<u-6;z+=18)rect(x-u/2+z,y-v/2+5,2,v-10,'#26374650')
     rect(x-u*.32,y+v/2-10,u*.64,8,tint)
   }
   if(/hall|Dryer|store|saw|Garage|Bunker|Operations|Workshop|Canopy|shed|house|Repair|Barracks|Cabin|bay|Stores/.test(label)){
     rect(x-u*.5+6,y-v*.5+6,u-12,v*.23,'#9eacb1')
     for(let z=0;z<3;z++){
       rect(x-u*.36+z*u*.3,y-v*.37,u*.16,v*.09,'#345161')
       rect(x-u*.36+z*u*.3,y+v*.4,u*.15,v*.09,'#465357')
     }
     rect(x-u*.5+4,y+v*.24,u-8,5,red?'#b74421':'#2458b8')
   }
   if(/Scanner N/.test(label)){
     line([[2,-9],[2,9]],13,'#123e72');line([[2,-9],[2,9]],3,cyan,'12 7')
   }
   if(/Terraces|houses/.test(label)){
     for(let a=0;a<6;a++)for(let b=0;b<2;b++){
       const px=x-u/2+u*a/6,py=y-v/2+v*b/2
       rect(px+3,py+3,u/6-6,v/2-6,'#aa976b',3)
       rect(px+u*.022,py+v*.084,u*.124,v*.29,ink,4)
       rect(px+u*.022,py+v*.076,u*.12,v*.276,paper,3)
       rect(px+u*.04,py+v*.3,u*.08,6,tint)
     }
   }
   if(/Fibre plots|Bales/.test(label))for(let j=0;j<18;j++)rect(x-u*.47+j*u*.054,y-v*.48,3,v*.96,'#f3c2ff66')
   if(/Hoist|Crane/.test(label)){
     rect(x-u*.47,y-9,u*.94,18,'#be4e30')
     for(let z=0;z<7;z++)rect(x-u*.44+z*u*.14,y-7,4,14,gold)
   }
   if(/orchard|plots/.test(label)&&site.details){
     rect(x-u/2,y-v/2,u,v,'#66774d')
     for(let a=0;a<6;a++)for(let b=0;b<5;b++){
       const px=x+u*((a+.5)/6-.5),py=y+v*((b+.5)/5-.5),r=min(u/14,v/12)
       circle(px+2,py+4,r,'#1e483d');circle(px,py,r,'#80aa54')
       circle(px-r*.3,py-r*.2,r*.29,'#e5c465')
     }
   }
   if(/pond/.test(label)){
     rect(x-u/2,y-v/2,u,v,'#e3bd8b')
     for(let j=0;j<3;j++)rect(x-u/2+7+j*u/3,y-v/2+8,u/3-14,v-16,j===1?'#489695':'#a65837')
   }
   if(folder==='../posts'){
     if(/tent|Bunks|Canopy|canopy|Shelter/.test(label)){
       rect(x-u/2,y-v/2,u,v,ink,6)
       rect(x-u/2+5,y-v/2+5,u-10,v-10,tint,5)
       for(let dx of [-1,1])for(let dy of [-1,1])
         line([[a+dx*w*.49,b+dy*h*.49],[a+dx*w*.29,b]],4,paper)
       line([[a-w*.29,b],[a+w*.29,b]],5,paper)
     }
     if(/tower|Relay|mast|aerial|dish|vault|lab|Periscope|Lookout/.test(label)){
       const radius=min(u,v)*.46
       circle(x,y,radius,ink);circle(x,y,radius-4,paper);circle(x,y,radius*.74,tint)
       for(let j=0;j<8;j++)circle(x+cos(j*Math.PI/4)*radius*.81,y+sin(j*Math.PI/4)*radius*.81,4,gold)
     }
     if(/racks|slabs|Filter bank|Drums/.test(label)){
       rect(x-u/2,y-v/2,u,v,ink)
       for(let j=0;j<6;j++)rect(x-u/2+u*j/6+3,y-v/2+4,u/6-6,v-8,j%2?tint:paper)
     }
   }
   if(id==='L3'&&label.endsWith('bay')){
     line([[a,0],[a,62]],k*9,ink)
     line([[a,0],[a,62]],k*7,'#676861')
     line([[a,0],[a,62]],3,gold,'20 12')
   }
   const cx=x+(/orchard/.test(label)?55:id==='L3'&&label.endsWith('bay')?49:0)
   circle(cx,y,22,ink);text(cx,y+8,String(i+1),25,paper,'middle')
 }
 for(const [kind,...pts] of site.details||[])if(kind==='row'){
   line(pts,21,ink);line(pts,15,'#ffe3ab');line(pts,4,ink,'7 11')
 }
 for(let r of roads.filter(r=>!r.key.startsWith('lane'))){
   const p=r.points.reduce((a,b)=>min(X(a[0]),W-X(a[0]),Y(a[1]),H-Y(a[1]))<min(X(b[0]),W-X(b[0]),Y(b[1]),H-Y(b[1]))?a:b)
   const t=find(r.key)?.name||n.via
   tag(max(113,min(W-113,X(p[0]))),max(32,min(H-32,Y(p[1]))),t,gold,23)
 }
 site.looks.forEach(([a,b],i)=>{
   circle(X(a),Y(b),24,ink);circle(X(a),Y(b),20,gold);text(X(a),Y(b)+9,'AB'[i],25,ink,'middle')
 })
 s+='</g></g>'
 const accent=id.startsWith('C')?'#86caff':id.startsWith('L')?'#ff947b':cyan
 text(38,61,'SUNWARD  /  DIVIDE     +     '+(site.details?n.owner.toUpperCase():'STILLWATER')+'    •    '+id.toUpperCase(),26,accent)
 text(36,134,name,66)
 text(1740,118,site.cue,30,paper,'end')
 rect(1798,160,3,H,gold)
 const side=(y,t,c=paper,z=28)=>text(1850,y,t,z,c)
 side(77,'↑    NORTH    /    '+site.span+' × '+round(site.span*.7)+' m',cyan,32)
 side(133,abs(n.lat)+'° '+(n.lat<0?'S':'N')+'    /    '+abs(n.lon)+'° '+(n.lon<0?'W':'E'),paper,25)
 side(223,'FOOTPRINTS    /    m',gold,28)
 site.pads.forEach(([label,a,b,w,h],i)=>{
   const y=291+i*64
   circle(1870,y-9,21,paper);text(1870,y,String(i+1),25,ink,'middle')
   text(1910,y,label,28);text(2331,y,w+' × '+h,26,cyan,'end')
 })
 if(folder==='../posts')side(810,n.type.toUpperCase()+'   /   '+roads.filter(r=>!r.key.startsWith('lane')).length+' ROUTES',cyan,24)
 side(854,'MOVEMENT',gold)
 ;[['Highway',12,'#73736c'],['Track / local',7,'#bb9c7c'],['Footpath',2.5,'#ffdc98']].forEach(([t,w,c],i)=>{
   const y=922+59*i
   rect(1850,y-17,84,12,c)
   text(1960,y,t+'   '+(i===1?'6–10':w)+' m',27)
 })
 side(1120,'A    Approach      B    Close view',gold,26)
 side(1185,'Grid    '+grid+' m    /    north up',paper,26)
 for(let i=0;i<4;i++)rect(1853+i*grid*k/4,1251,grid*k/4,12,i%2?gold:paper)
 side(1302,'0',cyan,24);text(1853+grid*k,1302,grid+' m',24,cyan,'middle')
 side(1390,'PROPOSED    /    LOCAL PLAN',gold,24)
 text(35,1461,'Ground texture is illustrative.   •   Dimensions and centerlines in layouts.json   •   Signs indicate routes continuing beyond this sheet.',23)
 const out=require('node:path').join(__dirname,folder,id+'-plan.webp')
 await sharp({create:{width:2380,height:1480,channels:3,background:ink}}).composite([{input:raw,raw:{width:W,height:H,channels:3},top:160,left:0},{input:Buffer.from(s+'</svg>')}]).webp({quality:91}).toFile(out)
}
async function main(){
 check()
 for(const [id,site] of Object.entries(sites))await draw(id,site)
}
main()
