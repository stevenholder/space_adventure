"""The Scout set: light, off-white enamel plates over graphite, one orange
accent a piece, a cyan lamp only at the visor. Laid on the fields of a Fit
(armor.py) with the kit in armor_kit.py."""
import math

from mathutils import Vector

from armor_fit import BELLY
from armor_kit import LIP, PAD, PLAIN, STEP, THIN, Part


def smooth(x, a, b):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def helmet(fit):
    """An open-shoulder pressure helmet: crown ridge, two side shells, a brow
    over a sunk visor, jaw plates, a chin filter, ear hubs, a rear unit."""
    F = fit.head
    p = Part("helmet", "head")
    fit.skull(p, "trim")
    p.plate(F, (47, 186), (-15, 15), 0.009, 0.007, prof=STEP, nu=12, nv=2, corner=0.012)
    p.plate(F, (58, 112), (-4.2, 4.2), 0.017, 0.0035, "accent", prof=THIN, nu=6, nv=1, corner=0.005)
    for k in (124, 140, 156):                                   # crown vents
        p.box(F.frame(k, 0, 0.0185), 0.007, 0.036, 0.0035, "trim", 0, 0.001)
    for s in (1, -1):
        p.plate(F, (40, 190), (19 * s, 63 * s), 0.005, 0.007, prof=LIP, nu=10, nv=4, corner=(0.028, 0.012, 0.012, 0.020))
        p.plate(F, (74, 142), (30 * s, 50 * s), 0.0105, 0.004, prof=PLAIN, nu=5, nv=2, corner=0.010)
        for a, b in ((52, 26), (178, 26), (60, 55), (166, 57)):
            p.bolt(F.frame(a, b * s, 0.0095), 0.0042, 0.0028)
        # Jaw: an outer plate over a graphite cheek.
        p.plate(F, (-62, -30), (13 * s, 64 * s), 0.007, 0.007, prof=LIP, nu=3, nv=5, corner=(0.010, 0.018, 0.022, 0.004))
        p.plate(F, (-50, -37), (24 * s, 50 * s), 0.0125, 0.004, "trim", prof=PLAIN, nu=1, nv=3, corner=0.005)
        # Visor posts and the ear hub they run into.
        p.plate(F, (-30, 36), (57 * s, 68 * s), 0.008, 0.007, "trim", prof=PLAIN, nu=6, nv=1, corner=0.006)
        hub = fit.ear(s, -0.004)
        p.disc(hub, 0.045, 0.014, "trim", 18, 0.003)
        p.disc(hub, 0.034, 0.019, "plate", 18, 0.003)
        p.disc(hub, 0.016, 0.022, "trim", 12, 0.002)
        for k in range(3):
            t = math.radians(90 + 120 * k)
            o, x, y, z = hub
            p.bolt((o + x * 0.025 * math.cos(t) + y * 0.025 * math.sin(t) + z * 0.018, x, y, z), 0.0036, 0.0024)
        p.box(F.frame(-27, 45 * s, 0.0145), 0.0045, 0.020, 0.0030, "lamp", 0.0015, 0.0008)
    # The brow stands over the visor; the sill holds it from below.
    p.plate(F, (28, 45), (-57, 57), 0.012, 0.010, "trim", prof=PLAIN, nu=2, nv=10, corner=0.010)
    p.plate(F, (33, 41), (-34, 34), 0.0215, 0.003, "plate", prof=THIN, nu=1, nv=7, corner=0.004)
    p.plate(F, (-32, -23), (-57, 57), 0.007, 0.007, "trim", prof=PLAIN, nu=1, nv=10, corner=0.004)
    # Chin filter: a housing with slats.
    p.plate(F, (-64, -31), (-12, 12), 0.012, 0.009, "trim", prof=STEP, nu=3, nv=2, corner=0.008)
    for k in range(4):
        p.box(F.frame(-57 + 7 * k, 0, 0.0225), 0.0045, 0.034, 0.0035, "metal", 0.0015, 0.001, taper=0.0005)
    # Behind: the nape plate and the air unit.
    p.plate(F, (192, 236), (-50, 50), 0.006, 0.007, "trim", prof=LIP, nu=4, nv=8, corner=0.014)
    f = F.frame(205, 0, 0.010)
    p.box(f, 0.052, 0.088, 0.020, "plate", 0.010, 0.003, taper=0.003)
    for k in (-1, 0, 1):
        o, x, y, z = f
        p.box((o + x * 0.013 * k + z * 0.0195, x, y, z), 0.005, 0.056, 0.002, "trim", 0.002, 0.0006)
    fit.neck_seal(p)
    v = Part("visor", "head")
    v.plate(F, (-26, 31), (-60, 60), 0.0015, 0.004, "visor", prof=THIN, nu=6, nv=16)
    return [p, v]


