const fs=require('fs'),data=require('./locations.json'),rules=require('../../../../server/data/war.json')
const limits={camp:rules.kinds.camp.holds_raw,town:rules.kinds.town.holds_raw,load:rules.truck.cases,wait:rules.truck.loading}
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Camp freight • Sunward Divide</title>
<style>body{max-width:1600px;margin:auto;background:#091a26;color:#faf2da;padding:3vw;font:18px/1.5 system-ui}h1{font-size:clamp(30px,4vw,62px);margin:0}small,output{color:#8de4d6}select,button{padding:10px 14px;border:1px solid #597283;background:#183247;color:inherit;border-radius:5px;font:inherit;cursor:pointer}button[aria-pressed=true]{background:#ffd17f;color:#091a26}nav,aside{display:flex;gap:12px;flex-wrap:wrap;align-items:center}aside{background:#112b38;padding:18px}input{accent-color:#85e6da}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}img{width:100%}#rack{display:grid;grid-template-columns:repeat(9,1fr);gap:5px;margin-top:16px}i{background:#233e50;height:16px}b{display:block;background:#85e6da;height:100%}@media(max-width:850px){section{grid-template-columns:1fr}}</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; FIELD LOGISTICS</small><h1 id="title"></h1>
<nav><select id="site" aria-label="Camp">${data.map(t=>'<option>'+t.id+' · '+t.name+'</option>').join('')}</select>
<button id="b0">Gather</button><button id="b1">Store</button><button id="b2">Load</button><button id="b3">Town arrival</button>
<select id="town" aria-label="Destination"><option>West track</option><option>East track</option></select></nav>
<p id="action"></p><section id="views"></section>
<h2>Can a faction truck leave?</h2>
<aside><label>Camp cases <input type="range" id="stock" min="0" max="${limits.camp}" value="30"> <output id="count"></output></label>
<label>Town space left <input type="range" id="room" min="0" max="${limits.town}" value="40"> <output id="space"></output></label>
<label><input type="checkbox" id="cut"> No connected route</label></aside>
<div id="rack"></div><p id="note" aria-live="polite"></p>
<small>Offline example · each bar represents ten raw cases. Town space accounts for inbound shipments. Selection depends on other jobs and ownership. Click a sheet for full size.</small>
<script>
const data=${JSON.stringify(data)},limits=${JSON.stringify(limits)},el=id=>document.getElementById(id)
let stage=0
function update(){
 const a=+el('stock').value,b=+el('room').value,l=limits
 el('count').textContent=a+' / '+l.camp
 el('space').textContent=b+' / '+l.town
 el('note').textContent=el('cut').checked?'Hold · route unavailable':a<l.load?'Hold · gather '+(l.load-a)+' more cases':b<l.load?'Hold · insufficient town space for a full load':'Eligible · '+l.load+' cases · '+l.wait+' s loading · '+(a-l.load)+' cases left at camp if selected'
 el('rack').innerHTML=Array.from({length:9},(_,i)=>'<i><b style="width:'+Math.min(100,Math.max(0,(a-10*i)*10))+'%"></b></i>').join('')
}
function render(){
 const t=data[el('site').selectedIndex],town=t.towns[el('town').selectedIndex]
 el('title').textContent=t.name+' → '+town.name
 el('action').textContent=stage===3?'Check space before unloading at '+town.name+'. Count the server receipt once.':t.points[stage][0]+' · '+t.actions[stage]
 for(let i=0;i<4;i++){el('b'+i).setAttribute('aria-pressed',stage===i);el('b'+i).onclick=()=>{stage=i;render()}}
 const dest='../'+(['C2','L1'].includes(town.id)?'approaches':'towns')+'/'+town.id+'-plan.webp'
 const pair=[['yard','shift'],['shift','load'],['load','shift'],['yard',dest]][stage]
 el('views').innerHTML=pair.map(k=>{const f=k===dest?k:t.id+'-'+k+'.webp';return '<a href="'+f+'"><img src="'+f+'" alt="'+(k===dest?town.name+' plan':t.name+' '+k)+'"></a>'}).join('')
 update()
}
el('site').onchange=el('town').onchange=render
for(let k of ['stock','room','cut'])el(k).oninput=update
render()
</script></html>\n`)
