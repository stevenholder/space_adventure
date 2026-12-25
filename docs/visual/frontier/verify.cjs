const {nodes,edges}=require('./world.json'),assert=require('node:assert'),fs=require('fs')
const html=fs.readFileSync('Explore.html','utf8')
const els={},paths=Array.from({length:(html.match(/<path d="M[^"]* Q/g)||[]).length},()=>({style:{}}))
const doc={getElementById:id=>els[id]??={style:{},value:'',add(){}},querySelectorAll:()=>paths}
new Function('document','Option',html.split('<script>')[1].split('</script>')[0])(doc,function(){})
assert.equal(els.time.textContent,'10m 45s')
for(let n of nodes.filter(n=>n.type==='front')){
 els.closed.value=n.id
 for(let [a,b] of [['C0','L0'],['L0','A0'],['A0','C0']]){
 els.start.value=a;els.end.value=b;els.start.onchange()
 assert(!els.steps.innerHTML.includes(n.name));assert(els.time.textContent.endsWith('s'))
 if(n.id.endsWith('1'))console.log(n.name,a,b,els.time.textContent)
 }
}
assert.equal(new Set(nodes.map(n=>n.id)).size,45)
assert.equal(edges.length,81)
for(let n of nodes)assert(html.includes('>'+n.name+'<')||html.includes('  '+n.name+'<')||n.type==='station')
const {sites,budget,radius_m,tests}=require('./world.json')
assert.equal(radius_m,5000)
assert.equal(sites.length,388)
for(const e of edges.filter(e=>e.type==='road'||e.type==='track')){
 const via=e.a+'-'+e.b
 assert(sites.some(p=>p.via===via),'No local site on '+via)
}
assert.equal(new Set([...sites,...nodes].map(n=>n.id)).size,433)
for(const [type,n] of Object.entries(budget))assert.equal(sites.filter(p=>p.type===type).length,n)
for(const p of sites){
 assert(Math.abs(p.lat)<=90&&Math.abs(p.lon)<=180)
 assert(nodes.some(n=>n.id===p.via)||edges.some(e=>e.a+'-'+e.b===p.via))
}
assert(tests.length===9&&tests.every(t=>Math.abs(t.x-t.y)<=3))
assert.equal((html.match(/class="local /g)||[]).length,382)
for(const [,src] of html.matchAll(/(?:href|src)="([^"#]+)"/g))assert(fs.existsSync(src),src)
for(const page of fs.readdirSync('.').filter(f=>f.endsWith('.md'))){
 for(const [,src] of fs.readFileSync(page,'utf8').matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(src),src)
}
for(const f of fs.readdirSync('.').filter(f=>/\.webp$/i.test(f)))assert.equal(fs.readFileSync(f).toString('ascii',8,12),'WEBP')
console.log('Verified map, closures, 433 IDs, site budgets, links and WebP signatures')
