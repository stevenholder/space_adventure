package defs

import "math"

// The relay grid already uses the planet's tangent frame (+X east, +Z north).
// Keep entrances, collision, work stops and walking routes in that frame.
func fitHavenPort(z Zone) Zone {
	for i := range z.Entities {
		e := &z.Entities[i]
		// Stationary service terminals use the full width of the prop, even
		// when the NPC body at its centre would only block a narrow strip.
		var half [3]float64
		switch e.Def {
		case "npc.workbench":
			half = [3]float64{1, .475, .5}
		case "npc.forge":
			half = [3]float64{.9, .75, .6}
		case "npc.bank":
			half = [3]float64{.75, .375, .4}
		default:
			continue
		}
		pos := e.Pos
		pos[1] += half[1]
		z.Colliders = append(z.Colliders, ZoneCollider{Kind: "box", Pos: pos, Half: half, Yaw: e.Yaw})
	}
	for i := range z.Props {
		p := &z.Props[i]
		// Bounds in Godot metres after import (+Z faces the customer).
		// Separate components leave the pedestrian paths empty.
		box := func(x, y, d, w, h, l float64) {
			s, c := math.Sincos(p.Yaw * math.Pi / 180)
			z.Colliders = append(z.Colliders, ZoneCollider{Kind: "box", Yaw: p.Yaw,
				Pos:  [3]float64{p.Pos[0] + x*c + d*s, p.Pos[1] + y, p.Pos[2] + d*c - x*s},
				Half: [3]float64{w / 2, h / 2, l / 2}})
		}
		switch p.Asset {
		case "struct.mast.colony":
			box(0, 1.55, 0, 1.1, 3.1, 1.1)
		case "haven.port":
			for _, k := range []float64{-1, 1} {
				box(3.45*k, 1.9, 0, .77, 3.8, 1.18)
				box(3.45*k, .45, 0, 1.03, .94, 1.38)
			}
			box(0, 4.21, 0, 7.72, 1.31, 1.08)
		case "haven.reclaim.trestle":
			for _, side := range []float64{-1, 1} {
				box(1.45*side, 1, 0, 1, 2.4, 1.2)
			}
		case "haven.reclaim.stock":
			box(0, .53, 0, 2.92, 1.17, 1.4)
		case "haven.reclaim.hopper":
			box(0, .7, 0, 3, 1.5, 2.8)
		case "haven.reclaim.lockups":
			box(0, 1.8, 0, 4.8, 3.7, 2.07)
		case "haven.reclaim.hull":
			box(0, 1.6, 0, 5.65, 3.3, 3.25)
		case "haven.reclaim.fence":
			box(0, .9, 0, 6.1, 2, .15)
		case "haven.port.residence":
			for _, side := range []float64{-1, 1} {
				box(side*3.4, 1.45, 0, .36, 3, 7.1)
				box(side*2.44, 1.11, 0, 1.49, 2.22, 6.18)
				for _, end := range []float64{-1, 1} {
					box(side*2.32, 1.29, end*3.47, 2.42, 2.6, .48)
				}
			}
			box(0, 3.17, 0, 7.17, .7, 7.17)
		case "haven.market":
			for _, k := range []float64{-1, 1} {
				box(k*1.47, .6, .21, 1.95, 1.22, 1.26)
				box(k*1.47, .35, -.91, 1, .7, .8)
				for _, d := range []float64{-1.36, 1.24} {
					box(k*2.46, 1.45, d, .16, 3, .16)
				}
			}
			box(0, 3.16, 0, 5.35, .42, 3.32)
		case "haven.shop":
			for _, k := range []float64{-1, 1} {
				for _, d := range []float64{-1.64, 1.72} {
					box(k*2.89, 1.74, d, .61, 3.56, .73)
				}
				box(k*2.14, .36, -.72, .99, .73, .8)
			}
			box(2, .85, .76, 1.1, 1.73, 1.5)
			box(-2, .72, 1, .79, 1.45, .64)
			box(0, 3.82, 0, 6.53, .78, 4.24)
		case "haven.breakwater.crown":
			// The roof of the watch room. Without it a jump off the stairwell
			// rail clears the windows. The rest is in watchtower.go.
			for i := 0; i < 4; i++ {
				z.Colliders = append(z.Colliders, ZoneCollider{Kind: "box", Yaw: p.Yaw + float64(i)*45,
					Pos:  [3]float64{p.Pos[0], p.Pos[1] + 3.5, p.Pos[2]},
					Half: [3]float64{5.95, .4, 2.47}})
			}
		case "haven.breakwater.console":
			box(0, 1.04, 0, 2.66, 2.08, .9) // too high to jump on from the floor
		case "haven.cargo":
			box(0, .56, 0, 3.4, 1.15, 1.42)
			box(-.81, 1.64, 0, 1.56, 1.1, 1.28)
		case "haven.departures":
			for _, k := range []float64{-1, 1} {
				box(1.72*k, 2.1, 0, .5, 4.4, .74)
			}
			box(0, 3.4, 0, 4.5, 2, .5)
		case "haven.field.shelter":
			box(0, 1.25, -1.3, 6.56, 2.7, .3)
			for _, k := range []float64{-1, 1} {
				box(3.2*k, 1.4, 1.1, .4, 3, .4)
				box(1.55*k, .45, -.85, 2.7, 1, .6)
			}
			box(3.2, .4, -.1, .2, .9, 2.4)
			box(-2.86, .4, .55, .46, 1, .46)
			box(0, 3.05, 0, 7.1, .4, 3.7)
		case "haven.field.portal":
			for _, k := range []float64{-1, 1} {
				box(3.05*k, 2.5, 0, .72, 5.2, .9)
			}
			box(0, 5.25, 0, 6.9, 1.3, .65)
		case "haven.field.lamp":
			box(0, .2, 0, .74, .6, .74)
			box(0, 2.7, 0, .24, 5.2, .24)
		case "haven.field.light":
			box(0, .45, 0, .34, 1, .34)
		case "haven.field.freight.red", "haven.field.freight.sand", "haven.field.freight.navy":
			box(0, .85, 0, 3.45, 1.7, 1.75)
		case "haven.field.rack":
			box(0, 1.45, 0, 5.2, 3, 1.24)
		case "haven.field.carrier":
			for _, k := range []float64{-1, 1} {
				box(2.75*k, .55, 0, .64, 1.3, 4.7)
				for _, d := range []float64{-1.5, 1.5} {
					box(2.75*k, 3.1, d, .4, 4.2, .44)
				}
			}
			box(0, 5.45, 0, 5.9, .9, 4.2)
		case "haven.field.service":
			box(0, .9, 0, 2.5, 1.9, 1.1)
		case "haven.field.windsock":
			box(0, .1, 0, .7, .5, .7)
			box(0, 2.8, 0, .16, 5.6, .16)
		case "haven.cart":
			box(.06, .51, 0, 1.89, 1.03, .86)
		case "haven.build", "haven.quarry", "haven.salvage", "haven.causeway",
			"haven.gate.field", "haven.gate.shuttle", "haven.gate.cargo":
			// Slide pockets overlap the ends of the 4 m wall opening.
			for _, k := range []float64{-1, 1} {
				box(k*2.22, 1.78, 0, 1.68, 3.76, 2.12)
				box(k*3.3, 1.44, 0, .54, 3.02, 1.38)
			}
			box(0, 3.48, 0, 6.34, 1.44, 1.92)
		}
	}
	return z
}
