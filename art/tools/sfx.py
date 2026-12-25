"""Builds art/sfx/: the game's recorded sounds, and sfx.json, their catalog.

    npm --prefix art run sfx            # all of them
    npm --prefix art run sfx -- shot    # names that start with "shot"

Runs in Blender's Python (numpy, and aud to decode). Sources are the CC0
packs in art/vendor/sfx (art/tools/fetch_vendor.sh sfx); a recipe cuts,
filters and layers them, or makes noise and tones itself.

Every one-shot is written at the same peak. How loud the game plays it is
`level`: the loudness we want to hear, in LUFS over the loudest 200 ms
(K-weighted, as in ITU-R BS.1770). The catalog's `db` is level minus the
file's own loudness, so two sounds with one level sound equally loud
whatever their waveforms are. Contract: art/README.md "Sounds".
"""
import glob, json, os, sys, wave
import aud
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.dirname(HERE)
SRC = os.path.join(ART, "vendor", "sfx")
OUT = os.path.join(ART, "sfx")
R = 44100
RNG = np.random.default_rng(7)
used = set()   # the packs the recipe being built has read


# ---- reading and shaping ---------------------------------------------------

def resample(x, a, b):
    if a == b:
        return x
    n = int(round(len(x) * b / a))
    X = np.fft.rfft(x)
    Y = np.zeros(n // 2 + 1, complex)
    k = min(len(X), len(Y))
    Y[:k] = X[:k]
    return np.fft.irfft(Y, n) * n / len(x)


def src(path, a=0.0, b=None, gain=1.0, speed=1.0):
    """Seconds a..b of a source at 44.1 kHz, peak 1 (x gain); speed < 1 is lower and longer."""
    hits = glob.glob(os.path.join(SRC, path))
    if len(hits) != 1:
        raise SystemExit(f"{path}: {len(hits)} sources (art/tools/fetch_vendor.sh sfx)")
    used.add(os.path.relpath(hits[0], SRC).split(os.sep)[0])
    s = aud.Sound(hits[0])
    rate = int(s.specs[0])
    x = s.data().mean(1).astype(float)
    x = x[int(a * rate): None if b is None else int(b * rate)]
    x = resample(x, rate * speed, R)
    return gain * x / (np.abs(x).max() + 1e-9)


def noise(sec):
    return RNG.standard_normal(int(sec * R)) * 0.3


def tone(hz, sec, tau, bend=0.0):
    t = np.arange(int(sec * R)) / R
    f = hz * (1 + bend * np.exp(-t * 40))
    return np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / tau) * np.minimum(1, (sec - t) / 0.02)


def chime(*notes):
    """The interface's own voice: soft struck notes, (seconds, Hz) each."""
    def note(hz):
        x = tone(hz, 0.9, 0.16) + 0.28 * tone(2 * hz, 0.9, 0.09) + 0.10 * tone(3.01 * hz, 0.9, 0.05)
        return fade(x, 0.004, 0.2)
    return lambda: mix(*((at, note(hz)) for at, hz in notes))


def band(x, lo=0.0, hi=1e9, order=2):
    """Zero-phase band-pass with Butterworth slopes."""
    q = np.fft.rfftfreq(2 * len(x), 1 / R)
    g = 1 / np.sqrt(1 + (q / hi) ** (2 * order))
    if lo > 0:
        g = g / np.sqrt(1 + (lo / np.maximum(q, 1e-3)) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(x, 2 * len(x)) * g, 2 * len(x))[: len(x)]


def fade(x, i=0.002, o=0.03):
    x = x.copy()
    n, m = max(1, int(i * R)), max(1, int(o * R))
    x[:n] *= np.linspace(0, 1, n)
    x[-m:] *= np.linspace(1, 0, m) ** 2
    return x


def decay(x, tau, hold=0.0):
    t = np.arange(len(x)) / R
    return x * np.exp(-np.maximum(0, t - hold) / tau)


def ramp(x, *points):
    """Gain through (seconds, gain) points."""
    return x * np.interp(np.arange(len(x)) / R, [p[0] for p in points], [p[1] for p in points])


def mix(*parts):
    """(seconds, samples) pairs on one timeline."""
    out = np.zeros(max(int(at * R) + len(x) for at, x in parts))
    for at, x in parts:
        i = int(at * R)
        out[i: i + len(x)] += x
    return out


