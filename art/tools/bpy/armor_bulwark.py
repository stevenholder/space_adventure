"""The Bulwark set: the heavy one. Blued steel in thick, overlapping lames
over graphite, riveted edges, a slit visor, a small orange mark a piece."""
from armor_fit import BELLY
from armor_kit import LIP, PAD, PLAIN, STEP, THIN, Part
from armor_scout import fingers, neck_sleeve, pouch, shoulder_straps
from mathutils import Vector

RIDGE = ((0, -0.0022), (0.0026, 0.0))                              # a broad chamfer on thick steel
ROLL = ((0, -0.0012), (0.0080, 0.0), (0.0105, -0.0034))             # a rolled edge


def rivets(p, F, spots, h, r=0.0052):
    for a, b in spots:
        p.disc(F.frame(a, b, h), r, 0.0032, "metal", 6, r * 0.35, sink=0.001)


def keel(depth, wide=0.5):
    """A fold down the middle of a plate."""
    return lambda s, q: depth * max(0.0, 1 - abs(2 * s - 1) / wide)


def helmet(fit):
    """A great helm: a crest over two skull lames, a deep brow, a slit, two
    face plates that meet in a keel, neck lames behind."""
    F = fit.head
    p = Part("helmet_bulwark", "head")
    fit.skull(p, "trim")
    for s in (1, -1):
        p.plate(F, (100, 194), (7 * s, 66 * s), 0.004, 0.009, "heavy", prof=RIDGE, nu=7, nv=5, corner=(0.004, 0.010, 0.024, 0.024))
        p.plate(F, (36, 114), (7 * s, 67 * s), 0.0105, 0.010, "heavy", prof=ROLL, nu=6, nv=5, corner=(0.006, 0.020, 0.030, 0.020))
        rivets(p, F, [(107, 18 * s), (107, 36 * s), (106, 54 * s), (186, 20 * s), (184, 48 * s)], 0.0195)
        # Face plates: down from the slit to the chin, back to the hinge.
        p.plate(F, (-60, -9), (4 * s, 64 * s), 0.009, 0.011, "heavy", prof=ROLL, nu=4, nv=6, corner=(0.006, 0.004, 0.020, 0.030),
                bulge=lambda u, q: 0.010 * max(0.0, 1 - q * 2.6))
        for i in range(3):                                          # breaths
            for j in range(2):
                p.box(F.frame(-24 - 11 * i, (22 + 13 * j) * s, 0.0165), 0.013, 0.0055, 0.0022, "trim", 0, 0.0005)
        p.plate(F, (-22, 40), (62 * s, 80 * s), 0.010, 0.009, "trim", prof=PLAIN, nu=5, nv=1, corner=0.010)
        hub = fit.ear(s, -0.004)
        p.disc(hub, 0.040, 0.020, "heavy", 14, 0.004)
        p.disc(hub, 0.024, 0.025, "trim", 12, 0.003)
        p.disc(hub, 0.012, 0.029, "metal", 6, 0.003)
    p.plate(F, (-58, -10), (-5.5, 5.5), 0.024, 0.006, "trim", prof=RIDGE, nu=4, nv=1, corner=0.004)
    # The crest, notched, and the brow it runs into.
    p.plate(F, (30, 200), (-8.5, 8.5), 0.014, 0.012, "trim", prof=RIDGE, nu=14, nv=1, corner=0.008)
    for k in range(6):
        p.box(F.frame(58 + 23 * k, 0, 0.0255), 0.020, 0.017, 0.0045, "metal", 0.003, 0.0015, taper=0.001)
    p.plate(F, (15, 41), (-64, 64), 0.019, 0.013, "heavy", prof=RIDGE, nu=2, nv=12, corner=0.014, bulge=lambda s, q: 0.007 * max(0, 1 - abs(2 * q - 1) * 1.6))
    rivets(p, F, [(34, b) for b in (-52, -30, 30, 52)], 0.0325)
    p.plate(F, (47, 54), (-40, -22), 0.0215, 0.0025, "accent", prof=THIN, nu=1, nv=2, corner=0.003)
    # Neck lames, each under the one above.
    for a0, a1, h, w in ((222, 247, 0.004, 50), (203, 229, 0.010, 56), (186, 210, 0.016, 62)):
        p.plate(F, (a0, a1), (-w, w), h, 0.008, "heavy", prof=RIDGE, nu=2, nv=8, corner=0.012, flange=0.004)
    fit.neck_seal(p)
    v = Part("slit", "head")
    v.plate(F, (-14, 21), (-62, 62), 0.0045, 0.004, "visor", prof=THIN, nu=4, nv=14)
    return [p, v]


