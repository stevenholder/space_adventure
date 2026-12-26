// Schematic recognition cards. These shapes are visual cues only.
const sharp=require('sharp'),factions=require('./identity.json')
const ink='#0c1e2c',white='#fff4df',cyan='#90e4ea',gold='#ffd075'
const box=(x,y,w,h,c,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
const txt=(x,y,v,n=27,c=white,b=500)=>'<text x="'+x+'" y="'+y+'" fill="'+c+'" font-family="Segoe UI" font-size="'+n+'" font-weight="'+b+'">'+v+'</text>'
const poly=(d,c)=>'<path d="'+d+'" fill="'+c+'"/>'
const disc=(x,y,r,c)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>'
function badge(f,fg,bg){
 if(f==='C')return box(0,8,100,21,fg)+poly('M9 92V73A41 41 0 0 1 91 73V92H69V73A19 19 0 0 0 31 73V92Z',fg)
 if(f==='L')return poly('M0 88L34 12H58L24 88Z M42 88L76 12H100L66 88Z',fg)
 return disc(50,50,46,fg)+disc(50,50,30,bg)+disc(50,50,13,fg)
}
const group=(x,y,k,s)=>'<g transform="translate('+x+' '+y+') scale('+k+')">'+s+'</g>'
async function card(f){
 const [base,dark,pale,accent]=f.palette,id=f.code
 let s=box(0,0,1800,1100,ink)+box(46,35,13,106,base)+txt(83,63,'SUNWARD DIVIDE    /    RECOGNITION STUDY',22,cyan,700)+txt(81,134,f.name,59,white,700)
 s+=box(48,194,756,670,'#183b4b')+txt(80,251,'01    /    SHOULDER AND BROW',22,cyan,700)
 const silhouette=(c,v)=>{
 if(id==='C')return box(93,0,214,195,c,40)+box(70,145,260,62,c,13)+box(0,199,400,113,c,14)+box(40,277,320,55,c)+box(108,44,184,62,v,10)
 if(id==='L')return poly('M90 332 L12 291 42 211 118 179 97 55 132 0 254 0 298 56 280 172 373 198 400 280 315 332Z',c)+poly('M110 60 L286 47 248 98 163 119Z',v)
 return poly('M0 288 Q0 223 113 191 A114 114 0 1 1 287 191 Q400 223 400 288 L347 332 H53Z',c)+box(117,58,166,88,v,43)
 }
 s+=group(194,326,1.16,silhouette('#c1d2d2',ink))
 s+=txt(83,802,f.shape+'   /   '+f.visor,29,white,650)
 s+=txt(860,239,'02    /    MARK AT MULTIPLE SIZES',22,cyan,700)
 s+=box(860,287,260,260,base,12)+group(894,321,1.92,badge(id,white,base))
 s+=group(1190,311,1,badge(id,white,ink))+group(1340,345,.64,badge(id,white,ink))+group(1450,377,.32,badge(id,white,ink))+group(1530,393,.16,badge(id,white,ink))
 s+=txt(1190,471,f.mark,34,white,650)+txt(1190,521,'100    /    64    /    32    /    16 px',23,gold)
 s+=txt(860,642,'03    /    SERVICE PALETTE',22,cyan,700)
 f.palette.forEach((c,i)=>{let x=860+220*i;s+=box(x,684,200,106,c,5)+txt(x,836,c,26,white,600)})
 s+=txt(55,953,'REPEAT ON ARM AND PACK',22,cyan,700)+txt(55,1013,f.detail,37,white,650)
 s+=txt(863,962,'The first swatch is the faction colour.',27,gold)+txt(863,1011,'Other swatches and outlines are proposals.',27)
 await sharp(Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1100">'+s+'</svg>')).webp({lossless:true}).toFile('identity-'+id+'.webp')
}
Promise.all(factions.map(card)).catch(e=>{console.error(e);process.exitCode=1})
