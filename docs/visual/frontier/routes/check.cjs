const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const {rows,stories}=require('./guide.json'),{sites,edges}=require('../world.json')
const html=fs.readFileSync('index.html','utf8'),ids=new Set(rows.map(r=>r.id))
assert.equal(rows.length,466)
assert.equal(ids.size,466)
assert.equal(Object.keys(stories).length,18)
assert.equal(rows.flatMap(r=>r.spans).length,30)
for(const e of edges.filter(e=>['road','track','trail'].includes(e.type)))assert(ids.has(e.a+'-'+e.b))
for(const s of sites){
 const r=rows.find(r=>r.id===s.id)
 assert.equal(r.via,s.via)
 if(r.kind!=='expedition')assert(rows.find(v=>v.id===s.via).turns.some(t=>t.id===s.id))
}
for(const r of rows){
 assert(stories[r.scene]&&r.length>0)
 assert(html.includes('<article id="'+r.id+'"'))
 for(const {m} of [...r.turns,...r.cues])assert(m>=0&&m<=r.length)
 for(const b of r.spans)assert(b.end>b.start&&b.end<=r.length&&b.start>=0)
}
for(let [,url] of html.matchAll(/(?:src|href)="([^"]+)"/g))assert(url.startsWith('#')?ids.has(url.slice(1)):fs.existsSync(url),url)
new Function(html.split('<script>')[1].split('</script>')[0])
async function check(){
 const files=[...rows.map(r=>'sheets/'+r.id+'.webp'),...Object.keys(stories).map(k=>'scene-'+k+'.webp')]
 for(const f of files){
 const img=sharp(f,{failOn:'warning'}),meta=await img.metadata()
 assert.equal(meta.format,'webp')
 assert(meta.width>=1024&&meta.height>=750)
 await img.raw().toBuffer()
 }
 console.log('Decoded',files.length,'WebPs. Verified IDs, turnouts, spans, distances and gallery links.')
}
check().catch(e=>{console.error(e);process.exitCode=1})
