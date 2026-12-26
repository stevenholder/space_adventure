"""Bake the playable faces' iris and brow maps. Run alongside colonist_base_colour.py."""

import numpy as np
from colonist_base_colour import ROOT, PRESETS, bell, png, smooth


def mix(a, b, amount):
    return a + (np.asarray(b)-a)*amount[..., None]


def eye(frame):
    # 44 mm square, centred on the pupil. Negative X faces the tear duct.
    y, x = ((np.indices((512, 512))+.5)/512-.5)*44
    r = np.hypot(x,y)
    theta = np.arctan2(y, x)
    sclera = np.full(r.shape+(3,), [220.,215.,205.])
    warmth = smooth(6, 16, abs(x))*(.7+.3*smooth(6, -10, x))
    sclera = mix(sclera, [202,148,137], warmth)
    sclera = mix(sclera, [181,102,95], bell(x+13.8, 1.85)*bell(y-.7, 2.6)*.72)
    # A pale, cool transition beneath the upper lid. Reflections come
    # from the material and scene lights and move with the camera.
    sclera = mix(sclera, [150,148,153], smooth(-.7, -6.5, y)*.67)

    core, outer, rim, pupil = {
        'B': ([144,94,54], [99,67,46], [47,35,33], 2.70),
        'C': ([151,112,68], [111,103,73], [47,48,39], 2.76),
        'D': ([131,83,50], [85,57,43], [40,30,29], 2.80)
    }[frame]
    rng = np.random.default_rng(ord(frame))
    def rays(n):
        # Periodic noise for an unbroken ring across the polar seam.
        values = rng.normal(0, 1, n)
        return np.interp(theta, np.linspace(-np.pi, np.pi, n+1), np.r_[values, values[0]])
    bands = rays(37)
    fibres = rays(162)
    radius = r+.095*bands+.056*fibres
    iris = mix(core, outer, smooth(3.0, 5.3, radius))
    iris += ((fibres*9+bands*6+rays(238)*4)*bell(r-4.4, 1.6)
             +9*bell(radius-3.64,.24)-8*bell(radius-3.29,.23))[..., None]
    iris = mix(iris, rim, smooth(4.98, 5.97, r+.04*bands))
    iris = mix(iris, [14,12,15], smooth(pupil+.32, pupil-.06, r+.025*bands))
    iris *= (.63+.43*smooth(-4, 3.6, y))[..., None]
    return mix(sclera, iris, smooth(6.61, 5.96, r+.022*bands))


def brow(frame, side):
    # Each atlas half follows one brow's existing arc, from nose to temple.
    width, height = 768, 160
    y, x = np.indices((height,width))+.5
    u, v = x/width, y/height
    colour, density, count = {
        'B': ([68,44,34], .84, 470),
        'C': ([85,53,36], .72, 380),
        'D': ([59,42,35], .80, 440)
    }[frame]
    rng = np.random.default_rng(973*ord(frame)+side)
    body = smooth(0, .19, u)*smooth(1., .73, u)
    mid = .53-.07*np.sin(3.6*u)
    span = .27+.066*body-.06*u
    alpha = density*body*smooth(span+.12, span-.10, abs(v-mid))
    rgb = np.full((height,width,3), colour, dtype=float)
    rgb += ((1-body)*11+4*np.sin(8*u+side*.7))[..., None]
    # Soft, tapered strands rise at the nose, then sweep to the tail.
    for _ in range(count):
        a = rng.uniform(.012,.958)
        tilt = smooth(.02,.36,a)
        start = rng.uniform(.46,.94) if a < .16 else rng.uniform(.22,.91)
        reach = rng.uniform(.055,.18)*(.43+.57*tilt)
        end = min(.992, a+reach)
        slope = -.6*(1-tilt)+.21*smooth(.53,.90,a)
        stop = np.clip(start+slope+rng.uniform(-.25,.09), .065, .89)
        bend = rng.uniform(.012,.14)
        i, j = int(a*width), int(end*width)+1
        k = max(0, int((min(start,stop)-bend)*height)-5)
        l = min(height, int(max(start,stop)*height)+6)
        tile = np.s_[k:l,i:j]
        t = np.clip((u[tile]-a)/(end-a),0,1)
        curve = start+(stop-start)*t-4*bend*t*(1-t)
        radius = rng.uniform(.8,1.9)
        stroke = (bell((v[tile]-curve)*height,radius)*np.sin(np.pi*t)**.54
                  *rng.uniform(.48,.94))
        tone = np.asarray(colour)*rng.uniform(.52,1.30)
        opacity = alpha[tile]*(1-stroke)+stroke
        rgb[tile] = mix(rgb[tile], tone, stroke/np.maximum(.0001,opacity))
        alpha[tile] = opacity
    alpha *= smooth(.004,.052,u)*smooth(1,.92,u)*smooth(0,.096,v)*smooth(1,.91,v)
    return np.dstack((rgb, alpha*255))


if __name__ == '__main__':
    for frame in PRESETS:
        maps = {'eye':eye(frame), 'brow':np.vstack([brow(frame,side) for side in (0,1)])}
        for name, image in maps.items():
            path = ROOT/f'client/CharacterSkin/colonist_{frame.lower()}_{name}.png'
            assert np.isfinite(image).all()
            png(path, np.rint(np.clip(image,0,255)).astype('u1'))
            print(frame, name, image.shape)
