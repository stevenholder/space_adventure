"""Bake the playable Colonists' base colour on the shared paint UVs.

Run after colonist_uv.py. The palette stays in the client. All masks use
bind-space millimetres, including across the neck, arm and ankle boundaries.
"""
import gzip
import struct
import zlib

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import lsqr
from scipy.ndimage import distance_transform_edt

from colonist_sculpt import read_glb, unit
from colonist_uv import ROOT, GAME, surfaces

SIZE = 2048
PRESETS = {'B': ('player', .08), 'C': ('player_f', .49), 'D': ('player', .60)}


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def bell(x, width):
    return np.exp(-np.square(x / width))


def colour(frame, pos, bones):
    # Display values at the neutral skin swatch. Keep the undertone shifts
    # small so all eight user-selected multipliers work with every build.
    base = {'B': (231, 197, 171), 'C': (235, 203, 184), 'D': (230, 199, 176)}
    rgb = np.tile(np.array(base[frame], dtype=float), (len(pos), 1))
    x, y, z = pos.T
    a = abs(x)
    female = frame == 'C'

    def add(weight, delta):
        rgb[:] += weight[:, None]*delta

    # Broad regions only. There is no baked light, grain or pore pass.
    add(.5*np.sin(.031*x+.025*y)*np.cos(.042*z)+.5*np.cos(.062*y-.028*z), (2, 2.6, 2.8))
    add(bell(y-1450, 95)*bell(a-90, 148), (1, -3, -4))
    add(bell(y-1490, 85)*bell(x, 81)*smooth(-75, 30, z), (-5, -6, -5))
    add(bell(y-1510, 45)*bell(x, 80)*smooth(-80, -120, z), (1, 1, 2))

    # Keep the ears and jaw continuous with the neck. The masks target
    # the same landmarks as the sculpt without painting rims or creases.
    face = smooth(1522, 1570, y)*smooth(-75, -129, z)*smooth(91, 58, a)
    add(face*bell(y-1688, 34), (3, 2, -1))
    add(face*bell(y-1649, 15)*bell(a-30, 23), (-13, -15, -12))
    add(face*bell(y-1635, 11)*bell(a-29, 21), (-5, -6, 0))
    # Soft tint at the lid margins, with the upper rim more prominent.
    broad = frame == 'D'
    u = (a-32.6-.85*female+.4*broad)/(15.6-1.2*broad)
    aperture = np.clip(1-u*u, 0, 1)
    top = 1649.2+1.2*female-.6*broad+4.15*aperture+(1.64-.56*female-broad)*u
    low = 1647.8+.65*female-.33*broad-4.32*aperture+(.9-broad)*u
    lids = face*smooth(1.12, .78, abs(u))
    add(lids*bell(y-top, 1.72), (-32,-38,-34))
    add(lids*bell(y-low, 1.85), (-3,-15,-12))
    cheek = bell(y-1621-.27*(a-41), 19)*bell(a-42, 24)
    add(face*cheek, (7, -13 if female else -10, -8))
    add(face*bell(a, 15)*bell(y-1611-4*female, 18), (6, -12, -9))
    ear = smooth(60, 76, a)*bell(z+44, 31)*bell(y-1631, 39)
    add(ear, (6, -19, -14))
    add(face*bell(y-1560, 28)*bell(a-14, 43), (-3, -2, 2))
    # Follow the sculpt's centre dip, upper peaks and tucked corners.
    # Use separate washes for the two lips without drawing an outline.
    end = 26.9-3.55*female
    u = a/end
    corners = smooth(.46, 1, u)
    mouth = (1580.9+4.14*female+.55*bell(a-8, 6)-.48*bell(a, 5)
             +(.86+.44*female-.78*(frame=='D')+.46*np.sign(x))*corners)
    h = y-mouth
    upper = 6.5+.6*female+1.56*bell(a-7, 4.6)-.6*bell(a, 4)-5.1*u*u
    lower = 9.1+.8*female-7.45*u*u
    lip = (face*smooth(1.06, .62, u)*smooth(upper+2.45, upper-2.4, h)
           *smooth(lower+2.45, lower-2.6, -h))
    add(lip, {'B':(-19,-46,-31), 'C':(-18,-54,-38), 'D':(-18,-44,-30)}[frame])
    add(lip*smooth(-2.3, 2.5, h), (-8,-6,-4))
    add(lip*bell(h+4, 3.8)*bell(a, 17), (6,4,5))
    add(lip*bell(h, 2.15), (-8,-7,-6))

    def joint(name, widths):
        return np.exp(-np.sum(((np.column_stack([a,y,z])-bones[name+'_r'])/widths)**2, axis=1))

    add(joint('lowerarm', (59, 49, 58)), (2, -11, -10))
    add(joint('calf', (65, 61, 67)), (2, -10, -9))
    add(joint('foot', (58, 40, 65)), (0, -6, -6))
    add(bell(y-25, 24)*smooth(-96, -159, z), (6, -6, -4))
    add(smooth(29, 2, y), (8, 5, 6))

    # Dorsal surface, knuckles and palms in mirrored hand-local frames.
    wrist = bones['hand_r']
    axis = unit(bones['middle_01_r']-wrist)
    back = unit(np.cross(bones['pinky_01_r']-bones['index_01_r'], axis))
    across = unit(np.cross(axis, back))
    p = (np.column_stack([a, y, z])-wrist)/(.87 if female else 1.)
    u, v, w = p@across, p@axis, p@back
    hand = smooth(-53, 21, v)*smooth(120, 78, abs(u))*smooth(105, 71, abs(w))
    palm = smooth(3, -18, w + .31*np.maximum(0, v-111) + .60*np.maximum(0, -u-25))
    add(hand*(1-palm), (-3, -5, -5))
    add(hand*palm, (10, 4, 6))
    add(hand*palm*bell(v-63, 36)*bell(abs(u)-24, 18), (4, -10, -8))
    add(hand*bell(v-109+.17*u, 16), (5, -12, -10))
    add(hand*smooth(139, 171, v-.20*abs(u)), (6, -9, -8))
    add(hand*bell(u+68, 21)*bell(v-91, 25), (5, -10, -9))
    return np.clip(rgb, 0, 255)


