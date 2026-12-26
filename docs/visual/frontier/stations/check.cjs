const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const lines=require('./lines.json'),sys=require('../../../../server/data/frontier/system.json')
const html=fs.readFileSync('index.html','utf8')
const els={tick:{value:60}}
const phase=new Function('document',html.split('<script>')[1].split('</script>')[0]+';return phase')({getElementById:id=>els[id]??={}})
for(const [,p] of (html.split('<script>')[0]+els.board.innerHTML).matchAll(/(?:src|href)="([^"]+)"/g))assert(p.startsWith('#')?html.includes('id="'+p.slice(1)+'"'):fs.existsSync(p),p)
for(const [,p] of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p),p)
assert.deepEqual(lines.map(r=>r.offset),[0,80,160])
async function run(){
 for(const r of lines){
 assert.equal(r.altitude,1000)
 assert.equal(r.passengers,6)
 assert.equal(r.pad,1)
 assert.deepEqual(r.overflow,[0,-7.5])
 assert.deepEqual(r.pads,sys.hulls[r.owner].pads)
 for(let i=0;i<240;i++){
 const steps=[[60,'Ascending'],[116,'Station boarding'],[120,'Station ramp shut'],[180,'Descending'],[236,'Surface boarding'],[240,'Surface ramp shut']]
 const [end,label]=steps.find(([v])=>v>i)
 assert.deepEqual(phase(r,(i+r.offset)%240),{label,remaining:end-i})
 }
 for(let file of [r.id+'-access.webp','passenger-'+r.id[0]+'.webp']){
 const img=sharp(file,{failOn:'warning'}),m=await img.metadata()
 assert(m.width>=1024&&m.height>=750&&m.format==='webp')
 await img.raw().toBuffer()
 }
 }
 console.log('Verified six WebPs, 720 timetable states, pad data and links.')
}
run().catch(e=>{console.error(e);process.exitCode=1})
