// Build with node docs/visual/haven/region.cjs. Metres east, north, above pad.
// Convert to zone X,Y,Z exactly once here.
const {roads,sites,dir,plan,district,pins,local}=require('./fit.cjs')
const region={roads:[],sites:[],river:plan.river.map(p=>dir(district(p)))}
for (const [name,width,...points] of roads) {
  const path=[points[0]]
  // Trim corners for the long chassis. Keep shared junctions coincident.
  for(let i=1;i<points.length-1;i++){
    const b=points[i]
    if(roads.filter(r=>r.includes(b)).length>1 || width<4 || name==='Port road'){path.push(b);continue}
    const trim=a=>{
      const l=Math.hypot(a[0]-b[0],a[1]-b[1])
      return b.map((x,k)=>x+(a[k]-x)*Math.min(.38,32/l))
    }
    const a=trim(points[i-1]), c=trim(points[i+1])
    for(let j=0;j<=6;j++){
      const t=j/6
      path.push(b.map((v,k)=>a[k]*(1-t)**2+2*v*t*(1-t)+c[k]*t*t))
    }
  }
  path.push(points.at(-1))
  region.roads.push({name,width,path:path.map(dir)})
}
let site
function begin(name,level,biome,point=sites[name]){
  site={name,level,biome,up:dir(point),models:[],signs:[],parts:[],people:[]}
  region.sites.push(site)
}
const stone='696f69', jade='208678', chalk='e4dec2', iron='344648', amber='ebac38',
  cedar='956344', glass='69bcb7', rust='ae532f', water='399caa'