def patches(frame):
    name, mass = PRESETS[frame]
    with gzip.open(GAME/(name+'.sculpt.gz'), 'rb') as stream:
        def patch(head):
            count, n, nt = struct.unpack('<3i', stream.read(12))
            lean, heavy = np.frombuffer(stream.read(24*n), '<f4').reshape(2, n, 3)
            stream.seek((24+8*head)*n+4*nt, 1)
            return count, (lean*(1-mass)+heavy*mass)*1000
        head, arms = patch(True), patch(False)
        if frame == 'D':
            for _ in range(2):
                _, n, nt = struct.unpack('<3i', stream.read(12))
                stream.seek(34*n+4*nt, 1)
            head = patch(True)
        return {'head': head, 'arms': arms}


def geometry(frame):
    name, _ = PRESETS[frame]
    path = ROOT/f'art/chars/{name}.glb'
    src = {(k, i): (mat, v) for k,i,mat,v,_ in surfaces(path)}
    sculpt = patches(frame)
    with gzip.open(GAME/(name+'.uv.gz'), 'rb') as stream:
        def ints(n):
            return np.frombuffer(stream.read(4*n), '<i4')
        for _ in range(ints(1)[0]):
            k = stream.read(stream.read(1)[0]).decode()
            i,n,m,j,h = ints(5)
            extra = ints(m)
            uv = np.frombuffer(stream.read(8*(n+m)), '<f4').reshape(-1, 2)
            near = ints(j).reshape(-1, 3)
            far = ints(h).reshape(-1, 3)
            mat, v = src[k, i]
            if mat not in ('skin','boot'):
                continue
            if k in sculpt:
                count, pos = sculpt[k]
                assert count == len(v)
                v = np.vstack((v, pos))
            assert len(v) == n
            yield k, mat, np.vstack((v,v[extra])), uv.astype(float), near, far


def raster(xy, positions):
    # Bin by bounding-box size to keep the raster working set bounded.
    low = np.ceil(xy.min(1)-.5).astype(int)
    span = np.floor(xy.max(1)-.5).astype(int)+1-low
    counts = np.prod(span, axis=1)
    order = np.flatnonzero(counts)
    bins = counts[order].cumsum()//180000
    for ids in np.split(order, np.flatnonzero(np.diff(bins))+1):
        if not len(ids):
            continue
        count = counts[ids]
        i = np.repeat(ids, count)
        slot = np.arange(len(i))-np.repeat(count.cumsum()-count, count)
        x = low[i,0]+slot%span[i,0]
        y = low[i,1]+slot//span[i,0]
        a,b,c = xy[i].transpose(1,0,2)
        def cross(p,q):
            return p[:,0]*q[:,1]-p[:,1]*q[:,0]
        d = np.column_stack((x,y))+.5-a
        det = cross(b-a,c-a)
        v,w = cross(d,c-a)/det, cross(b-a,d)/det
        use = (v>=0)&(w>=0)&(v+w<=1)
        bary = np.column_stack([1-v-w,v,w])[use]
        yield y[use], x[use], np.einsum('ij,ijk->ik',bary,positions[i[use]])


