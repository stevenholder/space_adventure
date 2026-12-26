// Offline design studies. Input grids are the ecology survey scratch output.
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const conditions=require('./conditions.json'),areas=require('../ecology/communities.json')
const sites=require('../ecology/survey.json'),{nodes}=require('../world.json')
const get=id=>fs.readFileSync(process.argv[2]+'/'+id+'.bin')
const ink='#081b29',cream='#fff1d7',ice='#87e3ed',gold='#ffcd77'
const {sin,cos,asin,PI,min,max,round,floor,hypot}=Math,D=PI/180
const clamp=x=>min(1,max(0,x)),rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16))
const colors=areas.map(a=>rgb(a.color))
const txt=(x,y,t,n=25,c=cream,w=500,a='start')=>'<text x="'+x+'" y="'+y+'" fill="'+c+'" font-family="Segoe UI" font-weight="'+w+'" font-size="'+n+'" text-anchor="'+a+'">'+t+'</text>'
const box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
const svg=(w,h,s)=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'">'+s+'</svg>')
const raw=(b,w,h)=>sharp(b,{raw:{width:w,height:h,channels:3}})
const save=(file,w,h,tiles,s)=>sharp({create:{width:w,height:h,channels:3,background:ink}}).composite([...tiles,{input:svg(w,h,s)}]).webp({quality:92}).toFile(file+'.webp')
function solar(hour,lat){
 let a=(hour-12)*PI/12,p=lat*D
 return [-sin(a),-sin(p)*cos(a),cos(p)*cos(a)]
}
const clock=(h,lon)=>new Date(60000*((round(h*60+lon*4)+1440)%1440)).toISOString().slice(11,16)
async function globe(h,b){
 const dst=Buffer.alloc(3600*1800*3)
 for(let y=0;y<1800;y++){
 let lat=90-y/10
 for(let x=0;x<3600;x++){
 const i=y*3600+x,k=b[4*i],v=solar(h+(x/10-180)/15,lat)[2]
 const sun=clamp((v+.13)/.53),edge=max(0,1-Math.abs(v)*7)
 const land=colors[k]
 for(let j=0;j<3;j++)dst[i*3+j]=min(255,land[j]*(.16+.78*sun)+[1,9,20][j]*(1-sun)+[118,58,25][j]*edge)
 }}
 let title=clock(h,0)
 let s=txt(52,54,'SUNWARD DIVIDE    /    PROPOSED SOLAR CLOCK',22,ice,700)+txt(50,123,'One moment across the Frontier',50,cream,700)+txt(2040,113,'Haven Lock    '+title,36,gold,700,'end')
 for(let x=-150;x<=150;x+=30){
 let u=50+(x+180)*2000/360
 s+=box(u,160,1,1000,'#ffffff44')+txt(u,1200,clock(h,x),22,cream,500,'middle')
 }
 for(let p of nodes.filter(n=>n.type==='capital'||n.type==='front')){
 const x=50+round((p.lon+180)*2000/360),y=160+round((90-p.lat)*1000/180),dx=x>1800?-155:12
 s+=box(x+dx,y-23,143,44,ink)+box(x-6,y-6,12,12,gold)+txt(x+dx+11,y+7,p.id+'   '+clock(h,p.lon),22,cream,700)
 }
 s+=txt(50,1262,'LOCAL SOLAR TIME     /     WEST TO EAST',20,ice,700)+txt(2050,1262,'Warm bands mark sunrise and sunset    •    Equinox study    •    North up',22,cream,500,'end')
 s+=txt(50,1344,['C0','L0','A0'].map(id=>{let p=nodes.find(n=>n.id===id);return p.name+'   '+clock(h,p.lon)}).join('          /          '),35,gold,650)
 const input=await raw(dst,3600,1800).resize(2000,1000).png().toBuffer()
 await save('clock-'+h,2100,1390,[{input,left:50,top:160}],s)
}
async function sheet(d){
 const o=sites.find(t=>t.id===d.id),b=get(o.id),tiles=[]
 assert.equal(b.length,256*256*4)
 let s=txt(42,53,'SUNWARD DIVIDE    /    LOCAL LIGHT STUDY',22,ice,700)+txt(40,119,d.title,52,cream,700)
 s+=txt(1640,58,'NORTH UP   /   768 m SQUARE',21,ice,700,'end')+txt(1640,109,o.lat.toFixed(2)+'° latitude    '+o.lon.toFixed(2)+'° longitude',24,cream,500,'end')
 const height=(x,y)=>b.readInt16LE(4*(max(0,min(255,y))*256+max(0,min(255,x)))+1)/10
 for(const [j,h] of [7,12,17,0].entries()){
 const left=40+824*(j%2),top=209+862*floor(j/2),dst=Buffer.alloc(256*256*3)
 let [east,north,up]=solar(h,o.lat)
 s+=txt(left,top-18,['MORNING','NOON','EVENING','MIDNIGHT'][j]+'    /    '+clock(h,0),24,gold,700)+txt(left+780,top-18,'Sun   '+round(asin(up)/D)+'°',23,cream,500,'end')
 for(let y=0;y<256;y++)for(let x=0;x<256;x++){
 const i=y*256+x,kind=b[i*4],flag=b[i*4+3],water=flag===1,bed=flag===2
 let z=height(x,y),dx=(height(x+1,y)-height(x-1,y))/6,dy=(height(x,y-1)-height(x,y+1))/6
 let light=max(0,(up-east*dx-north*dy)/hypot(1,dx,dy)),shade=1
 if(up>0&&!water)for(let m=2;m<=96;m+=2){
 const u=round(x+east*m),v=round(y-north*m)
 if(u<0||u>255||v<0||v>255)break
 if(height(u,v)>z+3*m*up+.7){shade=.16;break}
 }
 const albedo=water?[33,105,145]:bed?[211,182,135]:colors[kind]
 const gradient=water?0:Math.tanh(dx+dy)
 const night=up<0,ambient=night?.27:.53,direct=night?0:(.15+.55*light)*shade
 for(let k=0;k<3;k++){
 const temp=j===0?[1.16,.91,.71]:j===2?[1.28,.76,.46]:[1,1,1]
 const tint=night?[.55,.91,1.48]:[.79,.96,1.19]
 let c=albedo[k]*(ambient*tint[k]*(1+gradient*.26)+direct*temp[k])
 if(water)c+=[5,14,23,3][j]*(1+.55*sin(.1*x+.45*y+sin(x*.16)))
 if(night&&bed)c+=[32,22,6][k]
 dst[3*i+k]=min(255,max(0,round(c)))
 }}
 const input=await raw(dst,256,256).resize(780,780).png().toBuffer()
 tiles.push({input,left,top})
 s+=box(left+16,top+715,148,46,ink)+box(left+26,top+747,102,4,cream)+txt(left+26,top+740,'100 m',18)
 }
 s+=txt(42,1912,'Terrain light only    /    Pale beds    •    Blue water    •    No lamp or canopy simulation',23,ice)+txt(42,1964,'Weather pass    /    '+d.event,28,gold,700)+txt(1640,1964,d.readability,23,cream,500,'end')
 await save('light-'+d.id,1685,2008,tiles,s)
}
async function front(d){
 const b=get(d.id),o=sites.find(t=>t.id===d.id)
 const trees=JSON.parse(fs.readFileSync(process.argv[2]+'/'+d.id+'.json'))
 const density=new Float32Array(65536)
 for(let [e,n,k] of trees){
 if(k>=9)continue
 const a=round(128+e/3),c=round(128-n/3)
 for(let y=max(0,c-6);y<min(256,c+7);y++)for(let x=max(0,a-6);x<min(256,a+7);x++)
 density[y*256+x]+=max(0,1-hypot(x-a,y-c)/6)
 }
 const tiles=[],key={mist:'Low banks and water',dust:'Bare earth in the wind',rain:'Rain over open ground',snow:'Exposed snow and ridges',wind:'Open grass and saddles',spray:'Wind over water'}
 const z=(x,y)=>b.readInt16LE(4*(max(0,min(255,y))*256+max(0,min(255,x)))+1)/10
 let s=txt(44,54,'WEATHER REHEARSAL     /     '+d.id.toUpperCase(),22,ice,700)+txt(40,124,d.event,58,cream,700)
 s+=txt(1900,60,'NORTH UP    /    768 m SQUARE    /    WEST WIND  →',23,ice,700,'end')+txt(1900,120,key[d.effect],32,cream,600,'end')
 for(let j=0;j<3;j++){
 const dst=Buffer.alloc(65536*3),left=40+j*632
 for(let i=0;i<65536;i++){
 const x=i%256,y=floor(i/256),h=z(x,y),water=b[i*4+3]===1,bed=b[i*4+3]===2
 const canopy=clamp(density[i]*.48),lee=clamp((z(x-10,y)-h)/12)
 const openness=(1-.7*canopy)*(1-.65*lee)
 const factor={mist:water?1:.09+.8*clamp(1-h/45),dust:water?0:openness,rain:1-.8*canopy,snow:water?0:openness,wind:water?.18:openness,spray:water?1:.1}[d.effect]
 const a=(x-[-26,120,277][j]+22*sin(y*.031)+9*sin(y*.084)+5*cos(.17*y+.09*x))/88
 const fx=(bed?0:factor)*Math.exp(-a*a)*(.89+.11*sin(.48*y+.08*x))
 const shade=1+.3*Math.tanh((h-z(x-1,y)+h-z(x,y-1))/2)
 const base=bed?[255,224,156]:water?[26,71,102]:colors[b[4*i]].map(t=>t*.5*shade*(1-.38*canopy))
 for(let k=0;k<3;k++)dst[i*3+k]=round(base[k]*(1-fx)+[131,239,240][k]*fx)
 }
 const input=await raw(dst,256,256).resize(600,600).png().toBuffer()
 tiles.push({input,left,top:230})
 s+=txt(left,208,['01    APPROACH','02    PEAK','03    CLEARING'][j],25,gold,650)
 s+=box(left+18,761,130,54,ink)+txt(left+30,790,'100 m',18)+box(left+30,799,78,4,cream)
 }
 s+=txt(40,897,'CYAN    Suggested effect strength',25,ice,650)+txt(665,897,'SAND    Road and pad beds',25,gold,650)+txt(1302,897,'BLUE    Water',25,cream,650)
 s+=txt(40,968,d.readability,28,cream,600)+txt(1900,968,'Study only    /    '+o.lat.toFixed(2)+'° lat    '+o.lon.toFixed(2)+'° lon',22,ice,500,'end')
 await save('front-'+d.id,1944,1020,tiles,s)
}
async function run(){
 const b=get('planet')
 assert.equal(b.length,25920000)
 for(let h of [0,6,12,18])await globe(h,b)
 for(let d of conditions){await sheet(d);await front(d)}
}
run().catch(e=>{console.error(e);process.exitCode=1})
