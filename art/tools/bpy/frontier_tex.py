"""The surfaces every frontier kit shares (docs/FRONTIER.md "The building kit"): tiling sheets in
neutral grey that a finish tints. Colour and normal at 1024 px, occlusion/roughness/metal at 512.
A wall sheet is one storey, 4 m, high: its foot is dirty and rain runs down from its top.

Blender 4.5 -b --python art/tools/bpy/frontier_tex.py -- [name ...]
"""
import sys
from pathlib import Path

import bpy
import numpy as np

N = 1024
OUT = Path(__file__).resolve().parents[2]/'tex'
U, V = np.meshgrid((np.arange(N)+.5)/N, (np.arange(N)+.5)/N)  # V runs up


def noise(seed, scale, power=1.6, stretch=(1, 1)):
    """Tiling cloud, 0..1; scale = features across the sheet; stretch draws it out along u or v."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(N)*N
    r = np.hypot(f[None]*stretch[0], f[:, None]*stretch[1])
    s = np.fft.fft2(rng.standard_normal((N, N)))/(1+(r/scale)**2)**power
    h = np.real(np.fft.ifft2(s))
    return np.argsort(np.argsort(h.ravel())).reshape(N, N)/(N*N-1.)


def step(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def gap(x, pitch):
    """Distance to the nearest multiple of pitch, in the units of x."""
    return np.abs((x+pitch/2) % pitch-pitch/2)


def dots(u, v, pu, pv, r, ou=0., ov=0.):
    return np.hypot(gap(u-ou, pu), gap(v-ov, pv))/r


def spread(h, n):
    """Blur of n texels, tiling."""
    f = np.fft.fftfreq(N)
    k = np.exp(-2*(np.pi*n)**2*(f[None]**2+f[:, None]**2))
    return np.real(np.fft.ifft2(np.fft.fft2(h)*k))


def runs(seed, top, length):
    """Streaks that hang from the height `top` (0..1), each its own length."""
    rng = np.random.default_rng(seed)
    d = (top-V) % 1
    col = noise(seed, 90, 1.2)[N//2][None]
    fine = noise(seed+1, 260, .8)[N//3][None]
    return step(.62, .95, .7*col+.3*fine)*np.clip(1-d/(length*(.3+col*rng.uniform(.9, 1.1))), 0, 1)**1.3


def concrete():
    w = 4.
    u, v = U*w, V*w
    big, mid, fine = noise(1, 3), noise(2, 14), noise(3, 160, .9)
    joint = np.minimum(gap(u, 2.), gap(v-.0, 2.))           # shuttering, 2 x 2 m
    seam = step(.028, .008, joint)
    board = noise(4, 50, 1, (.05, 1))                      # faint boards across
    tie = dots(u, v, 1., 1., .035, .5, .5)
    hole = step(1.1, .8, tie)
    pits = step(.9, .97, noise(5, 170, 1.1))*step(.35, .75, mid)
    chip = step(.06, .0, joint)*step(.84, .9, noise(6, 40, 1.4))
    wet = np.maximum(runs(7, 1., .55), .6*runs(9, .5, .3))
    foot = step(.22, .0, V+.1*(mid-.5))
    height = .5-.55*seam-.6*hole-.35*pits-.5*chip+.05*board+.05*fine
    c = .87+.12*(big-.5)+.09*(mid-.5)+.05*(fine-.5)+.03*(board-.5)
    c = c*(1-.3*seam)*(1-.4*hole)*(1-.25*pits)*(1-.2*chip)
    dirt = np.clip(.38*wet+.33*foot*(.5+mid)+.12*step(.6, .95, big), 0, .7)
    rgb = tone(c, dirt, (.42, .37, .31))
    return rgb, height, .82+.1*(mid-.5)-.12*wet, 0*c, 1-.5*seam-.6*hole, 5


def plate():
    """Painted composite panels, 2 x 1.33 m, with bolts; chips show dark primer, bolts bleed rust."""
    w = 4.
    u, v = U*w, V*w
    row = np.floor(v/(w/3))
    uu = u+row % 2*1.
    joint = np.minimum(gap(uu, 2.), gap(v, w/3))
    seam = step(.022, .01, joint)
    lip = step(.05, .02, joint)
    big, mid, fine = noise(11, 3), noise(12, 18), noise(13, 200, .9)
    bolt = dots(uu, v, 2., w/3, .026, .12, .12)
    bolt = np.minimum(bolt, dots(uu, v, 2., w/3, .026, -.12, .12))
    bolt = np.minimum(bolt, dots(uu, v, 2., w/3, .026, .12, -.12))
    bolt = np.minimum(bolt, dots(uu, v, 2., w/3, .026, -.12, -.12))
    head = step(1.05, .85, bolt)
    chip = np.maximum(step(.9, .93, noise(14, 34, 1.3))*step(.09, .02, joint),
                      step(.988, .991, noise(15, 24, 1.5))*.9)
    bleed = np.zeros((N, N))
    for k in range(1, 26):                                    # rust under some of the bolts and chips
        bleed = np.maximum(bleed, np.roll(np.maximum(.6*head*(noise(16, 5) > .72), chip*.5), -k*5, 0)*(1-k/26)**2)
    wet = np.maximum(runs(17, 1., .4), np.maximum(.8*runs(18, 1/3., .28), .8*runs(19, 2/3., .28)))
    foot = step(.17, .0, V+.1*(mid-.5))
    tint = .03*np.sin(row*12.9+np.floor(uu/2)*78.2)
    c = .92+tint+.06*(big-.5)+.05*(mid-.5)+.03*(fine-.5)
    c = c*(1-.45*seam)*(1-.14*head)
    rgb = tone(c, np.clip(.3*wet+.3*foot*(.5+mid), 0, .6), (.45, .39, .32))
    rgb = lay(rgb, bleed*.5, (.52, .36, .22))
    rgb = lay(rgb, chip*.8, (.42, .4, .38))
    height = .6-.6*seam-.08*lip+.22*head-.14*chip+.015*fine
    return rgb, height, .5+.15*(mid-.5)+.2*chip+.15*foot, .5*chip, 1-.6*seam, 4


def steel():
    """Dark painted or raw structural metal, worn along scratches."""
    big, mid = noise(21, 4), noise(22, 25)
    brush = noise(23, 220, .9, (1, .06))
    scratch = step(.93, .97, noise(24, 120, 1, (.08, 1)))*step(.4, .8, mid)
    rust = step(.74, .92, .6*noise(25, 12)+.4*noise(26, 70, 1.1))
    c = .82+.14*(big-.5)+.1*(mid-.5)+.1*(brush-.5)+.16*scratch
    rgb = lay(tone(c, .25*runs(27, 1., .6), (.35, .3, .26)), rust*.55, (.42, .25, .15))
    return rgb, .5+.05*brush-.06*scratch+.06*rust, .5+.2*(mid-.5)+.3*rust-.1*scratch, .75*(1-rust), np.ones((N, N)), 2.5


def ribs():
    """Roller shutters and corrugated sheet: 2 m of it, ribs across."""
    p = (V*16) % 1
    wave = .5+.5*np.cos(2*np.pi*p)
    prof = step(.12, .4, wave)
    mid, big = noise(31, 20), noise(32, 4)
    rust = step(.8, .95, .5*noise(33, 14)+.5*noise(34, 80, 1.1))
    dent = noise(35, 9)
    c = (.86+.1*(big-.5)+.08*(mid-.5))*(.66+.34*prof)
    rgb = lay(tone(c, .35*runs(36, 1., .8), (.4, .35, .3)), rust*.6, (.45, .27, .16))
    return rgb, .8*prof+.1*dent, .5+.15*(mid-.5)+.3*rust, .55*(1-rust), .55+.45*prof, 7


def tarmac():
    """Road, 8 m."""
    fine, grit = noise(41, 300, .7), noise(42, 420, .5)
    big, mid = noise(43, 4), noise(44, 20)
    n = noise(45, 9, 1.4)
    crack = step(.006, .0015, np.abs(n-.5))*step(.5, .7, noise(46, 5))
    patch = step(.79, .8, noise(47, 4, 2.4))
    edge = patch*step(.83, .79, noise(47, 4, 2.4))
    oil = step(.86, .99, noise(48, 10))
    c = .78+.2*(grit-.5)+.14*(fine-.5)+.16*(big-.5)+.08*(mid-.5)-.12*patch-.2*edge
    rgb = tone(c*(1-.55*crack), .35*oil, (.2, .2, .2))
    return rgb, .5+.3*(grit-.5)*(1-.4*patch)-.6*crack-.2*edge, .84-.3*oil-.1*patch, 0*c, 1-.5*crack, 2.5


def slabs():
    """Paving and decks, 4 m of 1 x 1 m slabs, some lighter, some cracked."""
    u, v = U*4, V*4
    joint = np.minimum(gap(u, 1.), gap(v, 1.))
    seam = step(.022, .006, joint)
    iu, iv = np.floor(u), np.floor(v)
    tint = np.sin(iu*127.1+iv*311.7)*43758.5
    tint = tint-np.floor(tint)
    mid, big, fine = noise(51, 25), noise(52, 4), noise(53, 260, .7)
    n = noise(54, 12, 1.4)
    crack = step(.008, .002, np.abs(n-.5))*(tint > .8)
    chip = step(.06, .0, joint)*step(.8, .86, noise(55, 70, 1.2))
    c = .86+.13*(tint-.5)+.08*(mid-.5)+.09*(big-.5)+.09*(fine-.5)
    c = c*(1-.5*seam)*(1-.5*crack)*(1-.2*chip)
    rgb = tone(c, .3*step(.6, .95, .6*big+.4*mid), (.42, .37, .31))
    return rgb, .5-.6*seam-.4*crack-.4*chip+.07*fine+.06*(tint-.5), .72-.25*step(.6, .9, big)+.1*(mid-.5), 0*c, 1-.5*seam, 4


def tread():
    """Chequer plate for catwalks and bay floors, 1 m."""
    u, v = U*12, V*12
    a = (np.floor(u)+np.floor(v)) % 2
    x, y = u % 1-.5, v % 1-.5
    x, y = np.where(a > 0, x+y, x-y)*.7071, np.where(a > 0, y-x, x+y)*.7071
    bump = step(1, .75, np.hypot(x/.43, y/.13))
    mid, big = noise(61, 20), noise(62, 4)
    rust = step(.8, .95, noise(63, 18))
    rgb = lay(tone(.74+.2*bump+.12*(mid-.5)+.1*(big-.5), .3*step(.5, .9, big), (.3, .27, .24)), rust*.5, (.42, .26, .16))
    return rgb, bump, .55-.18*bump+.3*rust, .7*(1-rust), .75+.25*bump, 4


def cloth():
    """Canvas for awnings, sails and banners, 2 m."""
    weave = np.sin(U*2*np.pi*160)*np.sin(V*2*np.pi*160)
    fold = noise(71, 5, 1.6, (1.6, .35))
    mid = noise(72, 20)
    c = .87+.16*(fold-.5)+.07*(mid-.5)+.04*weave
    return tone(c, .2*step(.55, 1, noise(73, 6)), (.4, .35, .3)), .6*fold+.02*weave, .9+0*c, 0*c, np.ones((N, N)), 10


def timber():
    """Planks along u, 2 m of eight."""
    row = np.floor(V*8)
    seam = step(.02, .006, gap(V*2, .25))
    end = step(.012, .004, np.abs((U*2+row*.73) % 2-1))
    tint = np.sin(row*91.7)*.5
    grain = noise(81, 200, .9, (.04, 1))
    ring = noise(82, 30, 1.2, (.08, 1))
    c = (.8+.12*tint+.2*(grain-.5)+.18*(ring-.5))*(1-.6*np.maximum(seam, end))
    return tone(c, .2*noise(83, 5), (.35, .3, .26)), .5+.2*grain-.7*np.maximum(seam, end), .78+.1*(ring-.5), 0*c, 1-.5*seam, 4


def leaves():
    """Clipped shrubs and moss, 2 m: seen as a rough mass, not as leaves."""
    a, b, d = noise(91, 60, 1.1), noise(92, 130, 1), noise(93, 7)
    c = .3+.75*(.55*a+.45*b)+.25*(d-.5)
    rgb = np.dstack([c*(.96+.16*(d-.5)), c, c*(.9-.1*(d-.5))])
    return np.clip(rgb, 0, 1), .6*a+.4*b, .9+0*c, 0*c, .4+.6*a, 9


def plaster():
    """Painted walls inside, 4 m by a storey: board joints, a dark skirting, scuffs at the height of hands and trolleys."""
    u, v = U*4, V*4
    joint = step(.012, .004, gap(u, 1.333))
    skirt = step(.17, .15, v)
    rail_ = step(.012, .006, np.abs(v-1.15))
    big, mid = noise(111, 3), noise(112, 24)
    scuff = step(.8, .95, noise(113, 60, 1.1, (.25, 1)))*np.exp(-((v-.9)/.45)**2)
    c = (.93+.05*(big-.5)+.04*(mid-.5))*(1-.22*joint)*(1-.55*skirt)*(1-.3*rail_)
    rgb = tone(c, .28*scuff+.2*step(.5, .1, v)*mid+.12*step(3.4, 4, v)*big, (.42, .37, .31))
    return rgb, .5-.3*joint+.3*skirt-.3*rail_, .7+.1*(mid-.5), 0*c, 1-.3*joint, 3


def rooms():
    """What one sees through a lit window at night, 4 m by a storey: walls, lamps, shelves, people's things,
    curtains. It glows: a finish with light takes its glow from here."""
    rng = np.random.default_rng(5)
    u, v = U*8, V*4
    c = .55+.35*np.exp(-((v-3.2)/1.1)**2)+.06*(noise(101, 6)-.5)
    rgb = np.dstack([c, c*.78, c*.5])
    for x in range(1, 8, 2):                              # a lamp under each ceiling
        d = np.hypot(gap(u-x, 8), (v-3.05)*1.4)
        rgb = lay(rgb, .9*np.exp(-(d/.28)**2)+.35*np.exp(-(d/.9)**2), (1, .93, .74))
    for i in range(46):                                    # furniture against the light
        x, w = rng.uniform(0, 8), rng.uniform(.15, .8)
        lo, h = rng.choice([0, 0, .9, 1.4, 1.9]), rng.uniform(.25, 1.1)
        k = step(w/2+.03, w/2-.03, gap(u-x, 8))*step(lo-.02, lo+.02, v)*step(lo+h+.02, lo+h-.02, v)
        rgb = lay(rgb, k*rng.uniform(.35, .75), rng.choice([(.22, .15, .1), (.3, .2, .13), (.16, .18, .22), (.45, .28, .14)]))
    for x in (1.95, 4.02, 5.9, 7.98):                      # walls and curtains
        rgb = lay(rgb, .85*step(.1, .06, gap(u-x, 8)), (.2, .14, .1))
        rgb = lay(rgb, .55*step(.42, .36, gap(u-x-.4, 8))*(.6+.4*np.sin(u*40)), (.55, .36, .2))
    return rgb, .5+0*c, .25+0*c, 0*c, np.ones((N, N)), 0


def foliage():
    """Four tufts with alpha, 512 px each: broad leaves, small dark leaves; gold grass, heather in flower."""
    rng = np.random.default_rng(12)
    out = np.zeros((N, N, 4))
    out[..., :3] = (.3, .36, .14)

    def leaf(x, y, a, long, wide, colour, x0, y0):
        r = int(long*1.2)+2
        i0, i1, j0, j1 = max(int(y)-r, 0), min(int(y)+r, 512), max(int(x)-r, 0), min(int(x)+r, 512)
        if i1 <= i0 or j1 <= j0:
            return
        yy, xx = np.mgrid[i0:i1, j0:j1]
        p, q = (xx-x)*np.cos(a)+(yy-y)*np.sin(a), -(xx-x)*np.sin(a)+(yy-y)*np.cos(a)
        t = np.clip(p/long, 0, 1)
        half = wide*np.sin(np.pi*t**.8)**.8
        inside = (np.abs(q) < half) & (p > 0) & (p < long)
        shade = .82+.3*t-.16*(np.abs(q) < 1.2)+.12*np.sign(q)*(half > 2)
        cell = out[y0+i0:y0+i1, x0+j0:x0+j1]
        cell[inside, :3] = np.clip(np.array(colour)*shade[inside, None], 0, 1)
        cell[inside, 3] = 1
    for n, x0, long, wide, tones in ((420, 0, 44, 11, [(.36, .47, .16), (.45, .55, .2), (.55, .58, .2), (.3, .4, .14)]),
                                      (760, 512, 27, 6, [(.24, .35, .15), (.31, .43, .18), (.4, .48, .2), (.2, .3, .13)])):
        for i in range(n):
            a, r = rng.uniform(0, 2*np.pi), 205*(1-i/n)**.6
            leaf(256+r*np.cos(a), 256+r*np.sin(a), a+rng.normal(0, .7), long*rng.uniform(.6, 1), wide*rng.uniform(.8, 1.1),
                 np.array(tones[rng.integers(4)])*rng.uniform(.8, 1.15)*(.72+.42*r/205), x0, 512)
    for i in range(150):                                   # grass
        x, a = 256+rng.normal(0, 60), np.pi/2+rng.normal(0, .36)
        leaf(x, 0, a, rng.uniform(230, 500), rng.uniform(4, 8), np.array([(.78, .6, .22), (.86, .7, .32), (.6, .52, .2)][rng.integers(3)])*rng.uniform(.75, 1.1), 0, 0)
    for i in range(44):                                    # heather
        x, a, h = 256+rng.normal(0, 70), np.pi/2+rng.normal(0, .3), rng.uniform(280, 460)
        leaf(x, 0, a, h, 4, (.34, .4, .18), 512, 0)
        for k in range(34):
            t = .42+.56*k/34
            leaf(x+h*t*np.cos(a), h*t*np.sin(a), a+(-1)**k*rng.uniform(.6, 1.3), 26*(1.25-t*.7), 7,
                 np.array([(.55, .34, .74), (.66, .46, .84), (.46, .27, .63)][rng.integers(3)])*rng.uniform(.8, 1.15), 512, 0)
    return out


def tone(c, dirt, earth):
    return lay(np.repeat(np.clip(c, 0, 1)[..., None], 3, 2), dirt, earth)


def lay(rgb, k, colour):
    k = np.clip(k, 0, 1)[..., None]
    return rgb*(1-k)+np.array(colour)*k


def write(name, a, data):
    h, w, k = a.shape
    img = bpy.data.images.new(name, w, h, alpha=k == 4)
    if k == 4:
        img.alpha_mode = 'CHANNEL_PACKED'
    img.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((h, w, 4), 'f')
    px[..., :k] = np.clip(a, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = str(OUT/(name+('.png' if k == 4 else '.jpg')))
    img.file_format = 'PNG' if k == 4 else 'JPEG'
    img.save(quality=88)
    bpy.data.images.remove(img)


def shell():
    """Cast ceramic panels, 2 x 2 m, half a panel on in every other row: smooth, rain-streaked, green at the foot."""
    u, v = U*4, V*4
    row = np.floor(v/2)
    uu = u+row % 2*1.
    joint = np.minimum(gap(uu, 2.), gap(v, 2.))
    seam = step(.016, .006, joint)
    lip = step(.07, .015, joint)
    big, mid, fine = noise(101, 3), noise(102, 16), noise(103, 220, .8)
    tint = np.sin(np.floor(uu/2)*12.7+row*41.3)*.02
    pock = step(.955, .985, noise(104, 120, 1.2))*step(.5, .8, mid)
    chip = step(.05, .0, joint)*step(.87, .92, noise(105, 45, 1.4))
    pin = step(1.1, .8, dots(uu, v, 2., 2., .03, .2, .2))
    wet = np.maximum(runs(107, 1., .5), .75*runs(109, .5, .35))
    foot = step(.2, .0, V+.14*(mid-.5))
    c = .93+tint+.07*(big-.5)+.05*(mid-.5)+.025*(fine-.5)
    c = c*(1-.55*seam)*(1-.12*lip*mid)*(1-.18*pock)*(1-.25*chip)*(1-.3*pin)
    rgb = tone(c, np.clip(.4*wet+.1*step(.6, .95, big), 0, .6), (.47, .43, .35))
    rgb = lay(rgb, np.clip(.38*foot*(.4+mid), 0, .5), (.36, .38, .26))
    height = .6-.55*seam-.06*lip-.12*pock-.3*chip-.25*pin+.012*fine+.03*mid
    return rgb, height, .5+.12*(mid-.5)+.12*wet+.15*foot, 0*c, 1-.55*seam, 4


def rock():
    """Sandstone in level beds, 6 m: hard bands and soft ones, upright cracks, grain."""
    big, mid, fine = noise(121, 3), noise(122, 16, 1.6, (1, 3)), noise(123, 240, .8)
    v = V+.018*(big-.5)+.012*(mid-.5)
    bed = np.zeros_like(U)
    for k, f in ((.5, 3), (.3, 7), (.2, 17)):
        bed += k*(.5+.5*np.sin(2*np.pi*f*v+f*1.7+.8*np.sin(2*np.pi*v*2)))
    ledge = step(.42, .6, bed)
    lines = noise(124, 40, 1.3, (1, .1))
    n = noise(125, 9, 1.5, (1, .25))
    crack = step(.012, .003, np.abs(n-.5))*step(.45, .65, noise(126, 6))
    pit = step(.8, .95, noise(127, 90, 1.2))*(1-ledge)
    c = .71+.17*ledge+.12*(big-.5)+.12*(mid-.5)+.16*(lines-.5)+.12*(fine-.5)
    rgb = tone(c*(1-.55*crack)*(1-.2*pit), .35*step(.55, .9, noise(128, 5)), (.62, .42, .3))
    return rgb, .4+.3*ledge+.12*(lines-.5)+.14*(mid-.5)-.5*crack-.15*pit+.05*fine, .9+0*c, 0*c, (1-.5*crack)*(.75+.25*ledge), 5


def bark():
    """A conifer's bark, 1.5 m, up is v: long plates that split and join, with dark furrows between them."""
    one, two = (step(.03, .17, np.abs(noise(k, s, 2.4, (.24, 1))-.5)) for k, s in ((141, 9), (142, 19)))
    three = step(.02, .1, np.abs(noise(143, 22, 2.2, (.7, 1))-.5))
    plate = one*(.45+.55*two)
    crack = (1-three)*plate*.6                                                   # plates break across
    grain, mid = noise(145, 190, .9, (.1, 1)), noise(146, 7)
    c = .3+.5*plate+.14*(grain-.5)+.08*(mid-.5)-.2*crack
    rgb = np.dstack([c, c*(.93+.05*mid), c*(.86+.08*mid)])
    rgb = lay(rgb, .22*step(.55, .85, noise(147, 6))*plate, (.44, .5, .38))       # lichen on what sticks out
    return rgb, .2+.6*plate+.08*(grain-.5)-.2*crack, .93+0*c, 0*c, .45+.55*plate, 5


