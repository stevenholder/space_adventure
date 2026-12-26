"""A portable twin-bed filter skid. Blender 4.5 -b -P art/tools/bpy/reed_pump.py."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontier_kit as fk

fk.kit("reed")
fk.SOURCE = "reed_pump.py"
green = fk.paint("Pump enamel", "237569", tex="shell")
metal = fk.paint("Pump frame", "46505b", tex="steel")
yellow = fk.paint("Motor", "e39227", tex="plate")
white = fk.paint("Filter cap", "e9e5ce", tex="shell")
copper = fk.paint("Return", "b76133", tex="steel")
fk.box(0, 0, .16, 2.4, 1.35, .21, metal)
for x in [-1, 1]:
    fk.box(x, 0, .07, .14, 1.48, .14, metal)
    for y in [-.55, .55]:
        fk.bar((x,y,.21), (x,y,1.46), .055, yellow)
    fk.bar((x,-.55,1.46), (x,.55,1.46), .055, yellow)
for x in [-.59, .15]:
    fk.lathe(x, 0, [(.26,.25), (.33,.33), (.33,1.5), (.24,1.58)], green, 14)
    for z in [.36,1.38]:
        fk.lathe(x, 0, [(.345,z), (.345,z+.075)], metal, 14)
    fk.lathe(x, 0, [(.335,1.46), (.335,1.52), (.16,1.67)], white, 14)
    fk.bar((x,0,1.64), (x,0,1.93), .077, copper, 10)
    fk.bar((x,.26,1.13), (x,.41,1.13), .137, metal, 12)
    fk.bar((x,.409,1.13), (x,.42,1.13), .112, white, 12)
    fk.bar((x,.423,1.13), (x+.067,.423,1.18), .012, metal)
    fk.bar((x,-.25,.54), (x,-.48,.54), .08, copper)
fk.bar((-.65,0,1.93), (.21,0,1.93), .077, copper, 10)
fk.bar((-.64,-.48,.54), (.79,-.48,.54), .08, copper)
fk.bar((.76,-.51,.54), (.76,.41,.54), .235, yellow, 12)
for i in range(5):
    fk.box(.76,.13*i-.31,.8,.37,.042,.11,metal)
fk.export('pump', 'Portable filter skid with twin cartridges, gauges and return line')
fk.done()