def seam_points(v, uv, tri):
    # Match cut edges by position, even when a vertex has several UV copies.
    _, ids = np.unique(np.round(v, 3), axis=0, return_inverse=True)
    corners = ids.ravel()[tri]
    edge = np.stack([corners, np.roll(corners, -1, axis=1)], 2).reshape(-1, 2)
    st = uv[tri]
    coords = np.stack([st, np.roll(st, -1, axis=1)], 2).reshape(-1, 2, 2)
    reverse = edge[:,0] > edge[:,1]
    coords[reverse] = coords[reverse, ::-1]
    _, keys, count = np.unique(np.sort(edge, axis=1), axis=0, return_inverse=True, return_counts=True)
    pairs = np.argsort(keys.ravel())[np.repeat(count==2, count)].reshape(-1, 2)
    sides = coords[pairs]
    sides = sides[(sides[:,0] != sides[:,1]).any((1,2))]
    span = np.linalg.norm(sides[:,:,1]-sides[:,:,0], axis=2).max(1)
    n = np.maximum(3, np.ceil(3*SIZE*span).astype(int)+1)
    t = (np.arange(n.sum())-np.repeat(n.cumsum()-n,n))/np.repeat(n-1,n)
    edges = np.repeat(sides,n,axis=0)
    return edges[:,:,0]+t[:,None,None]*(edges[:,:,1]-edges[:,:,0])


def stitch(tex, points):
    # Solve for the smallest changes to border texels that bring the
    # bilinear samples on both sides together. Include the first mip to
    # reduce colour drift when the camera moves away.
    def weights(step):
        xy = points*(SIZE//step)-.5
        x,y = np.floor(xy).astype(int).transpose(2,0,1)
        u,v = (xy-np.floor(xy)).transpose(2,0,1)
        offset = np.array([0,1,SIZE,SIZE+1])
        idx = (x+y*SIZE)[:,:,None]+offset
        idx = idx*step
        w = np.stack([(1-u)*(1-v),u*(1-v),(1-u)*v,u*v],axis=2)
        w[:,1] *= -1
        if step==2:
            idx = idx[:,:,:,None]+offset
            w = np.repeat(w/4,4,axis=2)
        return idx.reshape(len(points),-1), w.reshape(len(points),-1)

    data = tex.reshape(-1,3)
    terms = [weights(1), weights(2)]
    active = np.zeros(len(points), bool)
    for idx, w in terms:
        diff = np.einsum('ij,ijk->ik',w,data[idx])
        active |= np.max(np.abs(diff),axis=1)>1.1
    if not active.any():
        return
    # Include neighbours sharing a texel with the samples being corrected.
    touched = np.zeros(len(data),bool)
    for idx,_ in terms:
        touched[idx[active]] = True
    active |= touched[terms[0][0]].any(1)
    pixels = np.unique(np.concatenate([idx[active].ravel() for idx,_ in terms]))
    matrices = []
    for (idx,w),scale in zip(terms, (1.,.36)):
        row = np.repeat(np.arange(active.sum()),idx.shape[1])
        col = np.searchsorted(pixels,idx[active].ravel())
        matrices.append(sp.csr_matrix((scale*w[active].ravel(),(row,col)),
                                      shape=(active.sum(),len(pixels))))
    A = sp.vstack(matrices,format='csr')
    old = data[pixels].astype(float)
    correction = np.column_stack([lsqr(A,-A@ch,damp=.16,iter_lim=60)[0] for ch in old.T])
    data[pixels] = np.rint(np.clip(old+correction,0,255))


def png(path, data):
    def chunk(key, payload):
        return (struct.pack('>I',len(payload))+key+payload+
                struct.pack('>I',zlib.crc32(key+payload)))
    height, width, channels = data.shape
    assert data.dtype == np.uint8 and channels in (3, 4)
    hdr = struct.pack('>IIBBBBB',width,height,8,6 if channels == 4 else 2,0,0,0)
    rows = b''.join(b'\0'+row.tobytes() for row in data)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',hdr)+chunk(b'IDAT',zlib.compress(rows, 8))+chunk(b'IEND',b''))


def bake(frame):
    name, _ = PRESETS[frame]
    _, names, bind = read_glb(ROOT/f'art/chars/{name}.glb')
    bones = dict(zip(names, bind[:,:3,3]*1000))
    tex = np.zeros((SIZE,SIZE,3), 'u1')
    cuts = []
    for k, mat, v, uv, near, _ in geometry(frame):
        cuts.append(seam_points(v,uv,near))
        for y, x, points in raster(uv[near]*SIZE, v[near]):
            tex[y,x] = np.rint(colour(frame, points, bones))
    # Dilation fills the entire gutter with neighbouring skin, so shrinking
    # the texture never brings in black or a garment's colour.
    empty = tex[:,:,0]==0
    sy,sx = distance_transform_edt(empty, return_distances=False, return_indices=True)
    tex[empty] = tex[sy[empty],sx[empty]]
    stitch(tex,np.concatenate(cuts))
    path = ROOT/f'client/CharacterSkin/colonist_{frame.lower()}_base.png'
    path.parent.mkdir(exist_ok=True)
    png(path, tex)
    print(frame, path, np.count_nonzero(~empty), 'skin texels', flush=True)


if __name__ == '__main__':
    for frame in PRESETS:
        bake(frame)
