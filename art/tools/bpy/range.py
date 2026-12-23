"""Orbital range for #192. From art/ run Blender 4.5 with
-b --factory-startup --python-exit-code 1 --python tools/bpy/range.py
and optionally -- /absolute/path/Range.blend for the modular study.
"""
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, brass, export, finish_kit, frame, ink, ivory,
                         mint, navy, rim, safety, shaft, steel, tube, warm)

save = partial(export, 'range')

# Hanging paper target, layered scoring rings and reinforced corner clips.
box(0,0,2,2.31,.137,2.54,steel,.058)
frame(2.262,.76,3.24,.146,.066,.06,.07,brass)
box(0,.097,2,2.108,.044,2.304,ivory,.021)
for j,r in enumerate((.942,.867,.719,.655,.511,.448,.32,.253,.174)):
    shaft(0,.126+j*.01,2,r,.012,safety if j==8 else ink if j%2==0 else ivory,32)
for s in (-1,1):
    box(s*.826,.22,2,.383,.012,.025,ink)
    box(0,.22,2+s*.91,.025,.012,.397,ink)
    for z in (.962,3.038):
        shaft(s*.944,.128,z,.042,.038,steel,8)
save('bullseye','Ivory target with concentric scoring bands and orange centre.',(0,-13,0))

# Carrier and suspended yoke. The track datum is 4.37 m above deck.
box(0,0,4.068,1.037,.789,.453,navy,.058)
box(0,.367,4.075,.716,.17,.301,safety,.031)
box(0,.466,4.083,.447,.032,.097,warm)
box(0,0,3.751,.317,.302,.326,rim,.024)
box(0,.061,3.508,1.792,.23,.163,steel,.027)
for s in (-1,1):
    x=s*.779
    box(x,.05,3.313,.178,.21,.529,ink,.023)
    box(x,.154,3.224,.23,.128,.29,brass,.026)
    shaft(x,.219,3.22,.052,.033,steel)
    box(s*.432,0,4.283,.211,.678,.286,steel,.033)
    for y in (-.202,.202):
        shaft(s*.431,y,4.208,.101,.103,ink,12)
    box(s*.316,0,3.752,.089,.112,.51,rim,roll=-s*44)
save('carrier','Overhead trolley with braced target yoke and spring clips.',(0,-13,0))

# Four metre track sections with interrupted light strips and hanging mounts.
box(0,0,4.49,.235,3.996,.227,steel)
for z in (4.367,4.594):
    box(0,0,z,.55,3.993,.065,ink)
for s in (-1,1):
    box(.246*s,0,4.404,.04,3.981,.039,rim)
    for y in (-1.36,1.36):
        box(.353*s,y,4.602,.198,.214,.701,navy,.029)
        box(.353*s,y,4.52,.212,.231,.123,brass,.014)
        shaft(.353*s,y+.12,4.52,.034,.017,ink,8)
    box(.704*s,0,4.69,.414,2.164,.236,steel,.039)
    box(.704*s,0,4.559,.31,1.946,.062,warm)
    for y in (-.89,.89):
        box(.563*s,y,4.818,.76,.122,.198,ink)
save('track','Suspended twin flange carrier rail and recessed lane lights.',(0,-12,0))

# Vertical acoustic tiles and a protected light at the base of each wall panel.
box(0,0,2.4,2.956,.203,4.8,ink,.033)
for row in range(2):
    for j in range(12):
        box(-1.32+j*.24,.143,1.607+row*1.803,.177,.194,1.724,steel,.029)
for z in (.705,2.51,4.322):
    box(0,.216,z,2.99,.145,.097,navy)
box(0,.136,.364,2.91,.182,.525,navy,.026)
box(0,.246,.371,1.852,.084,.141,ink)
box(0,.294,.361,1.644,.024,.052,warm)
for x in (-1.414,1.414):
    box(x,.256,2.427,.09,.116,4.347,ink)
    for z in (.744,4.23):
        box(x,.281,z,.104,.16,.36,brass)
save('baffle','Ribbed sound treatment and shielded floor lamp.',(5,-10,0))

# Shingled backstop with kick plate and upper service grille.
box(0,0,2.443,3.947,.306,4.874,ink)
for i in range(10):
    box(0,.275,.695+i*.356,3.794,.123,.386,steel,.017,tilt=-27)
for x in (-1.912,1.912):
    box(x,.347,2.423,.139,.19,4.824,navy,.022)
    for z in (.684,3.97):
        box(x,.439,z,.122,.064,.436,safety)
box(0,.461,.262,3.82,.571,.52,navy,.047)
box(0,.741,.431,3.81,.047,.056,brass)
box(0,.404,4.41,3.8,.384,.582,navy,.04)
for i in range(24):
    box(-1.725+i*.15,.606,4.42,.073,.038,.34,ink,roll=-21)
box(0,.628,4.107,2.92,.151,.054,warm)
save('trap','Angled steel backstop, return trough and upper exhaust.',(0,-16,0))