def shoulder_straps(fit, p, w=0.036, x=0.105, lift=0.007, mat="strap", h=0.0115):
    for s in (1, -1):
        path, nrm = fit.over_shoulder(x * s, lift, h=h, tuck=0.006, tail=0.86, front=(0.87,))
        fit.shoulder_strap(p, path, nrm, w, 0.004, mat)
        i = next(i for i, q in enumerate(path) if fit.torso.along(q) > 0.90)       # clear of the breast plate
        o, z = path[i], nrm[i]
        y = (path[i + 1] - path[i - 1]).normalized()
        z = (z - y * z.dot(y)).normalized()
        p.buckle((o + z * 0.003, y, z.cross(y), z), w + 0.008, 0.030)


def neck_sleeve(fit):
    """The cloth between a helmet and a collar. It belongs to the suit, not the helmet, so it is
    shaped with the body it is worn on."""
    p = Part("gaiter", "neck_01")
    fit.gaiter(p)
    return p


def suit(fit):
    """Layered torso: a graphite carrier, breast and rib plates on it, a
    sternum channel, a collar, belly lames, jointed shoulder caps, bracers."""
    F = fit.torso
    out = []
    p = Part("chest", "spine_03")
    st = Part("chest_strap", "spine_03")      # named so a body build lifts it off the skin with the plates
    neck = lambda s, q: (0, -0.022 * q * (1 - (2 * s - 1) ** 2))
    p.plate(F, (-68, 68), (0.42, 0.915), 0.004, 0.004, "trim", prof=THIN, flange=0, nu=8, nv=2, corner=(0.02, 0.02, 0.045, 0.045), shape=neck)
    for s in (1, -1):
        p.plate(F, (7 * s, 57 * s), (0.655, 0.895), 0.0075, 0.0075, prof=STEP, flange=0, nu=4, nv=3, corner=(0.012, 0.030, 0.050, 0.012))
        p.plate(F, (9 * s, 58 * s), (0.455, 0.640), 0.0075, 0.006, prof=PLAIN, flange=0, nu=3, nv=2, corner=(0.030, 0.012, 0.012, 0.012))
        p.plate(F, (22 * s, 47 * s), (0.500, 0.590), 0.0120, 0.0038, "trim", prof=PLAIN, nu=2, nv=1, corner=0.010)
        for k in range(3):
            p.box(F.frame((27 + 7.5 * k) * s, 0.545, 0.0152), 0.006, 0.030, 0.0022, "metal", 0, 0.0008)
        for a, b in ((12, 0.685), (52, 0.735), (54, 0.48)):
            p.bolt(F.frame(a * s, b, 0.0150 if b > 0.65 else 0.0130), 0.0044, 0.0028)
        for b in (0.50, 0.59):                                   # side straps, chest to back
            st.plate(F, (60 * s, 132 * s), (b, b + 0.055), 0.004, 0.003, "strap", "strap", THIN, nu=5, nv=1, flange=0)
        st.buckle(F.frame(80 * s, 0.5175, 0.0065), 0.038, 0.030)
    p.plate(F, (17, 49), (0.838, 0.860), 0.0170, 0.003, "accent", prof=THIN, nu=2, nv=1, corner=0.004)
    p.plate(F, (-5.2, 5.2), (0.46, 0.84), 0.0070, 0.0055, "trim", prof=STEP, flange=0, nu=1, nv=4, corner=0.007)
    p.buckle(F.frame(0, 0.71, 0.0145, 90), 0.030, 0.040)
    for b in (0.52, 0.58, 0.64):
        p.box(F.frame(0, b, 0.0145), 0.018, 0.008, 0.003, "metal", 0, 0.001)
    fit.collar(p, "trim", "boot")
    fit.ride(st, 0, fit.flank)
    shoulder_straps(fit, st)
    out += [p, st, neck_sleeve(fit)]

    p = Part("back", "spine_03")
    p.plate(F, (133, 227), (0.36, 0.93), 0.008, 0.004, "trim", prof=THIN, flange=0, nu=6, nv=2, corner=(0.03, 0.03, 0.070, 0.070))
    for s in (1, -1):
        c = lambda a: 180 + a * s
        p.plate(F, (c(8), c(44)), (0.635, 0.89), 0.0115, 0.0075, prof=STEP, flange=0, nu=3, nv=2, corner=(0.012, 0.030, 0.045, 0.012))
        p.plate(F, (c(8), c(42)), (0.40, 0.615), 0.0115, 0.006, prof=PLAIN, flange=0, nu=3, nv=1, corner=(0.030, 0.012, 0.012, 0.012))
        for a, b in ((40, 0.71), (37, 0.45)):
            p.bolt(F.frame(c(a), b, 0.0190 if b > 0.63 else 0.0170), 0.0044, 0.0028)
    p.plate(F, (174, 186), (0.40, 0.88), 0.0105, 0.0055, "trim", prof=THIN, flange=0, nu=1, nv=5, corner=0.006)
    for k in range(5):
        p.box(F.frame(180, 0.450 + 0.092 * k, 0.0155), 0.020, 0.022, 0.0045, "metal", 0, 0.0015, taper=0.001)
    out.append(p)

    # Belly lames: each tucks under the one above it. A whole lame hangs
    # between two bones, or a turn at the waist would shift one off the other.
    for name, b0, b1, w, lift in (("abs_hi", 0.300, 0.435, 44, 0.0045),
                                 ("abs_lo", 0.175, 0.315, 40, 0.0015)):
        p = Part(name, "spine_02" if name == "abs_hi" else "spine_01")
        p.bone = BELLY[name]
        p.plate(F, (-w, w), (b0, b1), 0.0035 + lift, 0.004, "trim", prof=THIN, flange=0, nu=6, nv=1, corner=0.018)
        p.plate(F, (-17, 17), (b0 + 0.014, b1 - 0.012), 0.0060 + lift, 0.0050, prof=PLAIN, flange=0, nu=3, nv=1, corner=(0.014, 0.014, 0.0, 0.0))
        for s in (1, -1):
            p.plate(F, (19.5 * s, (w - 2.5) * s), (b0 + 0.020, b1 - 0.012), 0.0060 + lift, 0.0045, prof=PLAIN, flange=0, nu=1, nv=1, corner=(0.0, 0.014, 0.014, 0.0))
        out.append(p)

    for side, s in (("r", 1), ("l", -1)):
        D, A = fit.shoulder[side], fit.arm[side]
        p = Part("pauldron_" + side, "upperarm_" + side)
        p.plate(A, (-72, 72), (0.40, 0.60), 0.007, 0.005, "trim", prof=PLAIN, nu=4, nv=1, corner=0.016)
        low, top = ((p.home, 0.85), ("clavicle_" + side, 0.15)), ((p.home, 0.6), ("clavicle_" + side, 0.4))
        p.bone = low
        p.plate(D, (48, 98), (-60, 60), 0.003, 0.006, prof=LIP, nu=1, nv=5, corner=(0.030, 0.012, 0.012, 0.030))
        p.bone = top
        p.plate(D, (88, 138), (-56, 56), 0.010, 0.007, prof=LIP, nu=2, nv=5, corner=(0.014, 0.034, 0.034, 0.014))
        p.plate(D, (98, 127), (-26, 26), 0.0155, 0.004, "trim", prof=PLAIN, nu=2, nv=3, corner=0.012)
        for a, b in ((92, 46), (92, -46), (56, 38), (56, -38)):
            p.bone = top if a > 80 else low
            p.bolt(D.frame(a + (4 if a > 80 else 0), b, 0.0160 if a > 80 else 0.0075), 0.0046, 0.003)
        p.bone = p.home
        p.plate(A, (64, 296), (0.47, 0.545), 0.004, 0.003, "strap", "strap", THIN, nu=5, nv=1, flange=0)
        p.box(A.frame(92, 0.508, 0.0065), 0.026, 0.026, 0.0045, "metal", 0, 0.0014)
        fit.armscye(p, side)
        out.append(p)
        out.append(bracer(fit, side))
    return out