function model(asset,e,n,y=0,scale=1,yaw=0){
  site.models.push({asset,p:[-e,y,n],scale,yaw})
}
function filter(e,n,service=false){
  model(service?'struct.sluice.service':'struct.reed.pump',e,n)
  part(e,n,.8,2.35,1.6,1.35,iron,'box','collision')
}
function sign(e,n,text,y=2.5){
  site.signs.push({p:[-e,y,n],text})
  part(e,n,y/2,.16,y,.16,iron)
  trim(e,n,-1.5,.18,3,.18,iron)
  trim(e,n,y,5.2,1.2,.2,iron)
  trim(e,n,y-.6,5.2,.09,.22,amber)
}
function part(e,n,y,w,h,d,color,kind='box',shape='block'){
  site.parts.push({p:[-e,y,n],size:[w,h,d],color,kind,shape})
}
function trim(e,n,y,w,h,d,color,shape){
  part(e,n,y,w,h,d,color,'',shape)
}
function drum(e,n,y,w,h,color,solid=false){
  part(e,n,y,w,h,w,color,solid?'box':'','round')
}
function floor(e,n,y,w,d,color,thick=.24){
  const a=Math.ceil(w/3.6), b=Math.ceil(d/3.6)
  for(let i=0;i<a;i++)for(let j=0;j<b;j++)
    part(e+w*((i+.5)/a-.5),n+d*((j+.5)/b-.5),y-thick/2,w/a+.025,thick,d/b+.025,color,'tread')
}
// The Blender kit exports collision in game axes. Only quarter turns here.
function hall(e,n,key){kit('reed_'+key,e,n)}
function kit(key,e,n,base=0,turns=0,scale=1){
 const cos=Math.round(Math.cos(turns*Math.PI/2)), sin=Math.round(Math.sin(turns*Math.PI/2))
 const piece=require('../../../art/structs/'+key+'.solids.json')
 model(piece.id,e,n,base,scale,90*turns)
 for(const {kind,center:[x,y,z],half,quat:[a,b,c,w]} of piece.solids){
   if(a||c||Math.abs(2*b*w-Math.round(2*b*w))>.00001)throw Error('non-cardinal solid '+key)
   const [width,height,depth]=half.map(v=>v*2*scale)
   const swap=(Math.abs(b*w)>.25)!==(cos===0)
   part(e-scale*(x*cos+z*sin),n+scale*(z*cos-x*sin),base+y*scale,
     swap?depth:width,height,swap?width:depth,iron,kind,'collision')
 }
}
function cargo(e,n){
 kit('common_crates',e,n)
 kit('common_drums',e,n-1.6)
}
function mast(e,n,h){
 part(e,n,h/2,.55,h,.55,iron)
 for(const y of [h-3,h-1])drum(e,n,y,3,.32,chalk)
 drum(e,n,h,1,.7,amber)
}
function person(def,e,n,to,height=0){
 const p={def:'npc.'+def,pos:[-e,height,n]}
 if(to)p.route=[[-to[0],height,to[1]]]
 site.people.push(p)
}
begin('Sluice Nine',14,'Gorge')
for(const side of [-1,1]){
 // Freight pull-offs, delineators and segmented crash rails
 floor(side*113,0,.1,29,28,stone)
 for(let k=0;k<5;k++)for(const n of [-1,1]){
   const e=side*(56+7*k)
   if(k===2 || k===3 || (side>0 && k===4))continue
   part(e,n*6,.5,5,.86,.28,iron)
   trim(e,n*6,1,5,.14,.32,amber)
 }
}
for(const e of [-118,-91,92,118])kit('common_lightmast',e,-12)
// River runs between -32 and +48 at tide height on the wire grid.
// Fourteen-metre Assembly ledges face inward, away from the two abutments.
for(const side of [-1,1]){
 const bank=side<0?-32:47
 for(const n of [-79,-65,-49,-34,22,38,54,70,84]){
   const falls=(side<0 && (n===-49||n===38||n===54)) || (side>0 && n===70)
   const toe=bank+Math.sin(n)*1.8
   kit(falls?'assembly_falls':'assembly_crag',toe,n,falls?-.54:-2.7+Math.cos(n),side,falls?1.1:1.38)
 }
}
sign(-106,-9,'SLUICE 09')
floor(-77,-14,0,4,3,stone)
sign(-77,-14,'INSPECTION')
sign(113,10,'SPILLWAY')
sign(78,14,'PUMP HOUSE')
sign(70,-28,'CONTROL')
floor(0,0,0,108,12,stone,.9)
floor(0,-11,-7,108,2.5,iron)
for(const s of [-1,1]){
  // Short spans follow the arch. Handrails have clear spaces between stanchions.
  for(let e=-51;e<=51;e+=6){
    part(e,5.95*s,.48,6.03,.96,.32,iron)
    trim(e,5.95*s,1,6.03,.12,.35,amber)
    const n=-11+s*1.23
    part(e,n,-6.54,6.03,.92,.14,iron,'box','collision')
    for(const h of [-6.91,-6.46,-6.06])trim(e,n,h,6.03,.102,.12,amber)
    for(const k of [-2.9,0])trim(e+k,n,-6.52,.13,1,.14,iron)
    trim(e,0,-1.22,6.08,.8,11.2,iron)
  }
  floor(s*76,0,0,44,12,stone)
  for(let i=0;i<28;i++) floor(s*(54.32+i*.64),-11,-7+(i+1)*.25,.66,3,stone,.42)
  floor(s*74,-8,0,4,10,stone)
  for(let i=0;i<9;i++)trim(s*(3+i*6),0,.04,3,.06,.18,chalk)
  for(let i=0;i<4;i++)cargo(s<0?-92+i*5:100+i*6,-19)
}
for(const side of [-1,1]){
 model('struct.reed.stairrail',side*63,-11,0,1,side===1?0:180)
 for(const e of [74,88,110])for(const n of [-4,4])trim(side*e,n,-10,1.6,19.6,1.6,stone)
}
for(const e of [-45,-15,15,45]){
 part(e,0,-9.5,5,17,15,stone)
 trim(e,0,-1.2,5.3,.6,15.5,amber)
 for(const s of [-1,1])trim(e,s*7.6,-8,2,18,.5,iron)
}
for(const e of plan.bridge.gates){
 part(e,0,-9,25,16,5,iron)
 for(let i=1;i<=6;i++)trim(e,-2.65,-2*i,24,.35,.4,stone)
 model('struct.reed.jets0',e,0)
 model('struct.reed.winch',e,0)
}
floor(62,-20,0,13,13,stone,.7)
floor(85,22,0,30,33,stone,.55)
for(const e of [57,67,73,82])part(e,-20,-7,2,13,2,stone)
for(const side of [-1,1]){
  for(const e of [59,65,71,77,83,89]){
    part(side*e,0,-9,2,17,11,stone)
    trim(side*e,0,-1,4,1.4,11.8,iron)
  }
}
for(const e of [-45,-15,15,45]){
  for(const n of [-7.25,7.25]){
    part(e,n,1,3,2,1.5,stone)
    drum(e,n,2.4,1.2,.95,amber)
  }
  // Supports below the walk stop short of the pedestrian channel.
  trim(e,-9,-7.5,1.3,.6,7,iron)
}
hall(62,-20,'control')
hall(85,29,'waterworks')
mast(115,33,21)
filter(80,24,true)
for(const e of [74,96]){
 drum(e,27,2,3.5,4,jade,true)
 for(const y of [.4,2.4,3.8])drum(e,27,y,3.7,.2,chalk)
 trim(e,28,4.2,.4,.4,9,amber)
}
for(const e of [57,67])trim(e,-20,6,1,10,1,iron)
for(const k of [-1,1]){
 trim(62,-20+k*6.25,8,12.4,2,.25,glass)
 trim(62+k*6.25,-20,8,.25,2,12.4,glass)
}
trim(65,-18,15,.26,6,.26,iron)
for(const e of [76,94])drum(e,29,8,6,4,jade)
for(let j=0;j<3;j++)trim(62,-20,11+j*.7,13,.65,13,[iron,glass,amber][j])
// The east landing crosses in front of the south-facing tower entrance.
floor(64,-28,0,24,4,stone)
floor(74,-19,0,4,16,stone)
begin('Reedmarket',0,'Lantern')
sign(11,-35,'REEDMARKET')
sign(-4,-4,'HULL MARKET')
sign(18,-4,'BUS  •  PORT')
sign(-46,6,'LANTERN')
sign(31,-17,'FILTERS')
sign(22,4,'PUMP SHOP')
model('struct.reed.hull',-22,7)
for(const e of [-31,-25,-19,-13]){
 for(const n of [2,12])model('struct.reed.drape',e,n,0,1,n>7?180:0)
}
for(const [i,[e,n]] of [[48,-15],[49,-16],[46,-16],[53,-25],[51,-26],[54,-27],[44,-31],[45,-32]].entries())
  model('struct.lantern.lily',-e,n,-1.38,1.15+.24*(i%3),i*137)
