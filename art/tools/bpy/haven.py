"""Haven Port. Run with Blender 4.5 --background --python haven.py [-- /path/to/port.blend].
Metres. +Y faces the arriving pilot after the registry turn."""
import sys
import math
import random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from station_kit import (box, tube, shaft, shape, frame, finish, export, finish_kit, ink, steel,
                         brass, warm, rim, ivory, safety, navy, mint, piping, greens)

random.seed(193)
sand = finish('Sandstone enamel', 'd3c4a7', .53, .12)
glass = finish('Smoked blue', '254354', .16, .44)
canvas = finish('Saffron canvas','f3a02a', .86)
sun = finish('Signal yellow','ffac26',.31,light=2.1)
ember = finish('Ceramic heater','ff5c14',.3,light=3)
rubber = finish('Wheel rubber','27282b',.88)
deck = finish('Tarmac','75777a',.61,.21)
wood = finish('Packing pine','9d6a42',.84)
red = finish('Orchard red','d9451f',.51)
lime = finish('Pear','adbe36',.62)

def pole(x,y,a,b,r,c,n=12):
    tube([(x,y,a),(x,y,b)],r,c,n)

def hoop(x,y,z,r,d,c,n=48):
    tube([(x+r*math.cos(math.tau*i/n),y+r*math.sin(math.tau*i/n),z)
          for i in range(n+1)],d,c,8)

def crate(x,y,z,w=.8,h=.62,c=sand):
    box(x,y,z+h/2,w,w*.77,h,c,.044)
    for s in [-1,1]:
        box(x,y,z+h*(.5+.42*s),w+.035,w*.77+.04,.046,steel,.012)
        box(x+w*.32*s,y,z+h*.5,.042,w*.77+.055,h+.012,ink)
    box(x,y+w*.39,z+h*.5,.28,.016,.12,ivory)
    box(x-.07,y+w*.405,z+h*.5,.078,.02,.086,safety)

def plate(x,y,z,w,h):
    box(x,y,z,w,.34,h,ink,.069,2)
    box(x,y+.09,z,w-.08,.29,h-.09,ivory,.047,2)
    for s in [-1,1]:
        box(x,y+.245,z+s*(h/2-.095),w-.32,.018,.029,brass)
        for t in [-1,1]:
            shaft(x+s*(w/2-.14),y+.245,z+t*(h/2-.18),.033,.035,steel)

def rear_plate(y,z,w,h):
    box(0,y,z,w,.32,h,ink,.052,2)
    box(0,y-.15,z,w-.09,.16,h-.085,ivory,.044)
    for s in [-1,1]:
        box(0,y-.236,z+s*(h/2-.099),w-.29,.013,.025,brass)
        for t in [-1,1]:
            shaft(t*(w/2-.145),y-.243,z+s*(h/2-.172),.031,.031,steel)

# Portal with armored, clipped shoulders, stacked bearings and apron guide lights.
for s in [-1,1]:
    x=s*3.45
    box(x,0,1.88,.69,1.05,4.16,steel,.11,2)
    for i in range(3):
        box(x,.09,.69+i*1.16,.77,1,1.1,ivory,.055,2)
        box(x,.61,.65+i*1.16,.59,.045,.085,sand)
    box(x,.01,.37,1.03,1.38,1.13,ink,.12,2)
    box(x,.09,.53,.96,1.35,.51,brass,.074)
    box(x,.72,2.48,.31,.1,1.24,ink,.03)
    box(x,.78,2.48,.104,.04,.95,warm)
    box(x*.89,0,3.44,1.5,.98,.47,steel,.046,roll=-s*42)
    box(x*.88,.39,3.48,1.5,.23,.31,ivory,.035,roll=-s*42)
    pole(x,.1,4.33,5.76,.044,steel)
    # Wind-tensioned pennants, with brass head rails and folded hems.
    tube([(x,.1,5.68),(x+s*.75,.1,5.51)],.029,steel)
    pts=[]
    for j in range(9):
        for k in range(5):
            u,v=k/4,j/8
            pts.append((x+s*(.04+.7*u+.09*v*v),.1+.16*v*math.sin(5*u+3*v),5.64-1.43*v-.17*u))
    shape(pts,[(5*j+k,5*j+k+1,5*j+k+6,5*j+k+5) for j in range(8) for k in range(4)],canvas)
    for j in range(5): box(x,.739,1.08+.086*j,.4,.07,.035,ink)
    for j in [0,1]:
        box(s*(2.72+.19*j),.59,4.25,.12,.065,.72,brass,.01,roll=s*26)
