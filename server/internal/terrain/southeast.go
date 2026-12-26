package terrain

import (
	_ "embed"
	"encoding/json"
	"math"
	"sync"
)

//go:embed southeast.json
var southeastData []byte

type Way struct {
	Name  string
	Width float64
	Path  []Vec
}
type District struct {
	Name, Biome string
	Level       float64
	Up          Vec
	Models      []struct {
		Asset      string
		P          Vec
		Scale, Yaw float64
	}
	Parts []struct {
		P, Size            Vec
		Kind, Color, Shape string
	}
	People []struct {
		Def   string
		Pos   Vec
		Route [][3]float64
	}
}
type Region struct {
	Roads []Way
	River []Vec
	Sites []District
}

var Southeast = func() Region {
	var r Region
	if err := json.Unmarshal(southeastData, &r); err != nil {
		panic(err)
	}
	return r
}()

// Nearest point on the short spherical arc. Project the chord back to the sphere.
func separation(d Vec, path []Vec) float64 {
	best := 4.
	for i, b := range path[1:] {
		a := path[i]
		v := b.Sub(a)
		t := max(0., min(1., d.Sub(a).Dot(v)/v.Dot(v)))
		delta := d.Sub(Normalize(a.Add(v.Scale(t))))
		best = min(best, delta.Dot(delta))
	}
	return math.Sqrt(best) * HavenRadius
}

// FitSoutheast runs only with the district zones. Alternate worlds using the
// same base seed (including the conformance fixture) keep their original ground.
func FitSoutheast(f *Field) {
	if f.Seed == 19308 {
		f.Radii = standardSoutheast().Radii
		return
	}
	fitDistrict(f)
}

// Multiple test hosts and the orbit host use the same seeded lattice. Each
// receives a value copy before zone flattening, never a shared mutable field.
var standardSoutheast = sync.OnceValue(func() *Field {
	f := GenerateHaven(19308)
	fitDistrict(f)
	return f
})

func fitDistrict(f *Field) {
	for face := range NumFaces {
		for row := range FaceGrid {
			for col := range FaceGrid {
				i := row*FaceGrid + col
				d := Normalize(DirOf(face, 2*float64(col)/(FaceGrid-1)-1, 2*float64(row)/(FaceGrid-1)-1))
				h := southeastHeight(d, f.Radii[face][i]-HavenRadius)
				f.Radii[face][i] = HavenRadius + math.Round(h*257)/257
			}
		}
	}
}

func southeastHeight(d Vec, h float64) float64 {
	if d[0] > -.36 || d[1] < -.15 || d[2] > .61 {
		return h
	}
	r := &Southeast
	distance := func(i int) float64 { return d.Sub(r.Sites[i].Up).Len() * HavenRadius }
	dam, reed, leaf, spore, gate := distance(0), distance(1), distance(2), distance(3), distance(4)
	// Keep the original port trail, lagoon and starter spurs.
	if gate < 95 || d.Sub(Vec{-.6959451711, .5951585995, -.4018041318}).Len()*1500 < 110 {
		return h
	}
	road := 1e6
	for _, w := range r.Roads {
		if w.Name != "Port road" {
			road = min(road, separation(d, w.Path)-w.Width*.5)
		}
	}
	river := separation(d, r.River)
	// A common formation at intersections. Rise gently out of the wetlands.
	grade := 14 * smoothstep(95, 340, gate) * smoothstep(110, 355, reed)
	grade += 10*(1-smoothstep(100, 320, leaf)) - 8*(1-smoothstep(105, 310, spore))
	mix := func(target, weight float64) { h += (target - h) * weight }
	mix(-3, 1-smoothstep(94, 210, reed))
	mix(grade, 1-smoothstep(34, 106, road))
	for _, s := range r.Sites[:4] {
		rangeM := d.Sub(s.Up).Len() * 1500
		mix(s.Level, 1-smoothstep(85, 161, rangeM))
	}
	// A tidal finger passes beneath the timber quay, to the west of the shop.
	if reed < 145 {
		west, _, north := Tangent(r.Sites[1].Up)
		inlet := math.Hypot(d.Dot(west)*1500-52, d.Dot(north)*1500+28)
		mix(-3.5, (1-smoothstep(19, 48, inlet))*(1-smoothstep(65, 110, reed)))
	}
	// Keep approach pads clear of the water beyond the central gorge.
	if dam < 156 {
		mix(14, 1-smoothstep(116, 156, dam))
	}
	mix(-4, (1-smoothstep(40, 78, river))*max(1-smoothstep(90, 145, dam), smoothstep(30, 90, road)))
	return h
}
