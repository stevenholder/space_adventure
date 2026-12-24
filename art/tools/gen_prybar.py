"""A forged pry bar for the two-handed salvage pose. Local X runs down the shaft."""
import math
from glb import Node, tube, cap, out_path, write_glb
from gen_nodes import MATERIALS

steel, edge = (.31,.4,.46), (.70,.76,.78)
red, worn, ink = (.86,.24,.085), (.55,.13,.06), (.085,.11,.14)
gold = (1,.68,.16)


def build():
    tris = []
    # Cross sections along the hook, a long painted octagonal shank, then
    # a rubber sleeve and the tapered chisel at the opposite end. Dimensions in mm.
    sections = [
        (-35,-44,110,6,20,edge),(-42,-24,103,10,19,steel),
        (-42,-8,72,13,17,steel),(-33,5,34,14,16,edge),
        (-16,10,7,14,15,red),(0,9,-10,14,14,red),
        (36,1,-4,13,13,red),(50,0,0,13,13,red),
        (62,0,0,13,13,ink),(72,0,0,13,13,gold),
        (118,0,0,13,13,red),(128,0,0,15,15,ink),
        (239,0,0,15,15,ink),(245,0,0,15,15,gold),
        (252,0,0,13,13,ink),(346,0,0,13,13,red),
        (353,0,0,16,16,steel),(364,0,0,16,16,gold),
        (490,0,0,16,16,ink),(498,0,0,17,17,steel),
        (505,0,0,13,13,ink),(544,0,0,12,13,red),
        (562,-4,-15,10,15,steel),(591,-15,-22,2,20,edge)
    ]

    def section(x,y,angle,a,b,col,z=0):
        # Transverse vector in XY is perpendicular to the centreline.
        angle = math.radians(angle)
        return [((x-a*math.sin(angle)*math.cos(t))/1000,
                 (y+a*math.cos(angle)*math.cos(t))/1000,
                 (z+b*math.sin(t))/1000)
                for t in ((i+.5)*math.pi/4 for i in range(8))]

    # The two sides of the nail slot flare out towards their polished tips.
    for side in (-1,1):
        a = section(-35,-44,110,6,10,steel,side*9)
        b = section(-23,-70,117,2,9,edge,side*13)
        tris += tube(b,a,edge)
        tris += cap(b,(-.023,-.070,.013*side),(0,-1,0),edge)
    prev = None
    for x,y,angle,a,b,col in sections:
        ring = section(x,y,angle,a,b,col)
        if prev:
            strip = tube(prev,ring,col)
            if col == red:
                strip = [(v,w,p,worn if i//2 == 4 else c) for i,(v,w,p,c) in enumerate(strip)]
            tris += strip
        else:
            tris += cap(ring,(x/1000,y/1000,0),(0,-1,0),steel)
        prev = ring
    tris += cap(prev,(.591,-.015,0),(1,0,0),edge)
    node = Node("prop.prybar")
    node.add("opaque",tris)
    node.child("grip",(.426,0,0))
    node.child("fore",(.184,0,0))
    return node


if __name__ == "__main__":
    print(write_glb(out_path("props","prybar.glb"),build(),MATERIALS))
