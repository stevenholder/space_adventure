"""Blender 4.5, -b -P art/tools/bpy/haven_works.py. Requires Node.
Import the civil plan in site metres, build each course on its own tangent,
then export with the same origin and orientation as defs.ComposeZone.
Rerun region.cjs after a layout edit to publish the corresponding solids.
"""
import json
import math
import subprocess
import sys
from pathlib import Path
from mathutils import Matrix, Vector

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import frontier_kit as fk

fk.kit('reed')
fk.SOURCE = 'haven_works.py'
sheets = {'956344': 'timber', '344648': 'steel', '696f69': 'concrete',
          '208678': 'shell', '69bcb7': 'shell', 'e4dec2': 'plate'}
paints = {}


def finish(rgb, tread=False):
    tex = 'tread' if tread and rgb == '344648' else sheets.get(rgb, 'plate')
    if (rgb, tex) not in paints:
        paints[rgb, tex] = fk.paint('Haven '+rgb+' '+tex, rgb, tex=tex)
    return paints[rgb, tex]


def build(part, radius):
    x, h, n = part['p']
    w, height, depth = part['size']
    mat = finish(part['color'], part['kind'] == 'tread')
    verts = fk.sk.bm.verts
    first = len(verts)
    if part['shape'] == 'round':
        fk.lathe(0, 0, [(w/2, -height/2), (w/2, height/2)], mat, n=16)
    else:
        fk.box(0, 0, 0, w, depth, height, mat)
    # Frame.ModelFlip maps Blender (+X,+Y,+Z) to zone (-X,+Z,+Y).
    normal = Vector((-x, n, radius)).normalized()
    east = Vector((0, 1, 0)).cross(normal).normalized()
    turn = Matrix((east, normal.cross(east), normal)).transposed()
    foot = normal*(radius+h) - Vector((0, 0, radius))
    verts.ensure_lookup_table()
    for v in verts[first:]:
        v.co = foot + turn @ v.co


plan = here.parents[2]/'docs/visual/haven/region.cjs'
for group in json.loads(subprocess.check_output(['node', str(plan), '--art'])):
    for part in group['parts']:
        build(part, 1500+group['level'])
    fk.export(group['key'], group['label']+' • spherical civil works, '+group['key'])

post, yellow, white = (finish(c) for c in ('344648', 'ebac38', 'e4dec2'))
fk.box(0, 0, .76, .16, .16, 1.84, post)
fk.box(0, 0, .12, .32, .32, .36, post, bevel=.025)
fk.box(0, 0, 1.7, 5.4, .16, .8, post, bevel=.06)
for side in (-1, 1):
    fk.box(2.61*side, 0, 1.7, .09, .17, .68, yellow)
    fk.box(0, .09*side, 1.38, 5, .04, .046, white)
fk.export('waypost', 'Distance board with reflective chevrons and a cast foot')

# Turbulent fan beneath a single gate. Its envelope recedes from the walk.
stream = [fk.paint('Outfall '+c, c, rough=.32) for c in ('40919a', '76babb', '57a6ac', 'bee7db')]
def fall(i, j):
    t = j/9
    return ((i-12)*(.86+.12*t), -2.65-5.65*t+.12*math.sin(i*7+j),
            -5.7-10.06*t*t+.19*math.cos(i*4+j))

