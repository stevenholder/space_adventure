"""Fabrication bay for #192. From art/ run Blender 4.5 with
-b --factory-startup --python-exit-code 1 --python tools/bpy/fabrication.py
and optionally -- /absolute/path/Fabrication.blend for the assembled kit.
"""
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, brass, export, finish_kit, frame, ink, ivory,
                         mint, navy, rim, safety, shaft, steel, tube, warm)

save = partial(export, 'fabrication')

# Main cabinet, replaceable front hatch and drawer bank.
box(0,0,.1,5.14,1.49,.2,ink,.04)
box(0,0,.584,5.34,1.57,.99,navy,.088)
box(0,0,1.065,5.43,1.67,.205,ivory,.05)
box(0,.025,1.18,5.32,1.68,.1,rim,.025)
box(0,.084,1.237,4.02,1.28,.026,ink,.009)
box(.75,.793,.55,3.28,.065,.84,brass,.03)
box(.75,.837,.55,3.2,.059,.79,navy,.027)
for x in (-.33,-.03):
    box(x,.87,.55,.19,.01,.694,ivory,roll=-28)
for x in (-.74,2.24):
    for z in (.24,.86):
        shaft(x,.878,z,.038,.026,ink,8)
for i in range(3):
    z=.285+i*.275
    box(-1.68,.81,z,1.32,.12,.265,steel,.025)
    box(-1.68,.872,z,.51,.045,.121,ink,.018)
    box(-1.68,.9,z+.03,.45,.034,.038,rim)
for s in (-1,1):
    box(2.52*s,.776,.55,.18,.172,.937,steel,.034)
    box(2.52*s,.873,.79,.09,.026,.23,safety)
    for j in range(6):
        box(2.674*s,.1,.36+.075*j,.017,.87,.036,ink)
save('cabinet','Service hatch, pull drawers and steel assembly bed.',(0,0,0))

# Back panel and two clipped braces under the task lights.
box(0,-.676,2.37,5.08,.184,2.36,steel,.06)
box(0,-.552,2.32,4.8,.092,2.03,ink,.04)
box(0,.287,4.134,5.21,.34,.78,ivory,.068)
box(0,.282,4.491,5.17,.36,.058,steel,.017)
for x in (-2.11,2.11):
    box(x,-.2,3.863,.143,1.037,.16,steel,.021)
    box(x,-.622,3.65,.141,.172,.518,navy,.023)
for x in (-2.5,2.5):
    box(x,-.38,2.35,.24,.74,2.35,navy,.05)
    box(x,.32,2.27,.183,.195,2.14,brass,.038)
    box(x,.32,1.45,.3,.34,.43,ivory,.04)
    box(x,.32,1.81,.21,.218,.26,safety,.019)
    box(x,.32,3.3,.23,.25,.46,safety,.03)
    box(x,-.042,2.62,.125,.144,1.02,brass,tilt=-42)
    box(x,-.042,1.9,.125,.144,1.02,brass,tilt=42)
    box(x*.95,.32,3.49,.245,.246,.524,brass,.029,roll=-12*x)
    for z in (3.27,1.85):
        shaft(x,.45,z,.048,.045,steel)
box(0,.315,3.67,4.66,.29,.192,steel,.038)
for x in (-1.18,1.18):
    box(x,.303,3.567,1.82,.31,.093,ink,.024)
    box(x,.363,3.51,1.62,.217,.045,warm)
    box(x,-.128,3.68,.18,.8,.178,steel,.023)
save('bridge','Enamel fascia, braced uprights and twin work lamps.',(0,0,0))

# Linear carriage and parked print head.
box(0,-.27,3.03,4.99,.245,.31,ink,.03)
for z in (2.92,3.14):
    box(0,-.134,z,4.79,.082,.054,rim,.017)
for x in (-2.26,2.26):
    box(x,-.22,3.03,.18,.452,.45,steel,.037)
    shaft(x,.021,3.04,.064,.044,brass)
