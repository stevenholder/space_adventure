"""Breakwater Compact. Blender 4.5 --background --python breakwater.py [-- scene.blend].
One unit is one metre. +Y is the service face in Blender, +Z after registry import.
"""
import sys
import math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from station_kit import box, tube, shaft, shape, frame, finish, export, finish_kit, ivory, rim, steel, ink, safety, brass, warm, mint

blue=finish('Coastguard cobalt','264f91',.32,.33)
seal=finish('Deep blue trim','192f50',.33,.28)
window=finish('Solar glass','244560',.17,.44)
glow=finish('Cabin lights','ffae43',.22,light=2.8)
rubber=finish('Fender','191d24',.74)
grit=finish('Salt granite','64656a',.84)
deck=finish('Tarmac','676970',.34,.19)
white=finish('Deck markings','e7e2cf',.66)
def bar(a,b,r,c=steel,n=6): tube([a,b],r,c,n)
def pole(x,y,z,h,r,c=steel,n=8): bar((x,y,z),(x,y,z+h),r,c,n)
def emit(key,title,x,y): export('breakwater',key,title,(x,y,0))
def profile(points,y,d,c):
    # Profile in the XZ plane, extruded around Y.
    n=len(points)
    shape([(x,v,z) for v in (y-d/2,y+d/2) for x,z in points],
          [tuple(range(n)),tuple(range(n,2*n))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],c)
def aerial(x,y,z):
    pole(x,y,z,.75,.11)
    pole(x,y,z+.75,1.16,.04,ink)
    pole(x,y,z+1.91,.18,.046,safety)
    pole(x+.21,y,z,1.24,.032,ink)
def rail(x,y,z,w):
    tube([(x-w/2,y,z),(x-w/2,y,z+.47),(x+w/2,y,z+.47),(x+w/2,y,z)],.036,brass,6)
    pole(x,y,z,.47,.032,brass,6)

# Stepped lintel and buttresses. Access from either side.
for s in [-1,1]:
    profile([(s*x,z) for x,z in [(3.12,-.32),(5.87,-.32),(5.23,5.44),(3.12,5.44)]],0,1.98,ivory)
    box(s*4.47,0,.22,2.91,2.18,.71,steel,.09)
    box(s*4.45,0,.53,2.73,2.15,.15,blue)
    box(s*4.25,0,4.85,2.21,2.03,.095,steel)
    box(s*4.32,0,3.66,2.33,2.02,.052,rim)
    box(s*4.38,0,1.22,2.52,2.01,.04,steel)
    box(s*3.36,0,2.02,.18,2.08,4.05,ink)
    box(s*3.36,0,2.03,.105,2.12,3.89,rim)
    box(s*3.1,0,4.14,1.85,2.16,.27,ink,roll=s*-46)
    box(s*3.08,0,4.12,1.66,2.18,.19,ivory,roll=s*-46)
    box(s*2,0,4.56,.83,1.37,.11,warm)
    for k in [-1,1]:
        box(s*4.57,k*1.2,5.84,.35,.15,.36,steel,.03)
        shaft(s*4.57,k*1.29,5.84,.066,.09,rim,8)
    rail(s*1.32,0,5.99,2.18)
    aerial(s*4.67,0,5.87)
box(0,0,4.95,7.2,2.12,.62,ivory,.06)
box(0,0,4.64,5.13,2.12,.12,steel)
profile([(-5.92,5.18),(-5.69,5.95),(5.69,5.95),(5.92,5.18),(5.54,5.02),(3.75,5.02),
         (3.41,4.78),(-3.41,4.78),(-3.75,5.02),(-5.54,5.02)],0,2.43,blue)
box(0,0,5.97,11.31,2.32,.08,seal)
for x in [-1.94,1.94]:
    box(x,0,4.67,.91,2.38,.16,ink)
    box(x,0,4.65,.74,2.41,.079,warm)
emit('arch','Breakwater harbour lintel and chamfered pylons',0,0)

