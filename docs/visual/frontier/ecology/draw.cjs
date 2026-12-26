// Node + Sharp. Use the scratch directory produced by survey.go.txt.
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const data=require('./communities.json'),world=require('../world.json')
const root=process.argv[2],read=f=>fs.readFileSync(root+'/'+f)
const sites=JSON.parse(read('sites.json')),kinds=require('../../../../server/data/frontier/flora.json')
const ink='#091d26',cream='#fff3d9',aqua='#8de2dd',gold='#ffd77e'
const rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16))
const colors=data.map(d=>rgb(d.color))
const txt=(x,y,t,n=24,c=cream,w=500,anchor='start')=>'<text font-family="Segoe UI" x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+n+'" font-weight="'+w+'" text-anchor="'+anchor+'">'+t+'</text>'
const circle=(x,y,r,c,b=ink,k=2)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" stroke="'+b+'" stroke-width="'+k+'"/>'
const rect=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
const svg=(w,h,s)=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'">'+s+'</svg>')
const save=(id,w,h,map,left,top,s)=>sharp({create:{width:w,height:h,channels:3,background:ink}}).composite([{input:map,left,top},{input:svg(w,h,s)}]).webp({quality:92}).toFile(id+'.webp')
const pad=i=>String(i+1).padStart(2,'0')
function relief(buf,width,height,local){
 const pixels=Buffer.alloc(width*height*3)
 assert.equal(buf.length,width*height*4)
 for(let i=0;i<width*height;i++){
 const j=i*4,k=buf[j],a=buf[j+3],z=buf.readInt16LE(j+1)/10
 const dx=i%width?z-buf.readInt16LE(j-3)/10:0,dy=i>=width?z-buf.readInt16LE(j-width*4+1)/10:0
 const color=a===2&&local?[247,224,177]:a===1&&local?[29,92,128]:colors[k]
 let f=1+.31*Math.tanh((dx+dy)/(local?1.1:4))
 if(local&&a===0&&Math.floor(z/10)!==Math.floor((z-dx)/10))f*=.68
 for(let t=0;t<3;t++)pixels[3*i+t]=Math.min(255,Math.round(color[t]*f))
 }
 return sharp(pixels,{raw:{width,height,channels:3}})
}
async function globe(){
 let map=await relief(read('planet.bin'),3600,1800,false).resize(2400,1200).png().toBuffer()
 let s=txt(64,60,'SUNWARD DIVIDE     /     FIELD NOTES     •     01',24,aqua,700)+txt(60,140,'Living regions of the Frontier',60,cream,700)
 s+=txt(2435,133,'5 km radius    /    North up    /    Geographic projection',25,cream,500,'end')
 const xy=o=>[60+(o.lon+180)*2400/360,190+(90-o.lat)*1200/180]
 for(let y=-60;y<=60;y+=30){
 const v=xy({lon:0,lat:y})[1]
 s+=rect(60,v,2400,1,'#ffffff55')+txt(51,v+7,y+'°',17,cream,500,'end')
 }
 for(let x=-150;x<=150;x+=30){
 let u=xy({lon:x,lat:0})[0]
 s+=rect(u,190,1,1200,'#ffffff55')+txt(u,1421,x+'°',19,cream,500,'middle')
 }
 for(let o of sites.filter(o=>o.type==='habitat'))s+=circle(...xy(o),6,cream,ink,2)
 for(let o of world.nodes.filter(o=>o.type==='capital'||o.type==='front')){
 const [x,y]=xy(o)
 s+=rect(x-8,y-8,16,16,ink)+rect(x-5,y-5,10,10,gold)+rect(x+10,y-16,51,31,ink)+txt(x+35,y+7,o.id,19,cream,700,'middle')
 }
 data.forEach((d,i)=>{
 let x=60+i%4*600,y=1495+Math.floor(i/4)*70
 s+=rect(x,y-30,52,42,d.color)+txt(x+70,y,d.title,29,cream,600)
 })
 s+=txt(60,1720,'Ivory dots   /   60 habitat sites                 Gold squares   /   capitals and fronts                 Colour   /   proposed habitat family, sampled every 0.1°',25,aqua)
 await save('planet',2520,1770,map,60,190,s)
}
const rows=[]
async function sheet(o){
 let b=read(o.id+'.bin'),marks=JSON.parse(read(o.id+'.json'))
 let counts=data.map(()=>0),dry=0
 for(let j=0;j<b.length;j+=4){
 counts[b[j]]++
 if(b[j+3]!==1)dry++
 }
 const order=counts.map((n,i)=>i).sort((a,b)=>counts[b]-counts[a])
 const theme=data.find(d=>d.id===o.id)||data[b[4*(128*256+128)]]
 const split=order.filter(i=>counts[i]).map(i=>({id:data[i].id,percent:+(counts[i]/655.36).toFixed(2)}))
 const flora=kinds.map(({id},i)=>({id,count:marks.filter(m=>m[2]===i).length})).filter(m=>m.count).sort((a,b)=>b.count-a.count)
 const trees=marks.filter(m=>m[2]<9).length
 const row={id:o.id,via:o.via||undefined,lon:+o.lon.toFixed(4),lat:+o.lat.toFixed(4),study:theme.id,split,flora,landPercent:+(dry/655.36).toFixed(2)}
 rows.push(row)
 let map=await relief(b,256,256,true).resize(1024,1024).png().toBuffer()
 let s=txt(43,53,'SUNWARD DIVIDE    /    '+o.id.toUpperCase()+(o.via?'    •    '+o.via:''),22,aqua,700)
 s+=txt(40,122,theme.title,52,cream,700)
 s+=txt(1734,66,'NORTH UP    /    768 m SQUARE',21,aqua,700,'end')+txt(1734,110,row.lat.toFixed(4)+'° latitude     '+row.lon.toFixed(4)+'° longitude',24,cream,500,'end')
 s+='<clipPath id="plot"><rect x="40" y="160" width="1024" height="1024"/></clipPath><g clip-path="url(#plot)">'
 for(let [e,n,k] of marks){
 const x=552+e*4/3,y=672-n*4/3
 s+=k<9?circle(x,y,k===3?7:4,'#123e31','#bbdb9b',1):rect(x-3,y-3,6,6,ink)
 }
 s+='</g>'+circle(552,672,15,'none',ink,6)+circle(552,672,15,'none',cream,3)
 s+=rect(64,1098,190,62,ink)+rect(85,1140,133,4,cream)+txt(85,1129,'100 m',21)
 s+=txt(1120,199,'HABITAT MIX    /    AREA',22,aqua,700)
 for(let [j,i] of order.slice(0,6).entries()){
 if(!counts[i])break
 let y=252+j*42
 s+=rect(1120,y-25,32,28,data[i].color)+txt(1172,y,data[i].title,24)+txt(1728,y,(counts[i]/655.36).toFixed(1)+'%',23,cream,500,'end')
 }
 s+=txt(1120,525,'GENERATED SOLIDS    /    '+marks.length,22,aqua,700)
 for(let [j,f] of flora.slice(0,5).entries()){
 let y=580+j*44
 s+=txt(1120,y,f.id,24)+txt(1728,y,f.count,23,cream,500,'end')
 }
 if(!flora.length)s+=txt(1120,587,'No generated trees or rocks in this frame.',23)
 s+=txt(1120,843,trees+' plants    /    '+(marks.length-trees)+' rocks',22,cream)
 s+=txt(1120,927,'PROPOSED FIELD PAIR',22,gold,700)+txt(1120,985,theme.animal,34,cream,700)+txt(1120,1024,theme.scale,23)
 s+=txt(1120,1100,theme.plant,34,cream,700)+txt(1120,1140,theme.growth,23)
 s+=txt(42,1249,'Ring   Survey centre       Green dots   Plants       Black squares   Rocks       Cream   Beds       Blue   Water       Contours   10 m',23,aqua)
 await save('maps/'+o.id,1780,1290,map,40,160,s)
}
async function run(){
 fs.mkdirSync('maps',{recursive:true})
 await globe()
 for(let o of sites)await sheet(o)
 fs.writeFileSync('survey.json',JSON.stringify(rows,null,1)+'\n')
}
run().catch(e=>{console.error(e);process.exitCode=1})
