package terrain

import "math"

// What water carries (docs/FRONTIER.md "Water"), in metres that whoever floats is
// under its surface: a body by its feet, with the eyes 0.2 over it; a vehicle by
// its wheels or its gear.
const (
	BodyDraught  = EyeHeightMeters - 0.2
	WheelDraught = 1.0
)

// WaterDepth is how deep the water is at p's direction, 0 on dry land and over a deck.
func (f *Field) WaterDepth(d Vec) float64 {
	if f.Deck != nil || f.Fine == nil {
		return 0
	}
	w := f.Fine.WaterAt(d)
	if w == 0 {
		return 0
	}
	return math.Max(0, w-f.Fine.Sample(d))
}

// Under is how far p, which is nowhere below the ground, is under water: 0 over
// it, so also on a bridge.
func (f *Field) Under(p Vec) float64 {
	if f.Deck != nil || f.Fine == nil {
		return 0
	}
	w := f.Fine.WaterAt(p)
	if w == 0 {
		return 0
	}
	return math.Max(0, w-p.Len())
}

// ForBodies and ForWheels are the same ground with the water as part of it, for
// who floats at that draught: SampleRadius and all that follows from it never go
// deeper. A place without water is its own.
func (f *Field) ForBodies() *Field { return f.carrying(f.bodies) }

func (f *Field) ForWheels() *Field { return f.carrying(f.wheels) }

func (f *Field) carrying(g *Field) *Field {
	if g == nil {
		return f
	}
	return g
}

// dryEnough: ankle deep, for a place to appear or to park at.
const dryEnough = 0.3

// Drowned is whether nobody and nothing should be put down there: more than ankle
// deep in the water of a world file.
func (f *Field) Drowned(d Vec) bool { return f.WaterDepth(d) > dryEnough }

// Dry is d, or the nearest walkable ground out of the water, looked for in rings
// up to 600 m out.
func (f *Field) Dry(d Vec) Vec {
	up := Normalize(d)
	if !f.Drowned(up) {
		return up
	}
	east, _, north := Tangent(up)
	for r := 5.0; r <= 600; r += 5 {
		n := int(math.Max(8, r/2))
		for i := range n {
			a := 2 * math.Pi * float64(i) / float64(n)
			at := Normalize(up.Add(east.Scale(r / f.Datum() * math.Cos(a))).Add(north.Scale(r / f.Datum() * math.Sin(a))))
			if !f.Drowned(at) && f.Walkable(at) {
				return at
			}
		}
	}
	return up
}
