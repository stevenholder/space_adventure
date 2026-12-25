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
			if math.IsNaN(r) || r < HavenRadius-4 || r > HavenRadius+210 {
				t.Fatalf("unsafe coast radius %g", r)
			}
		}
	}
	decoded, err := Decode(f.Encode())
	if err != nil || decoded.Datum() != HavenRadius {
		t.Fatal("Haven terrain wire datum", err)
	}
	for face, samples := range f.Radii {
		for i, r := range samples {
			if math.Abs(r-decoded.Radii[face][i]) > .00001 {
				t.Fatalf("Haven wire height changed at %d/%d", face, i)
			}
		}
	}
	sample := func(x, z float64) float64 {
		a := math.Hypot(x, z) / HavenRadius
		b := math.Atan2(x, z)
		return f.SampleRadius(Vec{math.Sin(b) * math.Sin(a), math.Cos(a), math.Cos(b) * math.Sin(a)})
	}
	if sample(0, 0) != HavenRadius || sample(0, 650) < HavenRadius-1 || sample(290, 700) >= HavenRadius-1.2 {
		t.Fatal("port, causeway or tide pools moved")
	}
	if sample(120, -490) < HavenRadius+95 || sample(395, -540) < HavenRadius+85 {
		t.Fatal("lost southern peaks")
	}
}