def bracer(fit, side):
    A = fit.fore[side]
    p = Part("bracer_" + side, "lowerarm_" + side)
    flare = lambda s, q: (0, 0.012 * (1 - (2 * s - 1) ** 2) * (1 if q > 0.5 else -1) * abs(2 * q - 1))
    p.plate(A, (-102, 102), (0.28, 0.80), 0.004, 0.004, prof=PLAIN, nu=6, nv=2, corner=0.016, shape=flare)
    p.plate(A, (-36, 36), (0.355, 0.72), 0.0060, 0.0055, prof=STEP, flange=0, nu=2, nv=2, corner=0.010)
    p.plate(A, (-17, 17), (0.40, 0.56), 0.0135, 0.0022, "trim", prof=THIN, flange=0, nu=2, nv=2, corner=0.004)
    for k in range(3):
        p.box(A.frame(0, 0.43 + 0.05 * k, 0.0150), 0.020, 0.005, 0.0018, "metal", 0, 0.0006)
    for a, b in ((-29, 0.385), (29, 0.69)):
        p.bolt(A.frame(a, b, 0.0125), 0.0034, 0.0022)
    p.plate(A, (-108, 108), (0.79, 0.87), 0.0045, 0.0055, "trim", prof=PLAIN, nu=5, nv=1, corner=0.008)
    p.plate(A, (122, 238), (0.32, 0.86), 0.0025, 0.0030, "trim", prof=THIN, nu=2, nv=1, corner=0.014, flange=0)      # the inside of the arm is what its wearer sees
    for b in (0.355, 0.61):
        p.plate(A, (96, 264), (b, b + 0.085), 0.0060, 0.0025, "strap", "strap", THIN, nu=5, nv=1, flange=0)
        p.box(A.frame(76, b + 0.0425, 0.0070), 0.026, 0.026, 0.0045, "metal", 0, 0.0014)
        p.box(A.frame(76, b + 0.0425, 0.0113), 0.012, 0.016, 0.0018, "trim", 0, 0)
    return p