def onset(x, floor=0.08):
    """Drops the silence before the first sound."""
    i = int(np.argmax(np.abs(x) > floor * np.abs(x).max()))
    return x[max(0, i - int(0.001 * R)):]


def squash(x, drive):
    return np.tanh(x / np.abs(x).max() * drive) / np.tanh(drive)


def loop(x, cross=0.5):
    """Folds the tail into the head, so the end runs into the start."""
    n = int(cross * R)
    w = np.linspace(0, np.pi / 2, n)
    head = x[:n] * np.sin(w) + x[-n:] * np.cos(w)
    return np.concatenate([head, x[n:-n]])


# ---- recipes ---------------------------------------------------------------
# name -> dict(make=[one function per variant], bus, level, pitch, range, loop, rate)

STEPS = "metal_steps_48k24b/metal_steps_%02d.wav"
WORK = "workshop/workshop/workshop - %s.wav"
V2 = "sfx_100_v2/sfx100v2_%s.ogg"
WM = "100-CC0-wood-metal-SFX/%s.ogg"
C1 = "100-CC0-SFX_0/%s.ogg"
KUI = "kenney_interfaceSounds/Audio/%s.ogg"
KSF = "sci-fi_sounds/Audio/%s.ogg"
BF = "sfx_breaking_and_falling/bfh1_%s.ogg"
BANG = "25-CC0-bang-sfx/%s.ogg"


def pistol(at, body, zap):
    """The Pocket Pulser: a recorded small-bore crack, a body under it, the
    slide's clack just after, and a short falling electric tail kept well
    below the crack (owner, 2026-12-24: mechanical first, energy second)."""
    def make():
        crack = decay(onset(src("22_Pistol.wav", at, at + 0.30)), 0.055, 0.012)
        return fade(squash(mix(
            (0, 1.0 * band(crack, 180)),
            (0, 0.75 * decay(band(onset(src(BANG % body, 0, 0.5)), 60, 1800), 0.07)),
            (0, 0.45 * tone(105, 0.35, 0.045, 1.6)),
            (0.052, 0.20 * band(src(V2 % "metal_hit_02", 0, 0.09), 1500)),
            (0.006, 0.17 * decay(band(src(KSF % zap), 500, 7000), 0.08))), 1.7), 0.0005, 0.09)
    return make


def salvage():
    # The bay holds you for 2 s: bolts driven out, then parts into the tray.
    return fade(mix(
        (0.00, 0.8 * fade(src(WORK % "drill4", 1.55, 2.20), 0.02, 0.08)),
        (0.78, 0.7 * fade(src(WORK % "drill5", 0.05, 0.62), 0.02, 0.08)),
        (0.02, 0.35 * onset(src(WM % "metal_hit_01"))),
        (0.74, 0.30 * onset(src(WM % "metal_hit_03"))),
        (1.42, 0.9 * onset(src(WORK % "loud clatter", 0.1, 0.9)))), 0.005, 0.15)


def fabricate():
    # The bench at work: its motor, a carriage passing, relays ticking.
    x = band(src(WORK % "machine", 3.0, 9.4), 120, 5200)
    hum = band(noise(6.4), 90, 240) * 1.2
    for t in np.arange(0.35, 6.3, 0.8):
        i = int(t * R)
        tick = 0.35 * src(KUI % "click_004")
        x[i: i + len(tick)] += tick
    return loop(0.7 * x + hum[: len(x)], 0.4)


def station():
    # Air through ducts over a transformer's low tone. Nothing in it may
    # catch the ear: it runs for the whole session.
    n = 12.5
    air = band(noise(n), 110, 620, 1) + 0.22 * band(noise(n), 900, 2600, 1)
    t = np.arange(len(air)) / R
    air *= 1 + 0.10 * np.sin(2 * np.pi * t / 6.0)
    rumble = np.resize(loop(src(V2 % "loop_machine_01"), 0.4), len(air))
    hum = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((60, 0.05), (120, 0.035), (180, 0.012)))
    return loop(air + 0.10 * rumble + hum, 0.5)


