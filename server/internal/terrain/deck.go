package terrain

import "math"

// Deck is a flat floor out in space, a station's: the ground for whatever is
// over it (docs/SERVER-MESH.md "The station"). Mirrored in TerrainField.cs.
//
// ponytail: it lies across the +Y axis, where up is +Y to within half a
// degree, so nothing else needs to know that up is not straight. A station
// anywhere else needs a direction here.
type Deck struct {
	Pos          Vec     // the middle of the floor: 0, y, 0
	HalfX, HalfZ float64 // the floor's half size
	Height       float64 // how far up its air and its weight reach
}

// deckUnder is how far under the floor still counts as over the deck: a tick's
// fall, and less than its hull is thick.
const deckUnder = 1.5

// Over is whether p is over the floor and below the top.
func (d *Deck) Over(p Vec) bool {
	return math.Abs(p[0]) <= d.HalfX && math.Abs(p[2]) <= d.HalfZ &&
		p[1] >= d.Pos[1]-deckUnder && p[1] <= d.Pos[1]+d.Height
}

// Keep holds a body on the deck: people do not pass its edge, ships do.
func (d *Deck) Keep(p, v *Vec, r float64) {
	for i, half := range [3]float64{d.HalfX - r, 0, d.HalfZ - r} {
		if i == 1 || math.Abs(p[i]) <= half {
			continue
		}
		p[i] = math.Copysign(half, p[i])
		if v[i]*p[i] > 0 {
			v[i] = 0
		}
	}
}

// AddDeck puts a deck over the planet.
func (f *Field) AddDeck(d Deck) { f.decks = append(f.decks, &Field{Deck: &d}) }

// At is the ground at p: a deck's if p is over one, or else the planet's.
func (f *Field) At(p Vec) *Field {
	for _, d := range f.decks {
		if d.Deck.Over(p) {
			return d
		}
	}
	return f
}