def fingers(fit, side, p, mat="plate", thick=0.0022, half=60):
    """A plate on the back of each finger's first two bones; they bend with the hand."""
    for bone, F in fit.fingers(side):
        p.bone = bone
        p.plate(F, (-half, half), (0.16, 0.88), 0.0014, thick, mat, "trim", THIN, nu=4, nv=1, corner=0.004, flange=0)
    p.bone = p.home


def gloves(fit):
    """A glove, and on it a gauntlet cuff, a plate on the back of the
    hand, a knuckle guard, a plate on each finger bone."""
    out = []
    for side in ("r", "l"):
        A, H = fit.fore[side], fit.hand[side]
        p = Part("glove_" + side, "hand_" + side)
        fit.glove(p, side)
        out.append(p)
        p = Part("cuff_" + side, "lowerarm_" + side)
        p.plate(A, (-180, 180), (0.83, 1.03), 0.0025, 0.0035, "glove", "glove", PAD, nu=18, nv=2, flange=0)
        p.plate(A, (-180, 180), (0.985, 1.035), 0.0045, 0.0045, "trim", "trim", PAD, nu=18, nv=1, flange=0)
        p.plate(A, (-150, 170), (0.895, 0.960), 0.0058, 0.0025, "strap", "strap", THIN, nu=14, nv=1, flange=0)
        p.buckle(A.frame(30, 0.9275, 0.0078), 0.024, 0.024)
        p.box(A.frame(2, 0.9275, 0.0080), 0.022, 0.015, 0.002, "accent", 0.003, 0.0007)
        out.append(p)
        p = Part("knuckle_" + side, "hand_" + side)
        p.plate(H, (-50, 50), (0.10, 0.74), 0.003, 0.004, "trim", prof=PLAIN, nu=5, nv=3, corner=(0.012, 0.012, 0.004, 0.004))
        p.plate(H, (-40, 40), (0.17, 0.68), 0.006, 0.0045, prof=STEP, nu=4, nv=3, corner=(0.014, 0.014, 0.005, 0.005))
        p.plate(H, (-58, 58), (0.77, 1.00), 0.0035, 0.0055, "trim", prof=PLAIN, nu=8, nv=1, corner=0.006)
        for k in (-1.5, -0.5, 0.5, 1.5):
            p.box(H.frame(27 * k, 0.885, 0.0085), 0.0155, 0.015, 0.0045, "plate", 0.004, 0.0015, taper=0.0015)
        for a in (-26, 26):
            p.bolt(H.frame(a, 0.26, 0.0128), 0.0030, 0.002)
        for k in range(3):
            p.box(H.frame(0, 0.40 + 0.10 * k, 0.0130), 0.022, 0.0035, 0.0015, "trim", 0.001, 0.0005)
        fingers(fit, side, p)
        out.append(p)
    return out


