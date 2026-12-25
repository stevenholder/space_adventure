"""The driver's controls of the buggies and utility rovers: a steering wheel
that turns and an instrument pod (`vehicle.cockpit.v1`).

    blender --background --factory-startup --python art/tools/bpy/cockpit.py -- <out.glb> [preview.png]

One module fits every seat, because it is measured from the driver's EYE: the
origin is the eye, and the client hangs it on a vehicle's `cockpit` mount.
Nodes: `pod` (fixed), `steer` (origin at the hub, turns about its own Z, the
axis toward the driver) with the empties `grip` and `fore` where the right and
left hand hold the rim, and `screen` (one quad, UV 0..1, the client draws on
it). Material `accent` is recoloured per make.
Here +X is right, +Y ahead, +Z up; the export turns that into glTF's -Z ahead.
"""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HUB = Vector((0, 0.48, -0.265))     # from the eye
TILT = math.radians(24)             # the wheel's top leans away from the driver
RIM, TUBE = 0.172, 0.0135
SCREEN = Vector((0, 0.665, -0.222))
SCREEN_TILT = math.radians(20)      # square to the line from the eye
SCREEN_W, SCREEN_H = 0.262, 0.112

args = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, rgb, rough, metal=0.0, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if glow:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


LEATHER = material("leather", (0.035, 0.036, 0.040), 0.72)
PLASTIC = material("plastic", (0.060, 0.064, 0.072), 0.58)
TRIM = material("trim", (0.16, 0.17, 0.185), 0.42, 0.35)
METAL = material("metal", (0.46, 0.48, 0.50), 0.34, 0.85)
ACCENT = material("accent", (0.90, 0.30, 0.03), 0.45)
DARK = material("screen", (0.004, 0.006, 0.010), 0.25)


