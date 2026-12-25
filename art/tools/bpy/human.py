#!/usr/bin/env -S blender -b --python
"""Generate the player body -- build/char.player.raw.glb -- from MakeHuman.

    blender -b --python tools/bpy/human.py          (run from art/)

Needs the MPFB2 extension (2.0.17, extensions.blender.org, GPL tool; the
MakeHuman base mesh and targets it ships are CC0, so its OUTPUT is ours to
ship). Install once:  blender --command extension install-file -r user_default -e add-on-mpfb-v2.0.17.zip

What it builds, in order:
  1. a MakeHuman body from the MACRO sliders, with MPFB's 53-bone
     `game_engine` rig and its weights;
  2. turned to this project's frame (front +Y, right +X, Z up -- the glTF
     export makes that -Z forward) and scaled so the eyes are at EYE;
  3. helpers, tongue, teeth and lashes removed, eyeballs kept, decimated to
     BODY_TRIS, smooth-shaded;
  4. regions by dominant bone: `head` (skin, hair cap, eyes), `arms`
     (undersuit sleeves, bare hands), then the trunk cut level twice:
     `chest` above the mid-chest line (EYE - CHEST_DROP), `torso` down to
     the hip joints, `legs` below -- five meshes (chest capped at neck and
     shoulders, torso capped on top, legs open), as the client's
     first-person body needs (art/README.md);
  5. `hand.r` / `hand.l` empties riding the hand bones at the palm: the
     weapon's grip goes in the right, its barrel points at the left (third
     person); and `hold.<rifle|pistol>.<r|l>`, the gun's `grip` / `fore`
     frame as each hand holds it (solve_hold, constructed; first person),
     `hold.melee.r` and `hold.melee2h.<r|l>` the same on the sword's and
     greatsword's hilts (solve_melee);
  6. clips: third person (idle/walk/sprint and their _armed sets, hit,
     die, attacks) from the Universal Animation Library, retargeted by
     tools/bpy/ual.py (third_person); the seated clips and the fp_* set
     posed here by world-space swings and an analytic two-bone IK toward
     hand targets.
Materials carry real roughness/metallic (the recipe says `pbr`, so the
import keeps them instead of baking to vertex colour).

Armor for this body is tools/bpy/armor.py, built on the same rig.
"""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix, Quaternion, Vector

from bl_ext.user_default.mpfb.services.humanservice import HumanService
from bl_ext.user_default.mpfb.services.targetservice import TargetService

ART = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textures  # noqa: E402 -- generated surface maps
import ual  # noqa: E402 -- third-person clips from the Universal Animation Library
import skin as skinpaint  # noqa: E402 -- the Colonist's painted face and eyes
import twist  # noqa: E402 -- forearm / upper-arm twist bones (client ArmTwist.cs drives them)

EYE = 1.70          # GDD eye_height; the camera and the server's shot origin
BODY_TRIS = 5600    # body + arms + head; armor gets the rest of ~15k

# MakeHuman sliders: an adult, fit, slightly tall build.
MACRO = {
    "gender": 1.0, "age": 0.45, "muscle": 0.62, "weight": 0.5, "proportions": 0.7,
    "height": 0.6, "cupsize": 0.5, "firmness": 0.5,
    "race": {"asian": 0.33, "caucasian": 0.34, "african": 0.33},
}

# name: (base colour, roughness, metallic)
MATERIALS = {
    "suit":  ((0.20, 0.23, 0.27), 0.75, 0.0),   # undersuit, dark slate
    "skin":  ((0.80, 0.62, 0.50), 0.55, 0.0),
    "glove": ((0.16, 0.16, 0.18), 0.7, 0.0),    # the suit's own gloves (a bare-hand seam showed at the wrist)
    "hair":  ((0.10, 0.07, 0.05), 0.8, 0.0),
    "eye":   ((0.16, 0.10, 0.06), 0.15, 0.0),   # iris (variants recolour it: android cyan, orc red)
    "boot":  ((0.07, 0.07, 0.08), 0.85, 0.0),
    "ivory": ((0.86, 0.82, 0.70), 0.5, 0.0),    # orc tusks
    "sclera": ((0.88, 0.86, 0.82), 0.3, 0.0),   # the white of the eye
}

KEEP_GROUPS = ("body", "helper-l-eye", "helper-r-eye")

# Character, not caricature: a brow ridge and cheekbones that catch light,
# a defined jaw. MakeHuman target names (MPFB data/targets/<group>/<name>).
COLONIST_FACE = {
    "eyebrows/eyebrows-trans-forward": 0.45, "forehead/forehead-nubian-incr": 0.25,
    "cheek/l-cheek-bones-incr": 0.5, "cheek/r-cheek-bones-incr": 0.5,
    "cheek/l-cheek-inner-decr": 0.3, "cheek/r-cheek-inner-decr": 0.3,
    "chin/chin-bones-incr": 0.35, "chin/chin-prominent-incr": 0.25,
    "nose/nose-hump-incr": 0.15,
    # a more open eye (the lids narrowed to slits at game distance)
    "eyes/l-eye-height2-incr": 0.45, "eyes/r-eye-height2-incr": 0.45,
    "eyes/l-eye-scale-incr": 0.15, "eyes/r-eye-scale-incr": 0.15,
    # lips together at rest (MakeHuman's default mouth is a little parted)
    "expression/mouth-compression": 0.55,
    "mouth/mouth-upperlip-volume-decr": 0.1, "mouth/mouth-lowerlip-volume-decr": 0.1,
}
COLONIST_FACE_F = {
    "eyebrows/eyebrows-trans-forward": 0.25,
    "cheek/l-cheek-bones-incr": 0.5, "cheek/r-cheek-bones-incr": 0.5,
    "cheek/l-cheek-inner-decr": 0.3, "cheek/r-cheek-inner-decr": 0.3,
    "chin/chin-prominent-incr": 0.15,
    "eyes/l-eye-height2-incr": 0.4, "eyes/r-eye-height2-incr": 0.4,
    "eyes/l-eye-scale-incr": 0.15, "eyes/r-eye-scale-incr": 0.15,
    # lips together at rest, a little less full
    "expression/mouth-compression": 0.55,
    "mouth/mouth-upperlip-volume-decr": 0.15, "mouth/mouth-lowerlip-volume-decr": 0.25,
}
# Head-weighted decimation (`lod` variants): the decimator's vertex-group
# factor makes collapsing a head edge this much costlier than a torso one;
# hands sit between (they fill the first-person view).
HEAD_TRIS = 3550   # the face's share of BUDGET (head + neck, before eyeballs); -500 to the hands (below)
# Hands are kept nearly as long as the face: they are what first person looks
# at all day, and at 0.6 a closed fist had no fingers left, a mitten.
LOD_WEIGHT = {"feature": 0.05, "ear": 0.04, "head": 0.2, "hand": 0.12}   # lower = kept; 0 would lock a vertex outright
BUDGET = 9000      # body + arms + head for a `lod` variant (the Vanguard's ceiling)

# Every humanoid comes from this file. A variant changes the MakeHuman
# sliders, the eye height (overall size), material colours, whether the head
# has hair, flat (machine) shading, and adds rigid head parts. Bones, clips,
# hand mounts and contact-point grips are shared, so every body holds a gun
# and wears armor the same way. Armor is authored on char.player's build;
# variants that keep that build (gunner) can wear it, bigger ones (orc) not.
SKIN_01 = (0.953, 0.851, 0.769)   # #F3D9C4, manifest palettes.skin[0].tone: the Colonist bakes at skin.01 (Phase 21; the client multiplies by `factor`)

VARIANTS = {
    # The Colonist v2 (GDD "Faces and hair"): a slimmer, shorter build than
    # the Vanguard (eyes at 1.65), most of the 9000-tri budget spent on the
    # face (head-weighted decimation, `lod`), modest bone structure from
    # MakeHuman's face targets, eyebrows painted into the skin (skin.BROW_*).
    # Bald: hair is its own piece (tools/bpy/hair.py).
    "char.player": {
        "macro": {"muscle": 0.40, "weight": 0.45, "proportions": 0.75, "age": 0.5},
        "targets": dict(COLONIST_FACE, **{"torso/measure-shoulder-dist-decr": 0.45, "torso/torso-vshape-decr": 0.25}),
        "eye": 1.65, "hair": False, "lod": True,
        "paint_brows": skinpaint.BROW_M, "hairline": skinpaint.HAIR_M,
        "materials": {"skin": SKIN_01, "eye": (0.44, 0.32, 0.21)},
    },
    "char.player.f": {                         # the player body, female (GDD "Bodies": COLONIST F)
        "macro": {"gender": 0.0, "muscle": 0.38, "weight": 0.42, "proportions": 0.8, "age": 0.5},
        "targets": dict(COLONIST_FACE_F, **{"torso/measure-shoulder-dist-decr": 0.25}),
        "eye": 1.65, "hair": False, "lod": True,
        "paint_brows": skinpaint.BROW_F, "hairline": skinpaint.HAIR_F,
        "materials": {"skin": SKIN_01, "eye": (0.42, 0.46, 0.28)},
    },
    "npc.shopkeeper": {                        # Quartermaster Vex: older, heavier, khaki
        "macro": {"age": 0.75, "weight": 0.72, "muscle": 0.45, "height": 0.45},
        "materials": {"suit": (0.46, 0.41, 0.30), "hair": (0.55, 0.53, 0.50), "skin": (0.72, 0.55, 0.45)},
    },
    "npc.dispatcher": {                        # Dispatcher Oru: an android
        "macro": {"gender": 0.35, "weight": 0.35, "muscle": 0.45, "proportions": 0.9},
        "materials": {"skin": (0.86, 0.88, 0.92), "suit": (0.88, 0.89, 0.91), "glove": (0.70, 0.72, 0.76),
                      "eye": (0.25, 0.90, 1.00), "boot": (0.30, 0.32, 0.36)},
        "hair": False,
        "head_parts": "android",
    },
    "npc.grunt": {                             # melee raider: an orc, big and heavy
        "macro": {"muscle": 1.0, "weight": 0.78, "height": 1.0, "proportions": 0.4, "age": 0.4},
        "eye": 1.82,
        "materials": {"skin": (0.40, 0.55, 0.32), "suit": (0.45, 0.20, 0.14), "hair": (0.08, 0.07, 0.06),
                      "eye": (0.70, 0.12, 0.08)},
        "hair": "topknot",
        "head_parts": "orc",
        # Arms pass 3: the orc's own pistol and lowered-greatsword grips. At
        # everyone's spots its left wrist bent 56-61 back on the pistol (68
        # back, 49 to the thumb seated) and 35 to the thumb lowered.
        "holds": {"_pistol_fp_G": (0.12, 0.33, 1.50), "_pistol_sit_G": (0.08, 0.46, 0.88),
                  "_melee2h_lower": dict(G=(0.14, 0.42, 1.25), forward=(0.20, 0.30, 0.93))},
    },
    "char.ubc": {                              # spike: Quaternius Universal Base Characters body (CC0)
        "ubc": {"body": "Superhero_Male_FullBody"},     # hair: tools/bpy/hair.py
    },
    "char.ubc.f": {                            # UBC Superhero female (GDD "Bodies": VANGUARD F)
        "ubc": {"body": "Superhero_Female_FullBody"},
    },
    "npc.gunner": {                            # ranged raider: a combat robot (player's build, so armor fits)
        "materials": {"skin": (0.48, 0.50, 0.54), "suit": (0.30, 0.32, 0.35), "glove": (0.40, 0.42, 0.45),
                      "boot": (0.22, 0.23, 0.25), "eye": (1.00, 0.45, 0.10)},
        "metallic": {"skin": 0.85, "suit": 0.6, "glove": 0.8},
        "hair": False,
        "flat": True,
        "head_parts": "robot",
    },
}
ACTIVE = {}



# ---- materials ----------------------------------------------------------------
def material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        col, rough, metal = MATERIALS[name]
        col = ACTIVE.get("materials", {}).get(name, col)
        metal = ACTIVE.get("metallic", {}).get(name, metal)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        lin = tuple(c ** 2.2 for c in col)      # the palette is written as display (sRGB) colour; glTF stores linear
        b.inputs["Base Color"].default_value = (*lin, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        m.diffuse_color = (*lin, 1.0)
        if name in SURFACE:
            textures.dress(m, SURFACE[name], col)
    return m


# Materials that get a generated surface texture (tools/bpy/textures.py).
SURFACE = {"suit": "suit", "glove": "fabric", "boot": "fabric"}


# ---- the human ----------------------------------------------------------------
UBC = os.path.join(ART, "vendor", "ubc")


def ubc_human():
    """A Universal Base Characters body (art/vendor/ubc, CC0 from
    quaternius.com) in place of MakeHuman. Its 65-bone skeleton is the
    game_engine rig's 53 plus finger/toe leaf bones, so after two renames
    and folding the leaves into their parents the rest of this file runs
    unchanged. It keeps its own textured skin, eyes and hair (dress())."""
    spec = ACTIVE["ubc"]
    bpy.ops.import_scene.gltf(filepath=os.path.join(UBC, "Base Characters", "Godot - UE", spec["body"] + ".gltf"))
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    for o in list(bpy.context.scene.objects):            # the pack ships a stray Icosphere
        if o.type == "MESH" and o.parent != rig:
            bpy.data.objects.remove(o, do_unlink=True)
    if spec.get("hair"):
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(UBC, "Hairstyles", "Rigged to Head Bone", "glTF (Godot -Unreal)",
                                                        spec["hair"] + ".gltf"))
        for o in set(bpy.context.scene.objects) - before:
            if o.type == "MESH":
                o.parent = rig
                o.matrix_parent_inverse = Matrix.Identity(4)
                # Named "hair" so a helmet's `covers: head/hair` hides it
                # (Hair_Buns stands out through every helmet otherwise).
                for m in o.data.materials:
                    if m:
                        m.name = "hair"
            else:
                bpy.data.objects.remove(o, do_unlink=True)
    # Some materials point at "<name>_png.png"; the pack ships "<name>.png".
    for img in bpy.data.images:
        if img.filepath and not os.path.exists(bpy.path.abspath(img.filepath)):
            img.filepath = img.filepath.replace("_png.png", ".png")
            img.reload()
        if img.size[0] > 1024:                           # 2-4K maps: 16 MB glb; 1K is plenty at game scale
            img.scale(1024, 1024 * img.size[1] // img.size[0])
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for m in bpy.data.materials:
        m["keep_uv"] = True                              # textures.uv_box leaves these faces' UVs alone

    eyes_obj = next(o for o in meshes if o.name.startswith("Eyes"))
    pts = [eyes_obj.matrix_world @ v.co for v in eyes_obj.data.vertices]
    eye_z = sum(p.z for p in pts) / len(pts)

    # One mesh; vertex groups merge by name.
    for o in meshes:
        for mod in list(o.modifiers):
            o.modifiers.remove(mod)
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    h = next(o for o in meshes if o.name.lower().startswith("superhero") or len(o.data.vertices) > 5000)
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.join()
    # The pack's all-white vertex colours make Godot set "vertex colour as
    # albedo", and ViewModel.FpOverride then draws the first-person arms flat white.
    while h.data.color_attributes:                       # removing one renames/invalidates the rest
        h.data.color_attributes.remove(h.data.color_attributes[0])
    # Four UV sets ship; the textures read the render one, uv_box writes the active one.
    keep = next(u.name for u in h.data.uv_layers if u.active_render)
    for name in [u.name for u in h.data.uv_layers if u.name != keep]:
        h.data.uv_layers.remove(h.data.uv_layers[name])
    h.data.uv_layers.active = h.data.uv_layers[keep]
    # The pack's eyebrows: greyscale strands the pack tints in its own
    # shader (white when drawn raw). Same tinted `hair` material as every
    # hair piece, so a helmet hides them alike.
    for i, m in enumerate(h.data.materials):
        if m and m.name.startswith("MI_Hair"):
            tex = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and "Normal" not in n.image.name)
            h.data.materials[i] = hair_material(tex)
    normalise_ubc_skin(h)

    # Leaf bones carry finger-tip weights: fold them into the parent, then drop them.
    parents = {b.name: b.parent.name for b in rig.data.bones if "leaf" in b.name}
    groups = {g.name: g for g in h.vertex_groups}
    for leaf, parent in parents.items():
        if leaf in groups:
            gi = groups[leaf].index
            for v in h.data.vertices:
                w = sum(g.weight for g in v.groups if g.group == gi)
                if w > 0:
                    groups[parent].add([v.index], w, "ADD")
            h.vertex_groups.remove(groups[leaf])
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for leaf in parents:
        rig.data.edit_bones.remove(rig.data.edit_bones[leaf])
    bpy.ops.object.mode_set(mode="OBJECT")
    for old, new in (("Head", "head"), ("root", "Root")):
        rig.data.bones[old].name = new
        if old in h.vertex_groups:
            h.vertex_groups[old].name = new

    # Front -Y -> +Y and eyes to EYE, mesh and bones together (as make_human).
    s = ACTIVE.get("eye", EYE) / eye_z
    M = Matrix.Diagonal((s, s, s, 1.0)) @ Matrix.Rotation(math.pi, 4, "Z")
    h.data.transform(M)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    rig.data.transform(M)
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.matrix_world = Matrix.Identity(4)
    h.parent = rig
    h.matrix_parent_inverse = Matrix.Identity(4)
    pts = [M @ p for p in pts]
    eyes = tuple(sum(q, Vector()) / len(q) for q in ([p for p in pts if p.x < 0], [p for p in pts if p.x > 0]))

    # UBC rests in a T-pose; armor.py and every clip were tuned on MakeHuman's
    # A-pose rest. Pose the arms to MakeHuman's rest directions and make that
    # the rest (mesh through the armature, then the pose applied to the bones).
    for p in rig.pose.bones:
        p.rotation_mode = "QUATERNION"
    for side, sx in (("r", 1), ("l", -1)):
        aim(rig, "upperarm_" + side, (0.657 * sx, 0.001, -0.754))
        aim(rig, "lowerarm_" + side, (0.502 * sx, 0.718, -0.482))
        aim(rig, "hand_" + side, (0.327 * sx, 0.827, -0.457))
    mod = h.modifiers.new("rest", "ARMATURE")
    mod.object = rig
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    h.name = "human"
    return h, rig, eyes


# ---- refitting Quaternius head pieces (hair; used by hair.py) -----------------
HAIR_DIR = os.path.join(UBC, "Hairstyles", "Rigged to Head Bone", "glTF (Godot -Unreal)")
UBC_BODY = {"m": "Superhero_Male_FullBody", "f": "Superhero_Female_FullBody"}
HAIR_TINT = (0.60, 0.45, 0.32)      # display colour multiplied into the pack's greyscale strand texture
HAIR_TEX = 256                       # px; strands at game scale, and every hair glb embeds its own copy