# Bolt-on gate appliance. Reused on all four faces.
box(0,.05,2.5,1.02,.13,1.83,steel,.048)
box(0,.126,2.5,.88,.06,1.71,ink)
for i in range(12): box(0,.195,1.78+.13*i,.86,.11,.055,steel,tilt=17)
box(0,.13,4,.52,.29,.82,ink,.07)
pole(0,.32,3.82,.53,.158,glow,10)
for z in [3.78,3.9,4.1,4.29,4.39]: pole(0,.32,z,.046,.197,steel,10)
for s in [-1,1]:
    bar((s*.14,.437,3.79),(s*.14,.437,4.4),.018,ink)
    tube([(s*.68,0,2.09),(s*.68,.24,2.13),(s*.68,.24,2.82),(s*.68,0,2.87)],.046,brass,6)
    tube([(s*.83,0,.45),(s*.83,.075,1.12),(s*.62,.075,1.4),(s*.62,.075,1.62)],.029,ink,6)
for j in range(3):
    tube([(.29*math.cos(i*math.tau/14),.17+.067*j,1.19+.395*math.sin(i*math.tau/14)) for i in range(15)],.033,safety,6)
box(0,.19,1.55,.16,.36,.16,rim)
emit('lamp','Caged amber beacon, ventilation and coiled rescue rope',8,0)

# Walk-in module. Maintain a 3.6 m clear opening between the folded leaves.
profile([(-5,3.18),(5,3.18),(5,3.49),(3.74,4.82),(-3.74,4.82),(-5,3.49)],0,6.52,ivory)
box(0,-3.18,1.53,10,.27,3.52,ivory)
for s in [-1,1]:
    box(s*4.84,0,1.53,.32,6.55,3.52,ivory)
    box(s*3.48,3.17,1.53,3.04,.28,3.52,ivory)
    box(s*3.48,3.33,1.9,2.7,.14,2.24,steel)
    box(s*3.48,3.41,2.13,2.43,.046,1.47,window)
    box(s*3.48,3.45,2.74,2.34,.037,.079,glow)
    box(s*3.48,3.44,1.82,2.44,.059,.071,rim)
    box(s*4.69,0,1.71,.14,6.92,3.44,rim)
    box(s*4.29,0,3.98,.32,6.75,1.67,steel,roll=44*s)
    for z,h,c in [(.2,.68,steel),(.64,.21,blue),(3.32,.23,blue)]:
        box(s*4.98,0,z,.23,6.68,h,c)
        box(s*3.53,3.32,z,3.08,.18,h,c)
    for y in [-2.18,0,2.18]:
        box(s*5,y,1.97,.15,1.99,2.17,steel)
        box(s*5.11,y,2.08,.08,1.64,1.36,window)
        box(s*5.16,y,2.68,.04,1.53,.077,glow)
        box(s*5.17,y,2.12,.04,.075,1.32,rim)
for z,h,c in [(.28,.92,steel),(3.32,.23,blue)]:
    box(0,-3.33,z,10,.16,h,c)
box(0,0,4.87,7.69,6.7,.23,ink)
box(0,0,5,7.31,6.7,.16,rim)
box(0,3.65,3.31,8.41,1.36,.27,steel,.05)
box(0,4.31,3.31,8.37,.09,.15,brass)
for x in [-3,0,3]: box(x,3.89,3.15,1.47,.31,.08,warm)
box(0,3.32,4.03,6.55,.21,1.06,ivory,.062)
box(0,3.45,4.03,6.25,.12,.79,blue)
for x in [-2,2]:
    rail(x,2.8,5.09,3.58)
    box(x,-.8,5.28,2.69,2.64,.49,steel,.071)
    for j in range(6): box(x,-1.76+j*.39,5.57,2.46,.18,.12,rim)
aerial(3.22,0,5.05)
emit('depot','Walk-in harbour service module',0,12)

frame(4.55,-.63,3.23,.53,3.37,.66,.28,rim)
frame(4.13,-.66,3.05,.41,3.42,.5,.18,steel)
box(0,3.27,3.02,4,.47,.38,ink)
for s in [-1,1]:
    box(s*1.94,3.58,1.46,.27,.41,2.89,steel)
    box(s*1.82,3.58,1.48,.09,.24,2.87,brass)
    for j in range(4): box(s*1.76,3.58,.38+j*.61,.036,.28,.25,ink)
    box(s*2.16,4.03,1.73,.103,.05,1.2,glow)
    box(s*3.04,3.53,1.2,1.36,.55,.37,ivory,.07)
    box(s*3.04,3.83,1.24,1.12,.16,.11,blue)
    for k in [-1,1]: pole(s*2.56+k*.23,4.19,.03,.85,.08,brass)
    bar((s*4.54,3.14,2.82),(s*4.54,-3,2.82),.092,steel)
    bar((s*4.54,3.14,2.57),(s*4.54,-3,2.57),.059,brass)
    box(s*4.62,0,.51,.15,6.04,.94,blue)
    for j in range(7): box(s*4.55,-3+j,1.53,.11,.092,2.94,rim)
