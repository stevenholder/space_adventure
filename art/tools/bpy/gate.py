"""Direct-to-dock sliding gate. From art/ run Blender 4.5 with
-b --factory-startup --python-exit-code 1 --python tools/bpy/gate.py
and optionally -- /absolute/path/Skip-Gate.blend for the editable kit.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, export, finish_kit, ink, ivory, mint, navy, rim,
                         safety, shaft, shape, steel)


def half_ring(inner, outer, depth, color):
    # Half of the centre seal on each leaf. Extrude through to the reverse face.
    points, faces = [], []
    for j in range(17):
        angle = math.pi*(j/16-.5)
        for r,y in [(inner,-depth),(outer,-depth),(outer,depth),(inner,depth)]:
            points.append((.014+r*math.cos(angle),y,1.694+r*math.sin(angle)))
        if j:
            for k in range(4):
                a,b = j*4+k,j*4+(k+1)%4
                faces.append((a-4,b-4,b,a))
    faces.extend([(0,1,2,3),(64,65,66,67)])
    shape(points,faces,color)


# Each leaf pivots about the centre seam so the second copy rotates 180 degrees.
box(.761,0,1.638,1.522,.097,3.276,ink,.023)
box(.764,0,1.646,1.436,.134,3.14,ivory,.054)
box(.745,0,.469,1.387,.161,.735,navy,.045)
box(.748,0,2.944,1.39,.161,.455,navy,.045)
box(.721,0,1.708,1.351,.157,.716,steel,.036)
box(.734,0,1.704,1.317,.169,.566,navy,.033)
box(.036,0,1.651,.05,.17,3.203,steel)
for z in (.941,2.45):
    box(.814,0,z,1.214,.145,.048,safety)
for j in range(5):
    box(.716,0,.295+j*.083,.856,.177,.041,ink)
for z in (1.166,2.235):
    box(1.29,0,z,.172,.149,.21,steel,.012)
    shaft(1.29,0,z,.047,.171,rim,8)
for j in range(3):
    box(.405+j*.17,0,2.941,.094,.173,.24,rim,roll=-24)
box(1.254,0,1.694,.071,.186,.391,mint)
half_ring(.537,.643,.087,ink)
half_ring(.486,.531,.096,mint)
half_ring(.022,.482,.091,navy)
for s in (-1,1):
    box(.203,0,1.694+s*.082,.067,.204,.239,mint,roll=-s*39)
export('gate','leaf','Two-sided sliding panel with split illuminated centre seal.',(0,0,0))

# Twin reader stations mount to the fixed jambs outside the sliding path.
box(0,0,0,.498,.205,.854,steel,.042)
box(0,.088,0,.447,.144,.784,ivory,.035)
box(0,.165,.067,.361,.049,.508,ink,.02)
box(0,.199,.085,.283,.037,.322,navy,.017)
box(0,.204,-.124,.268,.036,.036,mint)
box(0,.17,-.281,.292,.047,.076,steel,.011)
for x in (-.16,.16):
    for z in (-.318,.331):
        shaft(x,.171,z,.023,.028,ink,8)
export('gate','pad','Recessed shortcut access pad with enamel surround.',(-.46,0,1.56))
finish_kit()