box(0,-.03,3.073,.814,.63,.679,navy,.063)
for x in (-.387,.387):
    box(x,-.059,3.048,.168,.592,.512,ivory,.036)
    box(x,.24,2.878,.129,.03,.104,safety)
box(0,.282,3.087,.524,.23,.662,ivory,.047)
box(0,.402,2.846,.41,.032,.096,safety)
for i in range(5):
    box(-.14+i*.07,.404,3.22,.039,.033,.14,steel)
for z,r,h,c in [(2.677,.216,.197,steel),(2.548,.18,.077,ink),(2.496,.151,.029,warm),
                (2.448,.088,.073,brass)]:
    tube([(0,.164,z-h/2),(0,.164,z+h/2)],r,c,16)
for s in (-1,1):
    tube([(s*.23,-.11,3.32),(s*.27,-.12,3.56),(s*.46,-.15,3.59),
          (s*.64,-.26,3.55),(s*.7,-.49,3.29)],.055,ink,8)
save('carriage','Twin slide rails and articulated cable feed with lit print head.',(0,0,0))

# Display, recessed cyan blueprint and three linked component slots.
box(0,0,.186,.67,.41,.24,steel,.036)
box(0,0,.65,.208,.22,1.24,navy,.04)
box(0,.115,.848,1.69,.265,1.248,ivory,.094)
frame(1.582,.289,1.408,.102,.24,.051,.063,steel)
box(0,.268,.848,1.469,.043,1.008,navy,.017)
frame(1.408,.381,1.319,.055,.29,.008,.012,mint)
for x,z,w,h in [(.2,1.06,.68,.116),(.215,.972,.525,.069),(.447,1.145,.073,.057),
                (.17,.822,.179,.022),(.078,.883,.022,.132),(.195,.895,.023,.088),
                (-.241,.949,.013,.45),(-.185,.961,.12,.012)]:
    box(x,.304,z,w,.017,h,mint)
box(.337,.308,.814,.148,.021,.324,mint,roll=-16)
for z in (.729,.952,1.175):
    box(-.323,.305,z,.169,.018,.014,mint)
    box(-.483,.305,z,.154,.017,.124,mint)
    box(-.483,.32,z,.122,.018,.093,navy)
for x in (-.78,.78):
    for z in (.402,1.294):
        shaft(x,.257,z,.026,.04,ink,8)
save('recipe','Pocket Pulser schematic terminal and linked component slots.',(-1.337,0,1.23))

# Reversible table clamp with a sliding tommy bar.
box(0,0,.06,.396,.56,.119,steel,.02)
box(0,.206,.058,.362,.214,.386,safety,.04)
box(0,.056,.212,.37,.174,.21,safety,.024)
box(0,-.217,.189,.37,.152,.247,steel,.02)
for y in (-.139,-.044):
    box(0,y,.269,.39,.034,.106,rim,.008)
shaft(0,.389,.064,.065,.206,steel,16)
shaft(0,.499,.064,.079,.094,rim,16)
tube([(0,.5,-.218),(0,.5,.136)],.023,steel)
for z in (-.21,.133):
    tube([(0,.5,z-.032),(0,.5,z+.032)],.044,ink)
save('clamp','Bench clamp with steel jaws and sliding handle.',(2.167,.649,1.227))

# Suspended keys, pliers, drivers and set square.
box(0,0,0,2.098,.061,1.276,steel,.03)
for i in range(14):
    for z in (-.544,.55):
        box(-.936+i*.144,.033,z,.027,.009,.027,ink)
for x in (.87,.61):
    box(x,.089,.041,.075,.055,.644,rim,.014)
    for s in (-1,1):
        z=.041+s*.321
        shaft(x,.089,z,.104,.059,rim,8)
        shaft(x,.109,z,.061,.035,ink,6)
for s in (-1,1):
    box(.295+s*.066,.09,-.125,.061,.068,.357,safety,.018,roll=-s*12)
    box(.295+s*.035,.09,.218,.048,.049,.305,rim,roll=-s*9)
