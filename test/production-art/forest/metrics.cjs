const fs=require('fs'),assert=require('node:assert/strict')
let stats=[],raw=['trees,height,run,frame,interval_ms,gpu_ms,draws,primitives,fading,triangles,l0,l1,l2']
for(let tag of ['250-2160','500-2160']){
 let [n,h]=tag.split('-').map(Number)
 let runs=[1,2,3].map(i=>require('./multi-'+tag+'-'+i+'.json'))
 let base=require('./multi-'+n+'-2160-1.json')
 runs.forEach((r,i)=>{
 assert.deepEqual(r.pixels,[h*16/9,h])
 assert.equal(r.positions.length,n)
 assert.deepEqual(r.positions.slice(0,250),require('./multi-250-2160-1.json').positions)
 assert.deepEqual(r.positions,base.positions)
 assert.deepEqual(r.changes,base.changes)
 assert.equal(r.samples.length,480)
 r.samples.forEach((s,j)=>{
 assert.equal(s[0],j)
 assert.equal(s[7].reduce((a,b)=>a+b),n)
 assert(s[2]>0)
 raw.push([n,h,i+1,...s].join(','))
 })
 })
 let a=runs.flatMap(r=>r.samples),mean=(k,x=a)=>+(x.reduce((p,q)=>p+q[k],0)/x.length).toFixed(3)
 let p95=k=>+a.map(s=>s[k]).sort((a,b)=>a-b)[Math.ceil(a.length*.95)-1].toFixed(3)
 stats.push({tag,draws:Math.round(mean(3)),gpu:mean(2),gpu95:p95(2),frame:mean(1),frame95:p95(1),max:Math.max(...a.map(s=>s[1])),over16:a.filter(s=>s[1]>16.67).length,prims:Math.round(mean(4)),changes:base.changes.length,runs:runs.map(r=>mean(2,r.samples))})
}
console.table(stats)
fs.writeFileSync('results.json',JSON.stringify(stats,null,2))
fs.writeFileSync('measurements.csv',raw.join('\n'))
