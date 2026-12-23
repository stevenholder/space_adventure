package terrain

import "math"

// GenerateHaven is a separate surface profile for the multiplayer tutorial.
// Use local arc metres from the port so the roads follow great circles.
// Keep the tide (148.8) shallow enough to traverse without a swim state.
func GenerateHaven(seed uint64) *Field {
	f := &Field{Seed: seed}
	for face := 0; face < NumFaces; face++ {
		for row := 0; row < FaceGrid; row++ {
			for col := 0; col < FaceGrid; col++ {
				d := Normalize(DirOf(face, 2*float64(col)/(FaceGrid-1)-1, 2*float64(row)/(FaceGrid-1)-1))
				r := PlanetRadius * math.Acos(math.Max(-1, math.Min(1, d[1])))
				a := math.Atan2(d[0], d[2])
				x, z := r*math.Sin(a), r*math.Cos(a)
				hill := func(cx, cz, w, h float64) float64 {
					return 1 - smoothstep(0, 1, math.Hypot((x-cx)/w, (z-cz)/h))
				}
				roll := 2*fbm(d, 6, 4, seed) - 1
				grit := 2*fbm(d, 27, 3, seed+1) - 1
				relief := 4 + 7*roll + 1.2*grit
				// A pair of basalt teeth on the southern skyline, with lower shoulders.
				ridge := 34*hill(14, -59, 12, 16) + 31*hill(30, -57, 11, 15) + 12*hill(23, -60, 34, 28)
				ridge -= 15 * hill(22, -58, 7, 21)
				ridge += 20*hill(-47, 27, 19, 17) + 24*hill(50, 29, 23, 18) + 16*hill(-19, -52, 16, 18)
				ridge += 15*hill(60, -70, 35, 20) + 14*hill(-62, -76, 31, 23)
				relief += ridge * (1 + 0.16*grit)
				// Inlet around the northern causeway and a braided wetland to the west.
				inlet := smoothstep(38, 56, z+6*roll) * smoothstep(5, 19, math.Abs(x)) * (1 - smoothstep(45, 74, math.Abs(x)))
				marsh := hill(-55, -11, 42, 26)
				water := math.Max(inlet, marsh)
				relief += (-1.6 + 0.3*grit - relief) * smoothstep(.18, .74, water)
				road := math.Abs(x)
				if z < 0 {
					road = math.Abs(0.5*math.Abs(x) + 0.8660254*z)
				}
				relief *= .12 + .88*smoothstep(4, 15, road)
				relief *= smoothstep(31, 48, r)
				// Fade the polar chart out before its antipodal singularity.
				blend := smoothstep(115, 170, r)
				h := relief*(1-blend) + (4+8*roll+grit)*blend
				f.Radii[face][row*FaceGrid+col] = PlanetRadius + math.Max(-1.65, math.Min(39, h))
			}
		}
	}
	return f
}
