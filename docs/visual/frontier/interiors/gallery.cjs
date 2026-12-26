const fs=require('node:fs'),life=require('./life.json'),lines=require('../stations/lines.json')
const roles={hangar:'Hangar',market:'Shop',exchange:'Trading hall',commons:'Canteen',home:'Living quarters',service:'Service room'}
const photo=(n,t)=>'<a href="'+n+'.webp"><img loading="lazy" alt="'+t+'" src="'+n+'.webp"></a>'
const pages=life.map(t=>{
 const id=t.id
 const rooms=Object.entries(t.rooms).map(([k,r])=>`<section data-kind="${k}">
 <small>${roles[k].toUpperCase()} · ${k==='hangar'?'EXISTING DECK':'PROPOSED ANNEX'}</small>
 <h3>${r.title}</h3>
 <div class="pair">${photo(id+'-'+k,r.title+' overhead')}${k==='service'?'<div class="staff"><b>'+r.staff+'</b><p>'+r.quiet+'</p><p>'+r.busy+'</p><p>'+r.late+'</p></div>':photo('hub-'+id[0]+'-'+k,r.title+' interior views')}</div>
 <div class="line"><b>${r.staff}</b> &nbsp; <span id="${id+k}"></span></div>
 <p class="sound">Local sound · ${r.audio}</p></section>`).join('')
 return `<article id="${id}" style="--tone:${t.color}"><h2>${t.name}</h2>
 <p>${t.cue}</p><output id="status${id}"></output>
 <details open><summary>Whole station · hangar and proposed extension</summary>
 ${photo(id+'-overview','Station overview')}</details>
 <section data-kind="freight"><h3>Home freighter to ${lines.find(l=>l.id===id).port}</h3>
 <div class="pair">${photo(id+'-freight','Proposed freight pier')}${photo('freight-triptych','Three factions demonstrating docking, transfer and loading')}</div>
 <p>Independent freight flights. Select the plan for the cargo route and the painting for shared handling references.</p></section>
 <p><a href="../stations/${id}-access.webp">Boarding plan</a> · <a href="../stations/passenger-${id[0]}.webp">Passenger views</a> · <a href="../capitals/${id}-deck.webp">Existing hull</a> · <a href="../kits/kit-${id[0]}-uniform.webp">Crew uniform</a></p>
 ${rooms}</article>`
}).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orbital neighbourhoods • Frontier</title>
<style>
*{box-sizing:border-box}body{background:#091c28;color:#fff4dc;font:18px/1.5 system-ui;max-width:1580px;margin:auto;padding:3vw}
h1,h2,h3{line-height:1.1;letter-spacing:-.035em;margin:.28em 0}h1{font-size:clamp(44px,6vw,86px)}h2{font-size:46px}h3{font-size:32px}
b,small,.sound{color:#94e4e5}a,summary,output{color:#ffd177}summary,select,input{cursor:pointer}
article{border-top:8px solid var(--tone);padding:32px 0}section{border-top:1px solid #406077;padding-top:28px}
nav{position:sticky;top:0;background:#091c28;padding:10px 0;display:flex;gap:14px;flex-wrap:wrap;align-items:center}
select{max-width:100%;font:inherit;color:inherit;background:#17374a;border:1px solid #507d87;padding:8px}
input{width:min(260px,55vw);accent-color:#ffd177;vertical-align:middle}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:20px 0}img{width:100%;height:auto;display:block}details img{max-width:1000px;margin:15px 0}
details{margin-top:20px}.staff,.line{padding:18px;background:#133342}.staff{padding:4vw}.sound{font-size:16px}
@media(max-width:850px){nav{position:static}.pair{grid-template-columns:1fr}}
</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; ORBITAL LIFE</small><h1>Between departures</h1>
<p>Compare three orbital hubs. Filter by room, then move the shared clock to change crew activity. Night shift is an art direction preview. Select an image for full size.</p>
<p>The existing landing decks stay in place. The rear links and rooms are proposed additions. This offline study does not report live service.</p>
<nav>
<select aria-label="Station" id="station"><option value="">All stations</option>${life.map(t=>'<option value="'+t.id+'">'+t.name+'</option>').join('')}</select>
<select aria-label="Room" id="room"><option value="">All rooms</option><option value="freight">Freight pier</option>${Object.entries(roles).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('')}</select>
<select aria-label="Shift" id="mode"><option value="day">Follow arrivals</option><option value="night">Night shift</option><option value="none">No service</option></select>
<label>Cycle <input type="range" id="tick" min="0" max="239" value="70"> <output id="time"></output></label>
</nav>
${pages}
<script>
const lines=${JSON.stringify(lines)},life=${JSON.stringify(life)},el=id=>document.getElementById(id)
function update(){
 const t=+el('tick').value,choice=el('station').value,room=el('room').value,m=el('mode').value
 el('time').value=t+' s'
 for(const a of document.querySelectorAll('section'))a.hidden=!!room&&a.dataset.kind!==room
 for(let s of life){
 const l=lines.find(x=>x.id===s.id),p=(t+240-l.offset)%240
 const wave=p>=60&&p<116
 el(s.id).hidden=!!choice&&s.id!==choice
 el('status'+s.id).value=m==='none'?'No service':(p<60?'Ascending':wave?'Boarding open':p<120?'Ramp closed':p<180?'Descending':p<236?'Surface boarding':'Surface ramp closed')+' · '+(m==='night'?'Night shift':wave?'Arrival wave':'Between flights')
 for(let [k,r] of Object.entries(s.rooms)){
 el(s.id+k).textContent=m==='none'&&k==='hangar'?'Keep the pad clear and direct passengers to the service board.':m==='night'?r.late:m==='day'&&wave?r.busy:r.quiet
 }
 }
}
for(const id of ['station','room','mode','tick'])el(id).oninput=update
el('room').onchange=()=>{for(let d of document.querySelectorAll('details'))d.open=!el('room').value}
update()
</script></html>\n`)
