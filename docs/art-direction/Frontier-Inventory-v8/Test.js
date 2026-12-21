outfitReady.then(()=>{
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
 const pocketState=b=>JSON.stringify(items.filter(t=>t.b===b))
 const orig=pocketState(1),spare=pocketState(7)
 const bag=owner(7)
 const mount=b=>$('[data-mount="'+b+'"]')
 const onMount=b=>{const r=mount(b).getBoundingClientRect();return {clientX:r.x+r.width/2,clientY:r.y+r.height/2}}
 drag(bag,onMount(20))
 check(worn(20).pocket===7&&owner(1).b===6,'drag swap')
 check(pocketState(1)===orig&&pocketState(7)===spare,'bag contents')
 check(!$('.grid[data-b="1"]')&&$('.grid[data-b="7"]'),'swap grids')
 check(plan(owner(1).id,1,false,1,5,3).error,'self')
 const bag2=owner(1)
 pickup(bag2);$('[data-act="open"]').click()
 check($('.grid[data-b="1"]'),'open stored bag')
 $('[data-act="equip"]').click()
 check(worn(20).pocket===1&&weight()===26000,'swap back')
 undo();undo()
 for(const b of [21,22]){
  const prev=worn(b).pocket,old=pocketState(prev),sp=owner(b-13)
  drag(sp,onMount(b))
  check(worn(b).id===sp.id&&pocketState(prev)===old,'pouch swap '+b)
  undo()
 }
 for(const k of mounts){
  const t=mounted(k)||items.find(i=>i.k===k)
  const before=weight()
  commit(toggleGear(t));check(find(t.id).b!==t.b,'toggle '+k)
  commit(toggleGear(find(t.id)));check(weight()===before,'restore '+k)
  undo();undo()
 }
 check(equip(owner(7),10).error,'mismatch')
 const ore=items.find(t=>t.k==='Ore'&&t.b===1)
 drag(ore,at(1,7,4))
 check(find(ore.id).y===4,'rearranged pack')
 const newPack=pocketState(1)
 drag(owner(7),onMount(20))
 check(owner(1).b===6&&pocketState(1)===newPack,'removed pack keeps layout')
 const newState=JSON.stringify(items)
 items=structuredClone(base);restoreKit(newState)
 check(JSON.stringify(items)===newState,'restore session')
 drag(owner(1),onMount(20))
 check(pocketState(1)===newPack&&worn(20).pocket===1,'restored edited layout')
 undo();undo();undo()
 const tape=items.find(t=>t.k==='Tape')
 drag(tape,at(1,5,4))
 const nextPocket=pocketState(2)
 const startPouch=owner(2)
 fire('down',start(startPouch),false)
 fire('up',start(startPouch),false)
 $('[data-act="equip"]').click()
 check(!worn(21)&&owner(2).b===6,'unequip pouch')
 pickup(owner(2));$('[data-act="open"]').click()
 check(pocketState(2)===nextPocket&&$('.grid[data-b="2"]'),'pouch inspection')
 $('[data-act="equip"]').click()
 check(worn(21).pocket===2&&pocketState(2)===nextPocket,'pouch retains edit')
 undo();undo();undo()
 check(weight()===26000,'weight restored')
 drag(mounted('Helmet'),at(6,6,4))
 check(!mounted('Helmet'),'remove helmet')
 undo()
 page=4;render()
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
 page=6;selected=owner(7).id;render()
 const signature=()=>{const c=$('.liveModel'),g=c.getContext('2d'),a=g.getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<a.length;i+=13)n+=a[i];return n}
 const initialLook=signature()
 $('.model').click()
 check(inspect.open,'inspect open')
 const click=s=>inspect.querySelector(s).click()
 for(const k of ['Pack','Utility','Pouch','Plate','Helmet','Gloves','Boots','Belt','Radio','Scanner','Trousers','Jacket']){
  const t=mounted(k)
  click('[data-off="'+t.id+'"]')
  check(!mounted(k)&&signature()!==initialLook,'remove '+k)
  click('[data-back]')
  check(signature()===initialLook,'undo '+k)
 }
 for(const bag of [7,8,9]){
  click('[data-wear="'+owner(bag).id+'"]')
  check(signature()!==initialLook,'swap '+bag)
  click('[data-back]')
 }
 click('[data-close]')
 preference(2,true);check(signature()===initialLook,'collapsed')
 preference(1,false)

 status('All checks passed.')
 render()
}catch(e){document.body.innerHTML='<h1>'+e.message+'</h1><pre>'+e.stack+'</pre>'}


}).catch(e=>document.body.textContent=String(e))
