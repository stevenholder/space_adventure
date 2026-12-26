// Port chart east/north in arc metres. Atlas east is opposite ComposeZone X.
const plan = require('./sluice.json')
const pins = require('./placement.cjs')
const R = plan.radius
const {sin,cos,hypot,atan2} = Math
function dir([e,n]) {
  const a=hypot(e,n)/R, k=a ? sin(a)/(a*R) : 0
  return [-e*k,cos(a),n*k]
}
function chart([x,y,z]) {
  const h=hypot(x,z), k=h ? R*atan2(h,y)/h : 0
  return [-x*k,z*k]
}
function local([x,y,z],[e,n]) {
  const h=hypot(x,y), a=hypot(e,n)/R, k=a ? sin(a)/(a*R) : 0
  const f=cos(a)-z*n*k/h
  return chart([x*f-y*e*k/h,y*f+x*e*k/h,z*cos(a)+h*n*k])
}
const [lon,lat]=plan.sites.find(p=>p.name==='Sluice Nine').geo.map(v=>v*Math.PI/180)
const deck=[-sin(lon)*cos(lat),cos(lon)*cos(lat),sin(lat)]
const district=p=>local(deck,p)
const [market,filter,supply,trail,shuttle,span]=plan.routes.map(r=>r.slice(1).map(district))
const canopy=pins.find(p=>p.zone==='assembly').game
const sites={Reedmarket:market[0],'High Leaf':market[5],Spore:filter[2],'Sluice Nine':chart(deck)}
const gate=(name,x,z)=>local(dir(sites[name]),[x,z])
const forecourt=local(dir(canopy),[-94,0])
const reed=gate('Reedmarket',0,-65), leaf=gate('High Leaf',-70,0), spore=gate('Spore',0,64)
const roads=[
  ['Port road',10,[34,0],[52,-30],[1090,-629],forecourt],
  ['Canopy walk',3,forecourt,local(dir(canopy),[-60,20.6]),local(dir(canopy),[-30,10.3])],
  ['Shuttle road',10,forecourt,[1010,-500],[1020,-184],market[2],market[1],reed],
  ['Market road',10,market[2],...market.slice(3,5),leaf,...market.slice(6)],
  ['Filter run',10,forecourt,[1070,-945],filter[1],spore,[1040,-1330],...filter.slice(4)],
  ['Crown Trail',2.5,leaf,...trail.slice(1,-3),district([-109,31]),market.at(-2)],
  ['Deck',12,...span],
  ['Spillway approach',12,...supply.slice(0,3)],
  ['Reed quay',8,reed,gate('Reedmarket',9,-13),gate('Reedmarket',37,-13)],
  ['Patrol',7,leaf,gate('High Leaf',0,0)],
  ['Packing',8,spore,gate('Spore',54,62),gate('Spore',54,0),gate('Spore',0,0)]
]
module.exports={plan,pins,dir,chart,district,sites,roads,local}
if(require.main===module){
 const assert=require('node:assert/strict')
 const xy=([x,y])=>Math.round(x)+','+Math.round(-y)
 const lines=(points,color,width)=>'<polyline fill="none" stroke="'+color+'" stroke-linejoin="round" stroke-width="'+width+'" points="'+points.map(xy).join(' ')+'"/>'
 const dot=([x,y],r,c,name='')=>'<circle cx="'+Math.round(x)+'" cy="'+Math.round(-y)+'" r="'+r+'" stroke="'+c+'" stroke-width="6" fill="'+c+'" fill-opacity=".18"/><text x="'+Math.round(x+r+10)+'" y="'+Math.round(-y)+'">'+name+'</text>'
 const parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1610 -1490 3960 3320" style="background:#102832;font:48px sans-serif;fill:white"><text x="-1480" y="-1330" font-size="80">HAVEN    /    FIELD SURVEY     +N ↑</text>']
 parts.push(lines(plan.river.map(district),'#853e38',240),lines(plan.river.map(district),'#499bb7',36))
 for(const p of pins){
   assert.ok(hypot(...chart(dir(p.game)).map((x,i)=>x-p.game[i]))<1e-6)
   parts.push(lines([p.atlas,p.game],'#afb6ae',6),dot(p.atlas,24,'#afb6ae'))
   if(p.range)parts.push(lines([[0,0],p.game],'#326861',40))
   parts.push(dot(p.game,42,'#83e7ba',p.name))
 }
 for(const [name,w,...pts] of roads)parts.push(lines(pts,w<4?'#fff':'#eabc6a',w+5))
 for(const [name,p] of Object.entries(sites))parts.push(dot(p,65,'#ffc458',name))
 parts.push('<path d="M-1450 1210h500" stroke="white" stroke-width="9"/><text x="-1450" y="1170">500 m at Port</text><text x="-1450" y="1390">Grey atlas → green live • teal starter corridors • gold planned sites and roads</text><text x="-1450" y="1490">White Crown Trail • red proposed front ±120 m along river • PvE everywhere</text></svg>')
 require('fs').writeFileSync(__dirname+'/implementation.svg',parts.join('\n')+'\n')
}