def boots(fit):
    """Upper, lugged sole, toe cap, heel counter, two straps, an ankle hinge
    and a gaiter up the shin."""
    out = []
    for side, s in (("r", 1), ("l", -1)):
        S, C = fit.shoe[side], fit.calf[side]
        p = Part("boot_" + side, "foot_" + side, fit.flex(side))
        fit.upper(p, side, "boot")
        fit.sole(p, side, "trim")
        # Toe cap, side guards, heel counter: a goes from the outer side over the top.
        p.plate(S, (6, 174), (0.725, 0.955), 0.0015, 0.0045, prof=LIP, nu=9, nv=3, shape=lambda s_, q: (0, 0.016 * (1 - q) * (1 - (2 * s_ - 1) ** 2)))
        p.plate(S, (2, 178), (0.045, 0.215), 0.0015, 0.0045, prof=LIP, nu=9, nv=3, shape=lambda s_, q: (0, -0.030 * q * (1 - (2 * s_ - 1) ** 2)))
        for a, b in ((0, 44), (180, 136)):
            p.plate(S, (a + (4 if a == 0 else -4), b), (0.30, 0.69), 0.001, 0.0035, "trim", prof=PLAIN, nu=2, nv=4, corner=(0.004, 0.004, 0.020, 0.012))
        for b in (0.47, 0.62):
            p.plate(S, (10, 170), (b - 0.045, b + 0.045), 0.0045, 0.003, "strap", "strap", THIN, nu=10, nv=1, flange=0)
            p.buckle(S.frame(62, b, 0.0070), 0.026, 0.026)
        p.box(S.frame(97, 0.62, 0.0072), 0.026, 0.016, 0.002, "accent", 0.003, 0.0007)
        fit.shaft(p, side, "boot", 0.70)
        for t, w in ((0.86, 0.05), (0.94, 0.05)):
            p.plate(C, (-180, 180), (t - w / 2, t + w / 2), 0.0085, 0.003, "strap", "strap", THIN, nu=16, nv=1, flange=0)
            p.buckle(C.frame(38, t, 0.0110), 0.026, 0.028)
        p.plate(C, (-46, 46), (0.805, 0.935), 0.0115, 0.0045, prof=LIP, nu=5, nv=3, corner=(0.010, 0.010, 0.020, 0.020))
        for o in (0, 180):                                       # the ankle hinge
            f = fit.ankle(side, o)
            p.disc(f, 0.022, 0.008, "trim", 14, 0.002, sink=0.012)
            p.disc(f, 0.013, 0.011, "metal", 10, 0.0015)
        out.append(p)
    return out


def pouch(p, f, w, h, d, mat="cloth"):
    """A soft pouch: a body, a flap over its top, a strap and a stud."""
    o, x, y, z = f
    p.box(f, w, h, d, mat, 0.008, 0.005, taper=0.002, foot=True)
    p.box((o + y * (h * 0.30), x, y, z), w + 0.005, h * 0.46, d + 0.0045, "trim", 0.006, 0.004, foot=True)
    p.box((o + y * (h * 0.06) + z * (d - 0.001), x, y, z), 0.018, h * 0.52, 0.0085, "strap", 0.002, 0.001)
    p.bolt((o + y * (h * -0.10) + z * (d + 0.0075), x, y, z), 0.0048, 0.0028)


