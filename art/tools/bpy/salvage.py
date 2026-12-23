"""Salvage work cell for #192. From art/ run Blender 4.5 in background
with --factory-startup --python-exit-code 1 --python tools/bpy/salvage.py.
Append -- /path/to/Salvage.blend for the editable parts layout.
"""
import math
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, brass, export, finish_kit, ink, ivory, mint,
                         navy, rim, safety, shaft, steel, tube, warm)

save = partial(export, 'salvage')


# Upstand with a recessed rail, hydraulic line and protective bumper.
box(0,0,.12,.7,1.53,.22,ink,.052)
box(0,0,.37,.62,1.43,.4,navy,.06)
box(0,0,2.21,.387,.5,3.39,brass,.035)
for s in (-1,1):
    box(0,s*.267,2.19,.205,.052,3.01,steel,.012)
    box(0,s*.302,2.19,.082,.036,3.02,ink)
    box(0,s*.738,.355,.526,.06,.28,ink)
    for i in range(4):
        box(-.185+i*.123,s*.772,.355,.066,.017,.239,brass,roll=-24)
    box(0,s*.425,.77,.16,.18,.82,brass,.017,tilt=s*32)
    tube([(s*.19,0,.76),(s*.245,0,1.04),(s*.245,0,3.51),(s*.17,0,3.75)],.046,ink)
for z in (.74,1.18,2.92,3.69):
    box(0,0,z,.545,.652,.165,steel,.025)
    for s in (-1,1):
        shaft(.154*s,.344,z,.038,.048,rim,6)
box(0,.343,1.55,.23,.16,.494,navy,.03)
shaft(0,.441,1.63,.066,.056,mint)
shaft(0,.445,1.46,.062,.067,safety)
save('column','Service crane upright with hydraulic riser and pendant controls.',(-2.2,0,0))

# Two braced flanges and a central rail. The lower carriage travels on the flanges.
box(0,0,4.04,5.62,.31,.423,brass,.027)
for z in (3.82,4.26):
    box(0,0,z,5.77,.61,.106,steel,.02)
    box(0,.308,z,5.62,.029,.058,rim)
for s in (-1,1):
    box(s*1.74,0,3.42,.236,.406,1.344,brass,.038,roll=s*45)
    box(s*1.74,.215,3.42,.091,.026,.89,ink,roll=s*45)
    box(s*2.7,0,4.03,.19,.72,.61,navy,.04)
    box(s*2.704,.369,4.03,.114,.03,.36,safety)
    for i in range(6):
        box(s*(1.035+.27*i),.177,4.04,.066,.055,.344,brass)
    box(s*2.24,.24,3.755,.61,.24,.21,ink,.032)
    box(s*2.24,.371,3.75,.433,.039,.084,warm)
save('rail','Box rail with reinforced end stops and inspection lights.',(0,0,0))

# Travelling winch and a hanging service loop.
box(0,0,3.94,1.44,.97,.796,navy,.075,2)
box(0,.471,3.99,1.207,.22,.581,brass,.046)
box(0,.591,3.993,.878,.047,.382,ink,.019)
for i in range(8):
    box(-.329+i*.094,.63,3.997,.052,.045,.28,steel,roll=-16)
box(0,0,3.496,1.23,.711,.168,steel,.035)
box(0,.368,3.511,.81,.048,.079,warm)
for s in (-1,1):
    shaft(s*.6,.532,4.01,.116,.22,steel,12)
    shaft(s*.6,.663,4.01,.059,.055,rim,6)
    # Collars on the induction motor sit at +/-0.96 m along its tilted axle.
    x, y = s*.94, s*.2
    tube([(s*.421,y,3.56),(x,y,2.19)],.048,safety)
    box(x,y,2.207,.16,.213,.222,steel,.022)
    shaft(x,y+.117,2.21,.044,.063,brass)
for j in range(2):
    tube([(.53,-.25,3.61),(.82,-.32,3.19-j*.13),(1.1,-.32,3.12-j*.13),
          (1.35,-.32,3.22-j*.13),(1.64,-.24,3.85)],.033,ink,8,True)
save('winch','Vented winch and slings aligned to the motor collars.',(0,0,0))

# Catch tray with removable slats, marked corners and a recessed drain.
box(0,0,.086,3.644,2,.17,ink,.039)
for s in (-1,1):
    box(0,s*.927,.163,3.58,.15,.119,steel,.021)
    box(s*1.739,0,.157,.145,1.731,.109,rim,.012)
    for j in range(9):
        box(s*(.92+j*.086),.929,.226,.045,.115,.012,brass,roll=0)
    box(s*1.64,1.009,.117,.196,.025,.041,mint)
for i in range(36):
    box(-1.595+i*.0911,0,.182,.056,1.711,.051,steel)
for y in (-.62,0,.62):
    box(0,y,.209,3.327,.062,.031,navy)
save('tray','Slotted fluid catchment bed with striped safety corners.',(0,0,0))

# Stackable transit cases with recessed pulls, over-centre catches and skids.
box(0,0,.35,1.164,.796,.615,navy,.063,2)
box(0,0,.669,1.18,.835,.156,brass,.043)
box(0,.401,.346,.73,.036,.383,ink,.017)
box(0,.426,.338,.606,.018,.244,steel,.008)
box(0,.438,.33,.387,.02,.069,ink)
for s in (-1,1):
    box(s*.444,0,.39,.129,.887,.767,steel,.029)
    box(s*.444,.443,.558,.158,.07,.236,ink,.016)
    box(s*.444,.484,.574,.106,.038,.14,rim,.012)
    box(s*.582,0,.374,.052,.468,.202,ink)
    box(s*.631,0,.415,.064,.412,.066,rim,.016)
    box(s*.444,0,.04,.209,.91,.08,ink,.015)
