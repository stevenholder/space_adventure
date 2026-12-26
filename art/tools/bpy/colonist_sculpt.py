"""Bake skin relief for the playable Colonist meshes in their Y-up bind pose.
Use with Blender's Python or CPython with numpy. Inputs remain unmodified.
"""
import json
from pathlib import Path
import struct
import numpy as np

def read_glb(path):
    data=Path(path).read_bytes()
    size=struct.unpack_from('<I',data,12)[0]
    gltf=json.loads(data[20:20+size])
    def attr(index):
        a=gltf['accessors'][index]
        b=gltf['bufferViews'][a['bufferView']]
        start=28+size+b.get('byteOffset',0)+a.get('byteOffset',0)
        dt={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        assert not a.get('normalized')
        width={'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16,'SCALAR':1}[a['type']]
        size1=np.dtype(dt).itemsize
        return np.ndarray((a['count'],width),dt,data,start,(b.get('byteStride',width*size1),size1)).copy()
    parts={}
    for m in gltf['meshes']:
        for p in m['primitives']:
            if m['name'] not in ('head','arms'): continue
            key=(m['name'],gltf['materials'][p['material']]['name'])
            if key[1] not in ('skin','eye','brow'): continue
            parts[key]=({k:attr(i) for k,i in p['attributes'].items()},attr(p['indices']).reshape(-1,3).astype(int))
    sk=gltf['skins'][0]
    return parts,[gltf['nodes'][i]['name'] for i in sk['joints']],np.linalg.inv(attr(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1))


def unit(v):
    return v / np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-10)

def normal(v,f):
    a,b,c=v[f].transpose(1,0,2)
    n=unit(np.cross(b-a,c-a))
    out=np.zeros_like(v)
    for i in range(3):
        p,q,r=(v[f[:,(i+j)%3]] for j in range(3))
        angle=np.arccos(np.clip((unit(q-p)*unit(r-p)).sum(1),-1,1))
        np.add.at(out,f[:,i],n*angle[:,None])
    return unit(out)

def fade(x,lo,hi):
    u=np.clip((x-lo)/(hi-lo),0.,1.)
    return u*u*(3-2*u)

def g(x,w):
    return np.exp(-(x/w)**2)

def mask(v,head):
    x,y,z=v.T
    return (fade(y,1518,1538)*fade(y,1710,1682)*fade(z,-4,-46) if head else
            fade(abs(x),398,441)*fade(y,1126,1088))

def refine(v,f,attr,head,step,tip_ids,edge_history=None):
    # Conforming subdivision. Split a shared edge exactly once, then split
    # triangles in 1, 2, 3 or 4 according to the active edges. Leave the
    # original neck, scalp and sleeve boundaries entirely alone.
    t=np.stack([f,np.roll(f,-1,axis=1)],axis=2).reshape(-1,2)
    e,ix,count=np.unique(np.sort(t,axis=1),axis=0,return_inverse=True,return_counts=True)
    ix=ix.reshape(-1)
    i,j=e.T
    m=(v[i]+v[j])/2
    x,y,z=m.T
    dist=np.linalg.norm(v[i]-v[j],axis=1)
    x=abs(x)
    amount=mask(m,head)
    if head:
        focus=((x<49)&(y>1635)&(y<1661)&(z<-116))|((x<34)&(y>1565)&(y<1622)&(z<-125))|((x>65)&(y>1580)&(y<1660))
        limit=np.where(focus & (z < -115),1.62,np.where(focus,3.3,6.65))
        pinna=(x>64)&(z>-65)&(z<-24)&(y>1596)&(y<1664)
        nose=(x<21)&(z<-143)&(y>1599)&(y<1623)
        limit=np.where(pinna,1.49,np.where(nose,1.14,limit))
        if step>=3:
            amount=amount*(pinna|nose)
    else:
        # Concentrate resolution on the nail plates and distal pads.
        tip=np.maximum(attr[i][:,tip_ids].sum(1),attr[j][:,tip_ids].sum(1))
        limit=np.where(tip>.58,1.38,np.where(z < -202,3.32,5.25))
    used=(amount>.001)&(count==2)&(dist>limit)
    if not any(used): return v,f,attr
    if edge_history is not None:
        # The paint UV bake replays these splits to keep the same cuts at both LODs.
        edge_history.append(e[used])
    opp=np.roll(f,-2,axis=1).ravel()
    extra=np.zeros_like(m)
    np.add.at(extra,ix,v[opp])
    # Loop masks with a volume-preserving bias on the sparse first cage.
    w=(.70 if head else .74) if step==0 else .92
    mid=m+(extra-2*m)*(.125*w*amount)[:,None]
    avg=np.zeros_like(v)
    adj=np.bincount(e.ravel(),minlength=len(v))
    np.add.at(avg,i,v[j]);np.add.at(avg,j,v[i])
    beta=np.where(adj==3,9/16,3/8)
    strength=mask(v,head)*w*beta
    strength[np.unique(e[count!=2])]=0
    strength*=np.bincount(e[used].ravel(),minlength=len(v))/np.maximum(adj,1)
    smooth=v+(avg/np.maximum(adj,1)[:,None]-v)*strength[:,None]
    a=np.full(len(e),-1)
    a[used]=np.arange(used.sum())+len(v)
    edges=a[ix].reshape(-1,3)
    bits=(edges>=0)@[1,2,4]
    result=[f[bits==0]]
    for k in range(3):
        for second in (False,True):
            select=bits==((1<<k) if not second else (1<<k)+(1<<((k+1)%3)))
            p,q,r=np.roll(f[select],-k,axis=1).T
            ab,bc,ca=np.roll(edges[select],-k,axis=1).T
            if not second:
                result.extend([np.c_[p,ab,r],np.c_[ab,q,r]])
            else:
                result.append(np.c_[ab,q,bc])
                # Take the shorter diagonal on the remaining quad.
                s=np.linalg.norm(v[q]-v[r],axis=1)<np.linalg.norm(v[p]-v[q],axis=1)
                result.extend([np.c_[p[s],ab[s],r[s]],np.c_[ab[s],bc[s],r[s]],
                               np.c_[p[~s],ab[~s],bc[~s]],np.c_[p[~s],bc[~s],r[~s]]])
    p,q,r=f[bits==7].T
    ab,bc,ca=edges[bits==7].T
    result.extend([np.c_[p,ab,ca],np.c_[q,bc,ab],np.c_[r,ca,bc],np.c_[ab,bc,ca]])
    return np.vstack([smooth,mid[used]]),np.concatenate(result),np.vstack([attr,(attr[i[used]]+attr[j[used]])*.5])


def ear_shape(x,y,z,frame):
    # Work along the slanted ear surface, with u toward the back of the
    # skull. The cartilage folds run along this plane on both sides.
    female=frame=='C'
    broad=frame=='D'
    u=.84*(z+45)+.543*(x-76)-1.15*female
    h=(y-1631+2.2*female)/(1-.024*female)
    p=.84*(x-76)-.543*(z+45)
    keep=fade(x,62,70)*fade(abs(h),36,27)*fade(abs(u),19,14)*fade(p,-12,-5.1)
    # Separate the upper return of the ear from the scalp behind it.
    keep*=1-fade(h,17,27)*fade(x,78,72)
    ids=keep>0
    u,h=u[ids],h[ids]
    def ridge(points,radius):
        # Interpolate a smooth cartilage centre line, then measure the
        # distance to its finite segments so both ends feather naturally.
        path=np.array([points[0],*points,points[-1]],float)
        a,b,c,d=[path[i:i+len(points)-1] for i in range(4)]
        t=np.arange(5)[:,None,None]/5.
        curve=b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*b-3*c+d-a)))
        curve=np.vstack([curve.transpose(1,0,2).reshape(-1,2),points[-1]])
        sq=np.full_like(u,1e6)
        for (x0,y0),(dx,dy) in zip(curve[:-1],np.diff(curve,axis=0)):
            off=np.clip(((u-x0)*dx+(h-y0)*dy)/(dx*dx+dy*dy),0,1)
            sq=np.minimum(sq,(u-x0-dx*off)**2+(h-y0-dy*off)**2)
        return np.exp(-sq/radius**2)
    # Helix and the channel between the outer roll and the Y of the
    # antihelix. Both taper out where the soft lobule begins.
    rim=ridge([(-2,5),(-8,9),(-10,17),(-6,23),(1,25.5),(8,23),(11.8,15),
               (11.5,5),(9,-4),(4,-12),(-1,-17)],2.82)*fade(h,-22,-9)
    channel=ridge([(-6,15),(-4,20),(2,22),(7,18),(8,10),(7,1),(4,-6),(.5,-12)],2.26)*fade(h,-15,-6)
    stem=ridge([(-4,-9),(.5,-6),(4,0),(4.4,7),(2.6,13),(-.7,18)],2.42)*fade(h,-14,-6)
    fork=ridge([(4.25,7),(.25,10.5),(-4.7,11.3)],1.99)
    bowl=g(u+.7,5.0)*g(h-1,7.3)
    tragus=g(u+9.5,3.0)*g(h+1.4,4.5)
    notch=g(u+7.5,2.35)*g(h+7.75,2.8)
    lobe=g(u+6,7)*g(h+20,6.8)
    fold=(2.21*rim-1.54*channel+1.83*stem+1.83*fork-.82*bowl+
          2.23*tragus-.97*notch+(.88+.8*broad)*lobe)
    fold-=.62*g(u+12.5,2.45)*g(h+3,9.5)
    fold+=1.15*g(u+4.8,2.85)*g(h+9.9,3.33)
    # Vary projection, lobe attachment and sweep by frame. The root fades
    # into the temple and the rear wall follows the rotation of the rim.
    lift=fade(u,-13,6)*(.2-2.51*female+1.12*broad)
    sweep=(.089*(h+3)+1.31*broad-.61*female)*fade(u,-13,4)
    dy=-(1.09-1.57*female+1.25*broad)*lobe+(.55-2.16*female+.48*broad)*fade(h,7,23)
    delta=np.zeros((len(x),3))
    delta[ids]=np.c_[.84*fold+lift,dy,-.543*fold+sweep]*keep[ids,None]
    return delta.T


