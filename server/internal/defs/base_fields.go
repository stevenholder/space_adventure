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
		// A floor over x0..x1 and d0..d1, its top at the height of the prop. The
		// treads overlap by a hair: one who runs along a seam falls through it.
		floor := func(x0, x1, d0, d1 float64) {
			nx, nd := math.Ceil((x1-x0)/4), math.Ceil((d1-d0)/4)
			w, l := (x1-x0)/nx, (d1-d0)/nd
			for i := 0.; i < nx; i++ {
				for j := 0.; j < nd; j++ {
					solid("tread", x0+w*(i+.5), -.3, d0+l*(j+.5), w+.02, .6, l+.02, 0)
				}
			}
		}
		// n pieces of a ring from r to q, all round.
		ring := func(kind string, n, r, q, y, h float64) {
			for i := 0.; i < n; i++ {
				a := 2 * math.Pi * i / n
				solid(kind, (r+q)/2*math.Sin(a), y, (r+q)/2*math.Cos(a), 2*q*math.Tan(math.Pi/n)+.02, h, q-r, 360*i/n)
			}
		}
		const t = 2.92 // a deck plate of Breakwater's
		switch p.Asset {
		case "haven.field.kiosk": // as at Haven Port
			box(0, 1.35, 0, 2, 2.7, .8)
		case "haven.breakwater.landing":
			// An octagon of ten plates across, three cut off each corner.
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
		case "haven.breakwater.liftdeck":
			// Seven of those plates by five, a plate and a half cut off each
			// corner, the lift 2.2 m out of the middle; a plate more is the link.
			const y0, y1, cut = -3.5*t - 2.2, 3.5*t - 2.2, 1.5 * t
			floor(-2.5*t, 2.5*t, y0+cut, y1-cut)
			floor(-t, t, y0-t, y0+cut)
			floor(-t, t, y1-cut, y1)
			for _, k := range []float64{-1, 1} {
				for _, m := range []float64{-1, 1} { // the corners, along the slanted edge
					for _, i := range []float64{-.5, .5} {
						const deep = cut * math.Sqrt2 / 2
						off, b := (2.5*t - cut/2 - deep/2/math.Sqrt2), i*cut/2
						solid("tread", k*(off+b), -.3, -2.2+m*(off+t-b), cut/math.Sqrt2, .6, deep, 45*k*m)
					}
				}
				box(2.3*t*k, -1.5, -2.2, .5, 1.8, 4*t) // nobody gets under it
			}
			box(0, -1.5, y1-.6, 2*t, 1.8, .5)
			box(0, -1.5, y0-t/2, 1.8*t, 1.8, .9*t)
		case "haven.breakwater.liftwell":
			box(0, -1.5, 0, 9.9, 1.8, 10.9)
		case "haven.breakwater.parapet_short":
			box(0, .55, .2, 3.08, 1.7, .84)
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
			box(0, 4.4, 1.72, 6.5, 1.9, 1) // the board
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
		case "haven.canopy.landing":
			floor(-3.6, 3.6, -3.6, 3.6)
			ring("tread", 12, 3.4, 7.1, -.3, .6)
			ring("tread", 18, 7, 11, -.3, .6)
			ring("tread", 24, 10.9, 14.6, -.3, .6)
		case "haven.canopy.screens":
			ring("box", 24, 13.9, 14.3, -1.3, 1.6)
		case "haven.canopy.planter":
			box(0, .3, -.08, 3.9, 1.7, .92) // down past the deck's edge, so that no jump gets under it
		case "haven.canopy.liftdeck":
			floor(-3, 3, -3, 3)
			ring("tread", 14, 2.8, 6, -.3, .6)
			ring("tread", 14, 5.9, 9, -.3, .6)
			solid("tread", 0, -.3, -10, 3.5, .6, 2.4, 0)
			for _, k := range []float64{-1, 1} {
				box(1.78*k, .4, -9.95, .16, 1.4, 2.2)
			}
		case "haven.canopy.liftwell":
			ring("box", 14, 6.4, 6.95, -1.3, 1.6)
		case "haven.canopy.tub":
			box(0, .3, -.08, 4, 1.7, .92)
		case "haven.canopy.railing":
			box(0, .3, -.4, 3.9, 1.7, .28)
		case "haven.canopy.gangway":
			floor(-1.75, 1.75, -4.75, 4.75)
			for _, k := range []float64{-1, 1} {
				box(1.74*k, .4, -3.48, .16, 1.4, 2.55)
				box(1.74*k, .4, 3.43, .16, 1.4, 2.65)
				for _, d := range []float64{-3.6, 3.6} {
					box(1.35*k, -1.4, d, .5, 1.6, .5)
				}
			}
		case "haven.canopy.lobe":
			floor(-1.75, 1.75, -1.75, 1.75)
			ring("tread", 8, 1.7, 4.4, -.3, .6)
			ring("box", 5, 2.9, 3.5, -1.4, 1.6)
			for i := -7.; i <= 7; i++ { // the rail, open 60 degrees towards the gangway
				a := i * math.Pi / 9
				solid("box", 4.3*math.Sin(a), .4, 4.3*math.Cos(a), 1.55, 1.4, .16, 20*i)
			}
		case "haven.canopy.seedhouse":
			for a := 80.; a <= 280; a += 40 {
				sn, cs := math.Sincos(a * math.Pi / 180)
				solid("box", 2.9*sn, 1.3, 2.9*cs, 2.1, 2.6, .5, a)
				solid("box", 2.3*sn, .25, 2.3*cs, 1.6, .5, .7, a)
			}
			box(0, 3.3, 0, 3.4, .8, 3.4)
		case "haven.canopy.moonboard":
			box(0, 4.5, 0, 5.1, 1.7, 1.2)
		case "haven.canopy.pod":
			box(0, .7, 0, 1, 1.5, 1)
		}
	}
	return z
}
