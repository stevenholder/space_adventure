const fs=require('node:fs'),rows=require('./conditions.json'),{nodes,sites}=require('../world.json')
const areas=require('../ecology/communities.json')
const locations=[...nodes.filter(n=>!n.id.endsWith('S')),...sites].map(n=>({id:n.id,lon:n.lon,lat:n.lat,name:n.name||n.label||n.id}))
const picture=(file,label)=>'<a href="'+file+'.webp"><img loading="lazy" src="'+file+'.webp" alt="'+label+'"></a>'
const plates=rows.map(r=>{
 const area=areas.find(a=>a.id===r.id)
 return `<article id="${r.id}" style="border-color:${area.color}">
 <small>${area.title.toUpperCase()}</small><h2>${r.title}</h2>
 ${picture('sky-'+r.id,r.title+' at dawn, noon, dusk and night')}
 <section>${['dawn','noon','dusk','night'].map(k=>'<div><b>'+k.toUpperCase()+'</b><p>'+r[k]+'</p></div>').join('')}</section>
 <aside>${picture('light-'+r.id,'Terrain exposure at four local hours')}<div><small>WEATHER STUDY</small><h3>${r.event}</h3>
 <p><b>Approach</b> &nbsp; ${r.warning}</p><p><b>Peak</b> &nbsp; ${r.peak}</p><p><b>Clearing</b> &nbsp; ${r.recovery}</p>
 <p>${r.sound}</p><p class="important">${r.readability}</p>
 <a href="../ecology/maps/${r.id}.webp">Habitat survey</a> &nbsp; · &nbsp; <a href="../ecology/life-${r.id}.webp">Species</a></div></aside>
 <p><small>ILLUSTRATIVE WEST WIND &nbsp; / &nbsp; APPROACH, PEAK AND CLEARING</small></p>
 ${picture("front-"+r.id,r.event+" moving west to east")}
 </article>`
}).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Changing skies • Sunward Divide</title>
<style>
*{box-sizing:border-box}body{background:#081823;color:#fff1d7;max-width:1360px;margin:auto;padding:3vw;font:18px/1.52 system-ui}
h1,h2,h3,p{margin:0 0 .6em}h1,h2,h3{line-height:1.1;letter-spacing:-.03em}h1{font-size:clamp(40px,7vw,90px);margin:.2em 0}h2{font-size:42px}h3{font-size:31px}
small,b{color:#88e2e6;letter-spacing:.06em}a,.important,output{color:#ffd077}img{display:block;width:100%;height:auto}
header,aside,section,.bar{display:grid;gap:20px;align-items:start}section{grid-template-columns:repeat(4,1fr);margin:16px 0}
aside{grid-template-columns:4fr 5fr;gap:4vw;align-items:center}header{grid-template-columns:3fr 2fr;background:#102b3b;padding:20px;margin:28px 0;align-items:center}
.bar{grid-template-columns:repeat(3,1fr);margin:16px 0}strong{font-size:clamp(22px,3.5vw,47px);display:block}
article{border-top:5px solid;padding:28px 0 60px;scroll-margin-top:98px}nav{position:sticky;top:0;background:#081823;padding:14px 0}
input,select,button{font:inherit;max-width:100%;background:#163848;border:1px solid #558596;color:inherit;padding:8px;accent-color:#ffd077}input,header select{width:100%}button{cursor:pointer}
@media(max-width:760px){header,aside{grid-template-columns:1fr}section{grid-template-columns:1fr 1fr}nav{position:static}body{font-size:16px}}
</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; ATMOSPHERE ATLAS</small><h1>Changing skies</h1>
<p>One proposed solar clock for a 5 km world. Compare distant fronts, then open a region to see its light, weather and wildlife. All times are local solar time. The current game keeps its surface sun above the horizon.</p>
<header><div><label for="time">Haven Lock &nbsp; <output id="base"></output></label>
<input type="range" min="0" max="1435" step="5" value="360" id="time">
<div class="bar" id="capitals"></div></div>
<div><label for="location">Compare a destination</label>
<select id="location">${locations.map(o=>'<option value="'+o.id+'" '+(o.id==='X1'?'selected':'')+'>'+o.id+(o.name===o.id?'':' · '+o.name)+'</option>').join('')}</select>
<strong id="local"></strong><output id="alt"></output></div></header>
<p>These four fixed planet maps show simultaneous conditions. Select a map time to set the clock above.</p>
<section>${[0,6,12,18].map(h=>'<div><button data-hour="'+h+'">'+String(h).padStart(2,'0')+':00</button>'+picture('clock-'+h,'Global light at '+h)+'</div>').join('')}</section>
<nav><select aria-label="Region" id="region"><option value="">All twelve regions</option>${areas.map(a=>'<option value="'+a.id+'">'+a.title+'</option>').join('')}</select> &nbsp; <a href="#top">Clock ↑</a></nav>
<p>Paintings read left to right, dawn and noon above dusk and night. The smaller maps isolate terrain light at 07:00, 12:00, 17:00 and 00:00. Weather examples can occur at other hours. Select any image for full size.</p>
${plates}
<script>
const sites=${JSON.stringify(locations)},el=id=>document.getElementById(id)
const stamp=m=>new Date(60000*((Math.round(m)+1440)%1440)).toISOString().slice(11,16)
function update(){
 let t=Number(el('time').value),p=sites.find(s=>s.id===el('location').value),m=t+p.lon*4
 el('base').value=stamp(t)
 el('local').textContent=stamp(m)
 let a=Math.asin(Math.cos(p.lat*Math.PI/180)*Math.cos((m-720)*Math.PI/720))*180/Math.PI
 el('alt').value='Sun '+a.toFixed(1)+'°  ·  '+(a<-6?'Night':a>6?'Day':((m+1440)%1440<720?'Dawn':'Dusk'))
 el('capitals').innerHTML=['C0','L0','A0'].map(id=>sites.find(p=>p.id===id)).map(p=>'<div>'+p.name+'<strong>'+stamp(t+p.lon*4)+'</strong></div>').join('')
}
el('time').oninput=el('location').onchange=update
for(let b of document.querySelectorAll('button'))b.onclick=()=>{el('time').value=b.dataset.hour*60;update()}
el('region').onchange=()=>{let r=el('region').value;for(let a of document.querySelectorAll('article'))a.hidden=!!r&&a.id!==r;if(r)el(r).scrollIntoView()}
update()
</script></html>\n`)
