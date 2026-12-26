const assert=require('node:assert/strict'),fs=require('node:fs'),sharp=require('sharp')
const fleet=require('./fleet.json'),refs=require('./references.json'),rows=require('../../../../server/data/vehicles.json').vehicles
const {edges}=require('../world.json'),html=fs.readFileSync('index.html','utf8')
assert.equal(fleet.length,3)
assert.equal(new Set(refs.map(v=>v.key)).size,18)
let files=[]
for(let f of fleet){
 assert.equal(new Set(f.vehicles.map(v=>v.kind)).size,6)
 for(let v of f.vehicles){
 const key=f.code+'-'+v.kind,ref=refs.find(a=>a.key===key)
 const def=rows.find(x=>x.id===v.reference),row={...rows.find(a=>a.id===def.like),...def}
 assert.equal(row.id,ref.reference)
 assert.equal(row.seats.length,ref.seats)
 assert.equal(row.cargo,ref.cargo)
 assert.equal(row.clear,ref.clear)
 assert.deepEqual(row.exit,ref.exit)
 assert(fs.existsSync('../../../../art/'+ref.asset))
 assert.equal(row.id==='vehicle.truck.neutral',v.proposal)
 if(row.moves==='ground')assert(edges.some(e=>e.a+'-'+e.b===v.via&&['road','track'].includes(e.type)),v.via)
 files.push('fleet-'+key,'plans/'+key)
 if(v.proposal)files.push('body-'+key)
 }
}
for(const [,url] of html.matchAll(/(?:src|href)="([^"#]+)"/g))assert(fs.existsSync(url),url)
for(const [,file] of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(file),file)
const els={base:{},lane:{value:'5'},fit:{},kind:{},faction:{}}
new Function('document',html.split('<script>')[1].split('</script>')[0])({getElementById:id=>els[id]})
assert.equal(els.fit.value,'1.10 m per side · 1.40 m above hull at level origin')
for(const r of refs.filter(a=>a.reference.startsWith('vehicle.')))for(let w of [5,7,12]){
 els.base.value=r.reference;els.lane.value=w;els.lane.onchange()
 assert.equal(parseFloat(els.fit.value),Number(((w-r.width)/2).toFixed(2)))
}
async function check(){
 assert.equal(files.length,42)
 for(let n of files){
 const f=n+'.webp',im=sharp(f,{failOn:'warning'}),m=await im.metadata()
 assert(m.format==='webp'&&m.width>=1024&&m.height>=750&&html.includes(f),f)
 await im.raw().toBuffer()
 }
 console.log('Verified 42 WebPs, 18 vehicle references, clearance calculator, road classes and links.')
}
check().catch(e=>{console.error(e);process.exitCode=1})
