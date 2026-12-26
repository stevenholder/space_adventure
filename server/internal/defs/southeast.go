package defs

import (
	"fmt"

	"space-adventure/server/internal/terrain"
)

// Sort after the old Haven zones to preserve their entity allocation order.
func addSoutheast(reg *Registry) {
	for i, site := range terrain.Southeast.Sites {
		level := terrain.HavenRadius + site.Level
		z := Zone{ID: fmt.Sprintf("south%02d", i), Planet: "haven", OriginDir: site.Up, Level: &level, Even: true, Security: "safe", SafeRadius: 65}
		for _, m := range site.Models {
			z.Props = append(z.Props, ZoneProp{Asset: m.Asset, Pos: m.P, Scale: m.Scale, Yaw: m.Yaw})
		}
		for _, p := range site.Parts {
			if p.Kind != "" {
				z.Colliders = append(z.Colliders, ZoneCollider{Kind: p.Kind, Pos: p.P, Half: p.Size.Scale(.5)})
			}
		}
		for _, p := range site.People {
			e := ZoneEntity{Type: "npc", Def: p.Def, Pos: p.Pos, Yaw: p.Yaw, Route: p.Route}
			if len(p.Route) > 0 {
				action := "service"
				switch p.Def {
				case "npc.haven.porter", "npc.haven.rigger":
					action = "load"
				case "npc.haven.trader", "npc.haven.grower":
					action = "shop"
				}
				face := p.Route[0]
				face[2] += 2
				e.Jobs = []ResidentJob{{Stop: 0, Action: action, Face: face}}
				if action == "load" {
					end := p.Pos
					end[0] += 1
					e.Route = append(e.Route, end)
					e.Jobs = append(e.Jobs, ResidentJob{Stop: 1, Action: "deliver", Face: p.Pos})
				}
			}
			z.Entities = append(z.Entities, e)
		}
		reg.Zones[z.ID] = z
	}
}
