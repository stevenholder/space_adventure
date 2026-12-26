const sharp=require('sharp'),fleet=require('./fleet.json')
async function plate(t,k){
 const big=k==='carrier',tone=t.color,ink='#091722',gold='#ffd173',white='#f0eee6',blue='#244358'
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1200">'
 function box(x,y,w,h,c,b=c,r=0){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+b+'" stroke-width="2" rx="'+r+'"/>'}
 function txt(x,y,v,n=24,c=white,a='start'){s+='<text font-family="Segoe UI" font-weight="600" text-anchor="'+a+'" x="'+x+'" y="'+y+'" font-size="'+n+'" fill="'+c+'">'+v+'</text>'}
 function mid(x,y,v,n=20,c=white){txt(x,y,v,n,c,'middle')}
 box(0,0,1800,1200,ink)
 box(60,56,12,97,tone)
 txt(100,79,t.faction.toUpperCase()+'    /    '+(big?'INTERPLANETARY FREIGHTER':'HEAVY CARGO SHUTTLE'),24,tone)
 txt(96,150,t[k],64)
 txt(1730,85,t.id+'S    /    X '+t.x+' m    /    '+t.capital,28,gold,'end')
 txt(1730,139,t.cargo+'     •     example load',24,white,'end')
 box(60,196,1680,2,blue)
 if(big){
 txt(80,253,'01    CARGO DECK     /     176 × 28 m     /     +Z toward pier',27,tone)
 box(828,285,144,72,blue,gold)
 mid(900,327,'COLLAR',20,gold)
 box(108,357,1584,252,blue,tone,t.id==='A'?94:t.id==='C'?48:8)
 for(let i of [-1,1]){
 for(let j=1;j<=4;j++){
 let x=900+i*j*144
 box(x-54,375,108,216,'#163042',tone,8)
 mid(x,492,(i<0?'A':'B')+j,26)
 }
 mid(900+i*352,651,'Move the inner load first',22,tone)
 }
 mid(199,487,'DRIVE')
 mid(1601,487,'BRIDGE')
 box(828,357,144,250,ink,gold)
 box(846,375,108,216,'#59442b',gold,6)
 mid(900,472,'12 × 24',21,gold)
 mid(900,514,'↑',36,gold)
 mid(900,651,'INDEX',20,gold)
 txt(80,734,'02    BROADSIDE SECTION     /     looking along the keel',26,tone)
 box(91,796,616,264,blue,tone,12)
 box(135,840,528,220,ink)
 box(135,884,528,176,'#59442b',gold)
 mid(399,977,'24 m cradle length    /    8 m loaded height',21,gold)
 mid(399,827,'10 m clear under stowed gantry',20)
 box(707,1050,176,10,gold)
 mid(795,1019,'8 m seal',21)
 txt(948,813,'01    Pre-align at the home dock',27,gold)
 txt(948,858,'Keep each long axis across the beam. Slide along X.',24)
 txt(948,919,'02    Index at midships',27,gold)
 txt(948,964,'Secure the carrier and seal both ends of the collar.',24)
 txt(948,1025,'03    Release toward +Z',27,gold)
 txt(948,1070,'Open the 16 m hatch. Move straight into receiving.',24)
 }else{
 txt(80,253,'01    DECK PLAN     /     36 × 44 m     /     nose +Z',26,tone)
 box(136,306,576,704,blue,tone,t.id==='A'?100:t.id==='C'?55:14)
 mid(424,389,'FLIGHT DECK',25)
 box(296,466,256,544,ink,gold)
 for(let x of [211,637]){
 for(let y of [510,853]){box(x-53,y,106,106,'#172738',tone,27);mid(x,y+60,'LIFT',18,tone)}
 mid(x,733,x===211?'CREW':'POWER',20)
 }
 box(328,546,192,384,'#59442b',gold,8)
 mid(424,710,'12 × 24 m',26,gold)
 mid(424,752,'LOAD',20,gold)
 mid(424,801,'↑',38,gold)
 mid(424,492,'16 m clear',19)
 box(296,1010,256,48,'#59442b',gold)
 mid(424,1042,'STERN  /  Z −18',21)
 txt(832,253,'02    LEVEL DOCK     /     side section',26,tone)
 box(914,328,792,230,blue,tone,16)
 box(914,378,612,180,ink)
 box(1004,414,432,144,'#59442b',gold)
 mid(1220,493,'8 m high   /   2 m overhead clearance',21,gold)
 mid(1616,448,'CAB',22)
 box(798,558,728,6,gold)
 txt(817,613,'Orbit    /    retract ramp, seal stern, load toward nose →',24)
 txt(832,708,'03    SURFACE     /     kneel before unloading',26,tone)
 box(1136,770,572,169,blue,tone,15)
 box(1136,809,442,130,ink)
 box(1201,835,312,104,'#59442b',gold)
 mid(1357,900,'←  reverse transfer',21,gold)
 box(804,964,916,4,tone)
 for(let x of [1190,1580])box(x,939,60,25,blue)
 s+='<path d="M 1136 939 L 824 965" stroke="'+gold+'" stroke-width="7"/>'
 txt(817,1023,'24 m ramp run   /   2 m rise   /   keep the apron clear',24)
 txt(817,1067,'Use a level dock or lift for long, rigid cradles.',24,gold)
 }
 box(60,1120,1680,2,blue)
 txt(80,1165,t.cue,23,tone)
 txt(1720,1165,'BLOCKOUT    /    sections at independent scales',22,white,'end')
 await sharp(Buffer.from(s+'</svg>')).webp({quality:94}).toFile(t.id+'-'+k+'-plan.webp')
}
Promise.all(fleet.flatMap(t=>['carrier','ferry'].map(k=>plate(t,k)))).catch(e=>{console.error(e);process.exitCode=1})