save('case','Stacking recovery case with skids, side grips and latches.',(-4,2,0))

# Teardown station. Drawer faces and tool board face local +Y.
box(0,0,.483,2.67,.925,.926,navy,.041)
box(0,0,1.013,2.83,1.112,.153,rim,.044)
box(0,0,1.089,2.566,.934,.026,ink)
box(0,-.438,1.879,2.642,.137,1.613,steel,.044)
box(0,-.322,2.665,2.816,.484,.178,brass,.032)
box(0,-.128,2.561,2.47,.155,.043,warm)
for s in (-1,1):
    box(s*1.245,-.302,1.861,.127,.153,1.544,ink,.015)
    box(s*1.247,-.217,2.31,.048,.024,.326,mint)
    for i in range(4):
        z = .226+i*.203
        box(s*.656,.479,z,1.221,.082,.178,steel if i!=3 else safety,.013)
        box(s*.656,.538,z,.581,.068,.055,ink)
        box(s*.656,.573,z,.457,.022,.03,rim)
    box(s*1.19,0,.072,.225,1.03,.134,ink)
for i in range(6):
    box(0,-.347,1.3+i*.213,2.344,.043,.038,ink)
save('bench','Strip bench with colour-coded top drawers and illuminated tool board.',(4,0,0))

# A hanging tool set with a bench vise and sample shaft on the mat.
for i in range(4):
    x = -1+i*.203
    box(x,-.226,1.927,.062,.082,.601-i*.065,rim,.012)
    box(x,-.226,1.585+i*.059,.092,.102,.277,safety,.024)
    shaft(x,-.218,2.211-i*.032,.081,.093,rim)
    shaft(x,-.153,2.211-i*.032,.044,.04,ink,6)
for i in range(3):
    box(.71+i*.172,-.233,1.776,.051,.056,.548,steel)
    box(.71+i*.172,-.233,2.123,.093,.116,.32,brass,.023)
box(-.877,.174,1.18,.57,.49,.146,steel,.03)
for x in (-1.06,-.694):
    box(x,.17,1.31,.097,.39,.224,navy,.016)
    box(x,.17,1.43,.127,.37,.072,rim)
tube([(-1.365,.167,1.28),(-.62,.167,1.28)],.039,rim)
for y,r in [(.12,.109),(.21,.172),(.3,.124)]:
    shaft(.443,y,1.275,r,.083,brass if r>.15 else steel,14)
save('tools','Socket keys, drivers, clamp and dismantled gearbox spindle.',(4,0,0))

# Two-wide case rack and tubular return manifold.
for x in (-1.453,1.453):
    for y in (-.49,.49):
        box(x,y,1.66,.14,.132,3.32,navy,.018)
        box(x,y,.14,.21,.211,.274,brass,.016)
for j in range(4):
    z=.183+j*1.015
    box(0,0,z,3,1.04,.09,steel,.02)
    box(0,.535,z,2.824,.064,.09,brass)
    for x in (-.69,.69):
        box(x,.58,z,.333,.041,.05,ivory)
box(0,0,3.313,3.061,1.164,.143,ink,.026)
save('rack','Two-wide three-shelf return cage.',(-4,-2,0))

for j in range(3):
    x=-.74+j*.35
    if j == 0:
        tube([(x,0,.16),(x,0,3.118),(x+.053,0,3.32),(x+.232,0,3.43),
          (1.195,0,3.43),(1.344,0,3.274),(1.344,0,.172)],
             .118,brass,10,True)
    else:
        tube([(x,0,.14),(x,0,3.19)],.118,steel)
    for z in (.56,1.134,2.67,3.038):
        tube([(x,0,z),(x,0,z+.079)],.15,ink,8)
for z in (.696,2.63):
    box(-.373,.142,z,1.274,.093,.12,rim)
box(.64,0,1.528,.84,.432,1.55,navy,.063)
box(.64,.221,1.742,.732,.083,.81,steel,.022)
for x in (.466,.814):
    shaft(x,.276,1.865,.144,.13,ink,16)
    shaft(x,.35,1.865,.114,.03,ivory,16)
    box(x,.378,1.877,.019,.023,.145,safety,roll=30)
    box(x,.282,1.486,.19,.042,.061,mint)
save('manifold','Service risers with analog pressure gauges.',(8,0,0))

# Cable spool, separate from cases for mixing loose and stored parts.
shaft(0,0,.457,.284,.517,ink,18)
for s in (-1,1):
    shaft(0,s*.305,.457,.447,.081,brass,20)
    shaft(0,s*.358,.457,.205,.048,steel,16)
    shaft(0,s*.389,.457,.109,.026,ink,12)
    box(s*.343,0,.064,.141,.767,.127,steel,.022)
for j in range(7):
    shaft(0,-.218+j*.072,.457,.362,.063,safety,20)
for j in range(6):
    a=j*math.tau/6
    shaft(.308*math.cos(a),.354,.457+.308*math.sin(a),.05,.024,ink,8)
save('spool','Chocked high-current cable drum.',(6,2,0))

finish_kit()
