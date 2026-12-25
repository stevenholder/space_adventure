package defs

import "math"

// Match art/tools/bpy/breakwater.py. The door is on the tower's own +X side,
// which a yaw of 180 turns to the west. The spiral begins there, rises toward
// the north and opens into the north half of the gallery.
func fitWatchtower(z Zone) Zone {
	for _, p := range z.Props {
		if p.Asset != "haven.breakwater.watch" {
			continue
		}
		facing := (p.Yaw - 180) * math.Pi / 180
		const turn = 2 * math.Pi / 32
		const top = 96 * .16
		panel := func(kind string, a, r, h, depth, height, width float64) {
			a += facing
			z.Colliders = append(z.Colliders, ZoneCollider{
				Kind: kind, Yaw: a * 180 / math.Pi,
				Pos:  [3]float64{p.Pos[0] - r*math.Cos(a), h, p.Pos[2] + r*math.Sin(a)},
				Half: [3]float64{depth / 2, height / 2, width / 2},
			})
		}
		for i := 0; i < 16; i++ {
			a := float64(2*i+1) * turn
			base := 0.
			if i == 0 || i == 15 {
				base = 2.95
			}
			panel("box", a, 3.18, (base+top)/2, .25, top-base, 1.32)
			panel("box", a, 5.59, top+1.6, .22, 3.3, 2.3)
			if i >= 8 {
				for _, r := range []float64{1.16, 3.08} {
					panel("box", a, r, top+.54, .09, 1.07, r*.41)
				}
			}
		}
		panel("box", math.Pi, 2.1, top+.54, 1.94, 1.07, .09)
		for i := 0; i < 4; i++ {
			panel("box", float64(i)*math.Pi/4, 0, top/2, 2.2, top, .94)
		}
		for i := 0; i < 96; i++ {
			a := (float64(i) + .5) * turn
			panel("tread", a, 2.1, .16*float64(i+1)-.0675, 2.12, .135, .63)
		}
		for i := 0; i < 32; i++ {
			a := (float64(i) + .5) * turn
			inner := 0.
			if i >= 16 {
				inner = 3.06
			}
			panel("tread", a, (5.71+inner)/2, top-.09, 5.71-inner, .18, 1.13)
		}
		panel("tread", 0, 0, top-.08, 2.1, .16, 2.1)
		// The roof, haven.breakwater.crown. Without it a jump off the stairwell
		// rail clears the windows.
		for i := 0; i < 4; i++ {
			panel("box", float64(i)*math.Pi/4, 0, top+3.5, 11.9, .8, 4.94)
		}
	}
	return z
}