for j in range(3):
    y=1.93-j*2.06
    box(0,y,3.1,9.41,.32,.14,ink)
    for x in [-2.78,0,2.78]: box(x,y,3.01,2.34,.16,.048,warm)
box(0,0,.007,9.47,6.52,.124,steel)
for j in range(8):
    for i in range(5):
        box((j-3.5)*1.16,(i-2)*1.21,.077,1.148,1.195,.026,rim)
for s in [-1,1]:
    box(s*1.58,.52,.094,.063,5.94,.008,brass)
box(0,3.5,.056,3.56,1.06,.047,steel)
box(0,4,.084,3.56,.063,.01,brass)
emit('doors','Folded shutters, service lanes and ceiling light strips',11,10)

# Rescue station. A hydraulic patient cot with rails, lift frame, IV pole and monitor.
pad=finish('Triage vinyl','309799',.47)
box(0,0,.25,.82,1.88,.16,steel,.035)
for s in [-1,1]:
    bar((-.34,s*.66,.31),(.34,s*.66,.75),.052,steel)
    bar((.34,s*.66,.31),(-.34,s*.66,.75),.052,brass)
    bar((s*.56,-.65,.76),(s*.56,-.65,1.12),.031,rim)
    bar((s*.56,-.65,1.12),(s*.56,.69,1.12),.031,rim)
    bar((s*.56,.69,1.12),(s*.56,.69,.76),.031,rim)
    for t in [-1,1]: pole(s*.34,t*.81,.084,.17,.092,rubber)
box(0,0,.79,1.13,2.39,.16,ivory,.034)
box(0,.36,.931,.99,1.6,.19,pad,.048)
box(0,-.79,1.087,.98,.86,.19,pad,.034,tilt=-23)
box(0,-.96,1.25,.71,.34,.12,white,.041,tilt=-23)
for y in [.22,.72]: box(0,y,1.034,1.03,.11,.026,ink)
pole(.48,-1.14,.24,2.13,.03,rim)
bar((.11,-1.14,2.36),(.58,-1.14,2.36),.026,steel)
box(.19,-1.14,2.13,.16,.09,.32,white)
box(.19,-1.08,2.08,.12,.05,.16,pad)
box(-.12,-1.24,1.76,.92,.15,.51,ink,.039)
for j in range(11):
    box(-.48+.069*j,-1.153,1.74,.05,.017,.026+(.19 if j in [3,7] else .04),mint)
emit('cot','Rescue cot, patient monitor and infusion rack',12,-16)

# Insulated pallet rack, removable cold-chain bins, frost strip, status lights.
frost=finish('Cold blue bins','7eafca',.36,.18)
for s in [-1,1]:
    for t in [-1,1]: box(.59*s,.99*t,1.34,.089,.09,2.58,blue)
for j in range(4):
    box(0,0,.21+j*.74,1.31,2.14,.085,steel)
    if j==3: continue
    for s in [-1,1]:
        y=s*.487
        box(0,y,.553+j*.74,1.11,.88,.57,frost if j!=1 else ivory)
        for h in [.33,.81]: box(0,y,h+j*.74,1.16,.918,.077,seal)
        for t in [-1,1]:
            box(t*.565,y,.59+j*.74,.042,.36,.142,ink)
            box(t*.592,y,.59+j*.74,.014,.29,.049,mint)
            box(t*.577,y-.291,.46+j*.74,.028,.124,.151,white)
box(0,0,2.56,1.22,2.06,.19,rim)
box(0,0,2.69,1,.49,.088,mint)
emit('rack','Insulated stores and latching cold-chain bins',15,-16)

# Rear service cabinet shared by all three buildings.
for x in [-.88,0,.88]:
    box(x,0,.55,.85,.82,.93,blue)
    for j in range(3):
        box(x,.418,.32+j*.28,.79,.057,.235,ivory)
        box(x,.47,.38+j*.28,.31,.058,.05,steel)