box(0,0,4.26,7.72,1.08,1.22,steel,.14,2)
plate(0,.33,4.26,7.55,1.12)
for x in [-2.35,0,2.35]:
    box(x,.19,3.63,1.27,.51,.14,ink,.03)
    box(x,.27,3.55,1.09,.26,.055,warm,.016)
for s in [-1,1]:
    x=s*3.45
    for i in range(10):
        shaft(x+s*.29,.616,1.62+i*.18,.027,.04,steel)
    for z in [.23,.75,1.55,3.28]:
        for t in [-1,1]: shaft(x+.24*t,.784,z,.047,.026,rim)
    for u in range(3):
        y=-.36+.29*u
        tube([(x,y,3.4),(x,y,4.8),(s*3.16,y,5.08),(s*.77,y,5.08),(s*.48,y,5.36)],.102,steel if u!=1 else brass)
        for j in [1,1.88,2.77]:
            box(s*j,y,5.08,.1,.24,.24,ink,.025)
    box(x,.04,4.81,.71,1.16,.25,sand,.04)
    for j in range(3):
        box(x,.81,.46+j*.068,.55,.029,.022,ink)
    box(x,0,3.12,.87,1.27,.095,ink)
rear_plate(-.59,4.26,7.55,1.12)
export('haven','gateway','Haven Port pressure arch and arrivals signage',(0,0,0))

# Halo beacon. Narrow base matches the original solid relay mast.
for low,high,r,c in [(-.28,2,.52,steel),(1.9,9.8,.44,ivory),(9.8,11.8,.28,steel)]:
    pole(0,0,low,high,r,c,16)
for i in range(4):
    a=math.pi*i/2
    x,y=math.cos(a),math.sin(a)
    tube([(.46*x,.46*y,.1),(.49*x,.49*y,6),(.3*x,.3*y,9.7)],.093,brass)
    tube([(0,0,9.1),(1.69*x,1.69*y,10.1),(1.69*x,1.69*y,11.34)],.072,steel)
    pole(1.69*x,1.69*y,10.09,11.46,.046,warm)
for i in range(6):
    pole(0,0,1.7+i*1.45,1.83+i*1.45,.543,ink,16)
for z,r,d,c in [(10.1,1.69,.105,ink),(10.26,1.69,.165,sun),(10.49,1.69,.045,ivory),(9.99,1.5,.041,warm)]:
    hoop(0,0,z,r,d,c)
for s in [-1,1]:
    for j in range(3):
        x=s*(.64+.17*j)
        tube([(x,0,0),(x,0,1.94-.24*j),(s*.51,0,2.72-.24*j),(s*.51,0,5+j)],.076,steel)
        pole(x,0,1,1.15,.09,brass)
    pole(s*1.69,0,11.3,13.12,.042,steel)
    pole(s*1.69,0,13.04,13.22,.046,ember)
shaft(.48,.34,6.74,.57,.23,rim,24)
shaft(.48,.49,6.74,.51,.118,ivory,24)
shaft(.48,.64,6.74,.076,.28,steel)
export('haven','beacon','Four-spoke amber navigation halo',(0,-6,0))

