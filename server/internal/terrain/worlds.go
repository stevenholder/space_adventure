package terrain

import "math"

// The planets beside Haven (docs/WORLDS.md). As on Haven the ground is a chart
// around the pole, where the capital stands; the wire lattice has a point every
// 47 m (78 on the contested planet), so nothing here is narrower than two.

// RadiusOf is a planet's radius, 0 for one nobody generates.
func RadiusOf(planet string) float64 {
	switch planet {
	case "haven":
		return HavenRadius
	case "tidemark", "cinderbank", "ilex":
		return 1500
	case "conflict":
		return 2500
	case "frontier":
		return 5000 // its ground is internal/frontier's
	}
	return 0
}

// Generate is the ground of a planet, before its zones are levelled. Nil for
// one that nobody generates.
func Generate(planet string, seed uint64) *Field {
	switch planet {
	case "haven":
		return GenerateHaven(seed)
	case "tidemark":
		return generateTidemark(seed)
	case "cinderbank":
		return generateCinderbank(seed)
	case "ilex":
		return generateIlex(seed)
	case "conflict":
		return generateConflict(seed)
	}
	return nil
}

// Outposts are where the three factions hold ground on the contested planet, a
// third of the way round from one another: under their stations.
var Outposts = [3]Vec{{0, 1, 0}, {math.Sqrt(3) / 2, -.5, 0}, {-math.Sqrt(3) / 2, -.5, 0}}

// city is how far out the ground of a capital is level, and town that of an
// outpost; the zone files level the same again.
const (
	cityLevel = 290.0
	townLevel = 260.0
)

// build fills a field: height is metres over the datum in direction d, whose
// distance from the pole over the ground is r. It is 0 around the sites.
func build(planet string, seed uint64, sea, level float64, sites []Vec, height func(d Vec, r float64) float64) *Field {
	datum := RadiusOf(planet)
	f := &Field{Seed: seed, datum: datum, Sea: sea}
	arc := func(a, b Vec) float64 { return datum * math.Acos(math.Max(-1, math.Min(1, a.Dot(b)))) }
	for face := range NumFaces {
		for row := range FaceGrid {
			for col := range FaceGrid {
				d := Normalize(DirOf(face, 2*float64(col)/(FaceGrid-1)-1, 2*float64(row)/(FaceGrid-1)-1))
				h := height(d, arc(d, SpawnDir))
				for _, site := range sites {
					h *= smoothstep(level, level+110, arc(d, site))
				}
				f.Radii[face][row*FaceGrid+col] = datum + math.Round(math.Max(-14, math.Min(210, h))*257)/257
			}
		}
	}
	return f
}

// steps cuts h into benches of the given height, with a slope between them.
func steps(h, high float64) float64 {
	n := math.Floor(h / high)
	return (n + smoothstep(.55, 1, h/high-n)) * high
}

// Tidemark: a sea with basalt islands, and one large enough for the capital.
func generateTidemark(seed uint64) *Field {
	return build("tidemark", seed, 1500-1.24, cityLevel, []Vec{SpawnDir}, func(d Vec, r float64) float64 {
		roll, grit := fbm(d, 5, 4, seed), 2*fbm(d, 24, 3, seed+1)-1
		isle := smoothstep(.5, .66, roll)
		h := -11 + 4*grit + isle*(24+150*(roll-.5)/.3)
		h = math.Max(h, -11+4*grit+steps(math.Max(0, 230*(roll-.55)), 17)) // columns of basalt in steps
		// The capital's own island ends in a low cliff, and the sea is open
		// around it: a harbour on every side.
		land := 1 - smoothstep(300, 390, r+34*grit)
		open := smoothstep(560, 760, r+80*grit)
		return (4+3*grit)*land + (-10+3*grit)*(1-land)*(1-open) + h*(1-land)*open
	})
}

// Cinderbank: dry highlands cut into quarry benches, and one great pit south of
// the capital.
func generateCinderbank(seed uint64) *Field {
	pit := Normalize(Vec{.02, math.Cos(.34), -math.Sin(.34)})
	return build("cinderbank", seed, 0, cityLevel, []Vec{SpawnDir}, func(d Vec, r float64) float64 {
		roll, grit := fbm(d, 4.5, 4, seed), 2*fbm(d, 27, 3, seed+1)-1
		h := steps(math.Max(0, 330*(roll-.36)), 16) + 2.5*grit
		ridge := 1 - math.Abs(2*fbm(d, 7, 3, seed+2)-1)
		h += 46 * smoothstep(.8, .97, ridge)
		out := 1500 * math.Acos(math.Max(-1, math.Min(1, d.Dot(pit))))
		h += (steps(math.Max(0, out-40)*.17, 11) - 13 - h) * (1 - smoothstep(150, 270, out+16*grit))
		return h
	})
}

// Ilex: forest hills over a web of rivers and lakes.
func generateIlex(seed uint64) *Field {
	return build("ilex", seed, 1500-1.24, cityLevel, []Vec{SpawnDir}, func(d Vec, r float64) float64 {
		roll, grit := fbm(d, 5.5, 4, seed), 2*fbm(d, 29, 3, seed+1)-1
		h := 9 + 118*math.Max(0, roll-.42) + 5*grit
		h += 70 * smoothstep(.62, .78, roll)
		vein := math.Abs(2*fbm(d, 4, 3, seed+2) - 1)
		water := 1 - smoothstep(.03, .115, vein+.02*grit)
		lake := smoothstep(.61, .7, fbm(d, 6, 2, seed+3))
		return h + (-6+1.5*grit-h)*math.Max(water, lake)
	})
}

// The contested planet: torn ridges and craters around three basins.
func generateConflict(seed uint64) *Field {
	type crater struct {
		at   Vec
		r, h float64
	}
	var craters []crater
	for i := range 34 {
		k := int32(i)
		z, a := 2*hash3(k, 1, 0, seed)-1, 2*math.Pi*hash3(k, 2, 0, seed)
		s := math.Sqrt(1 - z*z)
		craters = append(craters, crater{Vec{s * math.Cos(a), z, s * math.Sin(a)}, 160 + 260*hash3(k, 3, 0, seed), 14 + 26*hash3(k, 4, 0, seed)})
	}
	return build("conflict", seed, 0, townLevel, Outposts[:], func(d Vec, r float64) float64 {
		roll, grit := fbm(d, 5, 4, seed), 2*fbm(d, 30, 3, seed+1)-1
		ridge := 1 - math.Abs(2*fbm(d, 5.5, 4, seed+2)-1)
		h := 6 + 90*math.Max(0, roll-.4) + 105*smoothstep(.76, .98, ridge) + 6*grit
		for _, c := range craters {
			t := 2500 * math.Acos(math.Max(-1, math.Min(1, d.Dot(c.at)))) / c.r
			if t < 1.6 {
				h += c.h * (smoothstep(.55, 1, t)*(1-smoothstep(1, 1.6, t))*1.2 - .9*(1-smoothstep(.45, .95, t)))
			}
		}
		return h
	})
}