box(0,0,1.05,2.77,.95,.12,rim,.032)
for x in [-.94,.95]:
    for i in range(3):
        pole(x+i*.142-.14,.02,1.11,.22,.057,white)
        pole(x+i*.142-.14,.02,1.32,.063,.052,safety)
box(0,-.2,1.45,1.24,.21,.69,ink,.04)
for j in range(5):
    box(-.14,-.085,1.64-j*.085,.75-j*.062,.015,.041,mint if j!=2 else brass)
    box(.4,-.085,1.64-j*.085,.18,.015,.039,glow)
emit('bench','Intake counter with sample vials, drawers and monitor',20,-16)

# Cold-room evaporator.
box(0,0,1.53,2.68,.86,2.9,ivory,.065)
for s in [-1,1]:
    x=.63*s
    box(x,.44,1.33,1.12,.072,2.12,seal)
    box(x,.49,1.47,.95,.062,1.52,frost)
    box(x,.545,2.16,.9,.06,.057,mint)
    box(x-s*.29,.59,1.27,.065,.087,.48,rim)
    shaft(x,.49,2.68,.29,.22,ink,16)
    for j in range(4): box(x,.617,2.68,.47,.048,.036,rim,roll=j*45)
    shaft(x,.65,2.68,.073,.047,steel)
emit('chiller','Compressor cabinets with fan grilles',24,-16)

# Chart table with a relief model of the basin, inlaid navigation grid and markers.
box(0,0,.47,1.55,.92,.78,blue,.055)
box(0,0,.88,2.55,1.56,.19,steel,.04)
box(0,0,.98,2.33,1.34,.05,window)
for i in range(11): box((i-5)*.206,0,1.012,.009,1.29,.011,rim)
for j in range(7): box(0,(j-3)*.194,1.012,2.31,.009,.012,rim)
for j in range(8):
    x=(j-3.5)*.264
    box(x,-.44,1.069,.255,.34,.089,ivory)
    if j%3==0: box(x,-.23,1.131,.2,.62,.133,brass)
for x,y in [(-.55,.29),(.75,.41),(.04,.16)]:
    pole(x,y,1.006,.04,.091,mint)
    pole(x,y,1.03,.18,.017,glow)
for s in [-1,1]:
    box(s*1.22,0,1.014,.056,1.45,.061,mint)
emit('chart','Port relief table and channel markers',28,-16)

# Tower frame: azimuth zero is the west entrance. Blender -Y points north.
def at(a,r,h):
    return (-r*math.cos(a),-r*math.sin(a),h)
def arc_panel(a,b,r0,r1,lo,hi,c):
    shape([at(t,r,h) for h in (lo,hi) for t,r in ((a,r0),(a,r1),(b,r1),(b,r0))],
          [(0,1,2,3),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],c)

turn=math.tau/32
deck_z=15.36
for j in range(16):
    a,b=2*j*turn,(2*j+2)*turn
    low=2.95 if j in [0,15] else -.25
    arc_panel(a,b,3.12,3.37,low,deck_z,ivory)
    for h,d,c in [(.06,.52,steel),(3.1,.53,blue),(13.97,.93,blue),(14.9,.29,brass)]:
        if h>=low: arc_panel(a,b,3.36,3.47,h,h+d,c)
    bar(at(a,3.38,2.95 if j==0 else 0),at(a,3.38,deck_z),.09,rim)
pole(0,0,-.1,deck_z+.03,1.12,steel,16)
for s in [-1,1]:
    box(-3.17,s*1.27,1.51,.61,.25,3.05,blue)
    box(-3.49,s*1.27,1.65,.05,.094,2.11,warm)
box(-3.22,0,3.22,.57,2.82,.65,blue)
box(-3.34,0,2.91,.35,2.2,.07,warm)
emit('watch','Open harbour tower shaft with west entrance',26,10)

# One 5.12 m rise, instanced three times in the zone.
for j in range(32):
    a,b=j*turn,(j+1)*turn
    h=.16*(j+1)
    arc_panel(a,b,1.09,3.17,h-.135,h,steel)
    arc_panel(a,a+.023,1.17,3.05,h,h+.009,brass)
    if j%4==0:
        bar(at(a,1.2,h),at(a,1.2,h+1.01),.047,rim)
        arc_panel(a,a+.055,2.76,2.94,h,h+.015,warm)
tube([at(j*turn,1.2,1.17+j*.16) for j in range(33)],.055,brass,6)
emit('flight','Spiral flight with amber nosings and inside handrail',34,9)

