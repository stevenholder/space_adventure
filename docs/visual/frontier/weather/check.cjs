const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const conditions=require('./conditions.json'),areas=require('../ecology/communities.json')
assert.equal(conditions.length,12)
assert.deepEqual(conditions.map(d=>d.id),areas.map(a=>a.id))
const html=fs.readFileSync('index.html','utf8')
for(const [,src] of html.matchAll(/(?:href|src)="([^"#]+)"/g))assert(fs.existsSync(src),src)
for(const [,src] of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(src),src)
const fields={time:{value:360},location:{value:'X1'}}
const doc={getElementById:id=>fields[id]??={},querySelectorAll:()=>[]}
const locations=new Function('document',html.split('<script>')[1].split('</script>')[0]+';return sites')(doc)
assert.equal(new Set(locations.map(p=>p.id)).size,430)
assert.equal(fields.local.textContent,'10:00')
assert(fields.capitals.innerHTML.includes('14:00')&&fields.capitals.innerHTML.includes('22:00'))
for(const p of locations){
 fields.location.value=p.id
 fields.time.value=0
 fields.time.oninput()
 assert(!fields.alt.value.includes('NaN'))
 assert.equal(fields.local.textContent,new Date(60000*((1440+Math.round(p.lon*4))%1440)).toISOString().slice(11,16))
}
for(const [time,phase] of [[0,'Night'],[360,'Dawn'],[720,'Day'],[1080,'Dusk']]){
 fields.location.value='C0'
 fields.time.value=time
 fields.time.oninput()
 assert(fields.alt.value.endsWith(phase))
}
async function verify(){
 const files=[0,6,12,18].map(n=>'clock-'+n)
 for(const r of conditions){
 for(const k of ['dawn','noon','dusk','night','warning','peak','recovery','sound','readability'])assert(html.includes(r[k]))
 for(const t of ['sky','light','front'])files.push(t+'-'+r.id)
 }
 for(let name of files){
 const f=name+'.webp',img=sharp(f,{failOn:'warning'}),m=await img.metadata()
 assert.equal(m.format,'webp')
 assert(m.width>=1024&&m.height>=768&&html.includes(f),f)
 await img.raw().toBuffer()
 }
 console.log('Verified',files.length,'WebPs, 430 clocks, phases, field notes and links.')
}
verify().catch(e=>{console.error(e);process.exitCode=1})