def _import(path):
    """Import a glTF; return its new objects (meshes baked to world, no modifiers)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == "MESH":
            for mod in list(o.modifiers):
                o.modifiers.remove(mod)
            o.data.transform(o.matrix_world)
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
    return new


def _drop(objs):
    for o in objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)


TURN = Matrix.Rotation(math.pi, 4, "Z")     # the pack faces -Y after import; this project +Y


def surface(verts, polys):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons([tuple(v) for v in verts], [tuple(p) for p in polys])


def ubc_source(sex):
    """The UBC Superhero head a pack piece was authored on, turned to +Y
    front: (surface BVH of the skin above the shoulders, (eye_l, eye_r),
    skin points above the eyes' level - 2 cm)."""
    objs = _import(os.path.join(UBC, "Base Characters", "Godot - UE", UBC_BODY[sex] + ".gltf"))
    meshes = [o for o in objs if o.type == "MESH"]
    eyes_o = next(o for o in meshes if o.name.startswith("Eyes"))
    skin = max(meshes, key=lambda o: len(o.data.vertices))
    pts = [TURN @ v.co for v in eyes_o.data.vertices]
    eyes = tuple(sum(q, Vector()) / len(q) for q in ([p for p in pts if p.x < 0], [p for p in pts if p.x > 0]))
    ez = eyes[0].z
    verts = [TURN @ v.co for v in skin.data.vertices]
    polys = [p.vertices[:] for p in skin.data.polygons if min(verts[i].z for i in p.vertices) > ez - 0.30]
    out = (surface(verts, polys), eyes, [v for v in verts if v.z > ez - 0.02])
    _drop(objs)
    return out


def head_target(head, eyes):
    """The same for a built head mesh (eyeball spheres left out)."""
    verts = [v.co.copy() for v in head.data.vertices]
    polys = [p.vertices[:] for p in head.data.polygons
             if min((p.center - e).length for e in eyes) > 0.0152]
    used = {i for p in polys for i in p}
    ez = (eyes[0].z + eyes[1].z) / 2
    return surface(verts, polys), eyes, [verts[i] for i in used if verts[i].z > ez - 0.02]


def signed(bvh, co):
    loc, n, _, _ = bvh.find_nearest(co)
    return loc, n, (co - loc).dot(n)


def import_piece(name):
    """A pack hair/brow piece as one mesh in the +Y frame, its own armature
    gone, extra UV sets and vertex colours stripped (Godot reads vertex
    colour as albedo; uv_box writes the active set)."""
    objs = _import(os.path.join(HAIR_DIR, name + ".gltf"))
    me = next(o for o in objs if o.type == "MESH")
    _drop([o for o in objs if o is not me])
    me.data.transform(TURN)
    while me.data.color_attributes:
        me.data.color_attributes.remove(me.data.color_attributes[0])
    keep = next(u.name for u in me.data.uv_layers if u.active_render)
    for n in [u.name for u in me.data.uv_layers if u.name != keep]:
        me.data.uv_layers.remove(me.data.uv_layers[n])
    me.data.uv_layers[keep].name = "UVMap"
    for g in list(me.vertex_groups):
        me.vertex_groups.remove(g)
    tex = next((n.image for m in me.data.materials if m and m.use_nodes for n in m.node_tree.nodes
                if n.type == "TEX_IMAGE" and n.image and "Normal" not in n.image.name), None)
    return me, tex


def hair_material(tex, name="hair"):
    """The pack's greyscale strand texture times HAIR_TINT (the pack tints
    it in its own shader; drawn raw it is white). glTF: baseColorTexture x
    baseColorFactor. keep_uv: uv_box leaves the strands' UVs alone."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    if tex.size[0] > HAIR_TEX:
        tex = tex.copy()
        tex.scale(HAIR_TEX, HAIR_TEX)
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = tex
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(t.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*(c ** 2.2 for c in HAIR_TINT), 1.0)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.75
    b.inputs["Metallic"].default_value = 0.0
    m.diffuse_color = (*(c ** 2.2 for c in HAIR_TINT), 1.0)
    m["keep_uv"] = True
    return m


def refit(obj, src_bvh, dst_bvh, place, k, reach=None, gap=0.0008, smooth=6):
    """Move a pack piece from the UBC head onto another: `place` maps it
    (similarity or per-axis), then each vertex is lifted along the new skin's
    normal so it sits as high above THIS skin as it sat above the source one
    (x k). Tangential positions stay where `place` put them: snapping to the
    nearest skin point folded the brows' strips over each other. The
    corrections are smoothed over the mesh's edges so neighbouring strands
    move together, then nothing may end up under the skin (`gap`). With
    `reach`, only vertices within that height of the source skin are lifted
    (fully under reach/2, fading to none at reach): a bun or a ponytail keeps
    the shape `place` gave it."""
    me = obj.data
    n = len(me.vertices)
    src_d = [signed(src_bvh, v.co)[2] * k for v in me.vertices]
    for v in me.vertices:
        v.co = place(v.co)
    corr = []
    for v, d0 in zip(me.vertices, src_d):
        loc, nrm, d1 = signed(dst_bvh, v.co)
        w = 1.0 if reach is None else max(0.0, min(1.0, 2.0 - 2.0 * d0 / reach))
        corr.append(nrm * ((d0 - d1) * w))
    nbr = [[] for _ in range(n)]
    for e in me.edges:
        a, b = e.vertices
        nbr[a].append(b)
        nbr[b].append(a)
    for _ in range(smooth):
        corr = [(c + sum((corr[j] for j in nb), Vector()) / len(nb)) * 0.5 if nb else c
                for c, nb in zip(corr, nbr)]
    for v, c in zip(me.vertices, corr):
        v.co = v.co + c
        loc, nrm, d = signed(dst_bvh, v.co)
        if d < gap:
            v.co = loc + nrm * gap
    me.update()


# ---- thumb proportions --------------------------------------------------------
# Both packs' thumbs read too long (playtest 2026-12-19: "our thumbs are just
# too long"): the Colonist's proximal phalanx is the longest segment on its
# hand, the Vanguard's distal one is longer than its proximal. Measured off
# the skin (a joint = the middle of the band its two bones share; a tip =
# the segment's furthest vertex) against an adult hand (Buchholz 1992 and
# the anthropometric tables, as fractions of hand length H, wrist crease to
# middle fingertip): proximal phalanx at most THUMB_PROX H, distal at most
# THUMB_DIST H and at most proximal / THUMB_PD (the distal is the SHORT
# one). Laid along the index the tip then reaches about the middle of its
# first segment, never past its middle joint.
THUMB_PROX = 0.179     # 3.4 cm on a 19 cm hand
THUMB_DIST = 0.132     # 2.5 cm on a 19 cm hand
THUMB_PD = 1.35        # proximal : distal, at least


def skin_hand(h, rig, side):
    """The hand's joints off the skin: {digit: (MCP-ish, next, next, tip)},
    the wrist, and the hand length (wrist to the middle fingertip, along
    the finger). A joint whose band is too thin to find is its bone's head."""
    gid = {g.name: g.index for g in h.vertex_groups}
    V = [(v.co.copy(), {g.group: g.weight for g in v.groups}) for v in h.data.vertices]

    def joint(a, b):
        ia, ib = gid[f"{a}_{side}"], gid[f"{b}_{side}"]
        pts = [p for p, w in V if w.get(ia, 0) >= 0.25 and w.get(ib, 0) >= 0.25]
        return sum(pts, Vector()) / len(pts) if len(pts) >= 4 else rig.data.bones[f"{b}_{side}"].head_local.copy()

    def tip(b, frm):
        i = gid[f"{b}_{side}"]
        pts = [p for p, w in V if w.get(i, 0) > 0.5]
        d = (sum(pts, Vector()) / len(pts) - frm).normalized()
        return max(pts, key=lambda p: (p - frm).dot(d))
    W = joint("lowerarm", "hand")
    out = {}
    for f in ("thumb",) + FINGERS:
        J = [joint("hand", f + "_01"), joint(f + "_01", f + "_02"), joint(f + "_02", f + "_03")]
        out[f] = J + [tip(f + "_03", J[2])]
    m = out["middle"]
    H = (m[0] - W).length + sum((m[i + 1] - m[i]).length for i in range(3))
    return out, W, H


def fix_thumbs(h, rig):
    """Shorten a thumb whose proximal or distal phalanx is past the limits
    above, both hands alike, mesh and bones together, at the rest pose
    (before the mesh is bound). Along the segment's own axis only (girth
    kept): the proximal phalanx shrinks evenly; the distal shrinks over its
    base, the last 13 mm (pad and nail) carried along whole, so no nail is
    squashed. Everything past a shortened joint moves back with it."""
    for side in ("r", "l"):
        dig, W, H = skin_hand(h, rig, side)
        t = dig["thumb"]
        prox, dist = (t[2] - t[1]).length, (t[3] - t[2]).length
        prox2 = min(prox, THUMB_PROX * H)
        dist2 = min(dist, THUMB_DIST * H, prox2 / THUMB_PD)
        print(f"thumb {ACTIVE.get('_id')} {side}: hand {H * 100:.1f} cm, proximal {prox * 100:.2f} -> {prox2 * 100:.2f}, "
              f"distal {dist * 100:.2f} -> {dist2 * 100:.2f} cm")
        if prox - prox2 < 0.0005 and dist - dist2 < 0.0005:
            continue
        b2, b3 = rig.data.bones[f"thumb_02_{side}"], rig.data.bones[f"thumb_03_{side}"]
        mcp, ip = b2.head_local.copy(), b3.head_local.copy()
        ax2 = (ip - mcp).normalized()
        ax3 = (b3.tail_local - b3.head_local).normalized()
        ids = {h.vertex_groups[f"thumb_02_{side}"].index, h.vertex_groups[f"thumb_03_{side}"].index}
        hid = h.vertex_groups[f"hand_{side}"].index
        dp, dd = prox - prox2, dist - dist2
        L3 = (t[3] - ip).dot(ax3)                   # bone head to the skin tip, along its axis
        # the pad and nail move whole; a long cut (the Vanguard's 2 cm) keeps only
        # the pad so the rest is squeezed less (a hard squeeze ridges the IP crease)
        keep = 0.013 if (L3 - 0.013 - dd) / (L3 - 0.013) >= 0.6 else 0.006
        for v in h.data.vertices:
            if not any(g.group in ids and g.weight > 0 for g in v.groups):
                continue
            if any(g.group == hid and g.weight > 0.5 for g in v.groups):
                continue        # the palm stays put: palm() places the hand mounts from it
            p = v.co
            # distal first, in its own frame
            u = (p - ip).dot(ax3)
            if u > 0 and dd > 0:
                if u >= L3 - keep:
                    p = p - ax3 * dd
                else:
                    p = p - ax3 * (u - u * (L3 - dd - keep) / (L3 - keep))
            # then the proximal, which carries everything past the IP joint
            u = (p - mcp).dot(ax2)
            Lp = (ip - mcp).length
            if u > 0 and dp > 0:
                p = p - ax2 * (dp if u >= Lp else u * dp / Lp)
            v.co = p
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        e2, e3 = rig.data.edit_bones[f"thumb_02_{side}"], rig.data.edit_bones[f"thumb_03_{side}"]
        new_ip = ip - ax2 * dp
        n3 = (e3.tail - e3.head).length * max(0.3, 1 - dd / max(L3, 1e-6))
        e3.head = new_ip
        e3.tail = new_ip + ax3 * n3
        e2.tail = new_ip
        bpy.ops.object.mode_set(mode="OBJECT")
        t = skin_hand(h, rig, side)[0]["thumb"]
        print(f"   now proximal {(t[2] - t[1]).length * 100:.2f}, distal {(t[3] - t[2]).length * 100:.2f} cm")


def make_human(decimate=True):
    if ACTIVE.get("ubc"):
        h, rig, eyes = ubc_human()      # ponytail: no decimation, ~14k tris; decimate if the budget holds after the look is judged
        fix_thumbs(h, rig)
        return h, rig, eyes
    macro = dict(MACRO)
    macro.update(ACTIVE.get("macro", {}))
    h = HumanService.create_human(scale=0.1, macro_detail_dict=macro, feet_on_ground=True)
    # Detail targets on top of the macros, before the rig is fitted to the shape.
    for name, w in ACTIVE.get("targets", {}).items():
        path = TargetService.target_full_path(name.split("/")[-1])
        if path is None or name.split("/")[0] not in path:
            raise SystemExit(f"no MakeHuman target {name}")
        TargetService.load_target(h, path, weight=w)
    rig = HumanService.add_builtin_rig(h, "game_engine")
    TargetService.bake_targets(h)

    # Drop every modifier (mask, armature); the armature goes back on later.
    for m in list(h.modifiers):
        h.modifiers.remove(m)

    # Keep the body and the eyeballs; everything else is helper geometry.
    keep_idx = {h.vertex_groups[g].index for g in KEEP_GROUPS}
    bm = bmesh.new()
    bm.from_mesh(h.data)
    deform = bm.verts.layers.deform.active
    doomed = [v for v in bm.verts if not any(gi in keep_idx and w > 0.5 for gi, w in v[deform].items())]
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(h.data)
    bm.free()

    # Eye height in MakeHuman's own frame, before the turn.
    eye_z = vertex_group_centroid(h, "helper-l-eye").z

    # Front -Y -> +Y (a half turn about Z) and eyes to EYE: same matrix on the
    # mesh data and on the armature's bones, so weights stay valid.
    s = ACTIVE.get("eye", EYE) / eye_z
    M = Matrix.Diagonal((s, s, s, 1.0)) @ Matrix.Rotation(math.pi, 4, "Z")
    h.data.transform(M)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    rig.data.transform(M)
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in (h, rig):
        o.matrix_world = Matrix.Identity(4)
    h.parent = rig
    h.matrix_parent_inverse = Matrix.Identity(4)

    # The eyes, in the final frame, before their helper groups go, and the
    # eyeball's radius (eye targets change it).
    eyes = (vertex_group_centroid(h, "helper-l-eye"), vertex_group_centroid(h, "helper-r-eye"))
    gi = h.vertex_groups["helper-l-eye"].index
    ball = [v.co for v in h.data.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    # The helper's mean radius includes its cornea bulge: x EYEBALL_FIT is
    # the ball that sits under the lids (14.5 mm on the default eye).
    ACTIVE["_eye_r"] = sum((c - eyes[0]).length for c in ball) / len(ball) * EYEBALL_FIT
    gis = {h.vertex_groups[g].index for g in ("helper-l-eye", "helper-r-eye")}
    ACTIVE["_eyeball"] = [any(g.group in gis and g.weight > 0.5 for g in v.groups) for v in h.data.vertices]
    print(f"eyeball radius {ACTIVE['_eye_r'] * 1000:.2f} mm")

    # Only bone groups survive (MPFB adds helper/joint groups too).
    bones = {b.name for b in rig.data.bones}
    if ACTIVE.get("lod") and "lips" in h.vertex_groups:
        h.vertex_groups["lips"].name = "_lips"      # lod_decimate keeps them; "_" groups are not bones
        h.vertex_groups["ears"].name = "_ears"      # painted (skin.py) and kept smoother in decimation
        h.vertex_groups["scalp"].name = "_scalp"    # (no longer painted: skin.paint_hairline draws the line)
    for g in list(h.vertex_groups):
        if g.name not in bones and not g.name.startswith("_"):
            h.vertex_groups.remove(g)

    if not decimate:                     # armor.py cuts panels from the clean quads
        fix_thumbs(h, rig)
        h.name = "human"
        return h, rig, eyes
    # fix_thumbs after decimating: the decimator would otherwise pick different
    # edges all over the body (and move the hand mounts) for a thumb edit
    if ACTIVE.get("lod"):
        paint_skin(h, eyes, rig)
        lod_decimate(h, eyes)
        fix_thumbs(h, rig)
        new_eyeballs(h, eyes)
        h.name = "human"
        return h, rig, eyes
    # Decimate to budget; vertex groups are interpolated through it.
    tris = sum(len(p.vertices) - 2 for p in h.data.polygons)
    dec = h.modifiers.new("decimate", "DECIMATE")
    dec.ratio = min(1.0, BODY_TRIS / tris)
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.modifier_apply(modifier=dec.name)
    fix_thumbs(h, rig)
    new_eyeballs(h, eyes)
    h.name = "human"
    return h, rig, eyes


def eye_r():
    return ACTIVE.get("_eye_r", EYEBALL_R)


def skin_faces(h, eyes):
    """Full-resolution faces the painted skin covers: head and neck down to
    a little under the collar line (the cut comes later), not the eyeballs."""
    dom = dominant_bones(h)
    r = eye_r() + 0.001
    ball = ACTIVE["_eyeball"]
    out = []
    for p in h.data.polygons:
        bones = [dom[v] for v in p.vertices]
        b = max(set(bones), key=bones.count)
        c = p.center
        out.append(b in ("head", "neck_01") and collar_side(c, eyes[0]) > -0.015
                   and min((c - e).length for e in eyes) > r and not any(ball[i] for i in p.vertices))
    return out


def paint_skin(h, eyes, rig):
    base = ACTIVE.get("materials", {}).get("skin", MATERIALS["skin"][0])
    female = ACTIVE.get("macro", {}).get("gender", MACRO["gender"]) < 0.5
    # The gloves (dress(): every face whose dominant bone is a hand or finger).
    dom = dominant_bones(h)
    glove = []
    for p in h.data.polygons:
        bones = [dom[v] for v in p.vertices]
        b = max(set(bones), key=bones.count)
        glove.append(bool(b) and b.startswith(FINGER_BONES))
    knuckles = []
    for side in ("r", "l"):
        dorsal = -palm_normal(rig, side)
        for f in ("index", "middle", "ring", "pinky"):
            for j, r in (("01", 0.012), ("02", 0.008), ("03", 0.006)):
                m = pb(rig, f"{f}_{j}_{side}").matrix
                knuckles.append((tuple(m.translation), tuple(dorsal), r, tuple(m.col[1].xyz.normalized())))
    skinpaint.paint(h, eyes, eye_r(), base, female, skin_faces(h, eyes), ACTIVE["_eyeball"],
                    glove, ACTIVE.get("materials", {}).get("glove", MATERIALS["glove"][0]), knuckles,
                    brow=ACTIVE.get("paint_brows"), hairline=ACTIVE.get("hairline"))


EYEBALL_TRIS = 2 * (16 * 10 * 2 + 2 * 16)     # new_eyeballs(): two 16x12 UV spheres
CAP_TRIS = 230                                # split()+cap(): the chest line's bisect (~110) and the caps -- neck and shoulders on `chest`, the chest line on `torso` (~100) -- measured on `lod` bodies


def lod_decimate(h, eyes):
    """Decimate with the budget spent on the face: the eyeballs go first
    (they come back as clean spheres -- deleting them after decimation by
    distance took eyelid faces with them at head resolution), then one
    collapse pass where a vertex group makes head edges LOD_FACTOR times
    costlier to collapse than torso ones, hands in between. The total lands
    on BUDGET less what the eyeballs will add."""
    bm = bmesh.new()
    bm.from_mesh(h.data)
    doomed = [f for f in bm.faces if min((f.calc_center_median() - e).length for e in eyes) < eye_r() + 0.001]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(h.data)
    bm.free()
    g = h.vertex_groups.new(name="_lod")
    lips = h.vertex_groups["_lips"].index if "_lips" in h.vertex_groups else -1
    ears = h.vertex_groups["_ears"].index if "_ears" in h.vertex_groups else -1
    for v, b in zip(h.data.vertices, dominant_bones(h)):
        part = "head" if b in ("head", "neck_01") else "hand" if b and b.startswith(FINGER_BONES) else None
        # Eyelids and lips are what a face reads by: kept longest of all.
        if part == "head" and (min((v.co - e).length for e in eyes) < 0.032
                               or any(x.group == lips and x.weight > 0.3 for x in v.groups)):
            part = "feature"
        elif part == "head" and any(x.group == ears and x.weight > 0.3 for x in v.groups):
            part = "ear"
        g.add([v.index], LOD_WEIGHT.get(part, 1.0), "REPLACE")
    want = BUDGET - EYEBALL_TRIS - CAP_TRIS - 40
    tris = sum(len(p.vertices) - 2 for p in h.data.polygons)

    def collapse(obj, factor):
        dec = obj.modifiers.new("decimate", "DECIMATE")
        dec.ratio = min(1.0, want / tris)
        dec.vertex_group = "_lod"
        dec.vertex_group_factor = factor
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=dec.name)

    def head_tris(obj):
        dom = dominant_bones(obj)
        return sum(len(p.vertices) - 2 for p in obj.data.polygons
                   if sum(part_of(dom[i]) == "head" for i in p.vertices) * 2 > len(p.vertices))

    # The factor that lands the head on HEAD_TRIS: bisect on trial copies.
    # Measured on a sphere: a LOWER weight is collapsed later, 0 never; the
    # factor grades it (0.01 mild .. 10 total). Bisect on its log.
    lo, hi = -5.0, 1.0
    for _ in range(8):
        f = 10 ** ((lo + hi) / 2)
        t = h.copy()
        t.data = h.data.copy()
        bpy.context.scene.collection.objects.link(t)
        collapse(t, f)
        n = head_tris(t)
        bpy.data.objects.remove(t, do_unlink=True)
        print(f"LOD factor {f:.2e}: head {n}")
        lo, hi = ((lo + hi) / 2, hi) if n < HEAD_TRIS else (lo, (lo + hi) / 2)
    collapse(h, 10 ** ((lo + hi) / 2))
    smooth_ears(h)
    for name in ("_lod", "_lips", "_ears", "_scalp"):
        if name in h.vertex_groups:
            h.vertex_groups.remove(h.vertex_groups[name])
    collar(h, eyes[0])
    print(f"LOD {tris} -> {sum(len(p.vertices) - 2 for p in h.data.polygons)} tris (want {want}), head {head_tris(h)}")


def smooth_ears(h):
    """The decimated concha is a few big triangles at steep angles to their
    smoothed normals: under a key light each self-shadows whole (the
    shadow terminator) and shades as a dark triangle. Relax the ear's inner
    vertices -- the outline seen from the side (vertices within EAR_RIM of
    the side-view hull) stays put -- until the folds are gentle enough. The
    painted AO (baked from the dense ear) carries the folds."""
    if "_ears" not in h.vertex_groups:
        return
    from mathutils.geometry import convex_hull_2d
    gi = h.vertex_groups["_ears"].index
    bm = bmesh.new()
    bm.from_mesh(h.data)
    bm.verts.ensure_lookup_table()
    ear = [bm.verts[v.index] for v in h.data.vertices
           if any(g.group == gi and g.weight > 0.6 for g in v.groups)]
    ear = [v for v in ear if not v.is_boundary]
    for side in (1, -1):
        vs = [v for v in ear if v.co.x * side > 0]
        if len(vs) < 4:
            continue
        pts = [(v.co.y, v.co.z) for v in vs]
        hull = [pts[i] for i in convex_hull_2d(pts)]
        edges = list(zip(hull, hull[1:] + hull[:1]))

        def to_hull(p):
            best = 1e9
            for (ay, az), (by, bz) in edges:
                dy, dz = by - ay, bz - az
                t = max(0.0, min(1.0, ((p[0] - ay) * dy + (p[1] - az) * dz) / max(dy * dy + dz * dz, 1e-12)))
                best = min(best, math.hypot(p[0] - ay - t * dy, p[1] - az - t * dz))
            return best
        inner = [v for v, p in zip(vs, pts) if to_hull(p) > EAR_RIM]
        for _ in range(EAR_SMOOTH):
            bmesh.ops.smooth_vert(bm, verts=inner, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(h.data)
    bm.free()


EAR_SMOOTH = 12      # relax passes over the concha (2 left terminator triangles)
EAR_RIM = 0.002      # m: the side-view outline kept
COLLAR = (0.165, 0.25)     # under the eyes at the throat; rises this much per metre toward the nape


def collar_side(c, eye):
    """> 0 above the collar line (skin), < 0 under it (suit)."""
    return c.z - (eye.z - COLLAR[0] + COLLAR[1] * (eye.y - c.y))


def collar(h, eye):
    """Cut the neck along the collar plane so the suit's edge is a clean
    line, not the decimated faces' stair steps."""
    n = Vector((0.0, COLLAR[1], 1.0)).normalized()
    co = Vector((0.0, eye.y, eye.z - COLLAR[0]))
    bm = bmesh.new()
    bm.from_mesh(h.data)
    near = [f for f in bm.faces if abs(collar_side(f.calc_center_median(), eye)) < 0.03 and f.calc_center_median().z > eye.z - 0.3]
    geom = list({v for f in near for v in f.verts}) + list({e for f in near for e in f.edges}) + near
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=n)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(h.data)
    bm.free()


FINGER_BONES = ("hand", "thumb", "index", "middle", "ring", "pinky")


EYEBALL_FIT = 0.926    # measured: 14.5 mm ball / 15.66 mm mean helper radius
EYEBALL_R = 0.0145     # MakeHuman's eyeball, measured: every face within 1.6 cm of an eye centre


def new_eyeballs(h, eyes):
    """Decimation leaves each eyeball a handful of big triangles (the iris was
    one jagged one). Swap them for clean spheres, pole forward (+Y) so the
    iris dress() paints is a round cap, rigid on the head bone."""
    bm = bmesh.new()
    bm.from_mesh(h.data)
    doomed = [f for f in bm.faces if min((f.calc_center_median() - e).length for e in eyes) < eye_r() + 0.0015]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    deform = bm.verts.layers.deform.verify()
    head = h.vertex_groups["head"].index
    for e in eyes:
        M = Matrix.Translation(e) @ Matrix.Rotation(-math.pi / 2, 4, "X")   # +Z pole -> +Y
        ball = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=eye_r(), matrix=M)
        for v in ball["verts"]:
            v[deform][head] = 1.0
        if ACTIVE.get("lod"):
            skinpaint.eye_uvs(bm, {f for v in ball["verts"] for f in v.link_faces}, e)
    bm.to_mesh(h.data)
    bm.free()


def vertex_group_centroid(obj, name):
    gi = obj.vertex_groups[name].index
    pts = [v.co for v in obj.data.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    return sum(pts, Vector()) / len(pts)


def dominant_bones(obj):
    """Per vertex, the bone with the largest weight."""
    names = {g.index: g.name for g in obj.vertex_groups}
    out = []
    for v in obj.data.vertices:
        best = max((g for g in v.groups if not names.get(g.group, "_").startswith("_")),
                   key=lambda g: g.weight, default=None)
        out.append(names.get(best.group) if best else None)
    return out


ARM_BONES = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
LEG_BONES = ("thigh", "calf", "foot", "ball")


def part_of(bone):
    """By dominant bone; split() then re-cuts the trunk level into chest/torso/legs."""
    if bone is None:
        return "torso"
    if bone in ("head", "neck_01"):
        return "head"
    if bone.startswith(ARM_BONES):
        return "arms"
    if bone.startswith(LEG_BONES):
        return "legs"
    return "torso"



def normalise_ubc_skin(h):
    """The Vanguard's painted skin at skin.01 (GDD "Skin and suit colours
    (Phase 21)"): one palette id must be one skin on both models, and the
    client only ever multiplies by a factor <= 1, so the albedo's own tone
    has to be the lightest. Per channel, the 90th percentile of the
    skin-coloured texels (r > g > b, lit) is taken as the pack's base tone
    and the whole map is scaled to put it on SKIN_01 (sRGB, as stored),
    written beside the build output -- the vendored file is never touched.
    The material is renamed `skin` and the eyes `eye`, so the manifest's
    surfaces read as the Colonist's and the client finds them by name."""
    import numpy as np
    for m in h.data.materials:
        if not m:
            continue
        if m.name.startswith("MI_Eyes"):
            m.name = "eye"
            continue
        if not m.name.startswith("MI_Superhero"):
            continue
        node = next(n for n in m.node_tree.nodes
                    if n.type == "TEX_IMAGE" and n.image and n.image.colorspace_settings.name == "sRGB")
        img = node.image
        w, hgt = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(hgt, w, 4)
        rgb = px[..., :3]
        mask = (rgb[..., 0] > rgb[..., 1]) & (rgb[..., 1] > rgb[..., 2]) & (rgb[..., 0] > 0.3) & (px[..., 3] > 0.5)
        base = np.percentile(rgb[mask], 90, axis=0)
        scale = np.array(SKIN_01, dtype=np.float32) / base
        rgb[...] = np.clip(rgb * scale, 0.0, 1.0)
        after = np.percentile(rgb[mask], 90, axis=0)
        print(f"ubc skin: base {tuple(round(float(b), 3) for b in base)} scale {tuple(round(float(x), 3) for x in scale)} "
              f"-> {tuple(round(float(a), 3) for a in after)} ({int(mask.sum())} texels)")
        out_dir = os.path.join(ART, "build", "tex")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, ACTIVE["_id"] + "_skin.png")
        new = bpy.data.images.new(os.path.basename(out), w, hgt, alpha=True)
        new.colorspace_settings.name = "sRGB"
        new.pixels = px.ravel().tolist()
        new.filepath_raw = out
        new.file_format = "PNG"
        new.save()
        node.image = new
        m.name = "skin"

def dress(h, eye_l, eye_r):
    """Material per face from its dominant bone and where it is. The
    undersuit runs from the jaw line down; armor adds the detail, so there
    are no painted seams (bands on decimated triangles read as tears)."""
    base = len(h.data.materials)            # an imported body (UBC) keeps its own slots first
    eye_r_ = ACTIVE.get("_eye_r", EYEBALL_R)   # (eye_r is the right eye here)
    for n in MATERIALS:
        h.data.materials.append(material(n))
    idx = {n: base + i for i, n in enumerate(MATERIALS)}
    dom = dominant_bones(h)
    head_pts = [v.co for v, b in zip(h.data.vertices, dom)          # not the eyeballs: their dense
                if b == "head" and min((v.co - eye_l).length, (v.co - eye_r).length) > 0.016]   # spheres pull the hairline
    hc = sum(head_pts, Vector()) / len(head_pts)       # skull centre: hair is measured from here
    for p in h.data.polygons:
        c = p.center
        bones = [dom[v] for v in p.vertices]
        b = max(set(bones), key=bones.count)
        r = c - hc
        if ACTIVE.get("ubc") and b == "head":
            continue                                     # the pack's textured skin, eyes, brows and hair
        if (c - eye_l).length < eye_r_ + 0.0007 or (c - eye_r).length < eye_r_ + 0.0007:
            # Every face this close is eyeball (r ~0.0145). One dark colour
            # over the whole ball read as an empty socket in game; the front
            # cap (within ~25 degrees of straight ahead, +Y) is the iris.
            e = eye_l if (c - eye_l).length < (c - eye_r).length else eye_r
            m = "eye" if (c - e).normalized().y > 0.9 else "sclera"
        elif ACTIVE.get("lod") and b in ("head", "neck_01"):
            # The undersuit's collar: a clean line cut by collar() in lod_decimate.
            # (A painted lip -- MakeHuman's `lips` group -- read as a smudge:
            # its faces run past the vermilion. The geometry carries the mouth.)
            m = "suit" if collar_side(c, eye_l) < 0 else "skin"
        elif b == "head":
            # Short hair: the crown, and the back of the skull above the nape.
            hair = ACTIVE.get("hair", True)
            if hair is True:
                m = "hair" if (r.z > 0.045 and r.y < 0.07) or (r.z > -0.03 and r.y < -0.03) else "skin"
            elif hair == "topknot":
                m = "hair" if (r.z > 0.07 and abs(r.x) < 0.03 and -0.06 < r.y < 0.02) else "skin"
            else:
                m = "skin"
        elif b and b.startswith(("hand", "thumb", "index", "middle", "ring", "pinky")):
            m = "glove"
        elif (b and b.startswith(("foot", "ball"))) or c.z < 0.13:
            m = "boot"
        else:
            m = "suit"
        p.material_index = idx[m]
    if ACTIVE.get("lod"):
        skinpaint.dress_eyes([material("eye"), material("sclera")],
                             ACTIVE.get("materials", {}).get("eye", MATERIALS["eye"][0]), TEX_DIR, ACTIVE["_id"])


TEX_DIR = os.path.join(ART, "build", "tex")     # the baked maps (the glb embeds its own copy)


CHEST_DROP = 0.40     # the mid-chest cut: this far below the eye (GDD "First-person body, in the world")


def chest_line(h):
    """z (h's local frame) of the flat mid-chest cut. Every face crossing it
    is bisected first, so `chest` and `torso` meet on one exactly level
    ring: no teeth to tidy, a flat cap, chest bottom == torso top."""
    return (h.matrix_world.inverted() @ Vector((0, 0, ACTIVE.get("eye", EYE) - CHEST_DROP))).z


def bisect_chest(h, z):
    """Split the trunk's faces (not the arms' or head's: their ring sits
    above the line, and an arm hanging at the side must not gain a seam)
    on the plane z. Weights and UVs are interpolated on the new vertices."""
    dom = dominant_bones(h)
    bm = bmesh.new()
    bm.from_mesh(h.data)
    bm.verts.ensure_lookup_table()
    trunk = [f for f in bm.faces
             if all(part_of(dom[v.index]) in ("torso", "legs") for v in f.verts)
             and min(v.co.z for v in f.verts) < z < max(v.co.z for v in f.verts)]
    geom = list({e for f in trunk for e in f.edges}) + trunk + list({v for f in trunk for v in f.verts})
    before = sum(len(f.verts) - 2 for f in bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1), dist=1e-5)
    # A quad cut across two neighbouring edges leaves a pentagon: tangents
    # (the normal map) want tris and quads only.
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4],
                          quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(h.data)
    after = sum(len(f.verts) - 2 for f in bm.faces)
    bm.free()
    print(f"split: chest line bisects {len(trunk)} faces, +{after - before} tris")


def split(h, rig):
    """`head`, `arms`, `chest` and `legs` off into their own meshes; the
    rest is `torso`. Phase 19 (GDD "First-person body, in the world"):
    remote players draw all five; the local player draws `torso` and
    `legs` through the near-cut material, so looking down shows the
    capped mid-chest, the thighs and the feet."""
    # The chest line is a true plane cut, made before the bone weights are
    # read (the new vertices carry interpolated weights).
    chest = chest_line(h)
    bisect_chest(h, chest)
    # The whole body's smooth normals, kept per vertex: the cut parts are
    # shaded with them (keep_normals), so no seam or sliver shades on its own.
    vn = h.data.attributes.new("_vn", "FLOAT_VECTOR", "POINT")
    vn.data.foreach_set("vector", [c for v in h.data.vertex_normals for c in v.vector])
    dom = dominant_bones(h)
    # The waist cut is LEVEL, at the hip joints (the thighs' heads), not
    # the pelvis/thigh weight border: that border runs down the groin
    # crease, two rings that leave the buttocks on the torso. Level, it is
    # one ring round the hips, one flat cap, and looking down sees the
    # thighs from the top.
    inv = h.matrix_world.inverted()
    cut = sum((inv @ (rig.matrix_world @ rig.data.bones[b].head_local)).z for b in ("thigh_l", "thigh_r")) / 2
    label = []
    for p in h.data.polygons:
        bones = [dom[v] for v in p.vertices]
        part = part_of(max(set(bones), key=bones.count))
        if part in ("torso", "legs"):
            part = "legs" if p.center.z < cut else "chest" if p.center.z > chest else "torso"
        label.append(part)
    # A face with most of its edges on a part it hands teeth to, or a corner
    # no other face of its own part holds, is a tooth of the ragged cut: it
    # goes to that part. The drawn side gives: the chest to the head and arms
    # (third person sees the neck and shoulders), the legs to the torso (the
    # local player looks down at the waist). The chest line needs none: it
    # was bisected flat, and moving a face across it would only make teeth.
    # Two passes: more would start eating along a diagonal cut.
    gives = {"chest": ("head", "arms"), "torso": ("head", "arms"), "legs": ("torso",)}
    faces_of = {}
    for p in h.data.polygons:
        for k in p.edge_keys:
            faces_of.setdefault(k, []).append(p.index)
    fan = {}
    for p in h.data.polygons:
        for v in p.vertices:
            fan.setdefault(v, []).append(p.index)
    for _ in range(2):
        moved = {}
        for p in h.data.polygons:
            own = label[p.index]
            if own not in gives:
                continue
            n = {}
            for k in p.edge_keys:
                for q in faces_of[k]:
                    if q != p.index and label[q] in gives[own]:
                        n[label[q]] = n.get(label[q], 0) + 1
            for part, c in n.items():
                if c * 2 > len(p.vertices):
                    moved[p.index] = part
            # A spike: a decimation sliver reaching out along the shoulder.
            for v in p.vertices:
                others = [label[q] for q in fan[v] if q != p.index]
                if others and own not in others:
                    best = max(set(others), key=others.count)
                    if best in gives[own]:
                        moved[p.index] = best
        for i, part in moved.items():
            label[i] = part
        print(f"split: {len(moved)} teeth moved")
    # The arms' ring must sit wholly above the chest line, or the torso's
    # top ring would run into an armpit hole and cap as one.
    pit = min((min(h.data.vertices[v].co.z for v in p.vertices) for p in h.data.polygons
               if label[p.index] == "arms" and any(label[q] in ("chest", "torso")
                                                   for k in p.edge_keys for q in faces_of[k])), default=chest + 1)
    print(f"split: waist cut at z {cut:.3f} (hip joints), chest line at z {chest:.3f}, lowest armpit z {pit:.3f}")
    if pit < chest + 0.005:
        raise SystemExit(f"split: the armpit (z {pit:.3f}) reaches the chest line (z {chest:.3f})")
    ids = ("torso", "legs", "head", "arms", "chest")
    tag = h.data.attributes.new("_part", "INT", "FACE")      # survives separate(), unlike indices
    tag.data.foreach_set("value", [ids.index(x) for x in label])
    parts = {}
    for name in ("head", "arms", "legs", "chest"):
        bpy.ops.object.select_all(action="DESELECT")
        h.select_set(True)
        bpy.context.view_layer.objects.active = h
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        tag = h.data.attributes["_part"].data
        for p in h.data.polygons:
            p.select = tag[p.index].value == ids.index(name)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        new = [o for o in bpy.context.selected_objects if o != h][0]
        new.name = name
        new.data.name = name
        parts[name] = new
    h.name = "torso"
    h.data.name = "torso"
    parts["torso"] = h
    for o in parts.values():
        o.data.attributes.remove(o.data.attributes["_part"])
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.shade_smooth()
    # `chest` closes its neck and shoulders and stays OPEN at the chest
    # line (remote players see the torso beneath it; the local player hides
    # the chest). `torso` is capped at the chest line -- the solid suit face
    # the local player looks down at -- and OPEN at the hips (the legs are
    # drawn beneath it). `legs` is open at the waist, as before.
    n0 = {n: len(o.data.polygons) for n, o in parts.items()}
    print("caps", cap(parts["chest"], open_at=(chest,)), "tris on chest,",
          cap(parts["torso"], open_at=(cut,)), "on torso")
    for n, o in parts.items():
        if n in ("chest", "torso", "legs") and not ACTIVE.get("flat"):
            keep_normals(o, n0[n])
        o.data.attributes.remove(o.data.attributes["_vn"])
    return parts


