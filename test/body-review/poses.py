# blender -b -P poses.py -- DIR id ...: one CSV per build from PoseReview's geometry.
# For each pose and armor group: pairs = triangle pairs that cross the skin;
# poke = skin outside the plate that covered it at rest, 0.5-25 mm (what a player
# can see); gap = plate to skin; bend = edge stretch against the shipped piece.
# Beside it <id>.seen.csv, what a player can see of that, per mesh and pose:
# seen = skin (of the limb the piece is worn on, not an arm passing by) that has
# come outside its plate and is open to the air; cross = triangle pairs where one
# piece cuts into another, over the count in the first pose (standing).
import sys,csv,struct,numpy as np
from mathutils.bvhtree import BVHTree; from mathutils import Vector
def load(path):
    d=open(path,'rb').read(); p=0
    np_,nq=struct.unpack_from('<2i',d,p); p+=8; parts=[]
    for _ in range(np_):
        n=0;s=0
        while True:
            b=d[p];p+=1;n|=(b&127)<<s;s+=7
            if b<128:break
        name=d[p:p+n].decode();p+=n
        g,nv,nt=struct.unpack_from('<3i',d,p);p+=12
        tri=np.frombuffer(d,'<i4',nt,p).reshape(-1,3);p+=4*nt
        src=np.frombuffer(d,'<f4',3*nv,p).reshape(-1,3);p+=12*nv
        parts.append(dict(name=name,group=g,tri=tri,src=src))
    tot=sum(len(x['src']) for x in parts); V=np.frombuffer(d,'<f4',3*tot*nq,p).reshape(nq,tot,3)
    o=0
    for x in parts: x['pose']=V[:,o:o+len(x['src'])]; o+=len(x['src'])
    return parts,nq
def check_revival(directory, build):
    parts, count = load(directory + '/' + build + '.fit')
    assert count == 121, 'Capture with PoseReview -revive'
    heads = [p for p in parts if p['name'] == 'head']
    skin = max(heads, key=lambda p: len(p['tri']))
    # Check both the bind seam and its movement. Counts are distinct rim
    # points on the two source GLBs, before material splits duplicate them.
    seam = {}
    for p in heads:
        for i in np.flatnonzero(p['src'][:, 1] < 1.53):
            seam.setdefault(tuple(p['src'][i]), []).append(p['pose'][:, i])
    shared = set()
    for p in parts:
        if p['name'] != 'chest':
            continue
        for i, v in enumerate(p['src']):
            if tuple(v) in seam:
                shared.add(tuple(v))
                seam[tuple(v)].append(p['pose'][:, i])
    assert len(shared) == (22 if build.startswith('char.player.f_') else 28), (build, len(shared))
    gap = max(np.linalg.norm(np.array(seam[k]) - seam[k][0], axis=2).max() for k in shared)
    assert gap < 1e-5, (build, 'collar gap in metres', gap)
    # Include triangles crossing the jawline. Treat UV splits at a single
    # bind position as neighbours, but keep disjoint faces in the test.
    tris = skin['tri']
    tris = tris[(skin['src'][tris, 1] < 1.588).any(axis=1)]
    ids, inv = np.unique(tris, return_inverse=True)
    faces = inv.reshape(-1, 3).tolist()
    keys = [set(map(tuple, t)) for t in skin['src'][tris].round(6)]
    for j, pose in enumerate(skin['pose']):
        tree = BVHTree.FromPolygons((pose[ids] * 1000).tolist(), faces, all_triangles=True)
        assert not any(i < k and keys[i].isdisjoint(keys[k]) for i, k in tree.overlap(tree)), (build, 'neck fold', j / 120)
    print(f'{build}  {count} poses, no neck intersections, worst seam gap {gap*1000:.4f} mm', flush=True)

a=sys.argv[sys.argv.index('--')+1:]; D=a[0]; names=open(D+'/poses.txt').read().strip().split('\n'); G={1:'belt',2:'pouch',3:'abs',4:'thigh',5:'back',6:'chest',7:'other'}
if a[1:2] == ['--revive']:
    assert names == [f'revive@{i}' for i in range(121)]
    for build in a[2:] or ['char.player_B082008', 'char.player.f_C021049', 'char.player_D032060']:
        check_revival(D, build)
    sys.exit(0)
