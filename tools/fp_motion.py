#!/usr/bin/env python3
"""fp_motion.py <motion.csv> [--max-gap 0.02] [--max-pop 8]

Reads the rig's `-uiMotion` record and prints, per phase, what a still frame
cannot show (ROADMAP Phase 27):

  gapR/gapL  worst distance (cm) from a hand to where HandIk sent it: its
             socket on the weapon, or (Phase 27 task 4) its point on a curve
             -- the reload's travelling left hand, a fist's target -- so no
             phase is exempt; -1 (printed "-") for a hand with no target
             (a one-hander's free left hand)
  step       worst frame-to-frame move of the sight, the bore and each hand,
             as a speed (cm/s, deg/s): a pop is one frame far above the rest
  pop        the worst step over the median of itself and its two
             neighbours: ~1-3 is smooth motion (a planned 0.18 s aim-in
             included), 10+ is one frame far above its neighbours, a jump

With the view columns (vpitch, vyaw: degrees from the routine's start,
Phase 28) it also reports the recoil burst: `burst` (aimed, trigger held for
ten shots) then `recover` (1 s still after the last shot):

  climb      the view's rise over the burst (peak pitch - pitch at its start)
  frame step the largest single-frame view turn, deg (pitch and yaw
             together), while firing (the kicks) and while settling
  recovered  how much of the climb was given back by the end of `recover`
  drift      the yaw at the peak, deg (+ right)

Task 4 columns, by header name when present: `short` (HandIk.Short, m: an
arm beyond its reach, + = short) printed as the phase's worst, in cm.
Framing pass (2026-12-19): `wristR`, `wristL` (HandIk.WristBend, deg; -1
unknown) printed as the phase's worst bend per hand (`wR`, `wL`);
--max-wrist <deg> fails a phase past it (default: report only).
Pose anatomy pass (2026-12-19): `flexR devR rollR flexL devL rollL`
(HandIk.Anatomy, deg: wrist flex + toward the palm, deviation + toward the
thumb, forearm roll + palm up from thumb-up) printed per phase as each
hand's worst `|roll|`, worst flex and worst deviation by sign (`ulnar`
negative, `radial` positive). --anat fails a phase past the human limits
(roll 85 hard, flex 40, ulnar 30, radial 15; HandIk.RollHard etc.) outside
`reload` and the swing phases, where only --anat-swing (default: roll 85,
flex 60, ulnar 40, radial 25) applies.
Columns are read by header name, so new ones may only be appended.

Exit 1 when --max-gap (m) or --max-pop is exceeded. Stdlib only.
"""
import csv, math, statistics, sys