def granite():
    """Weathered granite for boulders, 5 m, no up or down: grain, soft stains, a few cracks, round crusts of pale lichen."""
    big, mid, soft = noise(161, 3), noise(162, 11), noise(163, 30)
    fine, mica = noise(164, 330, .6), noise(165, 200, .7)
    lines = noise(166, 3, 2.1, (1, .4))
    crack = .6*step(.004, .001, np.abs(lines-.5))*step(.5, .8, noise(167, 5))
    rng, crust = np.random.default_rng(168), np.zeros_like(U)
    for _ in range(46):                                     # each crust a ragged disc, lighter towards its rim
        x, y, r = rng.random(), rng.random(), .012+.05*rng.random()**2
        d = np.hypot(gap(U-x, 1.), gap(V-y, 1.))/r+.5*(soft-.5)+.35*(noise(162, 11)-.5)
        crust = np.maximum(crust, step(1.05, .95, d)*(.45+.55*step(.3, 1., d)))
    c = .76+.16*(big-.5)+.14*(mid-.5)+.08*(soft-.5)+.16*(fine-.5)-.24*step(.86, .95, mica)+.12*step(.1, .03, mica)
    rgb = tone(c*(1-.55*crack), .3*step(.6, .95, big), (.6, .55, .47))
    rgb = lay(rgb, .55*crust*(.75+.25*fine), (.9, .92, .84))
    return rgb, .5+.22*(mid-.5)+.12*(soft-.5)+.1*(fine-.5)-.6*crack+.05*crust, .93+0*c, 0*c, 1-.5*crack, 5


