"""Shuttle dock for #192. From art/ run Blender 4.5 in background with
--factory-startup --python-exit-code 1 --python tools/bpy/shuttle.py
and optionally -- /absolute/path/Shuttle.blend for the editable kit.
"""
import sys
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, brass, export, finish_kit, frame, ink, ivory,
                         mint, navy, rim, safety, shaft, shape, steel, tube, warm)

save = partial(export, 'shuttle')


def shell(sections, color):
    """Loft clipped pressure sections along the vessel's longitudinal axis."""
    points = []
    for y,w,lo,hi,b in sections:
        points.extend((x,y,z) for x,z in [
            (-w+b,lo),(w-b,lo),(w,lo+b),(w,hi-b),
            (w-b,hi),(-w+b,hi),(-w,hi-b),(-w,lo+b)])
    faces = [tuple(range(8)),tuple(range(len(points)-8,len(points)))]
    for j in range(0,len(points)-8,8):
        for i in range(8):
            a,b = j+i,j+(i+1)%8
            faces.append((a,b,b+8,a+8))
    shape(points,faces,color)


# Dock at longitudinal station zero. Nose toward the observation windows.
shell([(-9,2.49,-.1,4.12,.81),(-6,3.55,-.94,5.11,1.04),
       (4,3.55,-.94,5.11,1.04),(7.5,3.2,-.56,4.7,1.05),
       (10,2.62,-.27,3.22,.74),(12,1.6,.24,2.39,.52),
       (12.42,1.16,.52,1.82,.31)],ivory)
shell([(6.28,3.388,2.17,4.84,.72),(7.51,3.277,2.18,4.78,.72),
       (9.96,2.708,2.04,3.4,.52),(10.37,2.49,1.944,3.15,.47)],navy)
shell([(10.37,2.5,1.944,3.15,.47),(10.5,2.428,1.912,3.08,.46)],brass)
for y in (-5.63,-4.96,3.67):
    shell([(y,3.593,-.99,5.16,1.04),(y+.214,3.593,-.99,5.16,1.04)],safety)
for s in (-1,1):
    for y in (-3.96,-2.62,2.68,4.63,5.76):
        x=3.565-max(0,y-4)*.1
        box(s*x,y,2.69,.179,.984,1.094,steel,.072)
        box(s*(x+.087),y,2.69,.072,.803,.857,navy)
        box(s*(x+.129),y,2.982,.033,.59,.058,warm)
    box(s*3.54,0,1.9,.376,4.43,4.041,ink,.145)
    box(s*3.613,0,1.9,.341,4.18,3.854,brass,.121)
    box(s*3.51,0,.359,.119,11.3,.261,navy)
box(0,11.99,1.183,2.569,.94,.662,steel,.143)
box(0,12.464,1.18,1.966,.028,.14,warm)
save('fuselage','Colony transfer shuttle with glazed flight deck and pressure seals.',(0,0,0))

# Engine nacelle with swept mounting fin, cooling slots and recessed exhaust.
shell([(-4,1.147,.27,2.54,.42),(2.53,1.147,.27,2.54,.42),
       (3.33,.871,.53,2.29,.37)],steel)
shell([(-2.92,1.197,.205,2.616,.42),(1.96,1.197,.205,2.616,.42)],ivory)
for y in (-2.89,1.49):
    shell([(y,1.23,.18,2.64,.42),(y+.391,1.23,.18,2.64,.42)],safety)
for s in (-1,1):
    for i in range(9):
        box(1.201*s,-1.54+i*.291,1.372,.054,.158,.874,ink,tilt=19)
    box(1.213*s,.09,2.019,.045,2.748,.083,mint)
for y,r,l,c in [(-4.15,1.056,.62,ink),(-4.59,.974,.328,rim),
                (-4.78,.806,.084,ink),(3.35,.742,.177,ink),
                (3.45,.594,.05,navy),(3.48,.377,.033,warm)]:
    shaft(0,y,1.41,r,l,c,20)
save('nacelle','Fluted propulsion pod with insulated exhaust bell.',(5,-4,0))

# Dorsal stabilizer and engine pylons.
box(0,0,1.59,10.23,3.31,.54,steel,.21)
box(0,1.59,1.59,10.014,.264,.323,brass,.077)
for x in (-2,2):
    box(x,0,5.739,.358,1.879,3.715,navy,.117,tilt=31)
    box(x,-.717,6.989,.419,1.956,.372,safety,.044,tilt=31)
    box(x,-.975,7.315,.187,.29,.132,mint)
