const fs=require('node:fs'),teams=require('./identity.json'),items=require('../../../../server/data/items.json').items
const labels={civil:'Civilian clothing',uniform:'Duty uniform',scout:'Scout armor',heavy:'Bulwark armor',arms:'Weapon finishes',gear:'Equipment'}
const item=id=>items.find(i=>i.id===id)
function kit(f,k){
 const under='undersuit.camo.'+f.id
 switch(k){
 case 'civil':return ['undersuit.standard']
 case 'uniform':return [under]
 case 'scout':case 'heavy':return [under,...['helmet','suit','legs','gloves','boots'].map(piece=>'armor.'+piece+'.'+(k==='heavy'?'bulwark':'scout')),'pack.scout']
 case 'arms':return ['weapon.pulse','weapon.dmr','weapon.smg','weapon.sidearm']
 case 'gear':return ['pack.scout','gadget.scanner','tool.drill','consumable.medkit']
 }
}
const rows=teams.flatMap(f=>Object.keys(labels).map(k=>({faction:f.id,study:k,mode:k==='arms'?'alternatives':'references',items:kit(f,k)})))
fs.writeFileSync('references.json',JSON.stringify(rows,null,2)+'\n')
const image=(file,label)=>'<a href="'+file+'.webp"><img src="'+file+'.webp" loading="lazy" alt="'+label+'"></a>'
const content=teams.map(f=>`<article id="${f.code}" style="--tone:${f.palette[0]}"><small>${f.mark.toUpperCase()} &nbsp; / &nbsp; ${f.palette[0]}</small>
<h2>${f.name}</h2><p>${f.shape} · ${f.visor} · ${f.detail}</p>
<details><summary>Recognition card and colour samples</summary>${image('identity-'+f.code,f.mark)}</details>
<section>${Object.entries(labels).map(([k,label])=>`<div class="card" data-role="${k}">
<h3>${label}</h3>${image('kit-'+f.code+'-'+k,f.name+' '+label)}
<p>${f.notes[k]}</p><details><summary>${k==='arms'?'Select one primary':'Catalog references'}</summary>
${kit(f,k).map(id=>'<p><b>'+item(id).name+'</b> · '+(item(id).slot||item(id).kind)+'<br><code>'+id+'</code></p>').join('')}</details>
</div>`).join('')}</section>
<p>See these crews at <a href="../routines/maps/${f.town}.webp">work</a>, <a href="../routines/maps/${f.post}.webp">on watch</a> and <a href="../capitals/${f.station}-deck.webp">on the station deck</a>.</p>
</article>`).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Frontier field kit</title><style>
*{box-sizing:border-box}body{font:18px/1.5 system-ui;color:#fff3db;background:#091a25;margin:auto;max-width:1560px;padding:3vw}
h1,h2,h3,p{margin:0 0 .6em}h1,h2,h3{letter-spacing:-.03em;line-height:1.1}h1{font-size:clamp(42px,6vw,84px);margin:.3em 0}h2{font-size:43px}h3{font-size:28px}
b,small{color:#8ce3e7}a,summary,output{color:#ffd075}article{border-top:8px solid var(--tone);padding:26px 0 40px}
section{display:grid;grid-template-columns:1fr 1fr;gap:26px;margin:24px 0}img{display:block;width:100%;height:auto;margin-bottom:12px}details img{max-width:900px}
select,button{font:inherit;color:inherit;background:#143546;max-width:100%;border:1px solid #4f7988;padding:8px}button,summary{cursor:pointer}
nav{background:#091a25;position:sticky;top:0;padding:14px 0;z-index:2}aside{background:#112e3c;padding:22px;margin:18px 0}
#test{display:block;margin:16px auto;max-width:700px;max-height:500px;object-fit:contain}output{display:block;margin-top:10px}
.grey img{filter:grayscale(1)}.dusk img{filter:saturate(.4) brightness(.48) contrast(1.12)}
@media(max-width:820px){section{grid-template-columns:1fr}nav{position:static}}
</style><small>SUNWARD DIVIDE &nbsp; / &nbsp; VISUAL DEVELOPMENT</small><h1>Frontier field kit</h1>
<p>Compare civilian and military silhouettes, service marks and personal equipment. The paintings explore appearance. Catalog references preserve existing item slots. Select an image for full size.</p>
<nav><select id="team" aria-label="Faction"><option value="">All factions</option>${teams.map(f=>'<option value="'+f.code+'">'+f.name+'</option>').join('')}</select>
<select id="role" aria-label="Kit"><option value="">All studies</option>${Object.entries(labels).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('')}</select>
<select id="view" aria-label="Preview"><option value="">Colour</option><option value="grey">Grayscale</option><option value="dusk">Dim light</option></select>
</nav>
<aside><details id="quiz"><summary>Recognition test · identify a crew without labels</summary>
<p>Try grayscale first. Look at the collar, shoulder and pack. Dim light is a visibility preview only.</p><img id="test" alt="Unlabelled costume study">
${teams.map(f=>'<button data-team="'+f.code+'">'+f.name+'</button>').join(' ')} <button id="next">Next study</button><output id="answer" aria-live="polite"></output></details></aside>
${content}
<script>
const teams=${JSON.stringify(teams.map(({code,name,shape,detail})=>({code,name,shape,detail})))},el=id=>document.getElementById(id)
function filter(){
 const f=el('team').value,r=el('role').value
 for(let a of document.querySelectorAll('article'))a.hidden=!!f&&f!==a.id
 for(let c of document.querySelectorAll('.card'))c.hidden=!!r&&r!==c.dataset.role
 document.body.className=el('view').value
}
for(let id of ['team','role','view'])el(id).onchange=filter
let bag=[],current
function next(){
 if(!bag.length)bag=teams.flatMap(f=>['civil','uniform','scout','heavy'].map(k=>({f,k})))
 current=bag.splice(Math.floor(Math.random()*bag.length),1)[0]
 el('test').src='kit-'+current.f.code+'-'+current.k+'.webp'
 el('answer').value=''
}
for(const btn of document.querySelectorAll('button[data-team]'))btn.onclick=()=>{
 let f=current.f;el('answer').value=(btn.dataset.team===f.code?'Correct. ':'Look again. ')+f.name+' · '+f.shape+' · '+f.detail
}
el('next').onclick=next;next()
</script></html>\n`)