def shuttle_idle():
    x = np.resize(loop(src("qubodup-edev.flac"), 0.2), int(6.4 * R))
    return loop(0.5 * x + 0.5 * band(noise(6.4), 60, 380, 1), 0.4)


def shuttle_engine():
    low = src(KSF % "spaceEngineLarge_002")
    fire = src(KSF % "thrusterFire_003")
    n = min(len(low), len(fire))
    # Most of an engine is under 200 Hz, where a laptop has nothing: the
    # noise above it is what those speakers play.
    return loop(0.8 * band(low[:n], 40, 3000) + 0.35 * fire[:n] + 0.9 * band(noise(n / R + 0.1)[:n], 180, 1500, 1), 0.6)


CROSS = 0.6


def whole(x, *parts):
    """Adds (Hz, gain) tones that come round exactly once the loop is folded."""
    turn = len(x) / R - CROSS
    t = np.arange(len(x)) / R
    return x + sum(a * np.sin(2 * np.pi * round(f * turn) / turn * t) for f, a in parts)


def beat(x, hz, deep):
    """A throb of `hz`, as many whole ones as the loop is long."""
    turn = len(x) / R - CROSS
    t = np.arange(len(x)) / R
    return x * (1 - deep * (0.5 + 0.5 * np.cos(2 * np.pi * round(hz * turn) / turn * t)) ** 2)


def long(path, sec, speed=1.0):
    """A looping source, laid end to end."""
    return np.resize(loop(src(path, speed=speed), 0.3), int(sec * R))


def rivet_engine():
    # Rivet Works: big slow machinery. A low turbine and the throb of pumps.
    x = 0.6 * band(long(KSF % "spaceEngineLow_002", 5, 0.8), 35, 1400) + 0.6 * band(long(KSF % "engineCircular_001", 5, 0.7), 150, 2200)
    x = beat(x + 1.5 * band(noise(5), 200, 900, 1), 7.5, 0.5)
    return loop(whole(x, (55, 0.12), (110, 0.12), (220, 0.07), (330, 0.04)), CROSS)


def switchback_engine():
    # Switchback: an open burner. Fire and rattle, and never quite even.
    fire = 0.9 * band(long(KSF % "thrusterFire_001", 5, 1.1), 160, 7000)
    low = 0.45 * band(long(KSF % "spaceEngineLarge_003", 5), 50, 1500)
    flutter = 1 + 1.6 * band(noise(5), 3, 14)
    return loop(low + (fire + 0.8 * band(noise(5), 350, 3200, 1)) * np.clip(flutter, 0.35, 1.8), CROSS)


def lumen_engine():
    # Lumen: a clean electric whine over soft air. Two of its tones nearly agree.
    x = 0.55 * band(noise(5), 700, 5200, 1) + 0.35 * band(long(KSF % "spaceEngineSmall_001", 5), 120, 2600)
    return loop(whole(x, (196, 0.20), (392, 0.16), (393.2, 0.12), (588, 0.07), (1176, 0.035)), CROSS)


def launch_of(engine, low, high, whine=0.0):
    """That maker's engine running up from `low` to full: slower and duller at first."""
    def drive():
        x = np.resize(engine(), int(3.4 * R))
        n = int(2.2 * R)
        speed = np.interp(np.arange(n) / R, (0, 1.1, 2.2), (low, 1.0, 1.12))
        x = np.interp(np.cumsum(speed), np.arange(len(x)), x)
        return band(x, 40, high) + whine * tone(620, n / R, 1.6, -0.7)
    return lambda: launch(drive())


def launch(drive=None):
    # The seal lets go, clamps drop, the drive comes up.
    if drive is None:
        drive = src("sci-fi-sfx/rocket_01.ogg")
        drive = drive + 0.4 * band(noise(3)[: len(drive)], 150, 1200, 1)
    else:
        drive = drive / np.abs(drive).max()
    return fade(mix(
        (0.00, 0.8 * onset(src(C1 % "metal_08"))),
        (0.05, 0.40 * band(src(V2 % "air_02"), 700, 9000)),
        (0.55, 0.7 * onset(src(C1 % "metal_09"))),
        (0.60, ramp(band(drive, 40), (0, 0), (0.5, 1), (2, 0.5)))), 0.002, 0.5)