def facial_planes(v,n,frame,heavy):
    # All measurements in millimetres on the rest meshes. Negative Z is anterior.
    female=frame=='C'
    broad=frame=='D'
    x,y,z=v.T
    x=np.abs(x)
    side=np.sign(v[:,0])
    front=fade(-z,97,137)*mask(v,True)
    male=1-int(female)
    def spot(cx,cy,wx,wy):
        return g(x-cx,wx)*g(y-cy,wy)
    # Follow the malar ridge from the cheek pad toward the temple. Keep
    # the break below it oblique, with a softer transition as mass rises.
    outer=fade(-z,39,94)*fade(y,1520,1548)*fade(x,16,56)
    malar=fade(-z,64,129)*fade(y,1530,1550)
    crest=1621+(.34 if not broad else .20)*(x-39)-5*broad+1.8*female
    ridge=g(y-crest,15+5*female+7*broad)
    hollow=g(y-crest+25,18+6*broad)*g(x-47,20)
    jaw=spot(54,1571,19,23)
    jowl=spot(33,1572,22,22)
    width=outer*((3.65-.7*female-.6*broad)*ridge*g(x-60,21)
                 +(-2.32+2.26*female+3.94*broad+heavy*3.15)*hollow
                 +(3.45-5.6*female+1.3*broad+heavy*3.)*jaw+heavy*3.5*jowl)
    depth=malar*((3.55-.6*broad-.48*female)*ridge*g(x-41,23)
                 +(-1.23+2.22*female+2.95*broad+heavy*5.1)*hollow
                 +(.68+1.68*female+1.4*broad)*spot(32,1611,18,23))
    # Independent jaw, chin and midface silhouettes on a shared neck seam.
    depth+=front*(heavy*(3.35+male)*jowl+spot(0,1551+4*female,22,13)*(3.1+3.4*male-3*broad))
    depth+=front*((1.7+1.05*broad-.9*female)*spot(15,1556,14,12)-.7*male*spot(0,1554,4,5))
    width+=fade(-z,73,128)*fade(x,0,30)*spot(33,1559,25,24)*(3.3-7.4*female+2.1*broad)
    contour=depth
    depth=-1.45*spot(1,1563+4*female,16,4.8)
    # Reshape the aperture around the existing corners. Keep the inner
    # canthus low and let the upper lid fall over the top of the iris.
    u=(x-31.55)/12.0
    arch=np.clip(1-u*u,0,1)
    top=1648.55+1.54*female+4.22*arch+1.43*u
    low=1648.25+.88*female-4.24*arch+.84*u
    edge=fade(abs(u),1.26,.63)
    field=fade(-z,95,121)*fade(abs(u),2.65,1.02)*fade(abs(y-1649),21,6)
    spread=(3.63-.26*female-1.24*broad)*np.tanh(u*1.55)+1.12+.8*female-.4*broad
    dx=field*spread
    tilt=(.49-.57*female-1.03*broad)*u+.16*side-.14
    # A broad upper sweep with its peak nasal to the iris, and a lower
    # lid whose low point falls on the other side. D has more hooding.
    upper=(.51+.29*female+.5*broad+.18*heavy)*g(y-top,4.5)
    dy=field*(tilt-.033*(y-1649)-upper+.42*g(u+.29,.41)*g(y-top,3.7)
              +(.16-.44*female-.48*broad)*g(y-low,4)*g(u+.3,.61)
              +.76*g(u+.91,.26)*g(y-low,3.)+.32*g(u-.73,.32)
              -.54*g(u-.13,.56)*g(y-low,3.3))
    # Upper tarsal plane, lower rim and lid-to-cheek transition. Restrict
    # the groove to the upper socket so there is no line across the bridge.
    depth+=(4.18-1.54*female)*spot(23,1662,21,7.6)+1.85*spot(43,1665,14,7.6)
    depth-=2.3*spot(27,1657,18,4.7)
    fold=y-top-4.6+.96*broad-.56*female+.48*u
    upper_rim=y-top-1.35
    lower_rim=y-low+1.78
    depth+=edge*(2.11*g(upper_rim,2.04)-(1.78+.66*female)*g(fold,1.34)
                 +(1.1+.9*broad)*g(fold-2.45,2.6)+1.1*g(lower_rim,2.39)
                 -(.66+.27*broad)*g(lower_rim+3.56,2.27))
    depth+=.75*spot(42,1652,5,3)-1.28*spot(21,1641,8,6)
    depth+=broad*.83*g(lower_rim+6,3.16)*g(u-.04,.88)
    depth+=(.89+.46*heavy)*spot(39,1635,16,7)
    depth-=1.64*spot(48,1650,7,6)
    depth-=1.1*g(x-23+.76*(y-1638),6.8)*g(y-1637,7)
    # Bridge and tip cartilage, lateral alar wings, nostril sill and columella.
    h=1605.1+5.6*female
    bridge=6.3-.55*female+1.9*broad
    depth+=(6.6-5.35*female-2.0*broad)*g(y-1629,20)*g(x,bridge)
    depth-=1.42*spot(bridge+3,1630,4.8,14)
    t=y-h
    tip=spot(0,h+5.3,8.45+1.35*broad-.28*female,8.35)
    depth+=tip*(5.95-2.62*female-1.98*broad)
    depth+=.61*(spot(3.25,h+4.15,3.6,5.25)+spot(-3.25,h+4.15,3.6,5.25))
    depth-=1.07*g(x-9.3+.11*t,3.25)*g(t-6.1,6.18)
    wing=spot(13.8,h+3.45,4.8,5.28)
    depth+=(3.85+1.03*female+.25*broad)*wing
    depth-=2.16*g(x-18.2+.11*t,2.05)*g(t-3.2,5.15)
    depth-=.94*g(t-8+.27*(x-13),2.42)*g(x-14,4.8)
    dx+=front*fade(x,0,12)*spot(13,h+5,10,14)*(1.72*broad-1.13*female-.32)
    dy+=front*((-.96+1.21*female+.92*broad)*spot(0,h+4,14,17)
               -(.53+.24*broad)*wing-.25*spot(0,h-1,3.6,4))
    dy-=front*(.46+1.19*female)*spot(8.6,h+3.45,4.04,3.21)
    # Recess the nostrils up and back along an oblique axis. Let the
    # projection of the tip shelter the inner end of each opening.
    along=.81*(-z-156.6+3.7*female)+.585*(t+.5)+.48*(x-9)
    aperture=g(x-9.38,3.3-.22*female+.14*broad)*g(along,2.75)*fade(-z,145-3*female,151-3*female)
    sill=spot(9.8,h-3.45,4.58,1.88)
    depth+=1.9*spot(0,h-1,3.64,4.17)-2.43*aperture+1.07*sill
    dy+=front*((2.48-.61*female)*aperture+.44*spot(8.4,h+.78,4.13,4.66)-.31*sill)
    # The rim turns sharply inward under the tip and rolls gently into
    # the sill. Taper the opening toward the tip in the oblique plane.
    u=(x-9.22+.28*along)/(4.37-.18*female+.23*broad)
    w=(along-.30)/(3.98+.21*female)
    radius=np.hypot(u*(1+.20*np.clip(w,-1,1)),w)
    upper=fade(w,-.85,.45)
    lip=(.50+.55*upper+.37*fade(u,.1,.95))*g(radius-1.06,.31)
    hollow=(2.04-.27*female+.10*broad)*fade(radius,.93,.48)
    # Carry the outer wing down around the opening, ending in the small
    # crease where the wing meets the upper lip.
    base=g(x-14,5.25)
    roll=base*(.83*g(t+2.42-.25*(x-13),2.36)-.21*g(t+5.21-.35*(x-13),1.62))
    local=fade(abs(t),9,6)*fade(-z,142-3*female,149-3*female)*fade(x,22,17)
    relief=(lip-hollow)*local
    depth+=.585*relief+local*(roll+.86*g(x,3.3)*g(t+2,3.1))
    dy-=front*(.81*relief+local*(.32*roll+.68*g(x,3.5)*g(t+2,3.6)))
    # Relax the upturn at the corners. The centre of the upper lip dips
    # between the two peaks. Give the lower lip two broad, shallow lobes.
    seam=1578.7+4.7*female+.166*x+.0025*x*x
    t=y-seam
    mouth=fade(x,39,22)*fade(-z,111,139)
    corners=fade(x,3,26)
    bow=.42*g(x-8,6.9)-.18*g(x,5)
    target=1580.9+4.14*female+bow+(.92+.44*female)*corners+.49*side*corners
    dy+=mouth*((target-seam)*g(t,18)-1.24*np.tanh(t/1.45)*g(t,6.2))
    dx+=mouth*(.055-.028*female+.022*broad)*x*g(t,13)
    dy+=mouth*((.41+.67*female)*np.tanh(t/4.8)+.19*side*g(x-23,7)-.86*broad*corners)*g(t,11)
    radius=fade(x,26,10)
    lip=1580.4+3.9*female
    height=4.85+.46*female+.75*g(x-7,4.8)
    depth+=(.88*spot(5,lip+11,3.6,6)-.78*spot(0,lip+12,4,6))
    depth+=radius*((3.28+1.38*female)*g(t-height,3.85)
                   +(4.02+1.06*female+.48*g(x-6,6))*g(t+5.35,4.6)
                   -.82*g(t,1.38)-.92*g(t-height-3.7,1.65))
    depth+=1.30*g(t+1.8,6.1)*g(x-17,8)
    depth-=2.31*g(t-.4,3.85)*g(x-25,5.25)
    depth-=1.05*g(t+11.75,3.9)*g(x,16)
    depth-=2.31*spot(0,lip+4,34,19)
    # Give the central upper lip a shallow dip and carry both lip
    # borders into the corners without changing the mouth span.
    end=26.9-3.55*female
    u=x/end
    band=fade(abs(t),12,8)*fade(u,1.24,1.07)*fade(-z,122,137)
    dip=-(.42-.21*female)*g(x,5.3)+.15*g(x-8,5.6)
    dy+=band*(dip*g(t,4.8)-(.22+.1*broad)*fade(u,.57,1.)*g(t,4.7))
    # Compress the line of contact progressively towards the corners.
    dy-=band*(.075+.092*fade(u,.28,.91))*t*g(t,3.45)
    top=height-2.25*u*u
    bottom=-5.5+3.85*u*u
    border=fade(u,1.04,.54)
    depth+=band*(border*(.51*g(t-top,2.72)-.19*g(t-top-2.82,1.9)
                         +.47*g(t-bottom,2.96)-.22*g(t-bottom+3.81,2.54))
                 +.27*g(x,5.4)*g(t-2.54,2.58))
    # Tuck the lower lip under the upper one at the commissure.
    fold=t-.59*(x-end)+.7
    depth+=band*(.36*g(u-.81,.19)*g(t-1.85,2.48)
                 -.84*g(u-.965,.153)*g(fold,2.16)
                 +.30*g(u-1.035,.15)*g(fold+3.2,2.97))
    # Cheek-to-muzzle transition, shallow toward the commissure.
    crease=x-19.5+.54*(y-h)
    depth+=(.60*g(crease-5.3,5.2)-0.49*g(crease,3.5))*g(y-h+8,16)
    depth=depth*front*fade(y,1681,1665)+contour
    # Slightly more flesh across the jaw on the heavier builds.
    width+=heavy*male*2.15*outer*spot(48,1586,18,35)
    depth+=front*(.54+heavy*male)*spot(19,1566,18,12)
    # Follow the lower border of the mandible up to its angle. Soften
    # the plane change under the cheek as the mass slider moves up.
    edge=y-(1544.8+7*female+.32*(z+136)+.20*(x-23))
    below_lip=fade(y,1565+4*female,1557+4*female)
    jaw_mask=(fade(x,12,32)*fade(-z,54,77)*fade(-z,147,128)
              *fade(y,1525,1543)*fade(y,1593,1575)*fade(x,64,56)
              *np.maximum(below_lip,fade(x,39,50)))
    # Fade the male edits above the skin compressed in deep neck flexion.
    # On the fuller frame this boundary rises toward the back of the jaw.
    blend=1. if female else fade(y,1530,1546)
    if broad:
        blend=fade(y-.5*(z+110),1536,1552)
    strength=blend*jaw_mask*(1-.32*heavy-.21*female)
    turn=g(x-52,9)*g(z+78,16)
    width+=strength*((1.19+.38*turn)*g(edge,10.6)-1.03*g(edge+14,10.7)
                     -(.52+.30*broad)*g(edge-16,13))
    dy+=strength*(.75*g(edge+14,10)-(.59+.31*turn)*g(edge,10))
    # Flatten the front of the chin slightly, rounding into the sides.
    # Keep the lower lip and the neck attachment outside the blend.
    chin=blend*fade(x,35,19)*fade(-z,114,139)*fade(y,1523,1537)*below_lip
    level=y-1551-6*female
    depth+=chin*((.91+.46*broad)*g(x-13,9)*g(level,10)
                 +(.70+.38*female)*g(x,18)*g(level+8,8.5)
                 -(.93-.72*female-.41*broad)*g(x,10)*g(level,5.8))
    width+=chin*fade(x,0,15)*(.83-1.4*female-.35*broad)*g(level+6,11)
    dy-=chin*((.82+.45*broad)*g(x-13,10)+(.20+.70*female)*g(x,10))*g(level+11,10)
    underside=fade(x,36,18)*fade(y,1519,1531)*fade(y,1558,1543)*fade(-z,85,105)
    dy+=blend*underside*(.76+.28*female-.53*broad)*g(z+111,18)
    ear_x,ear_y,ear_z=ear_shape(x,y,z,frame)
    out=v.copy()
    out[:,0]+=side*(width+dx+ear_x)
    out[:,2]+=ear_z-depth
    out[:,1]+=dy+ear_y+front*((-5.9+6.1*female+6.8*broad)*spot(0,1545,30,19))
    return out