for i in range(6):
    box(0,-.912+i*.386,5.09,2.1,.251,.234,steel,.034)
save('pylon','Thruster wing and twin swept tail fins with navigation lights.',(0,-4,0))

# Tunnel ribs leave a three metre wide passage and flush threshold.
frame(3.818,-.354,4.49,.763,-.17,.341,.365,navy)
frame(3.664,-.259,4.397,.694,.17,.076,.122,rim)
frame(3.41,-.125,4.27,.606,.171,.063,.075,ink)
for s in (-1,1):
    x=1.73*s
    for z in (.43,3.281):
        box(x,.174,z,.354,.289,.489,brass,.042)
        for a in (-.128,.128):
            shaft(x,.332,z+a,.053,.044,ink,8)
    box(x,.217,1.898,.193,.154,2.028,steel,.028)
    box(x,.299,1.898,.077,.038,1.812,mint)
    box(x*.814,.196,3.896,.577,.116,.121,warm,roll=s*45)
box(0,.216,4.274,1.262,.139,.201,ink,.033)
box(0,.289,4.274,1.022,.031,.094,warm)
save('collar','Docking collar with lit compression seals and bolted clamps.',(-9,0,0))

# Inner pressure hatch with round inspection port and locking dogs.
box(0,0,2.303,3.748,.264,4.607,ink,.085)
for s in (-1,1):
    x=s*.851
    box(x,.148,1.99,1.661,.242,3.93,ivory,.113)
    box(x,.274,.65,1.563,.077,.976,navy,.039)
    box(x,.277,1.264,1.58,.052,.168,safety)
    box(s*1.422,.291,2.296,.252,.108,1.82,steel,.027)
    for z in (1.605,2.94):
        box(s*1.42,.354,z,.39,.108,.234,brass,.031)
        shaft(s*1.42,.414,z,.076,.046,ink,8)
    for i in range(5):
        box(x,.321,.426+i*.106,.942,.042,.056,ink)
for y,r,c in [(.284,.891,ink),(.338,.806,rim),(.395,.698,navy),(.452,.606,mint),(.48,.563,ink)]:
    shaft(0,y,2.281,r,.074,c,24)
box(0,.286,3.52,2.395,.095,.445,navy,.038)
save('hatch','Shuttle pressure doors with circular transfer port and interlocks.',(-9,-4,0))

# Boarding pass reader and guide lights.
box(0,0,.09,.815,.694,.173,ink,.044)
box(0,0,.752,.659,.591,1.287,navy,.073)
box(0,0,1.394,.804,.703,.553,ivory,.073)
box(0,.339,1.406,.681,.104,.417,steel,.047)
box(0,.393,1.413,.563,.025,.303,ink,.012)
box(0,.32,.947,.54,.127,.192,brass,.022)
box(0,.393,.956,.401,.047,.062,mint)
for x in (-.245,.245):
    box(x,.297,.523,.07,.045,.471,mint)
for s in (-1,1):
    box(.331*s,0,.731,.027,.458,.143,safety)
    box(.396*s,0,1.412,.038,.44,.123,mint)
save('reader','Boarding pedestal with lit pass slot.',(-7,1,0))

# Destination board in a suspended enamel surround.
box(0,0,0,5.861,.34,2.511,steel,.106)
frame(5.83,-1.227,1.227,.218,.155,.105,.127,ivory)
box(0,.196,0,5.571,.091,2.203,navy,.042)
box(0,.251,.471,5.272,.023,.024,rim)
box(0,.251,-.589,5.272,.023,.024,rim)
for x in (-2.52,2.52):
    box(x,0,1.72,.169,.162,1.112,steel,.022)
    box(x,.121,1.376,.234,.178,.217,brass,.018)
for j in range(9):
    box(2.295-j*.287,.261,-.84,.189,.046,.061,mint)
for x in (-2.245,2.236):
    shaft(x,.269,-.071,.205,.045,mint,16)
    shaft(x,.297,-.071,.123,.029,navy,16)
