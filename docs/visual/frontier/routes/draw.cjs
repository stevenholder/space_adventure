// Run from routes/ with the directory containing the two survey outputs.
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const root=process.argv[2],{ways,bridges}=JSON.parse(fs.readFileSync(root+'/ways.json'))
const land=fs.readFileSync(root+'/land.bin'),{nodes,edges,sites}=require('../world.json')
assert.equal(land.length,54000000)
const index=a=>Object.fromEntries(a.map(x=>[x.id||x.ID,x]))
const V=index(nodes),S=index(sites),W=index(ways),R=5000,D=Math.PI/180
const {sin,cos,asin,atan2,round,hypot,min,max,abs,floor}=Math
const dot=(a,b)=>a.reduce((n,v,i)=>n+v*b[i],0),unit=a=>a.map(v=>v/hypot(...a))
const dir=({lon:x,lat:y})=>[sin(x*D)*cos(y*D),cos(x*D)*cos(y*D),sin(y*D)]
const dist=(a,b)=>2*R*asin(min(1,hypot(...a.map((v,i)=>v-b[i]))/2))
function sample(a){
 const x=round((atan2(a[0],a[1])/D+180)/.06)%6000,y=min(2999,round((90-asin(a[2])/D)/.06))
 const i=(y*6000+x)*3
 return [land.readInt16LE(i)/10,land[i+2]]
}
function near(w,d){
 let best=Infinity,p
 for(const q of w.Points){let m=dist(q.Dir,d);if(m<best){best=m;p=q}}
 return p
}
function measure(w){
 let prev=w.Points[0],m=0
 for(const p of w.Points){m+=dist(prev.Dir,p.Dir);p.m=m;prev=p}
 w.m=m
}
ways.forEach(measure)
for(const s of sites){
 if(W[s.id])continue
 let a=V[s.via]?dir(V[s.via]):near(W[s.via],dir(s)).Dir,b=dir(s)
 const air=!!V[s.via],n=air?160:1
 if(!air)assert(dist(a,b)<12)
 const Points=Array.from({length:n+1},(_,i)=>{
 const Dir=unit(a.map((v,j)=>v*(1-i/n)+b[j]*i/n))
 return {Dir,H:sample(Dir)[0]}
 })
 let w={ID:s.id,Points,Kind:air?'expedition':'roadside',Width:0}
 measure(w);ways.push(w);W[s.id]=w
}
const stories={
 coast:['Rescue convoy','Paired blue lamps lead to a culvert.','Medics trade cases in a gravel bay.','An empty stretcher marks the last pickup.'],
 kiln:['Ore shift','Dust hangs behind the last hauler.','Fitters jack a truck off the hardtop.','A cold wheel hub lies beside a distress flag.'],
 grove:['Canopy freight','Rain drums on a white route arch.','A courier collects samples from a field crew.','Shelved vials wait under a folded awning.'],
 shelf:['Whiteout','Snow poles chatter in the wind.','A plow opens the next passing bay.','A survey sled stands frozen in drift lines.'],
 scree:['Quarry watch','Loose stone ticks down a cut face.','A spotter waves a loaded crawler through.','The shelter lamp flashes above fresh rubble.'],
 timber:['Timber pass','Saw cuts glisten in wet bark.','A crew stacks branches as grazers cross.','Hoofprints fill an abandoned loading bay.'],
 delta:['Tide line','A tide staff rattles in the reeds.','A sluice keeper clears a nest of driftwood.','The flood line climbs past a tied skiff.'],
 wash:['Recovery run','Scour marks reveal an old flood.','Salvagers winch a drone up the bank.','A line of damp crates leads out of sight.'],
 trail:['Moraine patrol','Pebbles scrape under a ledge.','Two scouts shelter in the lee of a boulder.','Tracks turn back below the ridge.'],
 stairs:['Salvage lift','A cable hums over a stair landing.','A crew lowers parts into the cut.','An empty sling sways against the wall.'],
 board:['Reed walk','A loose board taps against a pile.','A warden kneels to read fresh tracks.','Water birds settle on the vacant handrail.'],
 lake:['Outlet inspection','Amber reflectors lead to the abutment.','A crew tests bearings below passing trucks.','A dropped torch shines through the grating.'],
 truss:['Under the span','Wind sings through open steel.','Mechanics shelter a turbine under the deck.','An idle hoist points toward the haul road.'],
 causeway:['River trade','A mooring chain knocks against a pile.','A crane lifts cargo from a shallow barge.','Tied fenders hang over an empty berth.'],
 spur:['Last delivery','Tire grooves peel away from the road.','A guide signals a truck into a turnaround.','A torn manifest catches on a post.'],
 path:['Quiet passage','Small tracks disappear into brush.','Grazers pause as a distant engine passes.','The herd has fled, leaving trampled grass.'],
 polar:['Ice traverse','A marker pole vanishes in blowing snow.','A team probes the next pressure ridge.','Two flares mark the retreat to firm ice.'],
 sea:['Island landing','Foam reveals a submerged rock shelf.','A skiff brings sealed cases ashore.','A storm line has pulled the float loose.']
}
const features=['glacier shelf','talus ramp','timber pass','levee','wash road','moraine path','salvage stairs','reed walk','lake bridge','truss bridge','delta causeway','quarry cut']
const pick=['shelf','scree','timber','delta','wash','trail','stairs','board','lake','truss','causeway','scree']
const local={
 research:'A field tech reads a sampling mast.',cave:'A draft stirs loose grit at the mouth.',wreck:'A beacon chirps beneath torn panels.',radio:'An operator raises a folding aerial.',mine:'A loaded cart clatters over a joint.',bunker:'A lookout shutters a signal lamp.',hamlet:'A resident pulls washing off the line.',service:'A mechanic tests a repaired pump.',checkpoint:'A guard checks the last cargo seal.',farm:'A grower flushes an irrigation pipe.',habitat:'A small flock scatters from the hollow.'
}
function data(w){
 const id=w.ID,s=S[id],e=edges.find(q=>q.a+'-'+q.b===id),k=w.Kind,via=s?.via
 const from=s?V[via]?.name||via:V[e.a].name,to=s?s.label||id:V[e.b].name
 const scene=s?(k==='expedition'?(s.access.includes('ice')?'polar':'sea'):s.access):
 pick[features.indexOf(e.feature)]||({C:['coast','timber','trail'],L:['kiln','scree','stairs'],A:['grove','delta','board']})[id[0]][['road','track','trail'].indexOf(k)]
 const turns=sites.filter(q=>q.via===id).map(q=>({id:q.id,m:round(near(w,W[q.id].Points[0].Dir).m)})).sort((a,b)=>a.m-b.m)
 const spans=bridges.filter(q=>q.Way===id).map(q=>({start:round(near(w,q.A.Dir).m),end:round(near(w,q.B.Dir).m),length:round(dist(q.A.Dir,q.B.Dir)),width:q.Width,water:+q.Water.toFixed(1)}))
 const cues=[]
 if(!['expedition','roadside'].includes(k)&&w.m>=270){
 const n=Math.ceil(w.m/255)
 for(let i=1;i<n;i++){
 let m=round(w.m*i/n)
 if(spans.some(b=>m>=b.start-20&&m<=b.end+20)||turns.some(t=>abs(t.m-m)<60))continue
 cues.push({m,mode:i%2?'trace':'discovery'})
 }
 }
 return {id,from,to,via,kind:k,width:w.Width,length:round(w.m),scene,turns,spans,cues,arrival:local[s?.type]}
}
const rows=ways.map(data)
fs.mkdirSync('sheets',{recursive:true})
fs.writeFileSync('guide.json',JSON.stringify({stories,rows},null,1)+'\n')
const ink='#0b202a',gold='#ffd377',blue='#85e4ee',cream='#fff4db',red='#ff8857'
const text=(x,y,s,size=21,c=cream,b=500,anchor='start')=>'<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+size+'" font-weight="'+b+'" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>'
const path=(pts,c,width,dash='')=>'<polyline fill="none" stroke-linejoin="round" stroke="'+c+'" stroke-width="'+width+'" stroke-dasharray="'+(dash||'none')+'" points="'+pts.map(p=>p.map(round).join(',')).join(' ')+'"/>'
const dotAt=([x,y],r,c)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+ink+'" stroke-width="3"/>'
const box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
async function draw(r){
 const w=W[r.id],P=w.Points,a=P[0].Dir,b=P.at(-1).Dir
 const mid=unit(a.map((v,i)=>v+b[i])),u=unit(b.map((v,i)=>v-a[i]))
 const v=unit(u.map((_,i)=>u[(i+1)%3]*mid[(i+2)%3]-u[(i+2)%3]*mid[(i+1)%3]))
 const proj=({Dir:d})=>[dot(d,u)*R,-dot(d,v)*R]
 const X=P.map(p=>proj(p)[0]),Y=P.map(p=>proj(p)[1])
 const cx=(max(...X)+min(...X))/2,cy=(max(...Y)+min(...Y))/2
 const scale=max((max(...X)-min(...X))/1100,(max(...Y)-min(...Y))/420,.24)
 const xy=p=>{let [x,y]=proj(p);return [660+(x-cx)/scale,446+(y-cy)/scale]}
 const pixels=Buffer.alloc(640*300*3),prev=new Float32Array(640)
 for(let j=0;j<300;j++){
 let last
 for(let i=0;i<640;i++){
 let x=cx+(i-320)*scale*2,y=cy+(j-150)*scale*2,z=Math.sqrt(R*R-x*x-y*y)
 let d=mid.map((m,k)=>(m*z+x*u[k]-y*v[k])/R)
 const [h,water]=sample(d)
 let shade=1+.28*Math.tanh(((i?h-last:0)+(j?h-prev[i]:0))/max(scale*1.5,1))
 if(i&&floor(h/20)!==floor(last/20)||j&&floor(h/20)!==floor(prev[i]/20))shade*=.78
 prev[i]=last=h
 let t=min(1,max(0,h/220)),color=water?[28,111,143]:[82+106*t,111+55*t,89+46*t]
 if(abs(d[2])>.85&&!water)color=[139,163,167]
 for(let k=0;k<3;k++)pixels[(j*640+i)*3+k]=min(255,round(color[k]*shade))
 }}
 let relief=await sharp(pixels,{raw:{width:640,height:300,channels:3}}).resize(1280,600).png().toBuffer()
 let s=text(42,46,'SUNWARD   /   ROUTE SURVEY      •      '+r.id.toUpperCase(),20,blue,700)
 s+=text(40,111,r.from+'   →   '+r.to,50,cream,700)
 const exp=r.kind==='expedition',direct=r.kind==='roadside'
 s+=text(1750,55,r.kind.toUpperCase()+(r.width?'    /    '+r.width+' m CLEAR':'    /    REFERENCE'),23,gold,700,'end')
 s+=text(1750,109,r.length+' m',40,cream,650,'end')
 s+='<clipPath id="tile"><rect x="20" y="146" width="1280" height="600"/></clipPath><g clip-path="url(#tile)">'
 for(let arm of ways){
 if(arm===w||!arm.Width)continue
 const pts=arm.Points
 if(dist(pts[0].Dir,mid)>scale*880+arm.m)continue
 const line=pts.map(xy)
 s+=path(line,ink,6)+path(line,arm.ID===r.via||S[arm.ID]?.via===r.id?blue:'#a7bdad',3)
 }
 const line=P.map(xy)
 s+=path(line,ink,12)+path(line,cream,7,exp||direct?'12 10':'')
 for(const q of bridges.filter(q=>q.Way===r.id)){
 let pts=[xy(q.A),xy(q.B)]
 s+=path(pts,ink,21)+path(pts,red,15)+path(pts,ink,6,'3 7')
 }
 for(const q of r.cues){
 let pt=xy(P.find(p=>p.m>=q.m)||P.at(-1))
 s+=dotAt(pt,q.mode==='trace'?5:9,gold)
 }
 let labels=[]
 for(const [i,q] of r.turns.entries()){
 let pt=xy(W[q.id].Points[0]),x=pt[0],y=pt[1]+(i%2?48:-48)
 for(let trial=0;trial<20&&labels.some(l=>hypot(l[0]-x,l[1]-y)<39);trial++)y+=i%2?40:-40
 labels.push([x,y])
 s+=path([pt,[x,y]],ink,4)+dotAt(pt,6,blue)+dotAt([x,y],18,blue)+text(x,y+7,i+1,20,ink,700,'middle')
 }
 for(let [p,l] of [[line[0],'A'],[line.at(-1),'B']]){
 let x=p[0]+(l==='A'?-32:32)
 s+=dotAt(p,7,cream)+dotAt([x,p[1]],20,cream)+text(x,p[1]+8,l,22,ink,700,'middle')
 }
 let bar=[1000,500,250,100,50,25].find(m=>m/scale<185)||25
 let ang=atan2(u[2],v[2])/D
 s+='</g>'+box(41,670,235,59,ink)+path([[57,712],[57+bar/scale,712]],cream,5)+text(57,700,bar+' m',19)
 s+=dotAt([1235,211],47,ink)+text(1235,196,'N',17,blue,700,'middle')+'<path transform="translate(1235 222) rotate('+ang+')" d="M0 -21 L12 16 L0 9 L-12 16Z" fill="'+cream+'"/>'
 s+=text(1340,181,r.via?'ARRIVAL   /   '+r.id.toUpperCase():'TURNOUTS   /   FROM A',20,blue,700)
 r.turns.forEach((q,i)=>{let y=225+i*36
 s+=text(1342,y,i+1,20,blue,700)+text(1390,y,q.id,22)+text(1745,y,q.m+' m',21,gold,500,'end')})
 if(!r.turns.length)s+=text(1340,231,r.via?S[r.id].access.toUpperCase():'No mapped turnouts',22)
 if(r.via)s+=text(1340,281,exp?'Air bearing only':direct?'Within 12 m of the route':'From junction on '+r.via,21,gold)
 if(r.turns.length<9){
 const offset=r.via&&!exp?rows.find(t=>t.id===r.via).turns.find(t=>t.id===r.id).m:null
 s+=text(1340,545,offset!==null?'TURN OFF AT '+offset+' m':exp?'EXPEDITION ONLY':'PROPOSED STOPS',20,blue,700)
 s+=text(1340,588,exp?'Check the landing before descent.':r.cues.length?r.cues.filter(c=>c.mode==='discovery').length+' discoveries   /   '+r.cues.filter(c=>c.mode==='trace').length+' traces':'Let the destination draw attention.',21)
 const pos=p=>(asin(p.Dir[2])/D).toFixed(4)+'°,   '+(atan2(p.Dir[0],p.Dir[1])/D).toFixed(4)+'°'
 s+=text(1340,637,'A     '+pos(P[0]),19)+text(1340,670,'B     '+pos(P.at(-1)),19)
 }
 s+=text(1340,727,r.spans.length?'BRIDGE    '+r.spans[0].start+' – '+r.spans[0].end+' m':'NO SURVEYED SPAN',21,red,700)
 const H=P.map(p=>p.H),low=min(...H),high=max(...H)
 s+=text(42,804,(exp||direct?'GROUND':'WAY')+' HEIGHT    /    '+low.toFixed(1)+' – '+high.toFixed(1)+' m ASL',20,blue,700)
 for(let y of [855,920,985])s+=path([[45,y],[880,y]],'#34515c',2)
 s+=path(P.map(p=>[45+835*p.m/w.m,985-130*(p.H-low)/max(1,high-low)]),gold,5)
 for(let i=0;i<=4;i++)s+=text(45+835*i/4,1021,round(w.m*i/4)+' m',18,cream,500,i===0?'start':i===4?'end':'middle')
 let [label,trace,live,cut]=stories[r.scene]
 s+=text(940,804,'FIELD STUDY    /    '+label.toUpperCase(),20,blue,700)
 ;[['TRACE',trace],['ACTIVE',live],['DISRUPTED',cut],['ARRIVAL',r.arrival||'Match traffic to the receiving stockpile.']].forEach(([l,m],i)=>{
 s+=text(940,858+i*51,l,18,gold,700)+text(1090,858+i*51,m,22)})
 s+=box(0,1057,1780,73,'#102f3d')+text(42,1102,'IVORY   '+(exp||direct?'Bearing':'Selected way'),19)+text(330,1102,'CYAN   Related way',19,blue)+text(610,1102,'ORANGE   Bridge',19,red)+text(888,1102,'GOLD   Proposed trace / discovery',19,gold)+text(1740,1102,'20 m contours   •   5 km radius',19,cream,500,'end')
 const svg=Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1780" height="1130">'+s+'</svg>')
 await sharp({create:{width:1780,height:1130,channels:3,background:ink}}).composite([{input:relief,left:20,top:146},{input:svg}]).webp({quality:88}).toFile('sheets/'+r.id+'.webp')
}
async function render(){
 for(let r of rows)if(!process.argv[3]||process.argv.slice(3).includes(r.id))await draw(r)
}
render().catch(e=>{console.error(e);process.exitCode=1})