shaft(.295,.12,.048,.082,.04,steel)
for x in (.053,-.116,-.285):
    box(x,.094,.225,.093,.088,.304,safety,.023)
    box(x,.094,.084,.102,.103,.047,ink)
    box(x,.094,-.14,.028,.035,.418,rim)
box(-.478,.084,.037,.066,.052,.729,rim)
box(-.709,.084,-.302,.514,.052,.067,rim)
box(-.709,.084,.021,.066,.052,.8,rim,roll=36)
save('pegboard','Pliers, square, ring keys and colour coded drivers.',(1.163,-.463,2.164))

# Open trays of reclaimed components.
for j in range(4):
    x=.69-j*.46
    box(x,0,.037,.435,.463,.062,ink)
    box(x,-.202,.166,.43,.043,.293,steel)
    box(x,.202,.134,.43,.053,.2,navy,.016)
    box(x,.232,.158,.205,.02,.055,ivory)
    for s in (-1,1):
        box(x+s*.198,0,.16,.033,.425,.269,rim)
        shaft(x+.086*s,0,.168,.082,.263,brass if j==1 else steel,12)
        shaft(x+.086*s,.139,.168,.059,.026,ink,10)
save('bins','Open feedstock bins with shelf tabs.',(1.157,-.224,1.248))

# Reclaimed rotor on the rubber work mat.
for x,w,r,c in [(0,.64,.122,ink),(-.33,.082,.096,steel),(.33,.082,.096,steel)]:
    tube([(x-w/2,0,.192),(x+w/2,0,.192)],r,c,16)
for s in (-1,1):
    for x,w,r,c in [(.208,.109,.19,rim),(.281,.031,.18,brass),(.311,.029,.148,steel)]:
        tube([(s*x-w/2,0,.192),(s*x+w/2,0,.192)],r,c,16)
    for i in range(4):
        box(0,s*.133,.087+i*.07,.342,.038,.029,brass)
for i in range(3):
    box(-.869,.04,.049+i*.091,.548,.344,.088,ivory if i!=1 else steel,.018)
    box(-.79,.214,.049+i*.091,.108,.015,.04,safety)
save('rotor','Recovered rotor with copper windings and stock billets.',(.202,.38,1.25))

# Vertical stock locker, three shallow vent grilles over a lit access pad.
box(0,0,.156,1.451,1.04,.31,ink,.047)
box(0,0,1.83,1.44,1,3.37,navy,.072)
box(0,0,3.52,1.48,1.06,.171,brass,.04)
for s in (-1,1):
    x=s*.343
    box(x,.494,1.853,.656,.132,3.071,ivory,.044)
    box(x,.566,1.41,.613,.026,.338,navy)
    box(x,.576,1.619,.613,.023,.049,safety)
    box(s*.117,.59,1.95,.138,.078,.44,steel,.022)
    box(s*.117,.637,2.05,.082,.024,.059,mint)
    for i in range(5):
        for z in (.537,2.858):
            box(x,.562,z+.073*i,.406,.038,.034,ink)
save('locker','Double stock locker with vents and access pads.',(4,0,0))

# Wall-mounted utility harness with spaced saddles.
for i in range(3):
    x=-.16+i*.16
    tube([(x,0,.14),(x,0,3.79-i*.15),(x+.08,0,3.97-i*.15),
          (x+.28,0,4.07-i*.15),(1.43,0,4.07-i*.15)],.071,ink,10,True)
for z in (.42,1.55,3.18):
    box(0,0,z,.609,.24,.12,brass,.018)
    for x in (-.222,.222):
        shaft(x,.128,z,.031,.034,steel,8)
box(0,.09,2.32,.673,.297,.83,ivory,.041)
box(0,.248,2.32,.481,.042,.595,steel,.02)
for j in range(5):
    box(0,.277,2.19+j*.066,.33,.02,.029,ink)
save('harness','Bent utility conduit, bolted saddles and breaker cover.',(-4,0,0))
finish_kit()