box(0,.272,-.071,4.112,.035,.032,mint)
for i in range(3):
    box(-1.35-i*.175,.274,.799,.107,.041,.348,safety,roll=-24)
save('board','Suspended departure display and transfer diagram.',(-13,-4,2.73))

# Personal luggage, reinforced seams, wheels and retractable grip.
box(0,0,.568,.72,.439,.995,safety,.077)
for x in (-.259,.259):
    for y in (-.142,.142):
        shaft(x,y,.088,.084,.096,ink,10)
    box(x,0,.59,.054,.452,.911,steel,.012)
    for z in (.164,.983):
        box(x,0,z,.147,.486,.167,navy,.028)
for y in (-.223,.223):
    for i in range(4):
        box(-.158+i*.105,y,.541,.052,.041,.634,brass,.014)
for x in (-.128,.128):
    box(x,-.087,1.237,.039,.046,.437,rim)
box(0,-.087,1.447,.362,.087,.088,ink,.021)
box(.172,.249,.756,.201,.034,.116,ivory,.011,roll=11)
save('suitcase','Ribbed roller case with telescoping handle and baggage tag.',(-6,-4,0))

# Freight trolley with bumper strip, swivel wheels and bent push tube.
box(0,0,.336,2.534,1.214,.165,steel,.053)
box(0,0,.426,2.391,1.098,.053,ink,.019)
for s in (-1,1):
    box(0,s*.607,.353,2.134,.041,.076,brass)
    for x in (-.954,.954):
        shaft(x,s*.478,.157,.154,.146,ink,14)
        shaft(x,s*.568,.157,.091,.058,rim,10)
    tube([(-1.131,s*.486,.431),(-1.212,s*.486,1.243),
          (-1.335,s*.486,1.36),(-1.487,s*.486,1.36)],.054,brass,10,True)
    box(0,s*.568,.527,2.049,.064,.182,navy,.019)
tube([(-1.482,-.533,1.36),(-1.482,.533,1.36)],.068,ink)
for z in (.717,1.041):
    box(-1.182,0,z,.065,1.017,.115,steel)
save('trolley','Luggage trolley with orange rails and rubber tyres.',(-6,-7,0))

# Tunnel side panels with continuous return rails and shielded courtesy lighting.
box(0,0,2.391,3.824,.166,4.734,navy,.047)
for x in (-.906,.906):
    box(x,.096,2.547,1.788,.154,2.585,ivory,.055)
    box(x,.192,1.596,1.774,.049,.17,steel)
    box(x,.181,.548,1.743,.069,.361,ink,.027)
    box(x,.223,.551,1.466,.031,.083,warm)
    for j in range(7):
        box(x-.414+j*.138,.184,3.352,.072,.031,.372,steel,roll=26)
    for z in (1.036,1.963):
        shaft(x,.213,z,.077,.144,rim)
tube([(-1.44,.168,1.04),(-1.393,.324,1.04),(-1.254,.38,1.04),
      (1.254,.38,1.04),(1.393,.324,1.04),(1.44,.168,1.04)],.061,brass,12,True)
save('tunnel','Umbilical wall panels with handrails and deck lighting.',(-12,-8,0))
# Painted waterline and flush vents follow the taper of the bow.
def marking(y1,y2,z1,z2,color):
    for side in (-1,1):
        points = []
        for offset in (0,.031):
            for y,z in [(y1,z1),(y2,z1),(y2,z2),(y1,z2)]:
                x = 3.55-(y-4)*.1 if y<=7.5 else 3.2-(y-7.5)*.232
                points.append((side*(x+offset),y,z))
        shape(points,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                      (2,3,7,6),(3,0,4,7)],color)


for a,b in ((4.03,7.5),(7.5,9.91)):
    marking(a,b,.643,.963,navy)
    marking(a,b,1.014,1.092,safety)
for i in range(7):
    marking(7.91+i*.215,8.034+i*.215,1.324,1.758,steel)
for y in (4.31,4.68,5.05):
    marking(y,y+.224,1.29,1.889,safety)
for side in (-1,1):
    box(side*3.604,2.912,1.48,.197,1.202,.568,navy,.031)
    for i in range(5):
        box(side*3.718,2.55+i*.18,1.487,.061,.071,.32,rim,tilt=21)
save('livery','Tapered flight stripe, identification bars and inset vents.',(0,0,0))
finish_kit()
