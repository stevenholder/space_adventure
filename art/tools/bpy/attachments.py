"""The eight weapon attachments in the neutral look (docs/visual/ITEM_SET.md): built, painted and baked, no source file.

blender --factory-startup -b --python-exit-code 1 -P art/tools/bpy/attachments.py -- OUT_DIR [att.id ...]

Points are the gun's frame (metres, -Z forward, +Y up); each origin is the mount
that sits on the gun's socket.*. One mesh fits every gun. Lenses are one-sided:
they shine from the front, and the shooter looks through their back.
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake_item as bi  # noqa: E402
from parts import b, bake, box, cut, lathe, lens, rod, screw, tube  # noqa: E402


# ---- the eight ---------------------------------------------------------------

def reflex():
    line = 0.02
    t = [box("graphite", (0.022, 0.006, 0.034), (0, 0.003, 0.001)),
         box("graphite", (0.0185, 0.0045, 0.022), (0, 0.0078, 0.004), 0.0014),
         box("enamel", (0.0150, 0.0022, 0.0150), (0, 0.0106, 0.0065), 0.0008),
         rod("orange", 0, 0.0022, 0.0036, (0, 0.0112, 0.0085), "y", sides=20),
         box("cyan", (0.0052, 0.0008, 0.0014), (0, 0.0117, 0.0012), 0.0002)]
    hood = box("graphite", (0.0250, 0.0290, 0.0120), (0, 0.0198, -0.0095), 0.0026)
    skin = box("enamel", (0.0268, 0.0160, 0.0078), (0, 0.0225, -0.0092), 0.0020)
    window = box("dark", (0.0196, 0.0208, 0.05), (0, 0.0205, -0.010), 0.0022)
    window2 = window.copy(); window2.data = window.data.copy(); bpy.context.collection.objects.link(window2)
    roof = box("dark", (0.0190, 0.03, 0.05), (0, 0.0205, -0.010), 0.0010)
    cut([hood], [window])
    cut([skin], [window2, roof])
    t += [hood, skin]
    for s in (-1, 1):
        t += [box("graphite", (0.0026, 0.0090, 0.0150), (s * 0.0108, 0.0098, 0.0015), 0.0009, turn=(-24, 0, 0)),
              rod("steel", 0, s * 0.0024, 0.0030, (s * 0.0104, 0.0030, 0.0095), "x", sides=8)]
        t += screw((s * 0.0110, 0.0030, -0.0060), s, 0.0017) + screw((s * 0.0134, 0.0165, -0.0092), s, 0.0013)
    t.append(lens(box("dark", (0.0200, 0.0212, 0.0010), (0, 0.0205, -0.0130), 0.0004)))
    t.append(box("red", (0.0017, 0.0017, 0.0004), (0, line, -0.012), 0.0001))
    return t, dict(sight=(0, line, 0.016), front=(0, line, -0.012))


def scope():
    y, bore = 0.04, 0.0165
    t = [tube("graphite", 0.080, 0.050, 0.0205, bore, y),                       # eyepiece
         tube("rubber", 0.0835, 0.0705, 0.0212, 0.0172, y, 0.0014),
         tube("graphite", 0.052, -0.040, 0.0186, bore, y),                      # main tube
         lathe("graphite", [(-0.034, 0.0180), (-0.044, 0.0208), (-0.080, 0.0208), (-0.0805, 0.0200), (-0.0805, 0.0172), (-0.034, bore)], at=(0, y, 0)),
         tube("enamel", -0.0465, -0.0690, 0.0218, 0.0200, y, 0.0009),           # objective shroud
         tube("orange", -0.0705, -0.0745, 0.0214, 0.0200, y, 0.0007),
         tube("steel", 0.0665, 0.0635, 0.0212, 0.0200, y, 0.0006)]
    for i in range(10):                                                         # the zoom ring's ribs
        a = 2 * math.pi * i / 10
        t.append(box("graphite", (0.0050, 0.0018, 0.0095), (0.0206 * math.sin(a), y + 0.0206 * math.cos(a), 0.0565), 0.0006, turn=(0, 0, -math.degrees(a))))
    t += [box("graphite", (0.0300, 0.0190, 0.0290), (0, y + 0.0095, 0.002), 0.0030)]
    cut([t[-1]], [rod("dark", -0.05, 0.05, 0.0176, (0, y, 0), "z", sides=32)])
    knob = lambda ax, at, s=1: [rod("graphite", 0, s * 0.0045, 0.0088, at, ax, sides=20),
                                rod("enamel", s * 0.0045, s * 0.0098, 0.0080, at, ax, 0.0009, 20),
                                rod("steel", s * 0.0094, s * 0.0102, 0.0030, at, ax, 0.0002, 12)]
    t += knob("y", (0, y + 0.0185, 0.002)) + knob("x", (0.0145, y + 0.004, 0.002))
    t += [box("graphite", (0.0045, 0.0120, 0.0170), (-0.0165, y + 0.006, 0.002), 0.0012),
          box("cyan", (0.0006, 0.0022, 0.0090), (-0.0188, y + 0.008, 0.002), 0.0002)]
    t += [box("graphite", (0.0220, 0.0060, 0.1160), (0, 0.0030, 0.0), 0.0014)]   # one base for both rings
    for z in (0.034, -0.030):
        t += [tube("graphite", z + 0.0065, z - 0.0065, 0.0214, 0.0184, y, 0.0009),
              box("graphite", (0.0150, 0.0190, 0.0120), (0, 0.0130, z), 0.0015)]
        for s in (-1, 1):
            t += [box("graphite", (0.0060, 0.0085, 0.0110), (s * 0.0222, y, z), 0.0012)] + screw((s * 0.0252, y, z), s, 0.0021)
            t += screw((s * 0.0110, 0.0030, z), s, 0.0019)
    f = -0.076
    for w, h in ((0.0007, 0.0344), (0.0344, 0.0007)):
        t.append(box("dark", (w, h, 0.0006), (0, y, f), 0))
    t += [box("red", (0.0016, 0.0016, 0.0010), (0, y, f), 0.0002), lens(rod("dark", -0.0765, -0.0772, 0.0176, (0, y, 0), "z", 0.0001, 32))]
    return t, dict(sight=(0, y, 0.08), front=(0, y, f))


def suppressor():
    t = [tube("graphite", 0.0, -0.0130, 0.0175, 0.0085, c=0.0012),
         tube("orange", -0.0120, -0.0165, 0.0196, 0.0120, c=0.0010),
         tube("graphite", -0.0160, -0.1400, 0.0186, 0.0085),
         tube("enamel", -0.0300, -0.0880, 0.0202, 0.0180, c=0.0010),
         lathe("graphite", [(-0.1360, 0.0200), (-0.1370, 0.0214), (-0.1440, 0.0214), (-0.1500, 0.0180), (-0.1500, 0.0095), (-0.1420, 0.0060), (-0.1360, 0.0060)]),
         rod("dark", -0.1200, -0.1210, 0.0088, (0, 0, 0), "z")]
    collar, _, core, shell, cap, _ = t
    cut([core, shell], [box("dark", (0.0060, 0.010, 0.0200), (0.0225 * math.sin(a), 0.0225 * math.cos(a), z), 0.0024, turn=(0, 0, -math.degrees(a)))
                        for a in (math.pi / 6 + k * math.pi / 3 for k in range(6)) for z in (-0.045, -0.073)])
    cut([core], [box("dark", (0.0050, 0.010, 0.0360), (0.0222 * math.sin(a), 0.0222 * math.cos(a), -0.1120), 0.0020, turn=(0, 0, -math.degrees(a)))
                 for a in (k * math.pi / 4 for k in range(8))])
    cut([cap], [box("dark", (0.0050, 0.0060, 0.0300), (0.0222 * math.sin(a), 0.0222 * math.cos(a), -0.1480), 0.0012, turn=(0, 0, -math.degrees(a)))
                for a in (math.pi / 6 + k * math.pi / 3 for k in range(6))])
    cut([collar], [box("dark", (0.0030, 0.0040, 0.0300), (0.0185 * math.sin(a), 0.0185 * math.cos(a), -0.005), 0.0008, turn=(0, 0, -math.degrees(a)))
                   for a in (k * math.pi / 6 for k in range(12))])
    return t, dict(muzzle=(0, 0, -0.150))


def comp():
    body = box("graphite", (0.0300, 0.0300, 0.0400), (0, 0, -0.0280), 0.0050)
    cut([body], [rod("dark", 0.01, -0.06, 0.0072, (0, 0, 0), "z", sides=24)]
        + [box("dark", (0.0500, 0.0130, 0.0066), (0, 0.0010, z), 0.0016, turn=(-16, 0, 0)) for z in (-0.0225, -0.0335)]
        + [box("dark", (0.0100, 0.0200, 0.0042), (0, 0.0130, z), 0.0012) for z in (-0.0225, -0.0335)])
    t = [body, tube("graphite", 0.0, -0.0090, 0.0150, 0.0072, c=0.0012), tube("orange", -0.0060, -0.0100, 0.0162, 0.0120, c=0.0009),
         lathe("steel", [(-0.0470, 0.0128), (-0.0490, 0.0134), (-0.0500, 0.0124), (-0.0500, 0.0092), (-0.0470, 0.0072)], sides=24)]
    for s in (-1, 1):
        t += [box("enamel", (0.0022, 0.0060, 0.0350), (s * 0.0150, 0.0098, -0.0285), 0.0009),
              box("enamel", (0.0022, 0.0050, 0.0350), (s * 0.0150, -0.0098, -0.0285), 0.0009)]
        t += screw((s * 0.0161, 0.0098, -0.0140), s, 0.0014) + screw((s * 0.0161, 0.0098, -0.0425), s, 0.0014)
    return t, dict(muzzle=(0, 0, -0.050))


def clamp(width, length):
    t = [box("graphite", (width, 0.0095, length), (0, -0.0048, 0), 0.0014)]
    for s in (-1, 1):
        for z in (-length * 0.30, length * 0.30):
            t += screw((s * width / 2, -0.0048, z), s, 0.0021)
        t.append(box("steel", (0.0020, 0.0040, length * 0.30), (s * width / 2, -0.0048, 0), 0.0006))
    return t


def grip():
    rings = []
    y = -0.0225
    while y > -0.0640:       # finger ribs, a little barrel-shaped
        r = 0.0128 + 0.0008 * math.sin(math.pi * (-0.0200 - y) / 0.047)
        rings += [(y, r - 0.0013), (y - 0.0008, r), (y - 0.0040, r), (y - 0.0048, r - 0.0013)]
        y -= 0.0060
    end = rings[-1][0]
    oval = (0.98, 1.12)
    t = clamp(0.0250, 0.0400)
    t += [box("enamel", (0.0270, 0.0110, 0.0310), (0, -0.0135, 0), 0.0030, taper=0.93),
          lathe("graphite", [(-0.0180, 0), (-0.0180, 0.0128), (-0.0228, 0.0122), (-0.0228, 0)], axis="y", squash=oval, sides=28, closed=False),
          lathe("rubber", [(-0.0220, 0)] + rings + [(end - 0.001, 0)], axis="y", squash=oval, sides=28, closed=False),
          lathe("orange", [(end + 0.0005, 0), (end + 0.0005, 0.0132), (end - 0.0005, 0.0141), (end - 0.0030, 0.0141), (end - 0.0040, 0.0132), (end - 0.0040, 0)], axis="y", squash=oval, sides=28, closed=False),
          lathe("graphite", [(end - 0.0035, 0), (end - 0.0035, 0.0136), (end - 0.0045, 0.0146), (-0.0770, 0.0146), (-0.0800, 0.0118), (-0.0800, 0)], axis="y", squash=oval, sides=28, closed=False)]
    for s in (-1, 1):
        t += screw((s * 0.0132, -0.0130, -0.0085), s, 0.0017) + screw((s * 0.0132, -0.0130, 0.0085), s, 0.0017)
    return t, {}


def laser():
    y = -0.019
    body = box("graphite", (0.0225, 0.0215, 0.0480), (0, y, -0.0015), 0.0036)
    cut([body], [box("dark", (0.0050, 0.0040, 0.0400), (0, y - 0.0120, -0.0015), 0.0010)])
    t = clamp(0.0210, 0.0320) + [body,
         tube("steel", -0.0245, -0.0290, 0.0088, 0.0062, y, 0.0009),
         lathe("red", [(-0.0262, 0), (-0.0262, 0.0064), (-0.0256, 0.0064)], at=(0, y, 0), sides=20, closed=False),
         box("orange", (0.0100, 0.0070, 0.0040), (0, y + 0.0020, 0.0236), 0.0012),
         box("rubber", (0.0150, 0.0120, 0.0020), (0, y, 0.0228), 0.0008)]
    for s in (-1, 1):
        t += [box("enamel", (0.0024, 0.0125, 0.0300), (s * 0.0111, y, -0.0050), 0.0010),
              box("graphite", (0.0014, 0.0040, 0.0130), (s * 0.0121, y + 0.0015, -0.0070), 0.0005),
              box("cyan", (0.0008, 0.0016, 0.0100), (s * 0.0126, y + 0.0015, -0.0070), 0.0002)]
        for z in (0.0060, -0.0170):
            t += screw((s * 0.0123, y - 0.0035, z), s, 0.0013)
        for k in range(3):
            t.append(box("graphite", (0.0020, 0.0125, 0.0018), (s * 0.0112, y, 0.0130 + k * 0.0034), 0.0005))
    return t, dict(beam=(0, y, -0.030))


def mag_ext():
    t = [box("graphite", (0.0310, 0.0540, 0.0450), (0, -0.0250, 0), 0.0036),
         box("graphite", (0.0340, 0.0070, 0.0480), (0, -0.0035, 0), 0.0018),
         box("orange", (0.0350, 0.0036, 0.0496), (0, -0.0495, 0), 0.0012),
         box("rubber", (0.0380, 0.0090, 0.0540), (0, -0.0555, 0), 0.0030),
         box("graphite", (0.0130, 0.0350, 0.0030), (0, -0.0275, -0.0225), 0.0010)]
    t += [box("cyan", (0.0070, 0.0044, 0.0010), (0, -0.0165 - k * 0.0074, -0.0238), 0.0003) for k in range(4)]
    for s in (-1, 1):
        shell = box("enamel", (0.0030, 0.0370, 0.0390), (s * 0.0155, -0.0275, 0), 0.0012)
        cut([shell], [box("dark", (0.0100, 0.0036, 0.0200), (s * 0.0165, -0.0200 - k * 0.0075, 0.0030), 0.0014, turn=(14, 0, 0)) for k in range(3)])
        t.append(shell)
        for z in (-0.0155, 0.0155):
            t += screw((s * 0.0169, -0.0425, z), s, 0.0017) + screw((s * 0.0169, -0.0125, z), s, 0.0017)
    t += [box("graphite", (0.0200, 0.0030, 0.0030), (0, -0.0150 - k * 0.0080, 0.0228), 0.0009) for k in range(4)]
    return t, {}


def mag_quick():
    t = [box("graphite", (0.0300, 0.0050, 0.0350), (0, -0.0025, 0), 0.0014),
         box("enamel", (0.0318, 0.0040, 0.0250), (0, -0.0040, 0), 0.0013),
         box("graphite", (0.0170, 0.0045, 0.0290), (0, -0.0068, 0), 0.0014)]
    t.append(lathe("orange", [(-0.0052, 0.0110), (-0.0042, 0.0120), (0.0042, 0.0120), (0.0052, 0.0110), (0.0052, 0.0092), (0.0042, 0.0084),
                              (-0.0042, 0.0084), (-0.0052, 0.0092)], at=(0, -0.0130, 0), axis="x", sides=28))
    t += [box("rubber", (0.0070, 0.0014, 0.0016), (0, -0.0130 - 0.0119 * math.cos(a), 0.0119 * math.sin(a)), 0.0005, turn=(math.degrees(-a), 0, 0))
          for a in (-0.7, -0.35, 0, 0.35, 0.7)]
    for s in (-1, 1):
        for z in (-0.0085, 0.0085):
            t += screw((s * 0.0157, -0.0040, z), s, 0.0013)
        t.append(rod("steel", 0, s * 0.0016, 0.0020, (s * 0.0060, -0.0068, s * 0.0110), "x"))
    return t, {}


ITEMS = {"att.optic.reflex": reflex, "att.optic.scope4": scope, "att.muzzle.suppressor": suppressor, "att.muzzle.comp": comp,
         "att.under.grip": grip, "att.under.laser": laser, "att.mag.ext": mag_ext, "att.mag.quick": mag_quick}



def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    for item in args[1:] or ITEMS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        parts, nodes = ITEMS[item]()
        bi.activate(*parts)
        bpy.ops.object.join()
        o = bpy.context.object
        o.name = o.data.name = item
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        m = o.modifiers.new("tri", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier="tri")
        bi.unwrap([o], 0.003)
        bake([o])
        for name, at in nodes.items():
            e = bpy.data.objects.new(name, None)
            bpy.context.collection.objects.link(e)
            e.location, e.parent = b(at), o
        bpy.ops.object.select_all(action="SELECT")
        out = os.path.join(args[0], item.replace(".", "_") + ".glb")
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_image_format="JPEG", export_jpeg_quality=90,
                                  export_apply=True, export_animations=False)
        print("ATT", item, bi.tris(o), "tris", os.path.getsize(out) // 1024, "KB")


main()
