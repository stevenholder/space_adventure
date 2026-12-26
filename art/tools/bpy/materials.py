"""The twenty materials of the bag (docs/visual/ITEM_SET.md): raw ones as they are found, made ones in the neutral look.

art/tools/items.sh materials items mat.ore.iron ...

Points are the kit's frame (metres, +Y up; the icon camera looks from -X -Z).
Every item stands on y = 0. Raw materials are displaced or fractured meshes
with their own painted surfaces (`SURFACES`), baked like the kit's paints.
"""
import functools
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
import parts  # noqa: E402
from parts import b, box, build, cut, finish, lathe, rod, slab  # noqa: E402

parts.PAINTS["copper"] = ((0.60, 0.225, 0.095), (0.86, 0.42, 0.22), 1.0, 0.36, 0.22, 500, 0.10)
parts.PAINTS["cast"] = ((0.185, 0.178, 0.172), (0.46, 0.45, 0.44), 0.85, 0.55, 0.36, 260, 0.9)
parts.PAINTS["plate"] = ((0.27, 0.275, 0.285), (0.60, 0.60, 0.60), 0.85, 0.42, 0.26, 600, 0.12)
parts.PAINTS["sawn"] = ((0.60, 0.60, 0.59), (0.80, 0.80, 0.79), 0.45, 0.42, 0.30, 700, 0.25)
parts.PAINTS["bright"] = ((0.40, 0.41, 0.42), (0.62, 0.62, 0.62), 1.0, 0.34, 0.24, 900, 0.06)


# ---- painted surfaces of natural things ------------------------------------------

