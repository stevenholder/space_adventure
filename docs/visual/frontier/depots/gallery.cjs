const fs=require('fs'),depots=require('./depots.json'),rules=require('../../../../server/data/war.json'),fleet=require('../fleet/fleet.json')
const data=depots.map(t=>({...t,...fleet.find(f=>f.id===t.id[0]),id:t.id}))
const limits={cap:rules.kinds.depot.holds_supply,dest:rules.kinds.outpost.holds_supply,ratio:rules.supplied,load:rules.truck.cases,wait:rules.truck.loading}
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Depot shifts • Sunward Divide</title>
<style>body{max-width:1650px;margin:auto;background:#091a26;color:#faf2da;padding:3vw;font:18px/1.5 system-ui}h1{font-size:clamp(32px,4vw,64px);margin:0}small,a,output{color:var(--c)}select,button{padding:10px 14px;border:1px solid #597283;background:#183247;color:inherit;border-radius:5px;font:inherit;cursor:pointer}button[aria-pressed=true]{background:var(--c);color:#091a26}nav,aside{display:flex;gap:12px;flex-wrap:wrap;align-items:center}aside{background:#112b38;padding:18px}input{accent-color:var(--c)}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}img{width:100%}#rack{display:grid;grid-template-columns:repeat(20,1fr);gap:5px;margin-top:16px}i{background:#233e50;height:16px}b{display:block;background:var(--c);height:100%}#note{min-height:3em}@media(max-width:850px){section{grid-template-columns:1fr}}</style>
<small>SUNWARD DIVIDE    /    SUPPLY DEPOTS</small><h1 id="route"></h1>
<nav><select id="site" aria-label="Depot">${data.map(t=>'<option>'+t.id+' · '+t.name+'</option>').join('')}</select>
<button id="b0">1 · Receive</button><button id="b1">2 · Store</button><button id="b2">3 · Dispatch</button></nav>
<p id="action"></p><section id="views"></section>
<h2>Can this depot send a truck?</h2>
<aside><label>Depot <input type="range" id="stock" min="0" max="${limits.cap}" value="240"> <output id="count"></output></label>
<label>Outpost <input type="range" id="dest" min="0" max="${limits.dest}" value="12"> <output id="target"></output></label>
<label><input type="checkbox" id="cut"> Route cut</label></aside>
<div id="rack"></div><p id="note" aria-live="polite"></p>
<small>Illustration only · each bar represents 20 cases · assumes own sites and no shipments en route. The server chooses among all routes. Select any image for full size.</small>
<script>
const data=${JSON.stringify(data)},limits=${JSON.stringify(limits)},el=id=>document.getElementById(id)
let stage=0
function update(){
 const t=data[el('site').selectedIndex],a=+el('stock').value,b=+el('dest').value,l=limits
 el('count').textContent=a+' / '+l.cap
 el('target').textContent=b+' / '+l.dest
 const state=a===0?'Out':a<l.ratio*l.cap?'Short':'Supplied'
 let reason=el('cut').checked?'Route cut. Hold dispatch.':a<=l.cap/2||a<l.load+l.cap*l.ratio?'Hold. Depot needs more than half stock and a protected reserve.':b>=l.dest/2?'Hold. Outpost is at least half full.':'Eligible for up to '+Math.min(l.load,l.dest-b)+' cases to '+t.outpost+'. If selected, allow '+l.wait+' seconds for loading.'
 el('note').textContent=state+' · '+reason
 el('rack').innerHTML=Array.from({length:20},(_,i)=>'<i><b style="width:'+Math.min(100,Math.max(0,(a*20/l.cap-i)*100))+'%"></b></i>').join('')
}
function render(){
 const t=data[el('site').selectedIndex]
 document.body.style.setProperty('--c',t.color)
 el('route').textContent=t.capital+' → '+t.name+' → '+t.outpost
 el('action').textContent=t.stops[stage][1]+' · '+t.actions[stage]
 for(let i=0;i<3;i++){el('b'+i).setAttribute('aria-pressed',stage===i);el('b'+i).onclick=()=>{stage=i;render()}}
 const src=t.id==='C6'||t.id==='L5'?'approaches':'posts'
 const pair=[['shift','yard'],['store','shift'],['yard','../'+src+'/'+t.id[0]+(+t.id[1]+4)+'-plan.webp']][stage]
 el('views').innerHTML=pair.map(k=>{let f=k.startsWith('.')?k:t.id+'-'+k+'.webp';return '<a href="'+f+'"><img src="'+f+'" alt="'+(k.startsWith('.')?t.outpost+' destination plan':t.name+' '+k)+'"></a>'}).join('')
 update()
}
el('site').onchange=render
for(let k of ['stock','dest','cut'])el(k).oninput=update
render()
</script></html>\n`)
