const fs=require('fs'),rules=require('../../../../server/data/war.json')
const data=require('./locations.json').map(({id,name,camp,depot,campId,depotId,points,notes,product})=>({id,name,camp,depot,campId,depotId,points,notes,product}))
const limits={town:rules.kinds.town,depot:rules.kinds.depot.holds_supply,reserve:rules.supplied,load:rules.truck.cases,wait:rules.truck.loading}
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Town works • Sunward Divide</title>
<style>
body{max-width:1620px;margin:auto;background:#091a26;color:#faf2da;padding:3vw;font:18px/1.5 system-ui}h1{font-size:clamp(28px,4vw,62px);margin:.15em 0}small,output{color:#8de4d6}select,button{padding:10px 14px;border:1px solid #597283;background:#183247;color:inherit;border-radius:5px;font:inherit;cursor:pointer}button[aria-pressed=true]{background:#ffd17f;color:#091a26}nav,aside{display:flex;gap:12px;flex-wrap:wrap;align-items:center}aside{background:#112b38;padding:18px}input{accent-color:#85e6da}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}img{width:100%;height:100%;max-height:76vh;object-fit:contain;background:#102430}article{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}article div{background:#173143;padding:14px}strong{color:#ffd17f}label{display:flex;align-items:center;gap:8px;flex-wrap:wrap}@media(max-width:850px){section,article{grid-template-columns:1fr}select,button{font-size:16px}}
</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; TOWN WORKS</small><h1 id="title"></h1>
<nav><select id="site" aria-label="Facility">${data.map(t=>'<option>'+t.id+' · '+t.name+'</option>').join('')}</select>
${['Camp track','Receipt','Production','Building survey','Loading','Depot arrival'].map((s,i)=>'<button id="b'+i+'">'+s+'</button>').join('')}</nav>
<p id="action"></p><section id="views"></section>
<small>Select either image for full size. The production diagram proposes a workflow. The survey uses existing building geometry.</small>
<h2>One shift at the works</h2>
<p>Adjust starting inventories. This local example models an owned town in isolation, then checks one possible truck to the depot. The server chooses actual routes and jobs.</p>
<aside>
<label>Town raw <input type="range" min="0" max="${limits.town.holds_raw}" id="raw" value="40"><output id="r"></output></label>
<label>Town supplies <input type="range" min="0" max="${limits.town.holds_supply}" id="supply" value="90"><output id="s"></output></label>
<label>Depot incl. incoming <input type="range" min="0" max="${limits.depot}" id="dest" value="120"><output id="d"></output></label>
<label>Minutes <input type="range" min="0" max="60" id="time" value="30"><output id="m"></output></label>
<label><input id="cut" type="checkbox">No connected route</label>
</aside>
<article aria-live="polite"><div><strong>01 · Conversion</strong><p id="make"></p></div><div><strong>02 · Town stock</strong><p id="left"></p></div><div><strong>03 · Departure</strong><p id="job"></p></div></article>
<small>Assumes no other transfers or losses during the interval. The example includes local production and use. Figures display to two decimals.</small>
<script>
const data=${JSON.stringify(data)},limits=${JSON.stringify(limits)},el=id=>document.getElementById(id)
let stage=1
function shift(raw,supply,dest,minutes,cut){
 const l=limits,t=l.town
 let made=0,dug=0,used=0
 for(let i=0;i<minutes*2;i++){
 const turns=Math.min(t.turns/120,raw,t.holds_supply-supply)
 raw-=turns;supply+=turns;made+=turns
 const added=Math.min(t.raw/120,t.holds_raw-raw),spent=Math.min(t.uses/120,supply)
 raw+=added;supply-=spent;dug+=added;used+=spent
 }
 const reason=cut?'No connected route':supply<=t.holds_supply/2+1e-8?'Town stock must exceed half capacity':supply<l.load+t.holds_supply*l.reserve?'Reserve protected':dest>=l.depot/2?'Depot already at least half full':''
 return {raw,supply,dug,used,made,reason}
}
function update(){
 const a=+el('raw').value,b=+el('supply').value,c=+el('dest').value,m=+el('time').value
 el('r').textContent=a;el('s').textContent=b;el('d').textContent=c;el('m').textContent=m
 const {raw,supply,dug,used,made,reason}=shift(a,b,c,m,el('cut').checked),f=x=>x.toFixed(2)
 el('make').textContent=f(made)+' raw converted to supply. '+f(dug)+' raw produced locally.'
 el('left').textContent=f(raw)+' raw and '+f(supply)+' supplies after '+f(used)+' local use.'
 el('job').textContent=reason?'Hold · '+reason:'Eligible for '+limits.load+' cases to '+data[el('site').selectedIndex].depot+' · '+limits.wait+' seconds loading · '+f(supply-limits.load)+' supplies left if selected.'
}
function render(){
 const t=data[el('site').selectedIndex]
 el('title').textContent=t.camp+' → '+t.name+' → '+t.depot
 el('action').textContent=[t.camp+' track · bring raw cases to '+t.points[0][0],t.notes[0],t.notes[1]+' Finished load · '+t.product,t.points[1][0]+' · keep doors and vehicle bays clear.',t.notes[2],t.depot+' · confirm accepted cases once at receiving.'][stage]
 for(let i=0;i<6;i++){el('b'+i).setAttribute('aria-pressed',stage===i);el('b'+i).onclick=()=>{stage=i;render()}}
 const pair=[['../camps/'+t.campId+'-yard','yard'],['yard','line'],['line','floor'],['hall','floor'],['line','yard'],['yard','../depots/'+t.depotId+'-yard']][stage]
 el('views').innerHTML=pair.map(k=>{const file=(k.startsWith('.')?k:t.id+'-'+k)+'.webp',label=k.startsWith('../camps')?t.camp+' gathering plan':k.startsWith('../depots')?t.depot+' yard':t.name+' '+({line:'three process views',yard:'freight routes',hall:'building survey',floor:'workflow'})[k];return '<a href="'+file+'"><img src="'+file+'" alt="'+label+'"></a>'}).join('')
 update()
}
el('site').onchange=render
for(let k of ['raw','supply','dest','time','cut'])el(k).oninput=update
render()
</script></html>\n`)