class Nodes:
    """A few words for a surface: every method gives a socket, every argument may be one."""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.at = self.t.nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def put(self, socket, v):
        if hasattr(v, "is_output"):
            self.t.links.new(v, socket)
        elif isinstance(v, tuple) and len(v) == 3 and len(socket.default_value) == 4:
            socket.default_value = (*v, 1)
        else:
            socket.default_value = v

    def op(self, op, a, c=0.0, clamp=False):
        n = self.t.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], c)
        return n.outputs[0]

    def mul(self, a, c): return self.op("MULTIPLY", a, c)
    def add(self, a, c): return self.op("ADD", a, c)
    def max(self, a, c): return self.op("MAXIMUM", a, c)

    def ramp(self, x, lo, hi):
        """0 at lo, 1 at hi, straight between; hi may be under lo."""
        return self.op("MULTIPLY", self.op("SUBTRACT", x, lo), 1.0 / (hi - lo), True)

    def mix(self, a, c, f):
        n = self.t.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        self.put(n.inputs["A"], a)
        self.put(n.inputs["B"], c)
        self.put(n.inputs["Factor"], f)
        return n.outputs["Result"]

    def scale(self, colour, k):
        n = self.t.nodes.new("ShaderNodeVectorMath")
        n.operation = "SCALE"
        self.put(n.inputs[0], colour)
        self.put(n.inputs["Scale"], k)
        return n.outputs[0]

    def space(self, stretch=(1, 1, 1), turn=(0, 0, 0)):
        n = self.t.nodes.new("ShaderNodeMapping")
        self.put(n.inputs[0], self.at)
        n.inputs["Rotation"].default_value = [math.radians(d) for d in turn]
        n.inputs["Scale"].default_value = stretch
        return n.outputs[0]

    def noise(self, scale, detail=4.0, bend=0.0, where=None, rough=0.5):
        n = self.t.nodes.new("ShaderNodeTexNoise")
        for k, v in (("Vector", where or self.at), ("Scale", scale), ("Detail", detail), ("Distortion", bend), ("Roughness", rough)):
            self.put(n.inputs[k], v)
        return n.outputs["Fac"]

    def cells(self, scale, edges=False, where=None, colour=False):
        n = self.t.nodes.new("ShaderNodeTexVoronoi")
        n.feature = "DISTANCE_TO_EDGE" if edges else "F1"
        self.put(n.inputs["Vector"], where or self.at)
        n.inputs["Scale"].default_value = scale
        return n.outputs["Color" if colour else "Distance"]

    def ao(self, distance):
        n = self.t.nodes.new("ShaderNodeAmbientOcclusion")
        n.inputs["Distance"].default_value = distance
        n.samples, n.only_local = 16, True
        return n.outputs["AO"]

    def edge(self, radius, gain=5.0):
        """1 on an outward edge, 0 on a flat and in a corner."""
        r, d = self.t.nodes.new("ShaderNodeBevel"), self.t.nodes.new("ShaderNodeVectorMath")
        r.inputs["Radius"].default_value, r.samples = radius, 8
        d.operation = "DOT_PRODUCT"
        self.put(d.inputs[0], r.outputs[0])
        self.put(d.inputs[1], self.t.nodes.new("ShaderNodeNewGeometry").outputs["Normal"])
        e = self.op("MULTIPLY", self.op("SUBTRACT", 1.0, d.outputs["Value"]), gain, True)
        return self.mul(e, self.op("GREATER_THAN", self.ao(radius * 5), 0.62))

    def part(self, which, of="at"):
        """The x, y, z of the place or (`of` = "normal") of the surface's direction, Blender's frame."""
        n = self.t.nodes.new("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], self.at if of == "at" else self.t.nodes.new("ShaderNodeNewGeometry").outputs["Normal"])
        return n.outputs["XYZ".index(which)]

    def tone(self):
        n = self.t.nodes.new("ShaderNodeAttribute")
        n.attribute_name = "tone"
        return n.outputs["Fac"]

    def done(self, colour, rough, metal=0.0, bumps=(), ao=0.02, dirt=0.65):
        """The surface: `dirt` is how dark a corner gets, `bumps` are (height, metres)."""
        shut = self.ao(ao)
        out = self.scale(colour, self.add(self.mul(shut, dirt), 1.0 - dirt))
        out.node.name = "colour"
        orm = self.t.nodes.new("ShaderNodeCombineColor")
        orm.name = "orm"
        for i, v in enumerate((shut, rough, metal)):
            self.put(orm.inputs[i], v)
        last = None
        for height, depth in bumps:
            n = self.t.nodes.new("ShaderNodeBump")
            n.inputs["Strength"].default_value, n.inputs["Distance"].default_value = 1.0, depth
            self.put(n.inputs["Height"], height)
            if last:
                self.put(n.inputs["Normal"], last)
            last = n.outputs[0]
        if last:
            self.put(self.t.nodes["Principled BSDF"].inputs["Normal"], last)


def rust(n):
    """Iron ore, the orange of prop.node.ore.iron, with seams of grey hematite."""
    seam = n.ramp(n.noise(15, 5, 1.6, n.space((1, 1, 2.6), (25, 20, 0))), 0.535, 0.575)
    seam = n.mul(seam, n.ramp(n.noise(150, 3), 0.30, 0.42))
    base = n.mix((0.40, 0.115, 0.028), (0.62, 0.235, 0.060), n.ramp(n.noise(22, 5), 0.35, 0.68))
    base = n.mix(base, (0.21, 0.050, 0.018), n.ramp(n.noise(30, 6, 0.6), 0.50, 0.68))
    base = n.mix(base, (0.78, 0.36, 0.12), n.mul(n.edge(0.0035), 0.75))
    grain = n.noise(130, 6, rough=0.65)
    n.done(n.mix(base, (0.17, 0.165, 0.17), seam), n.mix((0.86,) * 3, (0.33,) * 3, seam), n.mul(seam, 0.9),
           ((grain, 0.0022), (seam, 0.0012), (n.noise(34, 4), 0.004)))


def verdigris(n):
    """Copper ore, the green of prop.node.ore.copper, with native copper in it."""
    where = n.space((1, 1, 1.8), (-30, 25, 0))
    vein = n.ramp(n.op("ABSOLUTE", n.op("SUBTRACT", n.noise(11, 4, 1.2, where), 0.5)), 0.034, 0.018)
    vein = n.mul(vein, n.ramp(n.noise(20, 2), 0.44, 0.52))
    vein = n.max(vein, n.ramp(n.noise(48, 3, 0.5), 0.665, 0.70))
    base = n.mix((0.050, 0.150, 0.130), (0.105, 0.265, 0.225), n.ramp(n.noise(20, 5), 0.35, 0.65))
    base = n.mix(base, (0.085, 0.40, 0.205), n.ramp(n.noise(26, 6, 1.0, n.space((1, 1, 0.45))), 0.54, 0.68))
    base = n.mix(base, (0.29, 0.56, 0.44), n.mul(n.edge(0.0035), 0.7))
    n.done(n.mix(base, (0.86, 0.33, 0.13), vein), n.mix((0.80,) * 3, (0.30,) * 3, vein), vein,
           ((n.noise(120, 6, rough=0.65), 0.0022), (vein, 0.0022), (n.noise(30, 4), 0.004)))


def matrix(n):
    """The dark rock crystals grow from."""
    base = n.mix((0.075, 0.073, 0.082), (0.150, 0.148, 0.160), n.ramp(n.noise(30, 6), 0.35, 0.65))
    base = n.mix(base, (0.30, 0.30, 0.32), n.mul(n.edge(0.003), 0.6))
    n.done(base, 0.85, 0.0, ((n.noise(110, 6, rough=0.65), 0.003), (n.noise(36, 4), 0.004)))


def gem(n, deep, clear, tip):
    """A crystal: dark at the root (tone 0), clear at the tip (tone 1), with inner veils and bright edges."""
    t = n.tone()
    veil = n.ramp(n.noise(34, 4, 1.5, n.space((1, 1, 0.5), (20, 0, 30))), 0.48, 0.66)
    base = n.mix(deep, clear, n.ramp(n.add(t, n.mul(n.op("SUBTRACT", n.noise(26, 3), 0.5), 0.9)), 0.05, 0.75))
    base = n.mix(base, tip, n.mul(veil, 0.55))
    base = n.mix(base, tip, n.ramp(t, 0.68, 1.02))
    base = n.mix(base, (0.95, 1.0, 1.0), n.mul(n.edge(0.0022, 7.0), 0.75))
    n.done(base, n.add(0.09, n.mul(veil, 0.10)), 0.0, ((n.noise(60, 2, 0.4, n.space((1, 1, 0.3))), 0.0006),), dirt=0.55)


def coal(n):
    """Bright and dull bands of black seam coal."""
    dull = n.ramp(n.noise(18, 4, 0.4, n.space((0.4, 0.4, 3.2), (14, 8, 0))), 0.50, 0.56)
    base = n.mix((0.0125, 0.0130, 0.0150), (0.040, 0.038, 0.037), dull)
    # fresh fractures shine: the broken faces that look up or to the side hold a grey gloss, in streaks
    streak = n.ramp(n.noise(46, 4, 0.6, n.space((0.5, 0.5, 2.6), (14, 8, 0))), 0.36, 0.62)
    lit = n.ramp(n.add(n.part("Z", "normal"), n.mul(n.part("X", "normal"), -0.55)), 0.25, 1.0)
    base = n.mix(base, (0.115, 0.122, 0.140), n.mul(lit, n.add(0.25, n.mul(streak, 0.65))))
    base = n.mix(base, (0.50, 0.52, 0.55), n.mul(n.edge(0.0036, 6.0), 0.8))
    n.done(base, n.mix((0.17,) * 3, (0.62,) * 3, dull), 0.0,
           ((n.noise(75, 2, 0.8, n.space((1, 1, 2.2))), 0.0016), (n.mul(n.noise(190, 4), dull), 0.0016)))


def sand(n):
    grit = n.ramp(n.cells(330, colour=True), 0.0, 1.0)
    base = n.mix((0.60, 0.50, 0.36), (0.86, 0.78, 0.63), n.ramp(n.noise(26, 4), 0.32, 0.68))
    base = n.mix(base, (0.38, 0.30, 0.21), n.ramp(n.noise(420, 1), 0.66, 0.70))
    base = n.mix(base, (0.98, 0.95, 0.88), n.ramp(n.noise(380, 1), 0.63, 0.68))
    n.done(base, 0.93, 0.0, ((n.noise(330, 2), 0.0022), (n.noise(60, 3), 0.002), (grit, 0.0006)), ao=0.03, dirt=0.55)


def canvas(n):
    """Sacking: a coarse weave, sun-bleached on the folds."""
    a, c, z = n.part("X"), n.part("Y"), n.part("Z")
    warp = n.op("SINE", n.mul(n.op("ARCTAN2", a, c), 64))
    weft = n.op("SINE", n.mul(z, 950))
    weave = n.add(n.mul(warp, 0.5), n.mul(weft, 0.5))
    base = n.mix((0.225, 0.150, 0.078), (0.41, 0.295, 0.165), n.ramp(n.noise(28, 5), 0.32, 0.68))
    base = n.mix(base, (0.58, 0.46, 0.29), n.mul(n.edge(0.005), 0.7))
    base = n.scale(base, n.add(0.90, n.mul(weave, 0.10)))
    n.done(base, 0.93, 0.0, ((weave, 0.0009), (n.noise(40, 3), 0.004)), ao=0.03, dirt=0.75)


def quartz(n):
    base = n.mix((0.60, 0.57, 0.52), (0.93, 0.92, 0.90), n.ramp(n.noise(60, 4), 0.35, 0.6))
    n.done(n.mix(base, (1, 1, 1), n.mul(n.edge(0.0016), 0.6)), 0.22, 0.0, ((n.noise(90, 3), 0.0010),))


def brimstone(n):
    """Sulphur crust: lemon crystals, deeper where it is thick."""
    base = n.mix((0.70, 0.43, 0.012), (0.93, 0.76, 0.045), n.ramp(n.noise(28, 5), 0.34, 0.60))
    base = n.mix(base, (0.96, 0.90, 0.34), n.ramp(n.noise(70, 5), 0.56, 0.72))
    base = n.mix(base, (1.0, 0.95, 0.52), n.mul(n.edge(0.003), 0.8))
    n.done(base, n.mix((0.34,) * 3, (0.62,) * 3, n.noise(60, 3)), 0.0, ((n.noise(120, 5), 0.0018), (n.cells(75), 0.002)), dirt=0.55)


def vent(n):
    """The grey, holed rock of a vent, dusted yellow."""
    holes = n.ramp(n.cells(68), 0.24, 0.34)
    base = n.mix((0.105, 0.098, 0.090), (0.225, 0.210, 0.190), n.ramp(n.noise(30, 5), 0.35, 0.65))
    base = n.mix((0.035, 0.030, 0.026), base, holes)
    base = n.mix(base, (0.76, 0.56, 0.06), n.mul(n.ramp(n.noise(24, 6, 0.5), 0.53, 0.64), 0.85))
    n.done(base, 0.9, 0.0, ((holes, 0.0035), (n.noise(120, 5), 0.0022)))


def bark(n):
    """Bark; tone 1 is the broken wood of an end."""
    t, z = n.tone(), n.space((1, 1, 0.16))
    ridge = n.noise(85, 5, 0.5, z)
    base = n.mix((0.040, 0.026, 0.017), (0.195, 0.135, 0.090), n.ramp(ridge, 0.40, 0.62))
    base = n.mix(base, (0.21, 0.23, 0.15), n.mul(n.ramp(n.noise(30, 5), 0.58, 0.66), 0.6))
    wood = n.mix((0.40, 0.235, 0.105), (0.66, 0.45, 0.235), n.ramp(n.noise(170, 3, 1.0), 0.35, 0.65))
    n.done(n.mix(base, wood, n.ramp(t, 0.45, 0.6)), 0.88, 0.0, ((ridge, 0.006),), dirt=0.75)


def amber(n):
    """Resin: dark honey where it is thick, gold where light gets through, small bubbles."""
    glow = n.ramp(n.add(n.part("Z", "normal"), n.mul(n.noise(26, 3), 0.9)), 1.05, -0.35)
    base = n.mix((0.52, 0.165, 0.006), (0.96, 0.52, 0.045), glow)
    base = n.mix(base, (0.30, 0.055, 0.004), n.mul(n.ramp(n.noise(30, 4, 1.4), 0.56, 0.70), 0.75))
    base = n.mix(base, (1.0, 0.70, 0.20), n.mul(n.ramp(n.cells(110), 0.20, 0.12), 0.65))
    n.done(base, 0.10, 0.0, ((n.noise(40, 2), 0.0012),), dirt=0.45)


def ice(n):
    """Dirty ice: clear blue depth, white cracks and frost, silt low down."""
    crack = n.ramp(n.add(n.cells(13, True, n.space((1, 1, 1.7), (18, 24, 0))), n.mul(n.noise(30, 4), 0.16)), 0.088, 0.062)
    cloud = n.ramp(n.noise(24, 6, 0.8), 0.46, 0.66)
    base = n.mix((0.115, 0.31, 0.42), (0.42, 0.66, 0.76), n.ramp(n.noise(15, 3), 0.36, 0.64))
    base = n.mix(base, (0.83, 0.91, 0.94), n.mul(cloud, 0.8))
    base = n.mix(base, (0.93, 0.97, 0.98), n.max(n.mul(crack, 0.65), n.mul(n.edge(0.005), 0.9)))
    silt = n.mul(n.ramp(n.noise(75, 6, 0.6), 0.46, 0.60), n.ramp(n.add(n.part("Z"), n.mul(n.noise(18, 3), 0.10)), 0.140, 0.065))
    base = n.mix(base, (0.135, 0.105, 0.072), n.mul(silt, 0.85))
    n.done(base, n.add(0.11, n.add(n.mul(cloud, 0.22), n.mul(silt, 0.4))), 0.0, ((n.noise(38, 3), 0.0035), (crack, -0.0008)), dirt=0.45)


def fur(n):
    """Short coat: tone 0 the dark back, 1 the pale flank."""
    t = n.add(n.tone(), n.mul(n.op("SUBTRACT", n.noise(34, 4), 0.5), 0.55))
    strand = n.noise(170, 4, 0.5, n.space((1, 0.30, 1)))
    base = n.mix((0.060, 0.028, 0.014), (0.36, 0.165, 0.062), n.ramp(t, 0.10, 0.34))
    base = n.mix(base, (0.70, 0.50, 0.30), n.ramp(t, 0.68, 0.98))
    spot = n.mul(n.ramp(n.add(n.cells(27), n.mul(n.noise(60, 4, 0.8), 0.45)), 0.47, 0.41), n.mul(n.ramp(t, 0.16, 0.30), n.ramp(t, 0.80, 0.62)))
    base = n.mix(base, (0.085, 0.036, 0.016), n.mul(spot, 0.85))
    base = n.scale(base, n.add(0.55, n.mul(n.ramp(strand, 0.30, 0.70), 0.75)))
    n.done(base, 0.86, 0.0, ((strand, 0.0035),), ao=0.012, dirt=0.7)


def flesh(n):
    """The scraped side of a raw skin."""
    base = n.mix((0.60, 0.36, 0.255), (0.80, 0.60, 0.46), n.ramp(n.noise(28, 5), 0.35, 0.65))
    base = n.mix(base, (0.40, 0.115, 0.075), n.mul(n.ramp(n.noise(20, 6, 1.2), 0.57, 0.68), 0.55))
    n.done(base, 0.62, 0.0, ((n.noise(90, 5), 0.0015),))


def tan(n):
    """Tanned leather; tone 1 is the suede inside and the cut edge."""
    t = n.ramp(n.tone(), 0.4, 0.6)
    pore = n.cells(210)
    face = n.mix((0.215, 0.080, 0.028), (0.37, 0.155, 0.058), n.ramp(n.noise(20, 5), 0.32, 0.68))
    face = n.mix(face, (0.54, 0.275, 0.120), n.mul(n.edge(0.005), 0.75))
    suede = n.mix((0.43, 0.27, 0.150), (0.60, 0.41, 0.250), n.noise(120, 5))
    n.done(n.mix(face, suede, t), n.mix((0.42,) * 3, (0.90,) * 3, t), 0.0, ((pore, 0.0006), (n.noise(44, 4), 0.0022)), ao=0.02, dirt=0.75)


def pellet(n):
    """Raw polymer: milky honey, the colour the resin leaves."""
    base = n.mix((0.78, 0.46, 0.120), (0.95, 0.76, 0.38), n.ramp(n.noise(75, 1), 0.38, 0.62))
    n.done(base, 0.30, 0.0, (), ao=0.008, dirt=0.8)


def edge(n):
    """The polished edge of a pane, where the green gathers."""
    n.done(n.mix((0.13, 0.50, 0.44), (0.62, 0.93, 0.87), n.ramp(n.noise(26, 2), 0.38, 0.62)), 0.12, 0.0, (), dirt=0.2)


def fluid(n):
    """Blue coolant behind glass."""
    n.done(n.mix((0.020, 0.13, 0.40), (0.07, 0.36, 0.72), n.ramp(n.noise(60, 2), 0.40, 0.60)), 0.10, 0.0, (), dirt=0.3)


def scale_(n):
    """Rolled steel: blue-black mill scale, flaked to bare metal."""
    flake = n.ramp(n.noise(60, 7, 0.4, n.space((1, 0.35, 1)), 0.6), 0.605, 0.625)
    wear = n.max(flake, n.mul(n.edge(0.0040, 8.0), 1.0))
    base = n.mix((0.085, 0.120, 0.180), (0.150, 0.195, 0.265), n.ramp(n.noise(18, 4), 0.35, 0.65))
    n.done(n.mix(base, (0.52, 0.52, 0.53), n.mul(wear, 0.85)), n.mix((0.46,) * 3, (0.30,) * 3, wear), 0.9, ((n.noise(150, 4), 0.0008),))


def saw(n):
    """A sawn end: bright, with the blade's arcs across it."""
    d = n.op("SQRT", n.add(n.op("POWER", n.add(n.part("X"), 0.16), 2.0), n.op("POWER", n.add(n.part("Z"), 0.05), 2.0)))
    arc = n.op("SINE", n.mul(d, 1500))
    base = n.mix((0.50, 0.505, 0.51), (0.80, 0.80, 0.79), n.ramp(n.add(n.mul(arc, 0.22), n.noise(120, 3)), 0.30, 0.72))
    n.done(base, 0.42, 0.35, ((arc, 0.0004),), ao=0.006, dirt=0.4)


def hull(n):
    """A wreck's ivory skin with its orange stripe (tone 1), scraped, scorched and rusting from the tears."""
    t = n.ramp(n.add(n.tone(), n.mul(n.op("SUBTRACT", n.noise(60, 4), 0.5), 0.10)), 0.49, 0.51)
    base = n.mix((0.60, 0.585, 0.53), (0.62, 0.17, 0.018), t)
    base = n.mix(base, (0.10, 0.085, 0.075), n.mul(n.ramp(n.noise(15, 5, 0.8), 0.52, 0.72), 0.85))
    bare = n.max(n.ramp(n.noise(75, 6, 0.4, n.space((1, 1, 0.35), (0, 35, 0))), 0.605, 0.625), n.mul(n.edge(0.002, 7.0), 0.9))
    rusty = n.mix((0.27, 0.265, 0.26), (0.27, 0.095, 0.035), n.ramp(n.noise(48, 4), 0.46, 0.56))
    n.done(n.mix(base, rusty, bare), n.mix((0.55,) * 3, (0.48,) * 3, bare), n.mul(bare, 0.6), ((bare, -0.0008), (n.noise(28, 3), 0.002)))


def label(n):
    """Hazard stripes for a canister, dark on yellow-white."""
    stripe = n.op("GREATER_THAN", n.op("SINE", n.mul(n.add(n.op("ARCTAN2", n.part("X"), n.part("Y")), n.mul(n.part("Z"), 14)), 16)), 0.0)
    chip = n.ramp(n.noise(150, 5), 0.64, 0.67)
    base = n.mix((0.60, 0.60, 0.57), (0.035, 0.036, 0.040), stripe)
    n.done(n.mix(base, (0.20, 0.20, 0.21), chip), 0.5, 0.0, ())


SURFACES = {
    "rust": rust, "verdigris": verdigris, "matrix": matrix, "coal": coal, "sand": sand, "canvas": canvas, "quartz": quartz,
    "brimstone": brimstone, "vent": vent, "bark": bark, "amber": amber, "ice": ice, "fur": fur, "flesh": flesh, "tan": tan,
    "pellet": pellet, "edge": edge, "fluid": fluid, "scale": scale_, "saw": saw, "hull": hull, "label": label,
    "aqua": lambda n: gem(n, (0.035, 0.165, 0.225), (0.21, 0.60, 0.72), (0.78, 0.96, 1.0)),
    "violet": lambda n: gem(n, (0.085, 0.045, 0.230), (0.34, 0.235, 0.70), (0.82, 0.77, 1.0)),
}


def ready(item):
    """The surfaces must exist before the kit asks for them by name. The kit's wear is drawn for a gun at 1024 px;
    these are seen at 512, so its edges and chips are made twice as wide."""
    @functools.wraps(item)
    def make():
        for name, surface in SURFACES.items():
            n = Nodes(name)
            surface(n)
        for name in parts.PAINTS:
            for node in parts.paint(name).node_tree.nodes:
                if node.type == "BEVEL":
                    node.inputs["Radius"].default_value = 0.0015
                elif node.type == "AMBIENT_OCCLUSION":
                    node.inputs["Distance"].default_value = 0.014
                elif node.type == "TEX_NOISE" and node.inputs["Scale"].default_value in (260, 170):
                    node.inputs["Scale"].default_value *= 0.5
        made = item()
        bpy.context.view_layer.update()
        low = min(v.co.z for o in made for v in o.data.vertices)
        for o in made:
            o.data.transform(Matrix.Translation((0, 0, -low)))
        return made, {}
    return make


# ---- shapes the kit does not have ---------------------------------------------------

def turned(turn):
    """Degrees about the kit's x, y, z, as `parts.box`."""
    return Matrix.Rotation(math.radians(turn[0]), 4, "X") @ Matrix.Rotation(math.radians(turn[1]), 4, "Z") @ Matrix.Rotation(-math.radians(turn[2]), 4, "Y")


def put(objs, at=(0, 0, 0), turn=(0, 0, 0)):
    """Move finished parts, together."""
    for o in objs:
        o.data.transform(Matrix.Translation(b(at)) @ turned(turn))
    return objs


def keep(bm, mat, back=None):
    me = bpy.data.meshes.new(mat)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(mat, me)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    finish(mat, mat)
    if back:
        o.data.materials.append(parts.paint(back))
    return o


def thin(o, tris):
    if bi.tris(o) > tris:
        bi.activate(o)
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = tris / bi.tris(o), True
        bpy.ops.object.modifier_apply(modifier="d")
    return o


def chunk(mat, size, at=(0, 0, 0), seed=1, planes=13, rough=0.05, ledge=0.10, turn=(0, 0, 0), tris=600, hard=70, lie=0.0):
    """A broken lump filling `size` (x, y, z): the solid between random planes, its faces uneven, with `ledge` deep steps.
    `at` is the middle of its base; `lie` cuts that much of its height off flat."""
    r = random.Random(seed)
    normals = []
    while len(normals) < planes:            # far apart, so no two faces are the same one
        v = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        if all(v.dot(w) < 0.80 for w in normals) or r.random() < 0.02:
            normals.append(v)
    for i in range(6):                      # and shut on every side, so no corner runs out to a spike
        v = [r.gauss(0, 0.22) for _ in range(3)]
        v[i // 2] += 1 if i % 2 else -1
        normals.append(Vector(v).normalized())
    ns, ds = np.array(normals), np.array([r.uniform(0.70, 1.0) for _ in normals])
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1)
    dirs = np.array([v.co for v in bm.verts])
    near = (np.maximum(dirs @ ns.T, 0) / ds) ** hard
    radius = near.sum(1) ** (-1.0 / hard)
    off = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    for v, d, k in zip(bm.verts, dirs, radius):
        p = Vector(d) * float(k)
        q = noise.noise(p * 1.5 + off)
        step = min(max((q - 0.12) * 9, 0), 1)           # flat steps with steep sides, as rock splits
        n = noise.fractal(p * 2.2 + off, 1.0, 2.0, 3)
        v.co = p * (1 + rough * n - ledge * step)
    m = turned(turn)
    for v in bm.verts:
        v.co = m @ v.co
    lo, hi = [min(v.co[i] for v in bm.verts) for i in range(3)], [max(v.co[i] for v in bm.verts) for i in range(3)]
    want = (size[0], size[2], size[1] / (1 - lie))
    for v in bm.verts:
        for i in range(3):
            t = (v.co[i] - lo[i]) / (hi[i] - lo[i])
            v.co[i] = (t - 0.5) * want[i] if i < 2 else max(t - lie, 0) * want[2]
        v.co += b(at)
    return thin(keep(bm, mat), tris)


def skin(mat, f, nu, nv, thick=None, loop=False, back=None, tone=None, inside=None):
    """A sheet through f(u, v), both 0..1. `loop` joins u's ends. `thick` gives it a second side (material `back`), else it
    must close itself. `tone(u, v)` is painted into the surface, `inside` is the tone of the second side."""
    bm = bmesh.new()
    layer = bm.verts.layers.float.new("tone")
    us = [i / nu for i in range(nu if loop else nu + 1)]
    grid = [[bm.verts.new(b(f(u, j / nv))) for u in us] for j in range(nv + 1)]
    n = len(us)
    span = range(n if loop else n - 1)
    for j, row in enumerate(grid):
        for u, v in zip(us, row):
            v[layer] = tone(u, j / nv) if tone else 0.0
    front = [bm.faces.new((grid[j][i], grid[j][(i + 1) % n], grid[j + 1][(i + 1) % n], grid[j + 1][i])) for j in range(nv) for i in span]
    if thick:
        bm.normal_update()
        for ring, by in ((grid[0], grid[1]), (grid[-1], grid[-2])):         # a pole has no normal of its own
            if loop and (ring[0].co - ring[n // 2].co).length < 1e-6:
                mean = sum((v.normal for v in by), Vector()).normalized()
                for v in ring:
                    v.normal = mean
        under = []
        for j, row in enumerate(grid):
            under.append([bm.verts.new(v.co - v.normal * (thick(u, j / nv) if callable(thick) else thick)) for u, v in zip(us, row)])
            for u, v in zip(us, under[-1]):
                v[layer] = inside if inside is not None else tone(u, j / nv) if tone else 0.0
        for j in range(nv):
            for i in span:
                bm.faces.new((under[j][i], under[j + 1][i], under[j + 1][(i + 1) % n], under[j][(i + 1) % n])).material_index = 1 if back else 0
        for i in span:
            for j, s in ((0, 1), (nv, -1)):
                bm.faces.new((grid[j][i], under[j][i], under[j][(i + 1) % n], grid[j][(i + 1) % n])[::s])
        if not loop:
            for j in range(nv):
                for i, s in ((0, -1), (n - 1, 1)):
                    bm.faces.new((grid[j][i], under[j][i], under[j + 1][i], grid[j + 1][i])[::s])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return keep(bm, mat, back)


def loft(mat, rings, corner=4, closed=False, at=(0, 0, 0), turn=(0, 0, 0)):
    """Rounded rectangles (y, width x, length z, corner radius) one after the other; closed: the last joins the first (a wall)."""
    bm = bmesh.new()
    made = []
    for y, w, l, rc in rings:
        rc = min(rc, w / 2 - 1e-4, l / 2 - 1e-4)
        ring = []
        for k, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(corner + 1):
                a = math.pi / 2 * (k + i / corner)
                ring.append(bm.verts.new((sx * (w / 2 - rc) + rc * math.cos(a), sz * (l / 2 - rc) + rc * math.sin(a), y)))
        made.append(ring)
    n = len(made[0])
    for p, q in list(zip(made, made[1:])) + ([(made[-1], made[0])] if closed else []):
        for i in range(n):
            bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i]))
    if not closed:
        bm.faces.new(made[0])
        bm.faces.new(made[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return put([keep(bm, mat)], at, turn)[0]


def prism(mat, at, turn, length, r, seed, tip=0.26):
    """A six-sided crystal with uneven sides and an off-centre point, its root at `at`."""
    q = random.Random(seed)
    sides = [(q.uniform(0.82, 1.12), math.pi / 3 * (i + q.uniform(-0.13, 0.13))) for i in range(6)]
    bm = bmesh.new()
    layer = bm.verts.layers.float.new("tone")
    rings = []
    for h, k in ((0, 0.86), (0.35, 0.97), (1 - tip, 1.0)):
        rings.append([bm.verts.new((r * s * k * math.cos(a), r * s * k * math.sin(a), length * (h if h < 0.5 else h + q.uniform(-0.05, 0.05)))) for s, a in sides])
        for v in rings[-1]:
            v[layer] = h
    a = q.uniform(0, 6.28)
    ridge = [bm.verts.new((r * (0.10 * math.cos(a) + s * 0.13 * math.cos(a + 1)), r * (0.10 * math.sin(a) + s * 0.13 * math.sin(a + 1)), length * (1 - 0.012 * (s > 0)))) for s in (-1, 1)]
    for v in ridge:
        v[layer] = 1.0
    bm.faces.new(rings[0])
    for p, w in zip(rings, rings[1:]):
        for i in range(6):
            bm.faces.new((p[i], p[(i + 1) % 6], w[(i + 1) % 6], w[i]))
    bmesh.ops.convex_hull(bm, input=rings[2] + ridge)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v in rings[2] for v in f.verts)], context="FACES_ONLY")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = keep(bm, mat)
    bi.activate(o)
    m = o.modifiers.new("b", "BEVEL")
    m.width, m.segments, m.limit_method, m.angle_limit = r * 0.045, 1, "ANGLE", math.radians(20)
    bpy.ops.object.modifier_apply(modifier="b")
    return put([o], at, turn)[0]


