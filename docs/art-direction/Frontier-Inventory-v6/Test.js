try{
 const check=(test,why)=>{if(!test)throw Error(why)}
 const el=t=>$(`[data-id="${t.id}"]`)
 const at=(b,x,y)=>{
  const r=$(`[data-b="${b}"]`).getBoundingClientRect(),s=r.width/boxes[b][1]
  return {clientX:r.left+(x+.5)*s,clientY:r.top+(y+.5)*s}
 }
 const start=t=>{
  const r=el(t).getBoundingClientRect()
  return {clientX:r.x+8,clientY:r.y+8}
 }
 const fire=(type,loc,ctrlKey=false)=>document.elementFromPoint(loc.clientX,loc.clientY).dispatchEvent(new PointerEvent('pointer'+type,{bubbles:true,...loc,ctrlKey}))
 const drag=(t,to,ctrl=false,rotate=false)=>{
  fire('down',start(t),ctrl);fire('move',to,ctrl)
  if(rotate)window.dispatchEvent(new KeyboardEvent('keydown',{key:'r'}))
  fire('up',to,ctrl)
 }
 for(let d=0;d<3;d++)for(let c of [false,true]){
  preference(d,c)
  check(!!$('.avatar')!==c,'avatar')
  for(const p of document.querySelectorAll('section,header,footer')){
   check(p.scrollWidth<=p.clientWidth+1&&p.scrollHeight<=p.clientHeight+1,`${d} ${c} ${p.className}: ${p.scrollWidth-p.clientWidth}w ${p.scrollHeight-p.clientHeight}h`)
  }
 }
 preference(1,false)
 const box=items.find(t=>t.k==='Case')
 drag(box,at(1,5,3),false,true)
 check(find(box.id).w===1&&find(box.id).b===1&&weight()===27200,'rotation and drag')
 undo()
 drag(box,at(1,0,0))
 check(find(box.id).b===4,'blocked drop')
 const cu=items.find(t=>t.k==='Copper'&&t.b===4)
 drag(cu,at(1,6,4),true)
 check(dialog.open,'quantity dialog')
 range.value=5;$('#accept').click()
 check(find(cu.id).n===7&&find(selected).n===5,'split')
 const left=items.find(t=>t.k==='Copper'&&t.n===6)
 drag(find(selected),start(left))
 check(find(left.id).n===11,'merge')
 undo();undo()
 fire('down',start(cu))
 fire('up',start(cu))
 check(held?.id===cu.id,'click pick')
 fire('down',at(1,5,4));check(find(cu.id).b===1,'place')
 undo()
 commit(quick(cu));check(find(left.id).n===18,'quick')
 undo()
 check(weight()===26000,'restore')
 pickup(cu,3)
 $('[data-act="quick"]').click()
 check(find(cu.id).n===9&&find(left.id).n===9,'partial quick transfer')
 undo()
 commit(quick(cu))
 const heavy=items.find(t=>t.b===5&&t.k==='Multitool')
 check(quick(heavy).error==='Over 32 kg limit','weight')
 undo()
 selected=box.id
 status('All checks passed.')
 render()
}catch(e){document.body.innerHTML='<h1>'+e.message+'</h1><pre>'+e.stack+'</pre>'}
