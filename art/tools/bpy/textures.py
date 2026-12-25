"""Procedural surface textures for the bodies' undersuit, gloves and boots.
(The armor paints its own sheets: armor_kit.py.)

Each material gets a TILING 256 px albedo and normal map, generated with
numpy from a height field: a weave, a quilted suit. Meshes get a box
projection in METRES (uv_box), so every part shows the same texel size.

    import textures
    textures.dress(material, "suit", (0.42, 0.46, 0.33))    # display colour
    textures.uv_box(obj)                                      # before export
"""
import bpy
import bmesh
import numpy as np

N = 256          # texels per side
TILE = 0.4       # metres of surface one texture repeat covers


# ---- height fields -------------------------------------------------------------
def _smooth(rng, cells):
    """Tileable value noise, `cells` lattice points per side, bilinear."""
    g = rng.random((cells, cells))
    x = np.arange(N) * cells / N
    i0 = x.astype(int) % cells
    i1 = (i0 + 1) % cells
    f = x - x.astype(int)
    f = f * f * (3 - 2 * f)
    rows = g[i0] * (1 - f)[:, None] + g[i1] * f[:, None]          # (N, cells)
    return rows[:, i0] * (1 - f)[None, :] + rows[:, i1] * f[None, :]


def _fbm(rng, base, octaves=4):
    h, amp, tot = np.zeros((N, N)), 1.0, 0.0
    for o in range(octaves):
        h += _smooth(rng, base * 2 ** o) * amp
        tot += amp
        amp *= 0.5
    return h / tot


def _lines(pos, width):
    """1 on a groove `width` texels wide at each fractional position, else 0."""
    out = np.zeros(N)
    for p in pos:
        c = p * N
        d = np.abs((np.arange(N) - c + N / 2) % N - N / 2)
        out = np.maximum(out, np.clip(1 - d / width, 0, 1))
    return out


def height_tint(kind, rng):
    """(height 0..1, tint multiplier) for a surface kind."""
    low = _fbm(rng, 4)
    if kind in ("fabric", "suit"):
        k = 48 if kind == "fabric" else 72                                # threads per repeat
        u = np.arange(N) / N
        weave = np.sin(2 * np.pi * u * k)[None, :] * np.sin(2 * np.pi * u * k)[:, None]
        h = 0.5 + 0.03 * weave
        tint = (1 + 0.03 * weave) * (1 + 0.05 * (low - 0.5))
        if kind == "suit":
            # quilted seams every 0.1 m, with a dashed stitch beside each
            seam = np.maximum(_lines((0.0, 0.25, 0.5, 0.75), 1.4)[None, :], _lines((0.0, 0.5), 1.4)[:, None])
            dash = (np.arange(N) // 4 % 2)[:, None] * _lines((0.02, 0.27, 0.52, 0.77), 0.7)[None, :]
            h = h - 0.4 * seam + 0.15 * dash
            tint = tint * (1 - 0.35 * seam) * (1 + 0.4 * dash)
    else:
        raise ValueError(kind)
    return np.clip(h, 0, 1), tint


def normal_from(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


# Normal-map strength per kind: cloth barely any (a strong weave read as zebra
# stripes on the first-person gloves).
STRENGTH = {"fabric": 1.0, "suit": 2.0}


# ---- Blender -------------------------------------------------------------------
def _image(name, rgb, non_color):
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, N, N, alpha=False)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    px = np.concatenate([rgb, np.ones((N, N, 1))], -1).astype(np.float32)
    img.pixels.foreach_set(px[::-1].ravel())      # Blender's rows run bottom-up
    img.pack()
    return img


def dress(mat, kind, display_col, seed=1):
    """Drive the material's base colour and normal from generated maps."""
    rng = np.random.default_rng(seed + sum(map(ord, mat.name)))
    h, tint = height_tint(kind, rng)
    rgb = np.clip(np.array(display_col)[None, None, :] * tint[..., None], 0, 1)
    nt = mat.node_tree
    b = nt.nodes["Principled BSDF"]
    col = nt.nodes.new("ShaderNodeTexImage")
    col.image = _image("tex_" + mat.name, rgb, False)
    nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    nrm = nt.nodes.new("ShaderNodeTexImage")
    nrm.image = _image("nrm_" + mat.name, normal_from(h, STRENGTH[kind]), True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])


def uv_box(obj):
    """UVs by box projection in world metres: each face takes the two axes
    its normal is NOT along, divided by TILE."""
    mw = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.verify()
    slots = obj.material_slots
    for f in bm.faces:
        mat = slots[f.material_index].material if f.material_index < len(slots) else None
        if mat and mat.get("keep_uv"):
            continue                                    # imported (UBC) textures keep their UVs
        n = mw.to_3x3() @ f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        for lp in f.loops:
            co = mw @ lp.vert.co
            lp[uv].uv = (co[a] / TILE, co[b] / TILE)
    bm.to_mesh(obj.data)
    bm.free()


if __name__ == "__main__":
    # Self-check: every kind yields a bounded height field and a sane normal map.
    r = np.random.default_rng(0)
    for k in STRENGTH:
        h, t = height_tint(k, r)
        assert h.shape == (N, N) and 0 <= h.min() and h.max() <= 1, k
        assert 0.3 < t.mean() < 1.5, (k, t.mean())
        n = normal_from(h, 6.0)
        assert np.all(n[..., 2] > 0.5), k      # normals point out of the surface
    print("textures: self-check PASS")
