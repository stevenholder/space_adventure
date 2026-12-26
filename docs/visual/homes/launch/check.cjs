// Run from this folder. No browser or network required.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const sys=require('../../../../server/data/haven/system.json'),ports=require('../stations/ports.json')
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
 const files=viewer(),plans=require('../sites.json'),yards=require('./yards.json')
 const brief=fs.readFileSync('LAUNCH-OPUS.md','utf8')
 for(const [,p] of brief.matchAll(/\]\(([^)]+)\)/g))assert(fs.existsSync(p),p)
 const {sin,cos,PI,hypot,round}=Math
 for(const [i,p] of ports.entries()){
   const q=plans.find(v=>v.key===p.home),a=q.angles[3]*PI/180
   const base='../../../../server/data/'+p.home+'/'
   const body=require(base+'planets.json').planets[0]
   const fn=require('../terrain.cjs')(i,body.seed)
   assert.equal(q.shops[3],p.terminal)
   assert.equal(body.radius,1500)
   assert.equal(sys.ferries.find(f=>f.id===p.home).far.pad,1)
   assert(brief.includes(p.home+'.station')&&brief.includes(p.carrier))
   let peak=-Infinity
   for(let u=-36;u<=36;u++)for(let v=30;v<=100;v++){
     let x=(268+v)*cos(a)+u*sin(a),y=(268+v)*sin(a)-u*cos(a)
     let r=hypot(x,y),t=r/body.radius
     peak=Math.max(peak,fn([x/r*sin(t),cos(t),y/r*sin(t)]))
   }
   assert(peak<yards[i].height-2,'Recheck deck underside')
   assert(doc.includes(peak.toFixed(2)+' m'))
   let arc=round(Math.abs((q.angles[3]-q.angles[2]+540)%360-180)*PI/180*242)
   assert(doc.includes(arc+' m'))
   assert(hypot(268+18,36)<require(base+'zones/capital.json').flatten_radius)
   for(const view of ['route','intake','pad','section','yard','shift']){
     let f=p.home+'-'+view+'.webp'
     assert(files.has(f)&&doc.includes('('+f+')'),f)
     let im=sharp(f),m=await im.metadata()
     assert(m.format==='webp'&&m.width>=1600&&m.height>=900,f)
     await im.raw().toBuffer()
   }
   console.log(p.city,arc+' m arc, peak '+peak.toFixed(2)+' m, six gallery plates passed')
 }
 // Check the alignment specified in the handoff against the plan primitives.
 const draw=fs.readFileSync('draw.cjs','utf8')
 for(const part of ['box(0,2,16,28','box(0,17,16,2','box(0,30,16,24','box(0,64,36,44','box(0,59,16,34']){
   assert(draw.includes(part),'Recheck transfer geometry: '+part)
 }
 const spans=[[2,28],[17,2],[30,24],[59,34]]
 for(let k=1;k<spans.length;k++)assert.equal(spans[k-1][0]+spans[k-1][1]/2,spans[k][0]-spans[k][1]/2)
 assert.equal(64-44/2,59-34/2)
}
main().catch(e=>{console.error(e);process.exitCode=1})
