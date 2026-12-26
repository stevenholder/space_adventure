// Run from this folder. No browser or network required.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const sys=require('../../../../server/data/haven/system.json'),ports=require('./ports.json')
const doc=fs.readFileSync('README.md','utf8')
for(const [,p] of doc.matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p),p)
function viewer(){
 const el=()=>({children:[],style:{setProperty(){}},append(e){this.children.push(e)},setAttribute(){}})
 const els={},document={body:el(),querySelector(k){return els[k]??=el()},createElement:el,addEventListener(){}}
 new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0])(document)
 const files=new Set()
 for(const w of els['#worlds'].children){
   w.onclick()
   for(const b of els['#plates'].children){
     b.onclick()
     assert.equal(els.img.src,els['#open'].href)
     files.add(els.img.src)
   }
 }
 assert.equal(files.size,18)
 return files
}
async function main(){
 const files=viewer()
 assert.equal(ports.length,3)
 for(const p of ports){
   const line=sys.ferries.find(r=>r.id===p.home)
   const st=sys.places.find(r=>r.id===p.home).stations.find(r=>r.id===line.far.station)
   const h=sys.hulls[st.hull]
   assert.deepEqual(st.pos,[0,2500,0])
   assert.deepEqual(h.half,[30,24]);assert.equal(h.height,14)
   assert.deepEqual(h.arrive,[0,-17]);assert.deepEqual(h.kiosks[0].at,[3.6,-12.6])
   assert.deepEqual(h.pads,[[-20,6],[0,6],[20,6],[-10,-6],[10,-6]])
   assert.deepEqual(line.port.at,[-34,60]);assert.equal(line.far.pad,1)
   assert.deepEqual([line.flight,...line.stand,line.offset],[60,60,60,0])
   // Coarse projected intersections only. Links require authored wall openings.
   for(const [x,z,w,d] of [[0,-79,76,70],[(p.pier+6*Math.sign(p.pier))/2,-79,Math.abs(p.pier)-70,6],[p.pier,-87,64,86],[p.pier,-22,36,44],[p.pier,-152,176,28]]){
     for(const [a,,b,u,,v] of h.solids)
       assert(Math.abs(x-a)>=w/2+u||Math.abs(z-b)>=d/2+v,p.home+' hull conflict')
   }
   for(const view of ['dock','passenger','annex','pier','life','cargo']){
     const f=p.home+'-'+view+'.webp'
     assert(files.has(f)&&doc.includes('('+f+')'),f)
     const im=sharp(f),meta=await im.metadata()
     assert(meta.format==='webp'&&meta.width>=1600&&meta.height>=900)
     await im.raw().toBuffer()
   }
   console.log(st.name,'• hull and passenger data, proposed footprints, six WebPs and viewer paths passed')
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
