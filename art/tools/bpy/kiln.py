"""Haven Port living quarters and the Kiln League. Blender 4.5.
Run --background --python kiln.py [-- scene.blend]. Metres, +Y faces arrivals.
"""
import sys, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from station_kit import (box, tube, shaft, shape, frame, finish, export, finish_kit, rows, ivory, rim,
                         steel, ink, navy, safety, brass, warm, mint, piping)
red=finish('Kiln oxide','a13c23',.49,.32)
rust=finish('Burnt iron','67291f',.64,.35)
sand=finish('Sandstone enamel','d3c4a7',.53,.12)
glass=finish('Smoked blue','254354',.16,.44)
pine=finish('Packing pine','ac7546',.76)
canvas=finish('Saffron canvas','e9ae50',.79)
copper=finish('Copper stock','c75f34',.38,.62)
coal=finish('Coal','272630',.92)
hot=finish('Molten charge','ff7711',.3,light=4)
amber=finish('Pilot lamp','ffa23e',.37,light=1.8)
linen=finish('Bunk linen','59828c',.93)

def rod(p,q,r,c,n=6): tube([p,q],r,c,n)
def post(x,y,z,h,r,c,n=8): rod((x,y,z),(x,y,z+h),r,c,n)
def save(name,title,x,y,group='kiln'):
    export(group,name,title,(x,y,0))
    rows[-1]['source']='tools/bpy/kiln.py'
def panel(points,y,d,c):
    n=len(points)
    shape([(x,v,z) for v in (y-d/2,y+d/2) for x,z in points],
          [tuple(range(n)),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],c)

# Haven: full-width through aisle, paired recessed entryways, utility spine.
box(0,0,3.13,7.17,7.17,.51,ivory)
box(0,0,3.48,6.83,6.83,.25,ink)
box(0,0,.011,7.12,7.18,.123,steel)
for s in [-1,1]:
    box(3.39*s,0,1.38,.23,7,3.16,sand)
    box(0,3.43*s,2.7,7,.37,.56,ivory)
    box(0,3.67*s,2.91,2.92,.14,.48,ink)
    box(0,3.73*s,2.51,2.98,.88,.18,steel)
    box(0,4.1*s,2.41,2.1,.13,.062,warm)
    box(1.86*s,0,3.77,1.28,4.61,.43,sand)
    for j in range(8): box(1.86*s,-1.72+.47*j,4,1.07,.18,.06,ink)
    post(2.72*s,2.5*s,3.48,1.76,.039,steel)
    post(2.72*s,2.5*s,5.19,.17,.058,amber)
    for t in [-1,1]:
        box(2.32*t,3.43*s,1.37,2.24,.24,3.04,sand)
        box(1.21*t,3.52*s,1.21,.23,.39,2.49,navy)
        box(1.21*t,3.73*s,1.28,.114,.05,2.22,brass)
        box(2.38*t,3.58*s,1.92,1.79,.105,.61,glass)
        box(2.38*t,3.65*s,2.15,1.72,.06,.063,warm)
        for j in range(4): box(2.38*t,3.66*s,.41+j*.13,1.38,.083,.064,steel)
        box(3.22*t,3.54*s,1.49,.19,.31,3.05,rim)
    for j in range(5):
        y=(j-2)*1.36
        box(3.53*s,y,1.92,.18,1.27,.65,glass)
        box(3.56*s,y+.63,1.35,.22,.1,2.99,steel)
        box(3.25*s,y,1.92,.09,1.28,.57,navy)
    box(3.57*s,0,.19,.22,7,.49,steel)
    box(3.58*s,0,2.37,.2,7,.15,brass)
    box(1.04*s,0,.078,.054,7.01,.008,brass)
    box(s*1.83,0,2.79,.32,6.61,.15,steel)
    box(s*1.83,0,2.7,.16,6.22,.044,warm)
save('residence','Haven double-ended crew block',-24,0,'port')

