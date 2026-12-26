const assert=require('node:assert/strict'),fs=require('node:fs'),sharp=require('sharp')
const {nodes,edges}=require('../world.json'),{factions,activity}=require('./routines.json')
const layouts=require('../../../../server/data/frontier/layouts.json')
const html=fs.readFileSync('index.html','utf8')
assert.equal(factions.length,3)
assert.equal(Object.keys(activity).length,42)
for(const n of nodes.filter(n=>n.type!=='station')){
 const jobs=activity[n.id]
 assert.deepEqual(jobs.map(j=>j.role),['civilian','work','watch'])
 assert.equal(new Set(jobs.map(j=>j.padIndex)).size,3)
 for(const j of jobs){
 assert(layouts[n.id].pads[j.padIndex]&&html.includes(j.action))
 }
}
for(let f of factions){
 assert.equal(f.main[1],f.alternate[0])
 for(let key of ['main','alternate','secondary','local','foot']){
 const ids=f[key]
 ids.slice(1).forEach((b,i)=>{
 const a=ids[i],edge=edges.find(e=>e.a===a&&e.b===b||e.b===a&&e.a===b)
 assert(edge&& (key==='foot'?edge.type==='trail':['road','track'].includes(edge.type)),a+' to '+b)
 })
 }
}
for(const [,p] of html.matchAll(/(?:src|href)="([^"]+)"/g))assert(p.startsWith('#')?html.includes('id="'+p.slice(1)+'"'):fs.existsSync(p),p)
for(const [,p] of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p),p)
const els={fleet:{value:0},result:{value:'normal'},elapsed:{value:0}}
const replay=new Function('document',html.split('<script>')[1].split('</script>')[0]+';return replay')({getElementById:id=>els[id]??={value:''},querySelectorAll:()=>[]})
for(let i=0;i<3;i++)for(let result of ['normal','blocked','lost']){
 const key={normal:'delivered',blocked:'staged',lost:'recovery'}[result]
 assert(replay(i,result,0).end<=1000)
 for(let t=0;t<=1000;t++){
 const o=replay(i,result,t)
 assert.equal(Object.values(o.state).reduce((a,b)=>a+b),3)
 assert.deepEqual(replay(i,result,t),o)
 assert.equal(o.state.depot,t===0?3:2)
 if(t>=o.end)assert.equal(o.state[key],1)
 }
}
async function run(){
 const files=[...fs.readdirSync('.').filter(f=>f.endsWith('.webp')),...fs.readdirSync('maps').map(f=>'maps/'+f)]
 assert.equal(files.length,60)
 for(let f of files){
 const im=sharp(f,{failOn:'warning'}),m=await im.metadata()
 assert(html.includes(f)&&m.format==='webp'&&m.width>=1024&&m.height>=750,f)
 await im.raw().toBuffer()
 }
 console.log('Verified 60 WebPs, 126 activity anchors, route classes, gallery links and 9,009 shipment snapshots.')
}
run().catch(e=>{console.error(e);process.exitCode=1})
