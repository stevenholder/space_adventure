// Package frontier makes the 5 km Contested Frontier (docs/FRONTIER.md) from its
// plan in server/data/frontier: the ground with its roads, rivers and levelled
// sites, and the world file that the client downloads.
package frontier

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"math"
	"slices"
	"strings"

	"space-adventure/server/internal/terrain"
)

type Vec = terrain.Vec

// Radius is the datum, which is also the sea's surface.
const Radius = 5000.0

// Node is a place of the strategic map.
type Node struct {
	ID     string  `json:"id"`
	Name   string  `json:"name"`
	Type   string  `json:"type"`
	Owner  string  `json:"owner"`
	Lon    float64 `json:"lon"`
	Lat    float64 `json:"lat"`
	Height float64 `json:"height"`
}

type Edge struct {
	A    string `json:"a"`
	B    string `json:"b"`
	Type string `json:"type"` // road, track, trail
}

// Local is a hamlet, a mine, a cave: a place that nobody holds.
type Local struct {
	ID     string  `json:"id"`
	Type   string  `json:"type"`
	Lon    float64 `json:"lon"`
	Lat    float64 `json:"lat"`
	Via    string  `json:"via"`
	Access string  `json:"access"`
	Label  string  `json:"label"`
	Height float64 `json:"height,omitempty"` // of its middle over the sea; without it, as the land is
}

// Layout is the measured plan of one place, metres east and north of its node.
type Layout struct {
	Span    float64                `json:"span"`
	Pads    [][]any                `json:"pads"` // name, east, north, width, depth, height
	Links   map[string][][]float64 `json:"links"`
	Lanes   [][]any                `json:"lanes"`
	Heights bool                   `json:"heights"` // links and lanes carry a third number, metres over the node
	Banks   [][3]float64           `json:"banks"`
	Bridge  []float64              `json:"bridge"` // where on its east-west axis the road is a bridge
	Apron   [][2]float64           `json:"apron"`
	Bank    [][2]float64           `json:"bank"`
	Fall    [2]float64             `json:"fall"` // the slope it lies on, metres of rise to a metre east and north
}

// Site is what somebody laid out by hand, sites/<ID>.json; it goes before the layout.
type Site struct {
	Level []Level `json:"level"`
	Cut   []Cut   `json:"cut"`
	Roads []struct {
		Width  float64      `json:"width"`
		Points [][3]float64 `json:"points"`
	} `json:"roads"`
	Put []struct {
		ID          string
		East, North float64
	} `json:"put"`
	Frost float64 `json:"frost"` // metres round the node where the ground is snow all year
	Open  float64 `json:"open"`  // metres round the node where no tree grows and the grass is dry
	Rust  float64 `json:"rust"`  // metres round the node where the ground and the cliffs are the red of the League
	Trod  []Trod  `json:"trod"`
}

// Trod is where feet and wheels keep the ground bare, for the eye only: a strip along points,
// round at its ends.
type Trod struct {
	Width  float64      `json:"width"`
	Points [][2]float64 `json:"points"`
}

// Level is a flat pad: height is metres over the node, yaw turns north to east.
type Level struct {
	East, North, Width, Depth, Height, Yaw float64

	Slope float64 // how steep the ground runs from its edge; .65 if left out
}

// Cut is a channel along points, or the inside of a polygon: depth and water are
// metres over the node, a missing water leaves it dry.
type Cut struct {
	Points  [][2]float64 `json:"points"`
	Polygon [][2]float64 `json:"polygon"`
	Width   float64      `json:"width"`
	Depth   float64      `json:"depth"`
	Water   *float64     `json:"water"`
	Wall    float64      `json:"wall"` // metres its sides rise for each metre away from it; 2.5 if left out
}

type Plan struct {
	Nodes   []Node  `json:"nodes"`
	Edges   []Edge  `json:"edges"`
	Locals  []Local `json:"sites"`
	Layouts map[string]*Layout
	Sites   map[string]*Site

	node  map[string]*Node
	kinds []Kind
}

// Load reads the plan from server/data/frontier.
func Load(fsys fs.FS) (*Plan, error) {
	p := &Plan{Sites: map[string]*Site{}, node: map[string]*Node{}}
	read := func(name string, v any) error {
		raw, err := fs.ReadFile(fsys, name)
		if err == nil {
			err = json.Unmarshal(raw, v)
		}
		if err != nil {
			return fmt.Errorf("frontier: %s: %w", name, err)
		}
		return nil
	}
	if err := read("world.json", p); err != nil {
		return nil, err
	}
	if err := read("layouts.json", &p.Layouts); err != nil {
		return nil, err
	}
	if err := read("flora.json", &p.kinds); err != nil {
		return nil, err
	}
	for i := range p.Nodes {
		p.node[p.Nodes[i].ID] = &p.Nodes[i]
	}
	names, _ := fs.Glob(fsys, "sites/*.json")
	for _, name := range names {
		s := &Site{}
		if err := read(name, s); err != nil {
			return nil, err
		}
		id := strings.TrimSuffix(name[len("sites/"):], ".json")
		if p.node[id] == nil && !slices.ContainsFunc(p.Locals, func(l Local) bool { return l.ID == id }) {
			return nil, fmt.Errorf("frontier: %s: no such place", name)
		}
		p.Sites[id] = s
	}
	for _, e := range p.Edges {
		if p.node[e.A] == nil || p.node[e.B] == nil {
			return nil, fmt.Errorf("frontier: edge %s-%s: no such node", e.A, e.B)
		}
	}
	return p, nil
}

const deg = math.Pi / 180

// Dir is the direction of a point on the map.
func Dir(lon, lat float64) Vec {
	return Vec{math.Cos(lat*deg) * math.Sin(lon*deg), math.Cos(lat*deg) * math.Cos(lon*deg), math.Sin(lat * deg)}
}

// Frame is the ground around a place: its middle, which way is east and north, and how far
// from the planet's middle its metres are measured.
type Frame struct {
	Up, East, North Vec
	R               float64
}

// FrameAt measures its metres at height over the sea, as a zone does for what stands there
// (defs.Zone.Level): a pad must lie under its building.
func FrameAt(d Vec, height float64) Frame {
	e, u, n := terrain.Tangent(d)
	return Frame{u, e, n, Radius + height}
}

// At is the direction of a point e metres to the east and n to the north.
func (f Frame) At(e, n float64) Vec {
	return terrain.Normalize(f.Up.Scale(f.R).Add(f.East.Scale(e)).Add(f.North.Scale(n)))
}

// Local is the inverse of At, for what is less than a quarter of the way round.
func (f Frame) Local(d Vec) (e, n float64) {
	k := f.R / d.Dot(f.Up)
	return d.Dot(f.East) * k, d.Dot(f.North) * k
}

func (p *Plan) frame(id string) Frame { n := p.node[id]; return FrameAt(Dir(n.Lon, n.Lat), n.Height) }

func num(v any) float64 { f, _ := v.(float64); return f }

func arc(a, b Vec) float64 {
	return Radius * 2 * math.Asin(math.Min(1, a.Sub(b).Len()/2))
}

func smooth(lo, hi, x float64) float64 {
	t := math.Max(0, math.Min(1, (x-lo)/(hi-lo)))
	return t * t * (3 - 2*t)
}

func lerp(a, b, t float64) float64 { return a + (b-a)*t }
