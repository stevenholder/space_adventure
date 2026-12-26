const fs=require('fs'),fleet=require('./fleet.json')
const phases=[
 ['Home loading','Fill the outer bays first. Secure each load before indexing the next.',-64,-126],
 ['Docked','The carrier has matched the broadside collar. Verify both seals before opening.',-16,-126],
 ['Index','Slide the inner cradle along the keel to the hatch. Keep its long axis aligned with the pier.',0,-126],
 ['Receive','The cradle clears the bridge completely before the hatch shuts.',0,-90],
 ['Stage','Inspect the seal here. Crates may move to secure side stores.',0,-61],
 ['Load','The ferry is latched and the straight path is reserved. Move toward its nose.',0,-32],
 ['Secure','Check restraints, retract the transfer plate and close the stern before launch.',0,-1],
 ['Deliver','At the capital, unload toward the stern. Confirm ground receipt once.',0,-52]
]
const html=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Home fleet • Sunward Divide</title>
<style>
body{margin:auto;background:#091722;color:#f3f1e9;font:18px/1.48 system-ui;max-width:1480px;padding:3vw}h1{font-size:clamp(36px,5vw,76px);margin:0}small,h2,a{color:var(--c)}button,select{color:inherit;background:#214254;padding:12px;border:1px solid #628093;border-radius:6px;font:inherit}input{width:95%;accent-color:#ffcf72}img{width:100%}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}article{padding:20px;background:#112d3c;margin:24px 0}canvas{width:100%}button{cursor:pointer}button:disabled{opacity:.4}@media(max-width:800px){.pair{grid-template-columns:1fr}}
</style>
<small>SUNWARD DIVIDE &nbsp; / &nbsp; FRONTIER LOGISTICS</small><h1>From home to the front</h1>
<select id="team" aria-label="Faction">${fleet.map(t=>'<option>'+t.faction+'</option>').join('')}</select> &nbsp; <a id="pier">Station freight plan</a>
<article class="pair"><canvas width="880" height="800" id="map" aria-label="Shipment position in plan view"></canvas><div>
<small id="route"></small><h2 id="phase"></h2><p id="detail"></p>
<input id="step" aria-label="Transfer stage" type="range" min="0" max="7" value="2"><p><button id="prev">Previous</button> <button id="next">Next</button></p>
<p>Gold marks the load. The first and last steps show separate locations. Intermediate steps share the station frame.</p><p id="cue"></p></div></article>
<div id="plates"></div>
<script>
const teams=${JSON.stringify(fleet)},phases=${JSON.stringify(phases)},el=id=>document.getElementById(id)
function show(){
 const t=teams[el('team').selectedIndex],i=+el('step').value,[title,desc,x,z]=phases[i]
 document.body.style.setProperty('--c',t.color)
 el('pier').href='../interiors/'+t.id+'S-freight.webp'
 el('route').textContent=t.carrier+' → '+t.id+'S → '+t.ferry+' → '+t.capital
 el('phase').textContent=(i+1)+' / 8   '+title
 el('detail').textContent=desc
 el('cue').textContent=t.cargo+' · '+t.cue
 el('prev').disabled=i===0
 el('next').disabled=i===7
 const ctx=el('map').getContext('2d')
 ctx.fillStyle='#091722';ctx.fillRect(0,0,880,800)
 function rect(u,v,w,d,c){ctx.fillStyle=c;ctx.fillRect(440+(u-w/2)*4.5,150-(v+d/2)*4.5,w*4.5,d*4.5)}
 function label(str,a,b){ctx.font='23px system-ui';ctx.fillStyle='#fff';ctx.fillText(str,a,b)}
 if(i<7){
 rect(0,-126,176,28,t.color)
 for(let j=-4;j<=4;j++)rect(j*16,-126,12,24,'#28475a')
 if(i){rect(0,-108,16,8,'#86a3aa');rect(0,-64,60,80,'#28516a');rect(0,-61,16,86,'#153040');label('Freight pier',602,445)}
 label(t.carrier,45,640)
 }else{
 rect(0,-62,92,88,'#214254');rect(0,-48,16,60,'#385766');label(t.capital,135,411)
 }
 if(i){rect(0,4,36,44,t.color);rect(0,-1,16,34,'#193342');label(t.ferry,552,130)}
 rect(x,z,12,24,'#ffcf72')
}
function select(){
 const t=teams[el('team').selectedIndex]
 el('plates').innerHTML=['carrier','ferry'].map(k=>'<h2>'+t[k]+' · '+(k==='carrier'?'Interplanetary freighter':'Heavy shuttle')+'</h2><div class="pair">'+['','-plan'].map(s=>{const f=t.id+'-'+k+s+'.webp';return '<a href="'+f+'"><img alt="'+t[k]+(s?' layout':' concept views')+'" src="'+f+'"></a>'}).join('')+'</div>').join('')
 show()
}
el('team').onchange=select
el('step').oninput=show
el('prev').onclick=()=>{el('step').stepDown();show()}
el('next').onclick=()=>{el('step').stepUp();show()}
select()
</script></html>`
fs.writeFileSync('index.html',html+'\n')