def legs(fit):
    """Belt and pouches; thigh, knee and shin guards on straps."""
    F = fit.waist
    out = []
    c = F.along((0, 0, fit.pelvis.z + 0.060))
    w = 0.024 / F.L
    p = Part("belt", "pelvis")
    p.plate(F, (-180, 180), (c - w, c + w), 0.0040, 0.0040, "strap", "strap", THIN, nu=32, nv=1, flange=0)
    p.box(F.frame(0, c, 0.0075), 0.058, 0.042, 0.006, "metal", 0.007, 0.0018)
    p.box(F.frame(0, c, 0.0132), 0.036, 0.026, 0.0025, "trim", 0.004, 0.0008)
    for a in (-34, 34, -96, 96, 158, -158):
        p.box(F.frame(a, c, 0.0075), 0.014, 0.046, 0.0045, "trim", 0.003, 0.0012)
    out.append(p)
    for s in (1, -1):
        for name, a, size in (("pouch", 122, (0.064, 0.072, 0.032)), ("pouch_side", 72, (0.058, 0.074, 0.032))):
            p = Part(name, "pelvis")
            o, x, y, z = fit.hang(a * s, c)
            pouch(p, (o - y * 0.013, x, y, z), *size)
            out.append(p)
    for side, s in (("r", 1), ("l", -1)):
        T, C = fit.thigh[side], fit.calf[side]
        p = Part("thigh_" + side, "thigh_" + side)
        arch = lambda u, q: (0, -0.030 * q * (1 - (2 * u - 1) ** 2) + 0.020 * (1 - q) * (1 - u))
        p.plate(T, (-58, 80), (0.285, 0.70), 0.0045, 0.0055, prof=LIP, nu=7, nv=3, corner=(0.045, 0.020, 0.026, 0.026), shape=arch)
        p.plate(T, (6, 66), (0.345, 0.61), 0.0075, 0.0055, prof=STEP, flange=0, nu=3, nv=3, corner=(0.024, 0.024, 0.024, 0.024))
        p.plate(T, (-45, -10), (0.385, 0.605), 0.0075, 0.0040, "trim", prof=PLAIN, flange=0, nu=2, nv=2, corner=0.012)
        for b in (0.445, 0.495, 0.545):
            p.box(T.frame(-27, b, 0.0110), 0.036, 0.007, 0.0030, "metal", 0, 0.001)
        if side == "r":
            p.plate(T, (20, 52), (0.390, 0.420), 0.0155, 0.003, "accent", prof=THIN, nu=2, nv=1, corner=0.004)
        for a, b in ((14, 0.56), (58, 0.385), (58, 0.56), (-50, 0.64), (72, 0.66), (72, 0.335)):
            p.bolt(T.frame(a, b, 0.0150 if 10 < a < 60 else 0.0075), 0.0046, 0.003)
        for b in (0.36, 0.56):
            p.plate(T, (74, 306), (b, b + 0.062), 0.004, 0.003, "strap", "strap", THIN, nu=9, nv=1, flange=0)
            p.buckle(T.frame(90, b + 0.031, 0.0065), 0.032, 0.030)
        out.append(p)
        p = Part("knee_" + side, "calf_" + side)
        p.plate(C, (-62, 62), (-0.115, 0.125), 0.014, 0.006, "trim", prof=PLAIN, flange=0.005, nu=6, nv=2, corner=0.026)
        p.plate(C, (-42, 42), (-0.095, 0.095), 0.0195, 0.008, prof=STEP, nu=5, nv=4, corner=0.022)
        p.plate(C, (-20, 20), (-0.045, 0.045), 0.0300, 0.003, "trim", prof=THIN, flange=0, nu=2, nv=2, corner=0.008)
        for a in (-52, 52):
            p.bolt(C.frame(a, 0.0, 0.0200), 0.0060, 0.0035)
        p.plate(C, (56, 304), (0.045, 0.100), 0.005, 0.003, "strap", "strap", THIN, nu=9, nv=1, flange=0)
        out.append(p)
        p = Part("shin_" + side, "calf_" + side)
        low = lambda u, q: (0, 0.030 * q * (1 - (2 * u - 1) ** 2) - 0.018 * (1 - q) * (1 - (2 * u - 1) ** 2))
        p.plate(C, (-66, 66), (0.19, 0.765), 0.0125, 0.006, prof=LIP, flange=0.005, nu=6, nv=4, corner=(0.030, 0.030, 0.020, 0.020), shape=low)
        p.plate(C, (-13, 13), (0.20, 0.74), 0.0165, 0.007, "trim", prof=PLAIN, nu=1, nv=5, corner=0.010)
        for q in (1, -1):
            p.plate(C, (22 * q, 52 * q), (0.30, 0.55), 0.0165, 0.004, prof=PLAIN, nu=2, nv=3, corner=0.012)
        for b in (0.27, 0.40, 0.53, 0.66):
            p.box(C.frame(0, b, 0.0255), 0.012, 0.022, 0.003, "metal", 0.003, 0.001)
        for b in (0.27, 0.52):
            p.plate(C, (60, 300), (b, b + 0.062), 0.0045, 0.003, "strap", "strap", THIN, nu=9, nv=1, flange=0)
            p.buckle(C.frame(82, b + 0.031, 0.0070), 0.032, 0.028)
        out.append(p)
    return out


SET = {"armor.helmet.scout": helmet, "armor.suit.scout": suit, "armor.gloves.scout": gloves,
       "armor.boots.scout": boots, "armor.legs.scout": legs}
