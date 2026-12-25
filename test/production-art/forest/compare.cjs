const sharp=require('sharp'),fs=require('fs'),assert=require('node:assert/strict')
const stats=require('./results.json')
const tags=stats.map((r,i)=>Buffer.from(`<svg width="1280" height="104"><rect width="1280" height="104" fill="#0c202b"/><path d="M0 0H8V104H0Z" fill="${i?'#fac37d':'#87dfcb'}"/><g font-family="Arial" font-size="30" fill="#eff6ff"><text x="28" y="63" font-weight="bold" fill="${i?'#fac37d':'#87dfcb'}">${i?500:250} TREES</text><text x="280" y="63">GPU   ${r.gpu.toFixed(2)} ms</text><text x="618" y="63">Frame p95   ${r.frame95.toFixed(2)} ms</text><text x="1040" y="63">${r.draws} draws</text></g></svg>`))
const footer=Buffer.from('<svg width="2560" height="80"><g font-family="Arial" font-size="29" fill="#dce6ee"><text x="28" y="51">LARCH RIDGE     /     Native detail below each view</text><text x="1270" y="51">Godot 4.7.2    •    3840 × 2160    •    RTX 5090    •    Three runs per density</text></g></svg>')
async function one(i){
 const name='C'+String(i).padStart(4,'0')+'.jpg'
 const panels=await Promise.all(stats.map(async(r,j)=>{
 const left=j*1280
 const f=sharp('frames'+r.tag+'/'+name)
 const input=await f.clone().resize(1280).png({compressionLevel:0}).toBuffer()
 const crop=await f.extract({left:1280,top:850,width:1280,height:536}).png({compressionLevel:0}).toBuffer()
 return [{input,top:0,left},{input:tags[j],top:720,left},{input:crop,top:824,left}]
 }))
 await sharp({create:{width:2560,height:1440,channels:3,background:'#0c202b'}}).composite([...panels.flat(),{input:footer,top:1360,left:0}]).jpeg({quality:95}).toFile('framesCompare/'+name)
}
async function go(){
 for(let i=0;i<480;i+=4){
 await Promise.all([0,1,2,3].map(j=>one(i+j)))
 }
 for(let r of stats){
 assert.deepEqual(require('./movie-'+r.tag+'.json').changes,require('./multi-'+r.tag+'-1.json').changes)
 assert.equal(fs.readdirSync('frames'+r.tag).filter(x=>x.endsWith('.jpg')).length,480)
 }
 console.log('Validated both paths and frame counts')
}
go()
