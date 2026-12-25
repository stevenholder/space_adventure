const w=require('../world.json')
const group=['posts','towns','crossings'].find(name=>process.argv.includes('--'+name))
const folder=group?'../'+group:'.'
const sites=require(folder+'/layouts.json')
const fs=require('node:fs'),assert=require('node:assert/strict')
const records=[...w.nodes,...w.sites]
const find=id=>records.find(n=>n.id===id)
function routes(id){
  const s=sites[id],n=find(id)
  const edges=w.edges.filter(e=>e.a===id||e.b===id)
  if(!n.via)assert.deepEqual(Object.keys(s.links).sort(),edges.map(e=>e.a===id?e.b:e.a).sort())
  else assert(w.edges.some(e=>e.a+'-'+e.b===n.via))
  return [...Object.entries(s.links).map(([key,points])=>{
    const edge=n.via?w.edges.find(e=>e.a+'-'+e.b===n.via):edges.find(e=>[e.a,e.b].includes(key))
    const width=key==='spur'?7:key==='path'?2.5:{road:12,track:7,trail:2.5}[edge.type]
    return {key,points,width}
  }),...s.lanes.map(([width,...points],i)=>({key:'lane '+i,width,points}))]
}
function dist(x,y,points){
  let d=Infinity
  for(let i=1;i<points.length;i++){
    let [a,b]=points[i-1],u=points[i][0]-a,v=points[i][1]-b
    let t=Math.max(0,Math.min(1,((x-a)*u+(y-b)*v)/(u*u+v*v)))
    d=Math.min(d,Math.hypot(x-a-t*u,y-b-t*v))
  }
  return d
}
function check(){
  let errors=new Set()
  for(const [id,s] of Object.entries(sites)){
    const roads=routes(id)
    const valid=(x,y)=>Math.abs(x)<=s.span*.5+.01&&Math.abs(y)<=s.span*.35+.01
    for(const [name,x,y,a,b] of s.pads){
      assert(valid(Math.abs(x)+a/2,Math.abs(y)+b/2),id+' '+name)
      for(const [other,u,v,c,d] of s.pads)if(other!==name)
        assert(Math.abs(u-x)>=(a+c)/2||Math.abs(v-y)>=(b+d)/2,id+' '+name+' '+other)
    }
    let reached=new Set([roads[0]])
    for(let k=0;k<roads.length;k++)for(const r of roads){
      if([...reached].some(t=>r.points.some(([x,y])=>dist(x,y,t.points)<=(r.width+t.width)/2)||
          t.points.some(([x,y])=>dist(x,y,r.points)<=(r.width+t.width)/2)))reached.add(r)
    }
    for(const r of roads){
      if(!reached.has(r))errors.add(id+' detached '+r.key)
      r.points.forEach(([x,y],i)=>{
        assert(valid(x,y),id+' '+r.key)
        if(!i)return
        let [a,b]=r.points[i-1],steps=Math.ceil(Math.hypot(x-a,y-b)*5)
        for(let j=0;j<=steps;j++){
          const u=a+(x-a)*j/steps,v=b+(y-b)*j/steps
          for(const [name,p,q,w,h] of s.pads)
            if(Math.hypot(Math.max(0,Math.abs(u-p)-w/2),Math.max(0,Math.abs(v-q)-h/2))<r.width/2-.01)
              errors.add(id+' '+r.key+' into '+name)
        }
      })
    }
  }
  if(errors.size)throw Error([...errors].join(', '))
  console.log('Verified '+Object.keys(sites).length+' layouts against the atlas and local footprints')
}
if(require.main===module)check()
module.exports={check,find,sites,dist,routes,folder}