def soften_detail(pos,faces,shapes):
    # Relax the smallest edges along the folds while leaving the eyes,
    # mouth, temple and neck untouched. Both mass endpoints share the mask.
    x,y,z=pos.T
    local=np.maximum(fade(abs(x),61,69)*fade(abs(z+45),25,17)*fade(abs(y-1631),36,28),
                     fade(abs(x),23,17)*fade(-z,140,147)*fade(abs(y-1610),19,11))
    edges=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
    i,j=edges[local[edges[:,0]]>0].T
    length=np.linalg.norm(pos[i]-pos[j],axis=1)
    w=1/np.maximum(length,.12)
    w*=local[i]*np.where(abs(x[i])>60,.247,.49)/np.bincount(i,weights=w)[i]
    for v in shapes:
        for _ in range(4):
            np.add.at(v,i,(v[j]-v[i])*w[:,None])

def forehead_z(skin,tri,points):
    # Seat each brow vertex on its own side of the fitted supraorbital ridge.
    f=skin[tri]
    f=f[(f[:,:,2].min(1)<-.094)&(f[:,:,1].max(1)>1.649)&(f[:,:,1].min(1)<1.686)]
    a,b,c=f.transpose(1,0,2)
    u,v=b-a,c-a
    det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    det[np.abs(det)<1.e-14]=np.nan
    z=[]
    for p in points:
        q=p-a
        s=(q[:,0]*v[:,1]-q[:,1]*v[:,0])/det
        t=(q[:,1]*u[:,0]-q[:,0]*u[:,1])/det
        cover=(s>=0)&(t>=0)&(s+t<=1)
        z.append((a[:,2]+s*u[:,2]+t*v[:,2])[cover].min())
    return np.array(z)