def blob(mat, balls, tris=700, fine=0.004):
    """Drops that ran together: (point, radius) balls melted into one skin."""
    mb = bpy.data.metaballs.new("blob")
    mb.resolution = mb.render_resolution = fine
    mb.threshold = 0.3
    for p, r in balls:
        e = mb.elements.new()
        e.co, e.radius = b(p), r * 1.55
    o = bpy.data.objects.new("blob", mb)
    bpy.context.collection.objects.link(o)
    bi.activate(o)
    bpy.ops.object.convert(target="MESH")
    return thin(finish("blob", mat), tris)


def wire(mat, path, r, sides=6):
    """A round bar along the points."""
    pts = [Vector(p) for p in path]
    bm = bmesh.new()
    rings, up = [], Vector((0.31, 0.87, 0.38))
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = d.cross(up).normalized()
        y = d.cross(x)
        up = -y if y.dot(up) < 0 else y
        rings.append([bm.verts.new(b(p + (x * math.cos(a) + y * math.sin(a)) * r)) for a in (2 * math.pi * (k + 0.5) / sides for k in range(sides))])
    for p, q in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((p[i], p[(i + 1) % sides], q[(i + 1) % sides], q[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return keep(bm, mat)


def gear(mat, r, teeth, thick, hole, at, turn=(0, 0, 0)):
    """A spur gear lying flat."""
    bm = bmesh.new()
    outer, inner = [], []
    for k in range(teeth):
        for f, s in ((0.06, 0.80), (0.24, 1.0), (0.52, 1.0), (0.70, 0.80)):
            a = 2 * math.pi * (k + f) / teeth
            outer.append((r * s * math.cos(a), r * s * math.sin(a)))
            inner.append((hole * math.cos(a), hole * math.sin(a)))
    rings = [[bm.verts.new((x, y, z)) for x, y in ring] for ring, z in ((outer, 0), (outer, thick), (inner, thick), (inner, 0))]
    n = len(outer)
    for p, q in zip(rings, rings[1:] + rings[:1]):
        for i in range(n):
            bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return put([keep(bm, mat)], at, turn)[0]


def bolt(mat, at, turn, length=0.030, r=0.0042):
    """A hex bolt standing on its head before `turn`."""
    return put([lathe(mat, [(0, 0), (0, r * 1.9), (r * 1.3, r * 1.9), (r * 1.3, 0)], axis="y", sides=6, closed=False),
                lathe(mat, [(r * 1.2, 0), (r * 1.2, r), (length, r), (length + r * 0.5, r * 0.6), (length + r * 0.5, 0)], axis="y", sides=8, closed=False)], at, turn)


def nut(mat, at, turn, r=0.0085):
    return put([lathe(mat, [(0, r), (r * 0.8, r), (r * 0.8, r * 0.52), (0, r * 0.52)], axis="y", sides=6)], at, turn)


# ---- raw ----------------------------------------------------------------------------

def ore_iron():
    """Iron ore: a tall split pair of rust-orange rocks leaning apart, as the node they are cut from (prop.node.ore.iron), with grey hematite seams, and a chip at their foot. Base at the origin, up +Y, 0.26 m wide and 0.22 m tall."""
    return [chunk("rust", (0.128, 0.215, 0.122), (-0.030, 0, 0.026), 37, 13, 0.05, 0.12, (0, 30, 9), 900, 75, 0.08),
            chunk("rust", (0.135, 0.150, 0.130), (0.052, 0, -0.012), 23, 13, 0.05, 0.12, (0, 40, -12), 750, 75, 0.08),
            chunk("rust", (0.085, 0.062, 0.074), (-0.048, 0, -0.074), 5, 12, 0.05, 0.10, (0, 60, 0), 300, 55, 0.10)]


def ore_copper():
    """Copper ore: low, wide green chunks in a ring, as the node they are cut from (prop.node.ore.copper), with veins and nuggets of bare copper. Base at the origin, up +Y, 0.28 m wide and 0.15 m tall."""
    return [chunk("verdigris", (0.150, 0.150, 0.135), (-0.045, 0, 0.020), 31, 14, 0.05, 0.11, (0, 0, 0), 900, lie=0.08),
            chunk("verdigris", (0.130, 0.105, 0.120), (0.070, 0, 0.000), 42, 14, 0.05, 0.11, (0, 70, 0), 700, lie=0.08),
            chunk("verdigris", (0.095, 0.070, 0.085), (-0.030, 0, -0.085), 17, 13, 0.05, 0.10, (0, 20, 0), 420, lie=0.08)]


def crystal():
    """Raw crystal: six-sided cyan and violet prisms growing out of a piece of dark rock, as prop.node.crystal. Base at the origin, up +Y, 0.24 m wide and 0.24 m tall."""
    t = [chunk("matrix", (0.210, 0.075, 0.180), (0, 0, 0), 8, 14, 0.06, 0.12, tris=700, lie=0.10)]
    for i, (mat, at, turn, length, r) in enumerate((
            ("aqua", (-0.012, 0.035, 0.005), (-5, 0, 4), 0.205, 0.0300),
            ("violet", (0.042, 0.035, 0.010), (6, 0, -20), 0.150, 0.0230),
            ("aqua", (-0.055, 0.030, 0.015), (6, 0, 26), 0.130, 0.0190),
            ("violet", (-0.022, 0.030, -0.042), (-30, 0, 12), 0.115, 0.0185),
            ("aqua", (0.036, 0.030, -0.035), (-27, 0, -24), 0.088, 0.0150),
            ("aqua", (0.010, 0.030, 0.050), (24, 0, -6), 0.120, 0.0170),
            ("violet", (-0.066, 0.025, -0.022), (-16, 0, 40), 0.066, 0.0115))):
        t.append(prism(mat, at, turn, length, r, 60 + i))
    return t


def carbon():
    """Coal: a heap of black, glossy, square-breaking lumps with dull bands. Base at the origin, up +Y, 0.28 m wide and 0.15 m tall."""
    t = []
    for i, (size, at, turn, n) in enumerate((
            ((0.130, 0.090, 0.110), (-0.052, 0, -0.026), (0, 15, 0), 520), ((0.125, 0.092, 0.110), (0.056, 0, -0.004), (0, 50, 0), 460),
            ((0.115, 0.085, 0.100), (-0.010, 0, 0.066), (0, 0, 0), 340), ((0.125, 0.092, 0.110), (0.000, 0.058, 0.008), (10, 30, -8), 560),
            ((0.070, 0.052, 0.060), (0.024, 0, -0.080), (0, 70, 0), 240), ((0.046, 0.034, 0.042), (-0.112, 0, 0.034), (0, 20, 0), 140),
            ((0.030, 0.022, 0.026), (-0.052, 0, -0.106), (0, 50, 0), 90))):
        t.append(chunk("coal", size, at, 70 + i, 9, 0.025, 0.12, turn, n, 110, 0.05))
    return t


def silica():
    """Silica sand: an open canvas sack, slumped, its mouth rolled down, heaped with fine pale sand that has run down over the front among a few quartz pebbles. Base at the origin, up +Y, 0.26 m wide and 0.21 m tall."""
    def sack(u, v):
        a = 2 * math.pi * u
        c, d = math.cos(a), math.sin(a)
        if v < 0.09:
            s, k = 0.0, v / 0.09
        else:
            s, k = min((v - 0.09) / 0.66, 1), 1.0
        square = (abs(c) ** 3.2 + abs(d) ** 3.2) ** (-1 / 3.2)              # a filled sack stands on a square bottom
        r = (0.083 + 0.015 * math.sin(math.pi * min(1, s * 1.15)) - 0.012 * s) * (square * (1 - 0.75 * s) + 0.75 * s)
        crease = noise.noise(Vector((c * 2.3, d * 2.3, s * 2.0 + 3)))
        r += 0.013 * crease * (0.4 + s) - 0.006 * abs(math.sin(4 * a + 2.2 * s + 0.6)) ** 6 * math.sin(math.pi * min(1, s + 0.12))
        y = 0.142 * s
        if v > 0.75:
            q = (v - 0.75) / 0.25 * math.pi * 1.2
            r += 0.0125 * (1 - math.cos(q))
            y += 0.0140 * math.sin(q)
        y += s * (0.012 * noise.noise(Vector((c * 1.4, d * 1.4, 5))) - 0.010 * max(0, -d * 0.8 - c * 0.6))      # the front lip hangs
        return r * k * c, y, r * k * d * 0.90

    def heap(cx, cz, rx, rz, base, h, sharp, seed):
        def f(u, v):
            a = 2 * math.pi * u
            if v > 0.95:                                                    # the floor
                return cx, base, cz
            v /= 0.875
            q = noise.noise(Vector((math.cos(a) * v * 1.7 + seed, math.sin(a) * v * 1.7, 0)))
            r = v * (1 + 0.30 * q * v)
            return cx + rx * r * math.cos(a), base + h * max(0, 1 - v ** sharp) * (1 + 0.30 * q) + 0.0010 * math.sin(v * 24 + 4 * q) * (v < 1), cz + rz * r * math.sin(a)
        return f
    def fill(u, v):                                                         # up to the cloth all round, heaped in the middle
        x, y, z = sack(u, 0.70)
        q = noise.noise(Vector((x * v * 18 + 4, z * v * 18, 0)))
        return x * v * 0.975, y - 0.004 + (0.186 - y) * (1 - v ** 1.75) * (1 + 0.22 * q) + 0.0010 * math.sin(v * 24 + 4 * q), z * v * 0.975
    t = [skin("canvas", sack, 34, 14, 0.0035, True),
         skin("sand", fill, 34, 6, None, True),
         skin("sand", heap(-0.056, -0.078, 0.082, 0.056, 0.0, 0.052, 1.10, 9), 24, 8, None, True)]
    for i, (x, y, z, s) in enumerate(((-0.108, 0.004, -0.088, 0.027), (-0.040, 0.004, -0.122, 0.023), (-0.078, 0.022, -0.100, 0.016), (-0.052, 0.149, -0.020, 0.019), (0.012, 0.000, -0.106, 0.015))):
        t.append(chunk("quartz", (s, s * 0.75, s * 0.85), (x, y, z), 90 + i, 7, 0.02, 0.05, tris=70, hard=50))
    return t


def sulfur():
    """Sulphur: a piece of grey, holed vent rock under a thick crust of lemon-yellow block crystals. Base at the origin, up +Y, 0.25 m wide and 0.17 m tall."""
    t = [chunk("vent", (0.215, 0.095, 0.180), (0, 0, 0), 14, 13, 0.07, 0.12, tris=700, lie=0.08)]
    r = random.Random(4)
    for i in range(17):             # crowded and big in the middle, small at the rim
        k = i / 16
        a = i * 2.4
        d = 0.078 * k ** 0.6
        s = 0.074 * (1 - 0.62 * k) * r.uniform(0.9, 1.12)
        t.append(chunk("brimstone", (s, s * r.uniform(1.0, 1.35), s * 0.92), (d * 1.1 * math.cos(a), 0.070 - 0.030 * k, d * math.sin(a)), 200 + i, 8, 0.015, 0.05,
                       (r.uniform(-30, 30), a * 57, r.uniform(-30, 30)), int(170 - 80 * k), 90))
    return t


def resin():
    """Resin: a broken length of scrub branch with amber sap run out of a split and hardened in drops. Base at the origin, up +Y, 0.30 m wide and 0.15 m tall."""
    ends = [(0, 0), (0.0, 0.78), (0.03, 0.98)] + [(0.03 + 0.94 * k / 11, 1.0) for k in range(1, 11)] + [(0.97, 0.98), (1.0, 0.80), (1.0, 0)]

    def branch(length, r0, r1, seed):
        def f(u, v):
            along, k = ends[round(v * (len(ends) - 1))]
            a = 2 * math.pi * u
            c = Vector((math.cos(a), math.sin(a), 0))
            r = (r0 + (r1 - r0) * along) * k * (1 + 0.13 * noise.noise(Vector((c.x * 2.6, c.y * 2.6, along * 3 + seed))) + 0.07 * math.sin(7 * a + 5 * along + seed))
            jag = (0.004 + 0.018 * k ** 4) * noise.noise(Vector((c.x * 3.4 * k, c.y * 3.4 * k, seed + along * 9))) if along in (0.0, 1.0) else 0
            return (along - 0.5) * length + jag * 1.6, r * c.y + 0.010 * math.sin(along * 3.1), r * c.x
        return f
    tone = lambda u, v: 1.0 if round(v * (len(ends) - 1)) in (0, 1, len(ends) - 2, len(ends) - 1) else 0.0
    t = put([skin("bark", branch(0.285, 0.040, 0.033, 2), 26, len(ends) - 1, None, True, tone=tone)], (0, 0.048, 0), (0, -14, 9))
    t += put([skin("bark", branch(0.110, 0.018, 0.012, 7), 12, len(ends) - 1, None, True, tone=tone)], (0.055, 0.105, 0.012), (0, 20, 58))
    drops = [((-0.030, 0.090, -0.006), 0.026), ((0.000, 0.094, -0.010), 0.024), ((-0.055, 0.078, -0.012), 0.020), ((-0.012, 0.082, -0.030), 0.024),
             ((-0.016, 0.060, -0.040), 0.021), ((-0.018, 0.038, -0.044), 0.017), ((-0.020, 0.018, -0.046), 0.020), ((-0.022, 0.006, -0.050), 0.020),
             ((-0.052, 0.062, -0.034), 0.016), ((-0.054, 0.044, -0.039), 0.013), ((-0.055, 0.032, -0.040), 0.015),
             ((0.012, 0.072, -0.034), 0.018), ((0.006, 0.088, -0.024), 0.018), ((0.026, 0.080, -0.030), 0.018), ((0.030, 0.062, -0.038), 0.014), ((0.031, 0.050, -0.040), 0.016), ((-0.050, 0.004, -0.062), 0.014), ((0.004, 0.004, -0.066), 0.015)]
    return t + [blob("amber", drops, 1500, 0.0035)]


def ice_():
    """Dirty ice: three broken blocks of blue ice with white cracks and frosted edges, silt frozen into their feet. Base at the origin, up +Y, 0.28 m wide and 0.18 m tall."""
    return [chunk("ice", (0.150, 0.180, 0.130), (-0.035, 0, 0.020), 52, 9, 0.02, 0.10, (0, 0, 10), 800, 80, 0.07),
            chunk("ice", (0.130, 0.110, 0.120), (0.075, 0, 0.005), 57, 9, 0.02, 0.10, (0, 30, -14), 600, 80, 0.07),
            chunk("ice", (0.100, 0.062, 0.078), (-0.030, 0, -0.082), 64, 9, 0.02, 0.09, (0, 60, 0), 380, 80, 0.07),
            chunk("ice", (0.036, 0.026, 0.032), (0.062, 0, -0.090), 66, 8, 0.02, 0.06, (0, 0, 0), 100, 80, 0.07)]


def hide():
    """A raw hide spread out: brown short fur, dark down the back, head, four legs and a tail, its edges curled up to show the pale flesh side. Base at the origin, up +Y, 0.38 m long, 0.31 m wide."""
    # half of the outline from the neck to the tail, (x, z), drawn as a skin is cut
    half = [(0, -0.190), (0.014, -0.188), (0.024, -0.176), (0.032, -0.168), (0.045, -0.172), (0.043, -0.154), (0.033, -0.142), (0.036, -0.124), (0.058, -0.112), (0.096, -0.122), (0.134, -0.134), (0.150, -0.124),
            (0.146, -0.102), (0.118, -0.082), (0.098, -0.056), (0.092, -0.016), (0.096, 0.028), (0.108, 0.056), (0.138, 0.084), (0.154, 0.110), (0.144, 0.126), (0.114, 0.118), (0.074, 0.108),
            (0.040, 0.118), (0.020, 0.130), (0.014, 0.156), (0.010, 0.180), (0, 0.186)]
    ring = half + [(-x * 0.96, z + 0.004) for x, z in half[-2:0:-1]]
    n, r = len(ring), random.Random(6)
    rim = []
    for i in range(n):                      # a smooth line through the points, then ragged with hair
        p = [Vector(ring[(i + j) % n]) for j in (-1, 0, 1, 2)]
        for t in (0, 0.25, 0.5, 0.75):
            q = 0.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t * t + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * t ** 3)
            if not rim or (q - rim[-1]).length > 0.0042:
                rim.append(q)
    m = len(rim)
    out = [((rim[(i + 1) % m] - rim[i - 1]).normalized()) for i in range(m)]
    rim = [q + Vector((-d.y, d.x)) * r.choice((-0.0036, -0.0012, 0.0004, 0.0018, 0.0034)) for i, (q, d) in enumerate(zip(rim, out))]
    gap = 0.0135
    inner = []
    for i in range(-14, 15):
        for k in range(-16, 18):
            q = Vector(((i + 0.5 * (k % 2)) * gap + r.uniform(-0.002, 0.002), k * gap * 0.87 + r.uniform(-0.002, 0.002)))
            if min((q - e).length for e in rim) > gap * 0.55:
                inner.append(q)
    from mathutils.geometry import delaunay_2d_cdt
    vs, _, fs, *_ = delaunay_2d_cdt(rim + inner, [], [list(range(m))], 1, 1e-6)
    bm = bmesh.new()
    layer = bm.verts.layers.float.new("tone")

    def lift(x, z, d):
        y = 0.016 + 0.022 * noise.noise(Vector((x * 15, z * 15, 5))) + 0.018 * math.exp(-(x / 0.034) ** 2) * (1 - max(0, abs(z) - 0.10) / 0.1)
        return y + 0.030 * max(0, 1 - d / 0.034) ** 2 * max(0, 0.30 + 1.7 * noise.noise(Vector((x * 9, z * 9, 11))))
    top = []
    for v in vs:
        d = min((v - e).length for e in rim)
        x, y, z = v.x, lift(v.x, v.y, d), v.y
        top.append(bm.verts.new(b((x, y, z))))
        top[-1][layer] = min(1, abs(v.x) / 0.17 + 0.42 * max(0, 1 - d / 0.022))
    for f in fs:
        bm.faces.new([top[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()
    edges, faces = [e for e in bm.edges if e.is_boundary], bm.faces[:]
    under = {v: bm.verts.new(v.co - v.normal * 0.0042) for v in top}
    for v in under.values():
        v[layer] = 0.6
    for f in faces:
        bm.faces.new([under[v] for v in reversed(f.verts)]).material_index = 1
    for e in edges:
        bm.faces.new((e.verts[0], e.verts[1], under[e.verts[1]], under[e.verts[0]]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return put([keep(bm, "fur", "flesh")], turn=(0, 226, 0))


def spring(mat, r, height, coils, thick, at, turn, steps=12):
    pts = [(r * math.cos(2 * math.pi * k / steps), height * k / (coils * steps), r * math.sin(2 * math.pi * k / steps)) for k in range(int(coils * steps) + 1)]
    return put([wire(mat, pts, thick, 6)], at, turn)[0]


def scrap():
    """Scrap: a torn, bent ivory hull panel with an orange stripe and rivets, standing in a heap of ribs with a pale pipe elbow and its flange, a big gear, a spring, a nut and a bolt. Base at the origin, up +Y, 0.32 m wide and 0.22 m tall."""
    r = random.Random(12)

    def panel(w, h, bend, seed, fold, teeth):
        jag = [r.uniform(-1, 1) * r.uniform(0.1, 1.3) for _ in range(64)]       # a few long teeth among short ones

        def f(u, v):
            i, j = round(u * 16), round(v * 8)
            x = (u - 0.5) * w + (teeth * (jag[j] + 0.4) if u == 1 else 0.3 * teeth * jag[j + 10] if u == 0 else 0.0)
            y = v * h + (teeth * 1.5 * jag[i + 20] - 0.10 * h * math.sin(u * 5.5 + 0.8) if v == 1 else 0.2 * teeth * jag[i + 40] if v == 0 else 0)
            z = -fold * 0.5 * abs(u - 0.42) + 0.20 * bend * math.sin(v * 9 + u * 4)             # bent sharply along one line, dented
            z -= 1.6 * bend * max(0, u + 0.8 * v - 1.32) ** 1.1 * 2                             # and one corner folded over
            z += 0.010 * noise.noise(Vector((u * 3.4, v * 3.4, seed)))
            return x, y, z
        return f
    # laid out as seen (the eye at -Z, its right at -X), turned at the end
    face = panel(0.190, 0.165, 0.034, 3, 0.36, 0.013)
    up = [skin("hull", face, 16, 8, -0.0042, back="graphite", tone=lambda u, v: 1.0 if 0.36 < v < 0.64 else 0.0)]
    for u in (1 / 16, 6 / 16, 11 / 16, 14 / 16):             # on the mesh's own points, so none sinks in
        for v in (0.125, 0.75):
            x, y, z = face(u, v)
            up.append(rod("steel", 0.003, -0.0046, 0.0050, (x, y, z), "z", 0.0012, 6))
    for v in (0.25, 0.75):                                  # the stringers it was riveted to
        up.append(wire("steel", [Vector(face(u / 16, v)) + Vector((0, 0, 0.0125)) for u in range(1, 16)], 0.0056, 4))
    t = put(up, (-0.034, 0.030, 0.050), (20, 0, -7))
    t += put([skin("hull", panel(0.190, 0.120, 0.030, 8, -0.20, 0.013), 12, 6, 0.0045, back="graphite")], (-0.040, 0.026, 0.020), (-72, -10, 5))
    for at, turn, l in (((0.066, 0.040, -0.026), (10, 68, -24), 0.170), ((-0.066, 0.030, -0.050), (-14, -58, 20), 0.150)):      # ribs and their lightening holes
        rib = [slab("graphite", [(-l / 2, -0.016), (l / 2 - 0.018, -0.016), (l / 2, -0.002), (l / 2 - 0.010, 0.016), (-l / 2 + 0.008, 0.016)], 0.0050, bevel=0.0008)]
        cut(rib, [rod("dark", -0.02, 0.02, 0.0085, (0, 0, z), "x", sides=10) for z in (-l * 0.30, 0, l * 0.26)])
        t += put(rib + [box("graphite", (0.0170, 0.0040, l * 0.86), (0.0070, -0.0160, -l * 0.04), 0.0008)], at, turn)
    # a big torn-off pipe elbow, its flange up, and the gear: pale, so they stand off the panel and the ribs
    bend = [(0.000, 0.026, -0.066), (0.050, 0.026, -0.058)] + [(0.068 + 0.046 * math.sin(a), 0.026 + 0.046 * (1 - math.cos(a)), -0.055 + 0.012 * a) for a in (math.pi / 2 * k / 5 for k in range(6))] + [(0.118, 0.138, -0.028)]
    t.append(wire("sawn", bend, 0.0215, 13))
    t += put([lathe("sawn", [(-0.005, 0.0205), (-0.004, 0.0335), (0.005, 0.0335), (0.006, 0.0320), (0.006, 0.0175), (-0.005, 0.0175)], axis="y", sides=18), rod("dark", 0.0005, 0.0018, 0.0180, (0, 0, 0), "y", 0.0002, 14)]
             + [rod("steel", 0.004, 0.0105, 0.0042, (0.0268 * math.cos(a), 0, 0.0268 * math.sin(a)), "y", 0.0010, 6) for a in (math.pi / 3 * k for k in range(6))], (0.118, 0.140, -0.0275), (8, 0, -4))
    t += put([lathe("steel", [(-0.007, 0.0222), (-0.006, 0.0245), (0.006, 0.0245), (0.007, 0.0222)], axis="x", sides=12)], (0.030, 0.026, -0.0612), (0, 9, 0))
    t.append(gear("sawn", 0.054, 11, 0.014, 0.017, (-0.076, 0.052, -0.092), (-66, 0, 14)))
    t.append(spring("bright", 0.0165, 0.060, 3.5, 0.0032, (0.112, 0.0195, -0.104), (0, -14, -90)))
    t += bolt("bright", (0.010, 0.0100, -0.122), (0, 30, 90), 0.032, 0.0054) + nut("bright", (0.044, 0, -0.130), (0, 0, 0), 0.0110)
    return put(t, turn=(0, 46, 0))


# ---- made ---------------------------------------------------------------------------

def leather():
    """Leather: a tanned hide rolled up, its loose end lying out in front, held by an orange strap with a steel buckle. Base at the origin, up +Y, 0.28 m wide and 0.11 m tall."""
    turns, r0, r1 = 3.1, 0.013, 0.047

    def f(u, v):
        # v along the hide: from the loose end on the ground into the roll
        x = (u - 0.5) * 0.255
        x *= 1 + 0.045 * noise.noise(Vector((v * 7, u * 0.5 + 0.2, 3))) + (0.10 * max(0, 0.18 - v) / 0.18 * -1)
        x += 0.010 * noise.noise(Vector((v * 5, 1, 8)))
        flat = 0.20
        if v < flat:
            k = 1 - v / flat
            z, y = -k * 0.085, 0.0045 + 0.018 * k ** 3 * (0.6 + noise.noise(Vector((u * 4, 0, 2)))) + 0.0025 * math.sin(k * 6 + u * 5)
        else:
            k = (v - flat) / (1 - flat)
            a = k * turns * 2 * math.pi
            r = r1 - (r1 - r0) * k
            z, y = r * math.sin(a), 0.0045 + r1 - r * math.cos(a)
            sag = 1 - 0.06 * math.sin(a / 2) ** 2
            y *= sag
        return x, y, z
    t = [skin("tan", f, 9, 62, 0.0042, inside=1.0)]
    # the strap follows the roll's outer turn, lying on it
    def strap(u, v):
        a = 2 * math.pi * v
        r = r1 - (r1 - r0) * v / turns
        r = max(r, r1 - (r1 - r0) * 0.72 / turns) if v > 0.72 else r
        y = (0.0045 + r1 - r * math.cos(a)) * (1 - 0.06 * math.sin(a / 2) ** 2)
        return (u - 0.5) * 0.020 + 0.030, y - 0.0012 * math.cos(a), (r + 0.0012) * math.sin(a)
    t.append(skin("orange", strap, 1, 34, -0.0026))
    y = 0.0045 + r1 + 0.010
    buckle = [loft("steel", [(0, 0.032, 0.026, 0.004), (0.0045, 0.032, 0.026, 0.004), (0.0045, 0.022, 0.016, 0.002), (0, 0.022, 0.016, 0.002)], 2, True),
              rod("steel", -0.013, 0.013, 0.0018, (0, 0.0045, 0), "z", sides=6)]
    return t + put(put(buckle, (0, 0.0412, 0), (0, 0, 0)), (0.030, y - 0.0145, -0.0010), (-52, 0, 0))


def ingot(mat, at, turn, w=0.070, l=0.165, h=0.042, rc=0.008, dish=0.0035):
    """A cast bar: sloped sides, a lip round the shrunken top."""
    k = 0.76
    return loft(mat, [(0, w - 0.006, l - 0.006, rc), (0.003, w, l, rc), (h - 0.004, w * k + 0.002, l * 0.90 + 0.002, rc), (h, w * k - 0.004, l * 0.90 - 0.004, rc),
                      (h - 0.0005, w * k - 0.012, l * 0.90 - 0.012, rc * 0.8), (h - dish, w * k - 0.019, l * 0.90 - 0.019, rc * 0.6)], 3, at=at, turn=turn)


def stamp(mat, at, turn, y):
    """The foundry's mark in the top of a bar: a raised bar, a ring and a bar."""
    t = [box(mat, (0.020, 0.0022, 0.0045), (0, y, z), 0.0007) for z in (-0.026, 0.026)]
    return put(t + [lathe(mat, [(-0.0011, 0.0110), (0.0011, 0.0104), (0.0011, 0.0070), (-0.0011, 0.0064)], (0, y, 0), "y", 14)], at, turn)


def ingot_iron():
    """Iron ingots: two grey, rough-cast bars with sloped sides and a foundry mark, a third across them with an orange paint band. Base at the origin, up +Y, 0.19 m wide and 0.09 m tall."""
    t = []
    for at, turn in (((-0.041, 0, 0.004), (0, 4, 0)), ((0.041, 0, -0.002), (0, -3, 0)), ((0, 0.0428, -0.004), (0, 74, 0))):
        t += [ingot("cast", at, turn)] + stamp("cast", at, turn, 0.0392)
    band = loft("orange", [(0.0032, 0.0709, 0.0150, 0.0004), (0.0382, 0.0564, 0.0150, 0.0004), (0.0428, 0.0506, 0.0150, 0.0004)], 1)
    return t + put(put([band], (0, 0, 0.048)), (0, 0.0428, -0.004), (0, 74, 0))


def ingot_copper():
    """Copper ingots: a pyramid of three bright round-ended bars with a foundry mark. Base at the origin, up +Y, 0.17 m wide and 0.09 m tall."""
    def loaf(at, turn):
        w, l, h = 0.066, 0.185, 0.040
        rings = [(0, w - 0.010, l - 0.010, 1), (0.004, w, l, 1), (h * 0.55, w * 0.93, l * 0.975, 1), (h - 0.005, w * 0.80, l * 0.93, 1), (h, w * 0.68, l * 0.89, 1), (h - 0.0004, w * 0.60, l * 0.86, 1), (h - 0.0035, w * 0.48, l * 0.82, 1)]
        return [loft("copper", rings, 6, at=at, turn=turn)] + stamp("copper", at, turn, h - 0.0026)
    t = loaf((-0.036, 0, 0.006), (0, 3, 0)) + loaf((0.036, 0, -0.006), (0, -4, 0)) + loaf((0.002, 0.0405, 0), (0, 14, 0))
    return t


def band(mat, w, h, z, wide, thick=0.0022, r=0.004):
    """A strap round a stack `w` x `h` standing on the ground, at `z` along it."""
    o = loft(mat, [(-wide / 2, w + 2 * thick, h + 2 * thick, r), (wide / 2, w + 2 * thick, h + 2 * thick, r), (wide / 2, w, h, r), (-wide / 2, w, h, r)], 2, True)
    return put([o], (0, h / 2, z), (90, 0, 0))[0]


def plate():
    """Steel plates: four grey plates with cut corners, stacked a little out of true and strapped in orange; the top one is tread plate, drilled at its corners. Base at the origin, up +Y, 0.20 m wide, 0.27 m long and 0.05 m tall."""
    r, t = random.Random(3), []
    w, l, h = 0.200, 0.265, 0.0090
    for i in range(4):
        yaw, x, z = (r.uniform(-3.5, 3.5), r.uniform(-0.005, 0.005), r.uniform(-0.008, 0.008)) if i < 3 else (0, 0, 0)
        t.append(loft("scale" if i == 1 else "plate", [(0, w - 0.002, l - 0.002, 0.020), (0.0012, w, l, 0.021), (h - 0.0012, w, l, 0.021), (h, w - 0.002, l - 0.002, 0.020)], 1, at=(x, i * (h + 0.0022), z), turn=(0, yaw, 0)))
    top = 3 * (h + 0.0022) + h
    cut(t[-1:], [rod("dark", -0.01, 0.06, 0.0080, (sx * 0.078, top - 0.02, sz * 0.110), "y", sides=12) for sx in (-1, 1) for sz in (-1, 1)])
    for i in range(7):
        for k in range(10):
            x, z = (i - 3) * 0.0255, (k - 4.5) * 0.0255
            if abs(z) < 0.019 or (i in (0, 6) and k in (0, 1, 8, 9)) or (i in (1, 5) and k in (0, 9)):
                continue
            rib = lathe("sawn", [(-0.0005, 0.0125), (0.0016, 0.0112), (0.0030, 0.0070), (0.0030, 0)], axis="y", sides=8, squash=(1, 0.36), closed=False)
            t += put([rib], (x, top, z), (0, 45 if (i + k) % 2 else -45, 0))
    t.append(band("orange", w + 0.0110, top + 0.0005, 0, 0.024))
    t += [loft("steel", [(0, 0.036, 0.032, 0.003), (0.0055, 0.036, 0.032, 0.003), (0.0070, 0.033, 0.029, 0.003)], 2, at=(-0.045, top + 0.0022, 0))]
    return t


def steel():
    """Steel: three square billets with a channel and an I-beam on them, in blue mill scale worn bright at the corners, the mill's mark rolled into their sides, sawn ends with an orange grade mark, one strap orange and one dark. Base at the origin, up +Y, 0.14 m wide, 0.30 m long and 0.11 m tall."""
    r, t = random.Random(8), []
    w, l = 0.043, 0.300
    h = w + 0.0004

    def beam(x0, y0, b0, h0, web, flange):
        return [(x0 - b0 / 2, y0), (x0 + b0 / 2, y0), (x0 + b0 / 2, y0 + flange), (x0 + web / 2, y0 + flange * 1.35), (x0 + web / 2, y0 + h0 - flange * 1.35), (x0 + b0 / 2, y0 + h0 - flange),
                (x0 + b0 / 2, y0 + h0), (x0 - b0 / 2, y0 + h0), (x0 - b0 / 2, y0 + h0 - flange), (x0 - web / 2, y0 + h0 - flange * 1.35), (x0 - web / 2, y0 + flange * 1.35), (x0 - b0 / 2, y0 + flange)]

    def channel(x0, y0, b0, h0, k):
        return [(x0 - b0 / 2, y0), (x0 + b0 / 2, y0), (x0 + b0 / 2, y0 + h0), (x0 + b0 / 2 - k, y0 + h0), (x0 + b0 / 2 - k * 1.3, y0 + k), (x0 - b0 / 2 + k * 1.3, y0 + k), (x0 - b0 / 2 + k, y0 + h0), (x0 - b0 / 2, y0 + h0)]

    def bar(outline, end, off, long):
        """A rolled section along z, with bright ends; `end` is the same section a hair smaller."""
        o = [slab("scale", outline, long, bevel=0.0012, segments=1)] + [slab("saw", end, 0.0016, s * (long / 2 + 0.0004), bevel=0.0004) for s in (-1, 1)]
        return put(o, (0, 0, off), (0, 90, 0))
    for x in (-1, 0, 1):
        at, turn = (x * (w + 0.0010), h / 2, r.uniform(-0.010, 0.010)), (90, 0, 0)
        t.append(loft("scale", [(-l / 2, w - 0.002, w - 0.002, 0.004), (-l / 2 + 0.001, w, w, 0.005), (l / 2 - 0.001, w, w, 0.005), (l / 2, w - 0.002, w - 0.002, 0.004)], 2, at=at, turn=turn))
        for s in (-1, 1):
            t.append(loft("saw", [(s * (l / 2 - 0.001), w - 0.005, w - 0.005, 0.004), (s * (l / 2 + 0.0012), w - 0.005, w - 0.005, 0.004), (s * (l / 2 + 0.0018), w - 0.007, w - 0.007, 0.003)], 2, at=at, turn=turn))
            t.append(rod("orange", s * (l / 2 + 0.0010), s * (l / 2 + 0.0023), 0.0105, at, "z", 0.0003, 12))
    ux, ub, uh, ix, ib, ih = 0.039, 0.050, 0.040, -0.028, 0.066, 0.064
    t += bar(channel(ux, h, ub, uh, 0.0085), channel(ux, h + 0.0007, ub - 0.0014, uh - 0.0014, 0.0071), -0.006, 0.292)
    t += bar(beam(ix, h, ib, ih, 0.0090, 0.0095), beam(ix, h + 0.0007, ib - 0.0014, ih - 0.0014, 0.0076, 0.0081), 0.005, 0.300)
    # the mill's mark, rolled proud into the near sides: bars, a ring, bars
    for x, y, k, z0 in ((-1.5 * w - 0.0010, h * 0.50, 1.0, 0.010), (ix - 0.0045, h + ih * 0.50, 0.95, -0.006)):
        for z, long in ((-0.040, 0.0190), (-0.031, 0.0190), (0.026, 0.0190), (0.035, 0.0190), (0.044, 0.0110)):
            t.append(box("sawn", (0.0022, long * k, 0.0040), (x, y, z0 + z * k), 0))
        t.append(lathe("sawn", [(-0.0011, 0.0115 * k), (0.0011, 0.0110 * k), (0.0011, 0.0070 * k), (-0.0011, 0.0065 * k)], (x, y, z0 - 0.002), "x", 18))
    g = 0.0022
    for mat, z in (("orange", -0.088), ("graphite", 0.092)):
        a = 1.5 * w + 0.0014                                # round the stack: up the side, over the beam, over the channel
        line = [(-a, 0.001), (-a, h), (ix - ib / 2, h + ih), (ix + ib / 2, h + ih), (ux - ub / 2 + 0.010, h + uh), (ux + ub / 2, h + uh), (a, h), (a, 0.001)]
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            m, d = ((x0 + x1) / 2, (y0 + y1) / 2), math.hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / d, (x1 - x0) / d
            t.append(box(mat, (d + g, g, 0.018), (m[0] + nx * g / 2, m[1] + ny * g / 2, z), 0, (0, 0, math.degrees(math.atan2(y1 - y0, x1 - x0)))))
        t.append(box("steel", (0.026, 0.0065, 0.024), (ix, h + ih + 0.0042, z), 0.0014))
    return t


def pane_paint():
    """Clear glass keeps its own see-through surface; the kit's bake leaves a material of this name alone."""
    m = bpy.data.materials.new("lens")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.42, 0.68, 0.66, 1)
    p.inputs["Roughness"].default_value, p.inputs["Alpha"].default_value = 0.05, 0.34
    return m


def glass():
    """Glass: four clear panes with polished green edges standing in a graphite carrying rack, held by an orange clamp bar. Base at the origin, up +Y, 0.28 m wide and 0.21 m tall."""
    clear, t = pane_paint(), []
    w, h, d = 0.235, 0.165, 0.0050
    for i in range(4):
        z, k = -0.030 + i * 0.020, i * 0.010
        pane = box("dark", (w - 0.004, h - 0.004, d * 0.8), (0, h / 2, 0), 0)
        pane.data.materials[0] = clear
        e = 0.0034
        rim = [box("edge", (w, e, d), (0, h - e / 2, 0), 0.0010), box("edge", (w, e, d), (0, e / 2, 0), 0.0010),
               box("edge", (e, h - 2 * e, d), (-w / 2 + e / 2, h / 2, 0), 0.0010), box("edge", (e, h - 2 * e, d), (w / 2 - e / 2, h / 2, 0), 0.0010)]
        t += put([pane] + rim, (k - 0.015, 0.024, z), (-7, 0, 0))
    for x in (-0.085, 0.085):                                   # the rack: two feet with a comb, two rails, two back posts
        foot = [box("graphite", (0.026, 0.026, 0.150), (x, 0.015, 0.004), 0.0030)]
        cut(foot, [box("dark", (0.05, 0.030, 0.0072), (x, 0.036, -0.030 + i * 0.020), 0.0004, (-7, 0, 0)) for i in range(4)])
        t += foot + [box("rubber", (0.032, 0.007, 0.028), (x, 0.0035, z), 0.0020) for z in (-0.050, 0.060)]
        t += [box("graphite", (0.016, 0.125, 0.0090), (x, 0.082, 0.0660), 0.0020, (-7, 0, 0))]
    t += [box("enamel", (0.205, 0.014, 0.012), (0, 0.016, z), 0.0024) for z in (-0.060, 0.068)]
    t += [box("enamel", (0.205, 0.016, 0.010), (0, 0.140, 0.0730), 0.0024, (-7, 0, 0))]
    # the clamp over the top edge
    t += [box("orange", (0.030, 0.0085, 0.104), (0.045, 0.1945, 0.0280), 0.0022), box("orange", (0.030, 0.030, 0.0075), (0.045, 0.1835, -0.0235), 0.0020),
          box("orange", (0.030, 0.052, 0.0075), (0.045, 0.1720, 0.0800), 0.0020), rod("steel", 0, 0.012, 0.0070, (0.045, 0.1985, 0.0280), "y", 0.0012, 6)]
    return t


def polymer():
    """Polymer: a square graphite tub heaped with milky honey pellets, an enamel plate on its face, a wire handle and an orange grip. Base at the origin, up +Y, 0.20 m wide and 0.20 m tall."""
    r = random.Random(5)
    t = [loft("graphite", [(0, 0.128, 0.128, 0.022), (0.003, 0.134, 0.134, 0.024), (0.104, 0.160, 0.160, 0.028), (0.106, 0.172, 0.172, 0.032), (0.117, 0.174, 0.174, 0.032), (0.119, 0.170, 0.170, 0.030),
                           (0.119, 0.154, 0.154, 0.026), (0.085, 0.146, 0.146, 0.024)], 3),
         loft("graphite", [(0.026, 0.1420, 0.1420, 0.025), (0.028, 0.1450, 0.1450, 0.026), (0.033, 0.1464, 0.1464, 0.026), (0.035, 0.1440, 0.1440, 0.026)], 3)]
    for s, turn in ((-1, (0, 0, 0)), (1, (0, 90, 0))):          # plates on the two sides that are seen
        p = [box("enamel", (0.082, 0.046, 0.0040), (0, 0.068, -0.0772), 0.0014, (-7, 0, 0)), box("dark", (0.050, 0.0055, 0.0020), (-0.008, 0.077, -0.0803), 0, (-7, 0, 0)),
             box("dark", (0.034, 0.0040, 0.0020), (-0.016, 0.066, -0.0790), 0, (-7, 0, 0)), box("dark", (0.034, 0.0040, 0.0020), (-0.016, 0.058, -0.0780), 0, (-7, 0, 0))]
        p += [rod("steel", 0, -0.0022, 0.0030, (x, y, -0.0790 - (y - 0.068) * 0.12), "z", 0.0006, 6) for x in (-0.036, 0.036) for y in (0.050, 0.086)]
        t += put(p, turn=turn)

    def heap(u, v):
        a = 2 * math.pi * u
        k = (abs(math.cos(a)) ** 5 + abs(math.sin(a)) ** 5) ** -0.2
        return 0.0755 * v * k * math.cos(a), 0.106 + 0.030 * (1 - v ** 2) + 0.004 * noise.noise(Vector((v * 3 * math.cos(a), v * 3 * math.sin(a), 2))), 0.0755 * v * k * math.sin(a)
    t.append(skin("amber", heap, 20, 4, None, True))
    n = 56
    for i in range(n):                      # a sunflower's order: every part of the heap is covered, no two on one spot
        x, y, z = heap(i * 0.381966 % 1, ((i + 0.5) / n) ** 0.5 * 0.97)
        t += put([lathe("pellet", [(-0.0066, 0), (-0.0060, 0.0080), (0.0060, 0.0080), (0.0066, 0)], axis="y", sides=6, closed=False)],
                 (x, y + r.uniform(0.001, 0.004), z), (r.uniform(0, 90), r.uniform(0, 180), r.uniform(0, 90)))
    # the handle, folded back
    arc = [(0.090 * math.cos(math.pi * k / 10), 0.108 + 0.088 * math.sin(math.pi * k / 10) ** 0.8, 0.050 * math.sin(math.pi * k / 10)) for k in range(11)]
    t.append(wire("steel", arc, 0.0030))
    t.append(put([rod("orange", -0.028, 0.028, 0.0085, (0, 0, 0), "x", 0.0022, 12)], (0, 0.196, 0.050))[0])
    t += [rod("steel", 0.080 * s, 0.094 * s, 0.0075, (0, 0.108, 0), "x", 0.0012, 10) for s in (-1, 1)]
    return t


def powder():
    """Cell powder: a squat sealed canister, enamel with a hazard band and a cyan charge gauge, its graphite lid held by a clamp ring with an orange lever. Base at the origin, up +Y, 0.19 m wide and 0.19 m tall."""
    s = 28
    t = [lathe("graphite", [(0, 0), (0, 0.070), (0.003, 0.074), (0.016, 0.074), (0.019, 0.071)], axis="y", sides=s, closed=False),
         lathe("enamel", [(0.017, 0.066), (0.018, 0.070), (0.034, 0.070), (0.037, 0.0735), (0.043, 0.0735), (0.046, 0.070), (0.092, 0.070), (0.095, 0.0735), (0.101, 0.0735), (0.104, 0.070), (0.116, 0.070), (0.117, 0.066)], axis="y", sides=s, closed=False),
         lathe("label", [(0.050, 0.0700), (0.0502, 0.0708), (0.0878, 0.0708), (0.088, 0.0700)], axis="y", sides=s, closed=False),
         lathe("steel", [(0.112, 0.0705), (0.113, 0.0765), (0.123, 0.0765), (0.124, 0.0705)], axis="y", sides=s),
         lathe("graphite", [(0.120, 0.0730), (0.126, 0.0730), (0.131, 0.0690), (0.131, 0.0600), (0.127, 0.0560), (0.127, 0.0340), (0.133, 0.0300), (0.136, 0.0260), (0.136, 0)], axis="y", sides=s, closed=False)]
    for k in range(6):
        a = math.pi / 3 * (k + 0.5)
        t.append(rod("steel", 0.129, 0.1335, 0.0042, (0.0645 * math.cos(a), 0, 0.0645 * math.sin(a)), "y", 0.0008, 6))
    # carrying handle
    t.append(wire("graphite", [(-0.026, 0.130, 0), (-0.026, 0.150, 0), (-0.020, 0.160, 0), (0.020, 0.160, 0), (0.026, 0.150, 0), (0.026, 0.130, 0)], 0.0050, 8))
    t.append(rod("rubber", -0.017, 0.017, 0.0078, (0, 0.160, 0), "x", 0.0018, 12))
    # what faces the eye: the gauge on -Z -X, the lever beside it
    g = [box("graphite", (0.034, 0.060, 0.016), (0, 0.069, -0.0690), 0.0035), box("dark", (0.017, 0.043, 0.004), (0, 0.069, -0.0762), 0.0012)]
    g += [box("cyan", (0.0125, 0.0070, 0.0030), (0, 0.0540 + 0.0100 * i, -0.0775), 0.0008) for i in range(3)] + [box("enamel", (0.0125, 0.0070, 0.0022), (0, 0.0840, -0.0775), 0.0008)]
    t += put(g, turn=(0, 28, 0))
    l = [box("steel", (0.020, 0.020, 0.012), (0, 0.118, -0.0790), 0.0024), box("orange", (0.0150, 0.0600, 0.0065), (0, 0.0930, -0.0865), 0.0022, (4, 0, 0)), rod("steel", -0.012, 0.012, 0.0036, (0, 0.118, -0.0850), "x", 0.0008, 8)]
    return t + put(l, turn=(0, 82, 0))


def coolant():
    """Coolant: a tall enamel pressure bottle with a blue sight glass, a gauge, a guard ring over the valve and an orange handwheel. Base at the origin, up +Y, 0.12 m wide and 0.29 m tall."""
    s, r = 24, 0.050
    dome = [(0.176 + 0.034 * math.sin(a), 0.014 + (r - 0.014) * math.cos(a)) for a in (math.pi / 2 * k / 5 for k in range(6))]
    t = [lathe("rubber", [(0, 0), (0, 0.050), (0.003, 0.054), (0.018, 0.054), (0.021, 0.050), (0.021, 0)], axis="y", sides=s, closed=False),
         lathe("enamel", [(0.018, 0.040), (0.018, r)] + dome + [(0.212, 0)], axis="y", sides=s, closed=False),
         lathe("graphite", [(0.150, r - 0.001), (0.151, r + 0.0024), (0.163, r + 0.0024), (0.164, r - 0.001)], axis="y", sides=s),
         lathe("graphite", [(0.036, r - 0.001), (0.037, r + 0.0024), (0.045, r + 0.0024), (0.046, r - 0.001)], axis="y", sides=s),
         lathe("graphite", [(0.202, 0.024), (0.212, 0.024), (0.215, 0.021), (0.215, 0)], axis="y", sides=20, closed=False),
         lathe("steel", [(0.214, 0.0115), (0.244, 0.0115), (0.247, 0.0090), (0.262, 0.0055), (0.270, 0.0055), (0.270, 0)], axis="y", sides=12, closed=False),
         rod("steel", 0, -0.028, 0.0080, (0, 0.231, 0), "z", 0.0010, 10), rod("dark", -0.0270, -0.0288, 0.0052, (0, 0.231, 0), "z", 0.0002, 10)]
    # handwheel
    t.append(lathe("orange", [(0.2600, 0.0270), (0.2630, 0.0300), (0.2670, 0.0300), (0.2700, 0.0270), (0.2680, 0.0225), (0.2620, 0.0225)], axis="y", sides=18))
    t += [box("orange", (0.0480, 0.0045, 0.0070), (0, 0.2650, 0), 0.0009, (0, 25 + 60 * k, 0)) for k in range(3)] + [rod("steel", 0.266, 0.273, 0.0068, (0, 0, 0), "y", 0.0012, 6)]
    # guard: three posts and a ring
    t.append(lathe("graphite", [(0.2440, 0.0440), (0.2460, 0.0468), (0.2520, 0.0468), (0.2540, 0.0440), (0.2520, 0.0405), (0.2460, 0.0405)], axis="y", sides=20))
    for k in range(3):
        t += put([box("graphite", (0.0130, 0.062, 0.0060), (0, 0.2190, -0.0428), 0.0011)], turn=(0, 100 + 120 * k, 0))
    # sight glass toward the eye
    g = [box("graphite", (0.034, 0.092, 0.014), (0, 0.098, -0.0475), 0.0050)]
    cut(g, [box("dark", (0.0215, 0.076, 0.010), (0, 0.098, -0.0545), 0.0040)])
    g += [box("fluid", (0.0215, 0.056, 0.0044), (0, 0.0880, -0.0508), 0.0012)]
    g += [box("enamel", (0.0110, 0.0018, 0.0012), (-0.004, 0.074 + 0.013 * i, -0.0532), 0) for i in range(3)]
    t += put(g, turn=(0, 30, 0))
    # pressure gauge on the outlet's other side
    d = [rod("graphite", 0.0, -0.0110, 0.0165, (0, 0, 0), "z", 0.0016, 20), rod("enamel", -0.0108, -0.0114, 0.0132, (0, 0, 0), "z", 0.0002, 20), box("orange", (0.0022, 0.0110, 0.0010), (0.0020, 0.0030, -0.0118), 0.0002, (0, 0, -35))]
    t += put(d, (-0.024, 0.231, -0.004), (0, 62, 0)) + [rod("steel", 0, -0.024, 0.0045, (0, 0.231, 0), "x", 0.0008, 8)]
    return t


def sorted_parts():
    """Sorted parts: a small open tray of four bins, gears in one, a row of hex bolts in the next, a ball bearing and two springs behind, a label and an orange pull on its front. Base at the origin, up +Y, 0.20 m wide, 0.27 m long and 0.06 m tall."""
    w, l, h = 0.190, 0.260, 0.036
    t = [loft("graphite", [(0, w - 0.012, l - 0.012, 0.010), (0.002, w - 0.008, l - 0.008, 0.012), (h - 0.007, w - 0.002, l - 0.002, 0.014), (h - 0.006, w + 0.006, l + 0.006, 0.016), (h, w + 0.006, l + 0.006, 0.016), (h, w - 0.006, l - 0.006, 0.012),
                           (0.014, w - 0.012, l - 0.012, 0.008)], 3)]
    t += [box("enamel", (w - 0.013, 0.002, l - 0.013), (0, 0.0145, 0), 0), box("graphite", (0.0045, 0.022, l - 0.012), (0.004, 0.024, 0), 0.0010), box("graphite", (w - 0.012, 0.022, 0.0045), (0, 0.024, 0.006), 0.0010)]
    r = random.Random(21)
    f = 0.0155                                                  # the bins' floor
    t += [gear("bright", 0.040, 12, 0.012, 0.012, (-0.045, f, -0.083)), gear("copper", 0.027, 9, 0.011, 0.008, (-0.052, f + 0.0125, -0.036), (-16, 10, 4))]
    for i in range(4):                                          # laid in a row, heads to one side
        t += bolt("steel" if i % 2 else "bright", (0.018, f + 0.0100, -0.110 + 0.0235 * i), (0, r.uniform(-5, 5), -90), 0.046, 0.0074)
    race = [(0, 0.0385), (0.016, 0.0385), (0.016, 0.0310), (0.0120, 0.0290), (0.0120, 0.0230), (0.016, 0.0210), (0.016, 0.0145), (0, 0.0145)]
    t += put([lathe("bright", race, axis="y", sides=28)], (0.049, f, 0.066))
    for i in range(8):                                          # its balls
        a = math.pi / 4 * i
        t.append(rod("copper", 0.0105, 0.0150, 0.0048, (0.049 + 0.0260 * math.cos(a), f, 0.066 + 0.0260 * math.sin(a)), "y", 0.0016, 6))
    for z in (0.044, 0.092):
        t.append(spring("steel", 0.0175, 0.068, 3.5, 0.0036, (-0.080, f + 0.0205, z), (0, r.uniform(-6, 6), -90), 12))
    t += [box("enamel", (0.0030, 0.019, 0.074), (-0.0930, 0.0160, -0.050), 0.0010), box("dark", (0.0020, 0.0042, 0.046), (-0.0943, 0.0200, -0.056), 0), box("dark", (0.0020, 0.0032, 0.030), (-0.0943, 0.0125, -0.064), 0),
          box("orange", (0.0160, 0.0070, 0.072), (-0.1010, 0.0220, 0.056), 0.0026), box("orange", (0.0100, 0.0120, 0.0080), (-0.0955, 0.0190, 0.026), 0), box("orange", (0.0100, 0.0120, 0.0080), (-0.0955, 0.0190, 0.086), 0)]
    return t


ITEMS = {k: ready(f) for k, f in {
    "mat.ore.iron": ore_iron, "mat.ore.copper": ore_copper, "mat.crystal": crystal, "mat.carbon": carbon, "mat.silica": silica, "mat.sulfur": sulfur,
    "mat.resin": resin, "mat.ice": ice_, "mat.hide": hide, "mat.scrap": scrap,
    "mat.parts": sorted_parts, "mat.leather": leather, "mat.ingot.iron": ingot_iron, "mat.ingot.copper": ingot_copper, "mat.plate.steel": plate,
    "mat.steel": steel, "mat.glass": glass, "mat.polymer": polymer, "mat.powder": powder, "mat.coolant": coolant}.items()}

# the icons look down 28 degrees, but further into the open tray and onto the flat hide
VIEWS = dict.fromkeys(ITEMS, "38 28") | {"mat.parts": "38 42", "mat.hide": "38 58"}

if __name__ == "__main__":
    build(ITEMS, __file__, 512, views=VIEWS)