def keep_normals(obj, n0):
    """Every corner of the part's own faces (index < n0) takes the whole
    body's vertex normal (split()'s `_vn`); a cap face (n0 on) keeps its flat
    normal. Cut apart, a part's rim vertices would average only its own
    faces -- and a decimation sliver left alone on the rim (the grunt's
    shoulder folds) would shade flat, and black. Kept, the parts shade as
    the one body did."""
    me = obj.data
    vn = me.attributes["_vn"].data
    loops = [None] * len(me.loops)
    for p in me.polygons:
        for li in p.loop_indices:
            loops[li] = tuple(vn[me.loops[li].vertex_index].vector) if p.index < n0 else tuple(p.normal)
    me.normals_split_custom_set(loops)


def cap(obj, open_at=()):
    """Close a part's open rings -- where split() cut the other parts off --
    with undersuit faces, so no view of a body drawn whole looks into a
    hollow cut. A ring that runs round the body (spans x = 0) within 6 cm
    of a height in `open_at` is left open: the part beneath or above it is
    drawn there. The cap's vertices are the ring's own, so it carries the
    ring's weights. Returns the tris added. (Coincident boundary vertices
    are welded first: UBC's imported mesh is split at its UV seams, which
    breaks each ring into pieces.)"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ring = list({v for e in bm.edges if e.is_boundary for v in e.verts})
    bmesh.ops.remove_doubles(bm, verts=ring, dist=1e-5)
    # Walk each hole by its faces' half-edges (rotating round the vertex to
    # the next open edge), so two rings that touch at a vertex stay two.
    rim = [e for e in bm.edges if e.is_boundary]
    todo = {e.link_loops[0] for e in rim}
    new = []
    kept = set()

    def fill(cycle):
        # The hole runs against its faces' winding: reversed, the cap's normal
        # points out of the part like theirs. (A 3-vertex hole can be the
        # back of a lone torso triangle: no cap.)
        if len(cycle) < 3 or bm.faces.get(cycle):
            return
        xs = [v.co.x for v in cycle]
        mz = sum(v.co.z for v in cycle) / len(cycle)
        if min(xs) < 0 < max(xs) and any(abs(mz - z) < 0.06 for z in open_at):
            kept.update(cycle)
            return
        new.append(bm.faces.new(list(reversed(cycle))))

    while todo:
        start = lp = todo.pop()
        ring = []
        while True:
            ring.append(lp.vert)
            nxt = lp.link_loop_next
            for _ in range(64):
                if nxt.edge.is_boundary:
                    break
                nxt = nxt.link_loop_radial_next.link_loop_next
            else:
                raise SystemExit(f"cap: no open edge round vertex {lp.link_loop_next.vert.index}")
            if nxt is start or len(ring) > len(bm.verts):
                break
            todo.discard(nxt)
            lp = nxt
        # A ring that touches itself is several holes: one face per simple cycle.
        path = []
        for v in ring:
            if v in path:
                i = path.index(v)
                fill(path[i:])
                path = path[:i]
            path.append(v)
        fill(path)
    # A ring far from planar (a decimated collar) can fill with a fold: cap
    # triangles turned against the ring that show through the suit as a dark
    # wedge. Such a cap is fanned from its centre instead.
    rings = {f: (list(f.verts), f.normal.copy()) for f in new}
    res = bmesh.ops.triangulate(bm, faces=new, quad_method="BEAUTY", ngon_method="BEAUTY")
    by = {f: [] for f in rings}
    for t in res["faces"]:
        by[res["face_map"].get(t, t)].append(t)
    new = []
    for f0, tris in by.items():
        verts, nrm = rings[f0]
        if all(t.normal.dot(nrm) > 0.2 for t in tris):
            new += tris
            continue
        bmesh.ops.delete(bm, geom=tris, context="FACES_ONLY")
        f = bm.faces.new(verts)
        new += bmesh.ops.poke(bm, faces=[f], center_mode="MEAN")["faces"]
    suit = next(i for i, m in enumerate(obj.data.materials) if m and m.name == "suit")
    for f in new:
        f.material_index = suit
        f.smooth = True
    # A sharp rim: smooth across it, the cap took the torso's sideways
    # vertex normals and shaded near-black from above.
    for e in rim:
        if not (set(e.verts) & kept):
            e.smooth = False
    bm.to_mesh(obj.data)
    bm.free()
    return len(new)


def bind(obj, rig):
    obj.parent = rig
    obj.matrix_parent_inverse = Matrix.Identity(4)
    mod = obj.modifiers.new("rig", "ARMATURE")
    mod.object = rig


def mount(name, rig, bone, at):
    """An empty on a bone at a world position (the palm)."""
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.parent = rig
    e.parent_type = "BONE"
    e.parent_bone = bone
    bpy.context.view_layer.update()
    e.matrix_world = Matrix.Translation(at)
    return e


def palm(parts, side):
    """Centre of the vertices weighted to hand_<side> (and its fingers' roots)."""
    arms = parts["arms"]
    gi = arms.vertex_groups["hand_" + side].index
    pts = [arms.matrix_world @ v.co for v in arms.data.vertices
           if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    return sum(pts, Vector()) / len(pts)


# ---- posing ---------------------------------------------------------------------
def pb(rig, name):
    return rig.pose.bones[name]


def update():
    bpy.context.view_layer.update()


def rotate_about_head(rig, name, q):
    p = pb(rig, name)
    update()
    m = p.matrix.copy()
    h = m.translation.copy()
    p.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ m
    update()


def swing(rig, name, axis, degrees):
    """Rotate a bone about a WORLD axis through its head (children follow).
    Front is +Y, so about +X a positive angle swings a down-pointing bone
    forward."""
    rotate_about_head(rig, name, Quaternion(Vector(axis).normalized(), math.radians(degrees)))


def aim(rig, name, direction):
    """Point a bone (head -> tail) along a world direction, minimal turn."""
    p = pb(rig, name)
    update()
    cur = (p.matrix.to_3x3() @ Vector((0, 1, 0))).normalized()
    rotate_about_head(rig, name, cur.rotation_difference(Vector(direction).normalized()))


def head_of(rig, name):
    update()
    return pb(rig, name).matrix.translation.copy()


REACH = 0.95            # of the arm's length: past it the elbow locks straight
WRIST_EASE = 60         # degrees a wrist bends before the hold gives instead


def comfortable(rig, side, want, hand=0.03):
    """`want` (a fist's centre), pulled toward the shoulder until the arm
    reaches it with the elbow still bent. Hold targets are written once for
    every body; a body with shorter arms (the Vanguard) takes them nearer
    rather than at full stretch and short of the weapon."""
    S = head_of(rig, "upperarm_" + side)
    d = Vector(want) - S
    most = (pb(rig, "upperarm_" + side).bone.length + pb(rig, "lowerarm_" + side).bone.length) * REACH + hand
    return S + d.normalized() * most if d.length > most else Vector(want)


def reach(rig, side, target, pole, hand_dir=None, toward=None):
    """Two-bone IK: upperarm + lowerarm so the wrist lands on `target`
    (never past REACH: an elbow does not lock), the elbow toward `pole`, the hand along hand_dir.
    `toward` is where the knuckles will point: the elbow then swings round
    from `pole` to wherever the forearm comes nearest that line, so the wrist
    is asked for as little as the hold allows (an elbow held at one fixed
    pole folded wrists past 100 degrees on lowered and aimed guns)."""
    up, lo, ha = "upperarm_" + side, "lowerarm_" + side, "hand_" + side
    S = head_of(rig, up)
    l1 = pb(rig, up).bone.length
    l2 = pb(rig, lo).bone.length
    d = Vector(target) - S
    dist = max(1e-3, min(d.length, (l1 + l2) * REACH))
    dn = d.normalized()
    cos_a = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))
    a = math.acos(cos_a)
    pv = Vector(pole)
    pn = (pv - dn * pv.dot(dn))
    pn = pn.normalized() if pn.length > 1e-6 else Vector((0, 0, -1))
    wrist = S + dn * dist
    at = lambda p: S + dn * math.cos(a) * l1 + p * math.sin(a) * l1
    if toward is not None:
        t = Vector(toward).normalized()
        # 5 degree steps and a smooth cost: the choice moves smoothly from
        # key to key. Turning away from the authored pole costs a little, so
        # a wrist already at ease leaves the elbow where the pose put it.
        # The elbow stays under the hand: a raised elbow brings the forearm
        # into a first-person frame from its side, across the view.
        def cost(deg_):
            e = at(Quaternion(dn, math.radians(deg_)) @ pn)
            bend = math.degrees((wrist - e).angle(t))
            return max(0.0, bend - WRIST_EASE * 0.5) + 0.2 * abs(deg_) + 1000 * max(0.0, e.z - wrist.z + 0.15)
        pn = Quaternion(dn, math.radians(min(range(-90, 91, 5), key=cost))) @ pn
    aim(rig, up, at(pn) - S)
    aim(rig, lo, wrist - head_of(rig, lo))
    if hand_dir is not None:
        aim(rig, ha, hand_dir)


def arms_down(rig):
    """From MakeHuman's A-pose to arms hanging at the sides, fingers relaxed."""
    for side, sx in (("r", 1), ("l", -1)):
        aim(rig, "upperarm_" + side, (0.18 * sx, 0.02, -1))
        aim(rig, "lowerarm_" + side, (0.08 * sx, 0.12, -1))
        aim(rig, "hand_" + side, (0.05 * sx, 0.10, -1))
        curl(rig, side, CURL * 0.35)


FINGERS = ("index", "middle", "ring", "pinky")
CURL = 35   # degrees per finger segment for a grip (positive closes toward the palm, +Z)


def flex(rig, name, palm, degrees):
    """Bend one finger segment toward the palm: about its own hinge, the axis
    perpendicular to the segment and the palm normal. (One shared axis -- the
    hand bone's X, ~40 degrees off the knuckle row -- fanned the fingers
    sideways instead of closing them.)"""
    update()
    d = (pb(rig, name).matrix.to_3x3() @ Vector((0, 1, 0))).normalized()
    axis = d.cross(palm)
    if axis.length > 1e-6:
        swing(rig, name, axis, degrees)


def curl(rig, side, degrees, thumb=None):
    """Close the fingers, knuckle first, each segment about its own hinge."""
    curl_each(rig, side, (degrees,) * 4, thumb if thumb is not None else 0)


def hand_frame(rig, side):
    """The hand's knuckle direction (wrist -> middle-finger base) and palm
    normal, world. The palm is the hand bone's +Z: checked by handedness (a
    right hand, fingers forward, +Z down, has its thumb toward the body).
    Taking -Z mirrored every grip: pinky over index on the pistol grip, the
    fingers closing backwards."""
    update()
    h = pb(rig, "hand_" + side)
    k = (pb(rig, "middle_01_" + side).matrix.translation - h.matrix.translation).normalized()
    return k, palm_normal(rig, side)


def palm_normal(rig, side):
    """World palm normal. MakeHuman: the hand bone's +Z (every grip was
    tuned on it; the knuckle row is ~40 degrees off it). UBC's hand axes
    differ, so there it comes from the knuckle row: a right hand, fingers
    forward with the index toward -X (thumb side, toward the body), palm
    down, has knuckles x (index - pinky) = +Z, so the palm is its negative;
    a left hand is the mirror."""
    update()
    if not ACTIVE.get("ubc"):
        return (pb(rig, "hand_" + side).matrix.to_3x3() @ Vector((0, 0, 1))).normalized()
    h = pb(rig, "hand_" + side).matrix.translation
    k = pb(rig, "middle_01_" + side).matrix.translation - h
    v = pb(rig, "index_01_" + side).matrix.translation - pb(rig, "pinky_01_" + side).matrix.translation
    n = k.cross(v).normalized()
    return -n if side == "r" else n


def frame(fwd, up):
    f = Vector(fwd).normalized()
    u = (Vector(up) - f * Vector(up).dot(f)).normalized()
    return Matrix((f, u, f.cross(u))).transposed()


def orient_hand(rig, side, fwd, palm):
    """Turn the hand so its knuckles point along `fwd` and its palm faces
    `palm` (both world), about the wrist."""
    k, p = hand_frame(rig, side)
    rotate_about_head(rig, "hand_" + side, (frame(fwd, palm) @ frame(k, p).inverted()).to_quaternion())


def rest_fingers(rig, side):
    for f in FINGERS + ("thumb",):
        for seg in ("01", "02", "03"):
            n = f"{f}_{seg}_{side}"
            if n in rig.pose.bones:
                pb(rig, n).matrix_basis = Matrix.Identity(4)
    update()


def close_finger(rig, name, side, palm, degrees):
    """Bend one finger's three segments (degrees each, knuckle first) about
    ONE hinge, taken off the straight finger. Re-deriving the hinge per
    segment from the palm normal (flex) goes wrong past a right angle at the
    knuckle: the segment then lies along that normal and the tip splays out
    sideways -- claw hands on every tight grip."""
    update()
    d = (pb(rig, f"{name}_01_{side}").matrix.to_3x3() @ Vector((0, 1, 0))).normalized()
    hinge = d.cross(palm)
    if hinge.length < 1e-6:
        return
    for seg, deg_ in zip(("01", "02", "03"), degrees):
        swing(rig, f"{name}_{seg}_{side}", hinge, deg_)


def fist(rig, side):
    """A closed fist on any hand: each finger curls until its tip is as near
    the palm's centre as it gets. Fixed angles suit one body's fingers: on
    the Vanguard female (longer fingers, set wider) the last two hung open
    under the fist."""
    palm = palm_normal(rig, side)
    at = mount_at(rig, side)
    for f in FINGERS:
        best = None
        for k in range(14, 27):                       # 0.70 .. 1.30 of a 75/95/60 curl
            for seg in ("01", "02", "03"):
                pb(rig, f"{f}_{seg}_{side}").matrix_basis = Matrix.Identity(4)
            close_finger(rig, f, side, palm, (75 * k / 20, 95 * k / 20, 60 * k / 20))
            update()
            tip = pb(rig, f"{f}_03_{side}")
            miss = (tip.matrix.translation + tip.matrix.to_3x3() @ Vector((0, tip.bone.length, 0)) - at).length
            if best is None or miss < best[0]:
                best = (miss, k)
        for seg in ("01", "02", "03"):
            pb(rig, f"{f}_{seg}_{side}").matrix_basis = Matrix.Identity(4)
        close_finger(rig, f, side, palm, (75 * best[1] / 20, 95 * best[1] / 20, 60 * best[1] / 20))
    wrap_thumb(rig, side)


def curl_each(rig, side, degrees, thumb):
    """curl() with a per-finger amount (index first): a trigger finger lies
    straighter than the three wrapped round the grip."""
    update()
    palm = palm_normal(rig, side)
    for f, deg_ in zip(FINGERS, degrees):
        close_finger(rig, f, side, palm, (deg_,) * 3)
    for seg in ("01", "02", "03"):
        flex(rig, f"thumb_{seg}_{side}", palm, thumb * (0.6 if seg == "01" else 1.0))


def mount_at(rig, side):
    update()
    return bpy.data.objects["hand." + side].matrix_world.translation.copy()


def grip(rig, side, want, fwd, palm, pole, fingers, thumb):
    """Put the hand's MOUNT (palm/fist centre) on `want`: solve the arm for a
    wrist target, orient and close the hand, measure where the mount landed,
    move the wrist target by the miss, repeat."""
    want = comfortable(rig, side, want)
    target = Vector(want) - Vector(fwd).normalized() * 0.07
    for _ in range(5):
        rest_fingers(rig, side)
        reach(rig, side, target, pole, toward=fwd)
        orient_hand(rig, side, fwd, palm)
        curl_each(rig, side, fingers, thumb)
        miss = Vector(want) - mount_at(rig, side)
        if miss.length < 0.002:
            break
        target += miss


def lay_thumb(rig, side, direction):
    """Point the thumb's last two segments along a world direction (a slight
    bend kept at the tip)."""
    d = Vector(direction).normalized()
    aim(rig, "thumb_02_" + side, d)
    aim(rig, "thumb_03_" + side, d)
    palm = palm_normal(rig, side)
    flex(rig, "thumb_03_" + side, palm, 15)


def wrap_thumb(rig, side):
    """Lay the thumb across the closed index finger, toward its last joint.
    (flex() bends a thumb about the FINGERS' hinge, which swings it out along
    the palm normal: a thumb standing off every fist.)"""
    lay_thumb(rig, side, head_of(rig, f"index_03_{side}") - head_of(rig, f"thumb_02_{side}"))


# The rifle's contact points, in its own frame (tools/gun_holds.py): `fore`
# sits this far from `grip`, along the barrel and up.
FORE_ALONG = 0.295
FORE_UP = 0.055
BLADE = 25          # degrees the chest turns for a two-handed hold


def rifle(rig, G, forward, pole_r=(0.6, -0.3, -0.8), pole_l=(-0.7, 0.2, -0.7)):
    """Both hands ON the gun: the right fist round the pistol grip at G
    (index along the trigger), the left palm up under the fore-end. The
    client puts the gun's `grip` on hand.r and its `fore` on hand.l, so this
    is the whole hold."""
    # Bladed stance: the chest turns right so the left shoulder comes forward
    # (an arm alone cannot reach a fore-end held out in front), the neck and
    # head turn back so the face stays on the target.
    swing(rig, "spine_02", (0, 0, 1), -BLADE * 0.5)
    swing(rig, "spine_03", (0, 0, 1), -BLADE * 0.5)
    swing(rig, "neck_01", (0, 0, 1), BLADE * 0.6)
    swing(rig, "head", (0, 0, 1), BLADE * 0.4)
    f = Vector(forward).normalized()
    up = Vector((0, 0, 1))
    up = (up - f * up.dot(f)).normalized()
    right = f.cross(up)
    # A body whose support arm cannot reach the fore-end from G (the
    # Vanguard: 7 cm short, so the client seated the gun on the right
    # fist and the fore-end floated past an open left hand) gets the
    # whole hold pulled back along the barrel until it can -- both hands
    # on the gun, a little nearer the eye, rather than one.
    # One measured step, not a walk: the IK's shortfall is linear in the
    # pull-back, and every centimetre nearer the eye drops the support hand
    # further under the frame (an 8-step walk took 17 cm and lost it).
    G = Vector(G)
    for _ in range(2):
        # Right: knuckles forward and down the raked grip, palm in toward the gun.
        # The pistol grip runs (nearly) vertically through the fist: knuckles
        # point forward, a little down, so the hand's width lines up with it.
        grip(rig, "r", G, (f - up * 0.25).normalized(), -right, pole_r,
             fingers=(15, 80, 85, 85), thumb=70)
        F = mount_at(rig, "r") + f * FORE_ALONG + up * FORE_UP
        # Left: the fore-end lies ACROSS the palm, fingers under it and up its
        # far side. (Fingers forward along the barrel was a flat hand beside
        # the gun, carrying it like a tray.)
        grip(rig, "l", F, (right + f * 0.6).normalized(), (up + right * 0.2).normalized(), pole_l,
             fingers=(55, 60, 60, 60), thumb=25)
        miss = (F - mount_at(rig, "l")).length
        OFF_WEAPON["l"] = miss
        G = G - f * miss * 1.3
    # Thumbs lie ALONG the gun, not up its side (seen end-on, an upright
    # thumb read far too long): the support thumb runs forward beside the
    # fore-end, the trigger-hand thumb wraps across the left of the grip.
    lay_thumb(rig, "l", (f * 0.7 + up * 0.7 - right * 0.1).normalized())
    lay_thumb(rig, "r", (-right * 0.75 + f * 0.45 - up * 0.25).normalized())


# Grip points (where the right fist closes), body frame (+Y front, Z up,
# eye at 1.70). Shoulders sit at (+-0.20, 0.02, 1.45) and the wrist reaches
# 0.54 m; the fore-end lands 0.30 m down the barrel, so the left hand has to
# be able to get there or the IK clamps it short.
# Seated: the body drops this far (the client's Entities.SitDrop), and the
# first rover's wheel rim relative to the seated eye. In a cockpit the client
# moves the hands to its wheel (Cockpit.cs).
SIT_DROP = 0.45
WHEEL_R, WHEEL_AHEAD, WHEEL_BELOW = 0.17, 0.30, 0.40

# Third person, a compressed ready (pose anatomy pass): the stock in the
# shoulder, the grip at the chest, the muzzle a little down and in -- the
# first-person hold (gun_hold: the same hands on the same gun, the bladed
# stance) seen from outside. Was (0.17, 0.24, 1.12) muzzle UP 18 degrees on
# the old palm grip: with the cradle's support hand the client's stand-in
# rifle tipped and the wrists went to 59-72 with the elbows over them.
AIM3P = dict(G=(0.12, 0.32, 1.34), forward=(-0.10, 1.0, -0.15))
# THE FIRST-PERSON RULE: every fp_* pose puts the hands where the VIEW wants
# them (eye at (0, 0, 1.70), looking down +Y), so the client's framing shift
# is ~0 and the shoulders stay where a body's shoulders are -- 0.25 m under
# the lens and behind it. An arm then always leaves the frame through its
# bottom edge and never ends inside it, on any body at any aspect. Poses
# authored at the belly and lifted 0.16-0.41 m by the client put the
# shoulders at eye height: upper arms across the frame's edges, hidden by a
# dissolve that ate the sleeves (playtests 2026-10-08, -10-11, 2026-11-14).
# The rig prints the shift on every shot (`fp: ... lift=`); keep it under 5 cm.
# Pose anatomy pass: where the client's ViewModel puts the gun (grip point,
# bore), so the elbows baked here are the ones HandIk starts from and the
# arm audit measures what is drawn. The grip sits ~0.34 m ahead of the eye
# and 0.21 under it: nearer (0.17 m, the framing pass) left the firing hand
# no room in front of its own shoulder (forearm rolled 80-110 degrees).
FP_HOLD = dict(G=(0.13, 0.38, 1.46), forward=(-0.01, 1.0, -0.12))   # hip: converged on the crosshair, 7 degrees down (arms pass 3: 0.34 / 1.485 -> 0.38 / 1.46, the client hip gun is further out and lower; char.player.f bent the wrist 50-55. Arms pass 4 tried 0.11 / 0.32 to follow ViewModel 0.20 / 0.52: the in-game wrists did not move (the client IK re-solves the arm) and char.player lost the ring finger off the face, so it stays)
FP_ADS = dict(G=(0.00, 0.30, 1.54), forward=(0.0, 1.0, 0.0))       # sights on the eye line, the grip 0.30 m out (ViewModel SightDistanceRifle 0.325)
FP_LOWER = dict(G=(0.12, 0.34, 1.44), forward=(-0.35, 1.0, -0.30))   # low ready: down and across, the stock still in the shoulder


# The pistol: its `fore` (tools/gun_holds.py) is where the support palm cups
# the firing fist, just under and in front of the grip.
PISTOL_FORE = (-0.02, -0.045)          # (along the barrel, up) from grip


def pistol(rig, G, forward, pole_r=(0.6, -0.4, -0.7), pole_l=(-0.6, -0.4, -0.7)):
    """Two hands on a pistol, square stance: the right fist round the grip,
    the left hand wrapped over the right fingers from below and the left,
    palm toward the gun, thumbs forward along the frame."""
    f = Vector(forward).normalized()
    up = Vector((0, 0, 1))
    up = (up - f * up.dot(f)).normalized()
    right = f.cross(up)
    G = Vector(G)
    for _ in range(3):   # a fixed count, never "until near enough": a hold that corrects on one key and not the next pops
        grip(rig, "r", G, (f - up * 0.25).normalized(), -right, pole_r,
             fingers=(15, 80, 85, 85), thumb=40)
        F = mount_at(rig, "r") + f * PISTOL_FORE[0] + up * PISTOL_FORE[1]
        grip(rig, "l", F, (f - up * 0.35 + right * 0.25).normalized(), (right * 0.85 + up * 0.5).normalized(), pole_l,
             fingers=(70, 75, 75, 75), thumb=25)
        miss = F - mount_at(rig, "l")
        OFF_WEAPON["l"] = miss.length
        G = G - miss                                     # the support hand cannot get there: bring the gun to it
    # Along the frame, not off to the left of it: a pistol is too slim to hide
    # a thumb laid 20 degrees out, and from the eye it read as a pointing finger.
    lay_thumb(rig, "r", (f + up * 0.15 - right * 0.08).normalized())
    # The support hand is a closed cup under the firing fist. (Its thumb laid
    # forward "along the frame" lay along nothing -- the hand sits under the
    # gun -- and read from the eye as a finger pointing off to the left.)
    wrap_thumb(rig, "l")


P_AIM3P = dict(G=(0.08, 0.34, 1.20), forward=(-0.10, 1.0, -0.20))   # third person: pistol at the ready
P_FP_HOLD = dict(G=(0.12, 0.38, 1.455), forward=(-0.02, 1.0, 0.03))   # arms pass 3: 0.36 / 1.47 -> 0.38 / 1.455 (char.player.f right wrist 56 up at 0.36; npc.grunt left 61 back at 0.40)   # elbows bent: forearms clear of the lens   # arms near straight: forearms clear of the eye
P_FP_ADS = dict(G=(0.00, 0.42, 1.58), forward=(0.0, 1.0, 0.02))     # client puts the rear sight 0.42 m out
# Lowered pistol (pose anatomy pass): a two-handed low ready -- both hands
# on it, the muzzle down and ahead, the gun low and near the middle, elbows
# bent, wrists near straight. Was (0.14, 0.28, 1.48) turned 25 degrees
# across: wrists 63-86 flexed with 65-84 sideways.
P_FP_LOWER = dict(G=(0.04, 0.32, 1.32), forward=(-0.05, 1.0, -0.45))