# Open stairwell for the final half turn. Room floor is local zero.
pole(0,0,-.16,.16,1.16,steel,16)
for j in range(16):
    a,b=2*j*turn,(2*j+2)*turn
    arc_panel(a,b,1.06 if j<8 else 3.06,5.72,-.18,0,steel)
    arc_panel(a,b,5.54,5.82,-.56,.67,ivory)
    arc_panel(a,b,5.71,5.89,-.51,-.16,blue)
    arc_panel(a,b,5.47,5.83,.66,.78,brass)
    bar(at(a,5.66,.69),at(a,5.84,3.19),.096,ink)
emit('gallery','Panoramic watch room with structural glazing frame',33,18)
for j in range(8,16):
    a,b=2*j*turn,(2*j+2)*turn
    for r in [1.16,3.08]:
            bar(at(a,r,0),at(a,r,1),.043,rim)
            bar(at(a,r,1),at(b,r,1),.051,brass)
bar((1.1,0,1),(3.08,0,1),.05,brass)
emit('guard','Lookout stairwell guard rails',24,19)

for j in range(16):
    a,b=2*j*turn,(2*j+2)*turn
    arc_panel(a,b,5.66,5.68,.76,3.16,window)
emit('glazing','Wraparound observation windows',43,18)
pole(0,0,3.09,.21,5.98,ink,16)
pole(0,0,3.29,.38,6.16,ivory,16)
pole(0,0,3.67,.25,5.83,blue,16)
pole(0,0,3.92,.32,2.79,steel,16)
pole(0,0,4.24,.45,1.54,ivory,16)
for j in range(8):
    a=j*4*turn
    bar(at(a,1.1,3.02),at(a,3.8,3.02),.097,rim)
    bar(at(a,2.33,2.96),at(a,3.58,2.96),.045,warm)
aerial(0,0,4.69)
aerial(2.13,.67,4.24)
emit('crown','Watch room ribbed canopy, strip lights and antennas',45,8)

# Paired traffic consoles. The live screens are driven by Godot.
box(0,0,.13,2.72,1.03,.22,ink,.045)
for s in [-1,1]:
    box(s*1,0,.55,.54,.89,.8,blue,.058)
    box(s*1,.46,.53,.41,.035,.58,rim)
    for j in range(5): box(s*1,.49,.42+j*.057,.34,.029,.022,ink)
box(0,0,1,2.75,1.03,.16,ivory,.04)
box(0,.51,1.02,2.58,.04,.061,brass)
box(0,-.32,1.52,2.65,.19,.99,ink,.054)
for s in [-1,1]:
    box(s*.647,-.211,1.53,1.255,.052,.871,steel,.023)
    box(s*.647,.2,1.088,.86,.41,.032,ink)
    for j in range(4):
        for k in range(8):
            box(s*.647-.338+k*.096,.076+j*.082,1.118,.079,.061,.028,rim if j!=0 else mint)
    for j in range(5):
        pole(s*1.17,.029+j*.083,1.07,.077,.032,glow if j==1 else rubber,6)
    box(s*1.17,-.325,2.035,.25,.15,.054,mint)
box(0,-.42,2.041,.62,.13,.062,rim)
emit('console','Harbour traffic workstation with dual displays',18,-12)
# Cantilever rescue hoist, with an exposed hydraulic ram and lifting slings.
for z,h,r,c in [(-.2,.65,1.01,steel),(.45,.32,.87,brass),(.77,1.19,.64,ivory),(1.96,.28,.69,ink)]:
    pole(0,0,z,h,r,c,12)
box(0,0,4,.85,.79,4.01,ivory,.09)
box(-.44,0,4.4,.14,.6,2.88,blue)
profile([(-.49,5.64),(4.52,5.48),(4.83,5.77),(4.75,6.01),(0,6.39),(-.49,6.25)],0,.72,ivory)
for x,z in [(0,6),(4.57,5.74)]:
    shaft(x,0,z,.41,.91,steel,12)
    shaft(x,0,z,.23,1,ink,12)
bar((.32,0,3),(2.33,0,5.61),.21,steel)
bar((.31,.24,3.06),(1.89,.24,5.09),.14,brass)
bar((1.85,.24,5.05),(2.29,.24,5.61),.081,rim)
for s in [-1,1]:
    for i in range(4): box(.84+.98*i,s*.37,5.87,.094,.04,.44,steel)
    box(s*.29,.41,4.37,.065,.06,1.78,rim)
