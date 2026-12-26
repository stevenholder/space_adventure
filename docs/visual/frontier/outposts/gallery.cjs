const fs=require('fs'),rules=require('../../../../server/data/war.json'),locations=require('./locations.json')
const data=require('./outposts.json').map((t,i)=>({...t,...locations[i]}))
const limits={cap:rules.kinds.outpost.holds_supply,ratio:rules.supplied,load:rules.truck.cases}
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Frontline stores • Sunward Divide</title>
<style>body{max-width:1620px;margin:auto;background:#091a26;color:#faf2da;padding:3vw;font:18px/1.5 system-ui}h1{font-size:clamp(30px,4vw,64px);margin:0}small,output{color:#8de4d6}select,button{padding:10px 14px;border:1px solid #597283;background:#183247;color:inherit;border-radius:5px;font:inherit;cursor:pointer}button[aria-pressed=true]{background:#ffd17f;color:#091a26}nav,aside{display:flex;gap:12px;flex-wrap:wrap;align-items:center}aside{background:#112b38;padding:18px}input{accent-color:#85e6da}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}img{width:100%}#rack{display:grid;grid-template-columns:repeat(20,1fr);gap:5px;margin-top:16px}i{background:#233e50;height:16px}b{display:block;background:#85e6da;height:100%}@media(max-width:850px){section{grid-template-columns:1fr}}</style>
<small>SUNWARD DIVIDE    /    FRONTLINE STORES</small><h1 id="route"></h1>
<nav><select id="site" aria-label="Outpost">${data.map(t=>'<option>'+t.id+' · '+t.name+'</option>').join('')}</select>
<button id="b0">Arrival</button><button id="b1">Troop issue</button><button id="b2">Vehicle service</button></nav>
<p id="action"></p><section id="views"></section>
<h2>Supply preview</h2>
<aside><label>Cases <input type="range" id="stock" min="0" max="${limits.cap}" value="20"> <output id="count"></output></label>
<label><input type="checkbox" id="cut"> Road network cut</label>
<label><input type="checkbox" id="busy"> First bay occupied</label>
<button id="add">Receive up to ${limits.load}</button></aside>
<div id="rack"></div><p id="note" aria-live="polite"></p>
<small>Offline preview · each bar represents four cases. Respawn and vehicle loan are independent alternatives. Assumes an eligible member and clear remaining bays. Click a sheet for full size.</small>
<script>
const data=${JSON.stringify(data)},limits=${JSON.stringify(limits)},el=id=>document.getElementById(id)
let stage=0
function update(){
 const t=data[el('site').selectedIndex],a=+el('stock').value,l=limits,cut=el('cut').checked
 el('count').textContent=a+' / '+l.cap
 const supplied=a>=l.cap*l.ratio,state=a===0?'Out':supplied?'Supplied':'Short'
 const bay=el('busy').checked?1:0
 const loan=!supplied?'insufficient stock':bay>=t.bays.length?'no free bay':'V'+(bay+1)+' · '+(a-10)+' cases left'
 el('note').textContent=state+' | Respawn: '+(cut?'cut off':a===0?'no stock':(a-1)+' cases left')+' | Vehicle loan: '+loan
 el('add').disabled=cut||a>=l.cap
 el('rack').innerHTML=Array.from({length:20},(_,i)=>'<i><b style="width:'+Math.min(100,Math.max(0,(a*20/l.cap-i)*100))+'%"></b></i>').join('')
}
function render(){
 const t=data[el('site').selectedIndex]
 el('route').textContent=t.depot+' → '+t.name+' · '+t.crossing+' road'
 el('action').textContent=t.points[stage][0]+' · '+t.actions[stage]
 for(let i=0;i<3;i++){el('b'+i).setAttribute('aria-pressed',stage===i);el('b'+i).onclick=()=>{stage=i;render()}}
 const pair=[['yard','issue'],['issue','bays'],['bays','yard']][stage]
 el('views').innerHTML=pair.map(k=>{let f=t.id+'-'+k+'.webp';return '<a href="'+f+'"><img src="'+f+'" alt="'+t.name+' '+k+'"></a>'}).join('')
 update()
}
el('site').onchange=render
for(let k of ['stock','busy','cut'])el(k).oninput=update
el('add').onclick=()=>{if(!el('add').disabled)el('stock').value=Math.min(limits.cap,+el('stock').value+limits.load);update()}
render()
</script></html>\n`)