filter(20,13,true)
filter(20,16)
// Timber pilings and quay cleats on the water side.
for(let e=-57;e<=-9;e+=6)for(const n of [-10.8,-5.2]){
 part(e,n,-1.65,.36,4,.36,cedar)
 drum(e,n,.47,.52,.28,iron)
}
floor(-29,-8,.24,62,6,cedar)
floor(-22,5,.24,28,21,cedar)
for(let i=0;i<31;i++)trim(-59+i*2,-8,.252,.06,.02,6,iron)
for(let i=0;i<14;i++)trim(-35+i*2,5,.252,.055,.02,21,iron)
for(let i=0;i<6;i++)trim(-37+i*3,-8,.28,1,.04,.2,chalk)
for(const e of [-33,-24,-16])for(const n of [-2,13])part(e,n,-1.65,.36,3.4,.36,cedar)
floor(-26,-22,.24,32,7,cedar)
floor(-16,-15,.24,4,9,cedar)
for(let i=-6;i<=6;i++){
 const e=-22+i*2
 for(const s of [-1,1]){
  part(e,7+s*7.7,2.7,.24,5,.3,iron)

 }
}
for(const e of [-31,-25,-19,-13])for(const n of [2,12]){
 part(e,n,1,4,1.45,1.6,cedar,'box','collision')
 model('struct.reed.stall',e,n,.24,1,n>7?180:0)
}
floor(3,-9,.24,10,5,cedar)
hall(27,15,'repair')
floor(-39,22,.24,4,17,cedar)
hall(-38,34,'stilts')
for(const e of [42,49]){drum(e,18,3,5,6,chalk,true);drum(e,18,5,5.2,.7,jade)}
part(-32,-28,-.82,14,1.18,4,iron)
for(const s of [-1,1])part(-32,-28+s*1.9,-.04,14,.46,.22,cedar)
for(const n of [-1,1])for(const e of [-36,-28])part(e,-22+n*3,-1.85,.44,4,.44,cedar)
cargo(-32,-28)
kit('common_crab_pots',-23,-24,.24)
kit('common_skiff',-46,-25,-1.26)
for(const [e,n] of [[-52,-18],[-49,-21],[-57,-27],[-54,-22],[-42,-30],[-46,-34]])
  kit(e%2?'common_reeds':'common_reeds_flower',e,n,-1.54)
