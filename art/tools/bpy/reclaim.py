"""Haven West reclamation yard. Blender 4.5, metres, Z up.
blender -b --python reclaim.py -- WestYard.blend
"""
import sys
import math
import random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, tube, finish, export, finish_kit, ivory, steel,
                         rim, ink, safety, navy, brass, warm, mint, piping)

yellow = finish("Crane enamel", "f6b526", .41, .32)
rust = finish("Torch scale", "924427", .81, .37)
teal = finish("Oxidised hull", "237576", .51, .38)
window = finish("Cab smoked glass", "193747", .14, .56)
red = finish("Obstruction lamp", "ff3916", .25, light=3)
rng = random.Random(193)

def save(key, title, x=0, y=0, z=0):
    export("reclaim", key, title, (x,y,z))

def bar(a,b,r,c,n=6):
    tube([a,b], r, c, n)

# North and south A frames. Imported twice, with the ladder on the outside.
for s in (-1,1):
    x=s*1.52
    box(x,0,.14,.96,1.18,.63,steel,.06)
    box(x,0,.56,.79,.91,.26,ink)
    box(x,0,.74,.8,.94,.11,yellow)
    box(s*.92,0,4.34,.48,.6,7.39,yellow,.025,roll=-s*9.3)
    box(s*.92,-.31,4.34,.24,.04,7.32,brass,roll=-s*9.3)
    for h in (1.02,1.32,1.62):
        box(s*(1.52-(h-.7)*.164),0,h,.51,.64,.16,ink,roll=-s*9.3)
    for k in range(3):
        z=2+k*1.76
        width=1.62-z*.163
        bar((s*width,0,z),(-s*(width-.29),0,z+1.76),.066,steel)
for i in range(15):
    box(0,-.41,.48+i*.44,.5,.07,.052,rim)
for s in (-1,1):
    box(s*.26,-.41,3.9,.065,.08,7.84,steel)
box(0,0,2,2.56,.41,.29,brass)
box(0,0,7.74,1.72,1.23,.46,steel)
box(0,0,9.6,.2,.2,.58,ink)
box(0,0,9.96,.17,.17,.22,red)
save("trestle","Bolted splayed crane legs with service ladder",0,8.5)

# Bridge includes open trusses, a clear rail below and a sign facing the port.
for side in (-1,1):
    x=.61*side
    for z in (8,9.32):
        box(x,0,z,.31,18.45,.24,yellow)
        box(x,0,z-.135,.36,18.45,.044,steel)
    for j in range(12):
        y=-9+j*1.5
        box(x,y+.75,8.66,.15,1.94,.159,yellow,tilt=40*(-1)**j)
        box(x,y,8.66,.148,.142,1.32,brass)
    for j in (-7,-3,3,7):
        box(x,j,7.77,.32,.79,.22,ink)
        box(x,j,7.64,.28,.68,.065,warm)
for i in range(9):
    box(0,2*i-8,8,1.18,.18,.13,steel)
box(0,0,7.86,.36,17.6,.42,ink)
box(0,0,7.64,.66,17.6,.077,rim)
box(-.87,0,8.68,.19,10.8,1.61,navy,.045)
box(-.977,0,8.02,.027,10.61,.075,yellow)
for s in (-1,1):
    for j in range(3):
        box(-.98,s*(4.44+.33*j),8.76,.03,.16,1.03,yellow,tilt=-23)
save("bridge","West Yard lattice bridge and illuminated single rail")

# Cantilever the operator's balcony from the south tower.
for y in (-.79,.79):
    box(.6,y,2.39,3.12,.21,.28,steel)
    box(-.42,y,2.24,.22,.23,.22,brass)
    bar((1.98,y,2.36),(.64,y,3.68),.082,brass)
    box(.27,y,-.16,2.4,.19,.17,steel)
box(0,0,0,2.1,2.2,.22,steel,.052)
box(0,0,.47,1.65,1.84,.83,yellow,.058)
box(0,0,1.44,1.56,1.78,1.17,window,.04)
box(0,0,2.12,1.94,2.05,.19,yellow,.032)
for s in (-1,1):
    for t in (-1,1):
        box(s*.78,t*.88,1.48,.088,.089,1.36,ink)
    box(0,s*.91,1.42,.073,.06,1.2,steel)
    box(s*.79,0,1.42,.06,.073,1.2,steel)
    box(s*.82,0,.49,.067,1.63,.21,navy)
    box(.86,s*.52,.5,.085,.34,.116,warm)
    for j in range(6):
        box(-.83,-.62+j*.25,.45,.065,.11,.46,ink)
    for h in (.44,.82):
        bar((-.95,s*1.04,h),(.95,s*1.04,h),.028,rim)
    for x in (-.94,0,.94):
        bar((x,s*1.04,0),(x,s*1.04,.85),.027,yellow)