# ---- contact grips (Phase 27) ---------------------------------------------------
# First person holds a gun weapon-first: the client poses the gun and puts each
# hand bone where its `hold.<kind>.<side>` empty lands on the gun's socket
# (`grip` for the right, `fore` for the left; client HandIk), the fingers as
# fp_idle has them. Both come from here, solved ONCE per body and kind against
# the real weapon (tools/gun_holds.py boxes) in the gun's own frame -- x
# right, y down the bore, z up. The hand is PLACED as people hold the thing
# (fist_on_haft: the grip across the palm along the knuckle row, the wrist
# straight, only the seat depth chosen), then each finger closes segment by
# segment until it touches and the thumb is swept to its spot. A free
# search over palm turns found twisted, splayed holds nobody uses (playtest
# 2026-12-19). Contact, not fixed angles, for the fingers: hand sizes differ.
# (rifle()/pistol() above stay the third-person holds, on the hand mounts.)
GUN_ASSET = {"rifle": "weapon.pulse", "pistol": "weapon.sidearm"}   # long guns share the rifle's grip and fore-end
FINGER_MAX = (95, 105, 80)     # degrees per joint, knuckle first: a closed finger
TRIGGER_MAX = (12, 18, 10)     # a trigger finger: along the frame (spread level, grasp), a little bent
SKIN = 0.001                   # metres of skin a contact may press in
_GUNS = {}


def gun_pt(p):
    """A weapon point (glTF: -Z forward, +Y up) in the gun's Blender frame."""
    return Vector((p[0], -p[2], p[1]))


class Gun:
    """A weapon's boxes and nodes, gun frame, with a signed distance."""

    def __init__(self, kind, asset=None):
        sys.path.append(os.path.join(ART, "tools"))
        import gun_holds   # noqa: E402 -- the guns as boxes
        _, _, build_, nodes = next(w for w in gun_holds.WEAPONS if w[0] == (asset or GUN_ASSET[kind]))
        tris = build_()
        self.boxes = []
        for i in range(0, len(tris), 12):     # glb.box: 12 tris a box, corners 0 1 3 4 at these slots
            t = tris[i:i + 12]
            v0, v3, v1, v4 = (gun_pt(p) for p in (t[0][0], t[0][1], t[1][2], t[2][0]))
            ax = [v1 - v0, v3 - v0, v4 - v0]
            self.boxes.append((v0 + (ax[0] + ax[1] + ax[2]) * 0.5, [a.normalized() for a in ax], [a.length * 0.5 for a in ax]))
        self.nodes = {k: gun_pt(v) for k, v in nodes.items()}

    @staticmethod
    def _sd(b, p):
        c, ax, h = b
        d = p - c
        q = [abs(d.dot(a)) - hh for a, hh in zip(ax, h)]
        return math.sqrt(sum(max(x, 0.0) ** 2 for x in q)) + min(max(q), 0.0)

    def sd(self, p):
        return min(self._sd(b, p) for b in self.boxes)

    def box(self, at):
        """The box `at` (glTF weapon point) is deepest in, as (centre, right, up, fwd, half right, half up, half fwd)."""
        b = min(self.boxes, key=lambda b: self._sd(b, gun_pt(at)))
        c, ax, h = b
        return c, ax[0], ax[1], -ax[2], h[0], h[1], h[2]


def gun(kind):
    if kind not in _GUNS:
        _GUNS[kind] = Gun(kind)
    return _GUNS[kind]


def seg_dist(p, a, b):
    ab = b - a
    t = 0.0 if ab.length_squared < 1e-12 else max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - a - ab * t).length