for s in [-1,1]:
    x=s*2.48
    for a in [-1,1]:
        for b in [-1,1]: post(x+a*.55,b*1.19,0,2.43,.055,steel)
    for h in [.38,1.54]:
        box(x,0,h,1.21,2.51,.13,steel)
        box(x,0,h+.13,1.14,2.34,.17,linen)
        box(x,.83,h+.26,.77,.49,.14,ivory,.05)
        box(x,-.7,h+.24,1.16,.71,.13,brass)
        box(x,1.18,h+.67,.89,.049,.075,warm)
        rod((x-.57*s,-1.14,h+.41),(x-.57*s,.35,h+.41),.025,rim)
    for j in range(5): box(x-.61*s,.67,.25+j*.31,.087,.53,.068,brass)
    for a in [-1,1]:
        box(x,2.36*a,1.12,1.38,.92,2.11,navy,.045)
        for k in [-1,1]:
            box(x-.71*s,2.36*a+.218*k,1.11,.052,.41,1.99,rim)
            for j in range(3):box(x-.75*s,2.36*a+.218*k,1.76+j*.068,.028,.29,.035,ink)
            box(x-.75*s,2.36*a+.218*k,1.12,.038,.16,.064,mint)
save('bunks','Four berths with individual lamps and lockers',-16,0,'port')

for s in [-1,1]:
    x=s*2.4
    box(x,0,.86,1.41,2.26,.14,pine,.035)
    box(x,0,.46,.52,1.66,.72,navy)
    for t in [-1,1]:
        box(x,t*1.49,.49,1.53,.48,.166,linen,.03)
        for k in [-1,1]: post(x+.53*k,t*1.49,.02,.42,.062,steel)
        for k in [-1,1]:
            post(x+.32*k,t*.78,.938,.028,.18,ivory,8)
            post(x+.34*k,t*.48,.94,.19,.079,brass)
        box(x,2.6*t,.55,1.52,.91,1,navy)
        box(x,2.6*t,1.09,1.63,1.02,.1,rim)
        box(x+.43*s,2.61*t,1.49,.52,.56,.71,steel)
        box(x+.15*s,2.61*t,1.58,.048,.37,.31,mint)
        for k in range(3): post(x-.26*s,t*2.6+(k-1)*.21,1.16,.21,.087,ivory)
save('mess','Crew mess with breakfast booths and brewing stations',-8,0,'port')


# Gantry. The near truss carries the name panel and split ingot insignia.
for x in [-4.48,4.48]:
    for y in [-.91,.91]:
        box(x,y,2.89,.49,.48,6.14,red,.036)
        box(x,y,.65,1.08,.91,1.67,ivory,.067)
        box(x,y,.18,1.22,1.04,.42,steel)
        for z in [1.61,3.58,5.88]: box(x,y,z,.64,.59,.23,rust)
    for j in range(4):
        y=.85*(-1)**j
        rod((x,y,1.35+j*1.08),(x,-y,2.43+j*1.08),.14,red,4)
    for y in [-.89,.89]:
        rod((x,y,3.38),(x*.69,y,4.98),.18,rust,4)
    for s in [-1,1]:
        box(x+s*.28,1.183,3.14,.043,.061,2.89,rim)
for s in [-1,1]:
    for h in [4.82,6.07]:
        box(0,s*.91,h,9.67,.41,.3,red,.03)
    for i in range(10):
        box(-3.88+i*.86,s*.91,5.45,.18,.23,1.53,red,roll=35*(-1)**i)
    box(1.24,s*1.09,5.46,3.66,.19,1.21,red)
    for x in [-2.1,2.1]:
        box(x,.85*s,4.59,1.24,.36,.18,ink)
        box(x,.85*s,4.49,.86,.28,.063,amber)
for x in [-4.44,-3,-1.5,0,1.5,3,4.44]: box(x,0,5.97,.14,2.1,.16,rust)
save('gate','Riveted red oxide transfer gantry',0,-12)

