const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const teams=require('./identity.json'),refs=require('./references.json'),items=require('../../../../server/data/items.json').items
const html=fs.readFileSync('index.html','utf8')
const files=[]
assert.equal(teams.length,3)
assert.equal(refs.length,18)
for(const f of teams){
 files.push('identity-'+f.code)
 for(let k of ['civil','uniform','scout','heavy','arms','gear']){
 const r=refs.find(a=>a.faction===f.id&&a.study===k)
 assert(r&&html.includes(f.notes[k]))
 const slots=r.items.map(id=>{const item=items.find(a=>id===a.id);assert(item&&html.includes(id),id);return item.slot}).filter(Boolean)
 if(k==='arms'){assert.equal(slots.length,4);assert(slots.every(s=>s==='primary'))}
 else assert.equal(new Set(slots).size,slots.length)
 files.push('kit-'+f.code+'-'+k)
 }
}
for(const [,p] of html.matchAll(/(?:src|href)="([^"]+)"/g))assert(fs.existsSync(p),p)
for(const [,p] of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p),p)
const fields={}
const next=new Function('document',html.split('<script>')[1].split('</script>')[0]+';return next')({getElementById:id=>fields[id]??={},querySelectorAll:()=>[]})
const quiz=new Set()
for(let i=0;i<12;i++){quiz.add(fields.test.src);next()}
assert.equal(quiz.size,12)
async function check(){
 for(let name of files){
 const f=name+'.webp',im=sharp(f,{failOn:'warning'}),m=await im.metadata()
 assert(html.includes(f)&&m.format==='webp'&&m.width>=1024&&m.height>=750,f)
 await im.raw().toBuffer()
 }
 console.log('Verified',files.length,'WebPs, 18 item groups, 12 blind comparisons and local links.')
}
check().catch(e=>{console.error(e);process.exitCode=1})
