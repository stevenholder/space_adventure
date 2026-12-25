"""The undersuits (GDD "Undersuits"): ten patterns of one garment.

    JOBS=3 art/tools/undersuits.sh            # all of it: bodies, items, icons, manifest rows

An item's model is the suit folded in a pile. Its three materials are the
pattern: "undersuit" (a tile of TILE metres of cloth), "undersuit_trim"
(collar, cuffs, piping) and "undersuit_sock". The client puts the same on the worn
garment (undersuit_body.py), so a new pattern is a row of SUITS, an item row
and a run of the script.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

TILE = 0.5
N = 1024
CELLS = 64      # squares of a digital camouflage along a tile: 8 mm
HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(os.path.dirname(HERE))

# id: (pattern, its colours, trim, roughness, description)
SUITS = {
    "standard": ("hex", ["#5f6469", "#565b60"], "#2b2e32", 0.82, "mid grey knit with a faint honeycomb"),
    "camo.grey": ("digital", ["#7f8387", "#5b5f64", "#a6a9ab", "#33363a"], "#26292d", 0.85, "four greys in squares"),
    "camo.compact": ("digital", ["#161e2c", "#2a3546", "#434f61", "#0a0d13"], "#2458b8", 0.88, "the Compact's field colours in squares: dark navy, slate and near-black, cobalt trim"),
    "camo.league": ("digital", ["#33211b", "#482e25", "#242120", "#0f0d0d"], "#bc442b", 0.88, "the League's field colours in squares: rust brown and charcoal, vermilion trim"),
    "camo.assembly": ("digital", ["#16251d", "#283b2f", "#40523f", "#090d0b"], "#17664f", 0.88, "the Assembly's field colours in squares: deep forest green and near-black, jade trim"),
    "camo.dune": ("digital", ["#b39a70", "#8d744d", "#d6c6a2", "#5a4933"], "#4a3c2a", 0.88, "sand and dust in squares"),
    "tiger": ("tiger", ["#5e7041", "#8a9160", "#36452b", "#171b14"], "#1a1f16", 0.86, "dark stripes on jungle green"),
    "carbon": ("carbon", ["#2b2e33", "#17191c"], "#0d0e10", 0.48, "black cells of ribbed fibre"),
    "flight": ("ribs", ["#2a3956", "#1c273d"], "#c8591c", 0.78, "pilot navy in padded ribs, orange piping"),
    "thermal": ("quilt", ["#cfcbbf", "#b5b0a2", "#c8591c"], "#4a4d50", 0.88, "quilted off-white with orange stitching"),
}


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def noise(rng, n, cells):
    """Tileable, smooth, 0..1."""
    g = rng.random((cells, cells))
    x = np.arange(n) * cells / n
    i, f = x.astype(int), x % 1
    f = f * f * (3 - 2 * f)
    a, b = i % cells, (i + 1) % cells
    r = g[a] * (1 - f)[:, None] + g[b] * f[:, None]
    return r[:, a] * (1 - f) + r[:, b] * f


def pattern(kind, cols, seed):
    """(colour n*n*3, height n*n) of one tile, without the knit."""
    rng = np.random.default_rng(seed)
    c = [rgb(x) for x in cols]
    y, x = np.mgrid[0:N, 0:N] / N
    h = np.full((N, N), 0.5)
    if kind == "digital":
        def patch(big, share):
            # blots of a hand's breadth, their edges broken up into squares
            k = 0.60 * noise(rng, CELLS, big) + 0.24 * noise(rng, CELLS, big * 3) + 0.16 * rng.random((CELLS, CELLS))
            return k > np.quantile(k, 1 - share)
        out = np.zeros((CELLS, CELLS, 3)) + c[0]
        for col, big, share in ((c[1], 6, 0.36), (c[2], 7, 0.20), (c[3], 8, 0.15)):
            out[patch(big, share)] = col
        img = np.kron(out, np.ones((N // CELLS, N // CELLS, 1)))
    elif kind == "tiger":
        warp = (noise(rng, N, 5) - 0.5) * 0.16 + (noise(rng, N, 13) - 0.5) * 0.04
        width = noise(rng, N, 6)
        img = np.zeros((N, N, 3)) + c[0]
        img[np.sin(2 * np.pi * (y * 5 + 3 * warp + 0.3)) + 1.2 * (width - 0.5) > 0.55] = c[1]
        img[np.sin(2 * np.pi * (y * 7 + 5 * warp)) + 1.6 * (width - 0.5) > 0.50] = c[2]
        img[np.sin(2 * np.pi * (y * 7 + 5 * warp + 0.08)) + 2.0 * (width - 0.5) > 0.86] = c[3]
    elif kind in ("hex", "carbon"):
        nx, ny = (20, 24) if kind == "hex" else (32, 36)
        u, v = x * nx, y * ny
        best, cell = np.full((N, N), 9.0), np.zeros((N, N))
        for k in (0, 1):                                # a honeycomb is two grids of centres
            du = (u - k / 2 + 0.5) % 1 - 0.5
            dv = ((v - k) / 2 + 0.5) % 1 * 2 - 1
            d = np.maximum(np.abs(du), 0.5 * np.abs(du) + 0.75 * np.abs(dv))        # 0.5 on a cell's border
            at = (np.floor(u - k / 2 + 0.5) + 2 * np.floor((v - k) / 2 + 0.5) + k) % 3
            best, cell = np.minimum(best, d), np.where(d < best, at, cell)
        edge = np.clip(1 - (0.5 - best) / (0.055 if kind == "hex" else 0.08), 0, 1)
        if kind == "hex":
            img = c[0] * (1 - edge[..., None]) + c[1] * edge[..., None]
            img = img * (1 + 0.035 * (cell - 1))[..., None]
            h = 0.62 - 0.14 * edge
        else:
            rib = np.where(cell == 0, np.sin(2 * np.pi * x * 180), np.where(cell == 1, np.sin(2 * np.pi * y * 180), np.sin(2 * np.pi * (x + y) * 128)))
            img = c[0] * (1 + 0.35 * rib * (1 - edge) + 0.10 * (cell - 1))[..., None]
            img = img * (1 - edge[..., None]) + c[1] * edge[..., None]
            h = 0.6 + 0.10 * rib - 0.4 * edge
    elif kind == "ribs":
        r = np.abs(np.sin(np.pi * y * 20))              # pads of 25 mm, a groove between
        img = c[1] + (c[0] - c[1]) * np.clip(r * 1.7, 0, 1)[..., None]
        h = 0.15 + 0.6 * np.sqrt(r)
    elif kind == "quilt":
        a, b = np.abs(((x * 6 + y * 6) % 1) - 0.5) * 2, np.abs(((x * 6 - y * 6) % 1) - 0.5) * 2
        r = np.minimum(1 - a, 1 - b)                    # 0 on a stitch line
        img = c[1] + (c[0] - c[1]) * np.clip(r * 5, 0, 1)[..., None]
        dash = ((1 - a < 0.022) & ((x * 6 - y * 6) * 8 % 1 < 0.6)) | ((1 - b < 0.022) & ((x * 6 + y * 6) * 8 % 1 < 0.6))
        img[dash] = c[2]
        h = 0.2 + 0.7 * np.sqrt(np.clip(r, 0, 1))
    return img, h


def cloth(kind, cols, seed):
    img, h = pattern(kind, cols, seed)
    y, x = np.mgrid[0:N, 0:N] / N
    if kind != "carbon":                                # a fine rib knit, 2 mm a rib
        knit = np.sin(2 * np.pi * x * 256 / 2) * (0.75 + 0.25 * np.sin(2 * np.pi * y * 128))
        img = img * (1 + 0.045 * knit)[..., None]
        h = h + 0.02 * knit
    rng = np.random.default_rng(seed + 1)
    img = img * (1 + 0.07 * (noise(rng, N, 5) - 0.5) + 0.05 * (rng.random((N, N)) - 0.5))[..., None]    # wear, and a grain
    return np.clip(img, 0, 1), h


def image(name, a, data=False):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0])
    if data:
        im.colorspace_settings.name = "Non-Color"
    px = np.ones((*a.shape[:2], 4), np.float32)
    px[..., :3] = a[::-1]                               # Blender's first row is the bottom one
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def normals(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def materials(key):
    kind, cols, trim, rough, _ = SUITS[key]
    seed = list(SUITS).index(key) * 10 + 7
    img, h = cloth(kind, cols, seed)
    y, x = np.mgrid[0:256, 0:256] / 256                 # the trim: a knit with ribs
    rib = np.sin(2 * np.pi * x * 32)
    knit = lambda c: np.clip(c * (0.93 + 0.10 * rib)[..., None], 0, 1)
    t, n = knit(rgb(trim)), normals(rib * 0.1, 1.5)
    out = []
    for name, a, n, r in (("undersuit", img, normals(h[::2, ::2], 3.0), rough), ("undersuit_trim", t, n, 0.85),
                          ("undersuit_sock", knit(np.array([0.13, 0.14, 0.155])), n, 0.9)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt, p = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = r, 0.0
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = image(name + "_c", a)
        nt.links.new(ti.outputs[0], p.inputs["Base Color"])
        tn, nm = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        tn.image = image(name + "_n", n, True)
        nt.links.new(tn.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], p.inputs["Normal"])
        out.append(m)
    return out


def fold(mats, w, d, h, at, turn=0.0, slot=0, rows=1):
    """Folded cloth: `rows` flat pads on each other, their front and back edges round."""
    lay, k, cols = h / rows, 7, 9
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    arc = [math.pi * (j / (k - 1) - 0.5) for j in range(k)]
    ring = [(d / 2 - lay / 2 + math.cos(a) * lay / 2, math.sin(a)) for a in arc] + [(-d / 2 + lay / 2 - math.cos(a) * lay / 2, -math.sin(a)) for a in arc]
    m = len(ring)
    run = [0.0]
    for (y0, z0), (y1, z1) in zip(ring, ring[1:] + ring[:1]):
        run.append(run[-1] + math.hypot(y1 - y0, (z1 - z0) * lay / 2))
    for r in range(rows):
        grid = []
        for i in range(cols):
            s = i / (cols - 1) * 2 - 1
            thick = 1 - 0.35 * s ** 6                       # a pad thins at its sides, and the pile slumps there
            grid.append([bm.verts.new((s * w / 2, y * (1 - 0.015 * s * s), (r + 0.5 + z * 0.49 * thick) * lay * (1 - 0.10 * s ** 4))) for y, z in ring])
        for i in range(cols - 1):
            for j in range(m):
                n = (j + 1) % m
                f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][n], grid[i][n]))
                f.smooth = True
                for l, (c, q) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    l[uv].uv = ((c / (cols - 1) - 0.5) * w / TILE, run[q] / TILE)
        for i in (0, cols - 1):
            for l in bm.faces.new(grid[i]).loops:
                l[uv].uv = (l.vert.co.y / TILE, l.vert.co.z / TILE)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = slot
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new("fold")
    bm.to_mesh(me)
    bm.free()
    for x in mats:
        me.materials.append(x)
    o = bpy.data.objects.new("fold", me)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = at, (0, 0, turn)
    return o


def folded(key):
    """The suit in a pile: legs, trunk, the two sleeves laid across, a band round it."""
    mats = materials(key)
    objs = [fold(mats, 0.30, 0.22, 0.045, (0, 0, 0), rows=3),
            fold(mats, 0.285, 0.21, 0.032, (0, 0.003, 0.0435), rows=2),
            fold(mats, 0.105, 0.20, 0.014, (-0.075, 0.004, 0.0735), 0.10),
            fold(mats, 0.105, 0.20, 0.014, (0.070, 0.004, 0.0735), -0.07),
            fold(mats, 0.110, 0.035, 0.016, (-0.075, 0.094, 0.0725), 0.10, 1),      # cuffs
            fold(mats, 0.110, 0.035, 0.016, (0.070, 0.094, 0.0725), -0.07, 1),
            fold(mats, 0.052, 0.226, 0.0920, (0, 0.0, -0.0005), 0, 2)]               # the band
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply()
    bpy.ops.object.join()
    objs[0].name = objs[0].data.name = "undersuit"
    return objs[0]


def export(path, **k):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_animations=False, export_image_format="JPEG",
                              export_image_quality=88, export_tangents=False, **k)


def main(key, item, worn, body):
    """Writes ITEM.glb (the pile) and WORN.glb (the suit on nobody, for the icon)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = folded(key)
    export(item)
    print("ITEM " + json.dumps({"id": "undersuit." + key, "file": item, "tris": len(o.data.polygons), "source": "tools/bpy/undersuits.py",
                                "description": f"Undersuit, {SUITS[key][4]}: folded in a pile, 30 cm wide. Its materials are the pattern the client puts on the worn garment."}))
    mats = {m.name: m for m in o.data.materials}
    bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=body)
    for x in list(bpy.data.objects):
        if x.type == "MESH" and x.name.endswith("__under"):
            for s in x.material_slots:
                s.material = mats[s.material.name.split(".")[0]]
        elif x.type == "MESH":
            bpy.data.objects.remove(x)
    for x in bpy.data.objects:                          # no rig, the arms as modelled
        for m in list(x.modifiers):
            x.modifiers.remove(m)
    export(worn, export_skins=False)


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:])
