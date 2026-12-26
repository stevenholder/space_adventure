const sharp=require('sharp'),fleet=require('./fleet.json')
const ink='#0b1d2a',white='#fff1d7',aqua='#8ce3e7',gold='#ffcd78',edge='#0c1820'
const box=(x,y,w,h,c,r=0,b=edge,k=3)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'" stroke="'+b+'" stroke-width="'+k+'"/>'
const disk=(x,y,r,c,b=edge,w=4)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+b+'" stroke-width="'+w+'"/>'
const poly=(points,c)=>'<polygon points="'+points+'" fill="'+c+'" stroke="'+edge+'" stroke-width="4"/>'
const text=(x,y,t,n=23,c=white,w=500,align='start')=>'<text font-family="Segoe UI" x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+n+'" font-weight="'+w+'" text-anchor="'+align+'">'+t+'</text>'
const line=(x,y,u,v,c,w=4)=>'<path d="M'+x+' '+y+' L'+u+' '+v+'" stroke="'+c+'" stroke-width="'+w+'"/>'
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('')
const callouts={
 C:['Storm brow','Pair of square lamps','Recessed yellow tow grip','Folding observation head','Insulated case lid','Sealed rear doors'],
 L:['Wedge cab','Twin slashes on steel','Replaceable corner guards','Braced observation hatch','Axle cradles and straps','Open rear loading frame'],
 A:['Curved visor','Jade service band','Rounded wheel guards','Recessed circular array','Chilled pod covers','Flush sample catches']
}
async function draw(f,v){
 const id=f.code,patrol=v.kind==='patrol',C=id==='C',L=id==='L',A=id==='A',c=f.color
 const metal=C?'#c59043':L?'#895748':'#c1dbd7',light=C?'#e5e2cb':L?'#c38c66':'#f7f0dd',dark='#324958',glass='#6797a1'
 let s=box(0,0,1800,1200,ink)+text(54,60,'FRONTIER    /    '+f.name.toUpperCase()+'    /    BODY STUDY',23,aqua,700)
 s+=text(50,140,v.call,64,white,700)+text(1748,120,v.role.toUpperCase()+'    •    PROPOSAL',26,gold,700,'end')
 s+=box(50,190,1700,725,'#153443',0,'none')
 for(let i=0;i<=20;i++)s+=line(100+i*80,190,100+i*80,915,'#254855',1)
 for(let i=0;i<=8;i++)s+=line(50,229+i*80,1750,229+i*80,'#254855',1)
 // Front at left. Each design uses the same 8.0 by 2.8 metre packing envelope.
 s+=box(260,328,1280,448,'none',0,'#79a5ae',2)
 s+=box(302,420,1200,264,edge,16)
 for(let x of [500,1172,1380])for(let y of [333,707]){
 s+=box(x-85,y,170,64,'#10191c',12)+seq(16,i=>line(x-74+i*10,y+6,x-70+i*10,y+58,'#46515a',4))
 }
 s+=box(281,383,420,338,metal,A?100:24)
 if(L)s+=poly('270,487 380,365 672,365 672,739 380,739 270,617',c)
 if(C)s+=box(267,376,56,352,c,10)+box(271,506,24,92,gold,5)
 s+=box(340,394,271,316,dark,A?98:21)+box(346,408,145,288,glass,A?70:14)
 s+=box(433,416,198,272,light,A?67:11)+box(490,432,123,240,c,A?52:5)
 s+=seq(6,i=>line(510,473+i*31,592,473+i*31,light,4))
 for(let y of [375,685])s+=box(383,y,228,44,metal,10)+box(321,y+3,50,37,'#ffdf80',5)
 if(L)for(let i of [0,1])s+=line(477+i*47,413,511+i*47,375,'#ffeaad',9)
 if(A)s+=disk(551,551,52,c,white,9)+disk(551,551,15,white)
 if(C)s+=box(513,491,80,119,white,5)+box(539,512,55,77,c,22)
 s+=box(640,397,66,310,dark,8)+seq(7,i=>box(649,408+i*42,48,32,metal,2))
 s+=box(718,363,792,378,dark,A?60:8)
 if(patrol){
 s+=box(739,380,754,344,metal,A?85:22)
 for(let y of [379,658])s+=seq(4,i=>box(763+i*175,y,166,68,c,A?30:5))
 s+=box(841,437,412,231,dark,A?95:16)+disk(1038,552,121,c)+disk(1038,552,91,light)+disk(1038,552,65,dark)
 s+=box(988,504,88,96,glass,16)+box(974,513,31,78,edge,5)
 s+=seq(6,i=>box(1286+i*29,470,22,164,dark,6))
 if(L)for(let y of [397,707])s+=line(746,552,887,y,c,23)+line(1210,y,1477,552,c,23)
 }else if(L){
 for(let x of [854,1112,1370]){
 s+=box(x-24,405,48,294,'#98a6ac',10)
 for(let y of [413,603])s+=box(x-64,y,128,89,'#73767a',14)+box(x-45,y+12,90,66,metal,5)
 s+=line(x-76,378,x+76,724,gold,13)
 }
 for(let y of [374,706])s+=box(726,y,782,29,c,4)
 }else{
 for(let i=0;i<(A?3:2);i++){
 const x=739+i*(A?248:375)
 s+=box(x,380,A?240:364,344,light,A?83:12)
 if(A)s+=disk(x+120,552,86,c)+disk(x+120,552,59,light)+disk(x+120,552,24,c)
 else s+=box(x+22,401,319,301,'#c4d2cf',8)+box(x+124,391,80,325,c,5)+seq(4,j=>line(x+248,497+j*27,x+309,497+j*27,dark,7))
 }
 }
 for(let y of [411,619])s+=box(1494,y,34,74,c,7)+box(1500,y+10,21,47,'#ff976c',7)
 const notes=callouts[id],items=[[409,537,252,0],[C?348:545,C?391:412,640,1],[C?280:500,C?562:737,462,2],[1050,551,1038,patrol?3:4],[1488,642,1400,5]]
 items.forEach(([x,y,u,k],i)=>{
 if(i===4&&patrol)return
 const up=i<2||i===3,ty=up?255:855,dy=up?ty+18:ty-35
 s+=line(x,y,u,dy,ink,6)+line(x,y,u,dy,white,2)+disk(x,y,7,gold,ink,2)+text(u,ty,notes[k],22,white,650,'middle')
 })
 s+=text(54,981,'FRONT  ←      /      8.0 × 2.8 m reference rectangle      /      Grid step 0.5 m',24,aqua,650)
 s+=text(54,1047,v.feature,29,white,600)+text(54,1102,v.job,26)
 s+=text(54,1162,'Packaging proposal only. Preserve door access and test swept turns, suspension, visibility and height on the actual vehicle.',22,gold)
 await sharp(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1200">'+s+'</svg>')).webp({quality:94}).toFile('body-'+id+'-'+v.kind+'.webp')
}
for(const f of fleet)for(const v of f.vehicles.filter(v=>v.proposal))draw(f,v).catch(e=>{console.error(e);process.exitCode=1})