# Open market. Curved cloth panels, seams, scalloped hem, stalls and produce.
for s in [-1,1]:
    for y in [-1.36,1.24]:
        pole(2.46*s,y,-.31,4.25 if y<0 else 2.98,.069,steel)
        pole(2.46*s,y,-.23,.27,.138,ink)
        pole(2.46*s,y,2.38,2.54,.104,brass)
    tube([(2.46*s,-1.39,4.19),(2.46*s,1.26,2.9)],.049,steel)
    box(2.04*s,.91,2.39,.27,.27,.37,warm,.04)
    for z in [2.19,2.57]: box(2.04*s,.91,z,.34,.34,.073,ink,.02)
    pole(2.04*s,.91,2.58,3.09,.019,ink)
for i in range(12):
    x=-2.7+.45*i
    pts=[]
    for j in range(10):
        t=j/9
        for k in range(3):
            pts.append((x+.225*k,-1.64+t*3.38,4.21-1.36*t-.32*math.sin(math.pi*t)-.052*(k%2)))
    faces=[(j*3+k,j*3+k+1,j*3+k+4,j*3+k+3) for j in range(9) for k in range(2)]
    shape(pts,faces,canvas if i%4 else brass)
    box(x+.225,1.74,2.71,.45,.04,.28,canvas if i%4 else brass,.02)
    box(x+.225,1.766,2.61,.44,.01,.038,ivory)
plate(0,.2,3.55,4.05,.91)
box(0,.447,3.21,3.72,.016,.06,brass)
for x in [-2.46,2.46]:
    pole(x,-1.36,4.13,4.39,.092,ink)
    tube([(x,-1.36,4.29),(x,-.25,3.94),(x,1.74,2.84)],.029,steel)
for x in [-1.47,1.47]:
    box(x,.0,3.13,.11,.12,1.34,steel)
    box(x,.21,.5,1.79,1.12,1.15,wood,.033)
    box(x,.21,1.1,1.95,1.27,.12,sand,.038)
    for j in range(4): box(x,.79,.19+j*.22,1.76,.06,.03,ink)
    for j in range(3):
        u=x+.6*(j-1)
        box(u,.32,1.2,.56,.78,.15,wood,.025)
        for a in range(3):
            for b in range(4):
                box(u+.154*(a-1),.06+b*.16,1.345+random.random()*.076,.15,.16,.16,
                    [red,lime,brass,greens[1]][(j+int(x))%4],.066,2)
    crate(x,-.91,0,1,.7)
for s in [-1,1]:
    x=1.47*s
    for j in range(3):
        box(x+.59*(j-1),.88,1.11,.34,.03,.144,ink,.012)
        for k in range(3): box(x+.59*(j-1)-.074+k*.07,.9,1.11,.036,.012,.074,warm)
    for j in [-1,1]:
        box(x+.8*j,.818,.55,.062,.048,1.05,steel)
        for z in [.18,.92]: shaft(x+.8*j,.852,z,.024,.021,rim)
    for y in [-1.36,1.24]:
        pole(2.46*s,y,1.68,1.86,.091,brass)
    tube([(2.46*s,1.24,2.91),(1.42*s,1.41,2.63),(0,1.41,2.54)],.019,ink)
    for j in [1,2,3,4]:
        shaft(s*j*.41,1.41,2.5+.043*j,.048,.1,warm)