def stack(ps):
    V=[];F=[];o=0
    for v,f in ps: V.append(v);F.append(f+o);o+=len(v)
    return (np.concatenate(V),np.concatenate(F)) if V else (np.zeros((0,3)),np.zeros((0,3),int))
def join(ps,q=None): return stack([(p['src'] if q is None else p['pose'][q],p['tri']) for p in ps])
def bary(t,P):
    e0,e1,e2=t[:,1]-t[:,0],t[:,2]-t[:,0],P-t[:,0]; d00,d01,d11,d20,d21=[(x*y).sum(1) for x,y in((e0,e0),(e0,e1),(e1,e1),(e2,e0),(e2,e1))]; D_=d00*d11-d01*d01+1e-18
    b1=(d11*d20-d01*d21)/D_; b2=(d00*d21-d01*d20)/D_; return np.stack([1-b1-b2,b1,b2],1)
def frames(V,F):
    t=V[F]; n=np.cross(t[:,2]-t[:,0],t[:,1]-t[:,0]); A=np.linalg.norm(n,axis=1); return t.mean(1),n/np.maximum(A,1e-12)[:,None],A/2
def tree(V,F): return BVHTree.FromPolygons(V.tolist(),F.tolist(),all_triangles=True)
def limb(n):
    b=n.split('__')[0]
    if b=='head': return ('head',)
    if b.startswith('upperarm'): return ('arms','chest')
    if b.startswith(('lowerarm','hand')): return ('arms',)
    if b.startswith('spine'): return ('chest','torso')
    return ('torso','legs') if b=='pelvis' else ('legs',)
CROSS={'r forearm-chest':(('lowerarm_r','hand_r'),('__chest',)),'l forearm-chest':(('lowerarm_l','hand_l'),('__chest',)),'forearm-belly':(('lowerarm_','hand_'),('__abs','__belt','__pouch')),
  'thigh-abs':(('thigh_',),('__abs',)),'thigh-belt':(('thigh_',),('__pouch','__belt')),'shoulder-chest':(('upperarm_',),('__chest','__back')),'helmet-suit':(('head',),('__chest','__back','upperarm_'))}
_g=(np.arange(96)+.5)/96; _t=np.arange(96)*2.39996; _r=np.sqrt(1-(1-2*_g)**2)
SKY=np.stack([_r*np.cos(_t),1-2*_g,_r*np.sin(_t)],1); SKY=SKY[SKY[:,1]>-.6]   # where a player can look from
def seen(parts,nq,body,V0,F0,c0,n0,sg,out):
    lab=np.concatenate([[p['name'].split('_')[0]]*len(p['tri']) for p in body]); gear={}; own={}; rest={}
    for p in parts:
        if p['group'] not in(0,8,9): gear.setdefault(p['name'],[]).append(p)
    for nm,ps in gear.items():
        if '__pack' in nm: continue
        V,F=join(ps); T=tree(V,F); lo,hi=V.min(0)-.05,V.max(0)+.05; I=[];K=[];P=[]
        for i in np.nonzero(((c0>lo)&(c0<hi)).all(1)&np.isin(lab,limb(nm)))[0]:
            h=T.ray_cast(Vector(c0[i]),Vector(n0[i]),.045)
            if h[0] is None: continue
            y=T.ray_cast(h[0]+Vector(n0[i])*.0005,Vector(n0[i]),.03); h=h if y[0] is None else y
            I.append(i);K.append(h[2]);P.append(h[0])
        if I: own[nm]=(np.array(I),F[K],bary(V[F[K]],np.array(P)))
    for q in range(nq):
        Vb,Fb=join(body,q); c,n,A=frames(Vb,Fb); n=n*sg; ALL=None; gq={nm:join(ps,q) for nm,ps in gear.items()}
        for nm,(I,FK,bc) in own.items():
            v=(gq[nm][0][FK]*bc[:,:,None]).sum(1)-c[I]; h=(v*n[I]).sum(1); lat=np.linalg.norm(v-h[:,None]*n[I],axis=1); s=0
            for i in I[(h<-.0005)&(h>-.04)&(lat<.025)]:
                ALL=ALL or tree(*stack([(Vb,Fb),*gq.values()])); d=SKY[(SKY@n[i])>.2]; o=Vector(c[i]+n[i]*.0006)
                s+=A[i]*1e4*(sum(ALL.ray_cast(o,Vector(x),3)[0] is None for x in d)>.06*len(d))
            if s>.05: out.writerow([names[q],'seen',nm,round(s,2)])
        for k,(one,two) in CROSS.items():
            x=[m for nm,m in gq.items() if nm.startswith(one)]; y=[m for nm,m in gq.items() if any(t in nm for t in two)]
            if not x or not y: continue
            v=len(tree(*stack(x)).overlap(tree(*stack(y)))); r=rest.setdefault(k,v)
            if v>r: out.writerow([names[q],'cross',k,v-r])
