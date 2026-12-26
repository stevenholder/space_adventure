// Sample the continuous source functions in server/internal/terrain/{noise,worlds}.go.
// This is planning relief. The game resamples a cube lattice and levels zones.
const {sin,cos,PI,floor,hypot,max,min,abs,acos}=Math
const mask=x=>BigInt.asUintN(64,x), step=0x9e3779b97f4a7c15n
function mix(x){
  x=mask((x^(x>>30n))*0xbf58476d1ce4e5b9n)
  x=mask((x^(x>>27n))*0x94d049bb133111ebn)
  return x^(x>>31n)
}
const axes=[0n,step,0x517cc1b727220a95n].map(k=>Array.from({length:1025},(_,i)=>mix(BigInt((i-512)>>>0)+k)))
const smooth=(a,b,x)=>{let t=max(0,min(1,(x-a)/(b-a)));return t*t*(3-2*t)}
const terrace=(h,n)=>n*(floor(h/n)+smooth(.55,1,h/n-floor(h/n)))
function terrain(id,seed){
  const cache=new Map()
  function noise(d,f,o,delta=0){
    let s=0,w=0
    for(let l=0;l<o;l++,f*=2){
      const x=d[0]*f,y=d[1]*f,z=d[2]*f,i=floor(x),j=floor(y),k=floor(z)
      const a=smooth(0,1,x-i),b=smooth(0,1,y-j),c=smooth(0,1,z-k)
      let n=0
      for(let r=0;r<8;r++){
        let u=i+(r&1),v=j+((r>>1)&1),t=k+(r>>2)
        const key=(((delta*8+l)*1024+u+512)*1024+v+512)*1024+t+512
        let h=cache.get(key)
        if(h===undefined){
          h=Number(mix(axes[0][512+u]^axes[1][512+v]^axes[2][512+t]^mask(BigInt(seed+delta)+BigInt(l)*step))>>11n)/2**53
          cache.set(key,h)
        }
        n+=h*(r&1?a:1-a)*(r&2?b:1-b)*(r&4?c:1-c)
      }
      s+=n/2**l;w+=1/2**l
    }
    return s/w
  }
  return d=>{
    const r=1500*acos(min(1,d[1])),roll=noise(d,[5,4.5,5.5][id],4),g=2*noise(d,[24,27,29][id],3,1)-1
    let h
    if(!id){
      let island=smooth(.5,.66,roll),land=1-smooth(300,390,r+34*g),open=smooth(560,760,r+80*g)
      h=-11+4*g+max(island*(24+150*(roll-.5)/.3),terrace(max(0,230*(roll-.55)),17))
      h=(4+3*g)*land+(1-land)*((-10+3*g)*(1-open)+h*open)
    }else if(id===1){
      let out=1500*acos(min(1,(d[0]*.02+d[1]*cos(.34)-d[2]*sin(.34))/hypot(1,.02)))
      h=terrace(max(0,330*(roll-.36)),16)+2.5*g+46*smooth(.8,.97,1-abs(2*noise(d,7,3,2)-1))
      h+=(terrace(max(0,out-40)*.17,11)-13-h)*(1-smooth(150,270,out+16*g))
    }else{
      h=9+118*max(0,roll-.42)+5*g+70*smooth(.62,.78,roll)
      h+=(-6+1.5*g-h)*max(1-smooth(.03,.115,abs(2*noise(d,6,3,2)-1)+.02*g),smooth(.61,.7,noise(d,6,2,3)))
    }
    return max(-14,min(210,h*smooth(290,400,r)))
  }
}
module.exports=terrain
