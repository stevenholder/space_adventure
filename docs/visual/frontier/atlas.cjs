const {nodes,edges,tests}=require('./build.cjs'),fs=require('fs'),sharp=require('sharp')
const {survey,palette,budget}=require('./sites.cjs')
const land=new Uint8Array(4000000)
let area=0
const {cos,sin,abs,hypot,floor,min,max,round,atan2,PI,exp}=Math,D=PI/180
let W=2000,B=Buffer.alloc(W*3*W),seed=273
const T=Array.from({length:65536},()=>((seed=seed*16807%2147483647)/2147483647-.5))
function noise(x,y,s){
 x/=s;y/=s;let i=floor(x),j=floor(y),a=x-i,b=y-j
 a*=a*(3-2*a);b*=b*(3-2*b)
 function g(k,l){return T[(k&255)+256*(l&255)]}
 return (g(i,j)*(1-a)+g(i+1,j)*a)*(1-b)+(g(i,j+1)*(1-a)+g(i+1,j+1)*a)*b
}
const pos=Object.fromEntries(nodes.map(p=>[p.id,[round(1000+7*(90-p.lat)*sin(p.lon*D)),round(1000-7*(90-p.lat)*cos(p.lon*D))]]))
// Reserve a coastal shelf beneath the approach routes before cutting lakes.
const shelf=new Uint8Array(W*W)
for(const {a,b,type} of edges){
 if(type!=='track')continue
 const [x,y]=pos[a],dx=pos[b][0]-x,dy=pos[b][1]-y
 for(let i=0;i<=60;i++){
  let t=i/60,q=.14*t*(1-t),u=round(x+dx*t+dy*q),v=round(y+dy*t-dx*q)
  for(let j=-64;j<=64;j++)for(let k=-64;k<=64;k++){
   const n=(v+j)*W+u+k
   shelf[n]=max(shelf[n],64-hypot(j,k))
  }
 }
}
let last=[],prev
for(let y=0;y<W;y++)for(let x=0;x<W;x++){
 let X=(x-1000)/7,Y=(y-1000)/7,r=hypot(X,Y),lon=atan2(X,-Y)/D
 let f=noise(x,y,80)+.51*noise(x,y,35)+.26*noise(x,y,15)+.13*noise(x,y,7)+.065*noise(x,y,3)+.04*noise(x,y,1)
 let coast=max(109-r+f*21+8*sin(lon*5*D)+4*cos(lon*9*D),shelf[y*W+x]?(shelf[y*W+x]-24)/4+f*9:-100)
 let lake=min(hypot((X-65)*.8,Y+37)-9,hypot((X+69)*.7,Y+40)-8,hypot(X+10,(Y+102)*.62)-6,hypot(X-50,Y-53)-6,hypot(X+94,Y-22)-6)+f*4
 let h= min(coast,lake, r-31+f*17)
 let elev=abs(f+.2*sin(X*.12))*.65+max(0,1-abs(r-43-10*sin(lon*D*3))/21)*.7+max(0,1-abs(X-29-9*cos(Y*.1))/13)*.52
 let dry=max(0,min(1,(X+Y*.48-10)/45+f*.55)),wet=max(0,min(1,(-X-10)/46+f*.7))
 let c=[170+22*dry-96*wet,146-34*dry-31*wet,88-16*dry+5*wet]
 function mix(target,t){t=max(0,min(1,t));c=c.map((v,i)=>v+(target[i]-v)*t)}
 mix([128,128,119],(elev-.31)*2.5);mix([226,235,232],(elev-.68)*3)
 mix([217,194,140],(3-h)*.28)
 if(h<0){c=[18,52,69];mix([61,147,155],exp(h/6));if(r<45)mix([197,218,222],.82+f*.32)}
 let shade=h<0?1+f*.11:1+max(-.47,min(.44,((last[x]??elev)+ (x?prev:elev)-2*elev)*4))+f*.13
 last[x]=prev=elev
 if(h>0){land[y*W+x]=1;area+=sin(r*D)/(r*D||1)}
 let b=y*3*W+3*x
 for(let i=0;i<3;i++)B[b+i]=min(255,c[i]*shade)
}
console.log('Mainland fraction',area*D*D/(49*4*PI))
async function render(){
const terrain=sharp(B,{raw:{width:W,height:W,channels:3}})
const png=await terrain.png().toBuffer()
await terrain.webp({quality:88}).toFile('relief.webp')
const colors={compact:'#76bcff',league:'#ff8869',assembly:'#67e3b3',null:'#ffdb82'},ink='#0d202b'

let s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2540 2000" font-family="Segoe UI, sans-serif" fill="#fff9e8"><rect width="2540" height="2000" fill="'+ink+'"/><image width="2000" height="2000" href="data:image/png;base64,'+png.toString('base64')+'"/>'
function label(x,y,msg,size=25,color='#fff9e8',anchor='middle',bold=600){s+='<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" text-anchor="'+anchor+'" font-weight="'+bold+'">'+msg+'</text>'}
for(let r of [210,420,630,840])s+='<circle cx="1000" cy="1000" r="'+r+'" fill="none" stroke="white" opacity=".26" stroke-width="2" stroke-dasharray="6 9"/>'
label(1000,994,'N   /   90°',22,ink);label(1000,1034,'CROWN ICE',31,ink)
for(let d of [
'M 1132 806 Q 1160 722 1250 740 T 1470 735',
'M 1470 735 Q 1530 687 1571 705 T 1642 555',
'M 739 962 Q 600 1042 632 1122 T 514 1275 Q 430 1250 388 1320 T 239 1350',
'M 656 869 Q 525 874 506 720 Q 466 634 320 680 T 198 622',
'M 480 700 Q 420 735 330 710 T 198 622',
'M 1094 1228 Q 1010 1280 1067 1418 T 975 1634 Q 918 1680 1002 1780',
'M 924 693 Q 810 627 906 528 T 922 372'
])for(let w of [8,5])s+='<path d="'+d+'" fill="none" stroke="'+(w===8?'#294955':'#75c6d6')+'" stroke-width="'+w+'"/>'
for(let e of edges){
 if(e.type==='shuttle')continue
 let [x,y]=pos[e.a],[u,v]=pos[e.b],w={road:8,track:5,trail:4}[e.type]
 let path='M'+x+' '+y+' Q'+((x+u)/2+(v-y)*.07)+' '+((y+v)/2-(u-x)*.07)+' '+u+' '+v
 for(let i of [0,1])s+='<path d="'+path+'" fill="none" stroke="'+(i?e.type==='road'?'#ffe09a':'#fff7dd':ink)+'" stroke-width="'+(i?w:w+4)+'" stroke-dasharray="'+({track:'15 7',road:'none',trail:'4 8'}[e.type])+'"/>'
}
for(let p of nodes){
 if(p.type==='station')continue
 let [x,y]=pos[p.id],c=colors[p.owner],t=p.type,a=t==='capital',b=t==='town',f=t==='front'
 let size=a?34:b?28:f?26:21
 let str=(a||b||f?'':p.id+'  ')+p.name
 let w=round(str.length*size*.56+24)
 s+='<g id="'+p.id+'" transform="translate('+x+' '+y+')"><title>'+p.id+' · '+p.type+' · '+p.name+'</title><g stroke="'+ink+'" stroke-width="5" fill="'+c+'">'
 s+=a?'<circle r="26"/><circle r="12" fill="'+ink+'"/>':f?'<path d="M0 -22L22 0 0 22 -22 0Z"/>':b?'<circle r="17"/>':t==='depot'?'<rect x="-13" y="-13" width="26" height="26"/>':t==='camp'?'<path d="M0 -16L16 12H-16Z"/>':'<path d="M-16 -12H16V6L0 18 -16 6Z"/>'
 s+='</g><rect x="'+(-w/2)+'" y="'+(a?30:21)+'" width="'+w+'" height="'+(size+12)+'" rx="7" fill="'+ink+'" opacity=".94"/>'
 label(0,(a?30:21)+size+1,str,size,c)
 s+='</g>'
}
function side(y,msg,size=26,c='#f7f2df'){label(2045,y,msg,size,c,'start')}
side(94,'SUNWARD   /   DIVIDE     +     02',24,'#ffdb82')
side(185,'Contested',72);side(265,'Frontier',72)
side(329,'Surface routes  /  North polar',29)
side(376,'5 km radius   •   10.47 km between capitals',22)
side(416,'Dotted rings   +60°   +30°   0°   −30°',23)
;['Breakwater Compact','Kiln League','Canopy Assembly'].forEach((v,i)=>{
 let k='CLA'[i],y=536+i*175
 side(y,k+'   /   '+v,32,colors[nodes.find(p=>p.id===k+0).owner])
 side(y+52,nodes.find(p=>p.id===k+0).name+'   ↔   '+nodes.find(p=>p.id===k+'S').name,24)
 side(y+94,'Capital                         Orbital station',22,'#a4bdc6')
})
side(1090,'FIELD KEY',26,'#ffdb82')
;['◉   Capital        ●   Town','■   Depot           ▲   Camp','▼   Outpost      ◆   Neutral front','━━   Highway     /     18 m/s','┄┄   Truck track   /   14 m/s','·····   Footpath      /     5 m/s'].forEach((m,i)=>side(1150+57*i,m,28))
side(1572,'FIRST CONTACT',26,'#ffdb82')
;['X1   Stillwater   /   lake bridge','Y1   Spindle   /   trestle','Z1   Reed Gate   /   causeway'].forEach((m,i)=>side(1636+i*52,m,27))
const sites=survey(edges,pos,land)
const world={...require('./build.cjs'),budget,sites}
fs.writeFileSync('world.json',JSON.stringify(world,null,2)+'\n')
for(let [id,[x,y]] of Object.entries(pos))if(!land[y*W+x])throw Error('water '+id)
side(1820,'433 sites   /   5 km radius',27,'#ffdb82')
side(1870,'388 local sites on the field layer.',24,'#a4bdc6')
side(1910,'Southern sites in locator list.',24,'#a4bdc6')
const layer=sites.filter(p=>p.lat>-50).map(p=>{
 let x=1000+7*(90-p.lat)*sin(p.lon*D),y=1000-7*(90-p.lat)*cos(p.lon*D)
 return '<circle class="local '+p.layer+'" cx="'+x.toFixed(1)+'" cy="'+y.toFixed(1)+'" r="6" stroke="#102630" stroke-width="2" fill="'+palette[p.layer]+'"><title>'+(p.label||p.id)+' · '+p.access+' via '+p.via+'</title></circle>'
}).join('')
let inset='<rect x="1550" y="1645" width="431" height="335" rx="24" fill="#0a202d" stroke="#567988" stroke-width="2"/>'
inset+='<text x="1580" y="1690" font-size="24" fill="#ffdb82">SOUTH   /   60° S</text>'
for(const [i,p] of sites.filter(p=>p.lat<-50).entries()){
 let x=1655+207*(i%2),y=1750+86*floor(i/2)
 inset+='<circle cx="'+x+'" cy="'+(y-16)+'" r="9" fill="'+palette[p.layer]+'"><title>'+p.access+' via '+p.via+'</title></circle><text text-anchor="middle" x="'+x+'" y="'+(y+17)+'" font-size="22">'+p.label+'</text>'
}
s+=inset
const split=s.indexOf('<g id="C0"')
const overlay=s.slice(0,split)+layer+s.slice(split)
for(let [name,svg] of [['Map',s],['Field',overlay.replace('433 sites   /   5 km radius','FIELD SITES').replace('388 local sites on the field layer.',Object.values(palette).map((c,i)=>'<tspan x="'+(2045+i%2*230)+'" y="'+(1870+floor(i/2)*44)+'" fill="'+c+'">● '+['Civil 99','Industry 78','Defence 66','Wild 145'][i]+'</tspan>').join('')).replace('Southern sites in locator list.','')]]){
 await sharp(Buffer.from(svg+'</svg>')).webp({quality:94}).toFile(name+'.webp')
}
const svg=overlay.replace(/data:image.*?"/,'relief.webp"').replace('2540 2000','2000 2000')+'</svg>'
require('./planner.cjs')(world,svg)
}
render()
