const fs=require('node:fs'),fleet=require('./fleet.json'),stats=require('./references.json')
const image=(n,title)=>'<a href="'+n+'.webp"><img loading="lazy" alt="'+title+'" src="'+n+'.webp"></a>'
const kinds={buggy:'Civilian buggy',utility:'Utility rover',patrol:'Military patrol',truck:'Supply truck',scout:'Reconnaissance aircraft',shuttle:'Passenger shuttle'}
const cards=fleet.map(f=>`<article id="${f.code}" style="--paint:${f.color}">
<small>${f.make} &nbsp; / &nbsp; ${f.color}</small><h2>${f.name}</h2><h3>${f.signature}</h3><p>${f.finish} ${f.shape}</p>
${f.vehicles.map(v=>{
 const key=f.code+'-'+v.kind,r=stats.find(a=>a.key===key)
 const link=v.kind==='scout'?'../routines/maps/'+v.via+'.webp':v.kind==='shuttle'?'../capitals/'+v.via+'-deck.webp':'../routes/sheets/'+v.via+'.webp'
 return `<section data-role="${v.kind}"><small>${kinds[v.kind]} &nbsp; / &nbsp; ${v.proposal?'Proposed truck body':'Service study'}</small>
 <h3>${v.call} · ${v.role}</h3>
 <div class="pair">${image('fleet-'+key,v.call+' perspective study')}${image('plans/'+key,r.reference+' reference')}</div>
 <div class="pair"><p>${v.feature} ${v.job} <a href="${link}">${v.place} ↗</a></p>
 <p><b>${r.reference}</b><br>${r.seats} seats including crew · ${r.cargo} kg hold · ${r.clear} m placement clearance</p></div>
 ${v.proposal?'<details><summary>Proposed body layout · '+v.call+'</summary>'+image('body-'+key,'Proposed packaging plan')+'</details>':''}</section>`
}).join('')}</article>`).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Frontier fleet register</title><style>
*{box-sizing:border-box}body{font:18px/1.55 system-ui;background:#091c27;color:#fff2da;margin:auto;padding:3vw;max-width:1600px}
small,b{color:#8ee1e4}a,summary,output{color:#ffd079}h1,h2,h3{line-height:1.1;letter-spacing:-.03em;margin:.3em 0 .5em}h1{font-size:clamp(45px,6vw,90px)}h2{font-size:44px}h3{font-size:29px}
section{border-top:1px solid #335364;padding:30px 0}article{border-top:8px solid var(--paint);padding:24px 0 40px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px}img{display:block;width:100%;height:auto}
nav{position:sticky;top:0;background:#091c27;padding:14px 0}select{max-width:100%;font:inherit;color:inherit;background:#18374a;border:1px solid #41778e;padding:9px}
summary,select{cursor:pointer}aside{padding:18px;background:#113140;margin:26px 0}output{display:block;margin:12px 0}details img{max-width:1050px}
@media(max-width:800px){.pair{grid-template-columns:1fr}nav{position:static}}
</style><small>SUNWARD DIVIDE &nbsp; / &nbsp; FIELD REFERENCE</small><h1>Frontier fleet register</h1>
<p>Compare six roles across three factions. Each painting explores a service identity. The adjacent drawing uses the existing model and vehicle data. Patrol and supply studies share the neutral truck as their size reference. Expand their body layouts to see the proposed differences.</p>
<aside><b>Centred ground vehicle · stationary fit check</b><p>Compare the reference hull with a straight opening. This ignores turning, grade, wheel travel, obstacles and doors.</p>
<select id="base" aria-label="Reference vehicle">${[...new Set(stats.filter(r=>r.reference.startsWith('vehicle')).map(r=>r.reference))].map(id=>'<option>'+id+'</option>').join('')}</select>
<select id="lane" aria-label="Opening width"><option value="5">Truck door · 5 × 4.6 m</option><option value="7">Track · 7 m</option><option value="12">Road · 12 m</option></select>
<output id="fit"></output></aside>
<nav><select aria-label="Faction" id="faction"><option value="">All factions</option>${fleet.map(f=>'<option value="'+f.code+'">'+f.name+'</option>').join('')}</select>
<select aria-label="Service class" id="kind"><option value="">All roles</option>${Object.entries(kinds).map(([k,name])=>'<option value="'+k+'">'+name+'</option>').join('')}</select> &nbsp; <a href="#top">Top ↑</a></nav>
${cards}
<script>
const stats=${JSON.stringify(stats)},el=id=>document.getElementById(id)
function fit(){
 const r=stats.find(a=>a.reference===el('base').value),w=Number(el('lane').value)
 el('fit').value=((w-r.width)/2).toFixed(2)+' m per side'+(w===5?' · '+(4.6-r.upper).toFixed(2)+' m above hull at level origin':'')
}
el('base').value='vehicle.truck.neutral'
el('base').onchange=el('lane').onchange=fit
fit()
function filter(){
 const f=el('faction').value,k=el('kind').value
 for(const a of document.querySelectorAll('article'))a.hidden=!!f&&a.id!==f
 for(const a of document.querySelectorAll('section'))a.hidden=!!k&&a.dataset.role!==k
}
el('faction').onchange=el('kind').onchange=filter
</script></html>\n`)
