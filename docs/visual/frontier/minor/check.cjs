// Run after generating the site sheets and the offline gallery.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const {records,library}=require('./layout.cjs')
const world=require('../world.json')
const html=fs.readFileSync('index.html','utf8')
const sites=JSON.parse(html.split('const data=')[1].split('\n')[0])
assert.deepEqual(require('./layouts.json'),JSON.parse(JSON.stringify(records)))
assert.equal(new Set(sites.map(s=>s.id)).size,388)
assert.deepEqual(sites.map(s=>s.id),world.sites.map(s=>s.id))
assert.equal(new Set(records.map(s=>JSON.stringify(s.pads))).size,383)
const files=new Set()
for(const s of sites){
 const key=s.label?s.id:s.type
 assert(s.legacy||library[key])
 for(const file of [s.art,s.src])files.add(file+'.webp')
 if(s.legacy)files.add('../approaches/'+s.id+'-air.webp')
 const pair=s.via.split('-')
 if(pair.length===2)assert(world.edges.some(e=>e.a+'-'+e.b===s.via))
 else assert(world.nodes.some(n=>n.id===s.via))
}
assert.equal(files.size,421)
async function check(){
 for(const f of files){
  const img=sharp(f)
  const m=await img.metadata()
  assert.equal(m.format,'webp',f)
  if(f.startsWith('sheets/'))assert.deepEqual([m.width,m.height],[1800,1440])
  await img.raw().toBuffer()
 }
 console.log('388 sites / 383 unique layouts / 421 gallery WebPs decoded')
}
check().catch(e=>{console.error(e);process.exitCode=1})
