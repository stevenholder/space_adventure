const fs=require('fs'),assert=require('assert/strict'),sharp=require('sharp'),fleet=require('./fleet.json')
const ui={team:{selectedIndex:0},step:{value:0},map:{getContext:()=>({fillRect(){},fillText(){}})}}
const run=new Function('document',fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]+';return select')({body:{style:{setProperty(){}}},getElementById:k=>ui[k]??={}})
async function test(){
 const art=new Set()
 for(const [i,t] of fleet.entries()){
  ui.team.selectedIndex=i
  for(let j=0;j<8;j++){
   ui.step.value=j
   run()
   assert(ui.phase.textContent.startsWith((j+1)+' / 8'))
   assert(ui.route.textContent.includes(t.capital))
   assert(fs.existsSync(ui.pier.href))
   for(const [,path] of ui.plates.innerHTML.matchAll(/src="([^"]+)"/g)){
    assert(path.startsWith(t.id+'-'))
    art.add(path)
   }
  }
 }
 assert.equal(art.size,12)
 for(const path of art){
  const im=sharp(path),m=await im.metadata()
  assert.equal(m.format,'webp')
  assert(m.width>=1500)
  await im.raw().toBuffer()
 }
 console.log('24 gallery states, pier links and 12 WebPs verified')
}
test().catch(e=>{console.error(e);process.exitCode=1})
