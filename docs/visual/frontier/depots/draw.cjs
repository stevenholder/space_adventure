const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const base='../../../../server/data/frontier/',world=require(base+'world.json'),layouts=require(base+'layouts.json')
const depots=require('./depots.json'),fleet=require('../fleet/fleet.json')
const bg='#091a26',gold='#ffd17f',ice='#85e6da',paper='#faf2da',grey='#aec5cf',blue='#263f50'
function data(t){
 const {id}=t,letter=id[0],cap=letter+'0',out=letter+(+id[1]+4),site=require(base+'sites/'+id+'.json'),layout=layouts[id]
 const name=k=>world.nodes.find(n=>n.id===k).name
 assert.equal(name(id),t.name);assert.equal(name(out),t.outpost)
 for(let [a,b] of [[cap,id],[id,out]])assert(world.edges.some(e=>e.a===a&&e.b===b&&e.type==='road'))
 const points=t.stops.map(([k,label,i=0])=>{
 const o=site.put.filter(a=>a.id.endsWith('.'+k))[i]
 return [label,o.east,o.north]
 })
 const line=fleet.find(f=>f.id===letter)
 return {...t,cap,out,capital:name(cap),color:line.color,points,site,layout,nameFn:name}
}
async function plate(d,type){
 const {id,color,site,layout}=d
 let s='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1280">'
 function rect(x,y,w,h,c,b=c,r=0){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+b+'" stroke-width="2" rx="'+r+'"/>'}
 function txt(x,y,v,n=24,c=paper,a='start'){s+='<text x="'+x+'" y="'+y+'" font-family="Segoe UI" font-size="'+n+'" font-weight="600" fill="'+c+'" text-anchor="'+a+'">'+v+'</text>'}
 const mid=(x,y,v,n,c)=>txt(x,y,v,n,c,'middle')
 function line(ps,c,w=4,dash='none'){s+='<polyline points="'+ps.map(([x,y])=>x+','+y).join(' ')+'" stroke="'+c+'" stroke-width="'+w+'" fill="none" stroke-linejoin="round" stroke-dasharray="'+dash+'"/>'}
 rect(0,0,1800,1280,bg);rect(58,53,12,98,color)
 txt(96,82,id+'    /    '+d.capital.toUpperCase()+'    →    '+d.name.toUpperCase()+'    →    '+d.outpost.toUpperCase(),24,color)
 txt(94,151,d.name+'    /    '+(type==='yard'?'Depot circulation':'Receiving and issue'),53)
 txt(1730,132,type==='yard'?'01    /    NORTH ↑':'02    /    FUNCTIONAL DETAIL',26,gold,'end')
 rect(59,201,1000,988,'#112b38')
 if(type==='yard'){
 const m=890/layout.span,X=x=>559+x*m,Y=z=>694-z*m,pt=([x,z])=>[X(x),Y(z)]
 for(let h=-layout.span/2;h<=layout.span/2;h+=20){
 line([[X(h),255],[X(h),1133]],'#1c3847',1)
 line([[114,Y(h)],[1004,Y(h)]],'#1c3847',1)
 }
 for(const [,x,z,w,h] of layout.pads)rect(X(x-w/2),Y(z+h/2),w*m,h*m,blue,'#577388',3)
 for(const r of site.roads)line(r.points.map(pt),r.width<4?'#829197':'#506675',r.width*m)
 for(const [dest,ps] of Object.entries(layout.links)){
 const kind=world.edges.find(e=>[e.a,e.b].includes(id)&&[e.a,e.b].includes(dest))?.type
 const col=dest===d.cap?gold:dest===d.out?ice:grey
 line(ps.map(pt),col,kind==='road'?7:4,kind==='road'?'none':'9 8')
 let [x,z]=ps.reduce((a,b)=>Math.hypot(...a)>Math.hypot(...b)?a:b)
 let x0=Math.min(970,Math.max(148,X(x))),y0=Y(z)+(z>=0?-31:31)+(id==='A6'&&dest==='A10'?45:0)
 rect(x0-77,y0-20,154,38,bg,col,8);mid(x0,y0+7,d.nameFn(dest),20,col)
 }
 for(const [i,[,x,z]] of d.points.entries()){
 const close=site.marks.some(a=>Math.hypot(a.east-x,a.north-z)*m<32)
 const y0=Y(z)-(close?48:0)
 if(close)line([[X(x),y0],[X(x),Y(z)]],gold,3)
 rect(X(x)-20,y0-20,40,40,gold,bg,20);mid(X(x),y0+8,i+1,23,bg)
 }
 for(const a of site.marks){
 const x=X(a.east),y=Y(a.north)
 rect(x-6,y-6,12,12,a.id==='counter'?ice:'#ff8892',bg)
 }
 txt(93,1154,'20 m',19);rect(153,1146,20*m,4,ice)
 txt(1024,1154,'20 m grid    /    east →',20,grey,'end')
 txt(1110,255,'IN   /   '+d.capital,26,gold)
 txt(1110,310,'OUT   /   '+d.outpost,26,ice)
 d.points.forEach(([label,x,z],i)=>{
 let y=408+155*i
 txt(1110,y,'0'+(i+1)+'    '+label,29,color)
 txt(1110,y+41,'E '+x+'     N '+z+' m',22,grey)
 txt(1110,y+82,d.actions[i],22)
 })
 for(const [i,a] of site.marks.entries()){
 rect(1110,891+58*i,14,14,a.id==='counter'?ice:'#ff8892')
 txt(1140,907+58*i,a.id.toUpperCase()+'    '+a.east+' , '+a.north,22)
 }
 txt(1110,1058,'Grey blocks are atlas footprints.',22,grey)
 txt(1110,1096,'Broad lanes follow the site roads.',22,grey)
 txt(1110,1134,'Dashed links are trails or tracks.',22,grey)
 }else{
 const box=(x,y,w,h,txt,c=blue)=>{rect(x,y,w,h,c,color,7);mid(x+w/2,y+h/2+8,txt,23)}
 mid(560,261,'FROM    /    '+d.capital.toUpperCase(),24,gold)
 box(110,312,565,113,'01    '+d.points[0][0],'#62492c')
 box(724,312,283,113,'Hold for review')
 line([[675,369],[724,369]],gold,5,'6 5')
 mid(559,498,'02    '+d.points[1][0].toUpperCase(),23,color)
 d.labels.forEach((label,i)=>{
 const x=110+i*316
 box(x,550,264,250,'')
 mid(x+132,597,label,23)
 for(let j=0;j<4;j++)for(let k=0;k<3;k++)rect(x+23+j*56,629+k*48,47,36,j+k+i<6?color:bg,grey,3)
 line([[x+132,803],[x+132,848]],ice,5)
 })
 line([[392,426],[392,456],[84,456],[84,671],[107,671]],gold,5)
 box(110,850,580,108,'03    '+d.points[2][0],'#1b5259')
 box(741,850,266,108,'Empty returns')
 line([[400,958],[400,1013]],ice,5)
 box(110,1014,580,104,'OUT    /    '+d.outpost.toUpperCase(),'#1b5259')
 mid(873,1073,'Separate lane',21,grey)
 txt(1110,264,'SHIFT NOTES',26,color)
 const notes=[['01   Receive',d.actions[0],'Match the incoming truck and manifest.'],['02   Put away',d.actions[1],'Count once at the depot receipt.'],['03   Pick and release',d.actions[2],'Verify the road before releasing the load.'],['04   Return','Park off the active pick lane.','Keep counter and capture access clear.']]
 notes.forEach(([a,b,c],i)=>{let y=363+202*i;txt(1110,y,a,29,gold);txt(1110,y+47,b,22);txt(1110,y+86,c,22,grey)})
 }
 txt(59,1242,type==='yard'?'Site metres    /    numbered structures are reference points, not parking positions':'Workflow schematic    /    rack groups show visual variety, not case capacity or building dimensions',22,grey)
 txt(1730,1242,'SUNWARD DIVIDE    /    FRONTIER',22,color,'end')
 await sharp(Buffer.from(s+'</svg>')).webp({quality:94}).toFile(id+'-'+type+'.webp')
}
async function run(){
 for(const t of depots){
 const d=data(t)
 await plate(d,'yard');await plate(d,'store')
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
