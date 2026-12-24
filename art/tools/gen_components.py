"""Bench-scale kit parts, in millimetres before conversion to the art frame."""
from pathlib import Path
import json
import math
from glb import Node, box, write_glb
from gen_nodes import MATERIALS, tilt_z, shift
from gen_props import beam, cyl, cyl_x, xform

BASE = Path(__file__).resolve().parents[1]
IRON, INK, EDGE = (.26,.33,.39), (.075,.10,.14), (.66,.75,.78)
BRASS, HOT, BLUE = (.88,.52,.23), (1,.72,.24), (.18,.86,.84)
CLOTH, GLASS = (.29,.35,.26), (.10,.38,.52)


def part(name):
    tris = []

    def plate(x,y,z,w,h,d,c=IRON,angle=0):
        tris.extend(shift(tilt_z(box(0,0,0,w,h,d,c),angle),x,y,z))

    def axle(x,y,z,r,w,c,cap=INK):
        tris.extend(cyl_x(x,y,z,r,w,12,c,cap))

    def wheel(x,y,z,r,h,c):
        tris.extend(cyl(x,y,z,r,h,12,c))

    def rod(a,b,d,c=EDGE):
        tris.extend(beam(a,b,d,c))

    if name == 'receiver':
        plate(0,62,0,373,81,98)
        plate(25,25,0,211,50,80,INK)
        plate(82,93,0,129,30,105,EDGE)
        plate(-70,103,0,146,6,62,INK)
        for i in range(6):
            plate(-130+23*i,115,0,14,17,78,EDGE)
        for s in (-1,1):
            plate(-39,63,s*50,185,30,4,INK)
            plate(-39,63,s*53,134,9,4,BLUE)
            plate(115,60,s*51,16,53,6,BRASS,-20)
        axle(-188,62,0,34,39,BRASS)
    elif name == 'barrel':
        axle(0,50,0,29,438,EDGE)
        axle(-95,50,0,42,166,IRON)
        for x in (-175,-127,-79,-31,135,188):
            axle(x,50,0,50,12,BRASS if x in (-175,188) else INK)
        axle(206,50,0,41,34,IRON)
        axle(224,50,0,22,3,INK)
    elif name == 'grip':
        plate(0,171,0,260,44,64,IRON)
        plate(79,86,0,74,166,70,INK,17)
        plate(102,18,0,95,22,78,BRASS,17)
        for i in range(6):
            plate(91-i*6,49+i*18,0,58,8,75,IRON,17)
        rod((-110,161,0),(-98,89,0),15)
        rod((-98,89,0),(51,89,0),15)
        rod((-17,158,0),(-35,116,0),13,BRASS)
        plate(0,195,0,221,9,37,EDGE)
    elif name == 'magazine':
        plate(0,100,0,108,193,69,IRON)
        plate(0,12,0,125,24,82,INK)
        plate(0,197,0,98,15,60,BRASS)
        for j in range(5):
            plate(0,48+j*28,0,62,10,73,INK)
    elif name == 'stock':
        plate(-100,88,0,110,70,70,INK)
        for h in (61,114):
            axle(28,h,0,14,218,EDGE)
        plate(136,84,0,51,162,73,IRON,-6)
        plate(165,84,0,13,162,78,INK,-6)
        plate(52,142,0,174,34,75,CLOTH)
        plate(-85,88,0,25,74,76,HOT)
    elif name in ('emitter','motor','engine'):
        r = dict(emitter=56,motor=84,engine=102)[name]
        axle(0,r,0,r-10,200,IRON)
        for x in (-88,-60,60,88):
            axle(x,r,0,r,14,BRASS if abs(x)==88 else INK)
        for i in range(10):
            a=i*math.pi/5
            plate(0,r+(r-10)*math.cos(a),(r-10)*math.sin(a),111,13,13,EDGE if name=='motor' else BLUE)
        if name=='motor':
            axle(-132,r,0,23,85,EDGE)
        if name=='engine':
            axle(137,r,0,87,82,INK,BRASS)
            axle(181,r,0,70,8,IRON,BLUE)
        if name=='emitter':
            axle(-132,r,0,32,77,BRASS,BLUE)
            axle(-178,r,0,43,19,IRON,BLUE)
    elif name == 'edge':
        plate(-41,31,0,316,52,23,IRON)
        plate(-41,8,0,318,13,25,EDGE)
        rod((109,45,0),(198,11,0),24)
        plate(144,14,0,96,19,22,EDGE)
        plate(-153,34,0,23,65,28,BRASS)
    elif name in ('core','machinecore'):
        for y,r,h,c in [(0,94,23,INK),(23,87,22,BRASS),(45,70,104,BLUE),
                         (149,87,14,EDGE),(163,94,20,IRON),(183,44,10,BRASS)]:
            wheel(0,y,0,r,h,c)
        for j in range(8):
            a=j*math.pi/4
            plate(78*math.cos(a),98,78*math.sin(a),18,118,18,IRON)
        if name=='machinecore':
            plate(0,18,0,254,36,198,IRON)
            for s in (-1,1):
                wheel(104*s,36,0,21,115,BRASS)
    elif name == 'wheels':
        for x in (-126,-42,42,126):
            axle(x,89,0,89,73,INK,IRON)
            axle(x,89,0,52,79,EDGE,BRASS)
    elif name == 'drillhead':
        for i in range(8):
            wheel(0,i*26,0,102-12*i,26,IRON if i%2==0 else BRASS)
        wheel(0,208,0,8,11,EDGE)
    elif name in ('chassis','frame','hull'):
        for s in (-1,1):
            plate(0,24,s*105,422,48,23,IRON)
            plate(s*194,24,0,21,44,205,EDGE)
            if name=='chassis':
                for z in (-1,1):
                    wheel(158*s,43,105*z,20,28,BRASS)
            if name=='hull':
                plate(0,68,s*86,402,96,16,EDGE)
        rod((-176,24,-96),(176,24,96),23,BRASS)
        rod((-176,24,96),(176,24,-96),23)
        if name=='hull':
            plate(0,9,0,420,18,224,INK)
    elif name in ('visor','plating','panel'):
        for i in range(-2,3):
            h=112 if name=='visor' else 154
            x=i*65
            z= -9*i*i if name!='panel' else 0
            plate(x,h/2,z,68,h,33,GLASS if name=='visor' else IRON)
            plate(x,h,z,69,12,40,EDGE)
            plate(x,6,z,69,12,40,INK)
            if name=='plating':
                plate(x,63,z+20,51,68,13,EDGE,9)
            if name=='panel':
                for j in range(4):
                    plate(x,37+23*j,18,51,6,5,INK)
        plate(0,h-12,22,104,7,7,BLUE)
    elif name in ('harness','padding'):
        for i in range(5):
            plate(0,18+i*30,0,232,26,86,CLOTH if i%2 else IRON)
        for s in (-1,1):
            plate(70*s,84,0,32,168,102,INK,9*s if name=='harness' else 0)
            plate(68*s,90,55,42,38,12,BRASS)
            plate(68*s,90,62,27,17,6,INK)
        if name=='harness':
            for s in (-1,1):
                rod((s*55,155,0),(s*110,203,0),26,INK)
    elif name == 'avionics':
        plate(0,20,0,306,40,209,INK)
        plate(0,46,0,287,14,198,GLASS)
        for x in (-90,-40,10,60,110):
            plate(x,66,-50,25,31,45,EDGE)
            plate(x,22,106,25,18,12,BRASS)
        plate(-32,69,32,142,32,88,IRON)
        for j in range(8):
            plate(-91+j*17,93,32,6,23,85,EDGE)
        wheel(93,50,39,33,64,BRASS)
    else:
        raise ValueError(name)
    bottom = min(v[1] for tri in tris for v in tri[:3])
    return xform(tris,lambda v: (v[0]/1000,(v[1]-bottom)/1000,v[2]/1000))


if __name__ == '__main__':
    items = json.loads((BASE.parent/'server/data/items.json').read_text(encoding='utf8'))['items']
    for item in items:
        if item.get('tier') != 'component':
            continue
        name = item['id'].split('.')[1]
        root = Node('prop.component.'+name)
        root.add('opaque',part(name))
        path = BASE/'props'/('component_'+name+'.glb')
        print(name,write_glb(str(path),root,MATERIALS))