def features(parts,heads,tri,frame):
    # The pupil and iris keep their circular rings. Widen the sclera under
    # the outer corners and centre the gaze within the relaxed lids.
    female=frame=='C'
    broad=frame=='D'
    a,f=parts['head','eye']
    v=a['POSITION'].astype(float)*1000
    x,y,z=v.T
    u=abs(x)-(31.58 if female else 30.88)
    side=np.sign(x)
    reach=fade(abs(u),5.6,13.8)
    eye=v.copy()
    iris=fade(np.hypot(u,y-1650.2),10.4,6)
    eye[:,0]+=side*(.12+.64*female-.39*broad+u*reach*(.30-.03*female-.06*broad)+.055*u*iris)
    eye[:,1]+=(-1.32+.57*female-.35*broad+.15*side)*fade(abs(u),14,4)+.055*(y-1650.2)*iris
    eye[:,2]-=.83+reach*1.18
    n=a['NORMAL'].copy()
    n[:,0]/=1+.24*reach
    # Double the spokes without splitting across colour rings. The outer
    # sclera gets more support at the corners while the iris stays circular.
    def ring_samples(a):
        rings=a.reshape(-1,16,3)
        center=rings.mean(1,keepdims=True)
        half=(rings+np.roll(rings,-1,axis=1))*.5
        mid=center+(half-center)/np.cos(np.pi/16)
        return np.stack((rings,mid),axis=2).reshape(-1,3)
    assert len(eye)==320
    idx=np.arange(len(eye)*2).reshape(2,10,32)
    rows=idx[:,:-1,:].ravel()
    next_col=np.roll(idx[:,:-1,:],-1,axis=2).ravel()
    faces=np.vstack([np.c_[rows,next_col,next_col+32],np.c_[rows,next_col+32,rows+32]])
    yield a,ring_samples(eye)/1000,unit(ring_samples(n)),faces,np.arange(len(eye)*2)//2

    a,f=parts['head','brow']
    # Wrap a rounded section around the brow bone. The original has 13
    # pairs per side, with opposite winding on the left and right.
    assert len(a['POSITION'])==52
    cols,rows=25,5
    grid=np.arange(2*cols*rows).reshape(2,cols,rows)
    half,col,k=np.indices(grid.shape).reshape(3,-1)
    side=2*half-1
    t=col/(cols-1)
    row=(k/(rows-1)-.5)*side
    height=(10.15-3.22*female-.78*broad)*(.58+.42*fade(t,-.035,.115))*(1-.25*t)*fade(t,1.088,.66)
    line=(1663.02+4.1*female+2.48*broad+(6.7-1.35*female-4.25*broad)*t
          +(1.0+1.22*female)*g(t-.64,.29)-(5.55+1.42*female+.7*broad)*fade(t,.61,1.05)
          +side*(.33+.49*g(t-.32,.3)))
    span=9.4+2.36*female+(45.8-2.4*female)*t+(1.6*row+3.55*row**2)*fade(t,.21,0)
    mesh=np.c_[side*span,line+height*row,np.zeros(len(t))]/1000
    lift=.00042+.00153*(1-4*row*row)*fade(t,-.015,.083)*fade(t,1,.69)
    mesh[:,2]=np.minimum(*(forehead_z(h,tri,mesh) for h in heads))-lift
    i=grid[:,:-1,:-1].ravel()
    faces=np.vstack([np.c_[i,i+1,i+rows+1],np.c_[i,i+rows+1,i+rows]])
    source=26*half+2*((col+1)//2)+(k>rows//2)
    # Return the perimeter into the skin. Only the return crosses the
    # forehead, so neither the visible edge nor its shadow gets scalloped.
    outline=np.concatenate([grid[:,0,:-1],grid[:,:-1,-1],grid[:,-1,:0:-1],grid[:,:0:-1,0]],axis=1)
    j=outline.ravel()
    q=np.roll(outline,-1,axis=1).ravel()
    r=np.arange(len(j))+len(mesh)
    s=np.roll(r.reshape(outline.shape),-1,axis=1).ravel()
    mesh=np.vstack([mesh,mesh[j]+[0,0,.00135]])
    source=np.r_[source,source[j]]
    faces=np.vstack([faces,np.c_[q,j,r],np.c_[q,r,s]])
    normals=normal(mesh,faces)
    assert np.allclose(np.linalg.norm(normals,axis=1),1)
    yield a,mesh,normals,faces,source


def sculpt_hands(v,n,wt,bones,bn,female,heavy):
    # The two hands use mirrored local frames. Articulation is defined by the
    # existing bind matrices, never by the camera or the animated pose.
    out=v.copy()
    scale=.87 if female else 1.
    for sign,suffix in [(1,'_r'),(-1,'_l')]:
        take=(v[:,0]*sign>391)&(v[:,1]<1134)
        flip=np.array([sign,1,1])
        wrist=bones[bn.index('hand'+suffix)]
        p=(v[take]-wrist)*flip/scale
        normal0=n[take]*flip
        weights=wt[take]
        def bone(name):
            return (bones[bn.index(name+suffix)]-wrist)*flip/scale
        long=unit(bone('middle_01'))
        back=unit(np.cross(bone('pinky_01')-bone('index_01'),long))
        across=unit(np.cross(long,back))
        x,y,z=p@across,p@long,p@back
        dorsal=fade(normal0@back,.03,.82)
        palm=fade(-normal0@back,.03,.84)
        def patch(cx,cy,wx,wy):
            return g(x-cx,wx)*g(y-cy,wy)
        # Thenar and hypothenar pads, central hollow, distal palm cushions.
        pad=2.9*patch(-20,47,19,30)+2.05*patch(24,47,15,40)-1.56*patch(2,66,19,21)
        crease=x+5.7+.0086*(y-36)**2
        pad-=2.04*g(crease,2.8)*g(y-49,28)
        pad-=1.15*g(y-80+.32*x+.005*x*x,2.35)*g(x+6,28)
        pad-=1.12*g(y-93+.24*x+.004*x*x,2.45)*g(x-13,23)
        pad-=.78*g(y-15-.06*x,2.7)*g(x,27)
        relief=pad*palm
        cut=1-.48*heavy-.10*female
        # The dorsal tendons converge toward the wrist. Leave a little soft
        # tissue between the metacarpals on the heavier builds.
        relief+=dorsal*((.85+heavy*1.75)*patch(0,52,32,47)+1.42*patch(-22,57,10,21))
        for name in ('index','middle','ring','pinky','thumb'):
            thumb=name=='thumb'
            pinky=name=='pinky'
            keys=[name+'_0'+str(i) for i in (1,2,3)]
            ids=[bn.index(a+suffix) for a in keys]
            base,pip,dip=[bone(a) for a in keys]
            if not thumb:
                bx=base@across
                by=base@long
                ridge=x-bx*(.25+.75*y/by)
                tendon=(1.25*g(ridge,4.1)-.48*g(ridge+6.5,4.1))*g(y-64,43)
                knuckle=2.6*patch(bx,by-2,8.5,9)-.59*patch(bx,by-12,8,4)
                relief+=dorsal*cut*(tendon+knuckle)
                relief+=palm*(1.38*patch(bx,by-8,10,8)-.98*g(y-by+1.7,2.2)*g(x-bx,9))
            else:
                relief+=1.22*dorsal*patch(-30,39,8,20)
            # Joint planes are orthogonal to the digit. Keep the thumb's
            # nail rotated out of the finger plane as the thumb opposes.
            active=weights[:,ids].sum(1)
            axis=unit(dip-pip)
            up=unit(back-.12*across) if not thumb else unit(-across+.15*back)
            lateral=unit(np.cross(axis,up))
            up=unit(np.cross(lateral,axis))
            facing=normal0@up
            d=fade(facing,.07,.84)
            soft=fade(-facing,.07,.82)
            t=(p-dip)@axis
            l=(p-pip)@unit(dip-base)
            length=np.linalg.norm(dip-pip)
            radius=.83 if pinky else 1.18 if thumb else 1.
            # Skin over the heads of the phalanges, transverse fold on the
            # flexor side and paired, shallower lines on the other side.
            bump=0.
            for h,r in [(t,.84),(l,1.)]:
                bump+=r*((.66+.89*d)*g(h,5.95)
                         -(.76*g(h-2,1.36)+.47*g(h+2.1,1.22))*d
                         -1.25*g(h+.4,1.84)*soft)
            bump+=soft*(.94*g(t+.55*length,7.8)+1.07*g(t-12,6.8))
            bump-=.38*g(t+.48*length,7.5)*d
            # Build the nail into the terminal phalanx. The cuticle, side
            # grooves and distal margin are in the same continuous skin.
            end=weights[:,ids[2]]>.72
            high=t[end].max()
            lateral_pos=(p-dip)@lateral
            band=end&(t>high-17)&(t<high-3)
            center=.5*(np.max(lateral_pos[band])+np.min(lateral_pos[band]))
            a=(lateral_pos-center)/(5.25*radius)
            b=(t-high+3.55+6.5*radius)/(6.5*radius)
            rim=(abs(a)**3.2+abs(b+.065*a*a)**3.2)**(1/3.2)
            plate=fade(rim,1.04,.71)
            bump+=d*(plate*(.94-.39*np.minimum(a*a,1))-.58*g(rim-1.08,.148)
                     +.20*g(rim-1.29,.164)*fade(b,.65,-.14))
            relief+=bump*fade(active,.04,.86)
        out[take]+=normal0*flip*(scale*mask(v[take],False)*relief)[:,None]
    return out


def make(parts,bn,matrices,head,frame):
    source,f=parts['head' if head else 'arms','skin']
    pos=source['POSITION'].astype(float)*1000
    raw=pos.copy()
    count=len(pos)
    bones=matrices[:,:3,3]*1000.
    weights=np.zeros((count,len(bn)),np.float32)
    np.add.at(weights,(np.arange(count)[:,None],source['JOINTS_0']),source['WEIGHTS_0'])
    attr=np.column_stack([weights,source['TEXCOORD_0']]) if head else weights
    attr=np.column_stack([attr,source['NORMAL']])
    tip_ids=[i for i,k in enumerate(bn) if k.endswith(("_03_l","_03_r"))]
    for s in range(4):
        pos,f,attr=refine(pos,f,attr,head,s,tip_ids)
    weights=attr[:,:len(bn)]
    n=normal(pos,f)
    v=[]
    for heavy in [0,1]:
        q=(facial_planes(pos,n,frame,heavy) if head else
           sculpt_hands(pos,n,weights,bones,bn,frame=='C',heavy))
        v.append(q)
    if head:
        soften_detail(pos,f,v)
    # Match the authored normals at the handoff to the coarse neck and wrist.
    transition=mask(pos,head)[:,None]
    normals=[unit(normal(q,f)*transition+attr[:,-3:]*(1-transition)) for q in v]
    # Only append changed patches. The original mesh remains available for
    # Godot's distance LOD, including original rigging and UVs.
    edited=np.ones(len(pos),bool)
    edited[:count]=np.linalg.norm(pos[:count]-raw,axis=1)>1e-6
    edited[:count]|=np.max(np.abs(v[0][:count]-raw),1)>1e-6
    edited[:count]|=np.max(np.abs(v[1][:count]-raw),1)>1e-6
    remap=np.arange(len(pos))
    remap[edited]=np.arange(edited.sum())+count
    # Godot uses clockwise winding.
    indices=remap[f[:,[0,2,1]]]
    joints=np.argsort(-weights[edited],axis=1,kind='stable')[:,:4]
    values=np.take_along_axis(weights[edited],joints,1)
    values/=np.sum(values,1,keepdims=True)
    uv=attr[edited,len(bn):-3]
    print('head' if head else 'hands',count,edited.sum(),'added,',len(f),'tris',flush=True)
    assert np.isfinite(v).all() and np.isfinite(values).all()
    assert indices.min()>=0 and indices.max()<count+edited.sum()
    assert np.allclose(values.sum(1),1) and np.isfinite(normals).all()
    assert np.allclose(np.linalg.norm(normals,axis=2),1)
    return (count,indices,np.array(v)[:,edited]/1000,np.array(normals)[:,edited],joints,values,uv)


def bake(src,dest,female):
    import gzip
    parts,bn,matrices=read_glb(src)
    with dest.open('wb') as raw, gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0) as stream:
        def write_skin(head,frame):
            count,tri,p,n,j,w,uv=make(parts,bn,matrices,head,frame)
            stream.write(struct.pack('<iii',count,len(j),tri.size))
            stream.write(p.astype('<f4').tobytes())
            stream.write(np.rint(n*32767).astype('<i2').tobytes())
            stream.write(j.astype('u1').tobytes())
            stream.write(np.rint(w*65535).astype('<u2').tobytes())
            stream.write(uv.astype('<f4').tobytes())
            stream.write(tri.astype('<i4').tobytes())
            if head:
                base=parts['head','skin'][0]['POSITION']
                heads=np.stack([np.vstack([base,q]) for q in p])
                return heads,tri
        # Store the shared arms once. Male frames have separate face,
        # eye and brow patches even when both sliders are identical.
        for frame in ('C' if female else 'BD'):
            heads,faces=write_skin(True,frame)
            if frame!='D':
                write_skin(False,frame)
            for src,pos,normals,tri,source in features(parts,heads,faces,frame):
                assert np.isfinite(pos).all() and np.isfinite(normals).all()
                count=len(src['POSITION'])
                stream.write(struct.pack('<iii',count,len(pos),tri.size))
                stream.write(pos.astype('<f4').tobytes())
                stream.write(np.rint(normals*32767).astype('<i2').tobytes())
                stream.write(src['JOINTS_0'][source].astype('u1').tobytes())
                stream.write(np.rint(src['WEIGHTS_0'][source]*65535).astype('<u2').tobytes())
                stream.write((tri[:,[0,2,1]]+count).astype('<i4').tobytes())
                stream.write(source.astype('<i4').tobytes())

if __name__=='__main__':
    root=Path(__file__).resolve().parents[3]
    for female,body in [(False,'player'),(True,'player_f')]:
        bake(root/f'art/chars/{body}.glb',root/f'client/godot/Game/{body}.sculpt.gz',female)
