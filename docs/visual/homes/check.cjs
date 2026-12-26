const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const worlds=require('./sites.json'),terrain=require('./terrain.cjs')
const doc=fs.readFileSync('README.md','utf8')
for(let [,p] of doc.matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p),p)
const html=fs.readFileSync('index.html','utf8')
new Function(html.split('<script>')[1].split('</script>')[0])
async function check(){
 assert.equal(worlds.length,3)
 for(let [i,q] of worlds.entries()){
   const base='../../../server/data/'+q.key+'/'
   const z=require(base+'zones/capital.json'),p=require(base+'planets.json').planets[0]
   assert.equal(p.radius,1500)
   const fn=terrain(i,p.seed),nodes=z.entities.filter(e=>e.def.startsWith('node.'))
   assert.equal(nodes.length,16)
   assert.equal(new Set(nodes.map(e=>e.def)).size,4)
   assert(nodes.every(e=>Math.abs(Math.hypot(e.pos[0],e.pos[2])-218)<.1))
   assert.equal(q.routes.length,4)
   assert.equal(q.shops.length,4)
   assert(Math.hypot(268+18,36)<z.flatten_radius)
   for(let [name,,pts] of q.routes){
     assert.equal(Math.hypot(...pts[0]),242)
     let [x,y]=pts.at(-1),r=Math.hypot(x,y),a=r/p.radius
     let h=fn([x/r*Math.sin(a),Math.cos(a),y/r*Math.sin(a)])
     assert(Number.isFinite(h)&&(i===1||h> -1.24),name)
   }
   for(let k of ['planet','capital','region','floors','air','works']){
     const f=q.key+'-'+k+'.webp'
     assert(doc.includes('('+f+')')&&html.includes("'"+k+"'"),f)
     const im=sharp(f),m=await im.metadata()
     assert(m.format==='webp'&&m.width>=1600&&m.height>=900,f)
     await im.raw().toBuffer()
   }
   console.log(q.city,'• 6 WebP decodes, 16 resource positions, 4 survey landings')
 }
}
check().catch(e=>{console.error(e);process.exitCode=1})