def suit(fit):
    """A cuirass of two breast lames with a keel and a bolted plackart, a
    gorget, belly lames, three-lame shoulders, full vambraces."""
    F = fit.torso
    out = []
    p = Part("chest", "spine_03")
    st = Part("chest_strap", "spine_03")      # named so a body build lifts it off the skin with the plates
    p.plate(F, (-66, 66), (0.42, 0.915), 0.004, 0.004, "trim", prof=THIN, flange=0, nu=8, nv=2, corner=(0.02, 0.02, 0.045, 0.045),
            shape=lambda s, q: (0, -0.022 * q * (1 - (2 * s - 1) ** 2)))
    p.plate(F, (-64, 64), (0.425, 0.665), 0.0085, 0.0080, "heavy", flange=0, prof=ROLL, nu=8, nv=2, corner=(0.034, 0.034, 0.010, 0.010), bulge=keel(0.008))
    p.plate(F, (-65, 65), (0.62, 0.905), 0.0115, 0.0100, "heavy", prof=ROLL, nu=8, nv=3, corner=(0.014, 0.014, 0.056, 0.056), bulge=keel(0.008),
            shape=lambda s, q: (0, -0.020 * (1 - q) * max(0, 1 - abs(2 * s - 1) * 1.4)))
    p.plate(F, (-25, 25), (0.690, 0.850), 0.0215, 0.0050, "trim", prof=STEP, nu=4, nv=2, corner=0.018, bulge=keel(0.005))
    rivets(p, F, [(a, b) for a in (-20, 20) for b in (0.715, 0.825)], 0.0295)
    rivets(p, F, [(a * s, b) for s in (1, -1) for a, b in ((56, 0.65), (56, 0.76), (36, 0.645))], 0.0205)
    rivets(p, F, [(a * s, b) for s in (1, -1) for a, b in ((47, 0.465), (24, 0.450))], 0.0155)
    p.plate(F, (31, 50), (0.800, 0.826), 0.0200, 0.0025, "accent", prof=THIN, nu=2, nv=1, corner=0.004)
    for s in (1, -1):
        for b in (0.455, 0.55):
            st.plate(F, (58 * s, 134 * s), (b, b + 0.075), 0.0045, 0.004, "trim", prof=PLAIN, nu=5, nv=1, flange=0)
        for b in (0.4925, 0.5875):
            st.box(F.frame(88 * s, b, 0.0080), 0.030, 0.034, 0.006, "metal", 0.005, 0.002)
    fit.ride(st, 0, fit.flank)
    fit.collar(p, "heavy", "boot", 0.004, 0.010)
    shoulder_straps(fit, st, 0.052, 0.108, 0.008, "trim", 0.0145)
    out += [p, st, neck_sleeve(fit)]

    p = Part("back", "spine_03")
    p.plate(F, (131, 229), (0.36, 0.93), 0.008, 0.0035, "trim", prof=THIN, flange=0, nu=6, nv=2, corner=(0.03, 0.03, 0.075, 0.075))
    p.plate(F, (133, 227), (0.375, 0.655), 0.0115, 0.0065, "heavy", flange=0, prof=ROLL, nu=7, nv=2, corner=(0.034, 0.034, 0.010, 0.010))
    p.plate(F, (131, 229), (0.615, 0.905), 0.0135, 0.0085, "heavy", prof=ROLL, nu=7, nv=3, corner=(0.014, 0.014, 0.052, 0.052))
    p.plate(F, (168, 192), (0.42, 0.86), 0.0190, 0.0055, "trim", prof=PLAIN, nu=2, nv=4, corner=0.012)
    rivets(p, F, [(180 + a * s, b) for s in (1, -1) for a, b in ((42, 0.65), (42, 0.76), (24, 0.645))], 0.0210)
    rivets(p, F, [(180 + 28 * s, 0.425) for s in (1, -1)], 0.0170)
    out.append(p)

    for name, b0, b1, w, lift in (("abs_hi", 0.300, 0.445, 58, 0.0050),
                                 ("abs_lo", 0.165, 0.325, 54, 0.0015)):
        p = Part(name, "spine_02" if name == "abs_hi" else "spine_01")
        p.bone = BELLY[name]
        p.plate(F, (-w, w), (b0, b1), 0.0040 + lift, 0.0070, "heavy", prof=ROLL, nu=8, nv=1, corner=(0.030, 0.030, 0.010, 0.010), bulge=keel(0.005))
        rivets(p, F, [(a, b0 + 0.045) for a in (-41, -20, 20, 41)], 0.0105 + lift)
        out.append(p)

    for side, s in (("r", 1), ("l", -1)):
        D, A = fit.shoulder[side], fit.arm[side]
        p = Part("pauldron_" + side, "upperarm_" + side)
        low, mid, top = (((p.home, 1 - k), ("clavicle_" + side, k)) for k in (0.12, 0.35, 0.6))
        p.plate(A, (-84, 84), (0.38, 0.60), 0.008, 0.008, "heavy", prof=RIDGE, nu=7, nv=1, corner=0.018)
        p.bone = low
        p.plate(D, (40, 78), (-64, 64), 0.005, 0.009, "heavy", prof=RIDGE, nu=2, nv=7, corner=(0.030, 0.010, 0.010, 0.030))
        p.bone = mid
        p.plate(D, (66, 108), (-66, 66), 0.013, 0.009, "heavy", prof=RIDGE, nu=2, nv=7, corner=(0.020, 0.010, 0.010, 0.020))
        p.bone = top
        # The top lame flares into a guard for the neck.
        p.plate(D, (96, 146), (-64, 64), 0.021, 0.011, "heavy", prof=ROLL, nu=3, nv=8, corner=(0.012, 0.030, 0.030, 0.012), bulge=lambda u, q: 0.010 * max(0, u - 0.55) ** 1.5 * 3)
        p.plate(D, (104, 127), (-24, 24), 0.029, 0.005, "trim", prof=PLAIN, nu=2, nv=3, corner=0.010)
        rivets(p, D, [(103, 48), (103, -48)], 0.0315, 0.006)
        p.bone = mid
        rivets(p, D, [(73, 46), (73, -46)], 0.0215, 0.006)
        p.bone = p.home
        p.plate(A, (74, 286), (0.45, 0.535), 0.004, 0.003, "strap", "strap", THIN, nu=7, nv=1, flange=0)
        fit.armscye(p, side, a=(44, 142), b=60)
        out.append(p)
        A = fit.fore[side]
        p = Part("vambrace_" + side, "lowerarm_" + side)
        p.plate(A, (-128, 128), (0.28, 0.76), 0.004, 0.0065, "heavy", prof=ROLL, nu=8, nv=1, corner=0.016)
        p.plate(A, (-34, 34), (0.34, 0.70), 0.0080, 0.0055, "heavy", "trim", prof=RIDGE, flange=0, nu=2, nv=2, corner=0.014, bulge=keel(0.003, 0.9))
        for k in range(3):
            p.box(A.frame(0, 0.43 + 0.09 * k, 0.0160), 0.030, 0.0075, 0.003, "trim", 0, 0.001)
        rivets(p, A, [(a, b) for a in (-62, 62) for b in (0.36, 0.68)], 0.0078)
        p.plate(A, (130, 230), (0.30, 0.82), 0.0030, 0.0035, "trim", prof=THIN, nu=4, nv=1, corner=0.010, flange=0)
        for b in (0.36, 0.59):
            p.plate(A, (122, 238), (b, b + 0.075), 0.0070, 0.0025, "strap", "strap", THIN, nu=5, nv=1, flange=0)
            p.box(A.frame(142, b + 0.0375, 0.0090), 0.026, 0.026, 0.0040, "metal", 0, 0.0014)
        out.append(p)
    return out


