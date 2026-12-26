const fs=require('fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const ui={site:{selectedIndex:0},stock:{value:240},dest:{value:12},cut:{checked:false}}
const get=id=>ui[id]??={setAttribute(){}}
new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0])({body:{style:{setProperty(){}}},getElementById:get})
const files=new Set()
let count=0
for(const [i,t] of require('./depots.json').entries()){
 ui.site.selectedIndex=i
 for(let k=0;k<3;k++){
 ui['b'+k].onclick()
 assert(ui.route.textContent.endsWith(t.outpost))
 const matches=[...ui.views.innerHTML.matchAll(/src="([^"]+)"/g)]
 assert.equal(matches.length,2)
 for(const [,p] of matches){assert(fs.existsSync(p),p);files.add(p)}
 for(const a of [0,1,99,100,200,201,400])for(const b of [0,39,40,80])for(const c of [true,false]){
 ui.stock.value=a;ui.dest.value=b;ui.cut.checked=c;ui.stock.oninput()
 assert.equal(ui.note.textContent.includes('Eligible'),a>200&&b<40&&!c)
 assert(ui.note.textContent.startsWith(a===0?'Out':a<100?'Short':'Supplied'))
 count++
 }
 }
}
assert.equal(files.size,24)
;(async()=>{
 for(const p of files){
 const im=sharp(p),m=await im.metadata()
 assert.equal(m.format,'webp')
 await im.raw().toBuffer()
 }
 for(const p of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p[1]),p[1])
 console.log(count+' preview checks, 18 depot sheets, 6 destination plans and handoff links passed')
})().catch(e=>{console.error(e);process.exitCode=1})
