const fs=require('node:fs'),lines=require('./lines.json')
const image=(file,label)=>'<a href="'+file+'.webp"><img src="'+file+'.webp" alt="'+label+'"></a>'
const content=lines.map(r=>`<article id="${r.id}"><small>${r.id} · ${r.port} · +${r.offset} s offset</small>
<h2>${r.name}</h2><section>${image(r.id+'-access','Passenger movement and clearance')}${image('passenger-'+r.id[0],'Passenger views toward and away from the shuttle')}</section>
<p><b>${r.crew[0]}</b> &nbsp; ${r.crew[1]}</p>
<a href="../capitals/${r.id}-deck.webp">Hull survey</a> · <a href="../capitals/${r.id}-arrival.webp">Pilot approach</a> · <a href="../fleets/plans/${r.id[0]}-shuttle.webp">Shuttle reference</a> · <a href="../kits/kit-${r.id[0]}-uniform.webp">Duty uniform</a></article>`).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Frontier orbital transfers</title>
<style>
*{box-sizing:border-box}body{font:18px/1.55 system-ui;background:#081c28;color:#fff2d8;margin:auto;max-width:1550px;padding:3vw}
small,b{color:#8ce3e7}a,output{color:#ffcf7a}h1,h2,h3{line-height:1.08;margin:.35em 0;letter-spacing:-.03em}h1{font-size:clamp(46px,6vw,84px)}h2{font-size:42px}
section,#board{display:grid;gap:16px;grid-template-columns:1fr 1fr}#board{grid-template-columns:repeat(3,1fr)}
article{border-top:2px solid #42707d;padding:28px 0;margin-top:30px}img{width:100%;display:block}
#board div{padding:20px;background:#113443}input{width:100%;accent-color:#ffcf7a}button{padding:10px;color:inherit;background:#193b51;border:1px solid #698ba1;cursor:pointer;font:inherit}
@media(max-width:800px){section,#board{grid-template-columns:1fr}}
</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; STATION OPERATIONS</small><h1>Orbital transfers</h1>
<p>Compare all three scheduled lines in one 240-second cycle. This offline preview assumes service is running. The game server owns boarding and departure.</p>
<label for="tick">Shared cycle second &nbsp; <output id="seconds"></output></label>
<input id="tick" type="range" min="0" max="239" value="60">
<div id="board"></div><p><button id="sample">Sample computer clock</button> <button id="close">Show Compact ramp closure</button></p>
<p>Each shuttle carries six passengers and two crew. The ramp shuts four seconds before departure. Select an image for full size.</p>
${content}
<script>
const lines=${JSON.stringify(lines)},el=id=>document.getElementById(id)
function phase(r,t){
 const a=r.flight,b=a+r.stand[1],c=b+a,d=c+r.stand[0],p=((t-r.offset)%d+d)%d
 const end=p<a?a:p<b-4?b-4:p<b?b:p<c?c:p<d-4?d-4:d
 const label=p<a?'Ascending':p<b-4?'Station boarding':p<b?'Station ramp shut':p<c?'Descending':p<d-4?'Surface boarding':'Surface ramp shut'
 return {label,remaining:end-p}
}
function update(){
 const t=+el('tick').value
 el('seconds').value=t+' / 240'
 el('board').innerHTML=lines.map(r=>{
 const s=phase(r,t)
 return '<div><a href="#'+r.id+'">'+r.name+'</a><h3>'+s.label+'</h3>'+s.remaining+' s until next change</div>'
 }).join('')
}
el('tick').oninput=update
el('sample').onclick=()=>{el('tick').value=Math.floor(Date.now()/1000)%240;update()}
el('close').onclick=()=>{el('tick').value=116;update()}
update()
</script></html>\n`)
