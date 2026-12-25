package defs

import "math"

// The landing fields of the faction bases (docs/HAVEN.md). As in fitHavenPort,
// the solids come from the props, in metres after import: +X is the mirrored
// Blender X, +Z its +Y. A deck is made of treads: their top is what one stands
// on, and none is longer than 4 m, because seatTreads looks 3 m around.
func fitBaseField(z Zone) Zone {
	for _, p := range z.Props {
		s, c := math.Sincos(p.Yaw * math.Pi / 180)
		solid := func(kind string, x, y, d, w, h, l, turn float64) {
			z.Colliders = append(z.Colliders, ZoneCollider{Kind: kind, Yaw: p.Yaw + turn,
				Pos:  [3]float64{p.Pos[0] + x*c + d*s, p.Pos[1] + y, p.Pos[2] + d*c - x*s},
				Half: [3]float64{w / 2, h / 2, l / 2}})
		}
		box := func(x, y, d, w, h, l float64) { solid("box", x, y, d, w, h, l, 0) }
		// A floor over x0..x1 and d0..d1, its top at the height of the prop.
		floor := func(x0, x1, d0, d1 float64) {
			nx, nd := math.Ceil((x1-x0)/4), math.Ceil((d1-d0)/4)
			w, l := (x1-x0)/nx, (d1-d0)/nd
			for i := 0.; i < nx; i++ {
				for j := 0.; j < nd; j++ {
					solid("tread", x0+w*(i+.5), -.3, d0+l*(j+.5), w, .6, l, 0)
				}
			}
		}
		switch p.Asset {
		case "haven.breakwater.landing":
			// An octagon of ten plates across, three cut off each corner.
			const t = 2.92
			floor(-2*t, 2*t, -5*t, 5*t)
			for _, k := range []float64{-1, 1} {
				floor(math.Min(2*t*k, 5*t*k), math.Max(2*t*k, 5*t*k), -2*t, 2*t)
				for _, m := range []float64{-1, 1} {
					for _, q := range [][2]float64{{2.5, 2.5}, {3.5, 2.5}, {2.5, 3.5}} {
						solid("tread", q[0]*t*k, -.3, q[1]*t*m, t, .6, t, 0)
					}
					// The cut corner itself.
					for i := -1.5; i < 2; i++ {
						const side, deep = 3 * t * math.Sqrt2, t * math.Sqrt2 / 2
						off := 3.5*t*math.Sqrt2 - deep/2
						a, b := off/math.Sqrt2, i*side/4/math.Sqrt2
						solid("tread", k*(a+b), -.3, m*(a-b), side/4, .6, deep, 45*k*m)
					}
				}
				// Nobody swims under it.
				box(4.8*t*k, -1.5, 0, .5, 1.8, 4*t)
				box(0, -1.5, 4.8*t*k, 4*t, 1.8, .5)
			}
		case "haven.breakwater.forecourt":
			floor(-9.95, 9.95, -3.2, 3.2)
			box(0, -1.5, 0, 19.4, 1.8, 6)
		case "haven.breakwater.parapet":
			box(0, .55, .2, 6.24, 1.7, .84)
		case "haven.breakwater.causeway":
			floor(-1.95, 1.95, -3, 3)
			for _, k := range []float64{-1, 1} {
				box(1.95*k, .3, 0, .24, 1.7, 6)
				box(1.35*k, -1.6, 0, .7, 1.6, .7)
			}
		case "haven.breakwater.rise":
			for i := 0.; i < 24; i++ {
				solid("tread", 0, -2.4+.1*(i+.5)-.1, -5.75+.5*i, 3.9, .2, .5, 0)
			}
			for _, k := range []float64{-1, 1} {
				for i := 0.; i < 6; i++ {
					box(1.95*k, -2.2+.4*i+.3, -5+2*i, .24, 1.9, 2)
				}
				box(2.55*k, -1.6, -5.72, 1, 1.6, .8)
				box(1.35*k, -1.6, 4.2, .7, 1.2, .7)
			}
		case "haven.breakwater.seagate":
			for _, k := range []float64{-1, 1} {
				box(2.98*k, 2.1, 0, 1.74, 4.4, 2.04)
				box(2.1*k, 2, 0, .2, 4, 1)
			}
			box(0, 4.6, 0, 8.1, 1.4, 2.2)
		case "haven.breakwater.refuge":
			box(0, 1.35, -1.5, 7.2, 2.8, .4)
			for _, k := range []float64{-1, 1} {
				box(3.42*k, 1.35, 0, .54, 2.8, 3)
				box(1.12*k, 1.35, 1.62, .1, 2.7, .16)
			}
			box(-2.18, 1.95, 1.62, 2.1, 1.5, .16)
			box(0, .5, -1.05, 6.4, 1.1, .7)
			box(0, 3.1, 0, 7.6, .8, 3.9)
		case "haven.breakwater.departures":
			for _, k := range []float64{-1, 1} {
				box(1.6*k, 1.75, 0, .5, 3.7, .7)
			}
			box(0, 2.9, 0, 4.2, 1.6, .74)
		case "haven.breakwater.towerboard":
			box(0, 4.65, 3.36, 4, 2.1, 1.1)
		case "haven.breakwater.rescue":
			box(0, 1.2, -.35, 4.8, 2.5, .6)
			box(0, .4, .42, 3.6, .8, .9)
		case "haven.breakwater.beacon":
			box(0, 1.6, 0, .62, 3.3, .62)
		case "haven.breakwater.breaker":
			box(0, .9, 0, 12, 2, 2)
		case "haven.kiln.sawshed":
			box(0, 1.4, -1.6, 7.4, 2.8, .3)
			box(-2.5, .7, -.85, 1.2, 1.4, 1.1) // the stove
			box(1.2, .55, -1.05, 4.6, 1.1, .7)
			for _, x := range []float64{-3.6, -1.2, 1.2, 3.6} {
				box(x, 1.4, 1.5, .24, 2.8, .24)
			}
			box(0, 3.3, 0, 7.5, 1.1, 3.9)
		case "haven.kiln.crane":
			for _, k := range []float64{-1, 1} {
				box(4.1*k, .45, 0, .56, .9, 4)
				box(4.1*k, 1.25, 1.5, .56, 1.5, .5)
				box(4.1*k, 2.9, 0, .4, 4.9, 2)
			}
			box(0, 5.7, 0, 9.4, 1.4, 1.4)
		case "haven.kiln.gateboard":
			box(-1.4, 5.7, 0, 5.8, 2.6, 3)
		case "haven.kiln.plates":
			box(0, .5, 0, 1.9, 1.1, 2.75)
		case "haven.kiln.orebins":
			box(0, .9, 0, 6.3, 1.9, 2.6)
		case "haven.kiln.slagpot":
			box(0, .8, 0, 3.3, 1.65, 2.6)
		case "haven.kiln.buttress":
			box(0, 1.6, .2, 1.2, 3.4, 1.3)
		}
	}
	return z
}
