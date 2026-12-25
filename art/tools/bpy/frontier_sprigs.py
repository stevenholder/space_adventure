"""The planting of every frontier kit: one sheet of cut-out sprigs, art/tex/frontier_sprigs.png (1024 px
with alpha), drawn here from flat leaves. CELLS says where each kind lies: u0, v0, u1, v1; its stem is
at the middle of the cell's lower edge.

Blender 4.5 -b --factory-startup --python art/tools/bpy/frontier_sprigs.py
"""
import math
import random
import sys
from pathlib import Path

CELLS = dict(fir=(0, .5, .5, 1), bough=(.5, .5, 1, 1), fern=(0, 0, .25, .5), lupin=(.25, 0, .5, .5),
             reed=(.5, 0, .75, .5), salad=(.75, .25, 1, .5), ivy=(.75, 0, 1, .25))

if __name__ == '__main__':
    import bpy
    import numpy as np
    from mathutils import Vector
    OUT = Path(__file__).resolve().parents[2]/'tex/frontier_sprigs.png'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(3)
    verts, faces, cols = [], [], []
    level = [0.]

    def leaf(x, y, a, long, wide, c, tip=.0, fold=.35, n=5):
        """A pointed leaf from (x, y) along angle a (degrees from up, clockwise), lighter on one half."""
        level[0] += 1e-5
        t = math.radians(a)
        f, r = Vector((math.sin(t), math.cos(t))), Vector((math.cos(t), -math.sin(t)))
        for s, k in ((-1, 1+fold/2), (1, 1-fold/2)):
            pts = [Vector((x, y))]
            for i in range(1, n+1):
                q = i/n
                pts.append(Vector((x, y))+f*long*q+r*s*wide*math.sin(math.pi*min(1, q*.92+.04))**.8*(1-tip*q))
            pts.append(Vector((x, y))+f*long)
            i0 = len(verts)
            verts.extend((*p, level[0]) for p in pts)
            faces.append(tuple(range(i0, i0+len(pts))))
            cols.append(tuple(max(0, v*k) for v in c))

    def line(a, b, w0, w1, c):
        level[0] += 1e-5
        a, b = Vector(a), Vector(b)
        n = (b-a).normalized()
        n = Vector((-n.y, n.x))
        i0 = len(verts)
        verts.extend((*p, level[0]) for p in (a-n*w0/2, a+n*w0/2, b+n*w1/2, b-n*w1/2))
        faces.append(tuple(range(i0, i0+4)))
        cols.append(c)

    def cell(name):
        u0, v0, u1, v1 = CELLS[name]
        return lambda x, y: (u0+(x+.5)*(u1-u0), v0+y*(v1-v0)), (u1-u0), (v1-v0)

    def shade(c, k):
        return tuple(v*k for v in c)

    # A spray of fir: twigs off a branch, needles off the twigs, darker underneath.
    at, w, h = cell('fir')
    for layer, k in ((0, .5), (1, .78), (2, 1.05)):
        for i in range(17):
            y = .03+.9*i/17+rng.uniform(-.01, .01)
            reach = .46*(1-y)**.72*(.75+.25*math.sin(i*2.1+layer))+.03
            for s in (-1, 1):
                a = s*rng.uniform(48, 66)
                t = math.radians(a)
                n = max(3, int(reach*46))
                for j in range(n):
                    q = j/n
                    px, py = .0+math.sin(t)*reach*q*1.12, y+math.cos(t)*reach*q*.9-q*q*.03
                    for e in (-1, 1):
                        g = shade((.115, .23, .105), k*rng.uniform(.75, 1.25)*(.8+.45*q))
                        x0, y0 = at(px, py)
                        leaf(x0, y0, a+e*rng.uniform(24, 44), .021*w/.5*(1.15-.35*q), .0021, g, n=3, fold=.2)
        for j in range(26):
            x0, y0 = at(0, .02+.93*j/26)
            for e in (-1, 1):
                leaf(x0, y0, e*rng.uniform(20, 50), .022, .0022, shade((.12, .25, .11), k), n=3)
    line(at(0, 0), at(0, .9), .006, .002, (.16, .1, .06))
    # A bough of broad leaves.
    at, w, h = cell('bough')
    for layer, k in ((0, .5), (1, .8), (2, 1.1)):
        for i in range(120):
            r, a = .4*math.sqrt(rng.random()), rng.uniform(0, 360)
            x, y = r*math.sin(math.radians(a)), .47+r*1.05*math.cos(math.radians(a))
            x0, y0 = at(x, y)
            g = [(.2, .33, .09), (.27, .4, .1), (.14, .27, .08), (.34, .42, .12)][rng.randrange(4)]
            leaf(x0, y0, a+rng.uniform(-50, 50), rng.uniform(.034, .05), rng.uniform(.011, .015), shade(g, k*rng.uniform(.8, 1.15)))
        if layer == 0:
            line(at(0, 0), at(.02, .5), .008, .003, (.17, .11, .07))
    # Fern: three fronds.
    at, w, h = cell('fern')
    for lean, k in ((-.26, .75), (.27, .8), (.0, 1.05)):
        for i in range(30):
            q = i/30
            x, y = lean*q*q*1.2, .01+q*.93*(1-abs(lean)*.35)
            for s in (-1, 1):
                x0, y0 = at(x, y)
                size = .085*math.sin(math.pi*min(1, q*.85+.2))**.8*(1-.5*q)
                leaf(x0, y0, s*(66-22*q)+lean*90*q, size, .0062*(1-.4*q), shade((.2, .37, .1), k*rng.uniform(.85, 1.1)), n=4)
        a = at(0, 0)
        for i in range(8):
            q = (i+1)/8
            b = at(lean*q*q*1.2, .01+q*.93*(1-abs(lean)*.35))
            line(a, b, .003, .002, (.23, .2, .08))
            a = b
    # Lupins: spikes of violet over fingered leaves.
    at, w, h = cell('lupin')
    for i in range(16):
        x0, y0 = at(rng.uniform(-.26, .26), rng.uniform(.02, .3))
        for j in range(7):
            leaf(x0, y0, -84+28*j+rng.uniform(-8, 8), rng.uniform(.035, .05), .0065, shade((.17, .32, .12), rng.uniform(.6, 1.05)), n=4)
    for x, top, k in ((-.3, .74, .8), (.29, .82, .85), (-.1, .97, 1.), (.13, .7, .95)):
        line(at(x*.5, .1), at(x, top*.95), .004, .002, (.17, .27, .1))
        n = int(26*top)
        for i in range(n):
            q = i/n
            y = top*(.42+.56*q)
            for s in (-1, 0, 1):
                x0, y0 = at(x*(.5+.5*y/top)+s*.052*(1-q)**.6, y)
                c = (.36+.1*q, .25+.05*q, .66) if (i+s) % 3 else (.52, .4, .78)
                leaf(x0, y0, s*62+rng.uniform(-15, 15), .02*(1.15-.7*q), .0068*(1.1-.6*q), shade(c, k*rng.uniform(.75, 1.15)), n=4)
    # Reeds and long grass.
    at, w, h = cell('reed')
    for i in range(46):
        x, lean, top = rng.uniform(-.22, .22), rng.uniform(-.24, .24), rng.uniform(.45, .97)
        c = shade([(.24, .33, .1), (.33, .38, .14), (.17, .28, .1), (.42, .4, .2)][rng.randrange(4)], .55+.5*i/46)
        a = at(x, 0)
        for j in range(5):
            q = (j+1)/5
            b = at(x+lean*q*q, top*q*(1-.12*abs(lean)*q))
            line(a, b, .0085*(1-.75*(j/5)), .0085*(1-.75*q), c)
            a = b
        if i % 9 == 4:
            leaf(a[0], a[1]-.02, 0, .045, .0055, (.3, .19, .1), n=5)
    # A seedling in rows of a rack.
    at, w, h = cell('salad')
    for ring, k in ((0, .6), (1, .85), (2, 1.15)):
        for j in range(11-2*ring):
            a = -88+176*j/(10-2*ring)+rng.uniform(-6, 6)
            x0, y0 = at(0, .04)
            leaf(x0, y0, a, (.175-.035*ring)*rng.uniform(.85, 1.1)*(1-.25*abs(a)/90), .034-.005*ring, shade((.27, .43, .1), k*rng.uniform(.85, 1.1)), n=6, fold=.25)
    # Ivy that hangs: its stem is at the lower edge too, turn the card over.
    at, w, h = cell('ivy')
    for x in (-.3, -.1, .1, .3):
        top = rng.uniform(.65, .98)
        for i in range(15):
            y = top*i/15
            x0, y0 = at(x+.05*math.sin(i*1.3), y)
            for s in (-1, 1):
                leaf(x0, y0, s*rng.uniform(40, 100), .03*(1.1-.4*i/15), .0115*(1.1-.4*i/15), shade((.16, .3, .1), rng.uniform(.6, 1.15)), n=4)

    mesh = bpy.data.meshes.new('sprigs')
    mesh.from_pydata(verts, [], faces)
    layer = mesh.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    for f, c in zip(mesh.polygons, cols):
        for i in f.loop_indices:
            layer.data[i].color = (*c, 1)
    m = bpy.data.materials.new('flat')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    e, a, o = t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeVertexColor'), t.nodes.new('ShaderNodeOutputMaterial')
    a.layer_name = 'Col'
    t.links.new(a.outputs[0], e.inputs[0])
    t.links.new(e.outputs[0], o.inputs[0])
    mesh.materials.append(m)
    sc = bpy.context.scene
    sc.collection.objects.link(bpy.data.objects.new('sprigs', mesh))
    cam = bpy.data.cameras.new('c')
    cam.type, cam.ortho_scale = 'ORTHO', 1
    c = bpy.data.objects.new('c', cam)
    c.location = (.5, .5, 5)
    sc.collection.objects.link(c)
    sc.camera = c
    sc.render.engine, sc.cycles.samples, sc.render.film_transparent = 'CYCLES', 24, True
    sc.render.resolution_x = sc.render.resolution_y = 1024
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGBA'
    sc.render.filepath = str(OUT)
    bpy.ops.render.render(write_still=True)
    # Colour spreads out under the clear parts, so that no dark rim shows when the sheet is made small.
    img = bpy.data.images.load(str(OUT))
    px = np.array(img.pixels[:], 'f').reshape(1024, 1024, 4)
    rgb, al = px[..., :3]*1., px[..., 3:]
    have = (al > .5).astype('f')
    rgb *= have
    for _ in range(48):
        s, n = rgb*have, have*1
        for ax in (0, 1):
            for d in (-1, 1):
                s += np.roll(rgb*have, d, ax)
                n += np.roll(have, d, ax)
        new = (have < .5) & (n > 0)
        rgb = np.where(new, s/np.maximum(n, 1), rgb)
        have = np.maximum(have, new.astype('f'))
    mean = (px[..., :3]*(al > .5)).sum((0, 1))/(al > .5).sum()
    px[..., :3] = np.where(have > .5, rgb, mean)
    img.pixels[:] = px.ravel()
    img.filepath_raw = str(OUT)
    img.save()
    print('SHEET sprigs', 'mean', mean, len(faces), 'leaves')