for id in a[1:]:
    parts,nq=load(f'{D}/{id}.fit'); base='char.player.f' if id.startswith('char.player.f') else 'char.player'; stock,_=load(f'{D}/{base}.fit')
    body=[p for p in parts if p['group'] in(0,8,9)]; gear={g:[p for p in parts if p['group']==g] for g in G}; auth={g:[p for p in stock if p['group']==g] for g in G}
    V0,F0=join(body); c0,n0,A0=frames(V0,F0)
    # body winding sign: outward
    if np.sum((c0-V0.mean(0))*n0*A0[:,None])<0: n0=-n0; sg=-1
    else: sg=1
    out=csv.writer(open(f"{D}/{id}.csv",'w')); out.writerow('pose,group,pairs,poke_cm2,poke_mm,gap50,gap95,bend95,cover_cm2'.split(','))
    more=csv.writer(open(f"{D}/{id}.seen.csv",'w')); more.writerow('pose,kind,part,value'.split(',')); seen(parts,nq,body,V0,F0,c0,n0,sg,more)
    own={};edge={};bar={}
    for g in list(G):
        if not gear[g] or not auth[g]: G={k:v for k,v in G.items() if k!=g}; continue
        V,F=join(gear[g]); T=tree(V,F); lo,hi=V.min(0)-.08,V.max(0)+.08
        near=np.nonzero(((c0>lo)&(c0<hi)).all(1))[0]
        hits=[(i,)+T.ray_cast(Vector(c0[i]),Vector(n0[i]),.07) for i in near]; hits=[x for x in hits if x[1] is not None]
        # the face that is seen: the far side of the plate, not the first (inner) face the ray meets
        def far(x):
            y=T.ray_cast(x[1]+Vector(n0[x[0]])*.0005,Vector(n0[x[0]]),.03); return (x[0],)+y if y[0] is not None else x
        hits=[far(x) for x in hits]
        ii=np.array([x[0] for x in hits],int); fi=np.array([x[3] for x in hits],int); P=np.array([x[1] for x in hits]).reshape(-1,3); own[g]=ii; bar[g]=(fi,bary(V[F[fi]],P))
        E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0); Va,_=join(auth[g]); L=np.linalg.norm(Va[E[:,0]]-Va[E[:,1]],axis=1); E=E[L>.004]; edge[g]=(E,L[L>.004])
    for q in range(nq):
        V,F=join(body,q); B=tree(V,F); c,n,A=frames(V,F); n=n*sg
        for g in G:
            W,H=join(gear[g],q); T=tree(W,H); pairs=len(B.overlap(T)); i=own[g]; fi,bc=bar[g]
            # the plate point that covered this skin at rest: below the skin now, and still beside it, means skin shows
            v=(W[H[fi]]*bc[:,:,None]).sum(1)-c[i]; h=(v*n[i]).sum(1); lat=np.linalg.norm(v-h[:,None]*n[i],axis=1); bad=(h<-.0005)&(h>-.025)&(lat<.02)
            area=A[i][bad].sum()*1e4; dep=-h[bad].min()*1e3 if bad.any() else 0
            step=max(1,len(W)//250); gap=np.array([B.find_nearest(Vector(w))[3] for w in W[::step]])*1e3
            E,L=edge[g]; r=np.linalg.norm(W[E[:,0]]-W[E[:,1]],axis=1)/L; bend=np.percentile(np.abs(np.log(np.maximum(r,1e-6))),95)
            out.writerow([names[q],G[g],pairs,round(area,1),round(dep,1),round(np.percentile(gap,50),1),round(np.percentile(gap,95),1),round(bend,3),round(A0[own[g]].sum()*1e4)])