save("cab","Bridge operator cab and maintenance balcony",2,-8.5,5.46)

box(0,0,0,1.63,1.68,.47,yellow,.056)
for s in (-1,1):
    bar((-.85,s*.48,0),(.85,s*.48,0),.29,steel,12)
    for t in (-1,1):
        bar((t*.8,s*.48,0),(t*.95,s*.48,0),.21,ink,10)
        bar((t*.94,s*.48,0),(t*.98,s*.48,0),.13,brass,8)
    box(.85,s*.25,.13,.07,.28,.077,warm)
save("trolley","Twin powered winch drums",0,0,7.34)

for r,z,h,c in [(.87,.1,.2,ink),(.86,.25,.14,yellow),(.67,.39,.14,steel),(.32,.55,.22,ink)]:
    bar((0,0,z-h/2),(0,0,z+h/2),r,c,16)
for s in (-1,1):
    for t in (-1,1):
        bar((s*.5,t*.43,.39),(s*.5,t*.43,.77),.075,yellow)
    box(s*.64,0,.48,.116,.33,.078,mint)
save("magnet","Four point lifting magnet",0,0,5)

for i in range(9):
    box(0,0,-.072-i*.131,1.73+rng.uniform(-.13,.15),1.36,.126,
        rng.choice([rust,steel,rim,teal]),roll=rng.uniform(-1,1))
for s in (-1,1):
    box(.55*s,0,-.59,.079,1.4,1.2,ink)
    box(0,.49*s,-.59,1.88,.065,1.2,brass)
save("bale","Strapped stack of sheared plates",0,0,4.99)

# Guarded transfer hoppers: leave the magnet path and the roadway clear.
box(0,0,.12,2.96,2.73,.56,steel,.058)
for s in (-1,1):
    box(1.38*s,0,.76,.18,2.7,1.04,teal,.037)
    box(1.38*s,0,1.32,.24,2.75,.14,rim)
    box(0,1.24*s,.67,2.76,.2,.83,navy)
    for j in range(6):
        box(1.49*s,-1.1+j*.44,.81,.064,.1,.95,steel)
        box(-1+j*.4,1.35*s,.78,.22,.033,.28,yellow,roll=28)
    for t in (-1,1):
        box(1.38*s,1.23*t,1.48,.19,.19,.29,ink)
        box(1.38*s,1.23*t,1.67,.17,.17,.11,warm)
for j in range(19):
    box(rng.uniform(-1,1),rng.uniform(-.98,.98),.49,.56,.33,.33,
        rng.choice([rim,rust,steel]),roll=rng.randint(-24,24),tilt=rng.randint(-32,32))
box(0,0,.68,2.1,1.76,.16,ink)
save("hopper","Impact-lined sorting hopper with striped lips",0,5.85)

# Retired orbital tug cut longitudinally. Open upper quadrant reveals ribs.
for i in range(12):
    a=math.radians(i*30)
    if i in (0,1,2,11): continue
    y,z=1.46*math.cos(a),1.75+1.46*math.sin(a)
    for x in (-1.86,-.17,1.58):
        box(x,y,z,1.59,.136,.756,ivory if x<1 else teal,.013 if x<0 else 0,tilt=i*30)
for x in (-2.74,-1.02,.68,2.51):
    for i in range(12):
        a=math.radians(i*30)
        box(x,1.36*math.cos(a),1.75+1.36*math.sin(a),.129,.173,.736,
            steel if x<2 else yellow,tilt=i*30)
save("hull","Stripped orbital tug with exposed pressure frames",7,7.5)

for x in (-2,1.6):
    box(x,0,.23,.54,3.53,.62,ink,.055)
    for s in (-1,1):box(x,s*1.14,.64,.53,.38,.98,brass,tilt=-s*31)
for i in range(5):
    y=-.72+i*.36
    bar((-2.72,y,1.06),(2.73,y,1.06),.158,steel if i%2 else rust,10)
    for x in (-2.71,-.95,2.72):
        bar((x-.042,y,1.06),(x+.042,y,1.06),.194,rim,8)
for x in (-2.61,2.42):
    for z in (1.49,2.06):
        box(x,-.5,z,.28,1.04,.48,navy)
        box(x+.15,-.5,z,.054,.91,.22,ink)
        box(x+.19,-.42,z,.032,.24,.08,mint)