def pebbles(seed, n):
    """n x n stones across the sheet, tiling: how domed each is (1 in its middle, 0 at its edge) and a number of its own."""
    rng = np.random.default_rng(seed)
    ox, oy, own = rng.uniform(.12, .88, (n, n)), rng.uniform(.12, .88, (n, n)), rng.uniform(0, 1, (n, n))
    x, y = U*n, V*n
    i, j = x.astype(int), y.astype(int)
    one, two, who = np.full((N, N), 9.), np.full((N, N), 9.), np.zeros((N, N))
    for a in range(-2, 3):
        for b in range(-2, 3):
            p, q = (i+a) % n, (j+b) % n
            d = np.hypot(i+a+ox[q, p]-x, j+b+oy[q, p]-y)
            near = d < one
            two = np.where(near, one, np.minimum(two, d))
            who = np.where(near, own[q, p], who)
            one = np.where(near, d, one)
    return step(.0, .5, two-one), who


def gravel():
    """Loose stones, 2.4 m: some as big as a fist, most like a thumb, sand between them where they lie thin."""
    (big, a), (small, b) = pebbles(161, 34), pebbles(162, 88)
    thin, grain, cloud = noise(163, 7), noise(164, 330, .7), noise(165, 4)
    lies = step(.78, .84, a+.3*(thin-.5))*step(.16, .4, big)                     # a big one lies here
    bare = (1-lies)*step(.72, .9, thin)                                         # trodden to sand
    dome, own = np.where(lies > .5, big, small), np.where(lies > .5, a*7 % 1, b)
    c = .52+.2*own+.22*step(0, .55, dome)-.06+.1*(grain-.5)+.08*(cloud-.5)
    c = c*(1-bare)+bare*(.66+.16*(grain-.5))
    rgb = np.dstack([c, c*(.965+.03*own), c*(.9+.1*own)])
    height = (.25+.35*small)*(1-lies)+lies*(.45+.55*big)
    height = height*(1-bare)+bare*(.4+.06*grain)
    return rgb, height, .92+0*c, 0*c, .45+.55*step(0, .35, dome)*(1-bare)+.55*bare, 6