for s in [-1,1]:
    box(1.98,s*.38,5.87,2.86,.05,.31,blue)
    bar((-.33,s*.42,2.5),(-.33,s*.42,5.67),.053,ink)
    box(.34,s*.42,4.19,.105,.065,2.53,brass)
    box(3.71,s*.31,5.49,.36,.19,.13,warm)
    for i in range(8):
        box(0,s*.45,2.6+i*.36,.6,.055,.044,steel)
pole(0,0,6.38,.17,.099,glow)
emit('davit','Hydraulic launch davit and slings',-13,9)

# The bridle unhooks and parks offshore during maintenance. The winch cable changes length in Godot.
for x in [-1.68,1.68]:
    for y in [-.84,.84]:
        bar((0,0,3.25),(x,y,.71),.038,brass)
        pole(x,y,.68,.15,.082,ink)
shaft(0,0,3.29,.18,.26,brass)
shaft(0,0,3.29,.097,.29,steel)
emit('strops','Rescue launch lifting bridle with travelling block',13,-12)

# Piled caisson under the slewing ring. Yellow fenders sit above high water.
for h,d,r,c in [(-1.4,1.78,2.03,grit),(.28,.23,2.14,rubber),(.49,.19,2.11,brass),(.68,.16,2.04,steel),(.84,.09,1.58,rim)]:
    pole(0,0,h,d,r,c,16)
for j in range(12):
    a=math.tau*j/12
    x,y=math.cos(a),math.sin(a)
    pole(x*2.01,y*2.01,-.3,.96,.152,ink)
    pole(x*2.01,y*2.01,.54,.16,.152,brass)
    if j%3==0:
        pole(x*1.84,y*1.84,.84,.26,.071,steel)
        pole(x*1.84,y*1.84,1.1,.18,.079,glow)
emit('caisson','Offshore piled pedestal and tide fenders',7,-12)

box(0,0,.12,1.48,.87,.31,steel,.066)
box(0,0,.65,1.2,.66,.94,blue,.052)
box(0,0,1.18,1.4,.78,.26,ivory,.045)
box(0,-.19,1.53,1.22,.24,.61,ink,.043)
box(0,-.052,1.55,1.06,.044,.44,window)
for i in range(6):
    box(-.41+i*.146,-.02,1.49,.09,.028,.062+.04*i,mint if i<4 else glow)
for x in [-.54,.54]:
    pole(x,.25,1.29,.17,.038,steel)
    pole(x,.25,1.46,.115,.076,safety)
for i in range(5):
    pole(-.28+i*.14,.21,1.29,.058,.047,warm if i==2 else ink)
emit('controls','Quay crane joysticks and load monitor',2,-12)

# RHIB model sits at hook centre in game. Faceted stepped keel, orange collar.
def hull(z,w,l,h,c):
    outline=[(-l*.92,-w),(.47*l,-w),(.89*l,-.56*w),(l,0),(.89*l,.56*w),(.47*l,w),(-l*.92,w)]
    shape([(x*s,y*s,z+offset) for s,offset in [(.83,0),(1,h)] for x,y in outline],
          [tuple(range(7)),tuple(range(7,14))]+[(i,(i+1)%7,(i+1)%7+7,i+7) for i in range(7)],c)
hull(0,.96,2.43,.43,steel)
hull(.36,1.05,2.62,.26,rubber)
hull(.59,1.03,2.58,.22,safety)
hull(.81,.83,2.12,.1,ivory)
profile([(-1.39,.83),(1.39,.83),(.98,1.74),(-1.39,1.74)],0,1.31,ivory)
for s in [-1,1]:
    for j in range(3): box(-.96+j*.77,.665*s,1.36,.68,.055,.52,window,.052)
    bar((-1.9,s*.88,.78),(-1.9,s*.88,1.15),.025,rim)
    bar((-1.9,s*.88,1.15),(-1.31,s*.65,1.15),.025,rim)
    box(1.17,s*.315,1.37,.084,.54,.55,window,roll=-24)
box(-.21,0,1.79,2.61,1.52,.13,blue,.037)
box(-.98,0,1.93,.21,1.12,.12,glow)
box(-2.42,0,.61,.56,.77,.89,ink,.093)
pole(-.49,0,1.82,.6,.034,steel)
pole(-.49,0,2.42,.12,.079,mint)
emit('launch','Compact lifeboat with rubber collar, wheelhouse and beacon',-9,4)

