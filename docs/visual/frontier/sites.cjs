// Candidate survey points. Use the same projected curve as the road drawing.
const budget={hamlet:30,farm:45,mine:36,research:18,radio:24,service:24,checkpoint:36,bunker:30,wreck:40,cave:45,habitat:60}
const groups={civil:['hamlet','farm','service'],industry:['mine','research','radio'],defence:['checkpoint','bunker'],wild:['wreck','cave','habitat']}
const palette={civil:'#ffffbf',industry:'#65ebff',defence:'#ff9273',wild:'#abff91'}
function survey(edges,pos,land){
 const sites=[],D=Math.PI/180
 const group=t=>Object.keys(groups).find(g=>groups[g].includes(t))
 const used={...budget}
 const points=Object.values(pos)
 function add(type,x,y,via,access,label){
   let lat=90-Math.hypot(x-1000,y-1000)/7,lon=Math.atan2(x-1000,1000-y)/D
   const id=type+'-'+String(budget[type]-used[type]+1).padStart(2,'0')
   used[type]--
   sites.push({id,type,layer:group(type),lat:+lat.toFixed(4),lon:+lon.toFixed(4),via,access,label})
   points.push([x,y])
 }
 for(const [i,type] of ['research','cave','wreck','radio','mine','bunker'].entries()){
   let a=i*Math.PI/3
   add(type,1000+141*Math.sin(a),1000-141*Math.cos(a),['C8','X0','L8','Y0','A8','Z0'][i],'air / ice traverse',['Ice lab','Blue vault','Lost expedition','Weather mast','Ice core','Polar radar'][i])
 }
 for(const [i,type] of ['hamlet','mine','service','wreck','radio','research'].entries()){
   let lon=[-20,40,100,160,-140,-80][i]*D
   add(type,1000+1050*Math.sin(lon),1000-1050*Math.cos(lon),['C4','C3','L4','L3','A4','A3'][i],'sea / air',['Island market','Offshore rig','Airstrip','Sunken tug','Coast watch','Tide lab'][i])
 }
 const roads=edges.filter(e=>['road','track'].includes(e.type))
 let seed=1729
 const rand=()=> (seed=seed*16807%2147483647)/2147483647
 for(const t of ['service','checkpoint','hamlet','farm','mine','radio','research','bunker','wreck','cave','habitat']){
   let attempts=0
   while(used[t]){
     if(++attempts>50000)throw Error(t)
     const e=roads[Math.floor(rand()*roads.length)],u=.10+.8*rand()
     let [x,y]=pos[e.a],[b,c]=pos[e.b],dx=b-x,dy=c-y
     let offset=({service:9,checkpoint:6,hamlet:24,farm:48,mine:57,radio:66,research:60,bunker:33,wreck:75,cave:96,habitat:110}[t])*(.25+.75*rand())*(rand()<.5?-1:1)
     const q=.14*u*(1-u)+offset/Math.hypot(dx,dy)
     x=Math.round(x+dx*u+dy*q);y=Math.round(y+dy*u-dx*q)
     if(!land[y*2000+x]||points.some(([a,b])=>Math.hypot(x-a,y-b)<22))continue
     if(t==='farm'&&x>1270||t==='mine'&&x<800||t==='habitat'&&x>1480)continue
     add(t,x,y,e.a+'-'+e.b,['wild','defence'].includes(group(t))&&t!=='checkpoint'?'path':'spur')
   }
 }
 // Move a duplicate C3-C7 service stop to the otherwise empty scree approach.
 const stop=sites.find(p=>p.id==='service-15')
 const [x,y]=pos.C3,dx=pos.X2[0]-x,dy=pos.X2[1]-y
 const u=x+.5*dx+.035*dy,v=y+.5*dy-.035*dx
 if(!land[Math.round(v)*2000+Math.round(u)]||points.some(([a,b])=>Math.hypot(u-a,v-b)<22))throw Error('Check scree stop clearance')
 Object.assign(stop,{via:'C3-X2',lat:+(90-Math.hypot(u-1000,v-1000)/7).toFixed(4),lon:+(Math.atan2(u-1000,1000-v)/D).toFixed(4)})
 return sites
}
module.exports={survey,palette,budget}