def land():
    return fade(mix(
        (0.00, 1.0 * band(onset(src(KSF % "lowFrequency_explosion_001")), 30, 500)),
        (0.02, 0.8 * onset(src(C1 % "metal_12"))),
        (0.10, 0.6 * onset(src(C1 % "slam_02"))),
        (0.35, 0.35 * band(src(V2 % "air_01"), 600, 8000))), 0.002, 0.8)


def door():
    # 0.72 s, the time the leaves take: latch, air, stop.
    return fade(mix(
        (0.00, 0.8 * onset(src(C1 % "metal_03"))),
        (0.03, 0.45 * ramp(band(src(V2 % "air_02", 0, 0.75), 500, 9000), (0, 0.4), (0.15, 1), (0.6, 0.7), (0.75, 0))),
        (0.05, 0.35 * ramp(band(noise(0.65), 90, 420), (0, 0), (0.1, 1), (0.55, 1), (0.65, 0))),
        (0.66, 1.0 * onset(src(C1 % "slam_04")))), 0.002, 0.08)


def hatch():
    return fade(mix(
        (0.00, 0.7 * onset(src(C1 % "metal_06"))),
        (0.12, 0.5 * band(src(V2 % "air_01", 0, 1.6), 450, 8000)),
        (1.15, 1.0 * onset(src(C1 % "slam_02"))),
        (1.32, 0.5 * onset(src(C1 % "metal_01")))), 0.002, 0.2)


def target(a, ping):
    # Steel at 15 m: the plate, then its ring.
    return lambda: fade(mix(
        (0, 0.9 * band(onset(src(a)), 250)),
        (0, 0.35 * decay(onset(src(WORK % ping)), 0.22)),
        (0, 0.35 * tone(1240, 0.9, 0.11) + 0.2 * tone(2890, 0.9, 0.07))), 0.0005, 0.1)


def cut(path, a=0.0, b=None, lo=0.0, hi=1e9, o=0.03):
    return lambda: fade(band(onset(src(path, a, b)), lo, hi), 0.0005, o)


# ---- motors ----------------------------------------------------------------
# A loop at one speed; the client turns it faster and slower. Everything here is
# made on a circle (whole periods, noise and echoes that wrap), so the end runs
# into the start without a cross-fade.

def ring_noise(sec, lo, hi, order=2):
    """Noise that wraps, between two frequencies."""
    n = int(sec * R)
    q = np.fft.rfftfreq(n, 1 / R)
    g = 1 / np.sqrt(1 + (q / hi) ** (2 * order)) / np.sqrt(1 + (lo / np.maximum(q, 1e-3)) ** (2 * order))
    x = np.fft.irfft(g * np.exp(2j * np.pi * RNG.random(len(q))), n)
    return x / np.sqrt(np.mean(x ** 2))


def ring_filter(x, response):
    """x through an echo `response`, both on the circle."""
    h = np.zeros(len(x))
    np.add.at(h, np.arange(len(response)) % len(x), response)
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(h), len(x))


def engine(rpm, fires, body, rasp=0.25, tick=0.05, hi=1500, sec=2.4):
    """A four-stroke: `fires` is (degrees of 720, strength) for each cylinder, in
    firing order, through an exhaust that rings at `body` (Hz, decay s, gain)."""
    def make():
        turns = max(1, round(sec * rpm / 120))          # whole cycles
        n = int(turns * 120 / rpm * R)
        x = np.zeros(n)
        for k in range(turns):
            for deg, amp in fires:
                at = (k + (deg + RNG.normal(0, 1.6)) / 720) / turns * n
                i = int(at)
                a = amp * (1 + RNG.normal(0, 0.07))      # no two strokes are the same
                x[i % n] += a * (1 - at + i)
                x[(i + 1) % n] += a * (at - i)
        t = np.arange(int(0.25 * R)) / R
        pipe = sum(g * np.sin(2 * np.pi * f * t) * np.exp(-t / tau) for f, tau, g in body)
        exhaust = ring_filter(x, pipe)
        exhaust /= np.sqrt(np.mean(exhaust ** 2))
        beat = np.maximum(0, ring_filter(x, np.exp(-t / 0.012)))
        beat /= beat.max()
        breath = ring_noise(n / R, 180, 1400, 1)[:n] * (0.35 + 0.65 * beat)
        valves = ring_noise(n / R, 1800, 4200)[:n] * beat ** 2
        y = np.tanh(0.8 * exhaust) + rasp * breath + tick * valves
        q = np.fft.rfftfreq(n, 1 / R)
        return np.fft.irfft(np.fft.rfft(y) / np.sqrt(1 + (q / hi) ** 4) / np.sqrt(1 + (38 / np.maximum(q, 1e-3)) ** 4), n)
    return make


