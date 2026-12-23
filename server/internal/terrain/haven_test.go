package terrain

import (
	"math"
	"testing"
)

func TestHavenCoast(t *testing.T) {
	f := GenerateHaven(19308)
	if f.Radii != GenerateHaven(19308).Radii {
		t.Fatal("terrain is not repeatable")
	}
	for _, face := range f.Radii {
		for _, r := range face {
			if math.IsNaN(r) || r < 148.35 || r > RadiusMax {
				t.Fatalf("unsafe coast radius %g", r)
			}
		}
	}
	sample := func(x, z float64) float64 {
		a := math.Hypot(x, z) / PlanetRadius
		b := math.Atan2(x, z)
		return f.SampleRadius(Vec{math.Sin(b) * math.Sin(a), math.Cos(a), math.Cos(b) * math.Sin(a)})
	}
	if sample(0, 0) != PlanetRadius || sample(0, 65) < 149 || sample(-55, -11) >= 148.8 || sample(31, 69) >= 148.8 {
		t.Fatal("port, causeway or tide pools moved")
	}
	if sample(14, -59) < 179 || sample(30, -57) < 179 || sample(22, -58) > 175 {
		t.Fatalf("lost split summit %v %v %v", sample(14, -59), sample(30, -57), sample(22, -58))
	}
}
