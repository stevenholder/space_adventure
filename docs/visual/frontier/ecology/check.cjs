const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const data=require('./communities.json'),rows=require('./survey.json'),{sites}=require('../world.json')
const ids=new Set(data.map(d=>d.id)),kit=new Set(require('../../../../server/data/frontier/flora.json').map(k=>k.id))
const html=fs.readFileSync('index.html','utf8')
assert.equal(ids.size,12)
assert.equal(new Set(rows.map(r=>r.id)).size,78)
for(const s of sites.filter(s=>s.type==='habitat'||s.access==='sea / air')){
 const r=rows.find(r=>r.id===s.id)
 assert(r&&s.via===r.via&&s.lat===r.lat&&s.lon===r.lon,s.id)
}
for(const r of rows){
 assert(ids.has(r.study)&&r.split.some(p=>p.id===r.study),r.id)
 assert(Math.abs(r.split.reduce((a,p)=>a+p.percent,0)-100)<.1)
 for(let p of r.flora)assert(kit.has(p.id))
}
for(const d of data)for(const k of d.kit)assert(kit.has(k))
for(const [,url] of html.matchAll(/(?:src|href)="([^"]+)"/g))assert(url.startsWith('#')?url==='#top'||html.includes('id="'+url.slice(1)+'"'):fs.existsSync(url),url)
new Function(html.split('<script>')[1].split('</script>')[0])
for(const [,file] of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(file),file)
async function decode(){
 const files=['planet',...rows.map(r=>'maps/'+r.id),...data.map(d=>'life-'+d.id)]
 for(const name of files){
 const f=name+'.webp',im=sharp(f,{failOn:'warning'}),m=await im.metadata()
 assert.equal(m.format,'webp')
 assert(m.width>=1024&&m.height>=768&&html.includes(f),name)
 await im.raw().toBuffer()
 }
 console.log('Verified',files.length,'WebPs, site coordinates, habitat mix, flora IDs and links.')
}
decode().catch(e=>{console.error(e);process.exitCode=1})
