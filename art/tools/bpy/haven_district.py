"""Southeast field kit. Run in Blender before region.cjs. 1 unit = 1 m.
The Region compiler consumes the solid boxes alongside each exported mesh.
Doors face south. Floor is carried by small spherical treads in the district.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk

fk.kit("reed")
fk.SOURCE = "haven_district.py"
jade = fk.paint('Assembly enamel', '257565', tex='shell')
cream = fk.paint('Ivory plate', 'dfd8b9', tex='plate')
ochre = fk.paint('Gate ochre', 'c38339', tex='plate')
iron = fk.paint('Blue iron', '3b5058', tex='steel')
pine = fk.paint('Market pine', 'af7851', tex='timber')
floor = fk.paint('Ribbed tile', '928979', tex='tread')
glass = fk.paint('Armoured glass', '498690', tex='shell')
lamp = fk.paint('Lit strip', 'fbc573', light=.48)
fk.FRAME.update(color=iron, glow=lamp)


def hall(name, w, d, h, wall):
    facade = [fk.door(0, 4, 3.4, leaf=ochre)]
    for side in [-1, 1]:
        facade.append(fk.window(side*(w/4+1), w/2-3.2, pane=glass))
    fk.room(0, 0, w, d, 0, h, wall, cream, south=facade,
            east=[fk.window(0, d*.52, pane=glass)], west=[fk.window(0, d*.52, pane=glass)])
    fk.box(0, 0, .01, w, d, .16, floor)
    fk.box(0, 0, h, w+1, d+1, .36, iron, hard=True)
    fk.box(0, 0, h+.25, w+.4, d+.4, .17, cream)
    fk.box(w*.22, 0, h+.62, 3, 2, .62, iron)
    for side in [-1, 1]:
        fk.box(side*w*.5, 0, h-.74, .41, d, .4, wall)
        for k in [-1, 1]:
            fk.box(side*(w/2-.25), k*(d/2-.25), h/2, .66, .66, h, iron)
            fk.box(side*(w/2-.25), k*(d/2-.25), 1, .73, .73, .28, ochre)
        fk.box(side*w*.24, 0, h-.29, .36, d*.72, .1, lamp)
        fk.box(side*w*.25, d/2-.52, 1, 3.8, .38, 1.96, iron)
        for i in range(4):
            fk.box(side*w*.25, d/2-.74, .28+i*.43, 3.5, .1, .29, wall)
    fk.box(0, -d/2-.6, 3.78, 6.7, 1.7, .2, ochre)
    fk.box(0, -d/2-1.3, 3.59, 5.6, .14, .12, lamp)
    fk.export(name, 'Haven '+name+' with recessed door, work lights, cabinets and sealed windows')


for row in [('control',12,12,10,ochre),('waterworks',28,18,6,iron),('repair',20,16,5,jade),
            ('stilts',23,12,5,pine),('bunks',22,12,5,jade),('watch',12,8,5,jade),
            ('glasshouse',42,13,6,glass),('packing',21,17,5,jade),('survey',15,10,5,jade)]:
    hall(*row)
fk.done()
