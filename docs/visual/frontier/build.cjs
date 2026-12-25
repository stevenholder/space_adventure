const fs=require('fs'),{sin,cos,acos,PI,hypot,abs,round,min,max}=Math,D=PI/180,R=5000
const nodes=[],edges=[],ids={},factions=['compact','league','assembly']
function add(id,name,type,owner,lon,lat){
 let p={id,name,type,owner,lon:(lon+540)%360-180,lat}
 nodes.push(p);ids[id]=p
}
let names=[
'Haven Lock|Rime Bay|Sailbank|Low Wharf|Bell Sound|Davit|Beacon|Kelp|Moraine|Breakers|Buoy|Breakwater Watch',
'Red Trestle|Flint Row|Cinder Cut|Tongs|Rust Basin|Auger|Anvil|Scoria|Cuttings|Hearth|Sinter|Kiln Crossing',
'Rainwell|Fern Step|High Weir|Silt Yard|Root Bend|Calyx|Spore|Moss|Lichen|Pollen|Seed|Canopy Vigil']
let coords=[
[[0,0],[-31,20],[32,17],[29,-21],[-34,-16],[-21,0],[20,-2],[-5,-25],[3,29],[-45,4],[45,1]],
[[0,0],[-32,16],[30,21],[35,-15],[-28,-22],[-19,2],[21,1],[6,-26],[-6,24],[-45,-1],[46,3]],
[[0,0],[-28,22],[34,16],[30,-20],[-33,-18],[-21,-2],[18,3],[-3,-23],[6,27],[-46,2],[45,-2]]]
for(let i=0;i<3;i++){
 let k='CLA'[i],n=names[i].split('|')
 coords[i].forEach(([x,y],j)=>add(k+j,n[j],j===0?'capital':j<5?'town':j<7?'depot':j<9?'camp':'outpost',factions[i],120*i+x,y))
 add(k+'S',n[11],'station',factions[i],120*i,0)
 ;['Icehook|Stillwater|Long Scree','Chalk Pass|Spindle|Dust Bowl','Fir Saddle|Reed Gate|Salt Marsh'][i].split('|').forEach((v,j)=>add('XYZ'[i]+j,v,'front',null,60+120*i+[[-2,0,2],[2,0,-1],[2,0,-2]][i][j],[ [35,2,-33],[34,-1,-34],[36,0,-32]][i][j]))
}
function link(a,b,type='road',feature=''){
 let p=ids[a],q=ids[b],u=p.lat*D,v=q.lat*D
 let m=round(R*acos(min(1,sin(u)*sin(v)+cos(u)*cos(v)*cos((p.lon-q.lon)*D))))
 edges.push({a,b,type,feature,arc_m:m,seconds:type==='shuttle'?60:round(m*({road:1.1,track:1.16,trail:1.22}[type])/({road:18,track:14,trail:5}[type]))})
}
for(let i=0;i<3;i++){
 let k='CLA'[i],h='LAC'[i],r='XYZ'[i]
 function local(str,t){for(let pair of str.split(' ')){let [a,b]=pair.split('-');link(k+a,k+b,t)}}
 local('0-5 0-6 5-9 6-10 5-1 6-2 6-3 5-4','road')
 local('1-8 8-2 3-7 7-4 1-9 2-10 3-10 4-9','track')
 local(['0-8 6-7','5-8 0-7','0-7 0-8'][i],'trail')
 local(['5-7','6-8','5-8'][i],'track')
 link(k+'0',k+'S','shuttle')
 for(let j=0;j<3;j++){
 let feature=[['glacier shelf','lake bridge','talus ramp'],['quarry cut','truss bridge','wash road'],['timber pass','delta causeway','levee']][i][j]
 link(k+[2,10,3][j],r+j,j===1?'road':'track',feature)
 link(r+j,h+[1,9,4][j],j===1?'road':'track',feature)
 }
 link(r+1,r+(i===1?2:0),'trail',['moraine path','salvage stairs','reed walk'][i])
}
function run(start,omit){
 let d={[start]:0}
 for(let i=0;i<nodes.length;i++)for(let e of edges)if(e!==omit&&!['shuttle','trail'].includes(e.type))for(let [a,b] of [[e.a,e.b],[e.b,e.a]])if(d[a]+e.seconds<(d[b]??Infinity))d[b]=d[a]+e.seconds
 return d
}
for(let e of edges)if(Object.keys(run('C0',e)).length!==42)throw Error('cut')
let tests=[]
for(let i=0;i<3;i++)for(let j=0;j<3;j++){
 let a='CLA'[i]+'0',b='LAC'[i]+'0',front='XYZ'[i]+j,x=run(a)[front],y=run(b)[front]
 tests.push({front,a,x,b,y,spread_pct:round(200*abs(x-y)/(x+y))})
}
console.table(tests)
for(const [i,k] of [...'CLA'].entries()){
 ids[k+'0'].zone=['watch','crossing','vigil'][i]
 ids[k+'S'].station='conflict.'+factions[i]
 ids[k+'S'].altitude_m=1000
}
module.exports={radius_m:R,nodes,edges,tests}
