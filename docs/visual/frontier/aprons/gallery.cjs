const fs=require('fs'),fleet=require('../fleet/fleet.json'),yards=require('./yards.json')
const world=require('../../../../server/data/frontier/world.json')
const stages=['Approach','Unload','Store','Load convoy','Dispatch']
const entries=yards.map(t=>{
 const f=fleet.find(a=>a.id===t.id),n=x=>world.nodes.find(v=>v.id===t.id+x).name
 return {...t,...f,routes:[n(5)+' → '+n(9),n(6)+' → '+n(10)],steps:[
 ['yard','district',f.ferry+' arrives on the outer side of the city. Hold truck traffic until the marshal releases the stand.'],
 ['work','plan','Keep the stern aligned with the lift. Move the '+f.cargo.toLowerCase()+' off the platform before calling another load.'],
 ['store','work',t.cue+' Route vehicles to inspection and scan sealed cases into controlled storage.'],
 ['plan','work','Bring empty trucks in at left. Hold at the canopy for a receipt scan. Queue loaded trucks at right.'],
 ['district','yard','Release the convoy only after the route and destination have capacity.']
 ]}
})
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Capital freight yards</title>
<style>body{background:#091923;color:#f6f0e4;max-width:1600px;margin:auto;padding:3vw;font:18px/1.55 system-ui}h1{font-size:clamp(28px,4vw,64px);margin:0}small,a,output{color:var(--tone)}select,button{font:inherit;background:#1c3443;color:inherit;padding:9px 14px;border:1px solid #66828e;border-radius:5px;margin:4px;cursor:pointer}button[aria-pressed=true]{color:#091923;background:var(--tone)}section{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:18px 0}img{width:100%}p{max-width:90ch}@media(max-width:850px){section{grid-template-columns:1fr}}</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; SURFACE FREIGHT</small><h1 id="name"></h1>
<select id="city" aria-label="Capital">${entries.map(t=>'<option>'+t.capital+'</option>').join('')}</select>
<select id="road" aria-label="Road"><option>West road</option><option>East road</option></select> <output id="route"></output>
<nav>${stages.map((v,i)=>'<button id="b'+i+'">'+(i+1)+' '+v+'</button>').join('')}</nav>
<p id="note"></p><section id="art"></section>
<small>Proposed layout · select a sheet to view at full size · road availability is illustrative</small>
<script>
const data=${JSON.stringify(entries)},el=id=>document.getElementById(id)
let step=0
function render(){
 const t=data[el('city').selectedIndex], [a,b,note]=t.steps[step]
 document.body.style.setProperty('--tone',t.color)
 el('name').textContent=t.name
 el('route').textContent=t.capital+' → '+t.routes[el('road').selectedIndex]
 el('note').textContent=note
 el('art').innerHTML=[a,b].map(k=>{const file=t.id+'-'+k+'.webp';return '<a href="'+file+'"><img src="'+file+'" alt="'+t.capital+' '+k+'"></a>'}).join('')
 for(let i=0;i<5;i++){let btn=el('b'+i);btn.setAttribute('aria-pressed',i===step);btn.onclick=()=>{step=i;render()}}
}
el('city').onchange=el('road').onchange=render
render()
</script></html>\n`)