for side in [-1,1]:
    for x in [-3.91,-2.84]:
        panel([(x+.64,3.22),(x+.87,4.0),(x-.34,7.6),(x-1.21,7.46),(x-.16,4.15)],side*1.26,.24,red)
        panel([(x+.15,4.47),(x+.66,4.73),(x+.05,6.57),(x-.37,6.33)],side*1.39,.036,ivory)
    for x in [-4.46,-2.6,-1.21,0,1.36,3.15,4.48]:
        for z in [4.89,6.05]:
            shaft(x,side*1.18,z,.064,.105,steel,6)
    for x in [-4.46,4.46]:
        for z in [1.63,3.58]:
            for t in [-1,1]: shaft(x+.18*t,side*1.23,z,.071,.077,steel,6)
    for z in [4.76,4.94]:
        tube([(4.41,side*.28,3.1),(4.2,side*.28,z-.56),(2.5,side*.28,z-.95),(1.1,side*.28,z-.2)],.049,ink,6)
save('crest','League double ingot crest and fastener kit',11,-12)

# Walk-in forge bays with a northlight roof and a wide opening.
box(0,0,-.046,10.77,8.72,.207,steel)
box(0,-4.18,2.34,10.48,.31,5,ivory)
for s in [-1,1]:
    box(s*5.16,0,2.31,.32,8.55,5,ivory)
    box(s*4.37,4.13,1.97,1.83,.34,4.38,sand)
    box(s*4.41,4.32,1.02,1.73,.12,1.92,steel)
    box(s*3.48,4.25,2,.34,.57,4.16,rust)
    box(s*3.44,4.55,2,.09,.06,3.72,brass)
    for y in [-4,0,4]:
        box(5.36*s,y,2.29,.19,.34,5.05,steel)
    for z in [.38,3.88]:
        box(s*5.36,0,z,.19,8.51,.27,rim)
    for j in range(3):
        box(s*4.45,4.46,2.4+.164*j,1.42,.17,.069,rim)
    box(s*3.94,0,.068,.1,8.14,.012,brass)
    box(s*1.51,0,.068,.073,8.24,.012,brass)
    box(s*2.03,3.91,3.71,1.74,.35,.079,amber)
box(0,4.16,4.13,10.67,.59,.65,steel,.061)
box(0,4.49,4.24,8.26,.09,.48,rust)
for j in range(3):
    x=-5.31+3.54*j
    panel([(x,4.39),(x+3.54,4.39),(x+3.54,5.03),(x,6.31)],0,8.57,ivory)
    box(x+1.77,0,5.69,3.88,8.97,.2,steel,roll=20)
    box(x,0,5.33,.16,8.81,2.02,rim)
    for t in [-1,1]:
        box(x+.84,t*4.31,5.32,1.52,.13,.39,glass)
        box(x+.84,t*4.4,5.38,1.45,.044,.067,amber)
        box(x+.84,t*4.41,5.32,.067,.07,.52,rim)
for y in [-3,0,3]:
    box(0,y,4.29,10.02,.27,.31,ink)
    for x in [-2.4,2.4]: box(x,y,4.11,3.14,.16,.075,warm)
for s in [-1,1]:
    for j in range(4):
        y=1.95*j-2.94
        box(s*5.34,y,2.52,.11,1.76,1.33,ink)
        box(s*5.42,y,2.52,.065,1.57,1.12,glass)
        box(s*5.466,y,2.93,.047,1.48,.08,amber)
        box(s*5.47,y,2.6,.045,.065,1.09,steel)
    box(s*4.93,0,.56,.22,7.99,1.04,rust)
    box(s*4.94,0,1.16,.22,7.99,.12,brass)
    for j in range(5):
        box(3.47*s,4.58,.4+.54*j,.135,.05,.26,ink)
