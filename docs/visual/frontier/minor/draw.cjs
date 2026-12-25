const sharp=require('sharp'),fs=require('node:fs')
const {sites,records}=require('./layout.cjs')
const {sin,cos,PI,round,abs,max,min,hypot}=Math
const ink='#102834',paper='#fff6db',gold='#ffce70',cyan='#89e2df'
const colors={
 Polar:['#b6d4de','#7594a6','#e96930'],Ocean:['#bdaf80','#48827a','#1a7c86'],
 Alpine:['#899283','#4c6657','#bd672e'],Lowland:['#a8a168','#6c8754','#a15437'],
 Meadow:['#bc995b','#7e874e','#2d5791'],Ochre:['#b97450','#854930','#ba4229'],Forest:['#72906a','#305e4a','#137963']
}
const shade=(hex,k)=>'#'+hex.slice(1).match(/../g).map(c=>min(255,round(parseInt(c,16)*k)).toString(16).padStart(2,'0')).join('')
async function sheet(r,s,index){
 const [ground,leaf,accent]=colors[r.environment],sea=r.environment==='Ocean',wild=s.layer==='wild'
 let seed=1381+index*7891
 const rand=()=> (seed=seed*16807%2147483647)/2147483647
 let svg='<svg xmlns="http://www.w3.org/2000/svg" width="1800" height="1440" font-family="Segoe UI,sans-serif">'
 const rect=(x,y,w,h,c,rad=0)=>svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" rx="'+rad+'"/>'
 const text=(x,y,t,size=22,c=paper,a='start')=>svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+size+'" font-weight="600" text-anchor="'+a+'">'+t+'</text>'
 const dot=(x,y,h,c)=>svg+='<circle cx="'+x+'" cy="'+y+'" r="'+h+'" fill="'+c+'"/>'
 const poly=(points,c,line='none',w=1)=>svg+='<polygon points="'+points.map(p=>p.map(round).join(',')).join(' ')+'" fill="'+c+'" stroke="'+line+'" stroke-width="'+w+'"/>'
 const stroke=(points,c,w,dash='none')=>svg+='<polyline points="'+points.map(p=>p.map(round).join(',')).join(' ')+'" stroke="'+c+'" fill="none" stroke-linejoin="round" stroke-width="'+w+'" stroke-dasharray="'+dash+'"/>'
 const name=s.label||({radio:'Radio relay',service:'Service stop',wreck:'Salvage field',mine:'Extraction site',cave:'Geological find',habitat:'Wildlife habitat',bunker:'Observation post',research:'Field research',farm:'Farmstead',hamlet:'Hamlet',checkpoint:'Checkpoint'})[s.type]
 rect(0,0,1800,1440,ink)
 text(38,44,'SUNWARD DIVIDE     /     LOCAL SURVEY     •     '+s.layer.toUpperCase(),21,cyan)
 text(35,106,name,50)
 text(972,99,s.id.toUpperCase(),32,gold,'end')
 text(1760,51,s.lat.toFixed(4)+'° LAT     /     '+s.lon.toFixed(4)+'° LON',22,cyan,'end')
 text(1760,101,r.environment.toUpperCase()+'     /     '+s.access.toUpperCase()+'     •     '+s.via,24,paper,'end')
 const scatter=[]
 for(let i=0;i<490;i++){
  const x=rand()*100-50,y=rand()*100-50
  if(abs(x)<8||r.pads.some(([,a,b,w,d])=>abs(x-a)<w/2+1.8&&abs(y-b)<d/2+1.8))continue
  if(r.lanes.some(([, ...points])=>points.slice(1).some(([a,b],i)=>{
   const [u,v]=points[i]
   return x>min(a,u)-2&&x<max(a,u)+2&&y>min(b,v)-2&&y<max(b,v)+2
  })))continue
  if(sea&&(y< -34||s.id==='mine-02'||s.id==='wreck-02'))continue
  const tree=!sea&&!['Polar','Ochre'].includes(r.environment)&&rand()<.37
  scatter.push([tree?'pine':'stone',x,y,1+rand()*2,1,tree?3+rand()*5:rand()*1.6])
 }
 const patches=Array.from({length:650},()=>[rand()*110-55,rand()*110-55,rand()*5+1,rand()<.5?'#ffffff12':'#12252c12'])
 function view(v){
  const flat=!v,k=flat?9.4:5.6,dir=v===1?1:-1
  const cx=flat?504:1390,cy=flat?604:v===1?355:868
  const project=(x,y,z=0)=>flat?[cx+x*k,cy-y*k]:[cx+dir*k*(.8*x-.6*y),cy+dir*k*(-.6*x-.8*y)*.55-z*k*.86]
  const boxPoints=(a,b,w,d,h=0)=>[[-1,-1],[1,-1],[1,1],[-1,1]].map(([i,j])=>project(a+i*w/2,b+j*d/2,h))
  function box(x,y,w,d,h,c,z=0,roof=c,top=1){
   const base=boxPoints(x,y,w,d,z),end=boxPoints(x,y,w*top,d*top,z+h)
   if(!flat)for(const i of dir===1?[0,3]:[2,1]){
    const j=(i+1)%4
    poly([base[i],base[j],end[j],end[i]],shade(c,i%2?.53:.77))
   }
   poly(end,roof)
  }
  const frame=flat?[34,134,940,940]:[1007,v===1?134:647,758,427]
  svg+='<clipPath id="v'+v+'"><rect x="'+frame[0]+'" y="'+frame[1]+'" width="'+frame[2]+'" height="'+frame[3]+'"/></clipPath><g clip-path="url(#v'+v+')">'
  rect(...frame,flat?ground:'#213f48')
  poly(boxPoints(0,0,100,100),ground)
  for(const [x,y,r,c] of patches)if(flat||abs(x)+r<50&&abs(y)+r<50)poly(boxPoints(x,y,r,r),c)
  if(s.id==='mine-02'||s.id==='wreck-02'){
   poly(boxPoints(0,0,100,100),s.id==='mine-02'?'#236a83':'#469fa3')
   for(let i=0;i<78;i++)poly(boxPoints(46*sin(i*7),48*cos(i*1.3),4,.26),'#9fdbdf')
   if(s.id==='mine-02'){
    poly(boxPoints(0,0,86,82),ink)
    poly(boxPoints(0,0,84,80),gold)
    poly(boxPoints(0,0,83,79),'#66757b')
    for(let i=-38;i<=38;i+=4)poly(boxPoints(i,0,.12,78),'#45515c')
   }
  }else if(sea&&s.id!=='service-01'){
   poly(boxPoints(0,-44,100,12),'#217e92')
   for(let i=0;i<20;i++)poly(boxPoints(-46+4.8*i,-40-6*sin(i)**2,3,.2),'#89d9d7')
  }
  if(flat)for(let a=-40;a<=40;a+=10){
   stroke([project(a,-50),project(a,50)],'#ffffff68',1)
   stroke([project(-50,a),project(50,a)],'#ffffff68',1)
  }
  for(const [width,...p] of r.lanes){
   const points=p.map(([x,y])=>project(x,y))
   const w=width*k*(flat?1:.78)
   if(s.id==='wreck-02'){stroke(points,paper,2,'6 7');continue}
   stroke(points,wild?'#65492a77':'#4b4438',w+3)
   stroke(points,wild?'#dbb372':width>3?'#636765':sea?'#97764e':'#c6aa79',w)
   stroke(points,width>3?gold:paper,flat?2:1,width>3?'16 11':'5 7')
  }
  const objects=[...scatter,...r.pads]
  for(const [,x,y,w,d,h] of objects)if(!wild||w<4)poly(boxPoints(x+h*.25,y-h*.26,w*.95,d*.95),'#15212a48')
  objects.sort((a,b)=>project(a[1],a[2])[1]-project(b[1],b[2])[1])
  for(const [tag,x,y,w,d,h] of objects){
   if(tag==='pine'){
    box(x,y,w,w,h*.8,leaf,0,leaf,.12);box(x,y,w*.7,w*.7,h*.6,shade(leaf,1.2),h*.4,leaf,.03)
   }else if(tag==='stone')box(x,y,w,d,h,'#766f63',0,'#999081',.55)
   else if(/rocks|berm|shelf|debris|outcrop|spires|quartz|seam|drift|cave|vault|crevasse|screen/i.test(tag)){
    const rock=r.environment==='Polar'?'#bee4ef':'#897969'
    for(let i=-1;i<=1;i++)for(let j=1;j>=-1;j--){
     const z=h*(.5+.38*cos(i+j+x))
     box(x+i*w*.31,y+j*d*.31,w*.38,d*.38,z,rock,0,shade(rock,1+j*.08),.62)
    }
    if(/cave|vault/i.test(tag))box(x,y-d*.44,w*.48,d*.17,3,ink)
   }else if(/pool|tracks|grove|herd|reed beds/i.test(tag)){
    if(/pool/i.test(tag)){
     for(const [scale,col] of [[1,'#d1b787'],[.86,'#61b2bb'],[.61,'#357487']])
      poly(Array.from({length:22},(_,j)=>{
       const a=j*PI/11,r=scale*(.42+.05*sin(3*a+x)+.03*cos(7*a))
       return project(x+cos(a)*w*r,y+sin(a)*d*r)
      }),col)
    }else for(let i=0;i<12;i++){
     const a=x+sin(i*1.44+x)*w*.39,b=y+cos(i*4+y)*d*.36
     if(tag==='Herd'){
      box(a,b,1.8,.9,.8,'#87432d',.8,'#c38156')
      box(a+.7,b,.5,.5,1.4,'#9b6640',1)
      for(const u of [-.6,.6])box(a+u,b,.25,.5,.8,ink)
     }else if(tag==='Grove')box(a,b,3,3,5,leaf,0,leaf,.05)
     else if(tag==='Tracks')box(x+i-5,y+2*sin(i*.5),.6,.34,.1,ink)
     else box(a,b,1.3,1.2,1.1,'#988750',0,'#e7be58',.55)
    }
   }else if(/beds|array/i.test(tag)){
    const water=/pool/.test(tag),solar=/array/.test(tag)
    box(x,y,w,d,.3,water?'#4193a3':solar?'#294664':leaf)
    if(!water)for(let i=0;i<7;i++){
     const a=x+w*((i+.5)/7-.5)
     box(a,y,w*.10,d*.9,.4,solar?'#6387a0':/violet/i.test(tag)?'#a282b4':'#b1bc53',.3)
    }
   }else if(/mast|stack/i.test(tag)){
    box(x,y,w,d,1,ink)
    for(let i=0;i<6;i++)box(x,y,2-i*.23,2-i*.23,h/6,i%2?accent:paper,i*h/6)
    box(x,y,w,1,.7,accent,h*.72);box(x,y,2,2,1,gold,h)
   }else if(/drill|hoist|crane/i.test(tag)){
    for(const a of [-1,1])box(x+w*.32*a,y,1.7,d*.7,h*.76,accent,0,accent,.46)
    box(x,y,w,2,h*.15,'#d99538',h*.76)
    box(x,y,1,1,h*.6,ink,h*.22)
   }else if(/tank|dome/i.test(tag)){
    for(let i=0;i<5;i++){
     const t=/dome/.test(tag)?1-i*i*.032:.92
     box(x,y,w*t,d*t,h/5,i===1?accent:'#bfdae0',i*h/5,'#d8f1f2',.96)
    }
   }else if(/bins|racks|cores/i.test(tag)){
    for(let i=-1;i<=1;i++)for(const j of [-1,1])box(x+i*w*.31,y+j*d*.24,w*.27,d*.39,h,j===1?accent:'#ba8656')
   }else if(/wreck/i.test(tag)){
    for(let i=-2;i<=2;i++)if(i!==1)box(x+i*w*.19,y+sin(i)*1.5,w*.17,d*.64,h*(.55+.13*i),'#693f2b',0,'#ca8353',.69)
   }else{
    if(/canopy|tent/i.test(tag)){
     for(const a of [-1,1])for(const b of [-1,1])box(x+a*w*.42,y+b*d*.42,.55,.55,h*.84,ink)
    }else{
     box(x,y,w*.95,d*.95,h*.8,'#b8b7a7')
     for(const i of [-1,1]){
      box(x,y+i*d*.48,w*.82,.2,1.1,ink,h*.35)
      box(x,y+i*d*.49,2,.25,2.6,accent)
     }
    }
    box(x,y,w,d,h*.2,accent,h*.8,paper,.86)
    box(x,y,w*.75,1,.18,accent,h)
    box(x-w*.25,y+d*.2,2,1.6,.45,'#516777',h)
   }
  }
  if(flat){
   r.pads.forEach(([,a,b],i)=>{
    const [x,y]=project(a,b)
    dot(x,y,19,ink);text(x,y+7,i+1,21,paper,'middle')
   })
   const [x,y]=project(...r.lanes[0][1])
   dot(x,y,20,gold);text(x,y+7,'A',21,ink,'middle')
   rect(47,147,157,37,ink);text(59,174,'NORTH  ↑',21)
   rect(47,1019,242,41,ink);rect(61,1036,94,6,paper);text(173,1048,'10 m',20)
  }
  svg+='</g>'
 }
 view(0);view(1);view(2)
 text(1010,613,'01    /    LOOKING NORTHEAST',23,cyan)
 text(1010,1126,'02    /    LOOKING SOUTHWEST',23,cyan)
 text(35,1126,'100 × 100 m     /     GRID 10 m     /     A   ENTRY RESERVATION',22,gold)
 r.pads.forEach(([t,x,y,w,d,h],i)=>{
  const a=35+(i%2)*870,b=1210+Math.floor(i/2)*68
  dot(a+19,b-8,18,cyan);text(a+19,b-1,i+1,21,ink,'middle')
  text(a+55,b,t,25)
  text(a+365,b,x+' E   '+y+' N',21,cyan)
  text(a+790,b,w+' × '+d+' × '+h+' m',23,paper,'end')
 })
 text(35,1413,'PROPOSED    /    POSITION FROM CENTRE IN METRES    •    WIDTH × DEPTH × HEIGHT',19,gold)
 text(1760,1413,'STUDY   /   '+r.study.toUpperCase(),19,cyan,'end')
 await sharp(Buffer.from(svg+'</svg>')).webp({quality:85,effort:2}).toFile('sheets/'+s.id+'.webp')
}
async function main(){
 fs.mkdirSync('sheets',{recursive:true})
 const subset=process.argv.slice(2)
 let queue=records.map((r,i)=>i).filter(i=>!subset.length||subset.includes(records[i].id))
 await Promise.all(Array.from({length:3},async()=>{
  while(queue.length){
   const i=queue.shift()
   await sheet(records[i],sites[i],i)
  }
 }))
}
main().catch(e=>{console.error(e);process.exitCode=1})
