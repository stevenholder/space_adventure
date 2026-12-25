package terrain

import (
	"embed"
	"encoding/binary"
	"math"
)

// FineSource is what a kept world file depends on here (internal/frontier).
//
//go:embed fine.go terrain.go
var FineSource embed.FS

// Fine is the ground and the water of a place with a world file (docs/FRONTIER.md
// "The world file"): a coarse lattice over each face, and a finer one in the blocks
// that have it. Mirrored in client/shared/Sim/FineGround.cs.
type Fine struct {
	N     int // cells along a face
	Block int // coarse cells along a block
	Sub   int // fine cells in a coarse one
	Low   float64
	High  float64

	Grid  [NumFaces][]uint16 // (N+1)^2, row-major as Radii
	Water [NumFaces][]uint16 // the same lattice: how high it stands, 0 for none
	Tiles map[int][]uint16   // (Block*Sub+1)^2 by TileKey
}

// FineNormalStep is how far apart, in metres, the points are that a normal is measured from.
const FineNormalStep = 3.0

// TileKey names a block: its face, row and column.
func (g *Fine) TileKey(face, row, col int) int {
	n := g.N / g.Block
	return (face*n+row)*n + col
}

// Radius is what a code stands for, metres from the centre.
func (g *Fine) Radius(code uint16) float64 { return g.Low + float64(code)/65535*(g.High-g.Low) }

// Code is the nearest code to a radius; never 0, which is "no water".
func (g *Fine) Code(r float64) uint16 {
	return uint16(math.Max(1, math.Min(65535, math.Round((r-g.Low)/(g.High-g.Low)*65535))))
}

// cell is the lattice cell of x in [0, n], and how far into it x is.
func cell(x float64, n int) (int, float64) {
	i := int(x)
	if i < 0 {
		i = 0
	}
	if i > n-1 {
		i = n - 1
	}
	return i, x - float64(i)
}

func bilinear(a, b, c, d, fu, fv float64) float64 {
	top := a + (b-a)*fu
	bot := c + (d-c)*fu
	return top + (bot-top)*fv
}

// Sample is the radius of the ground in direction d.
func (g *Fine) Sample(d Vec) float64 {
	face, u, v := FaceOf(d)
	x, y := (u+1)*0.5*float64(g.N), (v+1)*0.5*float64(g.N)
	c, fu := cell(x, g.N)
	r, fv := cell(y, g.N)
	if t := g.Tiles[g.TileKey(face, r/g.Block, c/g.Block)]; t != nil {
		m := g.Block * g.Sub
		c, fu = cell((x-float64(c/g.Block*g.Block))*float64(g.Sub), m)
		r, fv = cell((y-float64(r/g.Block*g.Block))*float64(g.Sub), m)
		i := r*(m+1) + c
		return bilinear(g.Radius(t[i]), g.Radius(t[i+1]), g.Radius(t[i+m+1]), g.Radius(t[i+m+2]), fu, fv)
	}
	t, i := g.Grid[face], r*(g.N+1)+c
	return bilinear(g.Radius(t[i]), g.Radius(t[i+1]), g.Radius(t[i+g.N+1]), g.Radius(t[i+g.N+2]), fu, fv)
}

// WaterAt is the radius the water stands at in direction d, 0 where there is none.
func (g *Fine) WaterAt(d Vec) float64 {
	face, u, v := FaceOf(d)
	c, fu := cell((u+1)*0.5*float64(g.N), g.N)
	r, fv := cell((v+1)*0.5*float64(g.N), g.N)
	t, i := g.Water[face], r*(g.N+1)+c
	p, q, s, w := t[i], t[i+1], t[i+g.N+1], t[i+g.N+2]
	if p == 0 || q == 0 || s == 0 || w == 0 {
		return 0
	}
	return bilinear(g.Radius(p), g.Radius(q), g.Radius(s), g.Radius(w), fu, fv)
}