def gloves(fit):
    """Gauntlets over a glove: a flared cuff that stands over the vambrace's end, two lames
    over the back of the hand, a studded knuckle bar, lamed fingers."""
    out = []
    for side in ("r", "l"):
        A, H = fit.fore[side], fit.hand[side]
        p = Part("glove_" + side, "hand_" + side)
        fit.glove(p, side)
        out.append(p)
        p = Part("gauntlet_" + side, "lowerarm_" + side)
        p.plate(A, (-180, 180), (0.86, 1.03), 0.0025, 0.004, "glove", "glove", PAD, nu=16, nv=1, flange=0)
        p.plate(A, (-150, 150), (0.70, 0.985), 0.0065, 0.006, "heavy", prof=ROLL, nu=11, nv=2, corner=0.012, flange=0.005,
                bulge=lambda s, q: 0.007 * (1 - q) ** 1.6)
        p.plate(A, (-70, 70), (0.90, 1.035), 0.0115, 0.0045, "trim", prof=RIDGE, nu=6, nv=1, corner=0.010, flange=0.004)
        p.plate(A, (143, 217), (0.715, 0.975), 0.0050, 0.0045, "trim", prof=PLAIN, nu=3, nv=2, corner=0.008, flange=0,       # the inside of the arm is what its wearer sees
                bulge=lambda s, q: 0.0055 * (1 - q) ** 1.6)
        rivets(p, A, [(a, 0.775) for a in (-105, -55, 0, 55, 105)], 0.0150, 0.0046)
        p.plate(A, (-14, 14), (0.835, 0.865), 0.0132, 0.0025, "accent", prof=THIN, nu=2, nv=1, corner=0.003)
        out.append(p)
        p = Part("knuckle_" + side, "hand_" + side)
        p.plate(H, (-56, 56), (0.36, 0.80), 0.004, 0.006, "heavy", prof=RIDGE, nu=6, nv=1, corner=0.008)
        p.plate(H, (-52, 52), (0.06, 0.46), 0.0095, 0.006, "heavy", prof=RIDGE, nu=6, nv=1, corner=(0.014, 0.014, 0.006, 0.006))
        p.plate(H, (-60, 60), (0.75, 1.01), 0.0065, 0.008, "trim", prof=RIDGE, nu=8, nv=1, corner=0.007)
        for k in (-1.5, -0.5, 0.5, 1.5):
            p.box(H.frame(27 * k, 0.88, 0.0135), 0.0165, 0.017, 0.007, "metal", 0.005, 0.003, taper=0.003)
        rivets(p, H, [(-36, 0.14), (36, 0.14), (-38, 0.60), (38, 0.60)], 0.0095, 0.0036)
        fingers(fit, side, p, "heavy", 0.0032, 64)
        out.append(p)
    return out