for i in range(24):
    for j in range(9):
        shade = 3 if (i*7+j//4)%13 == 1 else i%3
        fk.face([fall(i,j), fall(i+1,j), fall(i+1,j+1), fall(i,j+1)], stream[shade], (0,-1,1))
    x = i-11.5
    for j in range(2):
        z = -15.29+.12*math.cos(i+j*2)
        fk.lathe(x+.33*j, -8.7-j*1.24-.6*math.sin(i), [(1.7,z-.55),(.71,z+.31)], stream[3-j], n=6)
fk.export('jets0', 'Spilling water and foam under one gate')

for x in (-10,10):
    fk.box(x,-4,-4.1,.67,1,6.2,post)
    for z in (-2,-4,-6):
        fk.box(x,-4,z,.91,1.24,.37,yellow)
    fk.box(x,-5.1,-2.1,2.2,2.4,1.46,yellow,bevel=.16)
    for i in range(5):
        fk.box(x,-6.32,-2.48+.19*i,1.55,.11,.09,post)
    fk.bar((x,-6.6,-2.4),(x,-6.6,-6.5),.09,post,8)
    fk.box(x,-6.4,-2.1,1.45,.15,.14,white)
for z in (-2.1,-3.7):
    fk.bar((-10,-4,z),(10,-4,z),.22,yellow,10)
for i in range(10):
    fk.bar((2*i-10,-4,-2.1),(2*i-8,-4,-3.7),.105,post,6)
fk.export('winch', 'Paired ochre gate hoists, truss and lifting rods')

for side in (-1,1):
    y = side*1.46
    for j in range(8):
        x = -8.8+2.5*j
        fk.box(x,y,-2.92+x*.39,.1,.1,1.18,post)
    for h in (-2.37,-2.95,-3.79):
        fk.bar((-8.9,y,h-3.47),(8.9,y,h+3.47),.078,yellow if h>-3 else post,6)
fk.export('stairrail','Handrails along one 28-step flight')

jade = finish('208678')
for i in range(4):
    a = math.pi*i/2+math.pi/4
    x,y = 7*math.cos(a),5.7*math.sin(a)
    fk.bar((x,y,4),(x*.45,y*.45,13.8),.31,jade,8)
    fk.bar((x,y,8),(x*1.3,y*1.3,13.8),.22,white,8)
    for z in (3,8,12.5):
        fk.lathe(x,y,[(.73,z),(.73,z+.43)],white,8)
for z in (13.5,13.78,17.74):
    fk.lathe(0,0,[(6.3,z),(6.6,z+.21)],jade if z!=13.78 else white,24)
fk.export('blind','High Leaf observation crown with four forked braces')

wood = finish('956344')
canvas = fk.paint('Saffron duck','c78735',tex='cloth')
# Keep the middle open for a customer and the seller to see one another.
# Model and collision share the 90 cm counter height, with raised tray lips.
for x in (-1.88,1.88):
    for y in (-.45,.45):
        fk.box(x,y,.42,.15,.15,.84,post)
    fk.box(x,-.46,1.76,.12,.12,3.52,wood,hard=True)
    fk.bar((x,-.46,2.59),(x,.65,3.04),.055,post,6)
for h in (.18,.42,.66):
    fk.box(0,0,h,3.8,1.02,.205,wood)
fk.box(0,0,.84,4,1.12,.12,wood)
fk.solid(0,0,.45,4,1.12,.90)
for j in range(7):
    c = canvas if j%2 else jade
    x = (j-3)*.57
    fk.box(x,0,3.23,.58,2.38,.065,c,tilt=-14)
    fk.box(x,1.15,2.84,.58,.085,.24,c)
    fk.box(x,1.15,2.72,.58,.09,.04,white)
for side in (-1,1):
    x = side*1.25
    fk.solid(x,0,1.025,1.38,1.02,.25)
    for y in (-.47,.47):
        fk.box(x,y,1.0,1.38,.08,.2,wood)
        fk.box(x,y,1.12,1.38,.09,.055,white)
    for end in (-.66,.66):
        fk.box(x+end,0,1.0,.06,.97,.2,wood)
    for j in range(4):
        for k in range(3):
            fruit = [yellow,finish('c05629'),finish('829c34')][(j+side)%3]
            fk.lathe(x+.31*(j-1.5),.294*(k-1),
                     [(.08,.91),(.157,1.07),(.07,1.225+.03*math.sin(j+k))],fruit,6)
# Scales and a small green display on the seller's side.
fk.box(0,-.19,.96,.64,.42,.12,post)
fk.lathe(0,-.19,[(.14,1.02),(.27,1.10)],white,10)
fk.box(0,.024,.97,.41,.032,.076,jade)
fk.export('stall','Reedmarket counter with striped canvas, scales and two trays of produce')

# The old ferry's weather screens rolled up between corrugated ribs.
twine = fk.paint('Hemp straps','815335',tex='timber')
honey = fk.paint('Honey glass','ffae39',light=1.35)
def swag(i,j):
    t = i/8
    return (-3+6*t, -2.6+j*1.55, 4.93+.55*j-(.6+.13*j)*math.sin(math.pi*t))

for i in range(8):
    corners = [swag(i,0),swag(i+1,0),swag(i+1,1),swag(i,1)]
    fk.face(corners,canvas,(0,0,-1))
    fk.face(corners,canvas,(0,0,1))
    fk.bar(swag(i,0),swag(i+1,0),.047,twine,5)
for x in (-2.3,2.3):
    fk.bar((x,-.15,5.63),(x,-.15,3.71),.022,post,5)
    fk.lathe(x,-.15,[(.11,3.45),(.21,3.6),(.19,3.86)],honey,10)
    fk.lathe(x,-.15,[(.29,3.86),(.09,4.03)],post,10)
    for i in range(3):
        fk.bar((x,-.16,3.46),(x+.075*i,-.18,2.86+.09*i),.055,twine,6)
for i in range(6):
    t = i/5
    fk.bar((-2.95+5.9*t,-1.15,5.39-.69*math.sin(math.pi*t)),
           (-2.95+5.9*t,-.02,6.06),.037,twine,5)
fk.export('drape','Ferry stall stormcloth, lashing loops and paired amber lanterns')

# Each tile is six 2 m bays. Godot fits its rows to the received terrain.
asphalt = fk.paint('Blue asphalt','5f6362',tex='tarmac')
gravel = fk.paint('Gravel','ae8f6d',tex='rock')
dirt = fk.paint('Laterite','b28d60',tex='tarmac')
for key,width in [('paved',10),('freight',12),('track',8),('trail',3)]:
    w = width/2
    for j in range(6):
        paved = width>=10
        course = asphalt if paved else dirt
        edge = white if paved else gravel
        stripe = yellow if paved and j<3 else course
        bands = [(-w-1,gravel),(-w,edge),(-w+.14,course),(-.08,stripe),
                 (.08,course),(w-.14,edge),(w,gravel),(w+1,None)]
        for (left,c),(right,_) in zip(bands,bands[1:]):
            y = j*2
            fk.face([(left,y,0),(right,y,0),(right,y+2,0),(left,y+2,0)],c,(0,0,1))
    fk.export(key,'Twelve metre '+key+' road tile with shoulders')
fk.done()