# Dry goods and preserves behind the fruit, weighed at the front of the stall.
rear_plate(-1.67,3.58,4.36,.98)
for s in [-1,1]:
    x=1.47*s
    for a in [-1,1]:
        pole(x+a*.83,-.93,.02,2.42,.034,steel)
    for level in range(3):
        z=.82+.51*level
        box(x,-.95,z,1.72,.51,.072,wood,.014)
        box(x,-.69,z,.94,.036,.065,brass)
        for j in range(6):
            u=x+(j-2.5)*.26
            h=.22+.06*((j+level)%3)
            c=[greens[1],red,canvas,ivory,navy,brass][(j+level)%6]
            pole(u,-.91,z+.04,z+h,.098,c)
            pole(u,-.91,z+.09,z+.15,.1,sand)
            pole(u,-.91,z+h,z+h+.038,.082,steel)
    for j in range(4):
        u=x+.39*(j-1.5)
        box(u,.844,.43,.365,.065,.34,wood,.015)
        box(u,.881,.43,.176,.018,.072,brass)
    for j in range(5):
        u=s*(.72+.34*j)
        tube([(u,.63,2.88),(u,.63,2.38)],.008,steel)
        for k in range(3):
            box(u+.027*(-1)**k,.63,2.32-k*.085,.1,.11,.126,[red,brass,greens[0]][(j+k)%3],.044,2)
    # Hanging herbs, baskets and pots inside the existing counter footprint.
    for y in [-.08,.45]:
        pole(2.25*s,y,1.95,2.13,.126,piping)
        pole(2.25*s,y,2.1,2.15,.142,wood)
        for j in range(8):
            a=math.tau*j/8
            u,v=.18*math.cos(a),.18*math.sin(a)
            tube([(2.25*s,y,2.14),(2.25*s+u,y+v,2.29),(2.25*s+1.33*u,y+1.33*v,2.12-.05*(j%3))],.027,greens[j%len(greens)],5)
        for t in [-1,1]: tube([(2.25*s+t*.118,y,2.11),(2.25*s,y,2.84)],.009,ink)
    # Tensioned second canopy above the sign.
    for j in range(5):
        u=s*(.26+.52*j)
        tube([(u,-1.48,4.13),(u,-.61,4.01),(u,.18,4.08)],.032,brass)
    pole(s*2.46,.18,2.88,4.18,.044,steel)
    shaft(s*2.46,.16,4.17,.075,.16,rim)
for j in range(12):
    x=-2.64+j*.44
    points=[]
    for k in range(9):
        t=k/8
        for a in [0,1]:
            points.append((x+.44*a,-1.48+1.68*t,4.18-.11*t-.16*math.sin(math.pi*t)+.045*abs(x+.44*a)))
    shape(points,[(k*2,k*2+1,k*2+3,k*2+2) for k in range(8)],canvas)
export('haven','market','Market pavilion with tensioned saffron cloth, hanging lights and produce',(-9,0,0))

# Fabrication shed with an open service aisle, suspended hoist and hot furnace.
box(0,0,3.89,6.53,4.24,.58,ivory,.19,2)
box(0,0,3.52,6.34,3.99,.23,ink,.05)
plate(0,2.03,3.88,6.22,1.02)
box(0,2.275,3.51,5.91,.018,.09,brass)
for s in [-1,1]:
    for y in [-1.64,1.72]:
        x=s*2.89
        box(x,y,1.66,.44,.55,3.92,steel,.063)
        box(x,y+.19,1.65,.46,.29,3.97,sand,.054)
        box(x,y,.38,.61,.71,1.04,ink,.055)
        box(x,y,.76,.63,.72,.19,brass)
    box(s*1.98,0,3.36,.16,3.7,.092,warm)
    box(s*2.84,0,2.9,.18,4.23,.27,brass)
    for j in range(4): box(s*2.97,0,2.31+.115*j,.15,3.8,.06,steel)
    crate(s*2.14,-.72,0,.98,.71)
box(0,1.46,3.07,5.78,.26,.2,brass,.024)
box(-1.89,1.46,2.92,.51,.52,.32,steel,.04)
tube([(-1.89,1.46,2.86),(-1.89,1.46,2.12),(-1.76,1.46,2.04),(-1.66,1.46,2.16)],.038,brass)
box(-2.,.76,.79,1.1,1.45,1.72,steel,.097)
box(-2.,1.48,1.04,.85,.12,.63,ink,.045)
for i in range(4): box(-2.,1.56,.88+i*.11,.71,.045,.068,ember)
for j in range(3): crate(2.,1.,j*.48,.76,.48)
for s in [-1,1]:
    for j in range(7):
        box(s*2.88,-1.37+j*.45,3.98,.48,.36,.71,sand,.04)
    for y in [-1.64,1.72]:
        for i in range(4):
            box(s*2.89,y+.37,1.33+i*.14,.41,.06,.053,brass if i%2 else steel)
    tube([(s*2.68,-1.58,1.24),(s*2.68,-1.58,3),(s*2.68,-1.26,3.28),(s*2.68,1.66,3.28)],.064,rim)