def main():
    args = sys.argv[1:]
    if not args: sys.exit(__doc__)
    opt = {"--max-gap": None, "--max-pop": None, "--max-wrist": None}
    anat = "--anat" in args
    path = args[0]
    for i, a in enumerate(args):
        if a in opt: opt[a] = float(args[i + 1])
    rows = list(csv.DictReader(open(path)))
    phases = []
    for r in rows:
        if not phases or phases[-1][0] != r["phase"]: phases.append((r["phase"], []))
        phases[-1][1].append({k: (v if k == "phase" else float(v)) for k, v in r.items()})
    bad = []
    has_short = rows and "short" in rows[0]
    has_wrist = rows and "wristR" in rows[0]
    has_anat = rows and "rollR" in rows[0]
    anat_rows = []
    print(f"{'phase':14} {'fps':>4} {'gapR':>6} {'gapL':>6} | {'sight cm/s':>10} {'pop':>5} | {'bore deg/s':>10} {'pop':>5} | {'handR cm/s':>10} {'pop':>5} | {'handL cm/s':>10} {'pop':>5}" + (f" | {'short':>6}" if has_short else "") + (f" | {'wR':>4} {'wL':>4}" if has_wrist else ""))
    for name, fr in phases:
        if len(fr) < 4: continue
        dts = [b["t"] - a["t"] for a, b in zip(fr, fr[1:]) if b["t"] > a["t"]]
        fps = 1 / statistics.median(dts)
        def speeds(keys, angular=False):
            out = []
            for a, b in zip(fr, fr[1:]):
                dt = b["t"] - a["t"]
                if dt <= 0: continue
                va, vb = [a[k] for k in keys], [b[k] for k in keys]
                if angular:
                    # Normalised: the csv's 4 decimals leave a still bore a
                    # hair off unit length, which read as ~8 deg/s at rest.
                    na, nb = math.hypot(*va), math.hypot(*vb)
                    # No bore (empty hands: zeros): no turn to measure.
                    if na < 1e-6 or nb < 1e-6: out.append(0.0); continue
                    dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(va, vb)) / (na * nb)))
                    out.append(math.degrees(math.acos(dot)) / dt)
                else:
                    out.append(100 * math.dist(va, vb) / dt)
            return out
        def peak_pop(v):
            # Each step against the median of itself and its neighbours: an
            # eased move rises and falls over several frames, a pop is one
            # frame alone (a whole-phase median called any aim-in a pop).
            # The 1.0 floor (cm/s or deg/s) keeps a still stretch from
            # dividing by nothing.
            pops = [v[i] / max(statistics.median(v[max(0, i - 1):i + 2]), 1.0) for i in range(len(v))]
            return max(v), max(pops)
        gr = max(f["gapR"] for f in fr); gl = max(f["gapL"] for f in fr)
        s, sp = peak_pop(speeds(("sx", "sy", "sz")))
        b, bp = peak_pop(speeds(("bx", "by", "bz"), angular=True))
        r, rp = peak_pop(speeds(("hrx", "hry", "hrz")))
        h, hp = peak_pop(speeds(("hlx", "hly", "hlz")))
        def cm(g): return f"{g*100:6.1f}" if g >= 0 else f"{'-':>6}"
        tail = f" | {max(f['short'] for f in fr)*100:6.1f}" if has_short else ""
        if has_wrist:
            wr, wl = max(f["wristR"] for f in fr), max(f["wristL"] for f in fr)
            tail += f" | {wr:4.0f} {wl:4.0f}"
            if opt["--max-wrist"] is not None and max(wr, wl) > opt["--max-wrist"]: bad.append(f"{name}: wrist {max(wr, wl):.0f} deg")
        if has_anat:
            for side in ("R", "L"):
                fl = [f["flex" + side] for f in fr]; dv = [f["dev" + side] for f in fr]; rl = [f["roll" + side] for f in fr]
                worst = tuple(round(x) for x in (max(abs(x) for x in rl), max(fl), min(fl), min(dv), max(dv)))   # whole degrees: judged as printed
                anat_rows.append((name, side, worst))
                swingy = name.startswith(("swing", "reload", "sprintswing", "spin"))
                lim = (85, 60, -60, -40, 25) if swingy else (85, 40, -40, -30, 15)
                if anat and (worst[0] > lim[0] or worst[1] > lim[1] or worst[2] < lim[2] or worst[3] < lim[3] or worst[4] > lim[4]):
                    bad.append(f"{name}: {side} roll {worst[0]:.0f} flex {worst[2]:.0f}..{worst[1]:.0f} dev {worst[3]:.0f}..{worst[4]:.0f} past {lim}")
        print(f"{name:14} {fps:4.0f} {cm(gr)} {cm(gl)} | {s:10.1f} {sp:5.1f} | {b:10.1f} {bp:5.1f} | {r:10.1f} {rp:5.1f} | {h:10.1f} {hp:5.1f}" + tail)
        if opt["--max-gap"] is not None and max(gr, gl) > opt["--max-gap"]: bad.append(f"{name}: hand {max(gr, gl)*100:.1f} cm off its target")
        if opt["--max-pop"] is not None and max(sp, bp, rp, hp) > opt["--max-pop"]: bad.append(f"{name}: pop {max(sp, bp, rp, hp):.1f}")
    if anat_rows:
        print(f"{'phase':14} side | {'|roll|':>6} {'flex':>11} {'dev (ulnar..radial)':>20}")
        for name, side, (r_, fmax, fmin, dmin, dmax) in anat_rows:
            print(f"{name:14} {side:>4} | {r_:6.0f} {fmin:5.0f}..{fmax:<5.0f} {dmin:9.0f}..{dmax:<9.0f}")
    burst = [f for n, fr in phases if n == "burst" for f in fr]
    rest = [f for n, fr in phases if n == "recover" for f in fr]
    if burst and "vpitch" in burst[0]:
        # The frame before the burst is its baseline: the first shot's kick
        # can land inside the burst's first frame.
        i0 = rows.index(next(r for r in rows if r["phase"] == "burst"))
        base = {k: float(rows[max(0, i0 - 1)][k]) for k in ("vpitch", "vyaw")}
        seq = burst + rest
        peak = max(seq, key=lambda f: f["vpitch"])
        climb = peak["vpitch"] - base["vpitch"]
        def turns(fr):
            return [math.hypot(b["vpitch"] - a["vpitch"], b["vyaw"] - a["vyaw"]) for a, b in zip(fr, fr[1:])]
        kick = turns([base] + burst)   # the shots' frames, from the one before
        back = turns(burst[-1:] + rest)                 # the settle's frames
        end = (rest or burst)[-1]
        rec = (peak["vpitch"] - end["vpitch"]) / climb if climb > 1e-6 else 0.0
        print(f"burst: climb {climb:.2f} deg, max frame step {max(kick or [0]):.3f} deg while firing, "
              f"{max(back or [0]):.3f} deg settling; recovered {100 * rec:.0f}% after {(end['t'] - burst[-1]['t']):.2f} s, "
              f"drift {peak['vyaw'] - base['vyaw']:+.2f} deg")
    if bad:
        print("fp_motion: FAIL\n  " + "\n  ".join(bad)); sys.exit(1)
    if any(v is not None for v in opt.values()): print("fp_motion: within limits")

if __name__ == "__main__":
    main()