def boots(fit):
    """Sabatons: a heavy sole, toe lames climbing the instep, a heel cup, an
    ankle hinge, a high padded gaiter with a steel tongue."""
    out = []
    for side in ("r", "l"):
        S, C = fit.shoe[side], fit.calf[side]
        p = Part("boot_" + side, "foot_" + side, fit.flex(side))
        fit.upper(p, side, "boot")
        fit.sole(p, side, "trim")
        arc = lambda k: lambda s, q: (0, k * (1 - (2 * s - 1) ** 2))
        # From the instep down: each lame lies over the next one toward the toe.
        for b0, b1, h in ((0.78, 0.965, 0.0015), (0.655, 0.80, 0.0050), (0.535, 0.68, 0.0085), (0.415, 0.56, 0.0120)):
            p.plate(S, (3, 177), (b0, b1), h, 0.0055, "heavy", prof=RIDGE if b1 < 0.9 else ROLL, nu=8, nv=1, shape=arc(0.010), flange=0.004)
        p.plate(S, (2, 178), (0.035, 0.225), 0.0020, 0.0065, "heavy", prof=ROLL, nu=8, nv=2, shape=lambda s, q: (0, -0.026 * q * (1 - (2 * s - 1) ** 2)))
        rivets(p, S, [(a, b) for a in (24, 156) for b in (0.445, 0.565, 0.685)], 0.0145, 0.0044)
        rivets(p, S, [(20, 0.11), (160, 0.11)], 0.0085 - 0.003, 0.005)
        p.plate(S, (60, 78), (0.575, 0.615), 0.0140, 0.0022, "accent", prof=THIN, nu=1, nv=1, corner=0.003)
        fit.shaft(p, side, "boot", 0.64)
        for t in (0.72, 0.945):
            p.plate(C, (-180, 180), (t - 0.028, t + 0.028), 0.0085, 0.003, "strap", "strap", THIN, nu=14, nv=1, flange=0)
        p.buckle(C.frame(60, 0.945, 0.0110), 0.028, 0.030)
        p.plate(C, (-62, 62), (0.79, 0.925), 0.0085, 0.006, "heavy", prof=ROLL, nu=5, nv=1, corner=(0.008, 0.008, 0.020, 0.020))
        for o in (0, 180):
            f = fit.ankle(side, o)
            p.disc(f, 0.027, 0.011, "heavy", 14, 0.003, sink=0.012)
            p.disc(f, 0.015, 0.015, "metal", 6, 0.003)
        out.append(p)
    return out


