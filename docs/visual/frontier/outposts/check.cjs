const fs=require('fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const ui={site:{selectedIndex:0},stock:{value:20},cut:{checked:false},busy:{checked:false}}
const get=id=>ui[id]??={setAttribute(){}}
new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0])({getElementById:get})
const files=new Set()
let count=0
for(const [i,t] of require('./locations.json').entries()){
 ui.site.selectedIndex=i
 assert.equal(t.bays.length,[2,1,2,2,1,1][i])
 for(let k=0;k<3;k++){
 ui['b'+k].onclick()
 assert(ui.route.textContent.includes(t.crossing))
 const matches=[...ui.views.innerHTML.matchAll(/src="([^"]+)"/g)]
 assert.equal(matches.length,2)
 for(const [,p] of matches){assert(p.startsWith(t.id+'-'));files.add(p)}
 for(let a=0;a<=80;a++)for(const busy of [true,false])for(const cut of [true,false]){
 ui.stock.value=a;ui.busy.checked=busy;ui.cut.checked=cut;ui.stock.oninput()
 const note=ui.note.textContent
 assert(note.startsWith(a===0?'Out':a<20?'Short':'Supplied'))
 assert(note.includes('Respawn: '+(cut?'cut off':a===0?'no stock':(a-1)+' cases left')))
 assert(note.endsWith(a<20?'insufficient stock':busy&&t.bays.length===1?'no free bay':(busy?'V2':'V1')+' · '+(a-10)+' cases left'))
 ui.add.onclick()
 assert.equal(+ui.stock.value,cut?a:Math.min(80,a+20))
 count++
 }
 }
}
assert.equal(files.size,18)
;(async()=>{
 for(const p of files){
 const im=sharp(p),m=await im.metadata()
 assert.equal(m.format,'webp')
 await im.raw().toBuffer()
 }
 for(const p of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p[1]),p[1])
 console.log(count+' preview checks, 18 sheets and handoff links passed')
})().catch(e=>{console.error(e);process.exitCode=1})