def whine(partials, wow=(3, 0.0015), air=0.10, band_=(250, 2600), sec=2.0):
    """An electric drive: tones (Hz, strength, beat in turns of the loop), a small
    waver, and the air and gears round them."""
    def make():
        n = int(sec * R)
        t = np.arange(n) / R
        u = t / sec
        bend = wow[1] * np.sin(2 * np.pi * wow[0] * u) * sec / (2 * np.pi * wow[0])
        x = np.zeros(n)
        for hz, amp, beat in partials:
            hz = round(hz * sec) / sec
            ph = 2 * np.pi * hz * (t + bend) + RNG.random() * 6.28
            x += amp * np.sin(ph) * (1 - 0.35 * (0.5 + 0.5 * np.cos(2 * np.pi * beat * u)) if beat else 1)
        x /= np.sqrt(np.mean(x ** 2))
        return x + air * ring_noise(sec, *band_, 1)
    return make


def tyres():
    # Knobbly tyres on dirt: a low rush, the lugs' flutter, grit.
    sec = 3.0
    n = int(sec * R)
    u = np.arange(n) / n
    lugs = 1 + 0.30 * np.sin(2 * np.pi * 66 * u) + 0.18 * np.sin(2 * np.pi * 7 * u + 1)
    return ring_noise(sec, 70, 420, 1) * lugs + 0.22 * ring_noise(sec, 900, 3200, 1) * (1 + 0.5 * np.sin(2 * np.pi * 5 * u))


def even(n, *amps):
    return [(720 * i / n, amps[i % len(amps)]) for i in range(n)]


# Firing: a V4's pairs, a V6 whose banks differ a little, a cross-plane V8 (one
# bank's pulses bunch up: the burble), a flat four with unequal pipes.
V4 = [(0, 1.0), (180, 0.86), (360, 1.0), (450, 0.82)]
V6 = even(6, 1.0, 0.74)
V8 = [(90 * i, a) for i, a in enumerate((1.0, 0.55, 0.55, 1.0, 0.55, 1.0, 1.0, 0.55))]
F4 = [(0, 1.0), (196, 0.72), (360, 0.96), (556, 0.70)]
PIPE = {"v4": [(92, 0.030, 1.0), (188, 0.016, 0.6), (410, 0.008, 0.28)],
        "v6": [(104, 0.024, 1.0), (236, 0.014, 0.62), (520, 0.007, 0.25)],
        "v8": [(66, 0.040, 1.0), (132, 0.022, 0.72), (300, 0.010, 0.25)],
        "f4": [(80, 0.034, 1.0), (158, 0.020, 0.75), (345, 0.009, 0.32)]}