SHEETS = [concrete, plate, steel, ribs, tarmac, slabs, tread, cloth, timber, leaves, shell, rooms, plaster, foliage, rock, bark, granite, gravel]
if __name__ == '__main__':
    want = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for sheet in SHEETS:
        if want and sheet.__name__ not in want:
            continue
        if sheet is foliage:
            write('frontier_foliage', sheet(), False)
            print('SHEET frontier_foliage')
            continue
        rgb, height, rough, metal, ao, steep = sheet()
        name = 'frontier_'+sheet.__name__
        gx = (np.roll(height, -1, 1)-np.roll(height, 1, 1))*steep
        gy = (np.roll(height, -1, 0)-np.roll(height, 1, 0))*steep
        n = np.dstack([-gx, -gy, np.ones((N, N))])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        cave = np.clip(1+(height-spread(height, 10))*1.2, .3, 1)
        write(name, rgb*cave[..., None]**.5, False)
        write(name+'_n', n*.5+.5, True)
        orm = np.dstack([np.clip(ao, 0, 1)*cave, np.clip(rough, .05, 1), np.clip(metal, 0, 1)])
        write(name+'_r', orm.reshape(N//2, 2, N//2, 2, 3).mean((1, 3)), True)
        print('SHEET', name, 'mean', round(float(rgb.mean()), 3))
