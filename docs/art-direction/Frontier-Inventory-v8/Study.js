outfitReady.then(()=>{
 const start=items, card=(caption,filter)=>{
 const kit=start.filter(t=>t.b<10||filter(t))
 const c=document.createElement('canvas');paintModel(c,kit)
 const panel=document.createElement('section')
 panel.innerHTML='<h3>'+caption+'</h3>';panel.append(c);document.body.append(panel)
 }
 document.body.innerHTML='<style>body{display:flex;color:#ffe7c2;justify-content:space-evenly;font:18px Segoe UI;background:#171614}section{margin:12px;border:1px solid #584534;border-radius:14px;background:radial-gradient(ellipse at 50% 45%,#664933,#24201e 76%);text-align:center}canvas{width:350px;height:auto;display:block}h3{margin:12px 0}</style>'
 card('Base layer',()=>false)
 items=start.map(t=>t.pocket===7?{...t,b:20}:t.pocket===8?{...t,b:21}:t.pocket===9?{...t,b:22}:t)
 const alt=items.filter(t=>['Suit','Belt'].includes(t.k)||[7,8,9].includes(t.pocket))
 const canvas=document.createElement('canvas');paintModel(canvas,alt)
 const altPanel=document.createElement('section');altPanel.innerHTML='<h3>Survey suit · Trail pack</h3>';altPanel.append(canvas);document.body.append(altPanel);items=start
 card('Field clothing',t=>['Jacket','Trousers','Gloves','Boots','Radio'].includes(t.k))
 card('Full kit',()=>true)
})