SOUNDS = {
    # The player's own, and everyone's.
    "step.deck": dict(make=[cut(STEPS % n) for n in (6, 7, 9, 10, 11, 16)], level=-47, pitch=0.05, range=14),
    "shot.pistol": dict(make=[pistol(0.135, "shot_01", "laserSmall_001"), pistol(1.384, "shot_03", "laserSmall_002"), pistol(1.736, "shot_02", "laserSmall_001")],
                        level=-21, pitch=0.02, range=120),
    "gun.dry": dict(make=[cut(C1 % "switch_01", lo=400)], level=-33, pitch=0.03),
    "gun.mag_out": dict(make=[cut(V2 % "metal_03", lo=250)], level=-31, pitch=0.03),
    "gun.mag_in": dict(make=[cut(V2 % "metal_hit_02", lo=150)], level=-29, pitch=0.03),
    "gun.rack": dict(make=[cut(V2 % "door_05", lo=200)], level=-28, pitch=0.03),
    "gun.ammo": dict(make=[cut(V2 % "metal_05", lo=250)], level=-32),
    # The station.
    "amb.station": dict(make=[station], bus="Ambience", level=-49, loop=True, rate=22050),
    "amb.shuttle": dict(make=[shuttle_idle], bus="Ambience", level=-38, loop=True, rate=22050, range=22),
    "door.open": dict(make=[door], level=-30, range=30),
    "work.salvage": dict(make=[salvage], level=-32, range=25),
    "work.fabricate": dict(make=[fabricate], level=-32, loop=True, range=25),
    "target.hit": dict(make=[target(V2 % "metal_hit_01", "ping2"), target(WM % "metal_hit_05", "ping"), target(C1 % "metal_02", "ping2")],
                       level=-22, pitch=0.02, range=60),
    "shuttle.hatch": dict(make=[hatch], level=-28),
    "shuttle.launch": dict(make=[launch], level=-25),
    "shuttle.engine": dict(make=[shuttle_engine], level=-32, loop=True, rate=22050),
    "shuttle.land": dict(make=[land], level=-23),
    # Ground vehicles: an electric drive in each buggy, engines in the two-seaters.
    "motor.buggy": dict(make=[whine([(415, 1.0, 0), (830, 0.50, 3), (1249, 0.26, 0), (2075, 0.13, 5)])], level=-39, loop=True, range=55, rate=22050),
    "motor.rivet": dict(make=[whine([(228, 1.0, 4), (456, 0.70, 0), (684, 0.46, 5), (912, 0.24, 0), (1368, 0.15, 7)], wow=(5, 0.004), air=0.28, band_=(140, 1500))], level=-39, loop=True, range=60, rate=22050),
    "motor.lumen": dict(make=[whine([(604, 1.0, 0), (906, 0.40, 2), (1812, 0.20, 3), (3020, 0.07, 0)], wow=(2, 0.0008), air=0.05, band_=(900, 5200))], level=-41, loop=True, range=45, rate=32000),
    "motor.switchback": dict(make=[whine([(330, 1.0, 0), (337, 0.80, 0), (660, 0.40, 4), (1011, 0.34, 6), (1650, 0.16, 9)], wow=(7, 0.005), air=0.20, band_=(300, 2400))], level=-39, loop=True, range=55, rate=22050),
    "motor.lumen_heavy": dict(make=[whine([(155, 1.0, 0), (310, 0.60, 2), (465, 0.22, 0), (930, 0.15, 3)], wow=(2, 0.001), air=0.12, band_=(160, 1600))], level=-39, loop=True, range=55, rate=22050),
    "motor.v4_idle": dict(make=[engine(900, V4, PIPE["v4"], tick=0.08)], level=-41, loop=True, range=45, rate=22050),
    "motor.v4_run": dict(make=[engine(2600, V4, PIPE["v4"], rasp=0.34)], level=-36, loop=True, range=70, rate=22050),
    "motor.v6_idle": dict(make=[engine(780, V6, PIPE["v6"], tick=0.05)], level=-42, loop=True, range=45, rate=22050),
    "motor.v6_run": dict(make=[engine(2500, V6, PIPE["v6"], rasp=0.28)], level=-36, loop=True, range=70, rate=22050),
    "motor.v8_idle": dict(make=[engine(650, V8, PIPE["v8"], tick=0.04, hi=1100)], level=-40, loop=True, range=50, rate=22050),
    "motor.v8_run": dict(make=[engine(1900, V8, PIPE["v8"], rasp=0.24, hi=1200)], level=-35, loop=True, range=75, rate=22050),
    "motor.f4_idle": dict(make=[engine(820, F4, PIPE["f4"], tick=0.10)], level=-41, loop=True, range=45, rate=22050),
    "motor.f4_run": dict(make=[engine(2300, F4, PIPE["f4"], rasp=0.40)], level=-36, loop=True, range=70, rate=22050),
    "motor.tyres": dict(make=[tyres], level=-42, loop=True, range=40, rate=22050),
    # Each maker's own engines; the plain names are the default shuttle's.
    "shuttle.engine.rivet": dict(make=[rivet_engine], level=-32, loop=True, rate=22050),
    "shuttle.engine.switchback": dict(make=[switchback_engine], level=-32, loop=True, rate=22050),
    "shuttle.engine.lumen": dict(make=[lumen_engine], level=-33, loop=True, rate=22050),
    "shuttle.launch.rivet": dict(make=[launch_of(rivet_engine, 0.45, 2500)], level=-25),
    "shuttle.launch.switchback": dict(make=[launch_of(switchback_engine, 0.7, 9000)], level=-25),
    "shuttle.launch.lumen": dict(make=[launch_of(lumen_engine, 0.35, 9000, 0.25)], level=-26),
    # Interface.
    "ui.click": dict(make=[cut(KUI % "select_002", o=0.005)], bus="Interface", level=-38, pitch=0.02),
    "ui.open": dict(make=[cut(KUI % "toggle_001", o=0.01)], bus="Interface", level=-39),
    "ui.close": dict(make=[cut(KUI % "back_004", o=0.01)], bus="Interface", level=-39),
    "ui.error": dict(make=[cut(KUI % "error_008", o=0.02)], bus="Interface", level=-34),
    "ui.notify": dict(make=[chime((0, 587.3))], bus="Interface", level=-37),
    "ui.objective": dict(make=[chime((0, 392.0), (0.10, 587.3))], bus="Interface", level=-34),
    "ui.complete": dict(make=[chime((0, 392.0), (0.11, 587.3), (0.22, 784.0), (0.22, 493.9))], bus="Interface", level=-31),
}


