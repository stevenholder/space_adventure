const fs=require('fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const ui={site:{selectedIndex:0},raw:{value:40},supply:{value:90},dest:{value:120},time:{value:30},cut:{checked:false}}
const get=id=>ui[id]??={setAttribute(){}}
const shift=new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]+';return shift')({getElementById:get})
const files=new Set(),locations=require('./locations.json')
let count=0
for(const [i,t] of locations.entries()){
 ui.site.selectedIndex=i
 for(let k=0;k<6;k++){
 ui['b'+k].onclick()
 assert.equal(ui.title.textContent,[t.camp,t.name,t.depot].join(' → '))
 const matches=[...ui.views.innerHTML.matchAll(/src="([^"]+)"/g)]
 assert.equal(matches.length,2)
 for(const [,p] of matches){assert(p.startsWith(t.id+'-')||p.endsWith('/'+t.campId+'-yard.webp')||p.endsWith('/'+t.depotId+'-yard.webp'));files.add(p)}
 for(const a of [0,100,101,200])for(const b of [0,199,200,400])for(const cut of [true,false]){
 ui.supply.value=a;ui.dest.value=b;ui.cut.checked=cut;ui.time.value=0;ui.supply.oninput()
 assert.equal(ui.job.textContent.startsWith('Eligible'),!cut&&a>100&&b<200)
 count++
 }
 }
}
assert.equal(locations.length,12)
assert.equal(files.size,60)
const near=(a,b)=>assert(Math.abs(a-b)<1e-7,[a,b].join(','))
for(const a of [0,1,20,40,200])for(const b of [0,90,100,190,200])for(let m=0;m<=60;m++){
 const s=shift(a,b,0,m,false)
 near(s.raw,a+s.dug-s.made);near(s.supply,b+s.made-s.used)
 assert(s.raw>=0&&s.raw<=200&&s.supply>=0&&s.supply<=200)
 assert(s.made<=40*m/60+1e-7)
}
const s=shift(40,90,120,30,false)
near(s.raw,26);near(s.supply,106);near(s.made,20);near(s.used,4);assert(!s.reason)
console.log(count+' dispatch checks, 1525 production scenarios and 72 gallery views passed')
;(async()=>{
 for(const file of files){
 const im=sharp(file),meta=await im.metadata()
 assert.equal(meta.format,'webp')
 await im.raw().toBuffer()
 }
 for(const p of fs.readFileSync('README.md','utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p[1]),p[1])
 console.log('48 town sheets, 12 linked camp and depot plans and handoff links passed')
})().catch(e=>{console.error(e);process.exitCode=1})