# Low firing shelf. Clear sightlines across adjacent lanes.
box(0,0,.08,3.706,.584,.16,ink,.024)
box(0,0,.53,3.656,.522,.874,navy,.066)
frame(3.405,.14,.91,.103,.264,.057,.061,steel)
box(0,.271,.53,3.23,.059,.604,ink)
box(0,.316,.55,1.911,.069,.451,navy,.032)
for s in (-1,1):
    for i in range(5):
        box(s*(1.087+.103*i),.311,.52,.054,.04,.353,steel,roll=20)
    box(s*1.68,0,.529,.139,.661,.924,steel,.026)
    box(s*1.68,.343,.64,.083,.03,.284,warm)
box(0,0,.964,3.68,.83,.163,ivory,.036)
box(0,.017,1.053,3.39,.731,.052,ink,.017)
box(0,.418,.984,3.359,.024,.053,safety)
for x in (-1.343,1.343):
    for j in range(4):
        box(x-.142+.095*j,.022,1.082,.045,.509,.009,brass)
save('shelf','Padded firing counter, enamel lip and recessed number plate.',(0,0,0))

# End guards with lit corner posts and curved orange hand rails.
box(0,0,.1,.341,1.739,.197,ink,.032)
box(0,0,.481,.25,1.658,.76,steel,.036)
for y in (-.74,.74):
    box(0,y,.606,.299,.235,1.19,navy,.036)
    box(0,y,1.161,.313,.24,.128,brass,.016)
    box(0,y,.633,.328,.244,.188,rim,.012)
box(0,.87,.791,.182,.048,.578,ink)
box(0,.903,.791,.062,.027,.447,warm)
tube([(0,-.74,1.17),(0,-.74,1.334),(0,-.68,1.43),(0,-.57,1.465),
      (0,.57,1.465),(0,.68,1.43),(0,.74,1.334),(0,.74,1.17)],.065,safety,10,True)
for s in (-1,1):
    box(s*.129,0,.474,.041,1.213,.539,navy,.015)
    box(s*.155,0,.386,.019,.829,.037,brass)
save('guard','Low return panel with rolled orange rail and marker light.',(-1.875,.636,0))

# Wide lintel with a replaceable sign, lane lamps and service latches.
box(0,0,4.13,3.743,.606,1.003,steel,.051)
box(0,.301,4.13,3.664,.148,.895,ivory,.045)
for s in (-1,1):
    box(s*1.76,.338,4.137,.136,.148,.781,navy,.028)
    for z in (3.877,4.34):
        shaft(s*1.76,.428,z,.036,.062,rim,8)
    box(s*1.486,.386,4.146,.104,.031,.535,safety,roll=-21)
    box(s*1.367,0,4.749,.226,.348,.476,ink,.017)
box(0,0,3.596,3.54,.572,.158,ink,.024)
box(0,.103,3.509,2.747,.264,.048,warm)
save('lintel','Numbered lane fascia with amber wash light.',(0,1.5,0))

# Practice supply kiosk, visible from the turn out of fabrication.
box(0,0,.109,1.815,1.14,.207,ink,.043)
box(0,0,1.575,1.746,1.023,2.956,navy,.087)
box(0,.51,1.94,1.678,.261,2.179,ivory,.077)
box(0,.64,1.957,1.421,.108,1.805,ink,.049)
box(0,.683,2.441,1.242,.069,.663,navy,.031)
frame(1.209,2.147,2.736,.075,.718,.017,.014,mint)
box(0,.693,1.369,1.302,.074,.483,steel,.034)
box(0,.736,1.351,1.112,.015,.331,ink)
box(0,.769,1.096,1.361,.478,.116,brass,.03)
box(0,.913,1.162,1.207,.18,.046,steel)
box(0,.699,1.842,1.208,.061,.146,navy)
for i in range(8):
    box(-.497+i*.142,.744,1.84,.092,.031,.059,mint)
for s in (-1,1):
    box(s*.813,.497,.592,.137,.154,.915,steel,.023)
    box(s*.803,.533,2.765,.101,.251,.318,safety)
for j in range(5):
    box(0,.527,.336+j*.084,1.144,.069,.045,ink)
box(0,.233,3.048,1.84,.979,.217,safety,.04)
box(0,.732,3.044,1.334,.051,.047,warm)
save('dispenser','Range supply kiosk with status strip and collection tray.',(-5,0,0))

# Inert training packs and carrier handle.
box(0,0,.078,.712,.343,.153,navy,.026)
box(0,0,.161,.727,.346,.039,rim,.012)
for i in range(6):
    x=-.281+.112*i
    box(x,0,.212,.089,.239,.086,brass,.014)
    box(x,.103,.219,.098,.058,.078,safety,.013)
for x in (-.271,.271):
    box(x,.176,.073,.074,.032,.119,steel)
box(0,.174,.078,.294,.017,.047,mint)
save('pack','Reusable six-cell practice pack.',(-5,.808,1.155))
finish_kit()