bar((-2.94,-.63,2.56),(2.88,-.63,2.56),.075,safety)
save("manifold","Dismantling cradles, fuel headers and avionics",7,7.5)

# Corrugated lockups and spare stock.
for k,c in enumerate([teal,rust]):
    z=.91+k*1.83
    x=k*.36
    box(x,0,z,4.57,1.89,1.73,c,.039)
    for s in (-1,1):
        for j in range(17):
            box(x-2+j*.25,s*.95,z,.105,.09,1.58,c)
        for t in (-1,1):
            box(x+2.26*t,s*.96,z,.14,.13,1.82,steel)
            box(x,s*.96,z+.82*t,4.62,.14,.12,rim)
            box(x+2.32*t,s*.42,z,.072,.79,1.51,navy)
            box(x+2.38*t,s*.42,z,.052,.074,1.41,rim)
        box(x-1.37,s*1.015,z+.33,1.22,.06,.44,ivory)
save("lockups","Stacked marine freight lockers",6.56,-9)

for j in range(7):
    x=-3+j
    box(x,0,.89,.109,.14,2.14,steel)
    box(x,0,1.96,.144,.16,.094,brass)
for j in range(3):
    box(-2+j*2,0,.48,1.91,.1,1.11,teal)
for z in (1,1.86):
    box(0,0,z,6,.14,.1,rim)
for j in range(30): box(-2.9+j*.2,0,1.43,.024,.045,.8,steel)
save("fence","Louvred reclaim perimeter panel",7,10.3)

for s in (-1,1):
    for t in (-1,1):
        box(s*1.05,t*1.05,.04,.52,.14,.047,yellow)
        box(s*1.24,t*.83,.04,.14,.52,.047,yellow)
    box(s*1.39,0,.24,.12,.146,.73,steel)
    box(s*1.39,0,.65,.14,.16,.14,mint)
    box(s*1.39,0,.43,.138,.16,.094,yellow)
save("mark","Recovery point deck markings and locator lamps",4,0)

# Salvageable engine. Keep the red/ivory torn fin and a dark exposed impeller.
stripe=finish("Rescue stripe","c63a26",.49,.26)
for x,x2,r,c in [(-.84,.59,.49,steel),(-.72,-.59,.54,rust),(-.36,.33,.56,ivory),
                  (.03,.21,.572,stripe),(.53,.75,.55,rim),(.74,.78,.464,ink),(.76,.91,.163,brass)]:
    bar((x,0,.57),(x2,0,.57),r,c,16)
for j in range(12):
    a=math.tau*j/12
    box(.81,.303*math.cos(a),.57+.303*math.sin(a),.066,.31,.051,steel,tilt=j*30,roll=23)
    box(-.52,.508*math.cos(a),.57+.508*math.sin(a),.29,.071,.084,brass if j%3==0 else rust,tilt=j*30)
for s in [-1,1]:
    box(-.16,s*.52,.16,1.54,.24,.21,ink,.026)
    for i in range(3):
        bar((-.89,s*(.29+i*.095),.42),(-.51,s*(.61+i*.095),.14),.053,rim)
for y,z,h,c in [(.26,1.19,.43,ivory),(.385,1.43,.14,stripe),(.46,1.58,.18,ivory)]:
    box(-.24,y,z,.56,.09,h,c,tilt=-27)
for j in range(6):
    box(rng.uniform(-.74,.64),rng.choice([-1,1])*rng.uniform(.71,.94),.09,
        .31,.13,.09,rng.choice([steel,ivory,teal,rust]),roll=rng.randrange(-17,17))
save("engine","Recoverable impeller with damaged cowling and torn tailplane",4,0)

# Bins of sorted lengths await the next furnace run.
for s in (-1,1):
    box(0,.61*s,.32,2.86,.09,.74,teal,.025)
    box(1.4*s,0,.34,.12,1.21,.68,steel)
    box(0,.61*s,.74,2.89,.13,.085,yellow)
    for j in range(6):
        box(-1.29+j*.51,.66*s,.37,.08,.08,.65,steel)
for j in range(19):
    y=rng.uniform(-.4,.4)
    x=rng.uniform(-.24,.24)
    z=.5+j*.034
    if j%3==0:
        bar((x-1,y,z),(x+1,y,z+.12),.11,[rim,rust,brass][j%5%3],8)
    else:
        box(x,y,z,1.76,.24,.094,rng.choice([rust,rim,navy,ink]),roll=rng.randint(-10,10),tilt=rng.randint(-20,20))
save("stock","Reclaimed pipe stock in a slotted stillage",9,-4)
finish_kit()
