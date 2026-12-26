const fs=require('node:fs'),data=require('./communities.json'),rows=require('./survey.json')
const world=require('../world.json')
const options=data.map(d=>'<option value="'+d.id+'">'+d.title+'</option>').join('')
const picture=(file,alt)=>'<a href="'+file+'.webp"><img loading="lazy" alt="'+alt+'" src="'+file+'.webp"></a>'
const articles=data.map((d,i)=>`<article id="${d.id}" style="--accent:${d.color}">
<small>COMMUNITY &nbsp; / &nbsp; ${String(i+1).padStart(2,'0')}</small>
<h2>${d.title}</h2>
<section>${picture('life-'+d.id,d.animal+' and '+d.plant)}${picture('maps/'+d.id,d.title+' survey')}</section>
<section><div><h3>${d.animal}</h3><small>${d.scale}</small><p>${d.cycle}</p><b>Field signs</b><p>${d.sign}.</p></div>
<div><h3>${d.plant}</h3><small>${d.growth}</small><p>${d.pattern}</p><b>After disturbance</b><p>${d.response}</p></div></section>
</article>`).join('\n')
const sites=rows.filter(r=>r.via).map(r=>{
 const s=world.sites.find(s=>s.id===r.id)
 const name=s.label||s.id
 const theme=data.find(d=>d.id===r.study)
 const plan=fs.existsSync('../minor/sheets/'+r.id+'.webp')?'../minor/sheets/'+r.id+'.webp':'../approaches/'+r.id+'-plan.webp'
 const areas=r.split.map(p=>data.find(d=>d.id===p.id))
 return `<div class="site" data-list="${areas.map(t=>t.id).join(' ')}">
 <a href="maps/${r.id}.webp"><img loading="lazy" width="1780" height="1290" src="maps/${r.id}.webp" alt="${name}"></a>
 <h3>${name} · ${r.via}</h3><p>${theme.animal} / ${theme.plant}</p>
 <p>${areas.map((t,i)=>'<a href="#'+t.id+'">'+t.title+'</a> '+r.split[i].percent+'%').join(' · ')}</p>
 <a href="${plan}">Local plan</a> &nbsp; <a href="../routes/sheets/${r.id}.webp">Access map</a></div>`
}).join('\n')
fs.writeFileSync('index.html',`<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Living Frontier • Field guide</title>
<style>
*{box-sizing:border-box}body{background:#081820;color:#fff3d9;font:18px/1.55 system-ui;margin:0 auto;max-width:1500px;padding:3vw}
h1,h2,h3,p{margin:0 0 .6em}h1,h2{line-height:1.1;letter-spacing:-.03em}h1{font-size:clamp(40px,6vw,88px);margin:.2em 0}h2{font-size:42px}h3{font-size:24px;margin:12px 0 0}
b,small{color:#8de2dd}a{color:#ffda8f}img{width:100%;display:block;height:auto}article{border-top:5px solid var(--accent);padding:26px 0 40px}
section,.grid{display:grid;grid-template-columns:1fr 1fr;gap:24px}.grid{grid-template-columns:repeat(auto-fit,minmax(min(370px,100%),1fr))}
header{position:sticky;top:0;background:#081820;padding:12px 0;display:flex;gap:15px;align-items:center;flex-wrap:wrap}
select,input,button{font:inherit;background:#163543;color:#fff3d9;border:1px solid #49786f;padding:7px;max-width:100%}button{cursor:pointer}
.site{padding:14px;background:#102833;font-size:16px}article,#sites{scroll-margin-top:105px}section img{height:100%;object-fit:contain}
@media(max-width:780px){section{grid-template-columns:1fr}header{position:static}}
</style><small>SUNWARD DIVIDE &nbsp; / &nbsp; NATURAL HISTORY</small><h1>Living Frontier</h1>
<p>12 habitat studies · 60 wildlife clearings · 6 southern landings</p>
<p>Open any image at full size. Each painting imagines a community. Maps show the ground survey with proposed habitat colours. Field pairs refer to the centre, even where another habitat covers more ground.</p>
<header><select id="family" aria-label="Habitat"><option value="">All communities</option>${options}</select><a href="#sites">Browse sites</a><a href="#top">Planet</a><button id="clear">Reset</button></header>
${picture('planet','Habitat families on the contested world')}${articles}
<h2 id="sites">Site surveys</h2><p>Filter by any habitat present in the frame. Select its name to read the field notes.</p>
<p><input id="search" type="search" placeholder="habitat-12, C10, copperhart…" aria-label="Search sites"> <output></output></p>
<div class="grid">${sites}</div>
<script>
const el=id=>document.getElementById(id),pick=el('family'),q=el('search')
function show(){
 let n=0
 for(let a of document.querySelectorAll('article'))a.hidden=!!pick.value&&a.id!==pick.value
 for(let a of document.querySelectorAll('.site')){
 a.hidden=(!!pick.value&&!a.dataset.list.split(' ').includes(pick.value))||!a.textContent.toLowerCase().includes(q.value.toLowerCase().trim())
 if(!a.hidden)n++
 }
 document.querySelector('output').value=n+' sites'
}
pick.onchange=()=>{show();if(pick.value)el(pick.value).scrollIntoView()}
q.oninput=show
el('clear').onclick=()=>{pick.value=q.value='';show()}
document.addEventListener('click',e=>{if(e.target.closest('.site a[href^="#"]')){pick.value='';show()}})
window.onhashchange=()=>{let a=el(location.hash.slice(1));if(a?.tagName==='ARTICLE'){pick.value='';show();a.scrollIntoView()}}
show()
</script></html>\n`)
