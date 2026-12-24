"""Haven Station. Blender 4.5 -b --python art/tools/bpy/orbital.py
Blender X, Y, Z become game -X, Z, Y. Dimensions in metres.
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, tube, shaft, frame, shape, export, finish_kit, finish,
                         steel, ink, rim, navy, ivory, warm, mint, brass, safety)

amber = finish('Signal yellow', 'ff9321', .31, light=.94)
window = finish('Lantern glass', 'ffcd86', .44, light=.54)
blue = finish('Dusk glass', '6595ae', .46, light=.31)
glass = finish('Smoked blue', '254354', .16, .44)
pv = finish('Silicon', '304682', .28, .26)
cell = finish('Inverted cell', '435b94', .34, .21)
deck = finish('Landing plate', '697887', .76, .12)
sand = finish('Sandstone enamel', 'd3c4a7', .53, .12)
teal = finish('Sea green', '268e90', .52)
red = finish('Obstruction lamp', 'ff4420', .4, light=2)
sides = (-1, 1)


def save(key, description):
    export('orbital', key, description, (0, 0, 0))


def drum(x, y, z, radius, height, mat, n=12):
    tube([(x,y,z-height/2), (x,y,z+height/2)], radius, mat, n)


def stripe(x, y, z, length, width, angle, mat, thick=.012):
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    pts = [(x+i*length*c-j*width*s, y+i*length*s+j*width*c, z+k*thick)
           for k in (-1,0) for i,j in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
    shape(pts, [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)


# Continuous silhouette. Keep the inside faces flat. The shoulder castings
# wrap the spar and end in projecting cheek lights outside the opening.
box(0,-.5,-3.02,62,49,5.96,steel)
box(0,-.5,17,62,49,4,ink)
box(0,-28.3,7,62,7.4,23,navy,.7)
box(0,24,17,60,1.6,5.6,navy,.18)
box(0,24,-3,60,1.6,5.9,ink,.2)
for z in (-.6,14.65):
    box(0,24.9,z,60,.35,.72,mint)
for s in sides:
    x = 36*s
    box(x,1,7,11,60,26,steel,2)
    box(s*31,0,7,1,50,17,ink)
    for z in (-2,16):
        box(x,1,z,11.2,62,8,sand,1.3)
        box(x,30,z,11.96,3,6.7,brass,.8)
    box(x,31,7,10,2,14,navy,.65)
    box(s*30.73,28,7,1.4,8,15,navy)
    box(s*30.75,32,7,1.35,.4,15,amber)
    for z in (1,4,7,10,13):
        box(s*30.1,28,z,.2,4.7,.48,amber)
    for k in sides:
        box(x,32.25,7+k*2,1.75,.65,5.9,amber,roll=k*s*44)
    box(s*54,-5,7,26,10,6,rim,.65)
    box(s*54,-5,7,21,10.4,3,navy)
    box(s*54,.35,7,17,.45,.7,amber)
    box(s*82,-5,7,38,11,8,steel,1)
    box(s*82,.5,7,35,1,4,ivory,.4)
    box(s*82,1,7,30,.45,1.65,amber)
    for k in sides:
        box(s*82,-5+k*32,7,36,54,1.35,pv)
        box(s*82,-5+k*32,7,2,54,3,rim)
        box(s*82,-5+k*58,7,36,2,2,ivory)
    box(99*s,-5,7,6,13,22,brass,1)
    box(99*s,-5,7,6.4,13.4,13,navy,.8)
    box(99*s,-5,18,3,4,1.2,red)
# Keel and lantern. Octagonal collars, flared ends and a narrow waist.
box(0,-5,-9,40,32,7,navy,1.9)
box(0,-5,-14,24,24,6,ivory,1)
for z,r,h,m in [(-19,11,6,steel),(-23,10,3,brass),(-26,9,4,ink),
                (-29,10,3,ivory),(-30.6,8,.5,mint),(-31,6,.7,navy)]:
    drum(0,-5,z,r,h,m,8)
box(0,-12,22,36,23,7,sand,1.4)
box(0,-12,28,18,14,8,steel,1)
box(0,-12,33,27,17,5,navy,1.6)
box(0,-12,33,27.3,17.3,2.4,glass,.8)
box(0,-12,36,28,18,2.6,sand,.9)
for s in sides:
    box(s*9,-13,42,2,2,11,steel)
    box(s*9,-13,48,2.1,2.1,1.4,red)
    box(s*22,-30.6,7,12,11.8,26,steel,1.3)
    shaft(s*22,-36,7,5.7,3,ivory)
    shaft(s*22,-37.6,7,4.5,.6,ink)
save('hull', 'Double comb, lantern, heat exchanger and illuminated approach cheeks. Always visible.')

# Solar blankets. One leaf from root to tip, mirrored through the joint.
for i in range(6):
    y = 4.25+8.5*i
    for s in sides:
        box(s*9.2,y,0,16,8.15,1.52,cell if i%3 else pv)
        for j in range(1,6):
            box(s*(1.2+j*2.66),y,0,.065,8.16,1.59,rim)
        for j in (-2,0,2):
            box(s*9.2,y+j,0,15.98,.055,1.61,steel)
        box(s*17.75,y,0,.52,8.5,2,steel)
    box(0,y,0,2.4,.9,3.3,brass,.15)
    box(0,y,1.58,1.6,7.7,.25,ivory)
    box(0,y,-1.58,1.6,7.7,.25,ivory)
save('leaf', 'Two strings of six photovoltaic blankets with hinge covers.')

# Exterior close layer. Side fuel lines run from the stern to the docking lights.
for s in sides:
    x = 36*s
    for i in range(6):
        y = -24 + 9.5*i
        for z in (-6,20):
            box(x,y,z,9.6,9.28,.75,sand if i in (0,4) else ivory,.3)
            box(x,y,z+(.39 if z>0 else -.39),5,6,.18,steel,.08)
            for j in range(4):
                box(x,y-1.95+1.3*j,z+(.5 if z>0 else -.5),4,.79,.26,rim if i%3 else brass)
        box(s*41.6,y,7,.9,1.1,11,rim,.26)
        box(s*42,y,7,.4,1.45,3.3,brass)
        for k in range(4):
            box(s*41.55,y+1.4+k*2,10,.22,1.4,.55,warm)
    for z in (4,5,8):
        tube([(41*s,-27,z),(42*s,-25,z),(42*s,26,z),(41*s,28,z)],.38,brass if z==5 else steel)
    for i in range(5):
        box((44+4.6*i)*s,.22,7,.7,.8,5.7,steel,roll=s*(1 if i%2 else -1)*46)
    for i in range(8):
        box(s*22,-38,3.85+i*.9,2*math.sqrt(16-(3.15-i*.9)**2),.48,.36,rim,tilt=22)
    for z in (-4,18):
        box(s*22,-36.35,z,8,.6,1.6,brass,.28)
    for i in range(6):
        x = s*(1.3+2.6*i)
        box(x,-32,7,2.4,.7,18,steel,.26)
        for z in (1,13):
            box(x,-32.42,z,1.7,.32,4.3,sand,.12)
        box(x,-32.46,7,1.6,.3,.48,warm)
    for i in range(8):
        x = s*(1.8+3.6*i)
        box(x,12,19,3.44,22,.8,rim,.35)
        box(x,11,19.41,2.9,18,.3,ivory,.14)
        box(x,16,-6,3.42,15,1,steel,.36)
        box(x,18,-6.5,2.9,8,.45,sand,.17)
    for k in sides:
        for i in range(6):
            box(s*(1+2*i),-12+k*8.68,33,1.64,.18,1.3,warm if i in (0,4) else navy)
        if k > 0:
            box(s*13.65,-12,33,.25,11,.75,warm)
    for i in range(4):
        box(s*9,-13,39+2*i,2.4,2.4,.6,brass)
    for i in range(3):
        box(s*(15+4*i),24.85,17,1.4,.35,3,brass,roll=s*22)
    for i in range(10):
        box(s*(1.5+3*i),24.81,-3.4,2.8,.5,3.7,rim,.21)
        box(s*(1.5+3*i),25.12,-3.5,2.3,.27,1.8,navy)
for z in (-18,-20,-25,-26.5):
    drum(0,-5,z,11.3 if z>-22 else 9.8,.65,rim,8)
for i in range(16):
    a = math.tau*i/16
    drum(4.7*math.cos(a),-5+4.7*math.sin(a),-31.4,.48,.3,warm,8)
save('skin', 'Heat shutters, spine, promenade glazing, armour scales and feed lines.')

# The deck plates end exactly at zero. Thin inlays are paint, never steps.
for i in range(12):
    for j in range(12):
        x, y = i*5-27.5, j*4-22
        box(x,y,-.06,4.975,3.975,.12,deck if i not in (0,11) else steel)
        for s in sides:
            box(x+s*2.25,y+1.81,.002,.22,.054,.006,ink)
for x in (-20,-10,0,10,20):
    y = 6 if x%20 == 0 else -6
    for s in sides:
        # Taxi marks stop before the pad identifier.
        if y == 6:
            box(x+s*1.15,18,.007,.14,10,.01,brass)
            for j in range(4):
                stripe(x+s*.45,14+2.25*j,.019,1.08,.22,s*33,ivory)
        box(x+s*.83,(y-19)/2,.006,.105,y+7,.01,ivory)
    box(x,(y-19)/2,.004,1.56,y+7,.007,teal)
for s in sides:
    box(0,-14+s*.96,.009,54,.14,.006,ivory)
    box(s*27,-14,.01,.14,2,.01,ivory)
    box(s*1.38,-18.9,.013,.18,10,.006,brass)
    for i in range(4):
        stripe(s*.48,-15.8-1.75*i,.022,1.2,.23,s*34,ivory)
    for i in range(6):
        box(s*(3+4.6*i),23,.015,3.7,.19,.03,amber)
        box(s*(3+4.6*i),22.6,.012,4.6,.13,.016,brass)
box(0,-14,.008,54,1.76,.006,teal)
box(0,-19,.012,2.55,9,.006,navy)
save('lanes', 'Flush deck plates, taxi lead-ins, transverse footway and arrivals arrows.')

# Pads: matte octagonal friction mat, split annulus and recessed tie downs.
drum(0,0,.003,5.95,.01,ink,16)
drum(0,0,.009,5.74,.006,steel,16)
drum(0,0,.013,4.07,.006,deck,16)
for i in range(48):
    a = math.tau*i/48
    c, s = math.cos(a), math.sin(a)
    if i not in (10,11,12,13,14):
        stripe(5.29*c,5.29*s,.024,.706,.22,i*7.5+90,brass if i%12 in (0,1,11) else ivory)
    if i%3 == 0 and i!=12:
        stripe(4.61*c,4.61*s,.025,.7,.36,i*7.5+90,ink)
        stripe(4.61*c,4.61*s,.032,.45,.106,i*7.5+90,mint if i%6==0 else rim)
    if i%12 not in (0,1,11):
        stripe(3.88*c,3.88*s,.024,.49,.088,i*7.5+90,rim)
for k in range(4):
    a = k*math.pi/2
    for j in range(3):
        r = 2.8+.31*j
        stripe(r*math.cos(a),r*math.sin(a),.024,1.12,.15,k*90+90,brass)
for s in sides:
    stripe(s*1.96,4.57,.028,1.16,.38,-s*26+90,amber)
    stripe(s*.62,-4.53,.026,1.48,.29,s*32,ivory)
save('pad', 'Segmented landing target with hold-downs and heading marks.')

# A transverse truss in a recessed roof cassette. Lowest face at 14 m.
for i in range(6):
    x = -25+10*i
    box(x,0,14.87,9.92,7.8,.36,steel,.13)
    box(x,0,14.67,8.95,6.9,.18,navy)
    for s in sides:
        box(x,s*3.54,14.43,9.98,.62,.78,rim,.14)
        box(x,s*3.54,14.12,8.8,.66,.22,steel)
        box(x+s*4.34,0,14.44,.42,6.84,.72,ink)
        box(x+s*4.34,0,14.17,.17,6.82,.32,brass)
        box(x,s*1.94,14.51,7.87,1.38,.38,steel,.14)
    box(x,0,14.38,6.52,1.05,.47,ink,.16)
    box(x,0,14.14,4.85,.39,.16,window)
    box(x,0,14.12,.22,.73,.21,steel)
save('rib', 'Recessed transverse beams with paired work lamps and longitudinal conduit.')

# A wall cassette faces +Y in Blender. The clear centre is reserved for infill.
box(0,-.34,7,7.98,.56,14,navy)
box(0,-.165,3.42,7.4,.25,5.96,sand,.1)
box(0,-.108,.52,7.94,.2,1.02,steel)
box(0,-.068,1.28,7.4,.12,.23,brass)
box(0,-.144,6.76,7.92,.21,.63,ink)
box(0,-.06,6.8,7.68,.096,.14,mint)
box(0,-.2,9.33,7.68,.29,4.24,glass)
for i in range(4):
    x = -2.7+1.8*i
    box(x,-.08,10.36,1.52,.13,.17,warm)
    box(x,-.095,8.84,1.58,.12,2.36,ink)
    box(x,-.059,9.02,1.47,.09,1.82,blue if i==2 else glass)
    box(x,-.044,8.76,1.55,.09,.074,rim)
    box(x,-.054,7.7,1.66,.12,.25,steel)
for s in sides:
    box(s*3.72,-.105,7,.52,.21,14,steel,.07)
    box(s*3.72,-.047,4.3,.31,.089,7.96,ivory)
    box(s*2.94,-.051,12.31,.47,.094,3.95,rim,roll=-s*25)
    box(s*3.74,-.046,6.84,.5,.142,1.03,brass)
    box(s*3.14,-.065,3.86,.065,.105,4.86,steel)
    for z in (1.67,5.98):
        box(s*2.93,-.05,z,.24,.08,.064,steel)
box(0,-.144,12.5,4,.22,1.25,ink)
for i in range(4):
    box(0,-.085,12.05+.29*i,3.75,.154,.098,steel)
save('bay', 'Eight metre infill wall, clerestory, ventilation and service stripe.')

# Shore power station. Coiled umbilical, ribbed cabinet, gauges and grab rail.
box(0,.43,1.48,3.96,.98,2.96,ink,.13)
box(0,.47,.24,4,1.12,.46,steel,.07)
box(0,.47,2.85,4,1.1,.33,brass,.08)
box(.98,.93,1.56,1.79,.26,2.17,safety,.11,2)
box(-.94,.92,1.56,1.9,.22,2.16,navy,.09)
for i in range(6):
    box(.94,1.066,.76+i*.104,1.2,.06,.046,ink)
box(.95,1.08,2,1.29,.12,.78,ink,.052)
for i in range(5):
    box(.55+.19*i,1.15,2,.1,.03,.21+.064*i,mint if i<4 else amber)
shaft(-.94,1.05,1.65,.79,.23,rim,24)
for r in (.37,.49,.61,.73):
    tube([(-.94+r*math.cos(i*math.tau/32),1.21,1.65+r*math.sin(i*math.tau/32))
          for i in range(33)],.062,ink,7)
shaft(-.94,1.19,1.65,.33,.24,brass,16)
shaft(-.94,1.32,1.65,.164,.06,steel,10)
tube([(-1.64,1.22,1.65),(-1.64,1.22,.77),(-1.45,1.22,.55),(-.5,1.22,.55),(-.32,1.08,.74)],.064,ink)
tube([(1.74,1,1.2),(1.74,1.2,1.26),(1.74,1.2,2.25),(1.74,1,2.31)],.041,rim)
box(0,1.02,2.8,2.96,.11,.086,warm)
save('reel', 'Wall power cabinet with wound umbilical and cell indicator.')

# Arrivals. A tall glazed lantern and split pressure hatch, no interactive prompt.
box(0,-.16,7,12,.94,14,navy)
box(0,.32,3.8,10.4,.53,7.6,steel,.22)
for s in sides:
    box(s*5.47,.2,6.69,.96,.94,13.38,ivory,.24)
    box(s*5.48,.66,6.73,.53,.18,11.7,brass,.08)
    box(s*5.48,.77,6.73,.21,.096,10.72,amber)
    box(s*3.96,.54,2.53,1.82,.4,5.06,ivory,.15)
    box(s*3.97,.77,2.47,1.34,.13,3.28,navy,.06)
    for z in (1.18,1.32,1.46):
        box(s*3.96,.85,z,1,.04,.064,rim)
    box(s*3.96,.85,3.55,1.03,.05,.28,warm)
    box(s*1.34,.62,2.28,2.65,.16,4.54,sand,.07)
    box(s*1.22,.719,2.42,1.54,.14,.73,ink,.06)
    box(s*1.22,.799,2.42,1.36,.04,.53,blue)
    box(s*1.22,.826,2.59,1.25,.022,.046,window)
    for i in range(3):
        box(s*(1.57+.2*i),.72,1.03,.11,.08,.4,brass,roll=s*25)
    box(s*.39,.74,1.62,.22,.1,.66,navy,.04)
    box(s*.39,.806,1.78,.067,.04,.17,red)
    tube([(s*.39,.8,1.59),(s*.39,.91,1.54),(s*.39,.91,1.39),(s*.39,.8,1.34)],.026,rim)
    for i in range(4):
        box(s*3.96,.854,1.98+i*.3,.7,.054,.14,steel)
        box(s*4.37,.855,1.98+i*.3,.076,.056,.11,amber if i==2 else mint)
    box(s*.18,.73,1.45,.14,.13,2.81,steel)
    box(s*1.29,.73,.49,2.13,.14,.57,steel,.056)
frame(6.24,0,4.97,.82,.64,.34,.48,ink)
frame(6.13,.045,4.9,.78,.97,.11,.31,brass)
frame(5.58,.32,4.61,.59,1.06,.06,.075,mint)
box(0,.54,6,10.34,.56,2.4,ink,.18)
box(0,.71,4.85,9.56,.83,.22,ivory,.07)
box(0,1.14,4.86,8.63,.06,.095,warm)
box(0,.35,10,9.9,.35,3,teal,.13)
for i in range(-4,5):
    box(i*1.05,.35,12.51,.83,.25,1.84,ink)
    box(i*1.05,.49,12.78,.63,.05,.23,warm)
save('arrival', 'Sealed split door, glowing pressure ring and high arrivals fascia.')

# A screen print of the coast across the removable blanking panels. Paint
# one ridgeline at a time so it continues behind the structural uprights.
for j, x in enumerate((-26,-18,-10,10,18,26)):
    box(x,-.006,3.75,6.68,.054,4.62,ivory)
    if j == 1:
        shaft(x,.04,4.43,1.32,.045,safety,40)
    for level, mat in enumerate((brass,teal,navy)):
        def ridge(u):
            return (4.22-level*.94+.62*math.sin(u*.61+level*2.3)
                    +.32*math.sin(u*1.46+level)+.18*math.cos(u*3.46))
        for i in range(12):
            a, b = x-3.34+i*6.68/12, x-3.34+(i+1)*6.68/12
            pts = [(u,v,z) for v in (.03+level*.04,.07+level*.04)
                   for u,z in ((a,1.44),(a,ridge(a)),(b,ridge(b)),(b,1.44))]
            shape(pts,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)
    for i in range(5):
        box(x+2*math.sin(i+2*j),.16,1.65+i*.125,1+.42*math.cos(i),.03,.044,blue)
save('coast', 'Modular painted coast panorama on the blank rear wall bays.')

# Services alternate with enamel infills down the long sides.
box(0,.025,3.7,6.77,.16,5.25,steel,.068)
for s in sides:
    box(s*1.53,.11,3.72,2.89,.14,4.7,navy,.055)
    for i in range(6):
        box(1.53*s,.19,3.28+i*.42,2.53,.19,.32,rim if i==5 else steel,tilt=-16)
    box(3.14*s,.15,3.82,.22,.21,4.71,brass)
    for i in range(3):
        box((1.08+.4*i)*s,.184,2.54,.2,.058,.48,brass,roll=s*24)
box(0,.12,5.94,4,.23,.17,window)
save('shutter', 'Louvred air returns above the shore power cabinets.')

# Armour the exposed corners and carry the bus down the shoulders and
# under the pressure deck. Cut-out louvres break up the sunlit enamel.
for s in sides:
    for z in (-2,16):
        box(36*s,32,z,8.7,.56,4.1,steel,.27)
        box(36*s,32.28,z,7.9,.38,3.36,ink,.18)
        for j in range(6):
            box((33.1+j*1.16)*s,32.55,z,.74,.48,2.73,rim,roll=s*22)
        box(36*s,32.35,z+(2.27 if z<0 else -2.27),6,.71,.35,brass)
    for z in (3,11):
        box(36*s,32.02,z,6,.22,.38,steel)
    for i in range(4):
        x = s*(2.15+i*4.22)
        box(x,-.56,22,4,.49,5.1,steel,.21)
        box(x,-.28,22,3.52,.35,4.3,navy,.16)
        for j in range(3):
            box(x,-.1,20.94+j,2.84,.47,.53,rim if i!=2 else brass,tilt=24)
        box(x,-12,25.52,3.85,19,.56,steel,.21)
        for k in sides:
            box(x,-12+k*8.02,25.85,3.27,2.44,.34,rim,.16)
    for i in range(3):
        x = s*(1.5+i*3)
        box(x,-5,28,2.65,.49,5,navy,.2)
        box(x,-4.76,28,1.7,.3,3.75,brass if i==2 else rim,.12)
    box(s*8,-12,37.34,8.8,12,.51,steel,.22)
    for i in range(4):
        box(s*(5+i*2),-12,37.62,1.57,9,.24,rim)
    for i in range(3):
        x = s*(13.18+i*2.52)
        tube([(x,14,-5.9),(x,12,-7),(x,10,-8),(x,10,-11),
              (x,8,-12.6),(x,-17,-12.6),(x,-21,-10),(x,-21,-5)],.73,brass if i==1 else rim)
    for y in (-17,-9,-1,7):
        box(15.5*s,y,-12.3,8.4,1.2,2.5,steel,.3)
    for i in range(4):
        x = s*(2.5+4*i)
        tube([(x,-31.81,16),(x,-32.9,17.1),(x,-32.9,18.4),
              (x,-31,19),(x,-25,19),(x,-23,20)],.38,brass if i==2 else rim)
    for j in range(5):
        box((6+j*4)*s,25.32,-3.54,1.61,.29,.48,blue if j%2 else window)
for z,r in ((-21,10.9),(-24,10.1),(-28,10.15)):
    drum(0,-5,z,r,.35,blue,8)
drum(0,-12,37.38,3.6,.74,navy,16)
drum(0,-12,37.85,2.8,.35,brass,16)
drum(0,-12,38.06,2,.17,glass,16)
save('plant', 'Louvred bridge, antenna base, coolant loops and armoured intake vanes.')
finish_kit()