def legs(fit):
    """A plated belt; tassets over the hip, wrapped cuisses, a winged knee in
    three layers, closed greaves."""
    F = fit.waist
    out = []
    c = F.along((0, 0, fit.pelvis.z + 0.060))
    w = 0.026 / F.L
    p = Part("belt", "pelvis")
    p.plate(F, (-180, 180), (c - w, c + w), 0.0040, 0.0045, "trim", "trim", THIN, nu=32, nv=1, flange=0)
    p.box(F.frame(0, c, 0.0080), 0.064, 0.046, 0.009, "metal", 0.010, 0.003)
    p.box(F.frame(0, c, 0.0165), 0.036, 0.024, 0.0025, "trim", 0.004, 0.0008)
    for a in (-30, 30, -62, 62, -100, 100, -140, 140, 180):
        p.box(F.frame(a, c, 0.0080), 0.030, 0.042, 0.005, "heavy", 0.005, 0.002)
    out.append(p)
    for side, s in (("r", 1), ("l", -1)):
        T, C = fit.thigh[side], fit.calf[side]
        p = Part("tasset_" + side, "thigh_" + side)
        p.plate(T, (-30, 76), (0.155, 0.270), 0.0215, 0.007, "heavy", prof=RIDGE, nu=6, nv=1, corner=0.014, flange=0.005)
        p.plate(T, (-34, 80), (0.240, 0.375), 0.0155, 0.007, "heavy", prof=ROLL, nu=6, nv=1, corner=(0.008, 0.008, 0.026, 0.026), flange=0.005)
        rivets(p, T, [(-16, 0.195), (62, 0.195)], 0.0280)
        rivets(p, T, [(-18, 0.275), (64, 0.275)], 0.0200)
        if side == "r":
            p.plate(T, (18, 38), (0.300, 0.325), 0.0190, 0.0025, "accent", prof=THIN, nu=1, nv=1, corner=0.004)
        out.append(p)
        p = Part("thigh_" + side, "thigh_" + side)
        p.plate(T, (-88, 112), (0.29, 0.745), 0.0050, 0.0075, "heavy", prof=ROLL, nu=9, nv=3, corner=(0.030, 0.030, 0.024, 0.024),
                shape=lambda u, q: (0, -0.022 * q * (1 - (2 * u - 1) ** 2)))
        p.plate(T, (-28, 60), (0.40, 0.66), 0.0085, 0.0055, "trim", prof=STEP, flange=0, nu=3, nv=2, corner=0.020)
        for b in (0.45, 0.51, 0.57):
            p.box(T.frame(16, b, 0.0165), 0.050, 0.008, 0.0035, "metal", 0, 0.0012)
        rivets(p, T, [(-70, 0.40), (-70, 0.62), (94, 0.40), (94, 0.62)], 0.0095)
        for b in (0.36, 0.60):
            p.plate(T, (104, 280), (b, b + 0.070), 0.004, 0.003, "strap", "strap", THIN, nu=7, nv=1, flange=0)
        out.append(p)
        p = Part("knee_" + side, "calf_" + side)
        p.plate(C, (-78, 92), (-0.095, 0.105), 0.0115, 0.007, "trim", prof=RIDGE, flange=0.005, nu=8, nv=2, corner=0.030)
        p.plate(C, (-54, 54), (-0.150, 0.150), 0.0185, 0.008, "heavy", prof=RIDGE, flange=0.005, nu=6, nv=3, corner=0.034, bulge=keel(0.004))
        p.plate(C, (-40, 40), (-0.090, 0.090), 0.0275, 0.008, "heavy", prof=ROLL, nu=4, nv=2, corner=0.022, bulge=keel(0.012, 0.8))
        rivets(p, C, [(-66, 0.0), (74, 0.0)], 0.0180, 0.0075)
        p.plate(C, (84, 290), (0.02, 0.08), 0.005, 0.003, "strap", "strap", THIN, nu=8, nv=1, flange=0)
        out.append(p)
        p = Part("greave_" + side, "calf_" + side)
        p.plate(C, (-112, 112), (0.20, 0.775), 0.0165, 0.008, "heavy", prof=ROLL, flange=0.005, nu=10, nv=4, corner=(0.040, 0.040, 0.020, 0.020), bulge=keel(0.006, 0.3))
        for q in (1, -1):
            p.plate(C, (20 * q, 72 * q), (0.31, 0.62), 0.0205, 0.006, "heavy", prof=RIDGE, nu=2, nv=2, corner=0.018)
        p.plate(C, (-52, 52), (0.665, 0.735), 0.0205, 0.005, "trim", prof=PLAIN, nu=5, nv=1, corner=0.008)
        rivets(p, C, [(a, 0.70) for a in (-40, 0, 40)], 0.0255 + 0.0005)
        for b in (0.29, 0.54):
            p.plate(C, (104, 256), (b, b + 0.070), 0.0045, 0.004, "strap", "strap", THIN, nu=6, nv=1, flange=0)
        out.append(p)
    return out


SET = {"armor.helmet.bulwark": helmet, "armor.suit.bulwark": suit, "armor.gloves.bulwark": gloves,
       "armor.boots.bulwark": boots, "armor.legs.bulwark": legs}