# Expedition carrier, separate reusable wheel bogies.
box(0,0,.66,2.15,4.93,.62,ink,.08)
box(0,-.83,1.52,2.33,3.48,1.97,ivory,.18,2)
box(0,1.84,1.16,2.26,1.66,.89,blue,.18)
box(0,1.04,1.87,2.08,1.67,1.14,blue,.15)
box(0,1.89,1.96,1.83,.13,.76,ink,.04,tilt=19)
box(0,1.985,1.97,1.68,.09,.63,window,.047,tilt=19)
box(0,2.03,1.95,.076,.12,.68,steel,tilt=19)
box(0,2.67,.71,2.43,.32,.32,steel,.08)
box(0,2.69,1.14,1.43,.15,.37,ink)
for j in range(3): box(0,2.79,1.03+j*.11,1.16,.052,.04,rim)
for s in [-1,1]:
    box(s*.91,2.68,1.26,.33,.13,.24,warm)
    box(1.06*s,1.08,1.99,.09,1.16,.58,window,.051)
    box(1.12*s,1,1.36,.11,1.76,.28,ivory)
    box(s*1.17,-.95,1.63,.08,3.01,.56,blue)
    box(s*1.21,-1.8,1.69,.065,.7,.31,window)
    for j in range(3): box(s*1.2,-2.11+j*.9,1.56,.06,.05,1.4,rim)
    box(s*.92,0,2.61,.1,4.27,.12,steel)
    box(s*.63,1.53,2.65,.59,.21,.2,glow)
box(0,.1,2.83,1.57,1.06,.47,brass,.07)
for s in [-1,1]: box(s*.48,.1,2.83,.086,1.1,.51,steel)
emit('carrier','Six-wheel coast rescue tender with roof equipment',-16,0)
for s in [-1,1]:
    for y in [-1.71,-.36,1.66]:
        for x,r,d,c in [(1.12,.61,.46,rubber),(1.36,.39,.08,steel),(1.41,.26,.09,rim),(1.46,.13,.08,ink)]:
            bar(((x-d/2)*s,y,.58),((x+d/2)*s,y,.58),r,c,12)
        box(s*1.22,y,1.24,.43,1.16,.13,steel,.05)
emit('bogies','Armoured all-terrain tyres and hubs',-20,0)

# Panelled pavement / grated drain, in 6 m increments.
for j in range(4):
    for s in [-1,1]:
        box(s*1.49,-2.25+j*1.5,.019,2.96,1.485,.048,deck)
        for x in [.12,2.71]:
            box(s*x,-2.25+j*1.5,.046,.092,1.45 if x>1 else .61,.004,brass if x>1 else white)
box(0,2.74,.049,5.97,.42,.009,ink)
for i in range(55): box(-2.9+i*.107,2.74,.056,.05,.41,.013,rim)
emit('quay','Wet dock panels with slotted storm drain',-30,0)
for i in range(3):
    y=2*i-2
    box(0,y,.28,.31,.33,.81,rim,.047)
    box(0,y,.61,.33,.36,.11,brass)
    pole(0,y,.65,.052,.072,warm)
for z in [.25,.54]: bar((0,-3,z),(0,3,z),.034,brass)
box(0,0,.065,.41,5.99,.23,steel,.037)
emit('rail','Galvanised quay wall and safety rails',-24,0)

# Radar and running lights for rooflines.
pole(0,0,0,.58,1.05,steel,12)
pole(0,0,.58,.16,.93,blue,12)
for j in range(5):
    a,b=j*math.pi/10,(j+1)*math.pi/10
    pts=[(math.cos(k*math.pi/8)*max(.01,math.cos(t)),math.sin(k*math.pi/8)*max(.01,math.cos(t)),.74+math.sin(t)) for t in (a,b) for k in range(16)]
    shape(pts,[(i,(i+1)%16,(i+1)%16+16,i+16) for i in range(16)],ivory)
