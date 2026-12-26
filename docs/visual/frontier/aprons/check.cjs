const fs=require('fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const ui={city:{selectedIndex:0},road:{selectedIndex:0}}
const get=id=>ui[id]??={setAttribute(){}}
new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0])({getElementById:get,body:{style:{setProperty(){}}}})
const files=new Set(),routes=new Set()
for(let i=0;i<3;i++)for(let j=0;j<2;j++)for(let k=0;k<5;k++){
 ui.city.selectedIndex=i
 ui.road.selectedIndex=j
 ui['b'+k].onclick()
 routes.add(ui.route.textContent)
 assert(!ui.route.textContent.includes('undefined'))
 const images=[...ui.art.innerHTML.matchAll(/src="([^"]+)"/g)]
 assert.equal(images.length,2)
 for(const [,p] of images){assert(p.startsWith('CLA'[i]+'-'));files.add(p)}
}
assert.equal(routes.size,6)
assert.equal(files.size,15)
;(async()=>{
 for(const p of files){
 const im=sharp(p),m=await im.metadata()
 assert.equal(m.format,'webp')
 assert(m.width>=1400)
 await im.raw().toBuffer()
 }
 for(const p of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p[1]),p[1])
 console.log('30 gallery states, 6 routes, 15 WebPs and handoff links passed')
})().catch(e=>{console.error(e);process.exitCode=1})