for j in range(3):
    box(-1.79,1.743,2.94+j*.066,.056,.03,.043,ink)
for j in range(8):
    shaft(-2.37+j*.102,1.579,.59,.031,.067,rim)
pole(-2,-.35,1.46,4.82,.24,steel)
for z in [2.16,3.06,4.31,4.83]: pole(-2,-.35,z,z+.12,.284,brass)
# Extraction stack, heat shielding and a working tool rack.
rear_plate(-2.05,3.88,6.22,1.02)
for s in [-1,1]:
    box(1.29*s,0,4.28,1.25,2.4,.28,steel,.044)
    for j in range(8): box(1.29*s,-.99+.28*j,4.44,1.08,.16,.065,rim,.012)
    for y in [-1.64,1.72]:
        for j in range(4):
            box(2.89*s,y+.38,.39+.14*j,.32,.027,.071,brass,.005,roll=27)
    box(2.13*s,-1.24,1.81,1.26,.12,1.84,navy,.033)
    for j in range(6):
        x=2.13*s+.18*(j-2.5)
        for z in [1.18,1.64,2.13,2.53]: shaft(x,-1.16,z,.022,.05,rim)
        pole(x,-1.096,1.44+j%3*.09,2.2,.029,brass if j%2 else rim)
        box(x,-1.1,2.23,.138,.096,.091,steel,.015)
        pole(x,-1.096,1.42+j%3*.09,1.68+j%3*.09,.049,ink)
    box(2.13*s,-1.07,2.74,1.29,.38,.08,steel,.011)
    box(2.13*s,-1.03,2.68,1.04,.182,.043,warm)
    # Coiled pneumatic hoses and gauges on the outer stanchions.
    for j in range(4):
        tube([(s*2.89+.225*math.cos(i*math.pi/12),2.12+.028*j,1.49+.31*math.sin(i*math.pi/12)) for i in range(25)],.021,piping if s<0 else ink,6)
    shaft(s*2.89,2.077,1.83,.089,.21,brass)
    shaft(s*2.89,2.136,2.14,.151,.115,ink,16)
    shaft(s*2.89,2.198,2.14,.119,.018,sand,16)
    box(s*2.89,2.215,2.17,.018,.012,.114,red,roll=s*34)
for i in range(5):
    pole(-2,-.35,4.86+i*.107,4.92+i*.107,.29,steel)
pole(-2,-.35,4.76,5.45,.219,ink)
pole(-2,-.35,5.43,5.53,.34,brass)
for j in range(5):
    box(-2.,1.575,.36+j*.07,.69,.055,.035,rim)
for j in range(3):
    x=-2.4+j*.39
    tube([(x,.08,1.54),(x,.08,2.04),(x+.21,.08,2.23),(-2,-.35,2.65)],.067,steel)
    pole(x,.08,1.83,1.95,.081,brass)
export('haven','foundry','Foundry workshop with an active kiln and traveling hoist',(9,0,0))

# Port habs share wall bays on all sides. Keep the original 7.1 m footprint.
box(0,0,1.44,7.02,7.02,3.54,steel,.3,2)
box(0,0,3.13,7.17,7.17,.51,ivory,.16,2)
box(0,0,3.48,6.83,6.83,.25,ink,.065)
for s in [-1,1]:
    for i in range(5):
        x=(i-2)*1.34
        for z,h,c in [(.87,1.47,sand),(1.89,.48,glass),(2.55,.66,ivory),(.15,.19,ink)]:
            box(x,3.52*s,z,1.29,.16,h,c,.041)
            box(3.52*s,x,z,.16,1.29,h,c,.041)
        for t in [-1,1]:
            box(x+.56*t,3.63*s,1.39,.078,.12,2.98,rim)
            box(3.63*s,x+.56*t,1.39,.12,.078,2.98,rim)
    box(0,3.64*s,2.41,6.58,.08,.1,brass)
    box(3.64*s,0,2.41,.08,6.58,.1,brass)
    box(s*1.97,0,3.77,1.28,4.61,.43,sand,.063)
    for j in range(9): box(s*1.97,-1.76+.44*j,4,1.07,.18,.06,ink)