class Part:
    """Meshes gathered into one object, in the frame `at`."""

    def __init__(self, name, at=Matrix.Identity(4)):
        self.name, self.at, self.bm, self.mats = name, at, bmesh.new(), []

    def slot(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def add(self, bm, m, at=Matrix.Identity(4), smooth=True):
        bm.transform(at)
        me = bpy.data.meshes.new("t")
        bm.to_mesh(me)
        bm.free()
        n = len(self.bm.faces)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self.bm.faces.ensure_lookup_table()
        k = self.slot(m)
        for f in self.bm.faces[n:]:
            f.material_index, f.smooth = k, smooth

    def box(self, size, m, at=Matrix.Identity(4), bevel=0.004, seg=2, taper=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            if taper and v.co.y > 0:
                v.co.x *= taper[0]
                v.co.z *= taper[1]
            v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        if bevel:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=0.6, affect="EDGES")
        self.add(bm, m, at)

    def rod(self, a, b, r0, r1, m, n=14, bevel=0.0):
        a, b = Vector(a), Vector(b)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r0, radius2=r1, depth=(b - a).length)
        if bevel:
            rims = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
            bmesh.ops.bevel(bm, geom=rims, offset=bevel, segments=2, profile=0.6, affect="EDGES")
        self.add(bm, m, Matrix.Translation((a + b) / 2) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4())

    def sweep(self, path, radii, m, n=10, closed=False, normal=Vector((0, 0, 1))):
        """A tube along `path`; `radii` is (across, along normal) at each point."""
        bm, rings, k = bmesh.new(), [], len(path)
        for i, p in enumerate(path):
            q = path[(i + 1) % k] if closed or i + 1 < k else p
            o = path[i - 1] if closed or i else p
            t = (q - o).normalized()
            out = t.cross(normal).normalized()
            rings.append([bm.verts.new(p + out * math.cos(a) * radii[i][0] + normal * math.sin(a) * radii[i][1])
                          for a in (2 * math.pi * j / n for j in range(n))])
        for i in range(k if closed else k - 1):
            a, b = rings[i], rings[(i + 1) % k]
            for j in range(n):
                bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
        if not closed:
            bm.faces.new(rings[0])
            bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        self.add(bm, m)

    def done(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        for m in self.mats:
            me.materials.append(m)
        me.set_sharp_from_angle(angle=math.radians(42))
        o = bpy.data.objects.new(self.name, me)
        o.matrix_world = self.at
        bpy.context.collection.objects.link(o)
        return o


def T(x, y, z):
    return Matrix.Translation((x, y, z))


# ---- the wheel, in its own plane: X right, Y up the wheel, Z to the driver ----
# Blender X/Y/Z here become glTF X/Z/-Y, so the wheel is authored in a frame
# whose +Z(blender) is the driver-ward axis, then exported with `steer` turned.
wheel = Part("steer")


def rim_at(a):
    """The rim, 0 = right, counter-clockwise; a little flat along the bottom."""
    x, y = math.cos(a) * RIM, math.sin(a) * RIM
    return Vector((x, max(y, -RIM * 0.86), 0))


N = 48
path, rad = [], []
for i in range(N):
    a = 2 * math.pi * i / N
    side = min(abs(math.remainder(a, 2 * math.pi)), abs(math.remainder(a - math.pi, 2 * math.pi)))
    fat = 1.16 if side < math.radians(26) else 1.0      # the moulded grips at 9 and 3
    path.append(rim_at(a))
    rad.append((TUBE * fat, TUBE * fat * 0.92))
wheel.sweep(path, rad, LEATHER, n=10, closed=True)
for base in (0, math.pi):                                # accent bands at the ends of the grips
    for s in (-1, 1):
        c = [rim_at(base + s * math.radians(d)) for d in (28.5, 30, 31.5)]
        wheel.sweep(c, [(TUBE * 1.17, TUBE * 1.10)] * 3, ACCENT, n=10)
top = [rim_at(math.radians(d)) for d in (87, 90, 93)]    # and the straight-ahead mark
wheel.sweep(top, [(TUBE * 1.07, TUBE * 1.02)] * 3, ACCENT, n=10)
for deg, w in ((0, 0.036), (180, 0.036), (270, 0.030)):  # spokes, dished to the hub
    d = Vector((math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0))
    end = RIM * (0.86 if deg == 270 else 1) - 0.004
    pts = [d * 0.030 + Vector((0, 0, -0.012)), d * 0.085 + Vector((0, 0, -0.012)), d * end]
    wheel.sweep(pts, [(w * 0.55, 0.0055), (w * 0.42, 0.0050), (w * 0.30, 0.0055)], METAL, n=8)
wheel.rod((0, 0, -0.034), (0, 0, 0.004), 0.050, 0.046, PLASTIC, n=28, bevel=0.005)
wheel.rod((0, 0, 0.002), (0, 0, 0.0065), 0.034, 0.033, ACCENT, n=28)
wheel.rod((0, 0, 0.004), (0, 0, 0.0105), 0.029, 0.026, TRIM, n=28, bevel=0.002)
for sx in (-1, 1):                                       # a pod of thumb buttons on each spoke
    wheel.box((0.040, 0.030, 0.012), PLASTIC, T(sx * 0.082, 0, 0.000), 0.004)
    for bx, mat in ((-0.009, TRIM), (0.009, ACCENT if sx > 0 else TRIM)):
        wheel.rod((sx * 0.082 + bx, 0, 0.004), (sx * 0.082 + bx, 0, 0.0095), 0.0062, 0.0055, mat, n=12)

# Blender frame of the wheel: X right, Y up-the-wheel, Z toward the driver.
z = Vector((0, -math.cos(TILT), math.sin(TILT)))
y = Vector((0, math.sin(TILT), math.cos(TILT)))
F = Matrix((Vector((1, 0, 0)), y, z)).transposed().to_4x4()
# The exporter maps an object's own (x, y, z) to (x, z, -y): so that glTF's
# local Z is the axis and its Y is up the wheel, the mesh is turned back by it.
CONV = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
wheel.bm.transform(CONV)
steer = wheel.done()
steer.matrix_world = Matrix.Translation(HUB) @ F @ CONV.inverted()
for name, sx in (("grip", 1), ("fore", -1)):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.parent = steer
    e.location = CONV @ Vector((sx * RIM, 0, 0))

# ---- the pod: housing, hood, bezel, switches, column --------------------------
S = Matrix.Translation(SCREEN) @ Matrix.Rotation(-SCREEN_TILT, 4, "X")   # Y ahead through the screen, Z up it
pod = Part("pod")
W, H = SCREEN_W, SCREEN_H
pod.box((W + 0.085, 0.080, H + 0.050), PLASTIC, S @ T(0, 0.050, -0.002), 0.016, 3, (0.82, 0.72))
for z_, h_ in ((H / 2 + 0.008, 0.016), (-H / 2 - 0.008, 0.016)):         # the bezel, proud of the glass
    pod.box((W + 0.034, 0.016, h_), TRIM, S @ T(0, 0.004, z_), 0.004)
for x_ in (-W / 2 - 0.009, W / 2 + 0.009):
    pod.box((0.018, 0.016, H + 0.004), TRIM, S @ T(x_, 0.004, 0), 0.004)
hood = [Vector((x_ * (W / 2 + 0.040), 0, H / 2 + 0.030 - 0.020 * abs(x_) ** 2.4)) for x_ in (-1, -0.85, -0.6, -0.3, 0, 0.3, 0.6, 0.85, 1)]
bm = bmesh.new()                                                         # the hood: a shell that shades the glass
rows = []
for y_, dz, k in ((-0.052, 0.002, 1.0), (-0.052, -0.007, 1.0), (0.075, -0.022, 0.9), (0.075, -0.004, 0.9)):
    rows.append([bm.verts.new((p.x * k, y_, p.z + dz)) for p in hood])
for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
    for i in range(len(hood) - 1):
        bm.faces.new((rows[a][i], rows[a][i + 1], rows[b][i + 1], rows[b][i]))
for i in (0, -1):
    bm.faces.new([r[i] for r in rows])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
pod.add(bm, PLASTIC, S.copy())
pod.sweep([p + Vector((0, -0.053, -0.0025)) for p in hood], [(0.0030, 0.0042)] * len(hood), ACCENT, n=6, normal=Vector((0, 1, 0)))
pod.bm.verts.ensure_lookup_table()
n_ = len(hood) * 6
for v in pod.bm.verts[-n_:]:
    v.co = S @ v.co
for sx in (-1, 1):                                                       # cheeks: two switches and a lamp each side
    C = S @ T(sx * (W / 2 + 0.054), 0.016, -0.004)
    pod.box((0.060, 0.050, H + 0.020), PLASTIC, C, 0.010, 3, (0.9, 0.9))
    for i, zz in enumerate((0.034, 0.004)):
        pod.box((0.034, 0.010, 0.022), TRIM, C @ T(0, -0.026, zz), 0.003)
        pod.box((0.018, 0.014, 0.012), METAL, C @ T(0, -0.032, zz) @ Matrix.Rotation(math.radians(18 if i else -18), 4, "X"), 0.002)
    pod.rod(C @ Vector((0, -0.022, -0.032)), C @ Vector((0, -0.036, -0.032)), 0.013, 0.011, METAL, 16, 0.002)
    pod.rod(C @ Vector((0, -0.034, -0.032)), C @ Vector((0, -0.038, -0.032)), 0.0075, 0.007, ACCENT, 14)
for sx in (-1, 1):
    for sz in (-1, 1):                                                   # bezel screws
        p = Vector((sx * (W / 2 + 0.009), -0.004, sz * (H / 2 + 0.008)))
        pod.rod(S @ p, S @ (p + Vector((0, -0.003, 0))), 0.0042, 0.0036, METAL, 8)
back = -z                                                                # the column, from the hub on into the dash
pod.rod(HUB + back * 0.030, HUB + back * 0.095, 0.036, 0.044, PLASTIC, 20, 0.004)
pod.rod(HUB + back * 0.090, HUB + back * 0.46, 0.030, 0.034, TRIM, 16)
pod.box((0.105, 0.075, 0.075), PLASTIC, Matrix.Translation(HUB + back * 0.125) @ Matrix.Rotation(-TILT, 4, "X"), 0.012, 3)
for sx in (-1, 1):                                                       # stalks
    a = HUB + back * 0.075 + Vector((sx * 0.036, 0, 0.004))
    b = a + Vector((sx * 0.085, -0.004, 0.018))
    pod.rod(a, b, 0.0050, 0.0042, METAL, 8)
    pod.rod(b, b + (b - a).normalized() * 0.030, 0.0080, 0.0070, LEATHER, 10, 0.002)
pod.box((0.120, 0.050, 0.200), PLASTIC, Matrix.Translation(SCREEN + Vector((0, 0.105, -0.120))) @ Matrix.Rotation(math.radians(24), 4, "X"), 0.012, 3)
pod.done()

glass = Part("screen")
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
q = [bm.verts.new((sx * W / 2, 0, sz * H / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
f = bm.faces.new(q)
for l, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    l[uv].uv = c
glass.bm.loops.layers.uv.new("UVMap")
glass.add(bm, DARK, smooth=False)
glass.done().matrix_world = S

tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print("cockpit tris", tris)
bpy.ops.export_scene.gltf(filepath=args[0], export_format="GLB", export_yup=True, export_animations=False, export_extras=False)

if len(args) > 1:
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.sensor_fit, cam.data.angle, cam.data.clip_start = "VERTICAL", math.radians(60), 0.02
    cam.rotation_euler = (math.radians(90 - 17), 0, 0)
    sc.camera = cam
    for loc, e in (((-1.5, -1, 2), 60), ((1.5, -0.6, 1), 25)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.location = e, 1.5, loc
        l.rotation_euler = (Vector((0, 0.5, -0.25)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(l)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.42, 0.5, 1)
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = args[1]
    bpy.ops.render.render(write_still=True)
