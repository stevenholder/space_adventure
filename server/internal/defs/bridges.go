package defs

import (
	"math"
	"slices"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// The bridges of the frontier's roads. The generator leaves a gap wherever a way
// crosses water or a gorge (frontier.Bridge); here each becomes pieces of the field
// kit, struct.common.*: spans laid end to end along Y, an end on each bank, and
// piers down to the bed. A site with a file of its own brings its own bridges.

// span is how one kind of bridge is made.
type span struct {
	deck  string
	end   string
	long  float64 // of one piece of deck
	every int     // pieces of deck from pier to pier at most; 0 stands on none
	pier  string  // its head, whose top is under the deck by under
	shaft string  // stands under the head and under itself
	under float64
	tall  float64 // of the head and of the shaft
}

// spanFor chooses by the clear width, and by how deep the land falls under the deck.
func spanFor(width, deep float64) span {
	road := func(w string, truss bool) span {
		s := span{deck: "bridge" + w, end: "end" + w, long: 8, every: 3, pier: "pier" + w, shaft: "shaft" + w, under: 1.55, tall: 8}
		if truss {
			s.deck, s.every, s.under = "truss"+w, 6, 4.6
		}
		return s
	}
	switch {
	case width > 9:
		return road("12", deep > 18)
	case width > 6:
		return road("7", deep > 18)
	case width > 4:
		return road("5", false)
	case deep > 9:
		return span{deck: "ropewalk", end: "ropewalk_end", long: 4}
	}
	return span{deck: "walk", end: "walk_end", long: 4, every: 2, pier: "trestle", shaft: "trestle", under: .3, tall: 4}
}

// ComposeBridges stands them in the world: what is solid of them, and what is drawn.
func ComposeBridges(reg *Registry, field *terrain.Field) (colliders []protocol.Collider, props []protocol.Prop, err error) {
	if reg.Made == nil || reg.kit == nil {
		return nil, nil, nil
	}
	w, err := reg.Made()
	if err != nil {
		return nil, nil, err
	}
	for _, b := range w.Bridges {
		c, p := reg.kit.bridge(b, w.Ways(), field)
		colliders, props = append(colliders, c...), append(props, p...)
	}
	return colliders, props, nil
}

func (k Kit) bridge(b frontier.Bridge, ways []*frontier.Way, field *terrain.Field) (cs []protocol.Collider, ps []protocol.Prop) {
	datum := field.Datum()
	// at is a point of the deck's line, s metres from A.
	ab := math.Acos(max(-1, min(1, b.A.Dir.Dot(b.B.Dir))))
	long := ab * datum
	at := func(s float64) (dir terrain.Vec, h float64) {
		t := s / long
		p, q := math.Sin((1-t)*ab)/math.Sin(ab), math.Sin(t*ab)/math.Sin(ab)
		return terrain.Normalize(b.A.Dir.Scale(p).Add(b.B.Dir.Scale(q))), b.A.H + (b.B.H-b.A.H)*t
	}
	ground := func(d terrain.Vec) float64 { return field.SampleRadius(d) - datum }
	deep := 0.
	for s := 0.; s <= long; s += 2 {
		d, h := at(s)
		deep = max(deep, h-ground(d))
	}
	kind := spanFor(b.Width, deep)
	kind.long *= long / math.Hypot(long, b.B.H-b.A.H) // as seen from above,
	kind.long *= datum / (datum + (b.A.H+b.B.H)/2)    // and down at the datum, where s is measured
	// It begins where the ground before it ends, not where the plan's point is.
	bank := func(s, way float64) float64 {
		firm := func(s float64) bool { d, h := at(s); return ground(d) > h-.25 }
		for i := 0; i < 24 && !firm(s); i++ {
			s += way / 2
		}
		for i := 0; i < int(long) && firm(s+way/2); i++ {
			s += way / 2
		}
		return s
	}
	first, last := bank(-8, 1), bank(long+8, -1)
	n := max(1, int(math.Ceil((last-first)/kind.long))) // what is too much lies on both banks,
	from := (first + last - float64(n)*kind.long) / 2
	aside := func(from float64) float64 { // how far the ends are from the way, which may bend there
		p, _ := at(from)
		q, _ := at(from + float64(n)*kind.long)
		return max(wayOff(b.Way, ways, p), wayOff(b.Way, ways, q)) * datum
	}
	for _, f := range []float64{last - float64(n)*kind.long, first} { // or on the one where it goes straight on
		if aside(f) < aside(from)-.1 {
			from = f
		}
	}
	put := func(piece string, pos, y, z terrain.Vec) {
		c, p := k.stand("struct.common."+piece, pos, y, z)
		cs, ps = append(cs, c...), append(ps, p)
	}
	along := func(piece string, pos, z terrain.Vec) { // its Z lies along z, up or down hill
		z = terrain.Normalize(z)
		put(piece, pos, pos.Sub(z.Scale(pos.Dot(z))), z)
	}
	point := func(s float64) terrain.Vec { d, h := at(s); return d.Scale(datum + h) }
	for i := range n {
		p, q := point(from+float64(i)*kind.long), point(from+float64(i+1)*kind.long)
		mid := p.Add(q).Scale(.5)
		along(kind.deck, mid, q.Sub(p))
	}
	for _, e := range []struct{ s, way float64 }{{from, 1}, {from + float64(n)*kind.long, -1}} {
		p, q := point(e.s), point(e.s+e.way*4)
		z := q.Sub(p)
		// The approach lies as the road before it does.
		back, _ := at(e.s - e.way*approach)
		if on, ok := wayFrom(b.Way, ways, terrain.Normalize(p), terrain.Normalize(back), approach/datum); ok {
			back = terrain.Normalize(back.Scale(.3).Add(on.Scale(.7))) // it may bend there: the parapet would stand in a lane, and all of the bend would leave an edge
		}
		if rise := (p.Len() - field.SampleRadius(back)) / approach; math.Abs(rise) < .4 {
			z = p.Sub(back.Scale(field.SampleRadius(back)))
		}
		along(kind.end, p, z)
	}
	if kind.every == 0 {
		return cs, ps
	}
	fields := (n + kind.every - 1) / kind.every
	for i := 1; i < fields; i++ {
		s := from + math.Round(float64(i)*float64(n)/float64(fields))*kind.long
		d, h := at(s)
		top := h - kind.under
		bed := ground(d)
		ahead, _ := at(s + 1)
		z := ahead.Sub(d)
		if top-bed < .8 {
			continue // the bank carries it
		}
		side := terrain.Cross(d, terrain.Normalize(z)).Scale(b.Width * .4 / datum)
		bed = min(bed, ground(terrain.Normalize(d.Add(side))), ground(terrain.Normalize(d.Sub(side))))
		piece := kind.pier
		for {
			put(piece, d.Scale(datum+top), d, z)
			top -= kind.tall
			if top < bed-.4 {
				break
			}
			piece = kind.shaft
		}
	}
	return cs, ps
}

const approach = 5.5 // m of the end of a bridge that lie on the bank

// wayFrom is the point of the way id that is far (radians) from from, on the side of to.
func wayFrom(id string, ways []*frontier.Way, from, to terrain.Vec, far float64) (best terrain.Vec, ok bool) {
	most := math.Cos(far) // it bends less than that
	for _, w := range ways {
		if w.ID != id {
			continue
		}
		for i := 1; i < len(w.Points); i++ {
			a, b := w.Points[i-1].Dir, w.Points[i].Dir
			for k := range 16 {
				p := terrain.Normalize(a.Scale(1 - float64(k)/16).Add(b.Scale(float64(k) / 16)))
				if near := p.Dot(to); near > most && math.Abs(p.Sub(from).Len()-far) < far/10 {
					best, most, ok = p, near, true
				}
			}
		}
	}
	return best, ok
}

// wayOff is how far (radians) dir is from the way id.
func wayOff(id string, ways []*frontier.Way, dir terrain.Vec) float64 {
	best := math.Inf(1)
	for _, w := range ways {
		for i := 1; w.ID == id && i < len(w.Points); i++ {
			a, b := w.Points[i-1].Dir, w.Points[i].Dir
			ab := b.Sub(a)
			t := max(0, min(1, dir.Sub(a).Dot(ab)/max(ab.Dot(ab), 1e-18)))
			best = min(best, dir.Sub(a.Add(ab.Scale(t))).Len())
		}
	}
	return best
}

// stand puts a piece at pos, its Y along y and its Z as near to z as that allows.
func (k Kit) stand(id string, pos, y, z terrain.Vec) ([]protocol.Collider, protocol.Prop) {
	y = terrain.Normalize(y)
	x := terrain.Normalize(terrain.Cross(y, z))
	piece := Piece{Asset: id}
	for _, r := range k[id].Solids {
		piece.Solids = append(piece.Solids, solidOf(r))
	}
	return piece.stand(pos, quatFromBasis(x, y, terrain.Cross(x, y)))
}

// bridgePieces are the ids that ComposeBridges may ask for.
func bridgePieces() (ids []string) {
	for _, w := range []float64{2, 5, 7, 12} {
		for _, d := range []float64{0, 40} {
			s := spanFor(w, d)
			for _, id := range []string{s.deck, s.end, s.pier, s.shaft} {
				if id != "" && !slices.Contains(ids, id) {
					ids = append(ids, id)
				}
			}
		}
	}
	return ids
}
