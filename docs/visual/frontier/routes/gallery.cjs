const fs=require('node:fs'),{rows,stories}=require('./guide.json')
const link=(id,label)=>'<a href="#'+id+'">'+label+'</a>'
let body=''
for(const r of rows){
 let dest='../minor/sheets/'+r.id+'.webp'
 if(r.via&&!fs.existsSync(dest))dest='../approaches/'+r.id+'-plan.webp'
 const next=r.via?(r.kind==='expedition'?'':link(r.via,'← '+r.via))+' <a href="'+dest+'">Destination plan ↗</a>':
 r.turns.map((q,i)=>link(q.id,(i+1)+' · '+q.id+' / '+q.m+' m')).join(' ')
 let title=r.from+' → '+r.to
 const desc=stories[r.scene][0]
 body+='<article id="'+r.id+'" data-kind="'+r.kind+'" data-span="'+r.spans.length+'" data-scene="'+r.scene+'">'+
 '<small>'+r.id+' &nbsp; / &nbsp; '+r.kind+' &nbsp; / &nbsp; '+r.length+' m'+(r.spans.length?' &nbsp; / &nbsp; bridge':'')+'</small><h2>'+title+'</h2>'+
 '<section>'+['sheets/'+r.id,'scene-'+r.scene].map((f,i)=>'<a href="'+f+'.webp"><img loading="lazy" width="1780" height="1130" src="'+f+'.webp" alt="'+(i?desc:title)+'"></a>').join('')+'</section>'+
 '<p>Shared study · '+desc+'</p><nav>'+next+'</nav><details><summary>Proposed activity along the route</summary>'+
 (r.cues.map(c=>c.m+' m · '+c.mode).join(' &nbsp; / &nbsp; ')||'Keep this stretch quiet.')+'</details></article>\n'
}
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Sunward Divide • Routes</title>
<style>
*{box-sizing:border-box}body{background:#081820;color:#fff5df;font:17px/1.5 system-ui;margin:0 auto;max-width:1550px;padding:2vw}
h1,h2{margin:.2em 0}small,summary{color:#8de4eb;letter-spacing:.075em;text-transform:uppercase;font-weight:600}
header{background:#081820;position:sticky;top:0;padding:12px 0;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
input,select,button,nav a{background:#173440;border:none;color:#fff5df;font:inherit;padding:8px;border-radius:4px;max-width:100%}
button,summary{cursor:pointer}a{color:#ffd377}nav{display:flex;flex-wrap:wrap;gap:8px}nav a{text-decoration:none;color:#ffd377}
article{border-top:1px solid #355662;padding:24px 0 44px;scroll-margin-top:90px}article:target{border-color:#ffd377}
section{display:grid;grid-template-columns:1fr 1fr;gap:10px}img{width:100%;height:auto;display:block}details{margin-top:20px}
@media(max-width:800px){section{grid-template-columns:1fr}header{position:static}}
</style><small>Sunward Divide &nbsp; / &nbsp; Field atlas</small><h1>Between the settlements</h1>
<p>Select a map for full size. Gold dots suggest activity. Each shared painting pairs an aerial study with a view on foot. Follow numbered junctions to see the approach and destination.</p>
<header><input type="search" aria-label="Search routes" placeholder="Stillwater, C10, farm…" id="query">
<select aria-label="Route type" id="kind"><option value="">All ways</option><option>bridge</option>${[...new Set(rows.map(r=>r.kind))].map(k=>'<option>'+k+'</option>').join('')}</select>
<select aria-label="Painting" id="scene"><option value="">All studies</option>${Object.entries(stories).map(([k,v])=>'<option value="'+k+'">'+v[0]+'</option>').join('')}</select>
<button id="reset">Clear</button><output></output></header>
${body}
<script>
const field=id=>document.getElementById(id),q=field('query'),k=field('kind'),s=field('scene')
function filter(){
 let count=0
 for(let a of document.querySelectorAll('article')){
 let d=a.dataset
 a.hidden=!(a.textContent.toLowerCase().includes(q.value.trim().toLowerCase())&&(!k.value||(k.value==='bridge'?+d.span:k.value===d.kind))&&(!s.value||s.value===d.scene))
 if(!a.hidden)count++
 }
 document.querySelector('output').value=count+' routes'
}
function reset(){q.value=k.value=s.value='';filter()}
for(let el of [q,k,s])el.oninput=filter
field('reset').onclick=reset
document.addEventListener('click',e=>{if(e.target.closest('a[href^="#"]'))reset()})
window.onhashchange=()=>{reset();field(location.hash.slice(1))?.scrollIntoView()}
filter()
</script></html>\n`)
