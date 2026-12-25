const fs=require('fs')
module.exports=function writePlanner(world,svg){
function planner(data){
const {nodes,edges}=data,$=id=>document.getElementById(id),byId=Object.fromEntries(nodes.map(n=>[n.id,n]))
const [start,end,closed]=['start','end','closed'].map($)
for(let n of nodes){
 for(let sel of [start,end,...(n.type==='front'?[closed]:[])])sel.add(new Option(n.id+'  ·  '+n.name, n.id))
 if(n.type!=='station')$(n.id).onclick=()=>{end.value=n.id;update()}
}
start.value='C0';end.value='L0'
const filter=$('filter')
filter.onchange=()=>{for(let dot of document.querySelectorAll('.local'))dot.style.display=filter.value==='all'||dot.classList.contains(filter.value)?'':'none'}
let paths=[...document.querySelectorAll('svg path[d^="M"][d*=" Q"]')].slice(-edges.filter(e=>e.type!=='shuttle').length*2)
function update(){
 let a=start.value,b=end.value,c=closed.value,d={[a]:0},prev={}
 for(let n of nodes)for(let e of edges){
 if(e.type==='trail'||c&&[e.a,e.b].includes(c))continue
 for(let [i,j] of [[e.a,e.b],[e.b,e.a]])if(d[i]+e.seconds<(d[j]??Infinity)){d[j]=d[i]+e.seconds;prev[j]=[i,e]}
 }
 let chain=[],stops=[b],cur=b
 while(prev[cur]){let [i,e]=prev[cur];chain.unshift(e);stops.unshift(i);cur=i}
 let index=0
 for(let e of edges)if(e.type!=='shuttle'){
 let outline=paths[index++],line=paths[index++],hit=chain.includes(e)
 outline.style.strokeWidth=hit?19:''
 line.style.strokeWidth=hit?11:''
 line.style.stroke=hit?'#00ffff':''
 line.style.opacity=c&&[e.a,e.b].includes(c)?.09:1
 }
 for(let n of nodes)if(n.type!=='station')$(n.id).style.opacity=n.id===c?.25:1
 let ok=d[b]!==undefined&&a!==c&&b!==c
 $('time').textContent=ok?Math.floor(d[b]/60)+'m '+String(d[b]%60).padStart(2,'0')+'s':'Site closed'
 $('steps').innerHTML=ok?stops.map((i,j)=>'<li>'+byId[i].name+(chain[j]?'<small>'+chain[j].type+' · '+chain[j].seconds+'s</small>':'')+'</li>').join(''):'Choose open endpoints.'
}
for(let el of [start,end,closed])el.onchange=update
update()
}
fs.writeFileSync('Explore.html',`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Contested Frontier • Route desk</title>
<style>body{margin:0;color:#f9f4e7;background:#091821;font:16px/1.45 system-ui}main{display:grid;grid-template-columns:minmax(0,1fr) 330px;max-width:1600px;margin:auto}svg{width:100%;max-height:100vh;position:sticky;top:0;overflow:hidden}g[id]{cursor:pointer}g[id]:hover text{fill:white}aside{padding:26px}h1{font-size:31px;line-height:1.1;margin:12px 0}b,label{color:#ffdb82;font-size:12px;letter-spacing:2px}select{display:block;width:100%;background:#193240;border:1px solid #355563;color:white;padding:10px;margin:5px 0 12px;border-radius:5px;font-size:16px}h2{color:cyan;margin:16px 0 0;font-size:32px}small{float:right;color:#aac5cc}p{color:#acbec4;font-size:14px}ol{padding-left:24px}li{padding:4px}a{color:#ffdb82}section{max-width:1200px;margin:50px auto;padding:0 5%}img{width:100%;display:block;margin-bottom:40px}@media(max-width:760px){main{display:block}svg{position:static}}</style>
<main>${svg}<aside><b>SUNWARD DIVIDE &nbsp; / &nbsp; 01</b><h1>Contested Frontier</h1><p>Choose a convoy origin and click a map site to set the destination. Close one front to test the detour. Hover over small dots for access routes. Southern list stays visible.</p>
<label>FIELD SITES<select id="filter"><option value="all">All local sites</option><option value="civil">Civilian · pale yellow</option><option value="industry">Industry and survey · cyan</option><option value="defence">Defence · coral</option><option value="wild">Wilderness · green</option><option value="none">Routes only</option></select></label><label>FROM<select id="start"></select></label><label>TO<select id="end"></select></label><label>CLOSED FRONT<select id="closed"><option value="">All crossings open</option></select></label>
<h2 id="time"></h2><ol id="steps"></ol><p>Fastest estimated convoy time. Includes shuttle flight. Excludes waiting. Excludes footpaths, combat, loading and ownership restrictions.</p><a href="Map.webp">Full map and key</a> · <a href="#art">Concept gallery</a></aside></main>
<section id="art"><b>VISUAL DEVELOPMENT &nbsp; / &nbsp; 02</b>
${['Haven Lock · Breakwater Compact','Red Trestle · Kiln League','Rainwell · Canopy Assembly','Breakwater Watch / Kiln Crossing / Canopy Vigil','Stillwater / Spindle / Reed Gate','Sailbank','Tongs','Fern Step','Buoy','Hearth and Spore','Between towns','Beyond the front'].map((v,i)=>'<h2>'+v+'</h2><img loading="lazy" alt="'+v+'" src="'+['Compact','League','Assembly','Orbit','Crossings','sailbank','tongs','fern','buoy','depot','road','polar'][i]+'.webp">').join('')}</section>
<script>(${planner})(${JSON.stringify(world)})</script></html>`)
}
