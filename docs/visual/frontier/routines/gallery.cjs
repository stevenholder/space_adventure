const fs=require('node:fs'),{factions,activity}=require('./routines.json')
const {nodes,edges}=require('../world.json'),layouts=require('../../../../server/data/frontier/layouts.json')
const {rows}=require('../routes/guide.json')
const name=id=>nodes.find(n=>n.id===id).name
const picture=(file,title)=>'<a href="'+file+'.webp"><img loading="lazy" alt="'+title+'" src="'+file+'.webp"></a>'
const route=(a,b)=>rows.find(r=>r.id===a+'-'+b||r.id===b+'-'+a)
const jobs=factions.map(f=>{
 const legs=path=>path.slice(1).map((b,i)=>{
 const a=path[i],r=route(a,b)
 return {from:name(a),to:name(b),seconds:Math.round(r.length/(r.kind==='road'?12:8)),id:r.id}
 })
 return {cargo:f.cargo,normal:legs(f.main.slice(1)),alternate:legs(f.alternate)}
})
const chapters=factions.map(f=>{
 const network=[f.main,f.alternate,f.secondary,f.local,f.foot]
 const links=network.map(path=>path.slice(1).map((b,i)=>{
 const a=path[i],r=route(a,b)
 return '<a href="../routes/sheets/'+r.id+'.webp">'+a+' → '+b+'</a>'
 }).join(' &nbsp; ')).join('<br>')
 const station={C:'Dock rescuers collect returned emergency kits. A clerk checks the sealed racks before boarding.',L:'Lift crews weigh the outgoing parts cages. The relief shift returns with empty frames.',A:'A quarantine clerk checks culture seals. Porters separate returning trays from fresh samples.'}[f.id]
 const pairs=[['market',name(f.id+'0')+' at shift change'],['crew',name(f.id+'2')+' work crew'],['patrol',name(f.id+'10')+' watch relief'],['convoy',f.cargo+' to '+name(f.main.at(-1))],['night','Recovery after dark']]
 return `<article id="${f.id}" style="--accent:${f.color}">
 <small>FIELD NOTES &nbsp; / &nbsp; ${f.id}</small><h2>${f.name}</h2>
 <p>${f.look}</p>
 ${picture('network-'+f.id,f.name+' service graph')}
 <section><div><b>${f.lead}</b><p>${f.task}</p><p>${f.shortage}</p></div><div><b>Open a road or trail survey</b><p>${links}</p></div></section>
 <section>${pairs.map(([k,t])=>'<div><h3>'+t+'</h3>'+picture('life-'+f.id+'-'+k,t)+'</div>').join('')}
 <div><h3>${name(f.station)} · orbital handoff</h3>${picture('../capitals/'+f.station+'-deck',name(f.station))}<p>${station}</p></div></section>
 </article>`
}).join('\n')
const cards=Object.entries(activity).map(([id,list])=>{
 const o=nodes.find(n=>n.id===id)
 return '<div class="site"><small>'+id+' · '+o.type+'</small><h3>'+o.name+'</h3>'+picture('maps/'+id,o.name+' activity plan')+list.map((r,i)=>'<p><b>'+(i+1)+' · '+layouts[id].pads[r.padIndex][0]+'</b> '+r.action+'.</p>').join('')+'</div>'
}).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Between shifts • Sunward Divide</title>
<style>
*{box-sizing:border-box}body{max-width:1400px;margin:auto;padding:3vw;background:#081a26;color:#fff3d9;font:18px/1.5 system-ui}
h1,h2,h3{line-height:1.08;letter-spacing:-.03em;margin:.3em 0 .5em}h1{font-size:clamp(45px,6vw,88px)}h2{font-size:42px}h3{font-size:25px}
a{color:#ffd17b}b,small{color:#95e5e3}article{border-top:5px solid var(--accent);padding:28px 0 50px}article,#sites,#demo{scroll-margin-top:82px}
section,.grid{display:grid;grid-template-columns:1fr 1fr;gap:25px;margin:18px 0}.grid{grid-template-columns:repeat(auto-fit,minmax(min(390px,100%),1fr))}
img{display:block;width:100%;height:auto}aside,.site{background:#113141;padding:20px;margin:10px 0 30px}.site{font-size:16px;margin:0}.site p{margin:.5em 0}
input,select{accent-color:#ffd17b;background:#163e50;color:inherit;padding:10px;font:inherit;max-width:100%;border:1px solid #477386}
input[type=range]{width:100%;padding:0}nav{display:flex;flex-wrap:wrap;gap:20px;position:sticky;top:0;background:#081a26;padding:13px 0}
output{display:block;color:#ffd17b;font-weight:650}label{display:block;margin-bottom:8px}
@media(max-width:750px){section{grid-template-columns:1fr}nav{position:static}}
</style><small>SUNWARD DIVIDE &nbsp; / &nbsp; OPERATIONS ATLAS</small><h1>Between shifts</h1>
<p>Three factions, 42 ground locations and three orbital handoffs. Open a map or painting at full size. All routines are proposals.</p>
<nav><a href="#demo">Empty region</a>${factions.map(f=>'<a href="#'+f.id+'">'+f.name+'</a>').join('')}<a href="#sites">Find a site</a></nav>
<aside id="demo"><small>TABLETOP TEST &nbsp; / &nbsp; ZERO PLAYERS</small><h2>Follow one shipment</h2>
<p>Start with three finished loads at the depot. Advance time to see where one load goes. Changing the scenario replays the same departure.</p>
<section><div><label for="fleet">Dispatch from</label><select id="fleet">${factions.map((f,i)=>'<option value="'+i+'">'+f.name+' · '+name(f.main[1])+'</option>').join('')}</select></div>
<div><label for="result">Scenario</label><select id="result"><option value="normal">Road open</option><option value="blocked">Outpost closed before dispatch</option><option value="lost">Cargo lost on final leg</option></select></div></section>
<label for="elapsed">Elapsed simulation time</label><input id="elapsed" type="range" min="0" max="1000" value="160">
<output id="progress"></output><p id="status"></p><output id="stock"></output>
<p>Illustrative timing from surveyed distances. Travel assumes 12 m/s on roads and 8 m/s on tracks. The ledger shows only this shipment.</p></aside>
${chapters}
<h2 id="sites">Local routines</h2>
<p>Search by ID, location, task or work area. Numbers identify proposed activity anchors on the current layout.</p>
<input id="search" type="search" placeholder="C10, repair, Seed…" aria-label="Search sites"><output id="count"></output>
<div class="grid">${cards}</div>
<script>
const jobs=${JSON.stringify(jobs)}
const el=id=>document.getElementById(id)
function replay(i,result,t){
 const job=jobs[i],divert=result==='blocked',legs=divert?job.alternate:job.normal
 const gate=30+legs[0].seconds,leave=gate+20,arrive=leave+legs[1].seconds
 const loss=leave+Math.floor(legs[1].seconds/2),end=arrive+30
 const state={depot:2,transit:1,delivered:0,staged:0,recovery:0}
 let msg=''
 const travel=(leg,start)=>leg.from+' → '+leg.to+' · '+Math.floor((t-start)/leg.seconds*100)+'% of leg'
 if(t===0){state.depot=3;state.transit=0;msg='Awaiting reservation at '+legs[0].from}
 else if(t<30)msg=divert?'Gate closed. Reserve a load for the alternate staging point.':'Loading a reserved case at '+legs[0].from
 else if(t<gate)msg=travel(legs[0],30)
 else if(t<leave)msg='Checking access at '+legs[0].to
 else if(result==='lost'&&t>=loss){state.transit=0;state.recovery=1;msg='Shipment lost. One recovery claim remains open. No delivery credit.'}
 else if(t<arrive)msg=travel(legs[1],leave)
 else if(t<end)msg='Unloading at '+legs[1].to+'. Awaiting receipt.'
 else{
 state.transit=0
 if(divert){state.staged=1;msg='Staged at '+legs[1].to+'. No credit at '+job.normal[1].to+'.'}
 else{state.delivered=1;msg='Receipt confirmed at '+legs[1].to+'. Empty carrier released.'}
 }
 return {state,msg,end,cargo:job.cargo}
}
function update(){
 const t=+el('elapsed').value,o=replay(+el('fleet').value,el('result').value,t)
 el('progress').value=o.cargo+' · '+Math.floor(t/60)+'m '+t%60+'s'
 el('status').textContent=o.msg
 el('stock').value=Object.entries(o.state).map(([k,v])=>(k==='transit'?'reserved or moving':k)+' '+v).join('   /   ')
}
for(const id of ['elapsed','fleet','result'])el(id).oninput=update
function filter(){
 let n=0
 for(const a of document.querySelectorAll('.site')){
 a.hidden=!a.textContent.toLowerCase().includes(el('search').value.toLowerCase().trim())
 if(!a.hidden)n++
 }
 el('count').value=n+' locations'
}
el('search').oninput=filter
update();filter()
</script></html>\n`)