class HandGeo:
    """One hand at the rest pose, in its hand bone's frame: a sample of the
    palm's vertices, each digit's joints and tip, its hinge (the axis
    close_finger() bends it about) and, per segment, the capsule its flesh
    fills: the bones run along the BACK of the fingers, so the capsule sits
    off the bone toward the palm (measured off the skin, as a hand's size)."""

    def __init__(self, rig, parts, side):
        update()
        self.side = side
        self.M0 = pb(rig, "hand_" + side).matrix.copy()
        inv = self.M0.inverted()
        arms = parts["arms"]
        gid = {g.name: g.index for g in arms.vertex_groups}
        wv = [(inv @ (arms.matrix_world @ v.co), {g.group: g.weight for g in v.groups}) for v in arms.data.vertices]
        palm = [w for w, g in wv if g.get(gid["hand_" + side], 0) > 0.5]
        self.palm = palm[::max(1, len(palm) // 150)]
        self.chain, self.hinge, self.off, self.rad = {}, {}, {}, {}
        self.spread = {}     # digit -> degrees about the palm normal, before it closes (the trigger finger)
        # Two palm normals: the bone's (palm_normal(), which close_finger()
        # bends about) and the knuckle row's, which says how the hand LIES
        # (on MakeHuman the bone's is ~40 degrees off it: a hand placed by
        # it stood its knuckle row out from the grip).
        self.bone_n = (inv.to_3x3() @ palm_normal(rig, side)).normalized()
        self.k = (inv @ pb(rig, "middle_01_" + side).matrix.translation).normalized()
        row = inv @ pb(rig, "index_01_" + side).matrix.translation - inv @ pb(rig, "pinky_01_" + side).matrix.translation
        self.n = self.k.cross(row).normalized() * (-1 if side == "r" else 1)
        self.flesh = {}      # digit -> per segment, its skin's vertices (hand frame)
        self.fleshn = {}     # ...and their normals (snug_row: neighbour contact, signed)
        nr = inv.to_3x3() @ arms.matrix_world.to_3x3()
        for f in FINGERS + ("thumb",):
            bones = [pb(rig, f"{f}_{s}_{side}") for s in ("01", "02", "03")]
            pts = [inv @ b.matrix.translation for b in bones] + [inv @ (bones[2].matrix @ Vector((0, bones[2].bone.length, 0)))]
            self.chain[f] = pts
            self.flesh[f] = [[w for w, g in wv if g.get(gid.get(bone.name, -1), 0) > 0.5] for bone in bones]
            self.fleshn[f] = [[(nr @ v.normal).normalized() for v, (w, g) in zip(arms.data.vertices, wv)
                               if g.get(gid.get(bone.name, -1), 0) > 0.5] for bone in bones]
            # The hinge rides the straight digit: a finger's first segment,
            # the thumb's second (its first is the metacarpal, swung apart).
            # Square to it and to the KNUCKLE ROW's normal: the bone's (40
            # degrees off it on MakeHuman) bent every finger in a slanted
            # plane, the fist splayed into a fan.
            d = (pts[2] - pts[1] if f == "thumb" else pts[1] - pts[0]).normalized()
            self.set_hinge(f, d.cross(self.n if f != "thumb" else self.bone_n).normalized())
        self.hinge0 = dict(self.hinge)

    def set_hinge(self, f, h):
        """Digit f bends about `h` (hand frame): its flesh capsules measured
        off the skin toward that bend's palm side."""
        pts = self.chain[f]
        offs, rads = [], []
        for s_ in range(3):
            a, ax = pts[s_], (pts[s_ + 1] - pts[s_]).normalized()
            hn = h.cross(ax).normalized()            # the segment's palm side
            d = sorted((w - a - ax * (w - a).dot(ax)).dot(hn) for w in self.flesh[f][s_])
            lo, hi = (d[len(d) // 10], d[len(d) * 9 // 10]) if d else (-0.007, 0.007)
            offs.append((hi + lo) / 2)
            rads.append((hi - lo) / 2)
        self.hinge[f], self.off[f], self.rad[f] = h, offs, rads


def bend(pts, hinge, angles):
    """A digit's joints after turning joint j by angles[j] degrees about
    `hinge` (one axis, as close_finger turns all three)."""
    P = [p.copy() for p in pts]
    for j, a in enumerate(angles):
        if a:
            R = Matrix.Rotation(math.radians(a), 3, hinge)
            for i in range(j + 1, 4):
                P[i] = P[j] + R @ (P[i] - P[j])
    return P


def caps(P, hinge, offs, rads):
    """A digit's segments (joints P, any frame; hinge in that frame) as flesh capsules (a, b, r)."""
    out = []
    for s in range(3):
        ax = P[s + 1] - P[s]
        o = hinge.cross(ax).normalized() * offs[s]
        out.append((P[s] + o, P[s + 1] + o, rads[s]))
    return out


def seg_depth(cs, sd, s):
    """How far capsule s clears `sd` (negative: pressed in)."""
    a, b, r = cs[s]
    return min(sd(a.lerp(b, t)) for t in (0.2, 0.5, 0.8, 1.0)) - r


def seg_hit(cs, sd, first=0, last=2):
    """The first capsule (first..last) pressing into `sd` deeper than SKIN; None when clear."""
    for s in range(first, last + 1):
        if seg_depth(cs, sd, s) < -SKIN:
            return s
    return None


def digit_caps(geo, d, M, angles, pre=None):
    """Digit `d` of `geo` bent by `angles` (after the thumb's base swing `pre`), as capsules in M's frame."""
    pts, h = geo.chain[d], geo.hinge[d]
    if pre is None and geo.spread.get(d):
        pre = Matrix.Rotation(math.radians(geo.spread[d]), 3, geo.n)
    if pre is not None:
        pts = [pts[0]] + [pts[0] + pre @ (p - pts[0]) for p in pts[1:]]
        h = pre @ h
    return caps([M @ p for p in bend(pts, h, angles)], M.to_3x3() @ h, geo.off[d], geo.rad[d])


def close_digit(geo, d, M, sd, maxes, joints=(0, 1, 2), step=1.0, pre=None, whole=False):
    """Wrap a digit round `sd` (gun frame; M takes the hand's frame into it),
    knuckle first: each joint in `joints` closes until its own segment
    touches or it reaches its max, the segments beyond it riding along
    straight, then the next. (All joints closing together let a straight
    fingertip touch the magazine first and froze the finger in a claw.)
    `whole`: a joint stops when ANY segment past it touches (joints closed
    tip first, the curled finger then swung in at the knuckle)."""
    a = [0.0, 0.0, 0.0]
    depth = (lambda cs, j: min(seg_depth(cs, sd, k) for k in range(j, 3))) if whole else (lambda cs, j: seg_depth(cs, sd, j))
    for j in joints:
        now = depth(digit_caps(geo, d, M, a, pre), j)
        while a[j] < maxes[j]:
            trial = list(a)
            trial[j] = min(maxes[j], a[j] + step)
            dep = depth(digit_caps(geo, d, M, trial, pre), j)
            # Touching stops it only when closing presses it IN: a straight
            # finger grazing the trigger guard still closes round the grip.
            if dep < -SKIN and dep < now:
                break
            a, now = trial, dep
    return a


def capsules_sd(sd, cs):
    """`sd` with capsules (a, b, r) added: another hand's fingers."""
    return lambda p: min([sd(p)] + [seg_dist(p, a, b) - r for a, b, r in cs])


PALM_SINK = 0.004   # metres the palm's flesh may give round a grip


def face_dist(face, p, r):
    """How far a capsule end p (radius r) is from lying ON `face`: a
    rectangle (centre, outward normal, (axis, half), (axis, half)) of the
    weapon's surface, the capsule's skin touching it."""
    o, nrm, (a1, h1), (a2, h2) = face
    d = p - o
    off = [max(0.0, abs(d.dot(a)) - h) for a, h in ((a1, h1), (a2, h2))]
    return math.sqrt(off[0] ** 2 + off[1] ** 2 + (d.dot(nrm) - r) ** 2)


THUMB_MAX = (60, 75)    # degrees its two outer joints bend
THUMB_LAY = 15          # ...and at most, a thumb laid along a pistol's frame


def solve_thumb(geo, M, sd, target, face=None, along=None, meta=None):
    """Swing the thumb about its base -- opposition (about the knuckle line)
    and spread (about the palm normal), a twist about itself -- and bend its
    two joints, keeping the pose clear of `sd`. Without `face` the tip rests
    nearest `target`; with one, the last segment lies ON that face (tip and
    middle touching it; a thumb hovering behind a grip read as floating),
    `target` only breaking ties. A grid, then two finer passes round the
    best (fixed counts: the same answer every build). `meta` = (sd, depth):
    how far the swung metacarpal may sink into that (None: it is palm, unchecked).
    With `along` (a direction, weapon frame) the thumb is laid, not
    reached: nearly straight (each joint 0..THUMB_LAY, never back), its two
    outer segments flat on `face` and within 15 degrees of `along`, clear of `sd`.
    Returns (opposition axis, spread axis, the two swing angles, joint angles, twist)."""
    pts = geo.chain["thumb"]
    sd_ = sd
    sd = lambda p: sd_(p) + 0.003       # its root rides the palm, pressed to the gun: a little give
    out = pts[3] - pts[0]
    out -= geo.k * out.dot(geo.k)
    A = geo.k if geo.k.cross(out).dot(geo.n) > 0 else -geo.k     # + brings the thumb to the palm side

    def cost(al, be, tw, g2, g3):
        if not (0 <= g2 <= THUMB_MAX[0] and 0 <= g3 <= THUMB_MAX[1]):
            return None
        cs = digit_caps(geo, "thumb", M, (0, g2, g3), thumb_rot((A, geo.n, al, be, None, tw), pts))
        if seg_hit(cs, sd, 1) is not None:     # its metacarpal is palm
            return None
        if meta is not None and seg_depth(cs, meta[0], 0) < -meta[1]:     # ...but not swung into the gun (the Vanguard's, 15 mm)
            return None
        tip, r = cs[2][1], cs[2][2]
        if along is not None:
            if g2 > THUMB_LAY or g3 > THUMB_LAY or min(seg_depth(cs, sd_, k) for k in (1, 2)) < -0.001:
                return None
            d = (tip - cs[1][0]).normalized()
            return (face_dist(face, tip, r) + face_dist(face, cs[2][0].lerp(tip, 0.5), r)
                    + face_dist(face, cs[1][0].lerp(cs[1][1], 0.5), cs[1][2])
                    + 0.2 * max(0.0, math.acos(max(-1.0, min(1.0, d.dot(along)))) - math.radians(15)) + 0.1 * (tip - target).length)
        if face is None:
            return (tip - target).length + 0.5 * max(0.0, seg_depth(cs, sd, 2) - 0.004)   # resting on something
        # ...and the middle segment hugging the gun too: a thumb whose tip
        # lies on the face but whose middle arcs out reads as a loop.
        hug = max(0.0, sd_(cs[1][0].lerp(cs[1][1], 0.5)) - cs[1][2] - 0.004)
        return face_dist(face, tip, r) + face_dist(face, cs[2][0].lerp(tip, 0.5), r) + hug + 0.25 * (tip - target).length

    starts, top = [], None
    fine = along is not None        # a laid thumb: nearly straight, so a finer swing grid for the same cost
    for al in range(-130, 151, 10 if fine else 20):
        for be in range(-130, 91, 10 if fine else 20):
            for tw in range(-60, 61, 15 if fine else 30):     # and a twist about itself: which way its joints bend
                for g2 in (range(0, THUMB_LAY + 1, 15) if fine else range(0, 61, 15)):
                    for g3 in (range(0, THUMB_LAY + 1, 15) if fine else range(0, 61, 20)):
                        c_ = cost(al, be, tw, g2, g3)
                        if c_ is not None:
                            starts.append((c_, (al, be, tw, g2, g3)))
    if not starts:
        print(f"  thumb {ACTIVE.get('_id')} {geo.side}: no pose clears the gun")
        return A, geo.n, 0, 0, (0, 0, 0), 0
    starts.sort(key=lambda t: t[0])     # stable: ties keep the grid order
    # Refine the best grid pose; a laid thumb refines its best few (its cost
    # has narrow valleys between the gun and the other hand).
    for best in starts[:8 if fine else 1]:
        for step in (8, 4, 2):
            for _ in range(2):
                for i in range(5):
                    for s in (-step, step):
                        q = list(best[1])
                        q[i] += s
                        c_ = cost(*q)
                        if c_ is not None and c_ < best[0]:
                            best = (c_, tuple(q))
        top = best if top is None or best[0] < top[0] else top
    al, be, tw, g2, g3 = top[1]
    cs = digit_caps(geo, "thumb", M, (0, g2, g3), thumb_rot((A, geo.n, al, be, None, tw), pts))
    print(f"  thumb {ACTIVE.get('_id')} {geo.side}: tip {(cs[2][1] - target).length * 100:.1f} cm off its spot" +
          (f", {face_dist(face, cs[2][1], cs[2][2]) * 100:.1f} cm off its face" if face else "") +
          f", last segment {seg_depth(cs, sd_, 2) * 1000:.1f} mm clear")
    return A, geo.n, al, be, (0, g2, g3), tw


def thumb_rot(th, pts):
    """The thumb's base swing: opposition, spread, then a twist about its own (swung) metacarpal."""
    A, B, al, be, _, tw = th
    R = Matrix.Rotation(math.radians(be), 3, B) @ Matrix.Rotation(math.radians(al), 3, A)
    return Matrix.Rotation(math.radians(tw), 3, (R @ (pts[1] - pts[0])).normalized()) @ R


def hand_caps(geo, M, ang, th=None):
    """A solved hand's digits as capsules in the gun frame (for the other hand to close on)."""
    out = []
    for d, a in ang.items():
        out += digit_caps(geo, d, M, a)
    if th is not None:
        out += digit_caps(geo, "thumb", M, th[4], thumb_rot(th, geo.chain["thumb"]))
    return out


def lay_finger(geo, d, M, sd, p0, along):
    """A trigger finger: straight along the weapon, its own hinge (not the
    haft's), turned about the palm normal and bent a little (TRIGGER_MAX) so
    its flesh lies along the line p0 + t * along (weapon frame), clear of
    `sd`. Returns its joint angles (geo.spread[d] set)."""
    geo.set_hinge(d, geo.hinge0[d])
    along = Vector(along).normalized()
    r = geo.rad[d][1]

    def off(p):
        v = p - p0
        return (v - along * v.dot(along)).length

    best = None
    for sig in range(-40, 41, 4):
        geo.spread[d] = sig
        for j0 in range(0, TRIGGER_MAX[0] + 1, 4):
            for j1 in range(0, TRIGGER_MAX[1] + 1, 6):
                for j2 in range(0, TRIGGER_MAX[2] + 1, 5):
                    cs = digit_caps(geo, d, M, (j0, j1, j2))
                    c_ = sum(off(a.lerp(b, 0.5)) + off(b) for a, b, _ in cs[1:]) + \
                        20 * max(0.0, -min(seg_depth(cs, sd, k) for k in range(3)) - SKIN)
                    if best is None or c_ < best[0]:
                        best = (c_, sig, (j0, j1, j2))
    geo.spread[d] = best[1]
    cs = digit_caps(geo, d, M, best[2])
    print(f"  trigger finger {ACTIVE.get('_id')} {geo.side}: spread {best[1]} bend {best[2]}, "
          f"{max(off(b) for _, b, _ in cs) * 1000:.0f} mm off its line, {min(seg_depth(cs, sd, k) for k in range(3)) * 1000:.1f} mm clear")
    return list(best[2])


def on_axis(c, u, z):
    """The point of the line c + t u at height z (gun frame)."""
    return c + u * ((z - c.z) / u.z)


# A gun's grip runs DIAGONALLY across the palm, from the index finger's root
# to the heel of the hand (pose anatomy pass): leaned 30 degrees past square
# to the knuckles, not a sword's 20. At 20 a forearm coming up to the grip
# from a low elbow (where a held gun's elbow goes) asked 30-40 degrees of
# ulnar deviation, the wrist's limit.
GUN_LEAN = 30
RIFLE_ROLL = 12   # degrees the firing palm turns round a rifle's back strap: the thumb's root to the left side, so it wraps round onto the fingers
RIFLE_ROOT = 0.006   # metres the thumb's root (its metacarpal's flesh) may sit in the receiver/stock before the hand goes down the grip
PISTOL_ROLL = 14   # degrees the firing palm turns round the back strap: see solve_hold
PISTOL_ROLL_BODY = {"char.player.f": 9}   # less where fp_lower_pistol's wrist passes 90 (WRIST_MAX) at 14
PISTOL_FRAME = (0.09, 0.062)   # gun_holds build_pistol: the frame's flat under the slide, glTF y (top, bottom)
THUMB_UNDER = 0.005   # metres a firing thumb's capsule keeps under the slide line (its skin rides past the capsule: the Vanguard F's was 2.6 mm over at 0.003, 1.8 mm at the framing pass)
THUMB_DROOP = Vector((0, math.cos(math.radians(4)), -math.sin(math.radians(4))))   # forward, 4 degrees down


def lay_face(geo, M, nrm, top, fwd):
    """Where a thumb laid along a pistol's left side may lie: the side's
    plane (x = -0.014, the frame and the grip panel), from the thumb's own
    knuckle forward to `fwd` and up to `top` (capsule centres, gun frame)."""
    mcp = M @ geo.chain["thumb"][1]
    zb = min(mcp.z, top)
    yb = min(mcp.y, fwd)
    return (Vector((-0.014, (yb + fwd) / 2, (zb + top) / 2)), nrm,
            (Vector((0, 0, 1)), (top - zb) / 2), (Vector((0, 1, 0)), (fwd - yb) / 2))


def flesh_pose(geo, d, M, angles):
    """Digit d's skin bent by `angles` (as digit_caps bends its joints: one
    hinge, each segment turned by the joints before it), per segment
    (points in M's frame, each point's place along the segment) as numpy arrays."""
    import numpy as np
    P = geo.chain[d]
    h = geo.hinge[d]
    pre = Matrix.Rotation(math.radians(geo.spread.get(d, 0)), 3, geo.n)
    P = [P[0]] + [P[0] + pre @ (p - P[0]) for p in P[1:]]
    h = pre @ h
    Pb = bend(P, h, angles)
    R3 = M.to_3x3()
    out, A = [], 0.0
    for s_ in range(3):
        A += angles[s_]
        R = R3 @ Matrix.Rotation(math.radians(A), 3, h) @ pre
        Rn = np.array(R)
        X = np.array(geo.flesh[d][s_]).reshape(-1, 3)
        root0 = np.array(geo.chain[d][s_])
        pts = (X - root0) @ Rn.T + np.array(M @ Pb[s_])
        seg = np.array(geo.chain[d][s_ + 1]) - root0
        out.append((pts, (X - root0) @ seg / seg.dot(seg)))      # and each vertex's place along the segment, 0..1
    return out


def skin_gap(A, B, ax):
    """Signed skin clearance between two fingers' posed segments
    (flesh_pose entries) stacked along the haft `ax` (M's frame): where
    their skin overlaps across the haft (within 3 mm), the lower one's top
    to the upper one's bottom; negative where one is through the other;
    with no overlap, the nearest vertices' distance."""
    import numpy as np
    pa, pb_ = A[0], B[0]
    if not len(pa) or not len(pb_):
        return 1.0
    u = np.array(ax.normalized())
    if (pa @ u).mean() < (pb_ @ u).mean():
        pa, pb_ = pb_, pa                      # pa the upper
    ua, ub = pa @ u, pb_ @ u
    qa, qb = pa - ua[:, None] * u, pb_ - ub[:, None] * u
    D = qa[:, None, :] - qb[None, :, :]
    near = (D * D).sum(-1) < 0.003 ** 2
    if near.any():
        return float((ua[:, None] - ub[None, :])[near].min())
    E = pa[:, None, :] - pb_[None, :, :]
    return float(np.sqrt((E * E).sum(-1).min()))


SNUG = -0.0003     # metres: a closed fist's neighbours, middle segments' skin touching (a little pressed: their rest skin, not the skinned mesh)
SNUG_SPAN = 30     # degrees either side of FIST_TILT a finger may be drawn toward its neighbour
SNUG_TIP = 0.5     # ...the fingertips' gap weighed at half the middle segments'
SNUG_LIKE = 0.0001   # metres a degree away from its neighbour's bend costs (each curls as the one beside it)
SNUG_BEND = 30     # ...and each joint either side of its neighbour's bend


def snug_row(geo, M, sd, a, row, ang, maxes=FINGER_MAX, span=SNUG_SPAN):
    """Close a fist's fingers up against each other (the rifle photo: one
    row, no daylight between them, each curled as its neighbour is).
    `row[0]` stays as fist_on_haft closed it; each next finger is drawn
    toward the one before (its tilt to the haft `a`, ring_one) and bent
    near its neighbour's bend, kept on `sd` (no segment through it, the
    outer two touching), its middle segment's skin against its
    neighbour's (SNUG), no segment through another. Returns the angles."""
    ang = dict(ang)
    hx = M.to_3x3() @ a
    tip = lambda e: (e[0][e[1] > 0.5], e[1][e[1] > 0.5])
    for p, f in zip(row, row[1:]):
        fp = flesh_pose(geo, p, M, ang[p])
        base = FIST_TILT[f]

        def cost(t, q):
            cs = digit_caps(geo, f, M, q)
            dep = [seg_depth(cs, sd, k) for k in range(3)]
            sink = max(0.0, -min(dep) - 2 * SKIN)        # through the grip: allowed, dearly (a short pinky may not clear it near its neighbour's bend)
            ff = flesh_pose(geo, f, M, q)
            g1 = skin_gap(fp[1], ff[1], hx)
            g3 = skin_gap(tip(fp[2]), tip(ff[2]), hx)       # the fingertips too: parallel, not fanned
            worst = min(g1, g3, skin_gap(fp[1], ff[2], hx), skin_gap(fp[2], ff[1], hx), skin_gap(fp[2], ff[2], hx))
            hug = sum(max(0.0, x_ - 0.003) for x_ in dep[1:])
            c_ = (abs(g1 - SNUG) + 3 * max(0.0, g1 - 0.002) + SNUG_TIP * abs(g3 - SNUG) + 4 * max(0.0, -0.0005 - worst) + 0.5 * hug + 10 * sink
                  + 0.00002 * abs(t - base) + SNUG_LIKE * sum(abs(x_ - y_) for x_, y_ in zip(q, ang[p])))
            return c_, g1, worst, g3, hug, sink
        best = None
        for t in range(base - span, base + span + 1, 3):
            ring_one(geo, f, a, t, 60)
            for d0 in range(-SNUG_BEND, SNUG_BEND + 1, 6):
                for d1 in range(-SNUG_BEND, SNUG_BEND + 1, 6):
                    for d2 in range(-SNUG_BEND, SNUG_BEND + 1, 10):
                        q = [min(mx, max(0.0, x_ + dd)) for x_, dd, mx in zip(ang[p], (d0, d1, d2), maxes)]
                        r_ = cost(t, q)
                        if r_ is not None and (best is None or r_[0] < best[0]):
                            best = (r_[0], t, q, r_[1], r_[2], r_[3], r_[4], r_[5])
        if best is None:
            print(f"  snug {ACTIVE.get('_id')} {geo.side}: {f} no pose clears the grip, left as closed")
            ring_one(geo, f, a, base)
            continue
        # ...then finer, round the best.
        for step in (2, 1):
            for _ in range(2):
                for i_ in range(4):
                    for sgn in (-step, step):
                        t, q = best[1], list(best[2])
                        if i_ == 0:
                            t = max(base - span, min(base + span, t + sgn))
                        else:
                            q[i_ - 1] = min(maxes[i_ - 1], max(0.0, q[i_ - 1] + sgn))
                        ring_one(geo, f, a, t, 60)
                        r_ = cost(t, q)
                        if r_ is not None and r_[0] < best[0]:
                            best = (r_[0], t, q, r_[1], r_[2], r_[3], r_[4], r_[5])
        _, t, q, g1, worst, g3, hug, sink = best
        ring_one(geo, f, a, t, 60)
        ang[f] = q
        print(f"  snug {ACTIVE.get('_id')} {geo.side}: {f} tilt {t} (was {base}) against {p}: middle segments "
              f"{g1 * 1000:.1f} mm, tips {g3 * 1000:.1f} mm, deepest {worst * 1000:.1f} mm, off the gun {hug * 1000:.1f}, "
              f"in it {sink * 1000:.1f}; " + "/".join(f"{x_:.0f}" for x_ in q))
    return ang


# ---- the rifle's support hand: a cradle -------------------------------------
# The user's own hand (playtest 2026-12-19, a photo): an open, relaxed C, the
# fore-end IN THE SADDLE between thumb and index -- its belly on the web and
# the upper palm, the thumb standing up its left side, the four fingers
# together and gently curled up its right side, the WRIST STRAIGHT. Built,
# not searched for contact: the hand's frame comes from the gun (the web
# under the belly at `fore`, the palm toward the bore); only its turn in that
# family -- the bore's angle across the palm (psi), the palm rolled about the
# bore (rho) and pitched back toward the shooter (beta) -- is chosen, for the
# ARM: the turn whose first-person hip and ADS holds ask least of the wrist
# and the forearm's roll with the elbow hanging under the gun (cradle_arm).
# A closed fist palm-up under the gun asked 135-175 degrees of forearm roll
# and a 40-degree sideways wrist; a forearm turns ~85 at most.
CRADLE_PSI = range(25, 76, 10)         # degrees: the bore across the palm, off the knuckle line (0: along the fingers, a tray; arms pass 3: to 75, so the ring and little finger reach round too)
CRADLE_PSI_MAX = 40                   # arms pass 4: past this the hand turned so far across the bore that char.ubc's hip wrist sat at ulnar 29 in game (psi 45) and sprint took it to 34
CRADLE_RHO = range(-20, 41, 10)        # degrees: the palm rolled from facing up toward the gun's right (the hand low on its left)
CRADLE_BETA = range(10, 51, 10)       # degrees: ...and pitched back, toward the shooter (the photo: palm toward the eye)
CRADLE_CROSS = 35                     # degrees (at least) the knuckle line points across the bore, to the right: the fingers come up the far side
CRADLE_FINGERS = {"index": (60, 60, 25), "middle": (60, 60, 25), "ring": (90, 85, 35), "pinky": (95, 90, 40)}   # arms pass 3: ring (75, 70, 25), pinky (85, 75, 25)   # degrees at most, knuckle first: a relaxed curl (the photo), not a fist; the short outer two curl a little further to reach
CRADLE_ROOT = 0.004                   # metres the index's and thumb's roots (the web) may press into the belly
CRADLE_WRIST = (20, 12, 25)           # degrees of wrist bend before it costs: flex/extension, toward the thumb, toward the little finger
CRADLE_ROLL = (-10, 50)               # degrees of forearm roll (0: thumb up, + palm up) before it costs
CRADLE_WEB_X = (-0.5, 0.0, 0.5)       # where the web sits under the belly, of the half width from the middle (- left)
CRADLE_CLASS = ("weapon.smg", "weapon.dmr")   # the other long guns whose fore-ends the cradle closes on
CRADLE_THUMB_N = 2                    # the best this many turns at each web place get their thumb solved (solve_thumb)
CRADLE_THUMB_LAID = 0.006             # metres off the left face past which the laid thumb is bent onto it instead
CRADLE_THUMB = 2.0                    # a millimetre of thumb off the left face against a millimetre of fingertip
CRADLE_ARM_MAX = 90                   # the arm's cost (degrees past its limits) past which a turn is not fitted to the gun (arms pass 3: 25 -> 90; CRADLE_ROLL_MAX guards the forearm)
CRADLE_ROLL_MAX = 80                  # arms pass 3: degrees of forearm roll (hip or ADS) past which a turn is refused (ROLL_HARD is 85)
CRADLE_ARM_W = 0.25                   # arms pass 3 (2026-12-20): the arm's cost against the fit. The first-person shoulders are free now
                                      # (client ViewModel.ShoulderTable puts them where the wrist is neutral), so the hand's shape on the
                                      # gun -- the photo's open C -- leads and the bladed shoulder here only breaks ties (third person).
CRADLE_FIT_W = 1.0                    # a millimetre of fingertip off the right face against a degree of wrist
CRADLE_HANG = 0.05                   # metres the elbow stays under the wrist
CRADLE_WING = 0.20                    # ...and at most this far out to the left of it (not winged), never right of it (across the chest)


def cradle_web(geo):
    """The saddle: the web of skin between the thumb and the index, on the
    palm side (hand frame)."""
    mid = (geo.chain["thumb"][1] + geo.chain["index"][0]) * 0.5
    near = [v for v in geo.palm if (v - mid).length < 0.02] or geo.palm
    return mid + geo.n * max((v - mid).dot(geo.n) for v in near)


def cradle_frame(geo, psi, rho, beta):
    """The hand bone's turn into the gun frame for one cradle (see above)."""
    a_h = (geo.k * math.cos(math.radians(psi)) + geo.n.cross(geo.k).normalized() * math.sin(math.radians(psi)) *
           (1 if geo.n.cross(geo.k).dot(geo.chain["index"][0] - geo.chain["pinky"][0]) > 0 else -1)).normalized()
    nw = Vector((math.sin(math.radians(rho)), 0, math.cos(math.radians(rho))))
    return Matrix.Rotation(math.radians(beta), 3, Vector((1, 0, 0))) @ frame(Vector((0, 1, 0)), nw) @ frame(a_h, geo.n).inverted()


def cradle_place(geo, sd, R, at, web):
    """The hand turned by R with its web at `at`, backed off along its palm
    normal until the palm -- and the index's and thumb's roots, which the
    web joins -- clear `sd` (4 mm of flesh at most, 1 sample in 30)."""
    nrm = R @ geo.n
    roots = geo.flesh["index"][0][::2] + geo.flesh["thumb"][0][::2]
    for t in range(0, 61):
        M = Matrix.Translation(at - nrm * (t / 1000) - R @ web) @ R.to_4x4()
        if (sorted(sd(M @ v) for v in geo.palm)[len(geo.palm) // 30] >= -GUN_SINK[0]
                and min(sd(M @ v) for v in roots) >= -CRADLE_ROOT):
            break
    return M, t


CRADLE_PAD = 0.003       # metres a resting fingertip may stand off the gun
CRADLE_REACH = {"index": 1.0, "middle": 1.0, "ring": 1.5, "pinky": 1.5}   # arms pass 4: ring, pinky 1.0 -> 1.5. How much each finger's pad on the right face counts (arms pass 3: ring 0.7, pinky 0.4 -- the photo has all four on it)


def cradle_fit(geo, M, sd, box):
    """How badly the fingers of a placed cradle miss the fore-end's right
    face (mm, weighted): each pad's gap past CRADLE_PAD, how far it is short of
    the face (below the belly or left of the face), and any segment sunk
    past 4 mm. Returns (cost, fingers)."""
    c2, x2, u2, f2, hx2, hu2, hf2 = box
    fing = cradle_fingers(geo, M, sd)
    cost = 0.0
    for f, w in CRADLE_REACH.items():
        cs = digit_caps(geo, f, M, fing[f])
        tip = cs[2][0].lerp(cs[2][1], 0.6)
        gap = seg_depth(cs, sd, 2)
        v = tip - c2
        # index and middle up the right face; the short outer two resting on
        # the gun anywhere near (the photo: staggered, the little finger lowest)
        short = max(0.0, (hx2 - 0.004) - v.dot(x2)) + max(0.0, (-hu2 + 0.008) - v.dot(u2)) if f in ("index", "middle") else 0.0
        # Arms pass 4: every pad ON the right face, none over the top (the
        # Colonist's curled fingers lay across the top of the fore-end).
        over = max(0.0, v.dot(u2) - (hu2 - CRADLE_TOP)) + max(0.0, (hx2 - 0.004) - v.dot(x2)) * (f in ("ring", "pinky"))
        curl = max(0.0, 30 - fing[f][1]) * 0.001          # ...curled, not a straight finger pressed on the side
        sunk = max(0.0, -min(seg_depth(cs, sd, s) for s in range(3)) - 0.004)
        cost += w * 1000 * (max(0.0, gap - CRADLE_PAD) + short + curl) + 3000 * sunk + CRADLE_OVER * 1000 * over
        if os.environ.get("SA_CRADLE_DEBUG") == "2":
            print(f"      fit {f}: gap {gap * 1000:.1f} short {short * 1000:.1f} sunk {sunk * 1000:.1f} ang {fing[f]}")
    # ...and the thumb's knuckle beside the left face, near the belly, so the
    # thumb can stand up it (solve_thumb is too dear to run on every turn).
    v = M @ geo.chain["thumb"][1] - c2
    beside = v.dot(x2) + hx2 + geo.rad["thumb"][1]          # 0: its flesh on the left face's plane
    cost += 2000 * (max(0.0, abs(beside) - 0.006) + max(0.0, -hu2 - 0.012 - v.dot(u2)))
    return cost, fing


CRADLE_TOP = 0.012       # arms pass 4: metres under the fore-end's top edge a fingertip pad must stay (on the right face, not over the top)
CRADLE_OVER = 3.0        # ...a millimetre past it against a millimetre of fingertip off the gun
CRADLE_SADDLE = 1.0      # a millimetre of web under the belly (the gun not down in the saddle) against a millimetre of fingertip


def wrist_numbers(geo, Hb, e, wr):
    """A hand bone at Hb (body) on a forearm elbow e -> wrist wr: (flex + toward
    the palm, deviation + toward the thumb, forearm roll + palm up from thumb
    up, measured against the elbow's plane)."""
    R3 = Hb.to_3x3()
    k, n = (R3 @ geo.k).normalized(), (R3 @ geo.n).normalized()
    r = n.cross(k).normalized()
    if r.dot(R3 @ (geo.chain["index"][0] - geo.chain["pinky"][0])) < 0:
        r = -r
    f = (wr - e).normalized()
    flex = math.degrees(math.atan2(-f.dot(n), f.dot(k)))
    dev = math.degrees(math.atan2(-f.dot(r), f.dot(k)))
    return flex, dev, f, n


def cradle_elbow(geo, Hb, S, l1, l2, side="l"):
    """Where the support elbow hangs for the hand at Hb (body frame), the
    shoulder at S: round its circle, the place that asks least of the wrist
    and the forearm's roll, under the wrist and a little out to the left.
    Returns (cost, elbow, numbers)."""
    wr = Hb.translation
    d = wr - S
    dist = max(1e-3, min(d.length, (l1 + l2) * REACH))
    dn = d.normalized()
    ca = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))
    a = math.acos(ca)
    down = Vector((0, 0, -1))
    p0 = (down - dn * down.dot(dn)).normalized()
    w = S + dn * dist
    best = None
    for phi in range(-90, 91, 5):
        p = Quaternion(dn, math.radians(phi)) @ p0
        e = S + dn * math.cos(a) * l1 + p * math.sin(a) * l1
        flex, dev, f, n = wrist_numbers(geo, Hb, e, w)
        u = (e - S).normalized()
        m = u.cross(f) if side == "l" else f.cross(u)       # medial: a forearm's roll is 0 with the palm this way (thumb up)
        m = (m - f * m.dot(f)).normalized()
        aw = -(u - f * u.dot(f)).normalized()
        nn = (n - f * n.dot(f)).normalized()
        roll = math.degrees(math.atan2(nn.dot(aw), nn.dot(m)))
        fl, rd, ul = CRADLE_WRIST
        c = (2 * max(0.0, abs(flex) - fl) + 2 * max(0.0, dev - rd) + 2 * max(0.0, -dev - ul)
             + 1.5 * max(0.0, roll - CRADLE_ROLL[1]) + 1.5 * max(0.0, CRADLE_ROLL[0] - roll)
             + 2000 * max(0.0, e.z - (w.z - CRADLE_HANG)) + 500 * max(0.0, e.x - w.x) + 500 * max(0.0, w.x - e.x - CRADLE_WING)
             + 0.02 * abs(phi))
        if best is None or c < best[0]:
            best = (c, e, (flex, dev, roll, phi))
    return best


# The rifle's stance (pose anatomy pass): the chest turned right this far
# under a head that stays on the target. A rifle is held with the firing
# shoulder BACK and the support shoulder forward (a shooter stands bladed);
# at 25 degrees the firing hand sat 17 cm in front of its own shoulder and
# the elbow could only wing out sideways (forearm rolled 90-110 degrees,
# the playtest's "wrists twisted oddly"), and the support arm was at full
# stretch for the fore-end.
BLADE_RIFLE = 50


def blade_stance(rig, deg):
    """The chest turned right by `deg` (spine_02 and spine_03 half each), the
    neck and head turned back so the face stays on the target."""
    for b, k_ in (("spine_02", -0.5), ("spine_03", -0.5), ("neck_01", 0.6), ("head", 0.4)):
        swing(rig, b, (0, 0, 1), deg * k_)


def bladed_shoulder(rig, side="l"):
    """The shoulder where gun_hold's bladed stance puts it (from rest)."""
    pose_rest(rig)
    blade_stance(rig, BLADE_RIFLE)
    S = head_of(rig, "upperarm_" + side)
    pose_rest(rig)
    return S


def cradle_fingers(geo, M, sd):
    """The four fingers on their own hinges, drawn together (each turned
    about the palm normal toward the middle finger's line, the rest hand's
    fan undone), curled tip first to a relaxed C, then swung in at the
    knuckle until a segment touches (close_digit, whole)."""
    P = geo.chain["middle"]
    mid = (P[1] - P[0]).normalized()
    ang = {}
    for f in FINGERS:
        geo.set_hinge(f, geo.hinge0[f])
        d = (geo.chain[f][1] - geo.chain[f][0]).normalized()
        dd = d - geo.n * d.dot(geo.n)
        mm = mid - geo.n * mid.dot(geo.n)
        sig = math.degrees(math.atan2(dd.cross(mm).dot(geo.n), dd.dot(mm)))
        geo.spread[f] = sig if f != "middle" else 0.0
        # Arms pass 3: the curl is chosen, not maxed. Each finger's outer two
        # joints are bent to a share of their range, then it swings in at the
        # knuckle until it touches; the share whose PAD ends nearest the gun
        # wins (fully hooked first, the ring and little finger met the belly
        # with their middle segments and stood 17-37 mm off with the tips).
        mx = CRADLE_FINGERS[f]
        best = None
        for c in (0.35, 0.5, 0.65, 0.8, 1.0):
            m = (mx[0], mx[1] * c, mx[2] * c)
            a_ = close_digit(geo, f, M, sd, m, joints=(1, 2, 0), whole=True)
            gap = seg_depth(digit_caps(geo, f, M, a_), sd, 2)
            score = abs(gap - 0.001) + (0.0 if gap > -0.004 else 1.0)
            if best is None or score < best[0] - 1e-6:
                best = (score, a_)
        ang[f] = best[1]
    return ang


def cradle_gaps(geo, M, sd, ang):
    """Each finger's nearest segment off the gun (mm; negative: pressed in)."""
    return {f: 1000 * min(seg_depth(digit_caps(geo, f, M, ang[f]), sd, s_) for s_ in range(3)) for f in FINGERS}


def solve_cradle(rig, geo, g, nodes):
    """The support hand's cradle on the rifle's fore-end (see CRADLE_PSI):
    the turn chosen for the arm in the first-person hip and ADS holds, the
    web under the belly at `fore`, the fingers curled up the right side.
    Returns (M, fingers, the thumb's spot, its face, along)."""
    S = bladed_shoulder(rig, geo.side)
    l1, l2 = pb(rig, "upperarm_" + geo.side).bone.length, pb(rig, "lowerarm_" + geo.side).bone.length
    c2, x2, u2, f2, hx2, hu2, hf2 = g.box(tuple(a_ + b_ for a_, b_ in zip(nodes["fore"], (0, 0.01, 0))))
    if u2.z < 0:
        u2 = -u2
    if f2.y < 0:
        f2 = -f2
    if x2.x < 0:
        x2 = -x2
    # Every long gun's fore-end (they share the hold): the SMG's shroud is
    # 5 mm wider than the pulse rifle's, so the hand closes on the widest.
    ends = [min(o.boxes, key=lambda b_: Gun._sd(b_, o.nodes["fore"] + Vector((0, 0, 0.01)))) for o in (Gun("rifle", a_) for a_ in CRADLE_CLASS)]
    hx2 = max([hx2] + [b_[2][0] for b_ in ends])

    def sd(p):
        return min([g.sd(p)] + [Gun._sd(b_, p) for b_ in ends])
    web = cradle_web(geo)
    box = (c2, x2, u2, f2, hx2, hu2, hf2)
    memo = {}

    def judge(psi, rho, beta, ox):
        """One cradle: (total, fit, fingers, (arm cost, psi, rho, beta, ox, M, web depth, numbers, cross)), None off the family."""
        key = (psi, rho, beta, ox)
        if key in memo:
            return memo[key]
        memo[key] = None
        R = cradle_frame(geo, psi, rho, beta)
        kg = R @ geo.k
        cross = math.degrees(math.atan2(kg.x, kg.y))
        if cross < CRADLE_CROSS:
            return None
        if psi > CRADLE_PSI_MAX:
            return None
        M, t = cradle_place(geo, sd, R, g.nodes["fore"] + x2 * (ox * hx2), web)
        cost, rep = 0.0, []
        for C in (FP_HOLD, FP_ADS):
            c_, e, num = cradle_elbow(geo, gun_frame("rifle", C["G"], C["forward"]) @ M, S, l1, l2, geo.side)
            cost += c_
            rep.append(num)
        cost += 3 * max(0, t - 25)
        # Arms pass 3: the arm's cost now weighs little against the fit, so a
        # forearm rolled near the hard limit is refused outright (char.player.f
        # took an ADS roll of 85).
        if cost > CRADLE_ARM_MAX or any(abs(n_[2]) > CRADLE_ROLL_MAX for n_ in rep):
            return None
        fit, fing = cradle_fit(geo, M, sd, box)
        fit += CRADLE_SADDLE * t
        total = CRADLE_ARM_W * cost + CRADLE_FIT_W * fit
        if os.environ.get("SA_CRADLE_DEBUG"):
            print(f"    cradle cand psi {psi} rho {rho} beta {beta} ox {ox} t {t} arm {cost:.1f} fit {fit:.1f} total {total:.1f} " +
                  " ".join(f"{fl_:.0f}/{dv:.0f}/{rl:.0f}" for fl_, dv, rl, ph in rep))
        memo[key] = (total, fit, fing, (cost, psi, rho, beta, ox, M, t, rep, cross))
        return memo[key]

    # A coarse pass over the family, then a finer one round its best.
    best = None
    for psi in CRADLE_PSI:
        for rho in CRADLE_RHO:
            for beta in CRADLE_BETA:
                for ox in CRADLE_WEB_X:
                    r_ = judge(psi, rho, beta, ox)
                    if r_ is not None and (best is None or r_[0] < best[0] - 1e-9):
                        best = r_
    if best is None:
        raise SystemExit(f"cradle {ACTIVE.get('_id')}: no support-hand turn keeps the arm within CRADLE_ARM_MAX")
    for step in (5,):
        _, _, _, (_, p0, r0, b0, o0, *_rest) = best
        for psi in (p0 - step, p0, p0 + step):
            for rho in (r0 - step, r0, r0 + step):
                for beta in (b0 - step, b0, b0 + step):
                    r_ = judge(psi, rho, beta, o0)
                    if r_ is not None and r_[0] < best[0] - 1e-9:
                        best = r_
    # The thumb, up the left face, laid nearly straight, up and a little
    # forward: solved for the few best turns (too dear for every one), and
    # how far it lies off that face counted in.
    lt = geo.rad["thumb"][2]
    face = (c2 - x2 * hx2, -x2, (u2, hu2 * 0.9), (f2, 0.04))
    target = c2 - x2 * (hx2 + lt) + u2 * hu2 * 0.3 + f2 * (g.nodes["fore"] - c2).dot(f2)
    along = (u2 * 0.94 + f2 * 0.34).normalized()
    ranked = sorted((r_ for r_ in memo.values() if r_ is not None), key=lambda r_: r_[0])
    top = [r_ for ox in CRADLE_WEB_X for r_ in [q for q in ranked if q[3][4] == ox][:CRADLE_THUMB_N]]   # the best few at each web place: where the web sits decides whether the thumb can stand up the side
    best = None
    for total, fit, fing, cand in top:
        M = cand[5]
        sdt = capsules_sd(sd, hand_caps(geo, M, fing))

        def thumb_off(th):
            cs = digit_caps(geo, "thumb", M, th[4], thumb_rot(th, geo.chain["thumb"]))
            return face_dist(face, cs[2][1], cs[2][2]) + face_dist(face, cs[2][0].lerp(cs[2][1], 0.5), cs[2][2])
        th = solve_thumb(geo, M, sdt, target, face, along, meta=(sd, CRADLE_ROOT))
        off = thumb_off(th)
        if off > CRADLE_THUMB_LAID:
            # Laid straight it cannot reach the side from where its root is:
            # let its joints bend onto the face instead.
            th2 = solve_thumb(geo, M, sdt, target, face, meta=(sd, CRADLE_ROOT))
            if thumb_off(th2) < off:
                th, off = th2, thumb_off(th2)
        total += CRADLE_FIT_W * CRADLE_THUMB * 1000 * off
        print(f"  cradle {ACTIVE.get('_id')} rifle.l: psi {cand[1]} rho {cand[2]} beta {cand[3]} web x {cand[4]}: thumb {off * 1000:.0f} mm off the left face, total {total:.1f}")
        if best is None or total < best[0] - 1e-9:
            best = (total, fit, fing, cand, th)
    total, fit, fl, (cost, psi, rho, beta, ox, M, t, rep, cross), th = best
    print(f"  cradle {ACTIVE.get('_id')} rifle.l: psi {psi} rho {rho} beta {beta} web x {ox}, knuckles {cross:.0f} deg across the bore, "
          f"web {t} mm under the belly, arm cost {cost:.1f} fit {fit:.1f} total {total:.1f}; " +
          "; ".join(f"{p} flex {fl_:.0f} dev {dv:.0f} roll {rl:.0f} elbow {ph:.0f}" for p, (fl_, dv, rl, ph) in zip(("hip", "ads"), rep)))
    fl = cradle_fingers(geo, M, sd)
    print(f"  cradle {ACTIVE.get('_id')} rifle.l fingers off the gun (mm): " +
          " ".join(f"{f} {v:.1f}" for f, v in cradle_gaps(geo, M, sd, fl).items()))
    pads = []
    for f in FINGERS:
        cs = digit_caps(geo, f, M, fl[f])
        v = cs[2][0].lerp(cs[2][1], 0.6) - c2
        pads.append(f"{f} {1000 * (v.dot(x2) - hx2):.0f}/{1000 * (hu2 - v.dot(u2)):.0f}")
    print(f"  cradle {ACTIVE.get('_id')} rifle.l pads (mm past the right face / under the top): " + " ".join(pads))
    return M, fl, th


SUPPORT_TURN = (0, -15, -30, -45, 15, 30)   # degrees the pistol's support hand may turn about the grip (- brings its palm forward), tried in order
GUN_SINK = (0.004, 0)   # a gun's palm: none of it past 4 mm into the grip (1 in 30 let the Vanguard's heel 11 mm in)


def solve_hold(rig, parts, kind):
    """Both hands on `kind`, constructed as people hold it (fist_on_haft),
    not a free search. Firing hand: a hammer grip on the pistol grip -- its
    axis across the palm along the knuckle row, the web of the thumb high in
    the back, middle/ring/pinky wrapped round the front in one row, the
    index straight along the frame (lay_finger), the thumb round the left.
    Rifle support: the fore-end across the palm from BELOW, palm up, the
    fingers up its right side, the thumb up its left (a cup). Pistol
    support: the same grip on the grip's axis from the left, its fingers
    over the firing hand's, the index under the trigger guard, the thumb
    forward along the frame. Returns per side the hand bone's frame in the
    gun frame (M) and the digits' pose bones' local matrices."""
    g = gun(kind)
    pose_rest(rig)
    R_, L_ = HandGeo(rig, parts, "r"), HandGeo(rig, parts, "l")
    nodes = gun_nodes_gl(kind)
    c, x, u, f, hx, hu, hf = g.box(nodes["grip"])
    if u.z < 0:
        u, f = -u, -f
    if f.y < 0:
        f = -f
    bore = Vector((0, 1, 0))
    rifle = kind == "rifle"
    three = ("middle", "ring", "pinky")
    # Right: the knuckles' heights on the grip. Rifle: the index knuckle
    # just under the receiver (the web high in the back of the grip).
    # Pistol: the middle finger snug under the trigger guard.
    a = haft_axis(R_, GUN_LEAN)
    ring_fingers(R_, a)
    if rifle:
        at, level = on_axis(c, u, gun_pt((0, 0.11, 0)).z - 0.012), "index"
        line = (Vector((0.03 + R_.rad["index"][1], 0, gun_pt((0, 0.11, 0)).z)), bore)    # along the receiver's lower right edge
    else:
        guard = gun_pt((0, 0.040 - 0.003, 0)).z
        at, level = on_axis(c, u, guard - R_.rad["middle"][0] - 0.002), "middle"
        line = (Vector((0.014 + R_.rad["index"][1], 0, gun_pt((0, 0.07, 0)).z)), bore)    # along the frame's right side, above the guard
    # The fingers close on the grip alone: the trigger guard and the receiver
    # stopped them early, open and fanned (rifle photo: a closed fist).
    gb = min(g.boxes, key=lambda b: g._sd(b, gun_pt(nodes["grip"])))
    # Pistol: the palm turned a little round the back strap (PISTOL_ROLL), the
    # web behind the grip and the thumb's root on its left, so the thumb can
    # lie forward along the frame; palm square to the right panel, its root
    # sat behind-right and the thumb could only reach up the slide.
    roll = math.radians(RIFLE_ROLL if rifle else PISTOL_ROLL_BODY.get(ACTIVE.get("_id"), PISTOL_ROLL))
    n_r = -x * math.cos(roll) + f * math.sin(roll)
    sd_r = (lambda p: g._sd(gb, p)) if rifle else g.sd
    for drop in range(0, 31, 3):
        Mr, fr, _ = fist_on_haft(R_, sd_r, a, n_r, at - u * (drop / 1000), ax=u, wrap=three, level=level, sink=GUN_SINK)
        # The web high on the back strap, but the thumb's root (its
        # metacarpal's flesh) not in the receiver or stock: the Vanguard's
        # thick thenar sat 15 mm in them with its index knuckle at the receiver.
        root = min(g.sd(Mr @ v) for v in R_.flesh["thumb"][0])
        if root >= -RIFLE_ROOT or not rifle:
            break
    if drop:
        print(f"  grip {ACTIVE.get('_id')} {kind}.r: {drop} mm down the grip, the thumb's root {root * 1000:.1f} mm in")
    # Both guns (pose anatomy pass: the pistol's firing fingers stood 3-6 mm
    # apart, a fan, with the rifle's alone drawn together).
    fr = snug_row(R_, Mr, sd_r, a, three, fr)
    if drop:      # straight along the frame at its knuckle's height (beside the trigger), not climbing to the receiver
        line = (Vector((0.016 + R_.rad["index"][1], 0, line[0].z - drop / 1000)), line[1])
    fr["index"] = lay_finger(R_, "index", Mr, g.sd, *line)
    rt = R_.rad["thumb"][2]
    if rifle:
        # Round the grip's left side onto the middle finger's last segment
        # (a fist's thumb: over the fingers, not up on the receiver).
        cm = digit_caps(R_, "middle", Mr, fr["middle"])
        mid = cm[2][0].lerp(cm[2][1], 0.5)
        t_r = mid - x * (cm[2][2] + rt)
        face_r = None
    else:
        # Laid forward along the left side, frame and grip panel, from its
        # own knuckle to over the trigger, no higher than the frame's flat
        # under the slide (pistol photos: both thumbs along the bore,
        # drooping a little, never up the slide; the support thumb under it).
        hi = gun_pt((0, PISTOL_FRAME[0], 0)).z
        t_r = Vector((-0.014 - rt, 0.03, hi - rt - THUMB_UNDER))
        face_r = lay_face(R_, Mr, -x, hi - rt - THUMB_UNDER, 0.03)
    th_r = solve_thumb(R_, Mr, capsules_sd(g.sd, hand_caps(R_, Mr, fr)), t_r, face_r,
                       None if rifle else THUMB_DROOP, meta=(g.sd, 0.008))
    if th_r[2:] == (0, 0, (0, 0, 0), 0):      # none keeps its root out: as before, unchecked
        th_r = solve_thumb(R_, Mr, capsules_sd(g.sd, hand_caps(R_, Mr, fr)), t_r, face_r, None if rifle else THUMB_DROOP)
    lt = L_.rad["thumb"][2]
    a = haft_axis(L_, GUN_LEAN)
    ring_fingers(L_, a)
    if rifle:
        # A cradle under the fore-end (solve_cradle): the web under its
        # belly, the thumb up its left side, the fingers up its right.
        sd_l = g.sd
        Ml, fl, th_l = solve_cradle(rig, L_, g, nodes)
    else:
        rcaps = hand_caps(R_, Mr, fr, th_r)
        sd_l = capsules_sd(g.sd, rcaps)
        at = on_axis(c, u, guard - L_.rad["index"][0] - 0.002)
        top = hi - 2 * rt - 0.002
        t_l = Vector((-0.014 - lt, 0.045, top))
        # Square to the left panel first; where its thumb cannot then be laid
        # along the frame (the Vanguard's: its root behind and inside the
        # firing hand, 17 mm right of the frame), the hand turned about the
        # grip, a little more each time, until the thumb's root comes round
        # to the left side and the thumb lies forward under the firing thumb.
        best = None
        for turn in SUPPORT_TURN:
            r_ = math.radians(turn)
            ring_fingers(L_, a)
            Ml, fl, _ = fist_on_haft(L_, sd_l, a, x * math.cos(r_) + f * math.sin(r_), at, ax=u, level="index", sink=GUN_SINK)
            face_l = lay_face(L_, Ml, -x, top, 0.045)
            sd_lt = capsules_sd(sd_l, hand_caps(L_, Ml, fl))
            th_l = solve_thumb(L_, Ml, sd_lt, t_l, face_l, THUMB_DROOP)
            cs = digit_caps(L_, "thumb", Ml, th_l[4], thumb_rot(th_l, L_.chain["thumb"]))
            off = face_dist(face_l, cs[2][1], cs[2][2])
            print(f"  support {ACTIVE.get('_id')} pistol.l: turned {turn} deg, thumb {off * 100:.1f} cm off the frame")
            if best is None or off < best[0] - 0.002:
                best = (off, Ml, fl, th_l, face_l, sd_lt, dict(L_.spread), dict(L_.hinge), dict(L_.off), dict(L_.rad))
            if off <= 0.005:
                break
        off, Ml, fl, th_l, face_l, sd_lt, L_.spread, L_.hinge, L_.off, L_.rad = best
    if not rifle:
        if off > 0.01:
            # Still too deep behind the firing hand to lay it: reach forward
            # under the firing thumb instead.
            th_l = solve_thumb(L_, Ml, sd_lt, gun_pt((-0.014 - lt, 0.066, -0.06)))
    return {side: digits_basis(rig, kind, side, geo, M, fing, th)
            for side, geo, M, fing, th in (("r", R_, Mr, fr, th_r), ("l", L_, Ml, fl, th_l))}


def digits_basis(rig, kind, side, geo, M, fing, th):
    """A solved hand (fingers `fing`, thumb `th`) as its digits' pose-bone
    local matrices, checked against the model: the index and thumb tips,
    both ways. Leaves the rig at rest."""
    pose_rest(rig)
    R0 = geo.M0.to_3x3()
    for d, a in fing.items():
        pre = Matrix.Rotation(math.radians(geo.spread.get(d, 0)), 3, geo.n)
        if geo.spread.get(d):
            swing(rig, f"{d}_01_{side}", R0 @ geo.n, geo.spread[d])
        for seg, deg_ in zip(("01", "02", "03"), a):
            swing(rig, f"{d}_{seg}_{side}", R0 @ (pre @ geo.hinge[d]), deg_)
    A, B, al, be, gg, tw = th
    tp = geo.chain["thumb"]
    swing(rig, f"thumb_01_{side}", R0 @ A, al)
    swing(rig, f"thumb_01_{side}", R0 @ B, be)
    Rab = Matrix.Rotation(math.radians(be), 3, B) @ Matrix.Rotation(math.radians(al), 3, A)
    swing(rig, f"thumb_01_{side}", R0 @ (Rab @ (tp[1] - tp[0])).normalized(), tw)
    for seg, deg_ in zip(("02", "03"), gg[1:]):
        swing(rig, f"thumb_{seg}_{side}", R0 @ (thumb_rot(th, tp) @ geo.hinge["thumb"]), deg_)
    # The model and the rig must agree: the index tip, both ways.
    tip = geo.M0.inverted() @ (pb(rig, f"index_03_{side}").matrix @ Vector((0, pb(rig, f"index_03_{side}").bone.length, 0)))
    ip = Matrix.Rotation(math.radians(geo.spread.get("index", 0)), 3, geo.n)
    ic = geo.chain["index"]
    drift = (tip - bend([ic[0]] + [ic[0] + ip @ (p - ic[0]) for p in ic[1:]], ip @ geo.hinge["index"], fing["index"])[3]).length
    Rt = thumb_rot(th, tp)
    ttip = geo.M0.inverted() @ (pb(rig, f"thumb_03_{side}").matrix @ Vector((0, pb(rig, f"thumb_03_{side}").bone.length, 0)))
    drift = max(drift, (ttip - bend([tp[0]] + [tp[0] + Rt @ (p - tp[0]) for p in tp[1:]], Rt @ geo.hinge["thumb"], gg)[3]).length)
    basis = {n: pb(rig, n).matrix_basis.copy() for d in FINGERS + ("thumb",) for n in (f"{d}_01_{side}", f"{d}_02_{side}", f"{d}_03_{side}")}
    print(f"grip {ACTIVE.get('_id')} {kind}.{side}: fingers " +
          " ".join(f"{d}=" + "/".join(f"{x_:.0f}" for x_ in fing[d]) for d in FINGERS) +
          f" thumb={al}/{be}/{tw}/" + "/".join(f"{x_:.0f}" for x_ in gg[1:]) + f" model drift {drift * 1000:.1f} mm")
    pose_rest(rig)
    return dict(M=M, basis=basis, geo=geo)


# ---- contact grips, melee (Phase 27) -----------------------------------------
# The same construction on a hand weapon's real mesh (art/items/<id>.glb,
# melee.py's frame: blade or haft along +Y out of the fist, edge +Z,
# `grip` at the origin, `fore` the second hand on a two-hander): a hammer
# grip -- the haft along the knuckle row, the thumb side toward the blade,
# the knuckles toward the edge, the blade leaning GRIP_LEAN past square to a
# straight wrist; the four fingers close round it in one row; the thumb the
# other way round, across them.
# One-handers share the sword's hilt, two-handers the greatsword's (both
# hilts ~4 cm thick, melee.py R1 and R2; its SPACING puts every `fore` 0.18 m down).
MELEE_ASSET = {"melee": "melee.sword", "melee2h": "melee.greatsword"}
_BLADES = {}


class Blade:
    """A hand weapon's mesh, weapon frame, with a signed distance (by the
    nearest face's normal) and its nodes."""

    def __init__(self, kind):
        from mathutils.bvhtree import BVHTree
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(ART, "items", MELEE_ASSET[kind].replace(".", "_") + ".glb"))
        new = [o for o in bpy.data.objects if o not in before]
        update()
        verts, polys, self.nodes = [], [], {}
        for o in new:
            if o.type == "MESH":
                b = len(verts)
                verts += [o.matrix_world @ v.co for v in o.data.vertices]
                polys += [[b + i for i in p.vertices] for p in o.data.polygons]
            elif o.type == "EMPTY":
                self.nodes[o.name.split(".")[0]] = o.matrix_world.translation.copy()
        meshes = {o.data for o in new if o.type == "MESH"}
        mats = {m for me in meshes for m in me.materials if m is not None}
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        for me in meshes:
            bpy.data.meshes.remove(me)
        for m in mats:
            if m.users == 0:
                bpy.data.materials.remove(m)
        for im in list(bpy.data.images):
            if im.users == 0:
                bpy.data.images.remove(im)
        self.bvh = BVHTree.FromPolygons(verts, polys)

    def sd(self, p):
        loc, nrm, _, d = self.bvh.find_nearest(p)
        if loc is None:
            return 1.0
        return d if (p - loc).dot(nrm) >= 0 else -d


def blade(kind):
    if kind not in _BLADES:
        _BLADES[kind] = Blade(kind)
    return _BLADES[kind]


GRIP_LEAN = 20     # degrees (at least) a held blade leans past square to the forearm, toward the fingers (hammer grip, wrist straight)
FIST_TILT = {"index": 86, "middle": 83, "ring": 80, "pinky": 77}   # degrees each closing finger makes with the haft: the rings lean a little toward the thumb, more toward the pinky, so the four close up against each other as a fist's do


def haft_axis(geo, lean=GRIP_LEAN):
    """A hammer grip's haft in the hand frame: across the palm along the
    knuckle row, the index (thumb) end toward the blade, at 90 - lean degrees
    to the knuckle direction (the forearm, wrist straight). The knuckle row
    itself runs 76 (MakeHuman) / 69 (Vanguard) degrees off it: the haft
    lies along it, turned toward the fingers only as far as `lean` asks
    (MakeHuman 6 degrees; a haft crossing the row further pressed the
    index knuckle into it and left the pinky's off it)."""
    across = geo.n.cross(geo.k).normalized()
    row = geo.chain["index"][0] - geo.chain["pinky"][0]
    if across.dot(row) < 0:
        across = -across
    t = min(math.radians(90 - lean), row.angle(geo.k))
    return (geo.k * math.cos(t) + across * math.sin(t)).normalized()


def ring_fingers(geo, a, tilt=None):
    """Set each finger to close round a haft along `a` (hand frame): drawn
    together about the palm normal until it meets the haft at `tilt` degrees
    (the rest hand's fan undone: one row, neighbours touching), then bent
    about the haft's own direction (made square to the finger), so the four
    wrap it as parallel rings."""
    for f in FINGERS:
        ring_one(geo, f, a, (tilt or FIST_TILT)[f])


def ring_one(geo, f, a, want, lim=45):
    """ring_fingers() for one finger, at `want` degrees to the haft `a`
    (drawn round at most `lim` degrees)."""
    P = geo.chain[f]
    d = (P[1] - P[0]).normalized()
    sig = min(range(-lim, lim + 1), key=lambda s: abs(math.degrees((Matrix.Rotation(math.radians(s), 3, geo.n) @ d).angle(a)) - want) + 0.02 * abs(s))
    pre = Matrix.Rotation(math.radians(sig), 3, geo.n)
    d2 = pre @ d
    h = (a - d2 * a.dot(d2)).normalized()
    if h.dot(d2.cross(geo.n)) < 0:      # + closes toward the palm
        h = -h
    geo.spread[f] = sig
    geo.set_hinge(f, pre.inverted() @ h)


def fist_on_haft(geo, sd, a, n_w, at, ax=Vector((0, 1, 0)), wrap=FINGERS, level=None, seat=tuple(range(12, 46, 3)),
                 maxes=FINGER_MAX, joints=(0, 1, 2), sink=(PALM_SINK, 30)):
    """The constructed hammer grip: the hand frame (hand bone -> weapon)
    with the haft axis `a` (hand frame) along `ax` (weapon), the palm toward
    the haft (its normal along `n_w`, weapon), the haft running through the
    palm where the fingers meet it -- the line of the knuckles, `s` mm
    toward the wrist and as deep in as the palm's flesh allows (`sink`: how
    deep, past 1 in n of the palm's samples; n = 0: none past it) -- through
    `at`: the knuckles' middle there, or with `level` = digit, that digit's
    knuckle level with `at` along the haft. Only that seat (s) is chosen:
    the `wrap` fingers close by contact (close_digit), the seat whose
    fingertips come furthest round the haft, none through it, wins.
    Returns (M, fingers, s)."""
    ax = Vector(ax).normalized()
    R = frame(ax, n_w) @ frame(a, geo.n).inverted()
    kn = sum((geo.chain[f][0] for f in FINGERS), Vector()) / 4
    if level is not None:
        at = Vector(at) - ax * (geo.chain[level][0] - kn).dot(a)
    kperp = (geo.k - a * geo.k.dot(a)).normalized()
    best = None
    for s in seat:
        for t in range(0, 70):
            C = kn + geo.n * (t / 1000) - kperp * (s / 1000)
            M = Matrix.Translation(at - R @ C) @ R.to_4x4()
            if sorted(sd(M @ v) for v in geo.palm)[len(geo.palm) // sink[1] if sink[1] else 0] >= -sink[0]:
                break
        if t < 10 and (s != seat[-1] or best is not None):   # the palm clear with the haft at the knuckle line:
            continue                                         # past the heel, no seat (the last one if none is left)
        ang = {d: close_digit(geo, d, M, sd, maxes, joints, whole=joints[0] != 0) for d in wrap}
        # Round the haft: each fingertip's angle from where its knuckle
        # starts, about the haft, past the far side back to the palm.
        score, inside = 0.0, 0
        for d in wrap:
            cs = digit_caps(geo, d, M, ang[d])
            k0 = (M @ geo.chain[d][0]) - at
            tp = cs[2][1] - at
            u0 = k0 - ax * k0.dot(ax)
            u1 = tp - ax * tp.dot(ax)
            score += abs(math.degrees(math.atan2(u0.cross(u1).dot(ax), u0.dot(u1))))
            inside += sum(1 for s_ in range(3) if seg_depth(cs, sd, s_) < -0.004)
        score -= 40 * inside
        print(f"  fist {ACTIVE.get('_id')} {geo.side}: seat {s} mm deep {t} mm score {score:.0f} inside {inside} fingers " +
              " ".join("/".join(f"{x_:.0f}" for x_ in ang[d]) for d in wrap))
        if best is None or score > best[0]:
            best = (score, M, ang, s)
    return best[1], best[2], best[3]


def solve_melee(rig, parts, kind):
    """One fist (`melee`) or two (`melee2h`) on the hilt: a constructed
    hammer grip (fist_on_haft), not a free search. The haft along the knuckle
    row, the thumb end toward the blade; two hands the same way up, the left
    MELEE_SPACING lower at `fore`, palms on opposite sides of the haft.
    Per side the hand bone's frame in the weapon's (M) and the digits' local
    matrices."""
    w = blade(kind)
    pose_rest(rig)
    X, Y = Vector((1, 0, 0)), Vector((0, 1, 0))
    out = {}
    for side in (("r", "l") if kind == "melee2h" else ("r",)):
        geo = HandGeo(rig, parts, side)
        at = w.nodes["grip" if side == "r" else "fore"]
        a = haft_axis(geo)
        ring_fingers(geo, a)
        # Palms face each other across the haft: then both hands' knuckles
        # come out toward the edge (+Z) and both thumbs toward the blade.
        M, fing, _ = fist_on_haft(geo, w.sd, a, X if side == "r" else -X, at)
        # The thumb the other way round the haft, across the fingers where
        # they come round its far side: between the index's fingertip and
        # the middle finger's last segment. (Over the index's middle
        # segment, as on a thin hilt, it cannot reach: on a haft this thick
        # that segment is still on the knuckle side.)
        ci = digit_caps(geo, "index", M, fing["index"])
        cm = digit_caps(geo, "middle", M, fing["middle"])
        mid = (ci[2][1] + cm[2][0].lerp(cm[2][1], 0.5)) * 0.5
        radial = mid - at - Y * (mid - at).dot(Y)
        target = mid + radial.normalized() * (ci[2][2] + geo.rad["thumb"][2])
        th = solve_thumb(geo, M, capsules_sd(w.sd, hand_caps(geo, M, fing)), target)
        out[side] = digits_basis(rig, kind, side, geo, M, fing, th)
        # The client still hangs a hand weapon on `hand.<side>` (until it
        # reads this hold): how far that mount is from where this fist holds the grip.
        mnt = geo.M0.inverted() @ (rig.matrix_world.inverted() @ bpy.data.objects["hand." + side].matrix_world.translation)
        off = mnt - M.inverted() @ at
        print(f"  melee {ACTIVE.get('_id')} {kind}.{side}: hand.{side} mount {off.length * 1000:.0f} mm from the solved socket "
              f"(toward the knuckles {off.dot(geo.k) * 1000:.0f}, off the palm {off.dot(geo.n) * 1000:.0f})")
    return out


def gun_nodes_gl(kind):
    sys.path.append(os.path.join(ART, "tools"))
    import gun_holds   # noqa: E402
    return next(w for w in gun_holds.WEAPONS if w[0] == GUN_ASSET[kind])[3]


def hold_empties(rig, holds):
    """`hold.<kind>.<side>`: the weapon's socket (`grip` right, `fore` left)
    as the solved hand holds it, riding the hand bone -- the client puts this
    frame ON the socket (HandIk). Made at the rest pose. Guns: rifle, pistol,
    both sides; melee: `melee` right only, `melee2h` both."""
    for kind, H in holds.items():
        nodes = gun(kind).nodes if kind in GUN_ASSET else blade(kind).nodes
        for side, socket in (("r", "grip"), ("l", "fore")):
            if side not in H:
                continue
            h = H[side]
            e = bpy.data.objects.new(f"hold.{kind}.{side}", None)
            bpy.context.scene.collection.objects.link(e)
            e.parent = rig
            e.parent_type = "BONE"
            e.parent_bone = "hand_" + side
            update()
            e.matrix_world = rig.matrix_world @ h["geo"].M0 @ h["M"].inverted() @ Matrix.Translation(nodes[socket])


def gun_frame(kind, G, forward):
    """The gun's frame in the body's: `grip` at G, the bore along `forward`, top up."""
    f = Vector(forward).normalized()
    up = Vector((0, 0, 1))
    up = (up - f * up.dot(f)).normalized()
    R = Matrix((f.cross(up), f, up)).transposed()
    return Matrix.Translation(Vector(G) - R @ gun(kind).nodes["grip"]) @ R.to_4x4()


def anat_cost(fl, dv, rl):
    """The client's HandIk.AnatCost: degrees past each human limit (weighted)
    plus a small pull toward the neutral wrist and an untwisted forearm."""
    over = max(0.0, abs(fl) - FLEX_MAX) + max(0.0, -dv - ULNAR_MAX) + max(0.0, dv - RADIAL_MAX) + max(0.0, abs(rl) - ROLL_MAX)
    return 6 * over + 0.5 * abs(fl) + 0.6 * abs(dv) + 0.4 * abs(rl)


ELBOW_DROP = 0.06   # metres the elbow stays under the wrist (client HandIk.StraightDrop)


def anat_elbow(rig, side, H, pole=None, drop=ELBOW_DROP):
    """Where the elbow goes for the hand bone at H (armature space): of the
    circle the two bones allow, the place that asks least of the wrist and
    the forearm's roll (anat_cost; the client's HandIk.BestElbow), ELBOW_DROP
    under the wrist; `pole`, if given, a light tie-break toward it.
    Returns (elbow, cost, (flex, dev, roll))."""
    B = rig.data.bones
    Mh = B["hand_" + side].matrix_local.inverted()
    kl = Mh @ B["middle_01_" + side].head_local
    rl_ = (Mh @ B["index_01_" + side].head_local) - (Mh @ B["pinky_01_" + side].head_local)
    R3 = H.to_3x3().normalized()
    k, row = R3 @ kl, R3 @ rl_
    S = head_of(rig, "upperarm_" + side)
    l1, l2 = pb(rig, "upperarm_" + side).bone.length, pb(rig, "lowerarm_" + side).bone.length
    W = H.translation
    d = W - S
    dist = max(abs(l1 - l2) + 1e-4, min(d.length, (l1 + l2) * REACH))
    dn = d.normalized()
    ca = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))
    a = math.acos(ca)
    ref = Vector((0, 0, -1))
    p0 = (ref - dn * ref.dot(dn))
    p0 = p0.normalized() if p0.length > 1e-6 else Vector((1, 0, 0))
    w = S + dn * dist
    best = None
    for phi in range(0, 360, 5):
        p = Quaternion(dn, math.radians(phi)) @ p0
        e = S + dn * math.cos(a) * l1 + p * math.sin(a) * l1
        fl, dv, rl = _anat(S, e, w, k, row, side)
        c = anat_cost(fl, dv, rl)
        if drop is not None and e.z > w.z - drop:
            c += 1000 + (e.z - w.z) * 1000
        if pole is not None:
            c += 0.03 * math.degrees(p.angle(Vector(pole) - dn * Vector(pole).dot(dn))) if (Vector(pole) - dn * Vector(pole).dot(dn)).length > 1e-6 else 0
        if best is None or c < best[1]:
            best = (e, c, (fl, dv, rl))
    return best


def best_turn(rig, side, target, hand_at, span=180, step=10, pref=0.03, drop=None):
    """The turn (radians) whose hand frame hand_at(turn) (3x3, armature
    space), the wrist at `target`, asks least of the arm (anat_elbow), a
    little cost per degree of turn."""
    best = None
    for d in range(-span, span + 1, step):
        r_ = math.radians(d)
        Hm = hand_at(r_).to_4x4()
        Hm.translation = Vector(target)
        c = anat_elbow(rig, side, Hm, drop=drop)[1] + pref * abs(d)
        if best is None or c < best[0]:
            best = (c, r_)
    return best[1]


def put_hand(rig, side, W, h, pole, drop=ELBOW_DROP):
    """The solved hand `h` on the gun at W (body space): the arm by IK, its
    elbow where the wrist and forearm are asked least (anat_elbow; the
    client's HandIk takes it as its hint), the hand turned exactly, the
    digits as solved. Returns how far the wrist fell short."""
    H = W @ h["M"]
    rest_fingers(rig, side)
    target = H.translation
    e, _, _ = anat_elbow(rig, side, H, drop=drop)
    reach(rig, side, target, e - head_of(rig, "upperarm_" + side))
    hinge_roll(rig, side)
    update()
    cur = pb(rig, "hand_" + side).matrix.to_3x3().normalized()
    rotate_about_head(rig, "hand_" + side, (H.to_3x3().normalized() @ cur.inverted()).to_quaternion())
    for n, m in h["basis"].items():
        pb(rig, n).matrix_basis = m
    update()
    return target - head_of(rig, "hand_" + side)


def gun_hold(rig, kind, G, forward, pole_r=(0.6, -0.3, -0.8), pole_l=(-0.7, 0.2, -0.7)):
    """First person: both hands on the gun as solved (solve_hold), the gun's
    grip at G, bore along `forward`. A hand that cannot get there brings the
    gun to it (as rifle()/pistol() do). Returns the grip point used."""
    H = ACTIVE["_holds"][kind]
    if kind == "rifle":
        blade_stance(rig, BLADE_RIFLE)
    else:
        pole_r, pole_l = (0.6, -0.4, -0.7), (-0.6, -0.4, -0.7)
    f = Vector(forward).normalized()
    G = Vector(G)
    left = put_cradle if kind == "rifle" else put_hand
    for _ in range(3):   # a fixed count: a hold that corrects on one key and not the next pops
        G = G - put_hand(rig, "r", gun_frame(kind, G, f), H["r"], pole_r)
        miss = left(rig, "l", gun_frame(kind, G, f), H["l"], pole_l)
        G = G - (f * miss.length * 1.3 if kind == "rifle" else miss)
    put_hand(rig, "r", gun_frame(kind, G, f), H["r"], pole_r)
    OFF_WEAPON["l"] = left(rig, "l", gun_frame(kind, G, f), H["l"], pole_l).length
    return G


def hinge_roll(rig, side):
    """Turn the upper arm about its own line (the humerus's roll: the elbow
    stays put) until the elbow bends about the hinge it has at rest, then
    aim the forearm again. reach() aims each bone by its least turn, which
    leaves the forearm rolled off the elbow's hinge: the hand's turn about
    the forearm (ArmTwist's share, the wrist's skin) then read 20-35 degrees
    more than the forearm really turns (cradle: 85-95 for a 60-degree roll)."""
    B = rig.data.bones
    up, lo, ha = B["upperarm_" + side], B["lowerarm_" + side], B["hand_" + side]
    h0 = (lo.head_local - up.head_local).cross(ha.head_local - lo.head_local)
    h0 = up.matrix_local.inverted().to_3x3() @ h0.normalized()
    S, E, Wr = head_of(rig, "upperarm_" + side), head_of(rig, "lowerarm_" + side), head_of(rig, "hand_" + side)
    u = (E - S).normalized()
    want = (E - S).cross(Wr - E)
    if want.length < 1e-6:
        return
    have = pb(rig, "upperarm_" + side).matrix.to_3x3().normalized() @ h0
    a = (have - u * have.dot(u)).normalized()
    b = (want - u * want.dot(u)).normalized()
    rotate_about_head(rig, "upperarm_" + side, Quaternion(u, math.atan2(a.cross(b).dot(u), a.dot(b))))
    aim(rig, "lowerarm_" + side, Wr - head_of(rig, "lowerarm_" + side))
    update()


def put_cradle(rig, side, W, h, pole):
    """put_hand() for the rifle's support hand: the elbow hung where the
    cradle asks least of the wrist and the forearm (cradle_elbow) -- the
    client's HandIk takes this clip's elbow as its pole -- then the hand
    turned exactly and the digits as solved. `pole` is unused."""
    H = W @ h["M"]
    rest_fingers(rig, side)
    S = head_of(rig, "upperarm_" + side)
    l1, l2 = pb(rig, "upperarm_" + side).bone.length, pb(rig, "lowerarm_" + side).bone.length
    _, e, _ = cradle_elbow(h["geo"], H, S, l1, l2, side)
    reach(rig, side, H.translation, e - S)
    hinge_roll(rig, side)
    cur = pb(rig, "hand_" + side).matrix.to_3x3().normalized()
    rotate_about_head(rig, "hand_" + side, (H.to_3x3().normalized() @ cur.inverted()).to_quaternion())
    for n, m in h["basis"].items():
        pb(rig, n).matrix_basis = m
    update()
    return H.translation - head_of(rig, "hand_" + side)

# ---- melee -------------------------------------------------------------------
# A hand weapon sits in the fist with its blade (haft) out of the THUMB side
# and its edge toward the KNUCKLES. Both read off the bones the same way here
# and in the client (EntityViews.BladeFrame): blade = index_01 - pinky_01
# (the knuckle row, thumb side), made square to knuckles = middle_01 - hand.
# Poses below say where the fist goes and where the blade/edge point; the
# client hangs the weapon on hand.r along that frame, so the clip IS the hold.
MELEE_SPACING = 0.18   # a two-hander: the left fist this far down the haft (melee.py SPACING)


def blade_frame(rig, side):
    """(blade, knuckles), world: the fist's blade axis and edge direction."""
    update()
    P = lambda n: pb(rig, n + "_" + side).matrix.translation
    k = (P("middle_01") - P("hand")).normalized()
    row = P("index_01") - P("pinky_01")
    return (row - k * row.dot(k)).normalized(), k


def edge_for(blade):
    """The default edge: forward (+Y), square to the blade; down for a blade
    that itself points forward."""
    a = Vector(blade).normalized()
    e = Vector((0, 1, 0)) - a * a.y
    if e.length < 0.3:
        e = Vector((0, 0, -1)) - a * -a.z
    return e.normalized()


def grip_blade(rig, side, want, blade, edge, pole, solved=None):
    """Close a fist on `want` with the blade along `blade` and the edge along
    `edge` (world): grip()'s loop, turning the hand by its knuckle row. With
    `solved` (solve_melee: first person) the fingers are that contact hold's,
    closed on the real hilt, instead of a fixed curl."""
    A, E = Vector(blade).normalized(), Vector(edge).normalized()
    if solved is not None and side in solved:
        return grip_solved(rig, side, want, A, E, pole, solved[side])
    want = comfortable(rig, side, want)
    target = Vector(want) - E * 0.07
    E0 = (Vector(edge) - A * Vector(edge).dot(A)).normalized()
    for _ in range(5):
        rest_fingers(rig, side)
        reach(rig, side, target, pole, toward=E)
        # The edge leads where the pose says only as far as the arm goes
        # (pose anatomy pass): the fist turned round the haft to the turn
        # whose arm asks least of the wrist and the forearm's roll
        # (best_turn / anat_elbow), the elbow where that puts it. (The old
        # rule turned it only until the knuckles were within 60 degrees of
        # the pole's forearm: third-person swings at 84-94 sideways, 95 bent.)
        a0, k0 = blade_frame(rig, side)
        D = frame(k0, a0).inverted() @ pb(rig, "hand_" + side).matrix.to_3x3().normalized()
        turn = best_turn(rig, side, target, lambda r_: frame(Quaternion(A, r_) @ E0, A) @ D)
        E = Quaternion(A, turn) @ E0
        Hm = (frame(E, A) @ D).to_4x4()
        Hm.translation = target
        e, _, _ = anat_elbow(rig, side, Hm, drop=None)
        reach(rig, side, target, e - head_of(rig, "upperarm_" + side))
        hinge_roll(rig, side)
        a0, k0 = blade_frame(rig, side)
        rotate_about_head(rig, "hand_" + side, (frame(E, A) @ frame(k0, a0).inverted()).to_quaternion())
        curl_each(rig, side, (85, 90, 90, 90), 0)
        wrap_thumb(rig, side)
        miss = Vector(want) - mount_at(rig, side)
        if miss.length < 0.002:
            break
        target += miss


def weapon_rot(A, E):
    """The weapon frame's turn, world: +Y along the blade A, +Z the edge E."""
    Z = (E - A * E.dot(A)).normalized()
    return Matrix((A.cross(Z), A, Z)).transposed()


def grip_solved(rig, side, want, A, E, pole, h):
    """grip_blade() with a solved hold `h` (first person): the hand turned
    exactly as the hammer grip holds the weapon (blade A, edge E), the
    forearm led along the hand's knuckles (a straight wrist), the digits as
    solved; the palm mount on `want`. Past WRIST_EASE the weapon rolls round
    its haft toward the forearm, as grip_blade's does."""
    want = comfortable(rig, side, want)
    E0 = (E - A * E.dot(A)).normalized()
    k = h["M"].to_3x3() @ h["geo"].k            # the knuckles, weapon frame
    roll = 0.0
    target = None
    for _ in range(5):
        if target is None:
            target = Vector(want) - (weapon_rot(A, E0) @ k).normalized() * 0.07
        # Pose anatomy pass: the weapon (the fist with it) turned round its
        # haft to where the arm holds it with the least wrist bend and
        # forearm roll (anat_elbow), a little cost per degree off the
        # authored edge; the elbow where that search put it. (The old
        # rule -- the smallest turn bringing the knuckles within 60 degrees
        # of whatever forearm the pole gave -- rolled forearms 100-160.)
        roll = best_turn(rig, side, target, lambda r_: Quaternion(A, r_).to_matrix() @ weapon_rot(A, E0) @ h["M"].to_3x3())
        Rw = Quaternion(A, roll).to_matrix() @ weapon_rot(A, E0)
        H = Rw @ h["M"].to_3x3()
        rest_fingers(rig, side)
        Hm = H.to_4x4()
        Hm.translation = target
        e, _, _ = anat_elbow(rig, side, Hm, drop=None)
        reach(rig, side, target, e - head_of(rig, "upperarm_" + side))
        hinge_roll(rig, side)
        cur = pb(rig, "hand_" + side).matrix.to_3x3().normalized()
        rotate_about_head(rig, "hand_" + side, (H.normalized() @ cur.inverted()).to_quaternion())
        for n, m in h["basis"].items():
            pb(rig, n).matrix_basis = m
        update()
        miss = Vector(want) - mount_at(rig, side)
        if miss.length < 0.002:
            break
        target += miss


def melee1(rig, G, forward, edge=None, pole_r=(0.7, -0.3, -0.6), solved=None):
    """One hand on the hilt at G, blade along `forward`; the left hand loose
    at the hip, a fist."""
    grip_blade(rig, "r", G, forward, edge if edge is not None else edge_for(forward), pole_r, solved)
    reach(rig, "l", (-0.24, 0.16, 1.02), (-0.6, -0.2, -0.8), hand_dir=(0.1, 0.5, -0.85))
    curl(rig, "l", CURL * 1.6, thumb=CURL * 0.4)


def melee2(rig, G, forward, edge=None, pole_r=(0.7, -0.3, -0.6), pole_l=(-0.7, -0.2, -0.7), solved=None):
    """Both fists on the haft: the right at G (nearer the blade), the left
    MELEE_SPACING down toward the pommel, same blade and edge. With `solved`
    (first person) the weapon is where the right fist's contact hold has it
    and the left hand goes on its `fore` as solved (put_hand, as gun_hold
    does): the two fists' mounts are not where either hand holds the hilt."""
    A = Vector(forward).normalized()
    E = Vector(edge) if edge is not None else edge_for(A)
    G = Vector(G)
    for _ in range(8):
        grip_blade(rig, "r", G, A, E, pole_r, solved)
        if solved is not None:
            W = pb(rig, "hand_r").matrix @ solved["r"]["M"].inverted()
            F = blade("melee2h").nodes["fore"]
            # The left fist may turn round the haft (it is round enough):
            # whichever turn bends its wrist least, a little cost per degree
            # so an easy hold stays square (a spin's far side folded it 116).
            # Pose anatomy pass: judged by the arm (anat_cost: wrist and
            # forearm roll against the human limits), not the bend alone.
            def bent(deg_):
                Wt = W @ Matrix.Translation(F) @ Matrix.Rotation(math.radians(deg_), 4, "Y") @ Matrix.Translation(-F)
                put_hand(rig, "l", Wt, solved["l"], pole_l, drop=None)
                return anat_cost(*arm_numbers(rig, "l")) + 0.05 * abs(deg_)
            turn = min(range(-120, 121, 15), key=bent)
            miss = put_hand(rig, "l", W @ Matrix.Translation(F) @ Matrix.Rotation(math.radians(turn), 4, "Y") @ Matrix.Translation(-F), solved["l"], pole_l, drop=None)
            OFF_WEAPON["l"] = miss.length
            G = G - miss
            continue
        L = mount_at(rig, "r") - A * MELEE_SPACING      # the haft is rigid in the right fist
        grip_blade(rig, "l", L, A, E, pole_l, solved)
        miss = L - mount_at(rig, "l")
        OFF_WEAPON["l"] = miss.length
        G = G - miss                                     # the left cannot get there: bring the haft to it


def keyed(keys, t):
    """Piecewise-linear pose targets: keys = [(t, G, blade, edge|None), ...]
    -> (G, blade, edge) at t, eased in each span."""
    for (t0, g0, a0, e0), (t1, g1, a1, e1) in zip(keys, keys[1:]):
        if t <= t1:
            x = 0.0 if t1 <= t0 else max(0.0, min(1.0, (t - t0) / (t1 - t0)))
            x = x * x * (3 - 2 * x)
            a = Vector(a0).normalized().lerp(Vector(a1).normalized(), x).normalized()
            e0 = Vector(e0) if e0 is not None else edge_for(a0)
            e1 = Vector(e1) if e1 is not None else edge_for(a1)
            e = e0.lerp(e1, x)
            e = (e - a * e.dot(a)).normalized()
            return Vector(g0).lerp(Vector(g1), x), a, e
    _, g, a, e = keys[-1]
    return Vector(g), Vector(a).normalized(), (Vector(e) if e is not None else edge_for(a))


M1_AIM3P = dict(G=(0.24, 0.28, 1.05), forward=(0.05, 0.55, 0.83))      # blade up and forward at the hip
M1_FP = dict(G=(0.22, 0.50, 1.42), forward=(-0.12, 0.45, 0.88))   # first person: the fist at arm's length low right, the blade up and away from the lens (tipped BACK it passed 10 cm from the eye and filled the corner as a slab)
M1_LOWER = dict(G=(0.24, 0.44, 1.47), forward=(-0.75, 0.60, -0.15))   # point down and across, the fist still in view
M2_AIM3P = dict(G=(0.04, 0.32, 1.10), forward=(0.30, 0.42, 0.86))       # two-hander held up across the body: blade over the RIGHT shoulder, so the pommel hand sits ahead of the belly, not through it (playtest 2026-10-06: the old left-leaning blade put the left fist at the right hip and the forearm through the torso)
M2_FP = dict(G=(0.16, 0.50, 1.40), forward=(-0.10, 0.45, 0.88))
M2_LOWER = dict(G=(0.18, 0.40, 1.22), forward=(0.10, 0.30, 0.95))   # arms pass 3: forward (-0.05, 0.25, 0.97) -> (0.10, 0.30, 0.95), the left hand was 32-43 radial   # a wall is in the way: the blade upright, the fists dropped to the belt (pose anatomy pass: across the view at (0.20, 0.44, 1.45) bent the right wrist 48-56 toward the little finger, low and forward 47-65)

# Swings: (t, fist, blade, edge). The edge leads the motion. Third person
# twists the chest with it. The one-handed third-person swing is UAL's
# (third_person); the two-hander has no UAL clip and keeps these.
SWING2 = [(0.0, *M2_AIM3P.values(), None),
          (0.35, (0.30, -0.02, 1.60), (0.35, -0.55, 0.75), (0.1, 0.8, 0.55)),
          (0.60, (0.02, 0.50, 1.15), (-0.55, 0.8, -0.2), (-0.3, 0.0, -0.95)),
          (0.82, (-0.18, 0.30, 0.88), (-0.5, 0.2, -0.85), (-0.7, -0.6, 0.3)),
          (1.0, *M2_AIM3P.values(), None)]
SPIN = [(0.0, *M2_AIM3P.values(), None),                     # out to the right, flat, then all the way round
        (0.15, (0.30, 0.30, 1.18), (0.80, 0.55, 0.20), (-0.5, 0.75, 0.0)),
        (0.85, (0.30, 0.30, 1.18), (0.80, 0.55, 0.20), (-0.5, 0.75, 0.0)),
        (1.0, *M2_AIM3P.values(), None)]
FP_SWING1 = [(0.0, *M1_FP.values(), None),
             (0.25, (0.34, 0.40, 1.62), (0.15, -0.2, 0.97), (0.0, 0.98, 0.2)),   # wound up out to the right, an arm's length off: at the ear it filled a third of the frame
             (0.55, (-0.04, 0.50, 1.59), (-0.85, 0.5, 0.1), (-0.3, -0.35, -0.9)),
             (0.80, (-0.24, 0.36, 1.29), (-0.5, 0.3, -0.8), (-0.7, -0.5, 0.25)),
             (1.0, *M1_FP.values(), None)]
FP_SWING2 = [(0.0, *M2_FP.values(), None),
             (0.30, (0.32, 0.42, 1.60), (0.65, -0.30, 0.70), (0.1, 0.85, 0.5)),   # the head out to the right, not over the lens
             (0.58, (-0.02, 0.52, 1.49), (-0.5, 0.85, -0.1), (-0.3, 0.1, -0.95)),
             (0.82, (-0.20, 0.34, 1.19), (-0.5, 0.25, -0.83), (-0.7, -0.6, 0.3)),
             (1.0, *M2_FP.values(), None)]
FP_SPIN = [(0.0, *M2_FP.values(), None),                     # first person: a wide flat sweep right to left
           (0.30, (0.30, 0.22, 1.54), (0.9, 0.3, 0.3), (-0.3, 0.95, 0.0)),
           (0.60, (-0.04, 0.52, 1.52), (-0.2, 1.0, 0.05), (-0.98, 0.2, 0.0)),
           (0.82, (-0.34, 0.30, 1.46), (-0.9, 0.1, 0.2), (-0.1, -0.98, 0.0)),
           (1.0, *M2_FP.values(), None)]

# Weapon classes: a clip-name suffix, the hold, its targets and where its
# magazine is (reload). The client picks the suffix from the weapon's def.
# A melee class has swings instead of fire/reload/ads.
def held_rifle(rig_, G, forward):
    """Third person and seated: the first-person contact hold (gun_hold), so
    the client's stand-in rifle and its hold empties agree with the clip."""
    return gun_hold(rig_, "rifle", G, forward)


def held_pistol(rig_, G, forward):
    return gun_hold(rig_, "pistol", G, forward)


CLASSES = {
    "": dict(hold=held_rifle, aim3p=AIM3P, fp=FP_HOLD, ads=FP_ADS, lower=FP_LOWER,
             fore=(FORE_ALONG, FORE_UP), mag=(0.12, -0.04)),
    "_pistol": dict(hold=held_pistol, aim3p=P_AIM3P, fp=P_FP_HOLD, ads=P_FP_ADS, lower=P_FP_LOWER,
                    fore=PISTOL_FORE, mag=(0.0, -0.09)),
    "_melee": dict(hold=melee1, aim3p=M1_AIM3P, fp=M1_FP, ads=M1_FP, lower=M1_LOWER,
                   melee={"fp_attack": (FP_SWING1, 0.45)}),
    "_melee2h": dict(hold=melee2, aim3p=M2_AIM3P, fp=M2_FP, ads=M2_FP, lower=M2_LOWER,
                     melee={"attack": (SWING2, 0.85), "fp_attack": (FP_SWING2, 0.75),
                            "attack_spin": (SPIN, 1.0), "fp_attack_spin": (FP_SPIN, 0.8)}),
}
FP_GUN = {"": "rifle", "_pistol": "pistol"}   # first-person class -> contact hold (client: _pistol or a long gun)
FP_MELEE = {"_melee": "melee", "_melee2h": "melee2h"}   # ... and the melee classes' (fingers only: the fist stays where melee1/melee2 put it)


def solved_melee(C, sfx):
    """A melee class's hold with its contact fingers (first person only)."""
    return lambda rig_, G, forward, edge=None, h=C["hold"], kind=FP_MELEE[sfx]: h(rig_, G, forward, edge, solved=ACTIVE["_holds"][kind])


def pose_rest(rig):
    for p in rig.pose.bones:
        p.rotation_mode = "QUATERNION"
        p.matrix_basis = Matrix.Identity(4)
    update()


def key(rig, frame):
    for p in rig.pose.bones:
        p.keyframe_insert("rotation_quaternion", frame=frame)
        p.keyframe_insert("location", frame=frame)


def clip(rig, name, seconds, pose_at, keys, loop=True):
    """pose_at(t) poses the rig from rest for t in [0, 1]; keyed at `keys`."""
    fps = bpy.context.scene.render.fps
    frames = max(1, round(seconds * fps))
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = act
    for t in keys:
        pose_rest(rig)
        OFF_WEAPON.clear()
        pose_at(t)
        if name.startswith("fp_"):
            audit_fp(rig, name, t)
        if name.startswith(("fp_", "sit_armed", "sit_drive")):
            audit_arm(rig, name, t, ("r",) if name.endswith("_melee") else ("r", "l"), swing="attack" in name)
        key(rig, 1 + t * frames)
    if loop:
        pose_rest(rig)
        pose_at(0.0)
        key(rig, 1 + frames)
    bpy.context.scene.frame_end = max(bpy.context.scene.frame_end, 1 + frames)
    pose_rest(rig)


# ---- the first-person pose audit ---------------------------------------------
# What a pose can be measured for, on every key of every fp_* clip of every
# body, at build time; a fault fails the build. It cannot see whether a hand
# LOOKS right (that is tools/fp_sheet.sh and a pair of eyes); it catches the
# breakages that have shipped: a support hand that could not get to the
# weapon (it floats beside it) and a wrist folded past what a wrist does. A
# hand authored off the view is the client's to measure (`fp: ... lift=`,
# also tools/fp_sheet.sh).
WRIST_MAX = 90          # degrees between the forearm and the knuckles, held
WRIST_MAX_SWING = 105   # ... and through a swing (a tenth of a second, the haft along the arm)
OFF_MAX = 0.02          # metres a support hand may sit from its place on the weapon
OFF_WEAPON = {}         # side -> how far the last two-handed hold left it
FP_FAULTS = []


def audit_fp(rig, name, t):
    most = WRIST_MAX_SWING if "attack" in name else WRIST_MAX
    for side in ("r", "l"):
        tag = f"{ACTIVE['_id']} {name}@{t:.2f} {side}"
        # A reload takes the hand off the gun on purpose.
        if OFF_WEAPON.get(side, 0) > OFF_MAX and "reload" not in name:
            FP_FAULTS.append(f"{tag}: support hand {OFF_WEAPON[side] * 100:.0f} cm off the weapon")
        fore = (head_of(rig, "hand_" + side) - head_of(rig, "lowerarm_" + side)).normalized()
        bend = math.degrees(fore.angle(hand_frame(rig, side)[0]))
        if bend > most:
            FP_FAULTS.append(f"{tag}: wrist bent {bend:.0f} deg (max {most})")


# ---- the arm anatomy audit (pose anatomy pass, 2026-12-19) --------------------
# The wrist bend above is one angle; a wrist turns three ways, each with its
# own range, and the forearm rolls about its own axis on top. A pose can keep
# the knuckles within 90 degrees of the forearm and still be twisted past
# anything a forearm does (the playtest's "wrists twisted oddly": 135-170
# degrees of roll). Measured as the client's HandIk.Measure does:
#   roll  the palm about the forearm axis from thumb-up (palm toward the
#         midline, the elbow's hinge as reference), + palm up (supination)
#   flex  + toward the palm, - extension
#   dev   + toward the thumb (radial), - toward the little finger (ulnar)
# both the knuckle line (wrist -> middle knuckle, the third metacarpal)
# against the forearm, 0 in line. Not from the rest hand: UBC's rest hand is
# modelled 18 degrees radial, 9 flexed (arm_rest, printed per body). The palm
# is the knuckle row's normal (MakeHuman's hand bone +Z is ~40 degrees off it).
# Human limits (the acceptance numbers): roll 70 (85 at most), flex 40 either
# way, ulnar 30, radial 15. Held poses past them print ARM-POSE; a hold past
# the hard roll or 15 degrees past a wrist limit fails the build with FP-POSE.
ROLL_MAX, ROLL_HARD, FLEX_MAX, ULNAR_MAX, RADIAL_MAX = 70, 85, 40, 30, 15
ARM_SLACK = 15                 # degrees past a wrist limit that fails the build (a held pose)
ARM_FAULTS = []                # ARM-POSE lines
ARM_TABLE = {}                 # (clip, side) -> worst (|roll|, flex min, flex max, dev min, dev max)


def _anat(S, E, W, k, row, side):
    f, u = (W - E).normalized(), (E - S).normalized()
    k = k.normalized()
    c = k.cross(row).normalized()
    n = -c if side == "r" else c
    r = n.cross(k).normalized()
    if r.dot(row) < 0:
        r = -r
    flex = math.degrees(math.atan2(-f.dot(n), f.dot(k)))
    dev = math.degrees(math.atan2(-f.dot(r), f.dot(k)))
    m = f.cross(u) if side == "r" else u.cross(f)
    m = m - f * m.dot(f)
    aw = -(u - f * u.dot(f))
    nn = n - f * n.dot(f)
    if min(m.length, aw.length, nn.length) < 1e-4:
        return flex, dev, 0.0
    m, aw, nn = m.normalized(), aw.normalized(), nn.normalized()
    return flex, dev, math.degrees(math.atan2(nn.dot(aw), nn.dot(m)))


def arm_rest(rig, side):
    """The rest hand's (flex, dev) on its own forearm: the body's neutral."""
    B = rig.data.bones
    k = B["middle_01_" + side].head_local - B["hand_" + side].head_local
    row = B["index_01_" + side].head_local - B["pinky_01_" + side].head_local
    fl, dv, _ = _anat(B["upperarm_" + side].head_local, B["lowerarm_" + side].head_local, B["hand_" + side].head_local, k, row, side)
    return fl, dv


def arm_numbers(rig, side):
    """(flex, dev, roll) of the posed arm."""
    S, E, W = head_of(rig, "upperarm_" + side), head_of(rig, "lowerarm_" + side), head_of(rig, "hand_" + side)
    k = head_of(rig, "middle_01_" + side) - W
    row = head_of(rig, "index_01_" + side) - head_of(rig, "pinky_01_" + side)
    return _anat(S, E, W, k, row, side)


def audit_arm(rig, name, t, sides=("r", "l"), swing=False):
    """Every key of a held clip: the worst per clip and side into ARM_TABLE,
    a line per pose past the human limits into ARM_FAULTS (and FP-POSE, which
    fails the build, past the hard roll or ARM_SLACK past a wrist limit,
    outside reloads and swings)."""
    for side in sides:
        fl, dv, rl = arm_numbers(rig, side)
        w = ARM_TABLE.get((name, side))
        ARM_TABLE[(name, side)] = (max(abs(rl), w[0]), min(fl, w[1]), max(fl, w[2]), min(dv, w[3]), max(dv, w[4])) if w else (abs(rl), fl, fl, dv, dv)
        past = []
        if abs(rl) > ROLL_MAX:
            past.append(f"roll {rl:.0f}")
        if abs(fl) > FLEX_MAX:
            past.append(f"flex {fl:.0f}")
        if dv < -ULNAR_MAX:
            past.append(f"ulnar {-dv:.0f}")
        if dv > RADIAL_MAX:
            past.append(f"radial {dv:.0f}")
        if past:
            tag = f"{ACTIVE['_id']} {name}@{t:.2f} {side}"
            ARM_FAULTS.append(f"{tag}: " + ", ".join(past))
            hard = abs(rl) > ROLL_HARD or abs(fl) > FLEX_MAX + ARM_SLACK or dv < -(ULNAR_MAX + ARM_SLACK) or dv > RADIAL_MAX + ARM_SLACK
            if hard and not swing and "reload" not in name:
                FP_FAULTS.append(f"{tag}: arm past the human limits ({', '.join(past)})")


SWING_LIMITS = (85, 60, 40, 25)   # arms pass 4: a swing's |roll|, |flex|, ulnar, radial (degrees)


def clamp_arm(rig, side, lim=SWING_LIMITS):
    """Turn the hand back inside `lim` on its own forearm (children and a
    held blade follow): the roll about the forearm, flex about the knuckle
    row, deviation about the palm normal, each by its excess, whichever way
    lowers it. Arms pass 4: the third-person two-hander swings rolled the
    firing forearm 91-138 and bent the wrist 68-83 ulnar; the client seats
    the blade on this hand, so the swing keeps its path within a few
    degrees and the support hand IKs to the haft where it now is."""
    R, F, U, D = lim

    def excess():
        fl, dv, rl = arm_numbers(rig, side)
        return (max(0.0, abs(rl) - R), max(0.0, abs(fl) - F), max(0.0, -dv - U) + max(0.0, dv - D))

    for _ in range(4):
        ex = excess()
        if sum(ex) < 0.5:
            break
        for i, e in enumerate(ex):
            if e < 0.5:
                continue
            W, E = head_of(rig, "hand_" + side), head_of(rig, "lowerarm_" + side)
            k = head_of(rig, "middle_01_" + side) - W
            row = (head_of(rig, "index_01_" + side) - head_of(rig, "pinky_01_" + side)).normalized()
            axis = ((W - E) if i == 0 else row if i == 1 else k.cross(row)).normalized()
            before = excess()[i]
            swing(rig, "hand_" + side, axis, e)
            if excess()[i] >= before:
                swing(rig, "hand_" + side, axis, -2 * e)
                if excess()[i] >= before:
                    swing(rig, "hand_" + side, axis, e)     # neither way helps: leave it


def quat_continuity(act):
    """Flip each quaternion key into the previous key's hemisphere: a pose
    past 180 degrees (a spin) decomposes to the opposite sign, and the
    curves then interpolate the long way round between two near keys."""
    curves = {}
    for fc in act.fcurves:
        if fc.data_path.endswith("rotation_quaternion"):
            curves.setdefault(fc.data_path, [None] * 4)[fc.array_index] = fc
    for fcs in curves.values():
        if None in fcs:
            continue
        n = len(fcs[0].keyframe_points)
        for i in range(1, n):
            prev = [fc.keyframe_points[i - 1].co[1] for fc in fcs]
            cur = [fc.keyframe_points[i].co[1] for fc in fcs]
            if sum(a * b for a, b in zip(prev, cur)) < 0:
                for fc in fcs:
                    kp = fc.keyframe_points[i]
                    kp.co[1] = -kp.co[1]
                    kp.handle_left[1] = -kp.handle_left[1]
                    kp.handle_right[1] = -kp.handle_right[1]
        for fc in fcs:
            fc.update()


# ---- third person: the Universal Animation Library (Phase 27) ---------------------
# Every third-person clip but the seated ones comes from UAL1/UAL2 (CC0,
# art/vendor; tools/bpy/ual.py retargets by bone name). The free tier has no
# long-gun or two-hander clips: those classes hold ONE static upper body
# (their aim3p hold, below) over UAL legs. Class -> where its upper body
# comes from while it moves: a UAL clip's first frame, or None for the
# static hold.
UAL_ARMED = {"": None, "_pistol": "Pistol_Idle_Loop", "_melee": "Sword_Idle", "_melee2h": None}
# GDD M1 on-foot speeds. CharacterAnim plays a gait at one rate whatever the
# body's speed, so each gait's cycle is timed for its feet to keep this pace.
WALK_SPEED, SPRINT_SPEED = 4.5, 7.5
GAITS = {"idle": ("Idle_Loop", None), "walk": ("Jog_Fwd_Loop", WALK_SPEED), "sprint": ("Sprint_Loop", SPRINT_SPEED)}
# The one-handed swing: UAL's quick slash (0.43 s) and SWING_TAIL back to
# the stance, 0.57 s in all (a sword's interval is 0.6 s; the client
# restarts the clip on every swing).
SWING_UAL = "Sword_Regular_A"
SWING_TAIL = 0.134


# ---- downed (Phase 31; arms pass 4, 2026-12-20) -------------------------------
# The Universal Animation Library has no crawl, prone or get-up-from-prone
# clip: its lying clips (Death01's end, LayToIdle, Hit_Knockback) are all on
# the BACK, and Swim_Fwd_Loop is a breaststroke whose hands sweep 1.07 m in
# half a 1.33 s cycle (1.6 m/s: twice the crawl, they would skate). So the
# downed set is posed here: prone, propped on the forearms, head up; the
# crawl is an army crawl whose planted hand slides back at exactly
# CRAWL_SPEED (the client plays it at speed / CRAWL_SPEED), the legs
# frog-kicking in turn; `revive` pushes up through UAL's kneel
# (Fixing_Kneeling) to its idle.
CRAWL_SPEED = 0.8       # m/s: the server's downed crawl (CharacterAnim.CrawlClipSpeed)
CRAWL_CYCLE = 1.3       # s: one left + right stroke (each hand slides CRAWL_SPEED * CYCLE / 2 = 0.52 m planted)
CRAWL_REACH = 0.40      # m: a planted hand lands this far ahead of its shoulder...
CRAWL_LIFT = 0.07       # ...and is carried forward this high off the ground
DOWN_HIP = 0.13         # m: the hips' height lying prone
DOWN_CHEST = 26         # degrees the chest is raised off the ground (on the forearms)
DOWN_BREATH = 3.0       # s: downed_idle's breathing loop
REVIVE_SECS = 1.0
REVIVE_KNEEL = ("Fixing_Kneeling", 0.25)    # UAL clip and time: the kneel half way up


def bone_ends(rig, n):
    update()
    p = pb(rig, n)
    return p.matrix.translation.copy(), p.matrix @ Vector((0, p.bone.length, 0))


def lie_prone(rig, chest=DOWN_CHEST, roll=0.0, twist=0.0, bob=0.0):
    """Prone from rest: the body tipped face down about the hips, the hips
    DOWN_HIP off the ground, the chest raised `chest` degrees, head up to
    look ahead; legs straight back, toes pointed. `roll` (about the body's
    long axis) and `twist` (chest against hips) sway it."""
    pose_rest(rig)
    swing(rig, "pelvis", (1, 0, 0), -88)
    if roll:
        swing(rig, "pelvis", (0, 1, 0), roll)
    for b, k in (("spine_01", 0.2), ("spine_02", 0.4), ("spine_03", 0.4)):
        swing(rig, b, (1, 0, 0), chest * k)
        if twist:
            swing(rig, b, (0, 1, 0), twist * k)
    swing(rig, "neck_01", (1, 0, 0), 24)
    swing(rig, "head", (1, 0, 0), 30)
    for s in "rl":
        swing(rig, "calf_" + s, (1, 0, 0), 3)       # shins on the ground, not kicked up
        swing(rig, "foot_" + s, (1, 0, 0), -70)     # toes pointed back, along the ground
    h, _ = bone_ends(rig, "pelvis")
    p = pb(rig, "pelvis")
    p.matrix = Matrix.Translation((0, 0, DOWN_HIP + bob - h.z)) @ p.matrix
    update()


def frog_leg(rig, side, k):
    """One leg drawn up and out along the ground (k 0..1), knee bent, as a
    crawler pushes with it."""
    if k <= 1e-3:
        return
    sx = 1 if side == "r" else -1
    swing(rig, "thigh_" + side, (0, 0, 1), 38 * k * sx)
    swing(rig, "calf_" + side, (0, 0, 1), -70 * k * sx)
    swing(rig, "calf_" + side, (1, 0, 0), -10 * k)


def plant_hand(rig, side, at, out=0.25):
    """The arm reaching a hand to `at` on the ground, elbow down and out, palm down, fingers ahead."""
    sx = 1 if side == "r" else -1
    reach(rig, side, at, (sx * out, 0.1, -1.0))
    aim(rig, "hand_" + side, (-0.15 * sx, 1.0, -0.15))
    curl(rig, side, CURL * 0.3)


def hand_spots(rig):
    """Each shoulder's ground point under it (x, y), and where its hand rests."""
    out = {}
    for s in "rl":
        S, _ = bone_ends(rig, "upperarm_" + s)
        out[s] = S
    return out


def downed_clips(rig, rt, lib):
    """downed_idle, crawl and revive (see CRAWL_SPEED)."""
    ground = 0.035     # m: a hand's centre on the ground

    def idle_pose(t):
        lie_prone(rig, chest=DOWN_CHEST + 1.5 * math.sin(2 * math.pi * t), bob=0.004 * math.sin(2 * math.pi * t))
        S = hand_spots(rig)
        # Propped on the left forearm, the right hand under the chest (the wound).
        plant_hand(rig, "l", Vector((S["l"].x + 0.06, S["l"].y + 0.30, ground)))
        plant_hand(rig, "r", Vector((S["r"].x - 0.12, S["r"].y + 0.12, ground + 0.03)), out=0.6)
        swing(rig, "head", (0, 0, 1), 6 * math.sin(2 * math.pi * t))
        return rt.capture()

    n = ual.frames_for(DOWN_BREATH)
    rt.bake("downed_idle", [idle_pose(i / n) for i in range(n + 1)], True)

    stroke = CRAWL_SPEED * CRAWL_CYCLE / 2

    def crawl_pose(u):
        # u 0..1 over the cycle; the left hand planted for u < 0.5, the right after.
        c = math.cos(2 * math.pi * u)
        lie_prone(rig, chest=DOWN_CHEST - 4, roll=6 * c, twist=-8 * c, bob=0.01 * abs(math.sin(2 * math.pi * u)))
        S = hand_spots(rig)
        for s, ph in (("l", 0.0), ("r", 0.5)):
            v = (u - ph) % 1.0
            sx = 1 if s == "r" else -1
            if v < 0.5:          # planted: slides back under the body at CRAWL_SPEED
                y, z = CRAWL_REACH - stroke * (v / 0.5), ground
            else:                # carried forward, lifted
                w = (v - 0.5) / 0.5
                y = CRAWL_REACH - stroke + stroke * (w * w * (3 - 2 * w))
                z = ground + CRAWL_LIFT * math.sin(math.pi * w)
            plant_hand(rig, s, Vector((S[s].x + 0.04 * sx, S[s].y + y, z)))
        # The leg on the side of the hand that is reaching pushes (draws up while it reaches).
        frog_leg(rig, "l", max(0.0, math.sin(2 * math.pi * (u - 0.5))))
        frog_leg(rig, "r", max(0.0, math.sin(2 * math.pi * u)))
        return rt.capture()

    n = ual.frames_for(CRAWL_CYCLE)
    frames = [crawl_pose(i / n) for i in range(n + 1)]
    rt.bake("crawl", frames, True)
    # The planted hand's slide measured on the baked frames (it must keep pace).
    W = [rt.fk(B) for B in frames]
    sl = [(W[i]["hand_l"].translation.y - W[i + 1]["hand_l"].translation.y) * ual.FPS for i in range(n // 2 - 2)]
    print(f"downed {ACTIVE['_id']}: crawl {CRAWL_CYCLE} s, planted hand slides {sum(sl) / len(sl):.2f} m/s "
          f"(want {CRAWL_SPEED}), lowest hand {min(min(w['hand_l'].translation.z, w['hand_r'].translation.z) for w in W):.3f} m")

    # Revive: prone -> UAL's kneel -> UAL's idle, each leg of it eased.
    lie_prone(rig)
    S = hand_spots(rig)
    for s in "rl":
        sx = 1 if s == "r" else -1
        plant_hand(rig, s, Vector((S[s].x + 0.04 * sx, S[s].y + 0.10, ground)))
    a = rt.capture()
    b = rt.frame(lib.sample(*REVIVE_KNEEL))
    c = rt.frame(lib.sample("Idle_Loop", 0.0))
    n = ual.frames_for(REVIVE_SECS)
    frames = []
    for i in range(n + 1):
        t = i / n
        if t < 0.5:
            w = t / 0.5
            frames.append(ual.blend(a, b, w * w * (3 - 2 * w)))
        else:
            w = (t - 0.5) / 0.5
            frames.append(ual.blend(b, c, w * w * (3 - 2 * w)))
    rt.bake("revive", frames, False)
    pose_rest(rig)


def third_person(rig):
    lib = ual.Library()
    try:
        rt = ual.Retarget(lib, rig)
        print(f"ual: {ACTIVE['_id']} leg ratio {rt.k:.3f}")

        seconds = {}

        def src_times(clip, speed=None):
            """Source times, one per output frame. A gait is re-timed so its
            planted foot slides back at `speed` (measured on this body)."""
            L = lib.length(clip)
            if speed and clip not in seconds:
                n = ual.frames_for(L)
                natural = rt.stance_speed([rt.frame(lib.sample(clip, L * i / n)) for i in range(n + 1)])
                seconds[clip] = L * natural / speed
                print(f"ual: {ACTIVE['_id']} {clip} feet at {natural:.2f} m/s -> {seconds[clip]:.3f} s a cycle for {speed} m/s")
            n = ual.frames_for(seconds[clip] if speed else L)
            return [L * i / n for i in range(n + 1)]

        def bake(name, clip, upper=None, speed=None, loop=True, flinch=False):
            """upper: a basis pose, or t (0..1) -> one, for spine_01 and above."""
            ts = src_times(clip, speed)
            settled = lib.sample(clip, lib.length(clip))     # a flinch is measured from where it settles
            frames = []
            for i, t in enumerate(ts):
                up = upper(i / (len(ts) - 1)) if callable(upper) else upper
                frames.append(rt.frame(lib.sample(clip, t), up, flinch, settled))
            rt.bake(name, frames, loop)

        def static(pose, audit=None, swing=False):
            pose_rest(rig)
            OFF_WEAPON.clear()
            pose()
            if audit:
                audit_arm(rig, audit[0], audit[1], audit[2], swing)
            out = rt.capture()
            pose_rest(rig)
            return out

        for name, (clip, speed) in GAITS.items():
            bake(name, clip, speed=speed)
        bake("hit", "Hit_Chest", loop=False)
        bake("die", "Death01", loop=False)
        downed_clips(rig, rt, lib)

        for sfx, C in CLASSES.items():
            src = UAL_ARMED[sfx]
            if src:
                upper = rt.frame(lib.sample(src, 0.0))
                bake("idle_armed" + sfx, src)
            else:
                upper = static(lambda C=C: C["hold"](rig, **C["aim3p"]), ("tp idle_armed" + sfx, 0.0, ("r", "l")))
                bake("idle_armed" + sfx, "Idle_Loop", upper)
            bake("walk_armed" + sfx, "Jog_Fwd_Loop", upper, speed=WALK_SPEED)
            bake("sprint_armed" + sfx, "Sprint_Loop", upper, speed=SPRINT_SPEED)
            bake("hit_armed" + sfx, "Hit_Chest", upper, loop=False, flinch=True)

        # The one-handed swing: UAL's slash for the arms and chest over the
        # sword stance's legs (the slash lunges a metre forward and the server
        # does not move the body), eased in from and back out to the stance.
        stance = rt.frame(lib.sample("Sword_Idle", 0.0))
        slash, ease_in = SWING_UAL, 0.1
        L = lib.length(slash)
        n = ual.frames_for(L)
        frames = []
        for i in range(n + 1):
            t = L * i / n
            up = ual.blend(stance, rt.frame(lib.sample(slash, t)), min(1.0, t / ease_in))
            frames.append(rt.frame(lib.sample("Sword_Idle", t), up))
        end, m = up, ual.frames_for(SWING_TAIL)
        for i in range(1, m + 1):
            t = L + SWING_TAIL * i / m
            frames.append(rt.frame(lib.sample("Sword_Idle", t), ual.blend(end, stance, i / m)))
        rt.bake("attack_melee", frames, False)

        # Two-handed swings: no UAL clip. The solver's swing (keyed(), the
        # arms on the haft by melee2) over UAL's idle legs; the chest turns
        # with the blade, a spin turns the whole body once round.
        C = CLASSES["_melee2h"]
        for name, (keys, secs) in C["melee"].items():
            if name.startswith("fp_"):
                continue
            spin = name.endswith("spin")

            def swing_at(t, keys=keys, spin=spin):
                G, A, E = keyed(keys, t)
                if not spin:
                    tw = 25 * math.sin(math.pi * t) * (1 if t > 0.4 else -0.8)
                    swing(rig, "spine_02", (0, 0, 1), tw * 0.5)
                    swing(rig, "spine_03", (0, 0, 1), tw * 0.5)
                else:
                    k = max(0.0, min(1.0, (t - 0.15) / 0.7))
                    swing(rig, "Root", (0, 0, 1), -360 * k * k * (3 - 2 * k))
                C["hold"](rig, G, A, E)
                for side_ in ("r", "l"):
                    clamp_arm(rig, side_)
            n = ual.frames_for(secs)
            frames = []
            for i in range(n + 1):
                up = static(lambda t=i / n, f=swing_at: f(t), ("tp " + name + "_melee2h", i / n, ("r", "l")), swing=True)
                turn = up["Root"][0].copy()          # the spin: the legs turn with it
                up["Root"] = [Quaternion(), Vector()]
                B = rt.frame(lib.sample("Idle_Loop", secs * i / n), up)
                B["Root"][0] = turn
                frames.append(B)
            rt.bake(name + "_melee2h", frames, False)
    finally:
        lib.close()
    rig.animation_data.action = None


def clips(rig):
    """The clips human.py still poses itself: seated and first person."""
    bpy.context.scene.render.fps = 30
    Q = (0.0, 0.25, 0.5, 0.75)

    def breathe(t):
        swing(rig, "spine_03", (1, 0, 0), 1.2 * math.sin(2 * math.pi * t))

    def drop(dz):
        """Lower the whole body (Root) by dz metres."""
        p = rig.pose.bones["Root"]
        update()
        p.matrix = Matrix.Translation((0, 0, -dz)) @ p.matrix
        update()

    # Seated (playtest 2026-10-02: drivers stood on the roof, then vanished).
    # Thighs level, shins down, the whole body dropped SIT_DROP so the eye
    # sits SIT_DROP under EYE -- the client lines that eye up on the seat's
    # eye mount. `sit_drive` puts both fists on the rover's rim (the wheel
    # sits 0.30 ahead of and 0.40 under the driver's eye, rim radius 0.17,
    # as in the first rover); `sit_armed` is a passenger at the low
    # ready; `sit` rests the forearms on the thighs.
    def seat_legs():
        for side in ("r", "l"):
            swing(rig, "thigh_" + side, (1, 0, 0), 88)
            swing(rig, "calf_" + side, (1, 0, 0), -84)
        drop(SIT_DROP)

    def rest_hands():
        arms_down(rig)
        for side, sx in (("r", 1), ("l", -1)):
            aim(rig, "lowerarm_" + side, (0.10 * sx, 0.90, -0.40))
            aim(rig, "hand_" + side, (0.05 * sx, 0.95, -0.30))

    eye_seated = ACTIVE.get("eye", EYE) - SIT_DROP
    clip(rig, "sit", 2.0, lambda t: (seat_legs(), rest_hands(), breathe(t)), Q)

    def on_wheel(t):
        seat_legs()
        breathe(t)
        for side, sx in (("r", 1), ("l", -1)):
            rim = (sx * WHEEL_R, WHEEL_AHEAD, eye_seated - WHEEL_BELOW)
            # A fist round the rim at 9 and 3, the wrist straight: the
            # knuckles carry on from the forearm, the palm toward the hub,
            # thumb up (pose anatomy pass: knuckles up the rim bent both
            # wrists 50 degrees back and 51-65 toward the thumb).
            fwd = Vector((0.0, 1.0, 0.0))
            for _ in range(2):
                grip(rig, side, rim, fwd, (-sx, 0.0, 0.0), (sx * 0.7, -0.1, -0.7),
                     fingers=(70, 75, 75, 75), thumb=30)
                fwd = (head_of(rig, "hand_" + side) - head_of(rig, "lowerarm_" + side)).normalized()
    clip(rig, "sit_drive", 2.0, on_wheel, Q)
    for sfx, C in CLASSES.items():
        a3 = C["aim3p"]
        sg = ACTIVE.get("holds", {}).get(sfx + "_sit_G") or (tuple(float(x_) for x_ in os.environ["SA_SIT_G" + sfx].split(",")) if os.environ.get("SA_SIT_G" + sfx) else None)
        held = dict(G=sg or (a3["G"][0], a3["G"][1], a3["G"][2] - SIT_DROP), forward=a3["forward"])
        clip(rig, "sit_armed" + sfx, 2.0, lambda t, C=C, h=held: (seat_legs(), breathe(t), C["hold"](rig, **h)), Q)

    # First person: only the arms are ever seen, but every bone is keyed so a
    # clip fully overrides the one before it. One set per weapon class.
    for sfx, C in CLASSES.items():
        hold, fp = C["hold"], C["fp"]
        if (sfx + "_fp_G") in ACTIVE.get("holds", {}):   # arms pass 3: a body's own first-person grip point (npc.grunt's pistol)
            fp = dict(fp, G=ACTIVE["holds"][sfx + "_fp_G"])
        if os.environ.get("SA_FP_G" + sfx):
            fp = dict(fp, G=tuple(float(x_) for x_ in os.environ["SA_FP_G" + sfx].split(",")))
        if sfx in FP_GUN:   # a gun: the contact hold (gun_hold), its grip at G
            hold = lambda rig_, G, forward, kind=FP_GUN[sfx]: gun_hold(rig_, kind, G, forward)
        elif sfx in FP_MELEE:
            hold = solved_melee(C, sfx)

        def held(t, bob=0.0, amp=0.0, hold=hold, fp=fp):
            G = Vector(fp["G"]) + Vector((amp * math.sin(2 * math.pi * t), 0, bob * math.sin(4 * math.pi * t)))
            hold(rig, G, fp["forward"])
        clip(rig, "fp_idle" + sfx, 3.0, lambda t, h=held: h(t, bob=0.004), Q)
        clip(rig, "fp_walk" + sfx, 0.70, lambda t, h=held: h(t, bob=0.008, amp=0.010), Q)
        clip(rig, "fp_sprint" + sfx, 0.50, lambda t, h=held: h(t, bob=0.010, amp=0.012), Q)   # arms pass 3: 0.014 / 0.020 (the client sprints by code; this only keys the base pose)
        clip(rig, "fp_ads" + sfx, 1.0, lambda t, C=C, hold=hold: hold(rig, **C["ads"]), (0.0,))
        low = dict(C["lower"], **ACTIVE.get("holds", {}).get(sfx + "_lower", {}))   # arms pass 3: a body's own lowered pose
        if os.environ.get("SA_LOWER" + sfx):
            v_ = [float(x_) for x_ in os.environ["SA_LOWER" + sfx].split(",")]
            low = dict(G=tuple(v_[:3]), forward=tuple(v_[3:]))
        clip(rig, "fp_lower" + sfx, 1.0, lambda t, low=low, hold=hold: hold(rig, **low), (0.0,))

        if "melee" in C:
            continue

        def fire(t, hold=hold, fp=fp):
            k = math.sin(math.pi * min(1.0, t * 1.6))       # back and up, then settle
            G = Vector(fp["G"]) + Vector((0, -0.03 * k, 0.012 * k))
            hold(rig, G, Vector(fp["forward"]) + Vector((0, 0, 0.06 * k)))
        clip(rig, "fp_fire" + sfx, 0.12, fire, (0.0, 0.3, 0.6, 1.0), loop=False)

        def reload(t, C=C, hold=hold):
            # The gun tips muzzle-up and rolls in toward the view, so the
            # magazine well and the hand working it are IN the frame (held
            # level, the hand dropped out of the bottom edge and the reload
            # was two seconds of nothing). The left hand goes to the
            # magazine, works it, and comes back.
            k = math.sin(math.pi * min(1.0, max(0.0, (t - 0.1) / 0.8)))
            G = Vector(fp["G"]) + Vector((-0.03, 0.02, 0.05)) * k
            f = (Vector(fp["forward"]).normalized() + Vector((-0.30, 0, 0.45)) * k).normalized()
            at = hold(rig, G, f)                      # where the grip ended up
            if k > 0:
                up = (Vector((0, 0, 1)) - f * f.z).normalized()
                fore = at + f * C["fore"][0] + up * C["fore"][1]
                mag = at + f * C["mag"][0] + up * C["mag"][1]
                grip(rig, "l", fore.lerp(mag, k), (f - up * 0.6).normalized(), (f.cross(up)).normalized() * -1,
                     (-0.7, 0.2, -0.7), fingers=(45, 50, 50, 50), thumb=30)
        clip(rig, "fp_reload" + sfx, 2.0, reload, (0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0), loop=False)

    # First-person melee swings: only the arms move (third person's are in
    # third_person).
    for sfx, C in CLASSES.items():
        for name, (keys, secs) in C.get("melee", {}).items():
            if not name.startswith("fp_"):
                continue
            spin = name.endswith("spin")

            def swing_at(t, keys=keys, hold=solved_melee(C, sfx)):
                hold(rig, *keyed(keys, t))
            n = 16 if spin else 10
            clip(rig, name + sfx, secs, swing_at, tuple(i / n for i in range(n + 1)), loop=False)
            quat_continuity(bpy.data.actions[name + sfx])

    def unarmed(t):
        # Loose fists low in the view, knuckles forward, thumbs up and in.
        # At view height, 0.20 m under the eye (THE FIRST-PERSON RULE above).
        fx, fy, fz = 0.22, 0.42, 1.50
        b = 0.006 * math.sin(2 * math.pi * t)
        # Fists in line with the forearm, palms in and a little down, thumbs
        # on top. (Aimed by hand_dir alone the roll was left to the IK: palms
        # down on a wrist bent 40 degrees, a limp paw.)
        for side, sx, bob in (("r", 1, b), ("l", -1, -b)):
            rest_fingers(rig, side)
            reach(rig, side, (sx * fx, fy, fz + bob), (sx * 0.6, -0.2, -0.8))
            fore = head_of(rig, "hand_" + side) - head_of(rig, "lowerarm_" + side)
            orient_hand(rig, side, fore, (-sx, 0, -0.5))
            fist(rig, side)
    clip(rig, "fp_unarmed", 3.0, unarmed, Q)
    rig.animation_data.action = None


# ---- build ------------------------------------------------------------------------
def head_box(name, center, size, mat, rot=(0.0, 0.0, 0.0), bevel=0.004):
    """A small rigid part on the head bone (tusk, ear, brow, antenna)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = Vector(size)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for n in MATERIALS:
        o.data.materials.append(material(n))
    for p in o.data.polygons:
        p.material_index = list(MATERIALS).index(mat)
    if bevel:
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width = bevel
        bv.segments = 2
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=bv.name)
    g = o.vertex_groups.new(name="head")
    g.add([v.index for v in o.data.vertices], 1.0, "REPLACE")
    return o


def head_parts(kind, head, eye_l, eye_r):
    """Race features, built round the eyes and the skull's measured size."""
    eye = (eye_l + eye_r) * 0.5
    pts = [v.co for v in head.data.vertices]
    # Measured on the skull, not the whole head mesh (it includes the neck).
    ring = [p for p in pts if abs(p.z - eye.z) < 0.025 and p.y > eye.y - 0.02]   # front half: no ears
    half = max(abs(p.x - eye.x) for p in ring)
    front = max(p.y for p in ring if abs(p.x - eye.x) < 0.02)
    hi = Vector((0.0, 0.0, max(p.z for p in pts)))
    out = []
    if kind == "orc":
        out.append(head_box("brow", (eye.x, eye.y + 0.012, eye.z + 0.028), (0.11, 0.04, 0.025), "skin", rot=(0.25, 0, 0)))
        for sx in (1, -1):
            out.append(head_box("tusk", (eye.x + 0.022 * sx, front - 0.012, eye.z - 0.085), (0.012, 0.012, 0.035), "ivory",
                                rot=(0.35, 0, -0.25 * sx)))
            out.append(head_box("ear", (half * 0.98 * sx, eye.y - 0.085, eye.z + 0.01), (0.012, 0.035, 0.06), "skin",
                                rot=(-0.6, 0, 0.5 * sx)))
    elif kind == "android":
        out.append(head_box("seam", (0.0, eye.y - 0.06, hi.z - 0.012), (0.006, 0.17, 0.012), "suit", bevel=0.0))
        out.append(head_box("brow_line", (eye.x, front - 0.004, eye.z + 0.022), (0.075, 0.006, 0.004), "eye", bevel=0.0))
    elif kind == "robot":
        out.append(head_box("visor", (eye.x, front - 0.018, eye.z), (half * 1.9, 0.03, 0.028), "eye", bevel=0.003))
        out.append(head_box("antenna", (half * 0.6, eye.y - 0.07, hi.z + 0.05), (0.01, 0.01, 0.10), "glove", bevel=0.0))
        out.append(head_box("antenna_tip", (half * 0.6, eye.y - 0.07, hi.z + 0.105), (0.02, 0.02, 0.02), "eye"))
        out.append(head_box("jaw", (eye.x, front - 0.03, eye.z - 0.075), (half * 1.3, 0.05, 0.035), "suit"))
    return out


def build():
    h, rig, (eye_l, eye_r) = make_human()
    dress(h, eye_l, eye_r)
    parts = split(h, rig)
    if ACTIVE.get("lod"):
        skinpaint.finish_glove(material("glove"), TEX_DIR, ACTIVE["_id"])
        skinpaint.finish(parts["head"], material("skin"), TEX_DIR, ACTIVE["_id"])
    kind = ACTIVE.get("head_parts")
    if kind:
        extra = head_parts(kind, parts["head"], eye_l, eye_r)
        bpy.ops.object.select_all(action="DESELECT")
        for o in extra:
            o.select_set(True)
        parts["head"].select_set(True)
        bpy.context.view_layer.objects.active = parts["head"]
        bpy.ops.object.join()
        parts["head"] = bpy.context.view_layer.objects.active
        parts["head"].name = parts["head"].data.name = "head"
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    if ACTIVE.get("flat"):
        for o in parts.values():
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.shade_flat()
    for o in parts.values():
        bind(o, rig)
    # Mounts: the right at the centre of a closed fist (a grip sits in the
    # palm, the fingers round it), the left where a fore-end rests on the
    # palm. Both are palm centre pushed out along the palm normal.
    for side in ("r", "l"):
        k, palm_n = hand_frame(rig, side)
        mount("hand." + side, rig, "hand_" + side, palm(parts, side) + palm_n * (0.025 if side == "r" else 0.03))
    # First-person gun holds, by contact (Phase 27), and their hold.* empties.
    ACTIVE["_holds"] = {kind: solve_hold(rig, parts, kind) for kind in GUN_ASSET}
    ACTIVE["_holds"].update({kind: solve_melee(rig, parts, kind) for kind in MELEE_ASSET})
    hold_empties(rig, ACTIVE["_holds"])
    clips(rig)
    third_person(rig)
    # Twist bones last: appended after the 53, so no clip keys them and no
    # pose above saw them; the weights move onto them by position.
    twist.add_bones(rig)
    if ACTIVE.get("lod"):   # the head-weighted decimation left the forearm no loops for them to turn
        print(f"twist rings {ACTIVE['_id']}: +{twist.add_rings(parts['arms'], rig)} tris")
    print(f"twist cuff {ACTIVE['_id']}: {twist.clean_cuff(parts['arms'], rig)} tris")
    for n, o in parts.items():
        print(f"twist {ACTIVE['_id']} {n}: {twist.reweight(o, rig)} influences {sorted(twist.influences(o).items())}")
    return rig, parts


def vertex_group_centroid_world(obj, name):
    return obj.matrix_world @ vertex_group_centroid(obj, name)


def export(out):
    os.makedirs(os.path.dirname(out), exist_ok=True)
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            textures.uv_box(o)
    bpy.ops.export_scene.gltf(
        filepath=out, export_format="GLB", export_apply=True, export_yup=True,
        export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
        export_skins=True, export_def_bones=False, export_texcoords=True,
        export_normals=True, export_tangents=bool(ACTIVE.get("lod")), export_materials="EXPORT", export_image_format="AUTO",
    )


def main():
    # `-- npc.grunt npc.gunner`: build only those; default is every variant.
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(VARIANTS)
    for asset_id in want:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ACTIVE.clear()
        ACTIVE.update(VARIANTS[asset_id])
        ACTIVE["_id"] = asset_id
        rig, parts = build()
        print(f"ARM {asset_id} rest hand (flex, dev): r {arm_rest(rig, 'r')[0]:.0f}/{arm_rest(rig, 'r')[1]:.0f} l {arm_rest(rig, 'l')[0]:.0f}/{arm_rest(rig, 'l')[1]:.0f}")
        for (name, side), (r_, f0, f1, d0, d1) in sorted(ARM_TABLE.items()):
            print(f"ARM {asset_id} {name:28} {side}: |roll| {r_:4.0f}  flex {f0:4.0f}..{f1:<4.0f} dev {d0:4.0f}..{d1:<4.0f}")
        ARM_TABLE.clear()
        tris = {n: sum(len(p.vertices) - 2 for p in o.data.polygons) for n, o in parts.items()}
        out = os.path.join(ART, "build", asset_id + ".raw.glb")
        export(out)
        print("wrote", out, tris, "total", sum(tris.values()))
    for f in ARM_FAULTS:
        print("ARM-POSE", f)
    for f in FP_FAULTS:
        print("FP-POSE", f)
    if FP_FAULTS:
        raise SystemExit(f"{len(FP_FAULTS)} first-person pose fault(s): see FP-POSE above and THE FIRST-PERSON RULE")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