// WithFine is the field of a place with a world file: everything is sampled from
// g, and the coarse lattice of the wire is taken from it.
func WithFine(g *Fine, seed uint64, datum, sea float64) *Field {
	f := &Field{Seed: seed, datum: datum, Sea: sea, Fine: g}
	for face := range NumFaces {
		for row := range FaceGrid {
			for col := range FaceGrid {
				d := Normalize(DirOf(face, 2*float64(col)/(FaceGrid-1)-1, 2*float64(row)/(FaceGrid-1)-1))
				f.Radii[face][row*FaceGrid+col] = math.Max(datum-wireBelow, math.Min(datum+wireAbove, g.Sample(d)))
			}
		}
	}
	return f
}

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

// pack writes a square of heights as what a plane through the neighbours misses,
// low bytes before high ones: that is what gzip can do something with.
func pack(b []byte, t []uint16, w int) []byte {
	at := len(b)
	b = append(b, make([]byte, 2*len(t))...)
	for i, v := range t {
		var left, up, both uint16
		if i%w > 0 {
			left = t[i-1]
		}
		if i >= w {
			up = t[i-w]
			if i%w > 0 {
				both = t[i-w-1]
			}
		}
		e := v - (left + up - both)
		b[at+i], b[at+len(t)+i] = byte(e), byte(e>>8)
	}
	return b
}

func unpack(b []byte, w int) ([]uint16, []byte) {
	n := w * w
	t := make([]uint16, n)
	for i := range t {
		var left, up, both uint16
		if i%w > 0 {
			left = t[i-1]
		}
		if i >= w {
			up = t[i-w]
			if i%w > 0 {
				both = t[i-w-1]
			}
		}
		t[i] = uint16(b[i]) | uint16(b[n+i])<<8
		t[i] += left + up - both
	}
	return t, b[2*n:]
}

// EncodeGround is the section `ground`.
func (g *Fine) EncodeGround(datum float64) []byte {
	b := binary.LittleEndian.AppendUint64(nil, math.Float64bits(datum))
	b = binary.LittleEndian.AppendUint64(b, math.Float64bits(g.Low))
	b = binary.LittleEndian.AppendUint64(b, math.Float64bits(g.High))
	for _, v := range []int{g.N, g.Block, g.Sub} {
		b = binary.LittleEndian.AppendUint16(b, uint16(v))
	}
	b = binary.LittleEndian.AppendUint32(b, uint32(len(g.Tiles)))
	for _, t := range g.Grid {
		b = pack(b, t, g.N+1)
	}
	blocks := g.N / g.Block
	for key := range NumFaces * blocks * blocks { // in order: the same ground is the same file
		if t := g.Tiles[key]; t != nil {
			b = pack(binary.LittleEndian.AppendUint32(b, uint32(key)), t, g.Block*g.Sub+1)
		}
	}
	return b
}

// EncodeWater is the section `water`.
func (g *Fine) EncodeWater() (b []byte) {
	for _, t := range g.Water {
		b = pack(b, t, g.N+1)
	}
	return b
}

// DecodeFine reads both sections back, for the file in the cache.
func DecodeFine(ground, water []byte) (g *Fine, datum float64, err error) {
	defer func() {
		if recover() != nil { // cut short
			g, err = nil, ErrBadTerrain
		}
	}()
	f64 := func(at int) float64 { return math.Float64frombits(binary.LittleEndian.Uint64(ground[at:])) }
	u16 := func(at int) int { return int(binary.LittleEndian.Uint16(ground[at:])) }
	g = &Fine{Low: f64(8), High: f64(16), N: u16(24), Block: u16(26), Sub: u16(28), Tiles: map[int][]uint16{}}
	count, b := binary.LittleEndian.Uint32(ground[30:]), ground[34:]
	if g.N == 0 || g.Block == 0 || g.Sub == 0 || g.N%g.Block != 0 {
		return nil, 0, ErrBadTerrain
	}
	for i := range g.Grid {
		g.Grid[i], b = unpack(b, g.N+1)
		g.Water[i], water = unpack(water, g.N+1)
	}
	for range count {
		key := int(binary.LittleEndian.Uint32(b))
		g.Tiles[key], b = unpack(b[4:], g.Block*g.Sub+1)
	}
	return g, f64(0), nil
}
