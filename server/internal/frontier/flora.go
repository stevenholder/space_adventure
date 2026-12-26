package frontier

import (
	"encoding/binary"
	"math"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// Kind is one of the trees and rocks in flora.json. A tree is solid as an upright
// box, r wide each way and h high; a rock (ball) as a sphere of r.
type Kind struct {
	ID   string  `json:"id"`
	Ball bool    `json:"ball,omitempty"`
	R    float64 `json:"r"`
	H    float64 `json:"h,omitempty"`
	Min  float64 `json:"min"` // of its scale
	Max  float64 `json:"max"`
}

// The numbers of the kinds in flora.json.
const (
	pine = iota
	spruce
	broadleaf
	canopy
	palmfern
	mangrove
	acacia
	deadwood
	column
	boulder
	redrock
	mossrock
	fin
	shard
)

// Plant is one tree or rock: where on a face, which kind, how it is turned and how large.
type Plant struct {
	Face            uint8
	U, V            uint16
	Kind, Yaw, Size uint8
}

// Dir is where it stands. The same sum as in client/shared/Sim/Flora.cs.
func (p Plant) Dir() Vec {
	return terrain.Normalize(terrain.DirOf(int(p.Face), float64(p.U)/65535*2-1, float64(p.V)/65535*2-1))
}

func (k Kind) scale(p Plant) float64 { return k.Min + (k.Max-k.Min)*float64(p.Size)/255 }

// Reach is how far a plant is solid from its middle.
func (w *World) Reach(p Plant) float64 { k := w.kinds[p.Kind]; return k.R * k.scale(p) }

// Solid is what a body bumps into.
func (k Kind) Solid(p Plant, f *terrain.Fine) protocol.Collider {
	up, s := p.Dir(), k.scale(p)
	at, half, quat := up.Scale(f.Sample(up)), Vec{k.R * s, 0, 0}, [4]float64{0, 0, 0, 1}
	kind := uint8(protocol.ColliderSphere)
	if k.Ball {
		at = at.Add(up.Scale(k.R * s / 2))
	} else {
		kind = protocol.ColliderBox
		at = at.Add(up.Scale(k.H*s/2 - .4))
		half = Vec{k.R * s, k.H * s / 2, k.R * s}
		east, _, north := terrain.Tangent(up)
		sn, c := math.Sincos(float64(p.Yaw) / 256 * 2 * math.Pi)
		z := north.Scale(c).Add(east.Scale(sn))
		quat = terrain.QuatFromBasis(terrain.Cross(up, z), up, z)
	}
	return protocol.Collider{Kind: kind, Center: f3(at), Half: f3(half),
		Quat: [4]float32{float32(quat[0]), float32(quat[1]), float32(quat[2]), float32(quat[3])}}
}

func f3(v Vec) [3]float32 { return [3]float32{float32(v[0]), float32(v[1]), float32(v[2])} }

// grow plants the planet: woods in patches, thick where nobody builds and drives.
func (g *gen) grow(f *terrain.Fine) []Plant {
	const n = 900                          // tries along a face: one for each 8 to 9 m
	placed, spots := newIndex(60), []Vec{} // what stands at the places: no tree comes up through a tent
	for id, s := range g.Sites {
		fr, _ := g.where(id)
		for _, p := range s.Put {
			m := metres(fr.At(p.East, p.North))
			placed.add(len(spots), m, m, 8)
			spots = append(spots, m)
		}
	}
	rows := make([][]Plant, terrain.NumFaces*n)
	parallel(len(rows), func(i int) {
		face, row := i/n, i%n
		for col := range n {
			r := func(k uint64) float64 { return (hash(int64(row), int64(col), int64(face), 100+k) + 1) / 2 }
			u, v := (float64(col)+r(0))/n, (float64(row)+r(1))/n
			p := Plant{Face: uint8(face), U: uint16(u * 65535), V: uint16(v * 65535), Yaw: uint8(r(2) * 255.9), Size: uint8(r(3) * 255.9)}
			d := p.Dir()
			h := f.Sample(d) - Radius
			if h < .3 {
				continue
			}
			x, y := mapPoint(d)
			l := atlas(x, y, g.shelfAt(x, y))
			kind, chance := g.habitat(d, h, l)
			if chance < r(4) {
				continue
			}
			tree := kind < boulder
			room := 3.5 // to a road's edge or a pad's
			if !tree {
				room = 2.5 + g.kinds[kind].R*g.kinds[kind].Max
			}
			if kind == canopy {
				room = 9
			}
			m := metres(d)
			ok := true
			for _, b := range g.bedIndex.at(m) {
				if far, _ := g.beds[b].reach(m); far < room {
					ok = false
					break
				}
			}
			if !ok {
				continue
			}
			if w := f.WaterAt(d); w > 0 && w-Radius > h-.4 && kind != mangrove || w > 0 && w-Radius > h+.8 {
				continue
			}
			// how steep it is
			fr := FrameAt(d, 0)
			e, no := f.Sample(fr.At(2, 0))-f.Sample(fr.At(-2, 0)), f.Sample(fr.At(0, 2))-f.Sample(fr.At(0, -2))
			slope := math.Hypot(e, no) / 4
			if tree && slope > .75 || slope > 1.1 {
				continue
			}
			for _, c := range g.towns {
				if s := c.at.Sub(m).Len(); s < c.r { // inside a town only what its own plan puts there
					ok = false
				}
			}
			for _, i := range placed.at(m) {
				if spots[i].Sub(m).Len() < 8 {
					ok = false
				}
			}
			for _, b := range g.Bridges {
				if off, _ := toLine(m, metres(b.A.Dir), metres(b.B.Dir)); ok && off < b.Width/2+5 { // its top would come through the deck
					ok = false
				}
			}
			if ok {
				p.Kind = uint8(kind)
				rows[i] = append(rows[i], p)
			}
		}
	})
	var all []Plant
	for _, r := range rows {
		all = append(all, r...)
	}
	return all
}

// habitat is what grows at d, h metres over the sea, and how likely.
func (g *gen) habitat(d Vec, h float64, l land) (kind int, chance float64) {
	l = g.redden(d, l)
	if within(g.opens, d) > .5 {
		return pine, 0
	}
	wood := smooth(-.05, .35, noise(d, 340, 41)+.45*noise(d, 120, 42)) // 1 inside a wood, 0 on the meadows
	pick := (hash(int64(d[0]*1e6), int64(d[1]*1e6), int64(d[2]*1e6), 43) + 1) / 2
	stones := .010 + .07*smooth(.2, .55, noise(d, 150, 44))
	rocky := smooth(.3, .8, l.mountain)
	stones += .05 * rocky
	if l.polar < 60 {
		if pick < .7 {
			return shard, .010 + .05*smooth(.3, .7, noise(d, 90, 45))
		}
		return boulder, .004
	}
	if pick < stones/(stones+.30*wood+.012) {
		switch {
		case l.red > .5 && pick < .1*stones/(stones+.30*wood+.012):
			return fin, stones
		case l.red > .5:
			return redrock, stones
		case l.wet > .4:
			return mossrock, stones
		}
		return boulder, stones
	}
	pick = (hash(int64(d[0]*1e6), int64(d[1]*1e6), int64(d[2]*1e6), 46) + 1) / 2
	cold := l.polar < 900 || h > 150 || g.frost(d) > .4+.5*(pick-.5)
	switch {
	case h > 330:
		return pine, 0
	case cold:
		if pick < .6 {
			return spruce, .5*wood + .012
		}
		return pine, .5*wood + .012
	case l.red > .45:
		switch {
		case pick < .45:
			return acacia, .05*wood + .010
		case pick < .75:
			return column, .06*wood + .010
		}
		return deadwood, .03*wood + .008
	case l.wet > .4:
		if (l.coast < 260 || h < 5) && pick < .6 {
			return mangrove, .35*wood + .03
		}
		switch {
		case pick < .09:
			return canopy, .9*wood + .02
		case pick < .55:
			return palmfern, .55*wood + .02
		}
		return broadleaf, .55*wood + .02
	default: // the Compact's gold coast and hills
		switch {
		case pick < .55:
			return pine, .42*wood + .014
		case pick < .8:
			return acacia, .10*wood + .008
		}
		return broadleaf, .25*wood + .008
	}
}

// encodeFlora is the section `flora`.
func encodeFlora(all []Plant) []byte {
	b := binary.LittleEndian.AppendUint32(nil, uint32(len(all)))
	for _, p := range all {
		b = binary.LittleEndian.AppendUint16(b, p.U)
	}
	for _, p := range all {
		b = binary.LittleEndian.AppendUint16(b, p.V)
	}
	for _, p := range all {
		b = append(b, p.Face)
	}
	for _, p := range all {
		b = append(b, p.Kind)
	}
	for _, p := range all {
		b = append(b, p.Yaw)
	}
	for _, p := range all {
		b = append(b, p.Size)
	}
	return b
}

func decodeFlora(b []byte) []Plant {
	n := int(binary.LittleEndian.Uint32(b))
	b = b[4:]
	all := make([]Plant, n)
	for i := range all {
		all[i] = Plant{U: binary.LittleEndian.Uint16(b[2*i:]), V: binary.LittleEndian.Uint16(b[2*n+2*i:]),
			Face: b[4*n+i], Kind: b[5*n+i], Yaw: b[6*n+i], Size: b[7*n+i]}
	}
	return all
}