# Paired pressure doors, access pads, louver banks and occupied windows.
for s in [-1,1]:
    box(0,3.69*s,1.21,1.92,.26,2.68,ink,.098,2)
    for t in [-1,1]:
        x=.412*t
        box(x,3.83*s,1.19,.8,.124,2.38,navy,.046)
        box(x,3.91*s,1.63,.61,.07,.62,rim,.045)
        box(x,3.96*s,1.63,.52,.05,.49,glass,.04)
        box(x,3.93*s,.74,.79,.028,.14,brass)
        box(x,3.93*s,.29,.6,.042,.31,steel,.02)
        box(.14*t,3.93*s,1.12,.067,.095,.25,rim,.019)
        for j in range(4):
            box(2.42*t,3.65*s,.44+j*.135,.69,.16,.08,steel,.01)
        box(2.48*t,3.67*s,1.91,.938,.052,.195,warm if t==s else glass)
        for j in range(5):
            box(2.48*t,3.72*s,1.69+j*.103,1.14,.13,.046,steel,.01)
        tube([(t*3.16,3.71*s,.03),(t*3.16,3.71*s,2.66),(t*2.95,3.71*s,2.85),(t*1.1,3.71*s,2.85)],.061,steel)
        for z in [.31,1.36,2.5]: pole(t*3.16,3.71*s,z,z+.092,.079,brass)
    box(0,3.93*s,2.61,2.42,.92,.18,steel,.044)
    box(0,4.08*s,2.493,1.58,.21,.056,warm)
    box(0,3.66*s,2.91,2.13,.16,.376,ink,.012)
    box(1.14,3.78*s,1.33,.24,.162,.44,steel,.024)
    box(1.14,3.87*s,1.4,.172,.033,.127,mint)
    for i in range(3): box(1.14,3.87*s,1.27-.04*i,.133,.036,.018,brass)
    for j in range(4):
        box(s*3.75,(j-1.5)*1.46,2.23,.61,1.28,.119,brass,.015)
    pole(2.72*s,2.5*s,3.48,5.24,.039,steel)
    pole(2.72*s,2.5*s,5.19,5.36,.058,ember)
    for i in range(3):
        shaft(2.72*s,2.5*s,4.98-.24*i,.028,.49+.19*i,rim)
export('haven','hab','Service block with louvered rooftop plant',(0,-16,0))

# Curved apron tiles and segmented landing lights. The shader projects to the ground.
for i in range(-5,6):
    for j in range(-7,7):
        x,y=2.4*i,4+2.4*j
        if abs(x)>10 and abs(y)>10 or y< -10 and abs(x)>3 or y>16 and abs(x)>6: continue
        box(x,y,0,2.394,2.394,.058,random.choice([deck,deck,deck,rim]),.012)
        for s in [-1,1]:
            box(x+s*.96,y+.97,.031,.25,.067,.008,ink)
for x in [-3,3]:
    for j in range(10):
        box(x,j+.07,.041,.072,.97,.01,brass)
    for j in range(-9,19):
        box(x*1.22,j,.037,.26,.98,.009,ink)
        for k in range(7):
            box(x*1.22,j-.42+k*.14,.045,.215,.05,.009,rim)
    for j in range(-4,7):
        box(x*1.54,j*2.4,.043,.25,.08,.01,steel)
        box(x*1.54,j*2.4,.051,.16,.046,.01,warm)
export('haven','apron','Modular curved port apron with guide stripes',(0,22,0))