save('works','Three-bay northlight production shed',0,11)

# Firebrick lining, molten bath and overhead flue.
box(0,0,.21,3.25,1.95,.42,rim,.052)
box(0,0,1.95,3,1.74,3.48,rust,.08)
box(0,.89,1.97,2.61,.12,2.6,ink)
box(0,.994,1.76,2.1,.09,1.68,red)
box(0,1.06,1.74,1.91,.05,1.36,hot)
for s in [-1,1]:
    box(s*1.27,.99,1.71,.29,.28,2.77,rim)
    for j in range(6): box(s*1.13,1.1,.86+j*.318,.211,.21,.274,copper)
    for y in [-.59,.62]: post(s*1.43,y,.5,3,.117,steel)
for z in [.63,2.72,3.35]: box(0,.18,z,3.26,1.94,.19,steel)
for j in range(8): box(j*.28-.98,1.07,3.02,.17,.053,.25,ink)
box(0,1.51,.84,2.71,1.06,.31,steel)
box(0,1.52,1.021,2.57,.86,.09,hot)
for s in [-1,1]: box(s*1.28,1.53,1.05,.13,1.04,.34,rim)
post(0,0,3.53,4.76,.62,steel,12)
for h in [3.67,6.2,7.59,8.23]: post(0,0,h,.22,.74,red,12)
post(0,0,8.45,.05,.56,ink)
for i in range(6):
    box(-.84+.34*i,1.165,2.42,.296,.19,.26,steel)
for s in [-1,1]:
    for i in range(2):
        z=1.46+i*.48
        rod((s*.99,1.13,z),(s*1.45,1.34,z),.081,brass)
    box(s*1.17,1.18,2.98,.25,.19,.29,ink)
    box(s*1.17,1.29,2.98,.164,.029,.19,amber)
for i in range(12):
    box(-1.1+i*.19,2.058,.753,.087,.063,.142,brass)
save('furnace','Open hearth and banded exhaust stack',11,11)

# Stacks of strapped copper pigs.
for j in range(4):box(0,-.54+j*.36,.14,2.34,.29,.22,pine)
for i in range(3):
    for j in range(4-i):
        x=(j-(3-i)/2)*.54
        panel([(x-.26,.257+i*.261),(x+.26,.257+i*.261),(x+.194,.493+i*.261),(x-.19,.493+i*.261)],0,1.39,copper)
        box(x,.705,.374+i*.261,.21,.014,.048,brass)
for y in [-.4,.4]:
    tube([(-1.14,y,.18),(-1.12,y,.47),(-.57,y,1.067),(.57,y,1.067),(1.12,y,.47),(1.14,y,.18)],.072,ink,4)
save('stock','Copper pigs on banded pallets',16,11)

# Quarry handoff, sized for a standard freight pallet.
box(0,0,.26,2.24,1.38,.54,steel)
for s in [-1,1]:
    box(0,s*.683,.59,2.23,.085,.64,rust)
    box(0,s*.698,.89,2.37,.12,.09,safety)
    box(s*1.09,0,.58,.09,1.39,.63,red)
    for i in range(5):
        box(-1.08+i*.54,s*.72,.46,.081,.09,.78,steel)
for j in range(4):
    for i in range(6):
        box(-.88+i*.35,-.456+j*.31,.763+.098*math.sin(i+j),.411,.341,.39,coal if (i+j)%3 else rust,.052,roll=i*31+j*51)
save('skip','Quarry transfer skip with unprocessed ironstone',20,35)