# ---- loudness and writing --------------------------------------------------

def kweight(x):
    """BS.1770's two filters, from their 48 kHz coefficients, as gains on the spectrum."""
    n = 2 * len(x)
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(n, 1 / R) / 48000)
    h1 = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z**2) / (1 - 1.69065929318241 * z + 0.73248077421585 * z**2)
    h2 = (1 - 2 * z + z**2) / (1 - 1.99004745483398 * z + 0.99007225036621 * z**2)
    return np.fft.irfft(np.fft.rfft(x, n) * h1 * h2, n)[: len(x)]


def loudness(x):
    """LUFS of the loudest 200 ms; a shorter sound counts as short."""
    w = int(0.2 * R)
    p = np.concatenate([np.zeros(w), kweight(x) ** 2, np.zeros(w)])
    c = np.concatenate([[0], np.cumsum(p)])
    return -0.691 + 10 * np.log10((c[w:] - c[:-w]).max() / w + 1e-12)


def main():
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "sfx.json")
    old = {}
    if only and os.path.exists(path):
        old = {s["name"]: s for s in json.load(open(path))["sounds"]}
    rows = []
    for name, r in SOUNDS.items():
        if only and not any(name.startswith(o) for o in only):
            if name in old:
                rows.append(old[name])
            continue
        used.clear()
        RNG.bit_generator.state = np.random.default_rng(7).bit_generator.state
        rate, files, loud = r.get("rate", R), [], []
        for i, make in enumerate(r["make"]):
            x = make()
            x = x - x.mean()
            x *= 0.891 / np.abs(x).max()          # -1 dBFS
            loud.append(loudness(x))
            f = name.replace(".", "_") + (f"_{i + 1}" if len(r["make"]) > 1 else "") + ".wav"
            files.append((f, x))
        # Variants play at one db, so they are brought to the quietest one.
        ref = min(loud)
        for (f, x), l in zip(files, loud):
            y = resample(x * 10 ** ((ref - l) / 20), R, rate)
            with wave.open(os.path.join(OUT, f), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
                w.writeframes(np.clip(np.round(y * 32767), -32768, 32767).astype("<i2").tobytes())
        row = dict(name=name, files=[f for f, _ in files], bus=r.get("bus", "Effects"),
                   db=round(r["level"] - ref, 1), level=r["level"])
        for k in ("pitch", "range", "loop"):
            if r.get(k):
                row[k] = r[k]
        row["sources"] = sorted(used)
        rows.append(row)
        print(f"sfx {name:16s} {len(files)} x {len(files[0][1]) / R:5.2f}s  file {ref:6.1f} LUFS  db {row['db']:6.1f}  -> {r['level']}")
    with open(path, "w") as f:
        f.write('{"version": 1, "sounds": [\n' + ",\n".join("  " + json.dumps(s) for s in rows) + "\n]}\n")
    print(f"sfx: {len(rows)} sounds, {sum(os.path.getsize(p) for p in glob.glob(OUT + '/*.wav')) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
