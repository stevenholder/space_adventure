const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const plans=require('./plans.json'),life=require('./life.json'),lines=require('../stations/lines.json')
const html=fs.readFileSync('index.html','utf8')
const fields={tick:{value:0},station:{value:''},room:{value:''},mode:{value:'day'}}
const update=new Function('document',html.split('<script>')[1].split('</script>')[0]+';return update')({
 getElementById:id=>fields[id]??={},querySelectorAll:()=>[]
})
const photos=new Set(Array.from(html.matchAll(/(?:href|src)="([^"]+\.webp)"/g),m=>m[1]))
for(const path of photos)assert(fs.existsSync(path),path)
const local=[...photos].filter(x=>!x.includes('/'))
assert.equal(local.length,40)
for(const s of life){
 const rooms=plans[s.id],line=lines.find(l=>l.id===s.id)
 assert.equal(rooms.length,6)
 for(const r of rooms){
  const [w,h]=r.size
  assert.equal(r.posts.length,4)
  for(const [name,x,z,a,b] of r.fixtures){
   assert(Math.abs(x)+a/2<=w/2&&Math.abs(z)+b/2<=h/2,name)
   function clear(u,v){
    assert(Math.hypot(Math.max(0,Math.abs(u-x)-a/2),Math.max(0,Math.abs(v-z)-b/2))>=.45,[s.id,r.id,name,u,v].join(' '))
   }
   for(const [,u,v] of r.posts)clear(u,v)
   for(let i=1;i<r.walk.length;i++){
    const [u,v]=r.walk[i-1],[p,q]=r.walk[i]
    for(let j=0;j<=200;j++)clear(u+(p-u)*j/200,v+(q-v)*j/200)
   }
  }
 }
 for(let t=0;t<240;t++){
  fields.tick.value=t
  const phase=(t+240-line.offset)%240
  for(const mode of ['day','night','none']){
   fields.mode.value=mode
   update()
   for(const [k,r] of Object.entries(s.rooms)){
    const actual=fields[s.id+k].textContent
    if(mode==='none'&&k==='hangar')assert.match(actual,/pad clear/)
    else assert.equal(actual,mode==='night'?r.late:mode==='day'&&phase>=60&&phase<116?r.busy:r.quiet)
   }
  }
 }
}
;(async()=>{
 for(const file of local){
  const im=sharp(file),meta=await im.metadata()
  assert.equal(meta.format,'webp')
  await im.raw().toBuffer()
 }
 console.log('40 WebPs decoded, gallery links, posts, walk samples and three schedule modes passed')
})()
