"""Build a non-overlapping secondary paint UV set for the two playable bases.
Run from the repo root after colonist_sculpt.py. Requires NumPy, SciPy, Shapely 2 and xatlas.
All positions and UV computations use GLB winding and millimetres here.
"""
import gzip
import json
import struct
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import factorized
import shapely
import xatlas
from colonist_sculpt import read_glb, refine, unit

ROOT = Path(__file__).resolve().parents[3]
GAME = ROOT / 'client/godot/Game'


def surfaces(path):
    data = path.read_bytes()
    size = struct.unpack_from('<I', data, 12)[0]
    g = json.loads(data[20:20+size])
    def attr(index):
        a = g['accessors'][index]
        b = g['bufferViews'][a['bufferView']]
        start = 28 + size + b.get('byteOffset',0) + a.get('byteOffset',0)
        dtype = {5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        width = {'VEC3':3,'SCALAR':1}[a['type']]
        return np.ndarray((a['count'],width),dtype,data,start,
                          (b.get('byteStride',width*np.dtype(dtype).itemsize),np.dtype(dtype).itemsize))
    for m in g['meshes']:
        for i,p in enumerate(m['primitives']):
            mat = g['materials'][p['material']]['name']
            yield m['name'], i, mat, attr(p['attributes']['POSITION']).astype(float)*1000, attr(p['indices']).reshape(-1,3).astype(int)


def read_patches(name):
    with gzip.open(GAME / (name+'.sculpt.gz'),'rb') as f:
        def patch(face):
            count,n,nt = struct.unpack('<iii',f.read(12))
            pos = np.frombuffer(f.read(n*24),'<f4').reshape(2,n,3)
            f.read(n*(24+8*face))
            tri = np.frombuffer(f.read(4*nt),'<i4').reshape(-1,3)[:,[0,2,1]]
            return (pos.mean(0)*1000,tri)
        head,arms = patch(True),patch(False)
        if name=='player':
            for _ in range(2):
                _,n,nt = struct.unpack('<iii',f.read(12))
                f.read(34*n+4*nt)
            husky,t = patch(True)
            assert np.array_equal(t,head[1])
            head = ((head[0]+husky)*.5,t)
        return {'head':head, 'arms':arms}


def subdivision(source, bones, v, base, detail, head):
    # Each fine face lies within one base triangle. Build the interpolation
    # matrix from the actual split order rather than a nearest-point guess.
    f = base
    weights = np.zeros((len(v),len(bones)),np.float32)
    np.add.at(weights,(np.arange(len(v))[:,None],source['JOINTS_0']),source['WEIGHTS_0'])
    tips = [i for i,k in enumerate(bones) if k.endswith(('_03_l','_03_r'))]
    history = []
    for step in range(4):
        v,f,weights = refine(v,f,weights,head,step,tips,history)
    P = sp.eye(weights.shape[0]-sum(map(len,history)), format='csr')
    for e in history:
        P = sp.vstack([P,(P[e[:,0]]+P[e[:,1]])*.5],format='csr')
    remap = np.zeros(len(v),int)
    remap[f.ravel()] = detail.ravel()
    assert np.array_equal(remap[f],detail)
    parents = sum(P[f[:,j]] for j in range(3)).tocsr()
    parents.sort_indices()
    assert np.all(np.diff(parents.indptr)==3)
    def key(t):
        a,b,c = np.sort(t,axis=1).astype('i8').T
        return (a*len(v)+b)*len(v)+c
    keys = key(base)
    order = keys.argsort()
    parent = order[np.searchsorted(keys[order],key(parents.indices.reshape(-1,3)))]
    assert np.all(keys[parent]==key(parents.indices.reshape(-1,3)))
    return f,remap,P,parent


def norm(x):
    return np.sqrt((x*x).sum(-1))


def cross(x,y):
    return x[...,0]*y[...,1]-x[...,1]*y[...,0]


def local_frame(v,t):
    a,b,c = v[t].transpose(1,0,2)
    ab = b-a
    ac = c-a
    l = norm(ab)
    area = norm(np.cross(ab,ac))
    h = area/l
    x = (unit(ab)*ac).sum(1)
    d = np.zeros((len(t),2,3))
    d[:,0,1] = 1/l
    d[:,1,2] = 1/h
    d[:,1,1] = -x/(h*l)
    d[:,:,0] = -d[:,:,1]-d[:,:,2]
    return d,area


def deriv(d,uv):
    return d @ uv


def stats(d,uv):
    jac = deriv(d,uv)
    det = cross(jac[:,0],jac[:,1])
    energy = (jac*jac).sum((1,2))
    ratio = (energy+np.sqrt(np.maximum(0,energy**2-4*det**2)))*.5/np.maximum(1e-15,abs(det))
    return det,ratio


def adjacency(t):
    # Components are joined across edges, never just across a corner.
    e = np.sort(np.stack([t,np.roll(t,-1,axis=1)],axis=-1).reshape(-1,2),axis=1)
    _,ids,counts = np.unique(e,axis=0,return_inverse=True,return_counts=True)
    ids = ids.ravel()
    pair = np.argsort(ids)[np.repeat(counts==2,counts)].reshape(-1,2)
    return pair//3, e[pair[:,0]]


def initial(v,t,part):
    # Put the large cuts off the central face. Ears get their own islands.
    p = v[t]
    n = unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    x,y,z = p.mean(1).T
    pairs,e = adjacency(t)
    i,j = pairs.T
    links = sp.coo_matrix((np.ones(len(i)),(i,j)),shape=(len(t),len(t)))
    links = (links+links.T).tocsr()
    sm = n.copy()
    for _ in range(3):
        sm = unit(n+links@sm)
    s = np.sign(x)
    a = abs(x)
    if part=='head':
        ear = (a>65)&(z>-68)&(z<-21)&(y>1592)&(y<1668)
        label = np.where((z< -51)&(y<1730),0,np.where(y>1729,1,np.where(x>0,2,3)))
        label[(y<1540)&(z> -95)] = 4
        label[ear] = 5
        # Keep the outer face together, cutting on the interior of the eye
        # sockets and mouth. Compare projected face centres to the front shell.
        ids = np.flatnonzero((a<57)&(y>1552)&(y<1672)&(z<-62))
        face = p[ids]
        u = face[:,1]-face[:,0]
        w = face[:,2]-face[:,0]
        den = cross(u,w)
        den[abs(den)<1e-10] = 1e-10
        centres = face.mean(1)
        depth = []
        for chunk in np.array_split(centres, max(1,len(ids)//128)):
            point = chunk[:,None,:2]-face[None,:,0,:2]
            h,k = cross(point,w)/den,cross(u,point)/den
            front = np.where((h>=0)&(k>=0)&(h+k<=1),face[:,0,2]+u[:,2]*h+w[:,2]*k,1e4)
            depth.extend(chunk[:,2]-front.min(1))
        hidden = (np.array(depth)>3.8)&(abs(centres[:,1]-1617)>10)
        hidden |= (n[ids,2]>.02)&(centres[:,1]<1600)&(abs(centres[:,0])<31)
        label[ids[hidden]]=6

    elif part=='arms':
        # Separate palmar and dorsal skin down the sides of the fingers.
        palm = sm[:,0]*s*.77-sm[:,1]*.56+sm[:,2]*.31
        label = (palm>0).astype(int)
        label[(z< -255)&(a<492)&(y<1110)] += 2
        label[(z> -205)&(y>1090)] += 4
    elif part in ('legs','torso','chest'):
        label = (sm[:,2]>0).astype(int)
        if part=='legs':
            label[y<145] += 2
    else:
        label = np.zeros(len(t),int)
    mask = (label[i]==label[j]) & ((n[i]*n[j]).sum(1)>-.73)
    if part=='trim':
        mask &= (sm[i]*sm[j]).sum(1)>.35
    nc,ids = connected_components(sp.coo_matrix((mask[mask],(i[mask],j[mask])),shape=links.shape), directed=False)
    return [np.flatnonzero(ids==k) for k in range(nc)]

def border(t):
    e = np.stack((t,np.roll(t,-1,axis=1)),axis=-1).reshape(-1,2)
    _,first,counts = np.unique(np.sort(e,axis=1),axis=0,return_index=True,return_counts=True)
    return e[first[counts==1]]


def simple(u,e):
    # With consistent winding and a single simple boundary the chart is
    # one-to-one. Reject pinched boundary vertices and crossing segments.
    if len(e)<3 or len(np.unique(e[:,0]))!=len(e):return False
    a,b = u[e].transpose(1,0,2)
    low,high = np.minimum(a,b),np.maximum(a,b)
    i,j = np.where(np.triu((low[:,None,0]<=high[None,:,0])&(low[:,None,1]<=high[None,:,1])
                            &(high[:,None,0]>=low[None,:,0])&(high[:,None,1]>=low[None,:,1]),1))
    ok = (e[i,0]!=e[j,1])&(e[i,1]!=e[j,0])
    i,j = i[ok],j[ok]
    def side(i,j):
        return cross(b[i]-a[i],a[j]-a[i])*cross(b[i]-a[i],b[j]-a[i])
    return not np.any((side(i,j)<=0)&(side(j,i)<=0))


def gradient(d,t,n):
    return sp.coo_matrix((d.ravel(),(np.repeat(np.arange(2*len(t)),3),
                          np.repeat(t,2,axis=0).ravel())),shape=(len(t)*2,n)).tocsr()


def relax(v,t,uv=None,project=False):
    d,area = local_frame(v,t)
    G = gradient(d*np.sqrt(area[:,None,None]),t,len(v))
    if project:
        free = np.ones(len(v),bool)
    elif uv is None:
        # Free-boundary conformal start, anchored by a long chord.
        a = norm(v-v.mean(0)).argmax()
        b = norm(v-v[a]).argmax()
        L = G[::2]+1j*G[1::2]
        z = np.zeros(len(v),complex)
        z[b] = norm(v[a]-v[b])
        free = np.ones(len(v),bool)
        free[[a,b]] = False
        F = L[:,free]
        ft = F.conjugate().T
        z[free] = sp.linalg.spsolve((ft@F).tocsc(),-ft@(L@z))
        uv = np.stack((z.real,z.imag),axis=1)
        free[b] = True
    else:
        free = np.ones(len(v),bool)
        free[border(t).ravel()] = False
    if not free.any():return uv
    g = G[:,free]
    if project:
        x,y,z = v.T
        anchor = np.column_stack((-82*np.arctan2(x,-z-57),y))
        stiffness = np.where((abs(x)<50)&(y<1670)&(y>1555)&(z< -115),1.1,0.0)
        # Keep the frontal projection stable at the openings.
        anchor[:,0] = np.where(abs(x)<50,-1.10*x,anchor[:,0])
        uv = anchor.copy()
        penalty = sp.diags(stiffness)
        bias = penalty@anchor
    else:
        penalty = sp.csr_matrix((g.shape[1],g.shape[1]))
        bias = 0
    solve = factorized((g.T@g+penalty).tocsc())
    off = G[:,~free]@uv[~free]
    for _ in range(18 if project or free.sum()<len(v)-1 else 9):
        J = d@uv[t]
        r = unit(np.stack([J[:,0,0]+J[:,1,1],J[:,0,1]-J[:,1,0]],axis=1))
        target = np.stack((r[:,0],r[:,1],-r[:,1],r[:,0]),axis=1)*np.sqrt(area[:,None])
        uv[free] = solve(g.T@(target.reshape(-1,2)-off)+bias)
    return uv


def split(v,t):
    pairs,e = adjacency(t)
    p = v[t]
    c = p.mean(1)
    n = unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    i,j = pairs.T
    w = norm(c[i]-c[j])*(1+3*(1-(n[i]*n[j]).sum(1)))
    A = sp.coo_matrix((w,(i,j)),shape=(len(t),len(t))).tocsr()
    nc,comp = connected_components(A,directed=False)
    if nc>1:return [np.where(comp==k)[0] for k in range(nc)]
    a = dijkstra(A,indices=0,directed=False).argmax()
    da = dijkstra(A,indices=a,directed=False)
    b = da.argmax()
    db = dijkstra(A,indices=b,directed=False)
    return [np.where(da<db)[0],np.where(da>=db)[0]]


def flatten(v,t):
    vs,idx = np.unique(t,return_inverse=True)
    q = v[vs]
    tri = idx.reshape(-1,3)
    if len(tri)==1:
        a,b,c = q[tri[0]]
        return np.array([[[0.,0.],[norm(b-a),0.],[unit(b-a)@(c-a),norm(np.cross(b-a,c-a))/norm(b-a)]]])
    e = border(tri)
    if 2*len(vs)-len(tri)-len(e)!=2:return
    uv = relax(q,tri)
    if not np.isfinite(uv).all() or not simple(uv,e):return
    det,ratio = stats(local_frame(q,tri)[0],uv[tri])
    if min(det)<.23 or max(det)>2.6 or max(ratio)>2.3:return
    return uv[tri]


def charts(v,t,part):
    queue = initial(v,t,part)
    if part=='head':
        ids = queue.pop(int(np.argmax(list(map(len,queue)))))
        main,rest = peel(v,t,ids)
        if main is not None:yield main
        queue.extend(rest)
    while queue:
        ids = queue.pop()
        shape = flatten(v,t[ids])
        if shape is None:
            queue.extend(ids[k] for k in split(v,t[ids]))
        else:
            yield ids,shape

def peel(v,t,ids):
    # Leave the outer face intact around the eye and mouth openings. A
    # sliver turned into a socket moves to the inside of the cut instead.
    pending = []
    for _ in range(60):
        vs,idx = np.unique(t[ids],return_inverse=True)
        q = v[vs]
        tri = idx.reshape(-1,3)
        e = border(tri)
        uv = relax(q,tri,project=True)
        det,ratio = stats(local_frame(q,tri)[0],uv[tri])
        bad = (det<.27)|(ratio>2.45)|(det>2.7)
        if not bad.any() and simple(uv,e):
            # The inside of a lip, eyelid or nostril can turn back under
            # the face with a simple outline but a second positive loop.
            # Peel that rim until each hole winds against the outer edge.
            edges = dict(e)
            loops = []
            while edges:
                index = next(iter(edges))
                ring = []
                while index in edges:
                    ring.append(index)
                    index = edges.pop(index)
                u = uv[ring]
                if cross(u,np.roll(u,-1,axis=0)).sum()>0:
                    loops.append(ring)
            if len(loops)==1:
                return (ids,uv[tri]), pending
            outer = max(loops,key=len)
            for ring in loops:
                if ring is not outer:
                    bad |= np.isin(tri,ring).sum(1)>=2
        pts,counts = np.unique(e[:,0],return_counts=True)
        touch = pts[counts>1]
        if len(touch):
            # Bridge to a neighbouring cut via a short edge.
            for q0 in touch:
                near = np.flatnonzero((tri==q0).any(1))
                pairs,_ = adjacency(tri[near])
                graph = sp.coo_matrix((np.ones(len(pairs)),pairs.T),shape=(len(near),len(near)))
                _,cc = connected_components(graph,directed=False)
                bad[near[cc!=np.bincount(cc).argmax()]] = True
        if not bad.any():
            a,b = uv[e].transpose(1,0,2)
            h = cross(b-a,a[:,None]-a)
            k = cross(b-a,b[:,None]-a)
            inter = (h*k<0)
            ends = np.unique(e[(inter&inter.T).any(1)])
            if not len(ends):break
            bad = np.isin(tri,ends).sum(1)>1
        if bad.sum()>len(tri)*.15 or not bad.any():break
        pending.append(ids[bad])
        ids = ids[~bad]
        adj,_ = adjacency(t[ids])
        nc,comp = connected_components(sp.coo_matrix((np.ones(len(adj)),adj.T),shape=(len(ids),len(ids))),directed=False)
        if nc>1:
            keep = comp==np.bincount(comp).argmax()
            pending.append(ids[~keep])
            ids = ids[keep]
    return None, pending+[ids]

def reduce_stretch(q,tri,uv,inserted):
    # Minimise conformal distortion plus a weak area penalty. Use the
    # weighted Laplacian as a preconditioner for skinny wrist triangles.
    d,area = local_frame(q,tri)
    det,ratio = stats(d,uv[tri])
    if ratio.max()<1.8:return uv
    free = np.ones(len(q),bool)
    # Let points inserted along straight island borders slide on that
    # same edge. Keep every coarse corner fixed, including shallow ones.
    edge = border(tri)
    free[edge.ravel()] = False
    mid = edge[:,0]
    prev = np.zeros(len(uv),int)
    prev[edge[:,1]] = mid
    tangent = unit(uv[edge[:,1]]-uv[mid])
    movable = inserted[mid] & ((unit(uv[mid]-uv[prev[mid]])*tangent).sum(1)>1-1.e-10)
    free[mid[movable]] = True
    line = np.zeros_like(uv)
    line[mid] = tangent
    line = line[free]
    sliding = (line!=0).any(axis=1)[:,None]
    def project(g):
        return np.where(sliding,line*(line*g).sum(1)[:,None],g)
    if not free.any():return uv
    G = gradient(d,tri,len(q))[:,free]
    off = (d@uv[tri]).reshape(-1,2)-G@uv[free]
    W = sp.diags(np.repeat(area/np.maximum(det,.05),2))
    solve = factorized((G.T@W@G).tocsc())
    def value(x):
        J = (G@x+off).reshape(-1,2,2)
        det = cross(J[:,0],J[:,1])
        if det.min()<=0:return np.inf,None
        tr = np.sum(J*J,axis=(1,2))
        weight = area/det
        mu = .3
        cost = weight@(tr+mu*(det-1)**2)
        cof = J[:,::-1,::-1]*np.array([[1,-1],[-1,1]])
        grad = 2*J+(mu*det-(tr+mu)/det)[:,None,None]*cof
        return cost,project(G.T@(weight[:,None]*grad.reshape(len(tr),4)).reshape(-1,2))

    def dot(x,y):
        return np.sum(x*y)
    x = uv[free]
    loss,g = value(x)
    history = []
    for _ in range(35):
        p = -g
        alpha = []
        for step,change,r in reversed(history):
            alpha.append(r*dot(step,p))
            p = p-alpha[-1]*change
        p = project(solve(p))*.27
        for step,change,r in history:
            p += step*(alpha.pop()-r*dot(change,p))
        rate = 1.
        while rate>1.e-12:
            y = x+rate*p
            new,h = value(y)
            if new<loss:break
            rate *= .5
        if new>=loss:break
        sy = dot(y-x,h-g)
        if sy>1.e-11:
            history = history[-6:]+[(y-x,h-g,1./sy)]
        x,g,delta,loss = y,h,loss-new,new
        if delta<1.e-10*loss:break
    result = uv.copy()
    result[free] = x
    if np.any(((result[edge[:,1]]-result[mid])*tangent).sum(1)<=0):
        return uv
    return result


def detail_chart(v,coarse,uv,f,P):
    # Constrain subdivided borders to the coarse outline. Inside the island
    # relax the added vertices over the relief of the sculpt.
    ids,idx = np.unique(f,return_inverse=True)
    tri = idx.reshape(-1,3)
    base = np.zeros((P.shape[1],2))
    base[coarse] = uv
    initial = P[ids]@base
    q = v[ids]
    if len(f)==len(coarse):return initial[tri]
    ideal = relax(q,tri,initial.copy())
    d,_ = local_frame(q,tri)
    result = ideal
    for i in range(45):
        det,ratio = stats(d,result[tri])
        bad = det<=.015
        if not bad.any():break
        # A new extremum can overshoot at a nail, lip or ear rim. Only
        # damp the correction in its immediate neighbourhood.
        ring = np.unique(tri[bad])
        result[ring] += .15*(initial[ring]-result[ring])
    if (stats(d,result[tri])[0]<=0).any():result = initial
    inserted = np.diff(P.indptr)[ids]>1
    return reduce_stretch(q,tri,result,inserted)[tri]


def make_charts(name):
    path = ROOT/'art/chars'/(name+'.glb')
    patches = read_patches(name)
    parts,bones,_ = read_glb(path)
    maps = []
    for key,index,mat,base,t in surfaces(path):
        # The iris rings and brows use vertex colours, with independent
        # geometry at each distance. They do not belong to the skin atlas.
        if mat in ('eye','brow'):continue
        paint = key in patches and mat=='skin'
        if paint:
            extra,detail = patches[key]
            f,remap,P,parent = subdivision(parts[key,'skin'][0],bones,base,t,detail,key=='head')
            points = np.vstack([base,extra])[remap]
            near,far = detail,t
        else:
            points,f,near,far = base,t,t,None
        part = key if mat in ('skin','suit','linen','boot') else 'trim'
        uv = np.empty((len(near),3,2))
        distant = np.empty((len(t),3,2)) if paint else None
        islands = np.full(len(f),-1,int)
        count = 0
        for count,(ids,xy) in enumerate(charts(points,t,part),start=1):
            if paint:
                take = np.flatnonzero(np.isin(parent,ids))
                shape = detail_chart(points,t[ids],xy,f[take],P)
                distant[ids] = xy
            else:
                take,shape = ids,xy
            uv[take] = shape
            islands[take] = count-1
        assert (islands>=0).all()
        print(name,key,mat,len(near),count,'charts',flush=True)
        maps.append(dict(key=key, surface=index, mat=mat, near=[near,uv],
                         far=[far,distant] if paint else None,
                         parent=parent if paint else None, islands=islands, count=count))
    return maps



def coarse_ids(a):
    if a['parent'] is None:return a['islands']
    ids = np.empty(len(a['far'][0]),int)
    ids[a['parent']] = a['islands']
    return ids


def pack(maps):
    # Use only the low-resolution outlines. Every sculpted triangle stays
    # inside these outlines and shares the same transform as its parent.
    atlas = xatlas.Atlas()
    opts = xatlas.PackOptions()
    opts.resolution = 4096
    opts.padding = 14
    opts.rotate_charts = False
    opts.rotate_charts_to_axis = False
    n = 0
    for a in maps:
        ids = coarse_ids(a)
        t,uv = a['far'] or a['near']
        scale = {'head':2.25,'arms':1.5}.get(a['key'],1.) if a['mat']=='skin' else 1.
        _,first,iv = np.unique((t + ids[:,None]*(1+t.max())).ravel(),return_index=True,return_inverse=True)
        xy = uv.reshape(-1,2)[first]*scale
        atlas.add_uv_mesh(xy.astype('f4'),iv.reshape(-1,3).astype('u4'),ids[:,None].astype('u4'))
        n += a['count']
    atlas.generate(pack_options=opts)
    dims = np.array([atlas.width,atlas.height])
    print('Packing',dims,n,atlas.chart_count,atlas.utilization,flush=True)
    assert atlas.atlas_count==1 and n==atlas.chart_count
    for index,a in enumerate(maps):
        ids = coarse_ids(a)
        t,uv = a['far'] or a['near']
        _,f,st = atlas[index]
        st = st[f].astype(float)*dims
        for i in range(a['count']):
            sel = ids==i
            x = uv[sel].reshape(-1,2)
            y = st[sel].reshape(-1,2)
            # Fit one uniform similarity instead of stretching one axis
            # to round the bounds of small pieces to whole pixels.
            X,Y = x.mean(0),y.mean(0)
            L,S,R = np.linalg.svd((x-X).T@(y-Y))
            mat = L@R * (S.sum()/np.sum((x-X)**2))
            err = norm((x-X)@mat+Y-y).max()
            assert np.linalg.det(mat)>0 and err<2, (index,i,err,mat)
            def transform(p):
                return ((p-X)@mat+Y+(dims.max()-dims)*.5+16)/(dims.max()+32)
            uv[sel] = transform(x).reshape(-1,3,2)
            if a['far'] is not None:
                take = a['islands']==i
                a['near'][1][take] = transform(a['near'][1][take])


def check_layout(maps):
    # A positive determinant alone cannot detect two separate interior
    # surfaces occupying the same place. Audit the actual 32-bit UVs.
    for level in ('near','far'):
        st = np.concatenate([(a[level] or a['near'])[1] for a in maps])
        st[:,:,1] = 1-st[:,:,1]
        st = st.astype('<f4').astype(float)
        a,c,b = st.transpose(1,0,2)  # Godot reverses triangle order as V flips.
        area = cross(b-a,c-a)*.5
        assert area.min()>0, 'folded triangle'
        outline = shapely.union_all(shapely.polygons(st))
        assert abs(area.sum()-outline.area)<1.e-10, 'overlapping triangles'
        pieces = shapely.get_parts(outline)
        assert len(pieces)==sum(item['count'] for item in maps)
        _,dist = shapely.STRtree(pieces).query_nearest(pieces,exclusive=True,return_distance=True)
        gap = dist.min()*4096
        margin = min(st.min(),1-st.max())*4096
        print(f'{level}: {len(pieces)} islands, {gap:.1f}px gap, {margin:.1f}px border at 4K',flush=True)
        assert gap>=16 and margin>=8, 'insufficient padding'


def write(name, maps):
    # Reuse the original vertex for its first UV and split only where a
    # chart boundary needs a second coordinate. Store Godot winding and V.
    counts = {(k,i):len(v) for k,i,_,v,_ in surfaces(ROOT/f'art/chars/{name}.glb')}
    patches = read_patches(name)
    with (GAME/(name+'.uv.gz')).open('wb') as out, gzip.GzipFile(
            filename='', mode='wb', fileobj=out, mtime=0) as stream:
        stream.write(struct.pack('<i',len(maps)))
        for a in maps:
            k,i = a['key'],a['surface']
            n = counts[k,i]
            levels = [a['near']]
            if a['far'] is not None:
                n += len(patches[k][0])
                levels.append(a['far'])
            src = np.concatenate([t[:,[0,2,1]].ravel() for t,_ in levels])
            st = np.concatenate([u[:,[0,2,1]].reshape(-1,2) for _,u in levels])
            st[:,1] = 1-st[:,1]
            st = np.ascontiguousarray(st,dtype='<f4')
            assert src.min()>=0 and src.max()<n and st.min()>0 and st.max()<1
            # Validate the actual rounded coordinates for both LODs.
            u,v,w = st.astype(float).reshape(-1,3,2).transpose(1,0,2)
            assert (cross(v-u,w-u)>0).all(), (k,i)
            keys = np.column_stack((src,st.view('<i4')))
            _,first,inv = np.unique(keys,axis=0,return_index=True,return_inverse=True)
            dest = src[first]
            split = np.r_[False,dest[1:]==dest[:-1]]
            extra = dest[split]
            dest[split] = np.arange(n,n+len(extra))
            coords = np.zeros((n+len(extra),2),'<f4')
            coords[dest] = st[first]
            mapped = dest[inv.ravel()]
            assert np.array_equal(np.r_[np.arange(n),extra][mapped],src)
            near = a['near'][0].size
            stream.write(bytes([len(k)])+k.encode('ascii'))
            stream.write(struct.pack('<5i',i,n,len(extra),near,len(src)-near))
            stream.write(extra.astype('<i4').tobytes())
            stream.write(coords.tobytes())
            stream.write(mapped.astype('<i4').tobytes())


if __name__ == '__main__':
    for name in ('player','player_f'):
        maps = make_charts(name)
        pack(maps)
        check_layout(maps)
        write(name,maps)
