#!/usr/bin/env -S blender -b --python
"""Everything a body can wear: the Scout, Bulwark and Raider sets, the iron
breastplate and the Scout pack, as build/<id>[@<body>].raw.glb on the same
rig as tools/bpy/human.py.

    blender -b --python tools/bpy/armor.py [-- body... piece...]     (run from art/)

This file is the shop: it builds each body undecimated, calls the makers in
SET on it, binds the parts and writes the files. How things are made is next door:

  armor_kit.py      materials and their painted sheets, fields, plates, fittings
  armor_fit.py      the fields of one body: torso, arm, hand, thigh, shin, foot, skull
  armor_scout.py    light: enamel over graphite, one orange mark, a cyan lamp
  armor_bulwark.py  heavy: blued steel lames, rivets, a slit visor
  armor_raider.py   scavenged: rust, hide, bone; the forged breastplate; the pack

A hard plate rides ONE bone (a pauldron's or belly's lames share two or three)
and never deforms; plates on a bent arm overlap like real ones. Gloves and
boots bend with the body.

Slots (server/data/items.json): armor.helmet.* head, armor.suit.* and
armor.plate.iron chest, armor.legs.* legs, armor.gloves.* hands,
armor.boots.* feet, pack.scout back.
"""
import importlib.util
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("human", os.path.join(HERE, "human.py"))
human = importlib.util.module_from_spec(spec)
spec.loader.exec_module(human)
sys.path.insert(0, HERE)
import armor_bulwark  # noqa: E402
import armor_raider  # noqa: E402
import armor_scout  # noqa: E402
from armor_fit import Fit  # noqa: E402

ART = human.ART
SET = {**armor_scout.SET, **armor_bulwark.SET, **armor_raider.SET}      # asset id -> maker(fit) -> parts

# Body shapes armor is fitted to. "" is the base build (the robot gunner);
# the rest differ in their MakeHuman macro or eye height and get their own
# copy of every piece, exported as "<asset>@<body>" -- the client picks it by
# the wearer's asset id.
BODIES = ("", "npc.grunt", "npc.shopkeeper", "npc.dispatcher", "char.ubc", "char.player.f", "char.ubc.f", "char.player")
# How far the torso's greatest radius reaches: this one's bust overhangs the ribs.
CHEST = {"char.ubc.f": 0.042}


class Body:
    """The undecimated body, its dominant bone per face, and landmarks."""

    def __init__(self, obj, rig):
        self.obj = obj
        self.rig = rig
        dom = human.dominant_bones(obj)
        self.face_bone = []
        for p in obj.data.polygons:
            bones = [dom[v] for v in p.vertices]
            self.face_bone.append(max(set(bones), key=bones.count))

    def bone(self, name):
        b = self.rig.data.bones[name]
        return b.head_local.copy(), b.tail_local.copy()

    def faces(self, pred):
        return [p.index for p in self.obj.data.polygons if pred(p.center, self.face_bone[p.index] or "")]


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pieces = [a for a in args if a in SET] or list(SET)
    only = [a for a in args if a not in SET]
    unknown = [a for a in only if a not in BODIES and a != "base"]
    if unknown:
        sys.exit(f"armor.py: no such body or piece: {', '.join(unknown)}")
    for body_id in BODIES:
        if not only or (body_id or "base") in only:
            build_for(body_id, pieces)


def build_for(body_id, pieces):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    human.ACTIVE.clear()
    human.ACTIVE["_id"] = body_id or "char.player"   # normalise_ubc_skin reads it
    if body_id:                                   # the shape only, not the colours
        v = human.VARIANTS[body_id]
        human.ACTIVE.update({k: v[k] for k in ("macro", "targets", "eye", "ubc") if k in v})
    suffix = "@" + body_id if body_id else ""
    h, rig, _ = human.make_human(decimate=False)
    h.data.update()
    with open(os.path.join(ART, "manifest.json")) as f:
        files = {a["id"]: a["file"] for a in json.load(f)["assets"]}
    fit = Fit(Body(h, rig), human.ACTIVE.get("eye", human.EYE), chest=CHEST.get(body_id, 0.016),
              shipped=os.path.join(ART, files[body_id]) if body_id else None)
    built = {asset_id: [p.build() for p in SET[asset_id](fit)] for asset_id in pieces}
    human.twist.add_bones(rig)          # the bodies' twist bones (human.build); same order, same rest
    for asset_id, parts in built.items():
        for p in parts:
            human.bind(p, rig)
            human.twist.reweight(p, rig)   # skinned and rigid arm pieces turn with the skin under them
        # One mesh per part, named "<bone>__<part>": the first-person arms
        # keep only the parts on the forearms and hands (ViewModel), so a
        # suit's chest plate never sits in front of the camera, and a body
        # build finds the parts it has to refit by name (BodyBuild.Rule).
        bpy.ops.object.select_all(action="DESELECT")
        for p in parts:
            p.name = f"{p['bone']}__{p.name}"
            p.data.name = p.name
            p.select_set(True)
        rig.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        out = os.path.join(ART, "build", asset_id + suffix + ".raw.glb")
        bpy.ops.export_scene.gltf(
            filepath=out, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
            export_animations=False, export_skins=True, export_def_bones=False, export_texcoords=True,
            export_normals=True, export_materials="EXPORT", export_image_format="AUTO",
        )
        tris = sum(sum(len(f.vertices) - 2 for f in p.data.polygons) for p in parts)
        print(f"wrote {out}: {tris} tris in {len(parts)} parts")
        for p in parts:
            bpy.data.objects.remove(p, do_unlink=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