# The client moves cleats and charges separately. Top at 6.56 - .25*x.
for j in range(4):
    x=8.25-j*5.5
    h=6-.25*x
    box(x,0,h,5.68,2.31,.62,steel,roll=14.036)
    box(x,0,h+.45,5.68,1.75,.21,coal,roll=14.036)
    for s in [-1,1]:
        box(x,s*1.12,h+.27,5.68,.23,.94,sand,roll=14.036)
        box(x,s*1.18,h-.19,5.67,.16,.13,rust,roll=14.036)
        for i in range(4):
            k=x-2.04+1.36*i
            box(k,s*1.265,6.33-.25*k,.13,.082,1,steel,roll=14.036)
            box(k,s*1.19,6.84-.25*k,.108,.29,.14,safety,roll=14.036)
        box(x,s*1.32,h+.23,.41,.09,.11,amber,roll=14.036)
        rod((x-2.75,s*1.1,h+.11),(x+2.75,s*1.1,h-1.265),.058,ink)
for x in [-10.84,10.84]:
    shaft(x,0,5.98-.25*x,.459,2.83,ink,10)
    shaft(x,0,5.98-.25*x,.272,2.99,safety,8)
save('incline','Ore transfer line with return hoses and roller mounts',-4,22)

# Four metre retaining wall with an armoured toe, guards and joint covers.
box(0,0,1.37,4.02,.59,3.48,steel)
box(0,0,3.15,4.06,.91,.21,rust,.035)
box(0,0,.18,4.03,1.06,1.08,sand)
for x in [-1.87,1.87]:
    box(x,0,1.83,.26,.94,3.24,red,.038)
    box(x,0,.52,.43,1.25,1.88,rim)
    box(x,0,3.44,.35,.95,.1,steel)
for s in [-1,1]:
    for x in [-.85,.85]:
        box(x,s*.32,1.77,1.62,.12,2.36,sand,.034)
        box(x,s*.39,2.42,1.62,.03,.27,red)
        for i in [-1,1]:
            for z in [.96,2.81]:
                shaft(x+i*.66,s*.411,z,.048,.048,steel,6)
    for z in [3.48,3.76]:
        box(0,s*.22,z,4.04,.076,.077,ink)
    for x in [-1.87,0,1.87]:
        box(x,s*.22,3.5,.078,.075,.58,steel)
    box(0,s*.44,2.96,.62,.15,.18,ink)
    box(0,s*.53,2.93,.47,.03,.079,amber)
save('rampart','League perimeter with riveted cladding and marker lamps',28,22)

for w,key in [(1,'pier'),(2,'join')]:
    box(0,0,1.45,w,.89,3.89,rust,.045)
    box(0,0,.47,w,1.19,1.69,sand)
    box(0,0,3.44,w,1.12,.22,steel)
    for s in [-1,1]:
        box(0,s*.46,2.23,w-.18,.097,1.84,red,.041)
        box(0,s*.56,3.39,w*.53,.054,.087,amber)
        for j in range(5):
            box(0,s*.54,2.35+j*.121,w*.6,.085,.063,steel)
    save(key,'Armoured perimeter expansion joint',28+w*2,32)

# Feed elevator, chain guides, inspection ladder and ground-level intake.
box(0,0,4.46,1.52,1.8,9.38,ink)
for s in [-1,1]:
    for t in [-1,1]:
        box(.87*s,t,4.49,.23,.28,9.59,red)
        box(.87*s,t,.39,.45,.46,1.48,sand)
    for i in range(6):
        box(0,s*.956,.94+1.44*i,1.49,.16,1.37,sand)
        box(0,s*1.047,1.36+1.44*i,1.48,.03,.22,rust)
    box(s*.36,-1.28,4.55,.079,.08,8.9,safety)
    box(s*1.02,0,4.75,.1,1.38,8.3,steel)
    box(s*.89,1.63,.72,.13,1.39,1.39,safety)
for i in range(26):box(0,-1.28,.41+.33*i,.72,.08,.067,safety)
box(0,1.69,.45,1.77,1.27,.91,steel)
box(0,2.29,.65,1.91,.14,.94,red)
box(0,1.64,.92,1.62,1.01,.1,coal)
box(0,0,9.5,2.68,2.82,.61,rust)
for s in [-1,1]:
    box(0,s*1.44,9.5,1.37,.09,.13,amber)
    box(.88*s,0,9.98,.32,2.62,.42,steel)