pole(0,0,1.74,.13,.069,glow)
emit('radar','Marine radar dome',-25,6)
# Retaining wall, 6m. Capped buttresses, cable trays, tide line and deck lights.
box(0,0,1.31,6,.64,3.24,ivory,.065)
box(0,0,.27,6,.9,.93,steel,.065)
box(0,0,2.66,6,.77,.41,blue,.038)
box(0,0,2.98,6,.84,.15,rim)
for s in [-1,1]:
    for x in [-2,0,2]:
        box(x,s*.35,1.55,1.78,.08,1.46,rim,.028)
        box(x,s*.4,1.55,1.64,.04,1.32,ivory)
        box(x,s*.43,1.03,1.57,.04,.09,blue)
    box(-.77,.44*s,2.66,.94,.11,.17,ink)
    box(-.77,.51*s,2.66,.78,.05,.074,warm)
    for i in range(2):
        bar((-3,.48*s,.57+i*.11),(3,.48*s,.57+i*.11),.046,ink)
for x in [-2.88,-1,1,2.88]:
    box(x,0,1.59,.23,1,3.25,steel,.036)
    box(x,0,2.9,.26,1.03,.28,brass)
    box(x,0,.55,.36,1.23,1.32,rim,.05)
emit('rampart','Marine blast wall with twin service conduits',0,-12)

# Lift-out dock. Long axis follows the hull after the boom slews 90 degrees.
box(0,0,.12,3.14,6.38,.22,steel,.035)
box(0,0,.25,.32,5.9,.22,rubber)
for i in range(7):
    y=(i-3)*.9
    box(0,y,.28,2.92,.16,.17,rim)
    for s in [-1,1]:
        box(s*.9,y,.52,.22,.29,.54,brass)
        box(s*.84,y,.76,.52,.36,.18,rubber,roll=s*22)
for s in [-1,1]:
    box(s*1.51,0,.38,.24,6.44,.66,blue,.047)
    box(s*1.51,0,.72,.27,6.4,.068,brass)
    for i in range(10):
        box(s*1.51,i*.61-2.8,.76,.26,.26,.032,ink)
    for y in [-3,0,3]:
        pole(s*1.5,y,.65,.66,.102,steel)
        pole(s*1.5,y,1.31,.18,.107,glow)
        pole(s*1.5,y,1.49,.05,.125,ink)
box(0,3.15,.37,2.82,.12,.52,blue,.02)
emit('cradle','Lift-out dry dock with rubber keel blocks and guide beacons',-7,-11)

# Secured cargo and dockside tools
for x,y,z,w,d,h,c in [(-.47,0,0,1.18,1.08,.82,blue),(.68,.04,0,.96,1.02,.74,ivory),(-.46,.07,.86,1,.75,.51,brass)]:
    box(x,y,z+h*.5,w,d,h,c,.065)
    for t in [.1,.92]: box(x,y,z+h*t,w+.04,d+.04,.089,steel)
    for t in [-1,1]:
        box(x+t*w*.32,y,z+h*.5,.072,d+.085,h+.05,ink)
        box(x+t*w*.32,y+d*.5+.052,z+h*.65,.1,.035,.115,rim)
    box(x,y+d*.5+.016,z+h*.54,.32,.05,.18,white)
    for i in range(4): box(x-.1+.038*i,y+d*.5+.045,z+h*.54,.021,.01,.125,ink)
emit('stores','Strapped emergency stores and first aid cases',-12,-11)

for s in [-1,1]:
    pole(.51*s,0,0,.86,.394,blue if s<0 else safety,12)
    for z in [.04,.23,.67,.86]:
        pole(.51*s,0,z,.054,.411,steel,12)
    pole(.51*s,.18,.91,.047,.068,rim)
    for j in range(3):
        pts=[(.51*s+.351*math.cos(i*math.pi/8),.351*math.sin(i*math.pi/8),1+j*.081) for i in range(17)]
        tube(pts,.044,brass,5)
emit('drums','Emergency hose coils and sealed drums',-15,-11)

# Service bollard with a split lamp and protective cage
pole(0,0,-.12,.4,.34,steel)
pole(0,0,.28,3.66,.094,rim)
pole(0,0,.28,.84,.16,brass)
pole(0,0,.85,.12,.17,ink)
for s in [-1,1]:
    bar((0,0,3.1),(s*.69,0,3.86),.043,steel)
    box(s*.46,0,3.91,.96,.35,.16,ink,.037)
    box(s*.46,0,3.816,.81,.29,.054,warm)
pole(0,0,3.98,.2,.087,glow)
emit('flood','Twin deck floodlight',-19,-11)
finish_kit()
