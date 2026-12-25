#!/usr/bin/env python3
"""Generate the pulse rifle -- weapons/pulse.glb -- the one weapon model both
first and third person hold.

Replaces the Kenney Space Kit blaster: a stubby toy whose stock led when it
was held, however the mounts were measured. This one is authored in the
frame the client assumes for every weapon (art/README.md): -Z forward, +Y up,
X centred, the pistol grip's top at `GRIP` and the barrel's tip at `MUZZLE`.
`AlignToForearm` (client) turns the grip->muzzle line onto the wearer's
forearm, so GRIP sits just under the bore and the line runs along the barrel.

Pure glb.py boxes, same as the drill and cutter: no Blender, deterministic,
rebuilt by `npm run gen`. ~0.64 m long, well under the 300-tri budget.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import box, out_path, write_glb
from gen_nodes import MATERIALS, _tool, shift, tilt_x
import math  # Phase 32 sockets
from glb import Node  # Phase 32 attachments
from gen_nodes import _rot_x, tilt_z  # Phase 32

# Palette: the Scrapyard Comic rifle the box model had (client Models.Rifle).
# Display colours, written straight into COLOR_0 like every glb.py asset
# (the client reads them that way; converting to linear rendered it black).
BODY = (0.46, 0.49, 0.53)     # gunmetal receiver and stock
METAL = (0.30, 0.31, 0.34)    # barrel, sights, magazine
ACCENT = (0.35, 0.66, 0.85)   # charge rail, front post
GRIP_C = (0.22, 0.21, 0.21)   # polymer furniture

# Contact points. The client puts `grip` in the right fist (hand.r) and
# `fore` on the left palm (hand.l), so the rifle sits IN both hands; `sight`
# is the rear notch first person lines up with the eye; `muzzle` is where
# shots are drawn from. Keep human.py FORE_ALONG/FORE_UP equal to fore - grip.
GRIP = (0.0, 0.06, 0.005)      # middle of the pistol grip, where a fist closes
FORE = (0.0, 0.115, -0.29)     # under the fore-end, where a palm supports it
SIGHT = (0.0, 0.22, -0.02)     # rear sight notch
FRONT = (0.0, 0.22, -0.37)     # front post tip: SIGHT -> FRONT is the line of sight
MUZZLE = (0.0, 0.155, -0.425)  # barrel tip


# Pistol grips, raked BACK: the bottom behind the top, as a real grip is
# (tilt_x by a positive angle about the origin had them the other way --
# bottom forward, the grip axis 104 degrees off the bore -- so a hand held
# straight behind the gun could not close on it; human.py solve_hold
# builds the hand on this axis). Turned about their own centre, placed with
# the front strap behind the trigger (a finger pad's room) and `grip`
# inside, near the front.
def RIFLE_GRIP():
    return shift(tilt_x(box(0.0, 0.0, 0.0, 0.032, 0.10, 0.044, GRIP_C), -14), 0.0, 0.0675, 0.021)   # 32 x 44 mm: a hand closes round it


def PISTOL_GRIP():
    return shift(tilt_x(box(0.0, 0.0, 0.0, 0.028, 0.10, 0.04, GRIP_C), -16), 0.0, 0.0275, 0.021)


# Pose anatomy pass: a receiver is narrow where the firing hand's web sits
# under it (the pistol grip, z -0.06..+0.11 here), full width ahead of it.
# A 60 mm block over the grip swallowed the thumb's root and pushed the hand
# 21-24 mm down the grip (human.py RIFLE_ROOT).
NARROW = 0.040     # m: the receiver's width over the grip

# Arms pass 3 (2026-12-20): the long guns' fore-ends, where the support hand
# cradles them (the user's photo: the fore-end in the web, the four fingers
# together curled up its right face). At 55-60 mm wide and 60 tall the
# Colonist's ring and little fingers hung 24-58 mm off it; a 44 x 50 mm
# fore-end (a slim handguard) is inside every body's reach. Its belly stays
# at `fore` (y 0.115).
# Arms pass 4 (2026-12-20): 38 x 46 -> 40 x 58, taller than wide. On the
# Colonist the curled fingers went over the TOP of the 46 mm section; a
# 58 mm right face gives the four pads a face to rest on and no top to reach.
# The belly stays where it was (FORE_BELLY), so the section grows upward.
FORE_W, FORE_H = 0.040, 0.058
FORE_BELLY = 0.117
FORE_Y = FORE_BELLY + FORE_H / 2
NARROW_TO = -0.06  # glTF z: where it widens (ahead of the trigger)


def RECEIVER(width, z0, z1, y, h, colour):
    """A receiver from z0 (front) to z1 (back): `width` ahead of NARROW_TO, NARROW behind it."""
    return (box(0.0, y, (z0 + NARROW_TO) / 2, width, h, NARROW_TO - z0, colour)
            + box(0.0, y, (NARROW_TO + z1) / 2, NARROW, h, z1 - NARROW_TO, colour))


def build_rifle():
    t = []
    t += box(0.0, 0.13, 0.14, 0.04, 0.09, 0.12, BODY)          # stock (pose anatomy pass: 50 -> 40 mm, the thumb's web under it)
    t += box(0.0, 0.12, 0.21, 0.06, 0.12, 0.03, GRIP_C)        # butt plate
    t += RECEIVER(0.06, -0.19, 0.11, 0.15, 0.08, BODY)        # receiver: narrow over the grip, full width ahead of it
    t += box(0.0, 0.195, -0.20, 0.015, 0.015, 0.12, ACCENT)    # charge rail
    t += RIFLE_GRIP()  # pistol grip, raked back
    t += box(0.0, 0.09, -0.03, 0.015, 0.03, 0.02, METAL)       # trigger
    t += tilt_x(box(0.0, 0.06, -0.12, 0.04, 0.11, 0.06, METAL), -8)  # magazine
    t += box(0.0, FORE_Y, -0.29, FORE_W, FORE_H, 0.20, GRIP_C)    # fore-end (arms pass 3: 55 x 60 -> FORE_W x FORE_H, the support hand's fingers reach round it)
    t += box(0.0, 0.155, -0.40, 0.03, 0.03, 0.06, METAL)       # barrel
    t += box(0.0, 0.155, -0.425, 0.04, 0.04, 0.03, METAL)      # muzzle brake
    t += box(-0.012, 0.205, -0.02, 0.008, 0.03, 0.03, METAL)   # rear sight: a notch,
    t += box(0.012, 0.205, -0.02, 0.008, 0.03, 0.03, METAL)    # so ADS sees through it
    t += box(0.0, 0.205, -0.37, 0.015, 0.03, 0.02, ACCENT)     # front post
    return t


# ---- the rest of the armoury ---------------------------------------------------
# Long guns keep the rifle's contact geometry -- `fore` 0.295 m down and
# 0.055 m up from `grip` (human.py FORE_ALONG / FORE_UP) -- so one set of
# hold clips fits all of them. The pistol has its own class and clips.

SMG_BODY = (0.38, 0.36, 0.30)       # tan polymer
SMG_ACCENT = (0.95, 0.62, 0.15)


def build_smg():
    """Scrap SMG: short receiver, folded wire stock, long stick magazine,
    a stubby shrouded barrel. Fore-end ends near the muzzle."""
    t = []
    t += box(0.0, 0.14, 0.10, 0.012, 0.012, 0.16, METAL)       # wire stock, top bar
    t += box(0.0, 0.10, 0.10, 0.012, 0.012, 0.16, METAL)       # wire stock, bottom bar
    t += box(0.0, 0.12, 0.185, 0.03, 0.07, 0.015, GRIP_C)      # butt pad
    t += RECEIVER(0.055, -0.18, 0.04, 0.15, 0.075, SMG_BODY)  # receiver
    t += RIFLE_GRIP()  # pistol grip
    t += box(0.0, 0.09, -0.03, 0.015, 0.03, 0.02, METAL)       # trigger
    t += tilt_x(box(0.0, 0.03, -0.10, 0.032, 0.18, 0.045, METAL), -4)  # stick magazine
    t += box(0.0, FORE_Y, -0.27, FORE_W, FORE_H, 0.13, GRIP_C)    # fore-end shroud (arms pass 3: was 60 x 60)
    t += box(0.0, 0.155, -0.36, 0.035, 0.035, 0.05, METAL)     # barrel shroud
    t += box(0.0, 0.155, -0.39, 0.024, 0.024, 0.02, SMG_ACCENT)  # muzzle ring
    t += box(-0.011, 0.20, -0.04, 0.007, 0.025, 0.025, METAL)  # rear notch
    t += box(0.011, 0.20, -0.04, 0.007, 0.025, 0.025, METAL)
    t += box(0.0, 0.20, -0.33, 0.012, 0.025, 0.015, SMG_ACCENT)  # front post
    t += box(0.032, 0.16, -0.10, 0.01, 0.02, 0.05, SMG_ACCENT)  # charging handle
    return t


DMR_BODY = (0.24, 0.27, 0.22)       # dark olive
DMR_GLASS = (0.20, 0.55, 0.75)


def build_dmr():
    """Longshot DMR: full stock, long receiver, a scope on a rail, a long
    fluted barrel with a brake, a bipod folded under the fore-end."""
    t = []
    t += box(0.0, 0.12, 0.17, 0.05, 0.11, 0.18, DMR_BODY)      # stock
    t += box(0.0, 0.17, 0.12, 0.04, 0.03, 0.08, GRIP_C)        # cheek rest
    t += box(0.0, 0.11, 0.265, 0.055, 0.13, 0.03, GRIP_C)      # butt plate
    t += RECEIVER(0.06, -0.23, 0.11, 0.15, 0.08, DMR_BODY)    # receiver
    t += RIFLE_GRIP()  # pistol grip
    t += box(0.0, 0.09, -0.03, 0.015, 0.03, 0.02, METAL)       # trigger
    t += box(0.0, 0.08, -0.12, 0.04, 0.07, 0.07, METAL)        # box magazine
    t += box(0.0, FORE_Y, -0.31, FORE_W, FORE_H, 0.20, GRIP_C)    # fore-end (arms pass 3: was 55 x 60)
    t += box(0.0, 0.155, -0.58, 0.026, 0.026, 0.34, METAL)     # barrel
    t += box(0.0, 0.155, -0.765, 0.04, 0.035, 0.05, METAL)     # muzzle brake
    t += box(0.0, 0.205, -0.08, 0.014, 0.02, 0.24, METAL)      # rail
    # Scope: a HOLLOW tube (four walls) with a reticle at the objective, so
    # aiming down it looks THROUGH the tube instead of at a solid block.
    for z0, ln, half in ((-0.08, 0.20, 0.020), (0.03, 0.03, 0.025), (-0.19, 0.03, 0.0275)):
        w = 0.005
        t += box(0.0, 0.245 + half - w / 2, z0, half * 2, w, ln, METAL)   # top
        t += box(0.0, 0.245 - half + w / 2, z0, half * 2, w, ln, METAL)   # bottom
        t += box(half - w / 2, 0.245, z0, w, half * 2, ln, METAL)         # right
        t += box(-half + w / 2, 0.245, z0, w, half * 2, ln, METAL)        # left
    t += box(0.0, 0.245, -0.18, 0.001, 0.036, 0.002, (0.02, 0.02, 0.02))  # reticle: vertical
    t += box(0.0, 0.245, -0.18, 0.036, 0.001, 0.002, (0.02, 0.02, 0.02))  # reticle: horizontal
    t += box(0.0, 0.245, -0.18, 0.003, 0.003, 0.002, DMR_GLASS)          # glowing centre dot
    t += box(0.0, 0.205, -0.03, 0.02, 0.04, 0.02, METAL)       # scope mount rear
    t += box(0.0, 0.205, -0.15, 0.02, 0.04, 0.02, METAL)       # scope mount front
    t += box(0.0, 0.128, -0.47, 0.03, 0.02, 0.12, METAL)       # folded bipod: under the barrel, ahead of the fore-end (it hung where the support palm sits)
    t += box(0.031, 0.15, -0.135, 0.004, 0.02, 0.15, ACCENT)   # charge strip (rarity colour), on the wide receiver ahead of the grip
    return t


PISTOL_BODY = (0.40, 0.42, 0.46)


def build_pistol():
    """Fixed lower, trigger guard, barrel and grip. Moving pieces are separate nodes."""
    t = PISTOL_GRIP()
    t += box(0, .076, -.06, .028, .028, .15, (.19,.235,.27))
    t += box(0, .06, -.035, .009, .02, .01, PULSE_BRASS)
    t += box(0, .040, -.047, .006, .006, .082, METAL)
    t += box(0, .0545, -.085, .006, .035, .006, METAL)
    t += box(0, .105, -.166, .021, .021, .028, METAL)
    t += box(0, .105, -.18, .014, .014, .001, PULSE_DARK)
    return t


PULSE_DARK = (.08,.115,.15)
PULSE_BRASS = (.92,.51,.18)
PULSE_LIGHT = (.25,.98,.91)


def pulser_parts(node):
    # Eight-sided slide, cut-back upper shoulders catching the key light.
    profile = [(-.013,.087),(.013,.087),(.017,.091),(.017,.114),
               (.010,.1225),(-.010,.1225),(-.017,.114),(-.017,.091)]
    front, rear = [[(x,y,z) for x,y in profile] for z in (-.17,.02)]
    t = []
    for i in range(8):
        a,b,c,d = front[i-1],front[i],rear[i],rear[i-1]
        col = (PULSE_DARK, PULSE_DARK, METAL, (.26,.34,.40), BODY, PISTOL_BODY, BODY, (.26,.34,.40))[i]
        t.extend([(a,b,c,col),(a,c,d,col)])
    for i in range(1,7):
        t.extend([(rear[0],rear[i],rear[i+1],PULSE_DARK),
                  (front[0],front[i+1],front[i],PULSE_DARK)])
    # Recessed thermal strips, copper heat sinks, luminous rear sight inserts.
    for side in (-1,1):
        t += box(side*.0171,.103,-.106,.001,.016,.095,PULSE_DARK)
        t += box(side*.0177,.103,-.103,.001,.003,.068,PULSE_LIGHT)
        for i in range(4):
            fin = tilt_x(box(0,0,0,.002,.02,.004,PULSE_BRASS if i==0 else PULSE_DARK),-18)
            t += shift(fin,side*.0174,.103,.010-i*.01)
        t += box(side*.008,.1295,-.005,.006,.015,.012,PULSE_DARK)
        t += box(side*.008,.133,.0013,.003,.003,.001,PULSE_LIGHT)
    t += box(0,.1295,-.16,.005,.015,.01,PULSE_BRASS)
    t += box(0,.134,-.1545,.003,.005,.0015,PULSE_LIGHT)
    t += box(0,.105,.0205,.019,.018,.002,METAL)
    t += box(0,.105,.022,.012,.004,.0015,PULSE_LIGHT)
    t += box(0,.1232,-.079,.004,.001,.053,PULSE_BRASS)
    node.child("pulserSlide").add("opaque",t)
    cell = box(0,-.024,.035,.03,.012,.045,PULSE_BRASS)
    cell += shift(tilt_x(box(0,0,0,.021,.078,.029,METAL),-16),0,.018,.024)
    cell += box(0,-.024,.058,.018,.004,.002,PULSE_LIGHT)
    node.child("pulserCell").add("opaque",cell)
    node.child("mag",(0,-.028,.035))


# ---- rarity accents and skins -------------------------------------------------
# The glowing accent parts take the item's rarity colour (the UI's ramp,
# client Styles.Rarity), so a gun's tier reads in the world as well as in
# the bags. A skin is a recolour of the same model: a dict of palette
# colour -> new colour applied after the build.
def _hex(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


RARITY = {"common": _hex("#B8B8A8"), "uncommon": _hex("#4FD15C"), "rare": _hex("#3FA9FF"),
          "epic": _hex("#B45CFF"), "legendary": _hex("#FF9B1A")}
ACCENTS = (ACCENT, SMG_ACCENT, DMR_GLASS)


def recolour(tris, remap):
    return [(a, b, c, remap.get(col, col)) for (a, b, c, col) in tris]


def styled(build, rarity, skin=None):
    remap = {acc: RARITY[rarity] for acc in ACCENTS}
    remap.update(skin or {})
    return lambda: recolour(build(), remap)


DUNE = {BODY: (0.72, 0.62, 0.45), GRIP_C: (0.36, 0.27, 0.18), METAL: (0.42, 0.36, 0.28)}
FROST = {SMG_BODY: (0.86, 0.89, 0.92), GRIP_C: (0.30, 0.34, 0.40), METAL: (0.48, 0.53, 0.58)}

# (asset id, file, builder, contact points)
WEAPONS = [
    ("weapon.pulse", "pulse.glb", styled(build_rifle, "rare"),
     dict(grip=GRIP, muzzle=MUZZLE, fore=FORE, sight=SIGHT, front=FRONT)),
    ("weapon.smg", "smg.glb", styled(build_smg, "uncommon"),
     dict(grip=GRIP, muzzle=(0.0, 0.155, -0.40), fore=FORE, sight=(0.0, 0.212, -0.04), front=(0.0, 0.212, -0.33))),
    ("weapon.dmr", "dmr.glb", styled(build_dmr, "epic"),
     dict(grip=GRIP, muzzle=(0.0, 0.155, -0.79), fore=FORE, sight=(0.0, 0.245, 0.05), front=(0.0, 0.245, -0.21))),
    # Pistol: `fore` is where the support palm cups the firing fist -- just
    # under and in front of the grip. human.py PISTOL_FORE matches it.
    ("weapon.sidearm", "sidearm.glb", styled(build_pistol, "common"),
     dict(grip=(0.0, 0.03, 0.0), muzzle=(0.0, 0.105, -0.18), fore=(0.0, -0.015, -0.02),
          sight=(0.0, 0.137, -0.005), front=(0.0, 0.137, -0.16))),
]
# Skins: the base model and contact points, recoloured.
_BY_ID = {w[0]: w for w in WEAPONS}
WEAPONS += [
    ("weapon.pulse.dune", "pulse_dune.glb", styled(build_rifle, "epic", DUNE), _BY_ID["weapon.pulse"][3]),
    ("weapon.smg.frost", "smg_frost.glb", styled(build_smg, "rare", FROST), _BY_ID["weapon.smg"][3]),
]


def main():
    for asset_id, fname, build, nodes in WEAPONS:
        node = _tool(asset_id, build(), nodes["grip"], nodes["muzzle"])
        for name in ("fore", "sight", "front"):
            node.child(name, nodes[name])
        for name, at in SOCKETS[asset_id].items():  # Phase 32: attachment sockets
            node.child(name, at)
        if asset_id == "weapon.sidearm":
            pulser_parts(node)
        n = write_glb(out_path("weapons", fname), node, MATERIALS)
        print(f"weapons/{fname}: {n} tris (budget 400)")
        if n > 400:
            raise SystemExit(f"weapons/{fname}: {n} tris breaks the 400-tri budget")
    write_attachments()



# ---- Phase 32: attachment sockets and attachments ------------------------------
# Every gun carries child empties where an attachment's ORIGIN goes (art/README
# "weapon frame"; the attachment's own frame is the gun's: -Z forward, +Y up).
#   socket.optic   on top of the receiver/rail, on the bore line (x 0)
#   socket.muzzle  the muzzle point (the `muzzle` contact)
#   socket.under   long guns: under the fore-end, AHEAD of the support palm at
#                  `fore`, so a foregrip or laser never sits in the hand
#   socket.mag     the bottom of the magazine (the pistol: the cell in the grip base)
# Heights follow the fore-end constants (FORE_Y/FORE_H), so a reshaped fore-end
# carries socket.under with it; the other numbers mirror the build_* boxes they
# sit on (named below) -- move one, move its line here.

SCOPE_AXIS = 0.04      # m: an optic's sight line above its base (att.optic.scope4)


def _mag_bottom(cx, cy, cz, h, tilt):
    """Bottom-face centre of a magazine box `box(cx, cy, cz, .., h, ..)` turned
    by tilt_x(.., tilt) about the origin, as the build_* bodies do."""
    return _rot_x((cx, cy - h / 2, cz), math.radians(tilt))


def _sockets(build):
    under_y = FORE_Y - FORE_H / 2          # the fore-end's belly (== FORE_BELLY)
    if build is build_rifle:
        return {
            # The charge rail (box y 0.195, h 0.015, z -0.14..-0.26) is the
            # rail: optic base on its top, centred on it.
            "socket.optic": (0.0, 0.195 + 0.015 / 2, -0.20),
            "socket.muzzle": MUZZLE,
            # Fore-end z -0.19..-0.39, palm at FORE z -0.29: 65 mm ahead of it.
            "socket.under": (0.0, under_y, FORE[2] - 0.065),
            "socket.mag": _mag_bottom(0.0, 0.06, -0.12, 0.11, -8),
        }
    if build is build_smg:
        return {
            # Receiver top (y 0.15 + 0.075/2), ahead of the rear notch (z -0.04)
            # so a scope's tube clears it; mounts land on the receiver (to -0.18).
            "socket.optic": (0.0, 0.15 + 0.075 / 2, -0.135),
            "socket.muzzle": _BY_ID["weapon.smg"][3]["muzzle"],
            # The SMG's fore-end is short (z -0.205..-0.335) and the palm fills
            # it, so under-rail kit hangs from the barrel shroud ahead of it
            # (box y 0.155, 35 mm, z -0.335..-0.385).
            "socket.under": (0.0, 0.155 - 0.035 / 2, -0.36),
            "socket.mag": _mag_bottom(0.0, 0.03, -0.10, 0.18, -4),
        }
    if build is build_dmr:
        return {
            # The built-in scope's axis is y 0.245, its mounts centred on the
            # rail (y 0.205, z -0.03 / -0.15). A fitted optic's base goes on
            # that mount line, so its sight line IS the built-in scope's
            # (0.245 = 0.205 + SCOPE_AXIS) and its tube (slightly fatter)
            # sheathes the built-in one, between the bells (z -0.08 = the
            # built-in tube's centre): it reads as a replacement scope.
            "socket.optic": (0.0, 0.245 - SCOPE_AXIS, -0.08),
            "socket.muzzle": _BY_ID["weapon.dmr"][3]["muzzle"],
            # Fore-end z -0.21..-0.41, palm at FORE z -0.29; the bipod starts
            # at z -0.41, so the laser's 50 mm ends ahead of the palm and short of it.
            "socket.under": (0.0, under_y, FORE[2] - 0.075),
            "socket.mag": (0.0, 0.08 - 0.07 / 2, -0.12),    # box magazine
        }
    if build is build_pistol:
        return {
            # Slide top (y 0.105 + 0.035/2), between the notch (z -0.005)
            # and the front post (z -0.16).
            "socket.optic": (0.0, 0.105 + 0.035 / 2, -0.08),
            "socket.muzzle": _BY_ID["weapon.sidearm"][3]["muzzle"],
            "socket.mag": (0.0, -0.024 - 0.012 / 2, 0.035),  # the grip-base cell's bottom
        }
    raise KeyError(build)


_BUILDS = {"weapon.pulse": build_rifle, "weapon.pulse.dune": build_rifle,
           "weapon.smg": build_smg, "weapon.smg.frost": build_smg,
           "weapon.dmr": build_dmr, "weapon.sidearm": build_pistol}
SOCKETS = {aid: _sockets(b) for aid, b in _BUILDS.items()}

# One mesh per attachment fits every gun, so bases are small enough for the
# pistol's 30 mm slide. Origin = the mount point that sits on the socket.
ATT_GLOW = (1.00, 0.30, 0.10)      # reflex dot (red-orange)
ATT_LASER = (1.00, 0.10, 0.08)     # laser lens (red)
ATT_TAB = (0.95, 0.45, 0.12)       # quick-pull tab (orange polymer)
ATT_DARK = (0.08, 0.08, 0.09)      # bores, reticle


def att_optic_reflex():
    """Open reflex sight: a low base and a thin window frame with a glowing
    dot on the glass line; 32 mm long, 24 wide, 34 tall."""
    line = 0.02    # sight line above the base
    t = []
    t += box(0.0, 0.003, 0.0, 0.022, 0.006, 0.032, METAL)              # base plate
    t += box(-0.0105, 0.020, -0.010, 0.003, 0.028, 0.008, METAL)       # window: left post
    t += box(0.0105, 0.020, -0.010, 0.003, 0.028, 0.008, METAL)        # window: right post
    t += box(0.0, 0.0325, -0.010, 0.024, 0.003, 0.008, METAL)          # window: top bar
    t += box(0.0, 0.0085, 0.010, 0.018, 0.005, 0.010, GRIP_C)          # emitter housing at the back
    t += box(0.0, line, -0.012, 0.003, 0.003, 0.001, ATT_GLOW)         # the dot, on the glass
    return t, dict(sight=(0.0, line, 0.016), front=(0.0, line, -0.012))


def att_optic_scope4():
    """4x scope: a HOLLOW tube (four walls, 42 mm, 160 mm long) on two rings,
    axis SCOPE_AXIS above the base, reticle at the objective."""
    half, w, ln = 0.021, 0.005, 0.16
    y = SCOPE_AXIS
    t = []
    t += box(0.0, y + half - w / 2, 0.0, half * 2, w, ln, METAL)       # top
    t += box(0.0, y - half + w / 2, 0.0, half * 2, w, ln, METAL)       # bottom
    t += box(half - w / 2, y, 0.0, w, half * 2, ln, METAL)             # right
    t += box(-half + w / 2, y, 0.0, w, half * 2, ln, METAL)            # left
    base = y - half                                                    # the tube's underside
    for z in (0.045, -0.045):                                          # ring mounts
        t += box(0.0, base / 2, z, 0.016, base, 0.012, GRIP_C)
    obj = -ln / 2 + 0.004
    t += box(0.0, y, obj, 0.001, 0.032, 0.002, ATT_DARK)               # reticle: vertical
    t += box(0.0, y, obj, 0.032, 0.001, 0.002, ATT_DARK)               # reticle: horizontal
    t += box(0.0, y, obj, 0.003, 0.003, 0.002, ATT_GLOW)               # lit centre dot
    return t, dict(sight=(0.0, y, ln / 2), front=(0.0, y, obj))


def att_muzzle_suppressor():
    """Suppressor: a fat 150 mm can, octagonal (two square boxes, one turned
    45 degrees), a collar where it threads on, a dark bore at the tip."""
    ln = 0.15
    t = []
    t += box(0.0, 0.0, -ln / 2, 0.040, 0.040, ln - 0.01, METAL)
    t += shift(tilt_z(box(0.0, 0.0, 0.0, 0.040, 0.040, ln - 0.01, METAL), 45), 0.0, 0.0, -ln / 2)
    t += box(0.0, 0.0, -0.005, 0.034, 0.034, 0.010, GRIP_C)           # collar
    t += box(0.0, 0.0, -ln + 0.005, 0.044, 0.044, 0.010, GRIP_C)      # end cap
    t += box(0.0, 0.0, -ln - 0.0005, 0.010, 0.010, 0.001, ATT_DARK)   # bore
    return t, dict(muzzle=(0.0, 0.0, -ln))


def att_muzzle_comp():
    """Compensator: 50 mm, top and bottom plates with slotted sides -- the
    ports show the dark bore through the gaps."""
    ln, s = 0.05, 0.030
    t = []
    t += box(0.0, 0.0, -ln / 2, 0.012, 0.012, ln, ATT_DARK)           # bore core
    t += box(0.0, s / 2 - 0.003, -ln / 2, s, 0.006, ln, METAL)         # top plate
    t += box(0.0, -s / 2 + 0.003, -ln / 2, s, 0.006, ln, METAL)        # bottom plate
    for z0, zl in ((-0.005, 0.010), (-0.022, 0.008), (-0.042, 0.016)):   # side slats, ports between
        for x in (-s / 2 + 0.003, s / 2 - 0.003):
            t += box(x, 0.0, z0, 0.006, s - 0.012, zl, METAL)
    return t, dict(muzzle=(0.0, 0.0, -ln))


def att_under_grip():
    """Vertical foregrip, 80 mm down from a rail clamp."""
    t = []
    t += box(0.0, -0.005, 0.0, 0.024, 0.010, 0.040, METAL)             # clamp
    t += box(0.0, -0.043, 0.0, 0.026, 0.066, 0.028, GRIP_C)            # grip
    t += box(0.0, -0.077, 0.0, 0.030, 0.006, 0.032, METAL)             # end cap
    return t, {}


def att_under_laser():
    """Laser module: a clamped block, 50 mm, with a red lens at its front."""
    t = []
    t += box(0.0, -0.004, 0.0, 0.020, 0.008, 0.030, METAL)             # clamp
    t += box(0.0, -0.019, -0.002, 0.024, 0.022, 0.050, GRIP_C)         # body
    t += box(0.0, -0.019, -0.0275, 0.012, 0.012, 0.005, ATT_LASER)     # lens
    t += box(0.009, -0.012, 0.012, 0.006, 0.006, 0.008, METAL)         # switch
    return t, dict(beam=(0.0, -0.019, -0.030))


def att_mag_ext():
    """Magazine extension: a 60 mm block that continues the magazine down,
    a wider base plate under it."""
    t = []
    t += box(0.0, -0.026, 0.0, 0.034, 0.052, 0.048, METAL)
    t += box(0.0, -0.056, 0.0, 0.038, 0.008, 0.054, GRIP_C)            # base plate
    t += box(0.0, -0.026, -0.0245, 0.004, 0.030, 0.001, ATT_TAB)       # witness strip
    return t, {}


def att_mag_quick():
    """Quick-pull coupler: a thin plate under the magazine and a 20 mm pull
    loop hanging from it."""
    t = []
    t += box(0.0, -0.002, 0.0, 0.030, 0.004, 0.034, METAL)             # plate
    t += box(0.0, -0.012, -0.009, 0.010, 0.016, 0.004, ATT_TAB)        # loop: front leg
    t += box(0.0, -0.012, 0.009, 0.010, 0.016, 0.004, ATT_TAB)         # loop: back leg
    t += box(0.0, -0.0195, 0.0, 0.010, 0.004, 0.022, ATT_TAB)          # loop: bottom bar
    return t, {}


# (asset id, file, builder) -> art/weapons/att_*.glb
ATTACHMENTS = [
    ("att.optic.reflex", "att_optic_reflex.glb", att_optic_reflex),
    ("att.optic.scope4", "att_optic_scope4.glb", att_optic_scope4),
    ("att.muzzle.suppressor", "att_muzzle_suppressor.glb", att_muzzle_suppressor),
    ("att.muzzle.comp", "att_muzzle_comp.glb", att_muzzle_comp),
    ("att.under.grip", "att_under_grip.glb", att_under_grip),
    ("att.under.laser", "att_under_laser.glb", att_under_laser),
    ("att.mag.ext", "att_mag_ext.glb", att_mag_ext),
    ("att.mag.quick", "att_mag_quick.glb", att_mag_quick),
]
ATT_BUDGET = 150


def write_attachments():
    for asset_id, fname, build in ATTACHMENTS:
        tris, kids = build()
        node = Node(asset_id)
        node.add("opaque", tris)
        for name, at in kids.items():
            node.child(name, at)
        n = write_glb(out_path("weapons", fname), node, MATERIALS)
        print(f"weapons/{fname}: {n} tris (budget {ATT_BUDGET})")
        if n > ATT_BUDGET:
            raise SystemExit(f"weapons/{fname}: {n} tris breaks the {ATT_BUDGET}-tri budget")


if __name__ == "__main__":
    main()