save('elevator','Bucket elevator with feed grate and access ladder',35,22)

# Ore bunker and guarded discharge. Open centre catches moving ore.
for s in [-1,1]:
    box(s*1.24,0,1.27,.19,3.04,2.84,red)
    box(0,s*1.46,1.27,2.48,.18,2.84,sand)
    box(0,s*1.53,2.61,2.79,.23,.26,safety)
    box(s*1.29,0,2.61,.23,2.99,.26,safety)
    for x in [-1,0,1]:
        box(x,s*1.59,1.28,.15,.14,2.66,steel)
        box(x,s*1.68,2.23,.115,.04,.19,amber)
    box(0,s*1.59,.25,2.64,.18,.44,rust)
box(0,0,.87,2.47,2.82,1.83,coal)
for i in range(25):
    box(.41*(i%5-2),.49*(i//5-2),1.79+.17*math.cos(i),.47,.5,.41,coal if i%3 else rust,.067,roll=i*13)
save('bunker','Receiving hopper and crushed ore stock',39,22)

# Inspection station mounted on the main gate.
for s in [-1,1]:
    x=s*4.48
    box(x,1.49,1.12,.58,.26,.88,steel,.042)
    box(x,1.63,1.32,.49,.06,.29,ink)
    for j in range(3):
        box(x,1.675,1.25+.074*j,.32-.054*j,.016,.025,mint)
        box(x+.14*(j-1),1.66,1.02,.081,.04,.061,amber if j==0 else safety)
    for t in [-1,1]:
        for j in range(4):
            shaft(x+.29*t,1.25,1.84+.76*j,.091,.089,ink,6)
    tube([(x+.45*s,1.29,1.72),(x+.45*s,1.29,3.94),(s*3.1,1.26,4.32),(s*1.7,1.2,4.36)],.061,steel)
    for j in range(3):
        box(s*(3.43+.63*j),1.81,.49,.114,.112,1.15,safety)
    for z in [.61,1.01]:box(4.06*s,1.81,z,1.37,.11,.108,safety)
save('scanner','Gate reader housings, conduits and guard rails',44,22)
for s in [-1,1]:
    for t in [-1,1]:
        box(s*1.27,t*.93,2.93,.28,.28,6.47,red)
        box(s*1.27,t*.93,.48,.57,.55,1.24,ivory,.048)
    for j in range(2):
        base=1.03+j*2.41
        for k in [-1,1]:
            rod((-1.27*k,s*.93,base),(1.27*k,s*.93,base+2.39),.12,rust,4)
            rod((s*1.27,-.93*k,base),(s*1.27,.93*k,base+2.39),.112,red,4)
        box(0,s*.93,base,2.71,.26,.17,steel)
box(0,0,6.07,3.18,2.71,.31,steel)
box(0,0,5.89,2.73,2.5,.11,brass)
save('trestle','Cross-braced belt trestle',22,10)

# Quarry beds with alternating cut and fractured strata.
import random
rng=random.Random(82)
sandstone=finish('Ferric sandstone','a05e3e',.9)
ochre=finish('Pale overburden','ca9568',.89)
for j in range(6):
    for k in range(6):
        y=-15+6*k+rng.uniform(-.28,.28)
        h=j*2.13
        x=5.6-j*2.1+rng.uniform(-.38,.38)
        pts=[]
        for z in [h-2.78,h+2.07]:
            for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                pts.append((-6.7 if u<0 else x+rng.uniform(-.59,.59),y+v*3.53,z+rng.uniform(-.35,.31)))
        shape(pts,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],[sandstone,ochre,piping][(j+k//3)%3])
        box(x-.9,y,h+1.69,2.23,5.97,.22,ochre,roll=rng.uniform(-9,9))
save('benchcut','Stepped ironstone quarry face',-32,20)

# Sand-coloured yard awning, vented lockers, mast lamps.
for x in [-3,3]:
    for y in [-2,2]:
        post(x,y,-.18,4.07,.067,steel)
        post(x,y,.02,.84,.116,brass)
        post(x,y,3.86,.16,.108,amber)
for j in range(8):
    x=j*.75-3
    z=lambda u:3.12+.071*u*u
    for a in [-1,1]:
        p=[(x,0,z(x)),(x,2*a,z(x)+.19),(x+.75,2*a,z(x+.75)+.19),(x+.75,0,z(x+.75))]
        shape(p+[(u,v,w-.06) for u,v,w in p],[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],canvas)
for x in [-2.82,2.82]:box(x,0,3.66,.14,4.27,.15,steel)
save('shade','Freight inspection awning',-15,-12)

# Flat-bed transport, roll hoop and rear load bed.
box(0,0,.72,2.53,4.91,.54,steel,.12)
box(0,1.48,1.24,2.49,1.92,.82,ivory,.11)
box(0,2.45,.78,2.74,.23,.31,ink,.038)
for s in [-1,1]:
    box(.89*s,2.45,1.22,.52,.17,.31,warm)
    for y in [-.69,1.16]:post(s*1.09,y,.94,1.96,.083,steel)
    box(s*.55,-.44,1.61,.83,.26,1.04,coal,.092)
    box(s*.55,.04,1.19,.83,.88,.21,ink)
    box(s*1.16,-1.59,1.23,.16,2,.51,sand)
    box(s*1.14,.29,1.12,.21,1.75,.36,ivory)
    for y in [-1.63,1.61]:
        rod((s*.84,y,.56),(s*1.42,y,.56),.563,ink,12)
        rod((s*1.41,y,.56),(s*1.46,y,.56),.33,rim,10)
        rod((s*1.45,y,.56),(s*1.51,y,.56),.18,rust,8)
box(0,.21,2.88,2.46,2.24,.19,sand,.05)
box(0,.19,2.98,2.31,.22,.12,amber)
box(0,1.13,2.56,2.23,.11,.134,ink)
box(0,-1.62,1.02,2.28,1.91,.19,ivory)
for i in range(6):box(0,2.461,.98+.092*i,1.12,.074,.046,steel)
for s in [-1,1]:
    for y in [-1.63,1.61]:
        for j in range(6):
            a=math.tau*j/6
            box(s*1.524,y+.219*math.sin(a),.56+.219*math.cos(a),.056,.081,.081,steel)
    box(s*1.21,1.58,1.69,.13,1.71,.126,red)
    box(s*1.21,-1.62,1.37,.12,1.87,.105,red)
    box(s*1.24,.74,.55,.27,.71,.082,rim)
save('truck','Heavy ingot carrier with roll cage',22,-8)

# Yard pipework, shop floor reinforcement, stack manifolds and working lamps.
for s in [-1,1]:
    for y in [-3,0,3]:
        post(s*4.74,y,.04,4,.09,rust)
        barpts=[(s*4.74,y,3.52),(s*4.23,y,4.03),(s*3.8,y,4.03)]
        tube(barpts,.075,brass,6)
    for k in range(2):
        y=4.52+k*.18
        tube([(s*5.13,y,.12),(s*5.13,y,3.91),(s*4.66,y,4.52),(s*3.2,y,4.52)],.114 if k==0 else .069,ink,8)
    for z in [.58,1.22,3.28]:
        post(s*5.13,4.52,z,.13,.155,rim)
    box(s*3.58,4.55,1.51,.144,.18,.56,steel)
    box(s*3.58,4.65,1.65,.112,.04,.16,mint)
    for j in range(8):
        box(s*3.15,-3.6+j,.068,1.09,.067,.013,ink)
save('pipes','Shop floor utility risers and overhead feeds',0,34)
finish_kit()
