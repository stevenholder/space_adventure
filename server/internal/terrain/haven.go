package terrain

import "math"

// Port-centred azimuthal chart. The fixed wire lattice spans up to 47 m per
// cell here. Keep corridors and level pads wider than a bilinear footprint.
func GenerateHaven(seed uint64) *Field {
	f := &Field{Seed: seed, datum: HavenRadius, Sea: HavenSea}
	for face := range NumFaces {
		for row := range FaceGrid {
			for col := range FaceGrid {
				d := Normalize(DirOf(face, 2*float64(col)/(FaceGrid-1)-1, 2*float64(row)/(FaceGrid-1)-1))
				r := HavenRadius * math.Acos(math.Max(-1, math.Min(1, d[1])))
				a := math.Atan2(d[0], d[2])
				x, z := r*math.Sin(a), r*math.Cos(a)
				hill := func(cx, cz, w, h float64) float64 {
					return 1 - smoothstep(0, 1, math.Hypot((x-cx)/w, (z-cz)/h))
				}
				roll := 2*fbm(d, 7, 4, seed) - 1
				grit := 2*fbm(d, 31, 3, seed+1) - 1
				base := 12 + 28*roll + 7*grit
				// Southern volcanic spine and the split shoulders of Kiln.
				ridge := 141*hill(120, -490, 265, 357) + 122*hill(395, -540, 249, 310)
				ridge += 101*hill(-465, -675, 340, 424) + 170*hill(1270, -240, 405, 272)
				ridge += 96*hill(707, -825, 311, 291) + 99*hill(-645, 615, 289, 302)
				ridge += 70*hill(410, 660, 223, 286) + 97*hill(-1410, -260, 327, 245)
				h := base + ridge*(1+.19*grit)
				// A shallow inlet cuts around the causeway. The western river
				// crosses the survey road, which rises above it like a ford.
				bay := smoothstep(160, 330, z+50*roll) * (1 - smoothstep(430, 620, math.Abs(x)))
				river := math.Abs(x + 945 + 120*math.Sin(z/163) + 38*grit)
				water := math.Max(bay, (1-smoothstep(39, 115, river))*(1-smoothstep(880, 1340, math.Abs(z))))
				h += (-3 + .28*grit - h) * water
				road := math.Abs(x)
				if z < 0 {
					road = math.Abs(.5*math.Abs(x) + .8660254038*z)
				}
				if z > 0 {
					road = math.Min(road, math.Abs(.5*x+.8660254*z)+math.Max(0, r-420))
					road = math.Min(road, math.Abs(.529919*x-.848048*z)+math.Max(0, r-520))
				}
				h *= smoothstep(46, 153, road)
				for _, site := range [][2]float64{{0, 1200}, {-1212.44, -700}, {1299.04, -750}, {-363.73, 210}, {440.99, 275.56}} {
					h *= smoothstep(85, 155, math.Hypot(x-site[0], z-site[1]))
				}
				h *= smoothstep(100, 189, r)
				h += (base - h) * smoothstep(1640, 2040, r)
				// 255 m wire span gives 257 codes per metre.
				f.Radii[face][row*FaceGrid+col] = HavenRadius + math.Round(math.Max(-4, math.Min(210, h))*257)/257
			}
		}
	}
	return f
}

// HavenSea is where its sea stands (the client's Tide, HavenCoast.cs).
const HavenSea = HavenRadius - 1.24

// UnderWater is whether the ground there is more than ankle deep in the sea.
func (f *Field) UnderWater(dir Vec) bool {
	return f.Sea > 0 && f.SampleRadius(dir) < f.Sea-.3 || f.Drowned(dir)
}
