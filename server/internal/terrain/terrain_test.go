package terrain

import (
	"math"
	"math/rand/v2"
	"testing"
)

// TestEncodeDecodeRoundTrip: a field off the wire encodes to itself, cell for
// cell (TestHavenCoast compares the generated one with it).
func TestEncodeDecodeRoundTrip(t *testing.T) {
	f, err := Decode(GenerateHaven(777).Encode())
	if err != nil {
		t.Fatalf("Decode: %v", err)
	}
	g, err := Decode(f.Encode())
	if err != nil {
		t.Fatalf("Decode: %v", err)
	}
	for face := range NumFaces {
		for i := 0; i < FaceGrid*FaceGrid; i++ {
			if f.Radii[face][i] != g.Radii[face][i] {
				t.Fatalf("face %d cell %d: %.6f != %.6f", face, i, f.Radii[face][i], g.Radii[face][i])
			}
		}
	}
	// Spot-check bilinear sampling parity at arbitrary directions.
	pts := []Vec{{1, 2, 3}, {-3, 1, 4}, {0.1, -0.9, 0.2}, {2, -5, -1}}
	for i := range pts {
		d := Normalize(pts[i])
		if a, b := f.SampleRadius(d), g.SampleRadius(d); a != b {
			t.Fatalf("sample %v: %.6f != %.6f", d, a, b)
		}
	}
}

// TestNormalPointsOutward: on the flat spawn disc the finite-difference
// normal is exactly local up (to finite-difference tolerance), and on
// walkable ground it never points inward.
func TestNormalPointsOutward(t *testing.T) {
	f := GenerateHaven(19308)
	if d := f.SurfaceNormal(SpawnDir).Dot(SpawnDir); math.Abs(d-1) > 1e-3 {
		t.Errorf("spawn normal · up = %.4f, want 1", d)
	}
	rng := rand.New(rand.NewPCG(0, 0))
	for range 200 {
		d := Normalize(Vec{rng.NormFloat64(), rng.NormFloat64(), rng.NormFloat64()})
		if f.Walkable(d) && f.SurfaceNormal(d).Dot(d) <= 0 {
			t.Fatalf("normal points inward at %v", d)
		}
	}
}
