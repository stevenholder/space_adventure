"""Canopy Assembly wetland station. Metres, +Y faces the approach.
blender --background --python canopy.py -- Canopy.blend
"""
import sys, math, random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import station_kit as kit
from station_kit import (box, tube, shaft, shape, finish, export, finish_kit, plate, strip, circle, stencil, settle,
                         ivory, rim, steel, ink, brass, warm, mint, greens)
from math import sin, cos, radians as rad, tau
jade=finish('Assembly jade','22695e',.39,.27)
patina=finish('Oxidized teal','398779',.63,.21)
bronze=finish('Antique bronze','886043',.37,.54)
shell=finish('Shell limestone','fff3d8',.46,.13)
wood=finish('Lagoon teak','b57e53',.68)
oak=finish('Oiled decking','d39b69',.63)
glass=finish('Botanical glazing','81c7bb',.14)
soil=finish('Compost','483328',.96)
bark=finish('Umbrella bark','614539',.86)
pink=finish('Fire orchid','ff6745',.6)
lamp=finish('Honey lamp','ffb856',.3,light=2.7)
rng=random.Random(316)
n=0
def save(k,title):
    global n
    export('canopy',k,title,((n%5)*11,(n//5)*11,0))
    n+=1
def rod(a,b,r,m,s=6): tube([a,b],r,m,s)
def post(x,y,z,h,r,m,s=8): rod((x,y,z),(x,y,z+h),r,m,s)
def arc(r,R,y,d,z,a,b,N,m):
    pts=[]
    for i in range(N+1):
        t=rad(a+(b-a)*i/N)
        pts.extend([(u*cos(t),y+v,z+u*sin(t)) for u,v in [(r,-d/2),(R,-d/2),(R,d/2),(r,d/2)]])
    faces=[(0,1,2,3),tuple(range(4*N,4*N+4))]
    for j in range(N):
        for k in range(4):
            u=4*j+k
            v=4*j+(k+1)%4
            faces.append((u,v,v+4,u+4))
    shape(pts,faces,m)
def lantern(x,y,z):
    post(x,y,z,.41,.119,lamp)
    for h in [0,.39]:post(x,y,z+h,.051,.155,bronze)
    for s in [-1,1]:post(x+s*.118,y,z,.42,.016,ink,4)

# Plank modules, pilings, cable handrails.
box(0,0,-.16,6,6,.2,steel)
for i in range(24):
    y=-2.875+i*.25
    box(0,y,-.037,5.81,.24,.074,[wood,oak,wood][i%3])
    for x in [-2.66,2.66]:box(x,y,.001,.044,.044,.006,bronze)
for s in [-1,1]:
    box(2.945*s,0,-.113,.133,6,.27,rim)
    box(0,2.974*s,-.165,5.82,.089,.14,bronze)
    for x in [-2,0,2]:box(x,3*s,-.157,.44,.053,.064,warm)
save('deck','Reclaimed teak with flush studs and perimeter lamps')
for x in [-2.16,2.16]:
    for y in [-2.16,2.16]:
        post(x,y,-2.55,2.3,.241,steel)
        for z in [-1.97,-1.14,-.48]:post(x,y,z,.149,.311,rim)
        for s in [-1,1]:
            rod((x,y,-1.34),(x+s*.78,y,-.26),.113,bronze)
            rod((x,y,-1.34),(x,y+s*.78,-.26),.091,steel)
    box(x,0,-.35,.37,5.9,.24,ink)
save('piles','Braced steel stilt foundation')
for x in [-2.91,-1.46,0,1.46,2.91]:
    post(x,0,0,1.03,.063,steel)
    post(x,0,0,.17,.105,bronze)
    post(x,0,.89,.08,.081,rim)
for z in [.26,.58,.92]:rod((-3,0,z),(3,0,z),.047 if z>.9 else .019,bronze)
lantern(0,0,.99)
save('rail','Bronze handrail with enclosed beacon')
for i in range(10):
    y=1.8-i*.4
    z=.18*(i+1)
    box(0,y,z-.08,4.56,.41,.16,wood)
    box(0,y+.19,z-.048,4.61,.05,.092,brass)
    for s in [-1,1]:box(s*1.94,y+.22,z-.09,.29,.034,.044,warm)
for s in [-1,1]:
    x=2.24*s
    box(x,0,.79,.19,4.43,.26,ivory,tilt=-24.23)
    for y in [-1.9,0,1.9]:
        post(x,y,.81-.45*y,1.2,.077,steel)
    for z in [1.03,1.49,1.98]:rod((x,-2,z+.9),(x,2,z-.9),.057,bronze)
save('stairs','Lighted ten step boardwalk ascent')

def ring():
    arc(2.06,2.97,0,.79,1,-26,206,24,jade)
    for s in [-1,1]:
        arc(2.02,2.29,s*.398,.18,1,-26,206,24,ivory)
        arc(2.82,3.07,s*.398,.18,1,-26,206,24,shell)
ring()
save('arch','Inset jade and limestone garden hoop')
for s in [-1,1]:
        lantern(s*2.78,.61,2.03)
        arc(2,2.07,s*.322,.13,1,-26,206,24,bronze)
        for i in range(13):
            a=rad(i*18-18)
            shaft(2.56*cos(a),s*.416,1+2.56*sin(a),.052,.077,brass,6)
        for a in [0,45,90,135,180]:
            arc(1.977,2.014,s*.15,.082,1,a-5,a+5,3,lamp)
save('portal','Entry lamp strips and bronze arch fittings')
for s in [-1,1]:
    box(0,s*.454,4.08,2.88,.18,1.42,jade)
    arc(.025,1.44,s*.453,.17,4.78,0,180,14,jade)
    arc(1.4,1.57,s*.475,.21,4.78,0,180,14,ivory)
    for j in range(4):arc(.46,.578,s*.565,.054,4.99,j*90+4,j*90+86,5,shell)
    shaft(0,s*.57,4.99,.159,.07,ivory,16)
    for x in [-1.28,1.28]:
        for z in [3.61,4.47]:shaft(x,s*.58,z,.054,.048,brass,6)

arc(3.24,3.46,0,2.64,2.95,4,176,22,ivory)
for s in [-1,1]:
    rod((s*2.51,0,2.2),(s*3.32,0,3.38),.16,bronze)
save('crest','Petal roof and divided solar seal')

# Curved greenhouse glazing and greenhouse skeleton.
arc(2.718,2.745,0,5.984,2.16,0,180,20,glass)
for s in [-1,1]:
    box(2.731*s,0,1.31,.026,5.98,1.71,glass)
    box(2.73*s,0,.29,.22,6,.58,jade,.034)
    for z in [.63,2.12]:box(2.73*s,0,z,.14,6,.105,ivory)
    for a in [27,53,76]:
        box(2.74*s*cos(rad(a)),0,2.16+2.74*sin(rad(a)),.085,6,.078,bronze)
arc(2.82,3.01,0,5.98,2.16,63,117,10,shell)
for s in [-1,1]:
    box(s*1.15,0,4.67,.12,6,.14,jade)
    for y in [-1.72,1.72]:
        box(1.38*s,y,3.87,.28,1.87,.12,ink)
        box(1.38*s,y,3.8,.23,1.76,.053,warm)
        for j in [-.68,.68]:post(1.38*s,y+j,3.92,.69,.029,bronze)
save('house','Ridge vent, bent glass skin and grow lamps')
for i in range(5):
    y=-2.95+1.47*i
    w=.092 if i%2 else .16
    arc(2.645,2.84,y,w,2.16,0,180,18,steel if i%2 else ivory)
    for s in [-1,1]:
        box(s*2.74,y,1.08,.19,w,2.16,steel if i%2 else ivory)
        box(s*2.74,y,.37,.27,w+.15,.69,rim)
        box(s*2.74,y,2.12,.25,w+.12,.21,bronze)
save('ribs','Greenhouse structural hoops and collars')
box(0,0,1.08,5.46,.05,2.15,glass)
arc(.007,2.71,0,.05,2.16,0,180,20,glass)
for x in [-2,-1,0,1,2]:
    h=2.16+math.sqrt(7.46-x*x)
    box(x,0,h/2,.11,.15,h,steel)
box(0,0,.32,5.46,.2,.66,jade)
box(0,0,2.16,5.46,.23,.18,ivory)
save('end','Conservatory end window')

for y in [-2,0,2]:
    box(0,y,.51,1.18,1.95,.76,ivory,.047)
    box(0,y,.91,1.23,1.99,.1,jade)
    box(0,y,.973,1.11,1.86,.041,soil)
    for s in [-1,1]:
        box(.6*s,y,.63,.05,.59,.28,steel)
        box(.638*s,y,.69,.032,.4,.064,mint)
        for j in [-.73,.73]:box(s*.45,y+j,.13,.15,.16,.26,bronze)
        box(.608*s,y,.28,.042,1.92,.059,brass)
for s in [-1,1]:rod((.51*s,-3,1.04),(.51*s,3,1.04),.04,rim)
save('bed','Irrigated seed trays and nutrient controls')

def plant(x,y,z,h):
    for i in range(8):
        a=2.4*i+y*5
        r=.48*(1-i*.078)
        l=h*(.34+i*.084)
        u,v=cos(a),sin(a)
        def pt(t,b,c):return (x+u*r*t-v*b,y+v*r*t+u*b,z+l*c)
        shape([pt(0,0,0),pt(.43,.103,.65),pt(.42,0,.71),pt(.43,-.103,.65),pt(1,0,1)],
              [(0,1,2),(0,2,3),(2,1,4),(2,4,3)],greens[(i+int(abs(y)*7))%5])
    rod((x,y,z),(x,y,z+h),.022,greens[0],4)
    for j in range(2):
        u,v,w=x+.06*sin(j*2),y+.058*cos(j*2),z+h-.081*j
        for k in range(6):
            a=tau*k/6+j
            c,s=cos(a),sin(a)
            shape([(u,v,w),(u+.077*c-.039*s,v+.077*s+.039*c,w+.029),
                   (u+.119*c,v+.119*s,w+.073),(u+.077*c+.039*s,v+.077*s-.039*c,w+.029)],
                  [(0,1,2),(2,3,0)],pink if j==0 else brass)
        post(u,v,w,.055,.029,brass,4)
for i in range(12):plant(.23*(-1)**i,-2.73+.49*i,1,rng.uniform(.58,1.64))
save('crop','Broadleaf canopy orchids and seed spikes')

# Survey pod with a glazed forward gallery and a side airlock.
for s in [-1,1]:
    box(0,s*2.81,.51,5.67,.23,1.04,ivory,.051)
    box(0,s*2.81,1.96,5.5,.052,1.89,glass)
    for x in [-2.73,-1.46,0,1.46,2.73]:
        box(x,s*2.81,2,.101,.186,2.08,bronze)
    for z in [1.02,2.94]:box(0,s*2.81,z,5.71,.28,.15,jade)
    box(2.83,s*1.99,1.64,.21,1.71,3.31,ivory,.059)
    box(2.83,s*1.14,1.64,.33,.16,3.29,jade)
    box(2.97,s*1.14,1.87,.05,.11,.44,warm)
box(-2.81,0,1.63,.19,5.64,3.3,jade)
box(2.83,0,2.98,.26,2.29,.62,steel)
box(0,0,3.18,5.91,5.91,.34,ivory,.12)
for y in [-1.32,1.32]:
    box(0,y,2.99,3.72,.19,.13,warm)
for s in [-1,1]:
    for j in range(4):
        box(2.958,s*1.97,1.23+.14*j,.06,.78,.064,bronze)
    box(2.958,s*1.96,2.21,.065,.52,.51,jade,.03)
    rod((2.995,s*1.96,2.21),(3.05,s*1.96,2.21),.137,shell,12)
    box(s*1.91,2.97,.52,.26,.12,.27,bronze)
box(2.98,0,3.02,.12,2.43,.45,jade)
box(2.91,0,2.67,.24,1.87,.074,warm)
save('lab','Lagoon observation lab with panoramic glazing')
arc(4.1,4.31,0,6.52,.53,38,142,24,ivory)
for y in [-3.23,0,3.23]:
    arc(4.04,4.35,y,.14,.53,38,142,24,jade)
for s in [-1,1]:
    for y in [-2,2]:
        rod((s*2.7,y,3.31),(s*2.14,y,4.12),.131,steel)
    box(s*3.29,0,3.11,.19,6.64,.12,bronze)
    box(0,s*3,3.21,5.51,.44,.16,jade)
save('cupola','Cantilevered survey hood')
post(0,0,4.72,.34,1.12,steel,20)
post(0,0,5.03,.11,1.04,ivory,20)
for x,h in [(-.55,3.21),(0,1.4),(.52,2.25)]:
    post(x,0,5,h,.074,bronze)
    post(x,0,5,.7,.18,jade)
    post(x,0,5+h,.29,.11,lamp)
for i in range(18):
    def dish(j,r):
        a=tau*j/18
        return (r*cos(a),.32+.34*r*r+.5*r*sin(a),6.2+.89*r*sin(a)-.21*r*r)
    shape([dish(i,0),dish(i,.52),dish(i+1,.52)],[(0,1,2)],ivory)
    shape([dish(i,.52),dish(i,.98),dish(i+1,.98),dish(i+1,.52)],[(0,1,2,3)],shell)
    rod(dish(i,.98),dish(i+1,.98),.038,rim,4)
    if i%6==0:rod(dish(i,.98),(0,1.21,5.81),.026,steel,4)
shaft(0,1.21,5.81,.115,.24,jade)
save('relay','Parabolic survey aerial with marker mast')

for x in [-1.36,0,1.36]:
    box(x,0,.49,1.25,.86,.95,ivory,.05)
    box(x,0,1.01,1.34,1.12,.11,steel)
    box(x,-.15,1.36,.94,.11,.61,ink,.027)
    box(x,-.082,1.36,.85,.042,.48,jade)
    for j in range(5):
        box(x-.21+.032*j,-.055,1.21+j*.067,.34+.061*j,.016,.023,mint)
    for j in range(3):
        box(x,.22+.079*j,1.084,.63,.046,.044,rim)
    post(x+.49,.24,1.06,.26,.087,patina)
    post(x+.49,.24,1.29,.059,.094,shell)
save('desk','Field analysis monitors and specimen tubes')
for x in [-1.78,1.78]:
    post(x,0,0,2.66,.066,steel)
    rod((x,-.72,2.57),(x,1.19,2.57),.065,bronze)
    lantern(x,.21,1.89)
box(0,0,.47,3.54,.98,.91,jade,.062)
box(0,0,.97,3.91,1.17,.14,oak)
for i in range(7):
    y=i*.26-.66
    box(0,y,2.72+.19*cos(2*y),3.86,.29,.06,ivory,tilt=-17*sin(2*y))
for i in range(9):
    x=-1.42+.35*i
    h=.29+.14*cos(i*5)
    post(x,.16,1.04,h,.14,shell)
    post(x,.16,1.04+h,.06,.139,bronze)
    shaft(x,.301,1.17,.061,.019,jade)
save('stall','Shaded specimen counter and ceramic canisters')

post(0,0,-.45,5.24,.45,bark,10)
for i in range(7):
    a=i*2.4
    u,v=cos(a),sin(a)
    tube([(0,0,3.51+i*.15),(1.24*u,1.24*v,5.52),(3.13*u,3.13*v,6.64),(4.24*u,4.24*v,7.63)],.19,bark,7)
    rod((1.24*u,1.24*v,5.52),(2.42*u-v,2.42*v+u,7.35),.13,bark)
    rod((0,0,1.4),(1.09*u,1.09*v,-.16),.18,bark)
save('tree','Forked umbrella tree and spreading roots')
for i in range(24):
    a=2.4*i
    r=4.56*math.sqrt(i/24)
    x,y=r*cos(a),r*sin(a)
    z=8.64-.24*r+rng.uniform(-.17,.17)
    pts=[(x,y,z-.79),(x,y,z+1.03)]
    for j in range(9):
        t=tau*j/9
        pts.append((x+2.31*cos(t),y+2.16*sin(t),z+rng.uniform(-.28,.34)))
    shape(pts,[(k,2+j,2+(j+1)%9) for k in [0,1] for j in range(9)],greens[i%3])
save('crown','Layered savanna canopy')
# Eroded caldera rim. Blender Y faces into the basin. The central
# spillway stays behind the trajectory of the water sheets.
gneiss=finish('Lagoon gneiss','766b61',.89)
shale=finish('Lagoon slate','495259',.87)
chalk=finish('Lagoon tuff','b79b77',.83)
lichen=finish('Lagoon moss','788638',.81)
torrent=finish('Canopy cascade','a9ebf2',.18)
foam=finish('Canopy froth','def7ed',.31)
def crag(x,y,z,w,d,h,m,lean=0):
    pts=[]
    for j,(a,scale) in enumerate([(0,.97),(.71,1),(.93,.92),(1,.75)]):
        for i in range(8):
            t=tau*(i+.5)/8
            k=rng.uniform(.88,1.09)*scale
            if h>19: k*=1.21-.82*a*a
            pts.append((x+.56*w*cos(t)*k+lean*a,y+.55*d*sin(t)*k,z+h*(a+rng.uniform(-.021,.021))))
    faces=[tuple(range(8)),tuple(range(24,32))]
    for i in range(8):
        for j in range(3):
            a=8*j+i
            b=8*j+(i+1)%8
            faces.append((a,b,b+8,a+8))
    shape(pts,faces,m)
crag(0,-2.38,-2,17.7,8.2,18.36,shale)
for i in range(7):
    x=2.36*(i-3)
    y=-.37 if abs(x)<3 else rng.uniform(.42,1.49)
    h=rng.uniform(4.2,8.1)
    crag(x,y,-1,3.46,4.86,h+1,gneiss if i%2 else shale)
    crag(x,y-.27,h-.81,3.32,4.62,16.63-h,shale if i%3 else gneiss,.21)
    crag(x,-1.78,14.91,3.83,7.2,1.36,chalk)
box(0,-1.94,15.91,15.76,7.1,.51,gneiss)
save('bluff','Fractured caldera escarpment with mineral cap')
for s in [-1,1]:
    for j in range(4):
        x=s*rng.uniform(5.34,7.43)
        z=3.76*j+rng.uniform(-1.1,.16)
        crag(x,2,z,3.79,3.45,2.51,gneiss if j%2 else shale)
        crag(x,2,z+2.25,3.91,3.57,.46,lichen)
    crag(s*5.19,-1.8,16.14,6.08,5.72,.48,lichen)
    for j in range(3):
        crag(s*(3.03+j*1.87),3.71,-1.3,2.52,2.31,rng.uniform(1.94,3.69),shale)
save('shelf','Moss ledges, hanging gardens and wet scree')
for i in range(8):
    x=(i-3.5)*2.56
    h=19+19*(1-abs(x)/10)+rng.uniform(-4,6)
    crag(x,0,-3,6,13,h,gneiss if i%2 else shale,x*.24)
    crag(x,2,h*.46,4.86,8.13,h*.62,chalk if i%3 else gneiss,x*.18)
    crag(x,6,-3,6,7,h*.59,shale,x*.11)
save('spire','Split limestone ridgeline above the headwaters')

# Parabolic spill sheets with side rivulets and a shallow plunge pool.
for i,(x,w,v) in enumerate([(-2.48,.27,2.43),(-1.69,.99,1.87),(-.26,1.68,2.21),(1.19,.61,1.58),(2.14,.76,1.93),(2.73,.21,2.7)]):
    pts=[]
    for j in range(19):
        t=max(0,(j-2)/16)*1.84
        for k in range(5):
            u=k/4-.5
            pts.append((x+u*w*(1+.21*t)+.058*sin(i*4+j*.83+k),
                        1.78+min(0,j-2)*1.76+v*t+.093*cos(k*1.24+j*.63),
                        16.23-4.905*t*t+.036*sin(k+i)))
    shape(pts,[(j*5+k,j*5+k+1,j*5+k+6,j*5+k+5) for j in range(18) for k in range(4)],torrent)
for j in range(14):
    a=tau*j/14
    def ripple(t):return (5.43*cos(t),5.56+3.86*sin(t),.145)
    shape([(0,5.56,.145),ripple(a),ripple(a+tau/14)],[(0,1,2)],foam)
save('falls','Segmented waterfall curtains and aerated plunge pool')

# Bronze seams, fasteners, hinged scanner and glass lantern cages.
for s in [-1,1]:
    for j in range(10):
        a=rad(-18+24*j)
        box(2.56*cos(a),.497*s,1+2.56*sin(a),.91,.025,.029,bronze,roll=-math.degrees(a))
        for r in [2.15,2.94]:
            shaft(r*cos(a),.537*s,1+r*sin(a),.041,.045,steel,6)
    for i in range(4):
        a=tau*i/4
        post(s*2.78+.131*cos(a),.61+.131*sin(a),2.03,.42,.013,bronze,4)
    box(2.49*s,.56,.94,.38,.19,.49,bronze,.028)
    box(2.49*s,.668,.96,.31,.047,.36,ink)
    for j in range(3):box(2.49*s,.698,1.02-j*.068,.2-.043*j,.016,.028,mint)
save('trim','Bolted arch seams and biometric reader plates')
for i in range(10):
    x=rng.choice([-1,1])*rng.uniform(1.55,3.19)
    z=2.95+math.sqrt(3.36**2-x*x)
    L=rng.uniform(1.22,2.71)
    path=[(x+.13*sin(i+j*.86),1.34+.092*cos(j*.42),z-j*L/9) for j in range(10)]
    tube(path,.021,greens[0],4)
    for j,(u,v,w) in enumerate(path):
        s=(-1)**j
        shape([(u,v,w),(u+s*.113,v+.078,w-.19),(u+s*.242,v,w-.28),(u+s*.182,v-.064,w-.054)],[(0,1,2),(0,2,3)],greens[(i+j)%5])
        if j in [3,4,8]:
            box(u,v,w,.089,.116,.145,pink,roll=j*17)
save('vines','Trailing coral pea vines across the arch')
for x in [-1.21,0,1.21]:
    box(x,.497,.48,1.1,.042,.72,ivory,.028)
    box(x,.54,.68,.36,.055,.087,bronze)
    for j in range(4):box(x+.31,.53,.23+j*.074,.23,.04,.028,steel)
    for j in range(2):
        h=.21+.09*j
        u=x-.23+j*.4
        post(u,-.216,1.04,h,.108,patina,10)
        post(u,-.216,1.04+h,.059,.115,bronze,10)
        shaft(u,-.101,1.16,.056,.029,shell)
    for t in [-.21,.14]:shaft(x+t,.308,1.19,.047,.033,jade)
for x in [-.81,.81]:lantern(x,.85,2.09)
save('wares','Field drawers, tincture bottles and hanging lamps')
# ---- The landing (docs/HAVEN.md "Landing fields of the bases"): a round deck on
# trunks in the lagoon. +Y is ahead of the shuttle's nose, z 0 the deck.
grow=random.Random(408)
bleached,birch=[finish(a,c,.66) for a,c in [('Bleached teak','dcc9a2'),('Pale birch','cdb68c')]]
jade_paint,shell_paint,honey_paint=[finish(a,c,.62) for a,c in
    [('Stencil jade','17664f'),('Stencil shell','fbf0d6'),('Stencil honey','eba13c')]]
kit.flat|={jade_paint,shell_paint,honey_paint}
R=14.6            # the deck; a planter ring stands on its last 0.9 m
def at(r,a,z=None):
    """r metres out, a degrees clockwise from the nose."""
    p=(r*sin(rad(a)),r*cos(rad(a)))
    return p if z is None else (*p,z)
def sector(r,q,a,b,z,m,gap=0):
    """A flat piece of a ring between two radii and two angles."""
    if r==0: plate([(0,0),at(q,a,None),at(q,b,None)],z,m); return
    e,f=math.degrees(gap/2/r),math.degrees(gap/2/q)
    plate([at(r+gap/2,a+e),at(q-gap/2,a+f),at(q-gap/2,b-f),at(r+gap/2,b-e)],z,m)
def band(r,z,q,w,N,m):
    """A ring of faces between (radius r, height z) and (q, w)."""
    if z==w and q>r:                    # a flat lip looks up
        for i in range(N): plate([at(r,360*i/N),at(r,360*(i+1)/N),at(q,360*(i+1)/N),at(q,360*i/N)],z,m)
        return
    pts=[at(u,360*i/N,h) for u,h in [(r,z),(q,w)] for i in range(N)]
    shape(pts,[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)],m)
def leaf(r,a,l,w,z,m):
    """A painted leaf that points outwards."""
    c,s=cos(rad(a)),sin(rad(a))
    plate([(u*c+v*s,-u*s+v*c) for u,v in [(0,r),(w/2,r+l*.38),(w*.34,r+l*.72),(0,r+l),(-w*.34,r+l*.72),(-w/2,r+l*.38)]],z,m)

for r,q,N in [(0,2.4,8),(2.4,5.4,16),(5.4,8.4,24),(8.4,11.4,32),(11.4,R,40)]:
    for i in range(N):
        sector(r,q,360*i/N,360*(i+1)/N,0,grow.choice([bleached,bleached,birch,shell]),.05)
for i in range(40): sector(0,R,9*i,9*i+9,-.03,wood)
for q in (2.4,5.4,8.4,11.4): circle(0,0,q,.07,.004,bronze,40)
band(R,-.03,R+.12,-.03,40,ivory); band(R+.12,-.03,R+.12,-.3,40,ivory)
band(R+.12,-.3,R-.02,-.3,40,jade); band(R-.02,-.3,R-.02,-.55,40,jade)
band(R-.02,-.55,.01,-.55,40,ink)
settle()
save('landing','Round deck of pale boards in rings')

circle(0,0,11,.3,.012,jade_paint,36,.72)
circle(0,0,11.45,.08,.012,shell_paint,40)
circle(0,0,3.55,.95,.012,jade_paint,36)
circle(0,0,4.25,.08,.014,honey_paint,36)
plate([at(1.5,20*i) for i in range(18)],.012,jade_paint)
for i in range(16):
    a=11.25+22.5*i
    if 150<a<210: continue
    leaf(6.4,a,2.5 if i%2 else 1.9,.8,.013,jade_paint)
    leaf(6.75,a,1.2 if i%2 else .8,.2,.016,honey_paint)
stencil('CANOPY',-7.4,-6.3,1.15,.014,jade_paint,48)
stencil('CANOPY',7.4,6.3,1.15,.014,jade_paint,48)
for s in [-1,1]:
    strip((s*2.05,-9.9),(s*2.05,-14.3),.16,.014,jade_paint)
    for j in range(5):box(s*2.38,-14+.95*j,.018,.12,.42,.03,warm)
for j in range(7):plate([(x-1.74+.58*j,-12.1+y) for x,y in [(0,-.36),(.22,0),(0,.36),(-.22,0)]],.014,honey_paint)
for j in range(4):box(0,8.9+1.1*j,.018,.62,.13,.03,mint)
for i in range(24):
    if i==12: continue
    x,y=at(12.6,15*i)
    plate([(x+.2*cos(tau*k/8),y+.2*sin(tau*k/8)) for k in range(8)],.016,bronze)
    box(x,y,.02,.18,.18,.04,lamp)
settle()
save('markings','Ring and dot, ramp foot and lead-out lights')

# What carries it: forked trunks out of the water, and woven screens between them.
for k in range(12):
    a=30*k+15
    for r in ([13.4,7.2] if k%2 else [13.4]):
        x,y=at(r,a)
        post(x,y,-2.4,1.35,.42,bark,7)
        for t in (-1,1):
            c,s=cos(rad(a)),-sin(rad(a))
            rod((x,y,-1.3),(x+1.35*t*c,y+1.35*t*s,-.5),.2,bark,5)
        rod((x,y,-1.3),at(r-1.5,a,-.5),.2,bark,5)
settle()
save('trunks','Forked trunks under the deck')
for i in range(24):
    a,b=15*i-7.5,15*i+7.5
    pts=[at(q,t,z) for q in (14.12,14.2) for t,z in ((a+.6,-2.2),(b-.6,-2.2),(b-.6,-.55),(a+.6,-.55))]
    shape(pts,[(0,1,2,3),(4,5,6,7)],oak)
    for t in (.25,.75):
        u=a+(b-a)*t
        rod(at(14.26,u,-2.3),at(14.26,u,-.5),.045,bark,4)
    for z in (-1.7,-1.0): rod(at(14.24,a,z),at(14.24,b,z),.04,bronze,4)
settle()
save('screens','Woven reed screens between the trunks')

# A planter that is the parapet: 15 degrees of the ring. +Y looks inwards.
def wedge(y0,y1,z0,z1,m,trim=0):
    w=lambda y:(14.13-y)*math.tan(rad(7.5))-trim
    pts=[(x*w(y),y,z) for z in (z0,z1) for x,y in [(-1,y0),(1,y0),(1,y1),(-1,y1)]]
    shape(pts,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
wedge(-.41,.36,0,.6,ivory,.02)
wedge(-.44,.4,.6,.7,jade)
wedge(-.43,.41,0,.1,steel)
wedge(-.3,.27,.7,.72,soil,.12)
box(0,.385,.32,2.7,.03,.05,brass)
for x in (-1.1,1.1):box(x,.39,.17,.5,.04,.05,warm)
for x in (-1.72,-.57,.57,1.72):
    post(x,-.36,.6,.56,.03,bronze,5)
rod((-1.88,-.36,1.16),(1.88,-.36,1.16),.045,bronze,6)
for i in range(8):
    x,y=-1.55+.44*i,grow.uniform(-.16,.1)
    for k in range(7):
        a=2.4*k+i
        l,h=grow.uniform(.24,.42),grow.uniform(.24,.62)
        c,s=cos(a),.7*sin(a)
        shape([(x,y,.71),(x+l*.55*c-.07*s,y+l*.55*s+.07*c,.71+h),(x+l*.55*c+.07*s,y+l*.55*s-.07*c,.71+h),(x+l*c,y+l*s,.71+h*.86)],
              [(0,1,2),(1,3,2)],greens[(i+k)%5])
    if i%2:
        post(x,y,.7,.62,.014,greens[0],4)
        for k in range(5):
            a=tau*k/5
            shape([(x,y,1.3),(x+.1*cos(a-.4),y+.1*sin(a-.4),1.37),(x+.15*cos(a),y+.15*sin(a),1.4),(x+.1*cos(a+.4),y+.1*sin(a+.4),1.37)],
                  [(0,1,2),(0,2,3)],pink)
save('planter','Planted parapet with fern and fire orchid')

# Fifteen degrees of open rail, for either side of the gangway. +Y looks inwards.
for z in (.35,.68,1.04):
    for a,b in ((-7.5,0),(0,7.5)):
        (x,y),(u,v)=[(14.42*sin(rad(t)),14.13-14.42*cos(rad(t))) for t in (a,b)]
        rod((x,y,z),(u,v,z),.045 if z>1 else .02,bronze,5)
for a in (-7.2,-2.4,2.4,7.2):post(14.42*sin(rad(a)),14.13-14.42*cos(rad(a)),0,1.06,.05,steel,6)
lantern(0,-.29,1.05)
save('railing','Curved bronze rail beside the gangway')

# A lamp like a bent reed; it leans outwards, away from the pad (-Y).
post(0,-.05,.6,.3,.09,bronze)
tube([(0,-.05,.8),(0,-.05,2.6),(0,-.2,3.6),(0,-.55,4.4),(0,-1.05,4.85)],.055,bronze,6)
tube([(0,-.05,2.2),(.2,-.1,3.0),(.34,-.4,3.5)],.03,bronze,5)
for x,y,z,k in [(0,-1.15,4.52,1.),(.36,-.48,3.24,.7)]:
    post(x,y,z,.34*k,.15*k,lamp,8)
    post(x,y,z+.34*k,.12*k,.2*k,jade,8)
    post(x,y,z-.06*k,.06*k,.1*k,bronze,8)
save('reed','Reed lamp with two seed lanterns')

# The boardwalk from the main deck to the landing, 9.6 m, and its lit middle line.
for i in range(38):
    y=-4.68+.2526*i
    box(0,y,-.04,3.44,.235,.08,[wood,oak,wood,birch][i%4])
for s in [-1,1]:
    box(s*1.74,0,-.17,.16,9.6,.34,ivory)
    box(s*1.74,0,-.4,.12,9.6,.14,jade)
    for y0,y1 in ((-4.75,-2.2),(2.1,4.75)):
        for z in (.35,.68,1.04):rod((s*1.74,y0,z),(s*1.74,y1,z),.045 if z>1 else .02,bronze,5)
        for y in (y0+.05,(y0+y1)/2,y1-.05):post(s*1.74,y,0,1.06,.05,steel,6)
    for y in (-3.6,3.6):
        post(s*1.35,y,-2.4,2.0,.26,bark,7)
        rod((s*1.35,y,-1.2),(s*.3,y,-.42),.12,bark,5)
    for j in range(8):box(s*1.4,-4.2+1.2*j,.004,.08,.4,.02,warm)
for j in range(4):
    y=-3.6+2.4*j
    circle(0,y,.42,.1,.012,jade_paint,14)
    plate([(.14*cos(tau*k/8),y+.14*sin(tau*k/8)) for k in range(8)],.012,jade_paint)
    plate([(-.3,y+.78),(0,y+1.14),(.3,y+.78),(.3,y+.92),(0,y+1.28),(-.3,y+.92)],.012,honey_paint)
save('gangway','Boardwalk to the landing on paired trunks')

# A round side deck. Its opening, 4.2 m, is on the -Y side.
Q=4.4
for r,q,N in [(0,1.5,8),(1.5,3,16),(3,Q,24)]:
    for i in range(N): sector(r,q,360*i/N,360*(i+1)/N,0,grow.choice([wood,oak,birch]),.04)
for i in range(24): sector(0,Q,15*i,15*i+15,-.03,ink)
band(Q-.02,-.02,Q+.1,-.02,20,ivory); band(Q+.1,-.02,Q+.1,-.3,20,ivory)
band(Q,-.3,Q,-.46,20,jade); band(Q,-.46,.01,-.46,20,ink)
for k in range(5):
    a=72*k
    x,y=at(3.2,a)
    post(x,y,-2.4,1.5,.3,bark,7)
    for t in (-1,1):rod((x,y,-1.2),(x+t*.8*cos(rad(a)),y-t*.8*sin(rad(a)),-.44),.14,bark,5)
    rod((x,y,-1.2),at(2.2,a,-.44),.14,bark,5)
N=15
ends=[-150+300*i/N for i in range(N+1)]
for z,r in ((.35,.02),(.68,.02),(1.04,.045)):
    for a,b in zip(ends,ends[1:]):rod(at(Q-.1,a,z),at(Q-.1,b,z),r,bronze,5 if r>.03 else 3)
for i,a in enumerate(ends):
    x,y=at(Q-.1,a)
    if i%2==0 or i==N:post(x,y,0,1.06,.05,steel,5)
    if i in (0,N):lantern(x,y,1.05)
save('lobe','Round side deck with a bent bronze rail')

# Ribbed waiting shelter, a half-open seed. The open side is +Y.
S,H=3.3,3.35
def rib(a,t):
    """t 0 at the floor, 1 at the crown."""
    g=.5*math.pi*t
    return at(.35+(S-.35)*cos(g)**.62 if t<1 else .35,a,.06+H*sin(g)**.9)
steps=[0,.2,.4,.6,.8,1]
ribs=[60+20*i for i in range(13)]     # 60..300 degrees; +Y stays open
for a in ribs:
    big=(a-60)%40==0
    for t,u in zip(steps,steps[1:]):rod(rib(a,t),rib(a,u),.085 if big else .05,ivory if big else bronze,4 if big else 3)
for a,b in zip(ribs,ribs[1:]):
    for j,(t,u) in enumerate(zip(steps,steps[1:])):
        p=[rib(a,t),rib(b,t),rib(b,u),rib(a,u)]
        shape(p,[(0,1,2,3)],glass if j in (1,2) else shell if j>2 else jade)
    rod(rib(a,.2),rib(b,.2),.05,ivory,4)
# A brim over the open side, and the crown.
for i in range(6):
    a,b=-60+20*i,-40+20*i
    p=[rib(a,.8),rib(b,.8),rib(b,1),rib(a,1)]
    shape(p,[(0,1,2,3)],shell)
    rod(rib(a,.8),rib(b,.8),.07,jade,4)
    rod(rib(a,.8),rib(a,1),.05,bronze,3)
post(0,0,H-.05,.2,.5,jade,8)
post(0,0,H+.15,.3,.16,lamp,8)
post(0,0,H+.45,.06,.22,bronze,8)
circle(0,0,1.0,.16,.02,jade_paint,20)
plate([at(.42,45*i) for i in range(8)],.02,jade_paint)
for i in range(9):
    a=100+20*i
    u,v=a-9.6,a+9.6
    pts=[at(r,t,z) for z in (.36,.48) for r,t in ((1.95,u),(2.6,u),(2.6,v),(1.95,v))]
    shape(pts,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],oak)
    if i%2==0:post(*at(2.28,a),.02,.36,.09,jade,4)
    sector(2.02,2.52,u+1,v-1,.49,patina)
lantern(*at(2.75,180),2.05)
save('seedhouse','Half-open ribbed shelter with a ring bench')

# The departures board of the ring portal: a long shell across its top, on both sides.
box(0,0,4.42,3.5,1.02,1.56,jade)
for x in [-1,1]:
    pts=[(x*(1.75+.78*cos(rad(-90+22.5*k))),y,4.42+.78*sin(rad(-90+22.5*k))) for y in (-.51,.51) for k in range(9)]
    shape(pts,[tuple(range(9)),tuple(range(9,18))]+[(k,(k+1)%9,(k+1)%9+9,k+9) for k in range(9)],jade)
for s in [-1,1]:
    y=s*.53
    path=[(1.75+.7*cos(rad(-90+22.5*k)),4.42+.7*sin(rad(-90+22.5*k))) for k in range(9)]
    loop=path+[(-x,z) for x,z in path[::-1]]
    for (a,b),(c,d) in zip(loop,loop[1:]+loop[:1]):rod((a,y,b),(c,y,d),.055,shell,5)
    box(0,y,4.19,3.5,.05,.62,ink)
    box(0,s*.545,4.55,3.5,.04,.04,brass)
    box(0,s*.62,5.24,3.3,.24,.06,warm)
    box(0,s*.6,5.3,3.5,.34,.07,ivory)
    for x in [-2.12,2.12]:
        shaft(x,y,4.42,.2,.08,shell,12)
        shaft(x,s*.56,4.42,.09,.1,lamp,8)
for x in [-1.5,1.5]:rod((x,0,3.7),(x*1.3,0,3.25),.12,bronze)
# Ring and dot over it, against the sky.
arc(.62,.8,0,.2,6.05,0,360,20,ivory)
arc(.52,.62,0,.12,6.05,0,360,20,bronze)
shaft(0,0,6.05,.24,.24,jade,12)
rod((0,0,5.2),(0,0,5.32),.1,bronze)
save('moonboard','Departures board of the ring portal')

# Four empty bays on the freight deck.
for i in range(4):
    x,y=1.12*(1 if i%2 else -1),1.12*(1 if i<2 else -1)
    for a in (-1,1):
        for b in (-1,1):
            strip((x+a,y+b),(x+a*.45,y+b),.1,.014,shell_paint)
            strip((x+a,y+b),(x+a,y+b*.45),.1,.014,shell_paint)
    stencil('%d'%(i+1),x,y,.9,.014,jade_paint)
circle(0,0,2.75,.08,.013,honey_paint,24,.6)
save('bays','Four empty bays for samples and seed stock')

# Sample pod: a glass seed in a bronze cradle, with something growing in it.
post(0,0,0,.14,.56,steel,10)
post(0,0,.14,.44,.46,ivory,10)
post(0,0,.5,.08,.52,jade,10)
box(0,.47,.34,.36,.06,.2,ink)
box(0,.505,.36,.26,.02,.1,mint)
post(0,0,.58,.06,.4,soil,10)
plant(0,0,.62,.62)
dome=[(.46,.6),(.5,.95),(.36,1.3),(.1,1.45)]
for (r,z),(q,w) in zip(dome,dome[1:]):band(r,z,q,w,10,glass)
for k in range(5):
    a=72*k+36
    for (r,z),(q,w) in zip(dome,dome[1:]):rod(at(r+.02,a,z),at(q+.02,a,w),.022,bronze,4)
post(0,0,1.43,.07,.14,bronze,8)
save('pod','Sample pod with a living specimen')

# Inlay for the decks on the way: ring, dot and arrow along +Y.
for s in [-1,1]:
    strip((s*.62,-2.6),(s*.62,2.6),.07,.012,jade_paint)
    for j in range(3):box(s*.62,-1.9+1.9*j,.014,.14,.36,.02,warm)
for y in (-1.6,.6):
    circle(0,y,.3,.08,.012,jade_paint,12)
    plate([(.1*cos(tau*k/6),y+.1*sin(tau*k/6)) for k in range(6)],.012,jade_paint)
    plate([(-.28,y+.62),(0,y+.96),(.28,y+.62),(.28,y+.75),(0,y+1.09),(-.28,y+.75)],.012,honey_paint)
save('inlay','Lit inlay that leads to the landing')

# ---- The vehicle lift's deck (docs/HANGARS.md): the landing's, smaller. The origin is the
# middle of the lift, +Y points away from the landing, the boardwalk comes in at -Y.
grow=random.Random(518)
Q=9.0             # its edge; the parapet of tubs stands on the last 0.9 m
TUBS=14           # one of them is the way in
for r,q,N in [(0,3,8),(3,6,16),(6,Q,28)]:
    for i in range(N): sector(r,q,360*i/N,360*(i+1)/N,0,grow.choice([bleached,bleached,birch,shell]),.05)
for i in range(28): sector(0,Q,360*i/28,360*(i+1)/28,-.03,wood)
for q in (6,): circle(0,0,q,.07,.004,bronze,28)
band(Q,-.03,Q+.12,-.03,28,ivory); band(Q+.12,-.03,Q+.12,-.3,28,ivory)
band(Q+.12,-.3,Q-.02,-.3,28,jade); band(Q-.02,-.3,Q-.02,-.55,28,jade)
band(Q-.02,-.55,.01,-.55,28,ink)
circle(0,0,7.35,.1,.012,jade_paint,40,.7)
for i in range(12):
    a=30*i+15
    if 150<a<210: continue
    leaf(6.75,a,.95,.42,.013,jade_paint)
    leaf(6.9,a,.5,.12,.016,honey_paint)
for x,y in ((-4.85,-5.3),(4.85,-5.3),(4.85,5.3),(-4.85,5.3)):
    plate([(x+.2*cos(tau*k/8),y+.2*sin(tau*k/8)) for k in range(8)],.016,bronze)
    box(x,y,.02,.18,.18,.04,lamp)
stencil('LIFT  01',0,-6.6,.8,.014,jade_paint)
# The boardwalk, 2.2 m, over the lip of either deck.
for i in range(9):
    y=-Q-2.0+.245*(i+.5)
    box(0,y,-.036,3.44,.228,.08,[wood,oak,wood,birch][i%4])
for s in (-1,1):
    box(s*1.74,-Q-.92,-.17,.16,1.84,.34,ivory)
    box(s*1.74,-Q-.92,-.4,.12,1.84,.14,jade)
    for z in (.35,.68,1.04): rod((s*1.78,-Q-2.05,z),(s*1.78,-Q+.1,z),.045 if z>1 else .02,bronze,5)
    for y in (-Q-2.0,-Q-.95,-Q+.05): post(s*1.78,y,0,1.06,.05,steel,6)
    box(s*1.4,-Q-.9,.012,.08,1.2,.02,warm)
settle()
save('liftdeck','Round deck of the vehicle lift with a short boardwalk')

# Under it: a woven basket round the lift's shaft, and forked trunks round that.
N=16; B=6.95
band(B,-.5,B,-2.6,N,oak)
for i in range(N):
    a=360*i/N
    rod(at(B+.05,a,-2.6),at(B+.05,a,-.5),.09,bark,4)
    for z in (-.75,-1.45,-2.15):
        rod(at(B+.08 if i%2 else B+.02,a,z),at(B+.02 if i%2 else B+.08,a+360/N,z),.05,wood if z==-1.45 else bronze,3)
for k in range(9):
    a=40*k+20
    x,y=at(8.1,a)
    post(x,y,-2.6,1.55,.36,bark,7)
    for t in (-1,1):
        c,s=cos(rad(a)),-sin(rad(a))
        rod((x,y,-1.3),(x+1.1*t*c,y+1.1*t*s,-.5),.17,bark,5)
    rod((x,y,-1.3),at(7.1,a,-.5),.17,bark,5)
settle()
save('liftwell','Woven basket round the shaft of the vehicle lift, on forked trunks')

# The planted parapet for the smaller ring, +Y inwards: one of TUBS.
def tub(y0,y1,z0,z1,m,trim=0):
    w=lambda y:(Q-.47-y)*math.tan(math.pi/TUBS)-trim
    pts=[(x*w(y),y,z) for z in (z0,z1) for x,y in [(-1,y0),(1,y0),(1,y1),(-1,y1)]]
    shape(pts,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
tub(-.41,.36,0,.6,ivory,.02)
tub(-.44,.4,.6,.7,jade)
tub(-.43,.41,0,.1,steel)
tub(-.3,.27,.7,.72,soil,.12)
box(0,.385,.32,2.7,.03,.05,brass)
for x in (-1.1,1.1):box(x,.39,.17,.5,.04,.05,warm)
for x in (-1.8,-.6,.6,1.8):post(x,-.36,.6,.56,.03,bronze,5)
rod((-1.98,-.36,1.16),(1.98,-.36,1.16),.045,bronze,6)
for i in range(8):
    x,y=-1.55+.44*i,grow.uniform(-.16,.1)
    for k in range(7):
        a=2.4*k+i
        l,h=grow.uniform(.24,.42),grow.uniform(.24,.62)
        c,s=cos(a),.7*sin(a)
        shape([(x,y,.71),(x+l*.55*c-.07*s,y+l*.55*s+.07*c,.71+h),(x+l*.55*c+.07*s,y+l*.55*s-.07*c,.71+h),(x+l*c,y+l*s,.71+h*.86)],
              [(0,1,2),(1,3,2)],greens[(i+k)%5])
    if i%2:
        post(x,y,.7,.62,.014,greens[0],4)
        for k in range(5):
            a=tau*k/5
            shape([(x,y,1.3),(x+.1*cos(a-.4),y+.1*sin(a-.4),1.37),(x+.15*cos(a),y+.15*sin(a),1.4),(x+.1*cos(a+.4),y+.1*sin(a+.4),1.37)],
                  [(0,1,2),(0,2,3)],pink)
save('tub','Planted parapet of the smaller deck, with fern and fire orchid')
finish_kit()
