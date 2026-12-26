package terrain

import "math"

// Deck is a flat floor out in space, a station's: the ground for whatever is
// over it (docs/SERVER-MESH.md "The station"). It lies across the line from the
// planet's centre through its middle. Mirrored in client/shared/Sim/Deck.cs.
type Deck struct {
	Pos          Vec     // the middle of the floor
	HalfX, HalfZ float64 // the floor's half size, to its east and its north
	Height       float64 // how far up its air and its weight reach
	// Wings are more floor at the same height: middle x and z, half size x and z.
	// One walks from one floor to the next where they overlap by a body's width.
	Wings [][4]float64

	up, east, north Vec
	r               float64 // from the planet's centre to the middle
}

// Tangent is the frame of a point over the planet, the same one zones are laid
// out in (defs.ComposeZone): north is towards +Z.
func Tangent(p Vec) (east, up, north Vec) {
	up = Normalize(p)
	ref := Vec{0, 0, 1}
	if math.Abs(up[2]) > 0.999 {
		ref = Vec{1, 0, 0}
	}
	north = Normalize(ref.Sub(up.Scale(ref.Dot(up))))
	return Cross(up, north), up, north
}

// deckUnder is how far under the floor still counts as over the deck: a tick's
// fall, and less than its hull is thick.
const deckUnder = 1.5

// Over is whether p is over the floor and below the top.
func (d *Deck) Over(p Vec) bool { return d.near(p, 0, deckUnder) }

func (d *Deck) near(p Vec, beyond, under float64) bool {
	rel := p.Sub(d.Pos)
	if h := rel.Dot(d.up); h < -under || h > d.Height {
		return false
	}
	x, z := rel.Dot(d.east), rel.Dot(d.north)
	if math.Abs(x) <= d.HalfX+beyond && math.Abs(z) <= d.HalfZ+beyond {
		return true
	}
	for _, w := range d.Wings {
		if math.Abs(x-w[0]) <= w[2]+beyond && math.Abs(z-w[1]) <= w[3]+beyond {
			return true
		}
	}
	return false
}

// NearDeck is whether p is over a deck, or past its edge or under it by no more
// than that: a ship that hangs over the edge is lower than the floor.
func (f *Field) NearDeck(p Vec, beyond float64) bool {
	for _, d := range f.decks {
		if d.Deck.near(p, beyond, max(beyond, deckUnder)) {
			return true
		}
	}
	return false
}

// At is the point x to the east, y up and z to the north of the middle.
func (d *Deck) At(x, y, z float64) Vec {
	return d.Pos.Add(d.east.Scale(x)).Add(d.up.Scale(y)).Add(d.north.Scale(z))
}

// Keep holds a body on the deck: people do not pass its edge, ships do. Of
// several floors it is held on the one it is on, or the nearest.
func (d *Deck) Keep(p, v *Vec, r float64) {
	on := [4]float64{0, 0, d.HalfX, d.HalfZ}
	if len(d.Wings) > 0 {
		rel := p.Sub(d.Pos)
		x, z := rel.Dot(d.east), rel.Dot(d.north)
		off := func(a [4]float64) float64 {
			dx, dz := math.Max(0, math.Abs(x-a[0])-(a[2]-r)), math.Max(0, math.Abs(z-a[1])-(a[3]-r))
			return dx*dx + dz*dz
		}
		least := off(on)
		for _, w := range d.Wings {
			if o := off(w); o < least {
				on, least = w, o
			}
		}
	}
	d.hold(p, v, d.east, on[0], on[2]-r)
	d.hold(p, v, d.north, on[1], on[3]-r)
}

func (d *Deck) hold(p, v *Vec, axis Vec, mid, half float64) {
	at := p.Sub(d.Pos).Dot(axis) - mid
	if math.Abs(at) <= half {
		return
	}
	*p = p.Add(axis.Scale(math.Copysign(half, at) - at))
	if out := v.Dot(axis); out*at > 0 {
		*v = v.Sub(axis.Scale(out))
	}
}

// NewDeck is a floor of that half size around pos, and its wings.
func NewDeck(pos Vec, halfX, halfZ, height float64, wings ...[4]float64) Deck {
	d := Deck{Pos: pos, HalfX: halfX, HalfZ: halfZ, Height: height, Wings: wings, r: pos.Len()}
	d.east, d.up, d.north = Tangent(pos)
	return d
}

// AddDeck puts a deck over the planet.
func (f *Field) AddDeck(d Deck) {
	f.decks = append(f.decks, &Field{Deck: &d, datum: f.datum})
}

// At is the ground at p: a deck's if p is over one, or else the planet's.
func (f *Field) At(p Vec) *Field {
	for _, d := range f.decks {
		if d.Deck.Over(p) {
			return d
		}
	}
	return f
}
