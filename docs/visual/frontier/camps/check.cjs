const fs=require('fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const ui={site:{selectedIndex:0},town:{selectedIndex:0},stock:{value:30},room:{value:40},cut:{checked:false}}
const get=id=>ui[id]??={setAttribute(){}}
new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0])({getElementById:get})
const files=new Set()
let count=0
for(const [i,t] of require('./locations.json').entries()){
 ui.site.selectedIndex=i
 for(let j=0;j<2;j++)for(let k=0;k<4;k++){
 ui.town.selectedIndex=j
 ui['b'+k].onclick()
 assert(ui.title.textContent.endsWith(t.towns[j].name))
 const matches=[...ui.views.innerHTML.matchAll(/src="([^"]+)"/g)]
 assert.equal(matches.length,2)
 for(const [,p] of matches){assert(p.startsWith(t.id+'-')||p.endsWith('/'+t.towns[j].id+'-plan.webp'));files.add(p)}
 for(const a of [0,19,20,21,90])for(const b of [0,19,20,21,200])for(const cut of [true,false]){
 ui.stock.value=a;ui.room.value=b;ui.cut.checked=cut;ui.stock.oninput()
 assert.equal(ui.note.textContent.startsWith('Eligible'),!cut&&a>=20&&b>=20)
 count++
 }
 }
}
assert.equal(files.size,30)
;(async()=>{
 for(const p of files){
 const im=sharp(p),m=await im.metadata()
 assert.equal(m.format,'webp')
 await im.raw().toBuffer()
 }
 for(const p of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p[1]),p[1])
 console.log(count+' preview checks, 18 camp sheets, 12 destination plans and handoff links passed')
})().catch(e=>{console.error(e);process.exitCode=1})