for(const e of [-39,-28,-12])kit('assembly_lamp',e,-5.5,.24)
kit('common_lightmast',33,-25)
cargo(28,-21)
kit('compact_truck',23,-23)
trim(23,-27.13,2.1,2.48,1.95,.15,amber)
for(const e of [21.73,24.27]){
 trim(e,-20.17,1.76,.08,1.28,1.52,amber)
 trim(e,-20.62,2.19,.12,.1,.32,iron)
}
for(let j=0;j<4;j++){
 trim(23,-27.22,1.6+j*.32,2.1,.06,.08,iron)
 trim(37+j*3,-22,.06,.14,.08,7,chalk)
}
for(const e of [16,21])part(e,-6,1.7,.3,3.4,.3,iron)
trim(18.5,-6,3.45,6,.32,3,amber)
person('nera',-31,10,null,.24)
person('haven.trader',-25,4,[-17,4],.24)
person('workbench',25,18)
person('haven.tech',30,14,[30,19])
person('haven.porter',-14,-7,[-25,-7],.24)
person('haven.grower',-32,7,[-19,7],.24)
person('haven.rigger',-36,-22,[-19,-22],.24)
person('haven.courier',14,-18,[20,-18])
begin('High Leaf',24,'Mistwood')
sign(-50,8,'HIGH LEAF')
sign(-68,-14,'CROWN TRAIL')
sign(-22,-9,'SUPPLY')
hall(-24,23,'bunks')
hall(24,-24,'watch')
kit('assembly_lamp',16,-16)
kit('assembly_lamp',-11,15)
for(const e of [17,27])for(const n of [8,16])part(e,n,7,.9,14,.9,iron)
for(let i=0;i<56;i++)floor(9+i*.32,5,.25*(i+1),.35,2.8,cedar)
floor(22,12,14,14,12,chalk)
drum(22,12,18,15,.55,jade)
for(let j=0;j<12;j++){
 const a=j*Math.PI/6
 part(22+6*Math.sin(a),12+5*Math.cos(a),16,.2,4,.2,jade)
}
drum(22,12,18.45,12,.42,chalk)
model('struct.reed.blind',22,12)
mast(22,12,25)
cargo(-14,-9)
begin('Spore',6,'Mistwood')
sign(44,51,'SPORE')
sign(29,7,'LOAD BAY')
sign(-8,10,'SAMPLES')
hall(-13,26,'glasshouse')
for(let j=0;j<10;j++){
  const e=-32+j*4.2
  for(const n of [21,24,27,30])trim(e,n,7.7-.09*(n-25.5)**2,4.15,.45,3.2,glass)
  trim(e,26,7.9,.22,.25,5,chalk)
}
hall(30,23,'packing')
kit('assembly_fernbed',-25,29)
kit('assembly_fernbed',-3,29)
kit('assembly_lamp',15,14)
kit('common_lightmast',33,-11)
for(const e of [-31,-7]){
 const n=e===-31?-14:-24
 drum(e,n,.9,19,1.8,jade,true)
 drum(e,n,1.86,18,.22,water)
 for(let k=0;k<4;k++)drum(e,n,2+k*.06,14-k*3,.12,k%2?rust:chalk)
}
cargo(24,-8)
filter(37,21,true)
filter(37,24)
filter(19,-8)
person('workbench',30,27)
const assembly=pins.find(p=>p.zone==='assembly').game
begin('Survey dispatch',0,'Lagoon',local(dir(assembly),[-94,0]))
sign(-11,-5,'CANOPY')
sign(-33,24,'REEDMARKET')
sign(10,-14,'SPORE')
sign(19,11,'SURVEY')
hall(0,28,'survey')
kit('common_crates',4,30)
kit('common_drums',-4,28)
sign(-4,21,'SAMPLES')
kit('assembly_fernbed',0,37)
kit('assembly_lamp',-8,20)
kit('assembly_lamp',8,20)
cargo(12,18)
filter(5,25,true)
for(const e of [-21,7]){
  part(e,10,3,.55,6,.55,jade)
  drum(e,10,6,3,.6,chalk)
}
// Export the visual plan to Blender. Runtime data keeps only asset placements
// and gameplay shapes. Split by role so turning off the flow leaves the dam intact.
const batches=[]
for(const [i,zone] of region.sites.entries()){
 site=zone
 const key=['crossing','wharf','lookout','filters','dispatch'][i]
 let batch, cost=0, index=0
 for(const p of zone.parts){
   if(p.shape==='collision')continue
   const tris=p.shape==='round'?60:12
   if(!batch || cost+tris>1480){
     batch={key:key+index++,label:zone.name,level:site.level,parts:[]}
     batches.push(batch)
     model('struct.reed.'+batch.key,0,0)
     cost=0
   }
   batch.parts.push(p)
   cost+=tris
 }
 zone.parts=zone.parts.filter(p=>p.kind).map(({p,size,kind})=>({p,size,kind}))
}
if(process.argv.includes('--art')){
 process.stdout.write(JSON.stringify(batches))
 return
}
const output=require('path').resolve(__dirname,'../../../server/internal/terrain/southeast.json')
const json=JSON.stringify(region,(_,v)=>typeof v==='number'?+v.toFixed(10):v)
require('fs').writeFileSync(output,json.replaceAll('},{','},\n{')+'\n')
