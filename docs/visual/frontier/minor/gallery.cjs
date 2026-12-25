const fs=require('node:fs')
const w=require('../world.json'), plans=require('./layouts.json')
const old=require('../approaches/layouts.json')
const html=fs.readFileSync('viewer.html.in','utf8')
const list=w.sites.map(s=>{
 const p=plans.find(r=>r.id===s.id)
 const src=p?'sheets/'+s.id:'../approaches/'+s.id+'-plan'
 const art=p?'study-'+p.study:'../approaches/'+s.id+'-views'
 const name=s.label||old[s.id]?.name||s.id
 const via=s.via.split('-').map(id=>w.nodes.find(n=>n.id===id).name).join(' / ')
 return {...s,name,src,art,viaName:via,style:p?.environment||'Stillwater',legacy:!p}
})
fs.writeFileSync('index.html',html.replace('/*DATA*/',JSON.stringify(list)))