for i in range(64):
    a=math.tau*i/64
    def arc(r,z):
        return (r*math.cos(a),r*math.sin(a),z)
    b=a+.095
    for r,w,c in [(3.84,.093,brass),(4.06,.025,ivory)]:
        shape([arc(r-w,.06),arc(r+w,.06)]+[((r+t)*math.cos(b),(r+t)*math.sin(b),.06) for t in (w,-w)],[(0,1,2,3)],c)
    if i%4==0:
        x,y,z=arc(4.28,.058)
        pole(x,y,z,z+.044,.149,ink)
        pole(x,y,z+.041,z+.065,.106,sun)
export('haven','pad','Landing ring with sixteen inset marker lights',(0,22,0))
# Low electric freight trolley beside the foundry.
box(0,0,.31,1.76,.81,.18,safety,.055)
box(0,0,.42,1.73,.8,.055,steel,.018)
for s in (-1,1):
    for t in (-1,1):
        shaft(s*.62,t*.35,.19,.19,.18,rubber,16)
        shaft(s*.62,t*.35,.19,.116,.193,steel,16)
        shaft(s*.62,t*.35,.19,.052,.21,brass)
        box(s*.79,t*.412,.31,.122,.025,.057,warm,.012)
    tube([(-.87,s*.32,.32),(-1,s*.32,1.01),(-1.04,s*.32,1.08)],.035,steel,10)
shaft(-1.04,0,1.08,.051,.72,ink)
crate(-.41,0,.448,.75,.54,sand)
crate(.38,0,.448,.73,.46,navy)
crate(-.44,0,.994,.51,.32,safety)
export('haven','cart','Port freight trolley',(15,0,0))
# Interlocking blast panels with service hatches and amber identification strip.
box(0,0,1.36,4,.88,3.4,steel,.055)
box(0,0,3.06,4,.99,.16,ink,.03)
for s in [-1,1]:
    for i in range(4):
        x=i-1.5
        box(x,s*.45,1.57,.976,.11,2.68,sand,.042)
        box(x,s*.51,2.32,.98,.035,.14,brass)
        for t in [-1,1]:
            shaft(x+t*.39,s*.52,2.78,.036,.04,ink)
        box(x,s*.51,.46,.96,.055,.51,rim,.04)
    box(0,s*.53,1.33,.6,.12,1.02,steel,.06)
    for i in range(5): box(0,s*.61,1.1+i*.11,.42,.044,.045,ink)
export('haven','wall','Segmented perimeter blast shield',(25,0,0))
box(0,0,1.48,1.09,1.09,3.5,ink,.085)
for z,h,c in [(.34,1.18,steel),(1.68,1.36,ivory),(2.51,.22,brass),(2.83,.29,steel),(3.14,.17,warm),(3.31,.18,ink)]:
    box(0,0,z,1.18,1.18,h,c,.045)
export('haven','post','Perimeter signal bollard',(28,0,0))

# Spotter cabin on an armored riser. Four glazed bays and a guard rail.
box(0,0,2.26,3.25,3.25,5.24,steel,.15,2)
for s in [-1,1]:
    for j in range(3):
        for z,h,c in [(1.2,2.45,sand),(2.56,.18,brass),(3.62,1.81,ivory)]:
            box(j-1,s*1.63,z,.95,.12,h,c,.04)
            box(s*1.63,j-1,z,.12,.95,h,c,.04)
    for j in range(5):
        box(s*1.55,j*.77-1.54,5.96,.12,.12,1.62,ivory,.02)
        box(j*.77-1.54,s*1.55,5.96,.12,.12,1.62,ivory,.02)
        pole(j*1.07-2.14,s*2.14,5.04,5.9,.033,steel)
        pole(s*2.14,j*1.07-2.14,5.04,5.9,.033,steel)
    for z in [5.48,5.9]:
        tube([(-2.14,2.14*s,z),(2.14,2.14*s,z)],.032,brass)
        shaft(s*2.14,0,z,.032,4.28,brass)
    for k in [-1,1]:
        box(1.9*s,1.9*k,4.58,.23,.23,.62,steel)
        shaft(1.9*s,1.95*k,4.53,.1,.23,warm)
