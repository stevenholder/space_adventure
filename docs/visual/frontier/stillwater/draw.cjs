// Run with Sharp on the Node module path. All drawing coordinates start in local metres.
const sharp = require('sharp')
const site = require('./site.json')
const assert = require('node:assert/strict')
const {sin, cos, hypot, floor, min, max, abs, exp, round} = Math
const {banks, routes, deck, structures, blades, views} = site
const ink='#0b2029', white='#fff6df', gold='#ffce6c', cyan='#78eaf5'
let seed=351, rand=()=> (seed=seed*16807%2147483647)/2147483647
const grid=Array.from({length:65536},()=>rand()-.5)
function noise(x,y,s){
  x/=s; y/=s
  const i=floor(x),j=floor(y),u=x-i,v=y-j
  const at=(a,b)=>grid[(a&255)+256*(b&255)]
  return (1-v)*((1-u)*at(i,j)+u*at(i+1,j))+v*((1-u)*at(i,j+1)+u*at(i+1,j+1))
}
function limits(y){
  const k=max(1,banks.findIndex(b=>b[0]>=y))
  let a=banks[k-1],b=banks[k]
  return [1,2].map(i=>a[i]+(b[i]-a[i])*(y-a[0])/(b[0]-a[0]))
}
function distance(x,y){const [l,r]=limits(y);return max(l-x,x-r)}
function segmentDistance(x,y,path){
  let best=Infinity
  for(let i=1;i<path.length;i++){
    const [a,b]=path[i-1],u=path[i][0]-a,v=path[i][1]-b
    const t=max(0,min(1,((x-a)*u+(y-b)*v)/(u*u+v*v)))
    best=min(best,hypot(x-a-u*t,y-b-v*t))
  }
  return best
}
const trees=[],stones=[]
for(let i=0;i<15000;i++){
  let x=rand()*640-320,y=rand()*440-180
  if(distance(x,y)<3 || (abs(x)<110&&abs(y)<22) || (x>38&&x<163&&y>0&&y<91)) continue
  if(Object.values(routes).some(p=>segmentDistance(x,y,p)<10))continue
  if(noise(x,y,36)+noise(x,y,16)*.4>(x>130&&y>84?.04:.31))trees.push([x,y,1+rand()*2.4])
  else if(rand()<.05)stones.push([x,y,1+rand()*3])
}
const hills=[[-238,155,68,60],[-170,-105,35,67],[225,188,75,60],[290,50,31,61],[170,-126,49,50],[-320,-130,63,83]]
async function map(detail){
  const scale=detail?12:4, width=detail?2160:2560, height=detail?1440:1760
  const left=detail?20:-320,top=detail?100:260
  const X=x=>(x-left)*scale,Y=y=>(top-y)*scale
  const rgb=Buffer.alloc(width*height*3),last=new Float64Array(width)
  for(let j=0;j<height;j++){
    let y=top-j/scale,[l,r]=limits(y),prev=0
    for(let i=0;i<width;i++){
      let x=left+i/scale,f=noise(x,y,16)+.52*noise(x,y,7)+.3*noise(x,y,3)+.18*noise(x,y,1)+.11*noise(x,y,.4)
      let d=max(l-x,x-r)+f*min(6,abs(y)*.2),h=0
      for(let [a,b,z,s] of hills)h+=z*exp(-((x-a)**2+(y-b)**2)/(s*s))
      let z=min(1,max(0,d/25))*(h+6+f*(2+h*.18))
      let shade=1+max(-.33,min(.32,(2*z-last[i]-prev)*scale*.18))+.13*f
      last[i]=prev=z
      let c=[178,148,88]
      const mix=(b,t)=>{t=min(1,max(0,t)); for(let k=0;k<3;k++)c[k]+=(b[k]-c[k])*t}
      mix([174,106,63],(x-135)/190)
      mix([74,104,75],.34+f*.95+(y>100?.16:0))
      mix([144,137,121],(z-14)/29+f*.44)
      mix([233,229,211],(z-55)/22)
      mix([203,185,147],1-abs(d)/7)
      if(d<0){
        c=[18,65,84]; mix([57,151,155],exp(d/27));mix([185,222,196],exp(d/4))
        shade=1+.09*f+.035*noise(x,y*6,4)
      }else if(z>8&&z%5<.28)shade*=.77
      for(let k=0;k<3;k++)rgb[(j*width+i)*3+k]=max(0,min(255,shade*c[k]))
    }
  }
  let svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="'+height+'" font-family="Segoe UI, sans-serif">'
  const box=(x,y,w,h,c,r=0)=>svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" rx="'+r+'"/>'
  const dot=(x,y,r,c)=>svg+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>'
  const text=(x,y,t,s=26,c=white,a='middle')=>svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+s+'" font-weight="650" text-anchor="'+a+'">'+t+'</text>'
  const line=(p,w,c,dash='')=>svg+='<polyline points="'+p.map(([x,y])=>X(x)+','+Y(y)).join(' ')+'" fill="none" stroke="'+c+'" stroke-width="'+w*scale+'" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="'+(dash||'none')+'"/>'
  const rect=(x,y,w,h,c)=>box(X(x-w/2),Y(y+h/2),w*scale,h*scale,c)
  function tag(x,y,t,s=24,c=white){
    let w=t.length*s*.60+26
    box(X(x)-w/2,Y(y)-s*.82,w,s*1.55,ink,6);text(X(x),Y(y)+s*.31,t,s,c)
  }
  for(let [x,y,r] of stones){
        const shape=[[1,.3],[.32,.75],[-.92,.21],[-.65,-.56],[.11,-.7],[.85,-.48]]
    const poly=(pts,c)=>svg+='<polygon fill="'+c+'" points="'+pts.map(([a,b])=>X(x+r*a)+','+Y(y+r*b)).join(' ')+'"/>'
    poly(shape.map(([a,b])=>[a+.24,b-.32]),'#524937')
    poly(shape,'#928e7d')
    poly([...shape.slice(0,4),[.03,0]],'#c4baa1')
  }
  for(let [x,y,r] of trees){
    dot(X(x+1.5),Y(y-1.6),r*scale,'#29392a');dot(X(x),Y(y),r*scale,'#304d3c');dot(X(x-.55),Y(y+.5),r*scale*.64,'#52704d')
  }
  for(let x=-300;x<=300;x+=50)line([[x,-180],[x,260]],.15,'#ffffff44')
  for(let y=-150;y<=250;y+=50)line([[-320,y],[320,y]],.15,'#ffffff44')
  const apron=site.apron.map(([x,y])=>X(x)+','+Y(y)).join(' ')
  svg+='<polygon points="'+apron+'" fill="#9b968a" stroke="#49494a" stroke-width="'+scale*2+'"/>'
  for(let name of ['Buoy','Hearth','Freight']){
    const p=routes[name],w=name==='Freight'?8:12
    line(p,w+2,'#544a3e');line(p,w+1,'#d4c8a4');line(p,w,'#6c6a63')
    line(p,.38,gold,scale*3+' '+scale*2)
  }
  for(let name of ['Icehook','WestSteps','EastSteps','Shore']){
    const p=routes[name]
    line(p,3,'#5b4939');line(p,2.5,'#dcc79c');line(p,.85,ink,scale*1.2+' '+scale*1.4)
  }
  for(let x of deck.pierEast)rect(x,0,4,17,'#b3aa9a')
  rect(0,0,150,13.5,ink);rect(0,0,150,12,'#85837b')
  for(let y of [-5.75,5.75])rect(0,y,150,.55,gold)
  line([[-75,0],[75,0]],.45,white,scale*4+' '+scale*2)
  line([[-75,-5],[75,-5]],1.6,ink);line([[-75,-5],[75,-5]],1,cyan,scale*3+' '+scale)
  for(let [name,x,y,w,h] of structures){
    rect(x+1,y-1,w+1,h+1,'#454342')
    rect(x,y,w,h,'#f3ead5')
    for(let j=-w/2+2;j<w/2;j+=2)rect(x+j,y,.17,h,'#bdbaa9')
    rect(x,y-h/2+.7,w*.62,1.4,'#354952')
    if(name==='Radome'||name==='Mast'){
      dot(X(x),Y(y),scale*w*.49,ink);dot(X(x),Y(y),scale*w*.44,'#cbc8bc')
      dot(X(x-.6),Y(y+.6),scale*w*.33,'#fff7e5')
    }
    if(name==='Hoist'){
      rect(x,y,w,h,'#70665a')
      for(let a of [-6,6])rect(x+a,y,1,h,gold)
      rect(x,y,w,1.6,gold)
    }
    if(detail)tag(x,y,name,23)
  }
  for(let [x,y] of site.crates){
    rect(x,y,4,2.5,ink);rect(x,y,3.6,2.1,'#be753e');rect(x-.9,y,.24,2,gold);rect(x+.9,y,.24,2,gold)
  }
  for(let [x,y,b,t] of blades){
    line([[x-7,y+1],[x+6,y-1]],4,'#071e2b')
    line([[x-7,y+2],[x+6,y]],.55,'#b3cbd4')
    tag(x,y-10,'+'+t+' m',21,cyan)
  }
  if(detail){
    tag(110,17,'FREIGHT LOOP',25,gold);tag(77,80,'SHORE PATH',23)
    tag(168,85,'X0  ↑',23);tag(173,8,'HEARTH  →',23)
    tag(48,9,'←  BUOY',24);tag(51,-12,'LOW WALK',22,cyan)
    tag(93,-18,'STAIRS',21);tag(156,-11,'12 m   /   HIGHWAY',23)
  }else{
    tag(-243,173,'WEST RIDGE',28);tag(260,195,'MORAINE',26)
    tag(258,237,'↑  X0   ICEHOOK',25,gold)
    tag(-267,6,'C10   BUOY  ←',26,'#90cfff');tag(263,-26,'HEARTH   L9  →',26,'#ffab86')
    tag(0,134,'STILLWATER   /   LAKE',32,cyan)
    tag(0,235,'THE THREE BLADES',25)
    tag(0,16,'X1   •   150 m',27,gold)
    tag(0,-18,'LOW WALK',21,cyan)
    tag(103,95,'RELAY   /   SEE 02',24,gold)
    tag(-168,-79,'GRANITE SHELF',25)
    tag(167,-118,'HEARTH CUT',26)
    tag(-49,-119,'OUTFLOW   ↓',23,cyan)
    tag(-252,229,'MINE 10',22)
    dot(X(-252),Y(241),6,gold)
  }
  for(const [id,name,x,y] of views){
    if(detail?!['D','E'].includes(id):['D','E'].includes(id))continue
    dot(X(x),Y(y),21,ink);dot(X(x),Y(y),17,gold);text(X(x),Y(y)+9,id,25,ink)
  }
  const len=detail?20:50
  box(24,height-91,scale*len+55,70,ink,7)
  for(let i=0;i<4;i++)box(49+i*scale*len/4,height-69,scale*len/4,8,i%2?gold:white)
  text(49,height-33,'0          '+len+' m',22,white,'start')
  box(width-108,25,76,104,ink,9);text(width-70,73,'↑',45,gold);text(width-70,111,'N',27)
  const overlay=Buffer.from(svg+'</svg>')
  return sharp(rgb,{raw:{width,height,channels:3}}).composite([{input:overlay}]).png().toBuffer()
}


