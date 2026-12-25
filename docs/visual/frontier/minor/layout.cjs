// Candidate layouts in metres. The atlas remains the source of location IDs.
const w=require('../world.json'), original=require('../approaches/layouts.json')
const assert=require('node:assert/strict')
const {atan2,cos,sin,PI,round,abs,min,max,hypot}=Math
const library={
 hamlet:'Bakehouse|Homes|Pump tank|Market canopy|Workshop|Garden beds',
 farm:'Dryer|Violet beds|Water tank|Crop beds|Load canopy|Seed shed',
 service:'Repair bay|Fuel canopy|Tank|Tyre racks|Crew cabin|Solar array',
 checkpoint:'Scanner mast|Inspection bay|Guard cabin|Barrier racks|Search canopy|Radio mast',
 research:'Sample lab|Glass dome|Test pool|Field tent|Solar array|Stores',
 radio:'Signal mast|Battery hut|Solar array|Backup mast|Parts racks|Crew tent',
 mine:'Hoist|Ore bins|Crusher hall|Drill rig|Repair bay|Spoil rocks',
 bunker:'Lookout|Rock berm|Radio mast|Shelter|Vent stack|Rock screen',
 wreck:'Hull wreck|Engine wreck|Cargo bins|Wing wreck|Rocks|Debris',
 cave:'Cave mouth|Outcrop|Quartz rocks|Upper rocks|Stream pool|Crystal seam',
 habitat:'Water pool|Reed beds|Tracks|Grove|Salt rocks|Herd',
 'research-01':'Ice lab|Sample tent|Solar array|Ice cores|Beacon mast|Ice rocks',
 'cave-01':'Blue vault|Ice spires|Crevasse|Quartz rocks|Ice shelf|Marker mast',
 'wreck-01':'Crawler wreck|Lost tent|Case racks|Sled wreck|Ice rocks|Drift',
 'radio-01':'Weather mast|Heater hut|Solar array|Gauge mast|Bunks|Ice rocks',
 'mine-01':'Core drill|Sample tent|Core racks|Power shed|Beacon mast|Ice rocks',
 'bunker-01':'Radar dome|Bunker|Solar array|Relay mast|Ice berm|Stores',
 'hamlet-01':'Market canopy|Fish shed|Homes|Fruit racks|Watch mast|Stores',
 'mine-02':'Rig hoist|Ore bins|Crew hall|Fuel tank|Crane|Landing bay',
 'service-01':'Hangar|Fuel tank|Beacon mast|Stores|Crew cabin|Wind mast',
 'wreck-02':'Tug wreck|Cab wreck|Reef rocks|Cargo bins|Prop wreck|Reef shelf',
 'radio-02':'Coast mast|Watch hut|Solar array|Radar dome|Cliff rocks|Power shed',
 'research-02':'Tide lab|Glass dome|Test pool|Pump shed|Gauge mast|Sample racks'
}
const sites=w.sites.filter(s=>!original[s.id])
const D=PI/180
function environment(s){
 if(s.label)return s.lat>0?'Polar':'Ocean'
 if(s.lat>30)return 'Alpine'
 if(s.lat< -28)return 'Lowland'
 return s.lon>60?'Ochre':s.lon< -60?'Forest':'Meadow'
}
// Aim the access reservation at the nearest point on the local endpoint chord.
// The engine must fit this to the generated road and terrain.
function entry(s){
 const points=s.via.split('-').map(id=>{
  const n=w.nodes.find(v=>v.id===id)
  return [((n.lon-s.lon+540)%360-180)*cos(s.lat*D),n.lat-s.lat]
 })
 if(points.length===1)return 0
 const [[x,y],[a,b]]=points,u=a-x,v=b-y,t=max(0,min(1,-(x*u+y*v)/(u*u+v*v)))
 return (round(atan2(x+u*t,-y-v*t)/(PI/2))+4)%4
}
function layout(s){
 const key=s.label?s.id:s.type
 let seed=[...s.id].reduce((a,c)=>(a*131+c.charCodeAt(0))%2147483647,381)
 const rand=()=> (seed=seed*16807%2147483647)/2147483647
 const q=entry(s), rot=([x,y])=>[[x,y],[-y,x],[-x,-y],[y,-x]][q]
 const small=s.access==='path'||s.access==='air / ice traverse'
 const water=s.access==='sea / air',strip=s.id==='service-01'
 const width=strip?12:small||water?2.5:7
 const labels=library[key].split('|')
 const sequence=[0,1,2,3,4,5]
 for(let i=5;i>0;i--){
  const j=Math.floor(rand()*(i+1))
  ;[sequence[i],sequence[j]]=[sequence[j],sequence[i]]
 }
 const pads=labels.map((name,i)=>{
  const slot=sequence[i],side=slot%2?1:-1,row=Math.floor(slot/2)-1
  const x=side*((strip?16:14)+2*floorRand(strip?4:5)),y=row*24+2*(floorRand(3)-1)
  const size=/mast|stack/i.test(name)?[6,6,14+2*floorRand(5)]:
   /tank|dome/i.test(name)?[10,10,8]:
   /Hoist|drill|crane/i.test(name)?[12,10,14]:
   /beds|pool|tracks|array|herd|drift|crevasse/i.test(name)?[16,12,1]:
   /racks|bins|debris/i.test(name)?[10,8,2]:
   [12+2*floorRand(3),10+2*floorRand(2),/tent/i.test(name)?4:6+2*floorRand(2)]
  const [e,n]=rot([x,y]),[a,b,h]=size
  return [name,e,n,q%2?b:a,q%2?a:b,h]
 })
 function floorRand(n){return Math.floor(rand()*n)}
 const end=strip?46:water?38:34
 const organic=s.layer==='wild'||s.access==='path'
 const lanes=[organic?[width,...[[0,-46],[sideOffset(),-31],[0,-13],[sideOffset(),4],[0,15],[sideOffset(),32]].map(rot)]:[width,rot([0,-46]),rot([0,end])]]
 function sideOffset(){return floorRand(7)-3}
 const side=rand()<.5?1:-1
 for(const sign of (organic||rand()<.55?[side]:[side,-side])){
  const rim=sign*(34+2*floorRand(3))
  if(organic)lanes.push([2.5,lanes[0][1],...[[rim*.8,-40],[rim,-32],[rim+sideOffset()*.5,2],[rim,17],[rim,37],[9*sign,40]].map(rot),lanes[0].at(-1)])
  else lanes.push([2.5,...[[0,-36],[rim,-36],[rim,36],[0,36],[0,32]].map(rot)])
 }
 if(organic)lanes.push([2.5,lanes[0][3],rot([-side*16,-12]),rot([-side*30,-14])])
 else for(let y of [-12,12])lanes.push([2.5,rot([-side*(18+2*floorRand(6)),y]),rot([side*38,y])])
 const record={id:s.id,via:s.via,access:s.access,environment:environment(s),study:key,quarterTurns:q,pads,lanes}
 for(const [name,x,y,a,b] of pads){
  for(const [other,u,v,c,d] of pads)if(name!==other)assert(abs(x-u)>=(a+c)/2||abs(y-v)>=(b+d)/2,s.id)
  for(const [width,...points] of lanes)for(let i=1;i<points.length;i++){
   const [p,r]=points[i-1],[t,l]=points[i]
   for(let j=0;j<=100;j++)assert(hypot(max(0,abs(p+(t-p)*j/100-x)-a/2),max(0,abs(r+(l-r)*j/100-y)-b/2))>=width/2,s.id+' '+name)
  }
 }
 return record
}
const records=sites.map(layout)
assert.equal(records.length,383)
module.exports={records,sites,library}
if(require.main===module){
 require('node:fs').writeFileSync('layouts.json','[\n'+records.map(r=>JSON.stringify(r)).join(',\n')+'\n]\n')
 console.log(records.length+' layouts verified')
}
