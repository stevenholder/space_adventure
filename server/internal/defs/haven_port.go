package defs

import "math"

// The relay plan is drawn on the dock grid, +Z towards the shuttle.
// Turn the whole plan to the existing (-6,12) approach, including the
// kit walls, service NPCs and their interaction points. Never offset the
// artwork independently of the authoritative footprint.
func fitHavenPort(z Zone) Zone {
	angle := math.Atan2(-6, 12)
	turn := func(p *[3]float64, yaw *float64) {
		s, c := math.Sincos(angle)
		p[0], p[2] = c*p[0]+s*p[2], c*p[2]-s*p[0]
		*yaw += angle * 180 / math.Pi
	}
	for i := range z.Colliders {
		c := &z.Colliders[i]
		turn(&c.Pos, &c.Yaw)
	}
	for i := range z.Entities {
		e := &z.Entities[i]
		turn(&e.Pos, &e.Yaw)
		for j := range e.Jobs {
			var yaw float64
			turn(&e.Jobs[j].Face, &yaw)
		}
		for j := range e.Route {
			var yaw float64
			turn(&e.Route[j], &yaw)
		}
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
		turn(&p.Pos, &p.Yaw)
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
		case "haven.watch":
			box(0, 2.5, 0, 3.35, 5, 3.35)
			box(0, 5.95, 0, 4.6, 2, 4.6)
		case "haven.cargo":
			box(0, .56, 0, 3.4, 1.15, 1.42)
			box(-.81, 1.64, 0, 1.56, 1.1, 1.28)
		case "haven.cart":
			box(.06, .51, 0, 1.89, 1.03, .86)
		case "haven.build", "haven.quarry", "haven.salvage":
			for _, k := range []float64{-1, 1} {
				box(k*1.445, 1.25, 0, .31, 2.6, .36)
			}
			box(0, 2.65, 0, 3.4, 1.18, .4)
		}
	}
	return z
}