for z,w,h,c in [(4.85,4.6,.33,ink),(5.04,4.61,.12,brass),(5.33,3.29,.52,ivory),(6.05,3.1,.97,glass),(6.68,3.84,.33,sand),(6.91,3.4,.13,steel)]:
    box(0,0,z,w,w,h,c,.05)
pole(-1,0,6.9,8.8,.046,steel)
pole(-1,0,8.76,8.94,.065,ember)
export('haven','watch','Perimeter lookout with wraparound catwalk',(25,9,0))
for s in [-1,1]:
    crate(.85*s,0,0,1.62,1.12,sand if s==1 else navy)
crate(.85,0,1.13,1.55,1.06,ivory)
for i in range(2):
    box(.85,.634,1.62+i*.095,.53,.022,.042,brass)
export('haven','cargo','Strapped dock freight',(25,-7,0))

# The wall runs end at +/-2 m. Wrap those end posts with the recessed
# door pockets, retaining a 2.8 m opening on the road centreline.
def decal(x,y,z,w,h,color,lean=0):
    pts = [(x+a*w/2+b*lean, y, z+b*h/2) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    # An isolated paint layer has no volume to infer its outward normal from.
    import station_kit as kit
    face = kit.bm.faces.new([kit.bm.verts.new(p) for p in (pts[::-1] if y>0 else pts)])
    face.material_index = list(kit.materials).index(color)

frame(3.72,-.64,3.29,.59,-.87,1.74,.46,steel)
box(0,0,3.48,6.35,1.69,1.11,ink)
box(0,0,4.04,6.04,1.8,.16,rim)
box(0,0,4.16,5.9,1.63,.11,steel)
for s in [-1,1]:
    x=s*2.26
    box(x,0,1.58,1.6,1.91,3.98,ink,.16)
    box(x,0,.34,1.68,2.15,1.05,steel)
    box(x,0,3.88,1.61,1.95,.64,sand)
    box(x,0,4.21,1.47,1.86,.12,ink)
    # Reinforced cheeks tie into the top and shoulders of the wall.
    box(3.24*s,0,2.97,1.28,1.31,.55,steel,roll=s*24)
    box(3.3*s,0,1.16,.51,1.35,2.92,sand)
    box(3.3*s,0,2.32,.56,1.4,.15,brass)
    for t in [-1,1]:
        box(x,t*.94,1.72,1.28,.18,2.74,sand,.071)
        box(x,t*1.037,2.32,1.27,.035,.15,brass)
        box(s*1.64,t*1.03,1.73,.19,.14,2.69,steel)
        box(s*1.64,t*1.11,1.94,.066,.026,1.56,mint)
        box(x,t*1.07,1.48,.66,.16,.95,ink)
        for j in range(6):
            decal(x,t*1.16,1.21+j*.102,.52,.044,rim)
        box(x,t*1.075,.57,1.39,.14,.37,brass)
        for j in range(4):
            decal(x+(j-1.5)*.3,t*1.155,.57,.14,.34,ink,.083*s)
        box(x,t*.99,3.83,.74,.096,.245,steel)
        for j in range(3):
            decal(x+(j-1)*.184,t*1.05,3.83,.13,.09,sun)
        # Open blast-door leaves recessed in the jambs.
        box(s*1.47,t*.2,1.26,.14,.26,2.82,brass)
        for j in range(3):
            box(s*1.395,t*.2,.64+j*.53,.025,.26,.14,ink)
for t in [-1,1]:
    frame(3.26,-.36,3.07,.43,t*.88,.08*t,.17,brass)
    box(0,t*.977,3.46,4.34,.26,.97,steel)
    box(0,t*1.115,3.46,4.12,.075,.81,navy)
    box(0,t*1.158,3.87,3.91,.032,.044,brass)
    for s in [-1,1]:
        box(1.91*s,t*1.16,3.46,.054,.027,.46,mint)
    box(0,t*.67,2.81,1.88,.28,.095,ink)
    box(0,t*.67,2.754,1.61,.21,.035,warm)
export('haven','bulkhead','Twin-sided open blast gate with recessed doors and wall returns',(33,0,0))
finish_kit()