async function sheet(detail){
  const plan=await map(detail)
  const {width:w,height:h}=await sharp(plan).metadata()
  const H=h+480
  let s='<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+H+'" font-family="Segoe UI, sans-serif">'
  const txt=(x,y,t,size=26,c=white)=>s+='<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="600" fill="'+c+'">'+t+'</text>'
  const bar=(x,y,width,height,c)=>s+='<rect x="'+x+'" y="'+y+'" width="'+width+'" height="'+height+'" fill="'+c+'"/>'
  txt(48,55,'SUNWARD DIVIDE     /     CONTESTED FRONTIER     /     X1',25,gold)
  txt(45,140,detail?'Stillwater    /    East relay':'Stillwater    /    Lake crossing',69)
  txt(w-510,65,detail?'02    /    COMPOUND':'01    /    BASIN',32,gold)
  txt(w-510,118,detail?'180 × 120 m    •    12 px/m':'640 × 440 m    •    4 px/m',28)
  bar(0,176,w,4,gold)
  const y=h+180
  bar(0,y,w,3,gold)
  if(!detail){
    const cols=[
      ['01    ROUTES','12 m   •   two-way road','2.5 m   •   dotted footpath','Cyan dashes   •   below deck'],
      ['02    CONTROL','X1   •   bridge midpoint','50 m grid   •   north up','Relief is illustrative'],
      ['03    VIEWPOINTS','A   /   basin from south','B   /   Buoy verge','C   /   Hearth descent'],
      ['04    CONTINUATION','F   /   Icehook descent','D + E   /   see sheet 02','Blade labels give top height']
    ]
    cols.forEach((col,i)=>col.forEach((t,j)=>txt(48+i*630,y+62+51*j,t,j?30:26,j?white:gold)))
    txt(48,y+267,'PROPOSED BLOCKOUT     /     X1   02° N  060° E     /     Elevations relative to local lake level     /     Route connections continue off sheet',25,cyan)
  }else{
    txt(42,y+52,'SOUTH ELEVATION     /     FIVE 30 m SPANS',26,gold)
    const start=55,scale=8.8
    bar(start,y+140,150*scale,14,white)
    bar(start,y+129,150*scale,4,gold)
    for(let x of deck.pierEast)bar(start+(75+x)*scale-10,y+154,20,57,'#939fa1')
    for(let x of [start,start+150*scale-22])bar(x,y+154,22,57,'#939fa1')
    bar(start,y+170,150*scale,5,cyan)
    bar(start,y+193,150*scale,20,'#2f6977')
    txt(55,y+111,'WEST     −75 m',24);txt(1192,y+111,'EAST     +75 m',24)
    txt(55,y+265,'Deck +6 m     /     inspection walk +2.6 m     /     lake 0 m',27,cyan)
    txt(1460,y+52,'D   /   LOADING YARD',26,gold)
    txt(1460,y+102,'8 m freight loop · two highway ties',26)
    txt(1460,y+151,'E   /   LOWER WALK',26,gold)
    txt(1460,y+202,'Stairs at both ends · no vehicles',26)
    txt(1460,y+258,'Proposed dimensions in metres',24,cyan)
  }
  await sharp({create:{width:w,height:H,channels:3,background:ink}}).composite([{input:plan,left:0,top:180},{input:Buffer.from(s+'</svg>')}]).webp({quality:95}).toFile(detail?'relay.webp':'plan.webp')
}
async function main(){
  assert.equal(require('../world.json').nodes.find(p=>p.id===site.anchor).name,'Stillwater')
  for(const [name,path] of Object.entries(routes)){
    for(let i=1;i<path.length;i++){
      for(let j=0;j<=100;j++){
        const [x,y]=path[i].map((n,k)=>n*j/100+path[i-1][k]*(1-j/100))
                assert(distance(x,y)>=0,name+' enters water')
        const halfWidth=({Buoy:6,Hearth:6,Freight:4})[name]||1.25
        for(const [object,a,b,w,h] of structures){
          assert(hypot(max(0,abs(x-a)-w/2),max(0,abs(y-b)-h/2))>=halfWidth,name+' overlaps '+object)
        }
      }
    }
  }
  for(const [x,y] of blades)assert(distance(x,y)<0)
  assert.equal(deck.pierEast.length,4)
  for(const [,name] of views)assert.equal((await sharp(name+'.webp').metadata()).format,'webp')
  await sheet(false)
  await sheet(true)
}
main()
