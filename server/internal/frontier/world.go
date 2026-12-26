package frontier

import (
	"bytes"
	"compress/gzip"
	"crypto/sha256"
	"embed"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"maps"
	"math"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"sync"
	"time"

	"space-adventure/server/data"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

// World is the finished planet: what the server stands on, and most of the file
// that the client downloads.
type World struct {
	*Plan
	Fine    *terrain.Fine
	Flora   []Plant
	Bridges []Bridge
	ways    []*Way
	base    []byte // the sections made here, gzipped
}

// Open is the planet of this program's own plan. Once in a process.
var Open = sync.OnceValues(func() (*World, error) { return Of(data.Frontier()) })

// Of makes the planet of a plan, or reads it from the cache of an earlier start of the
// same generator (SA_PACK_DIR, else the user's cache folder).
func Of(plan fs.FS) (*World, error) {
	p, err := Load(plan)
	if err != nil {
		return nil, err
	}
	name := cacheName(plan)
	if name != "" {
		defer wait(name)()
		if base, err := os.ReadFile(name); err == nil {
			w := &World{Plan: p, base: base}
			if err := w.read(); err == nil {
				return w, nil
			}
			log.Printf("frontier: %s is damaged, making it again", name)
		}
	}
	start := time.Now()
	g := newGen(p)
	w := &World{Plan: p, Fine: g.lattice()}
	w.Flora = g.grow(w.Fine)
	outline, err := json.Marshal(g.outline())
	if err != nil {
		return nil, err
	}
	w.base = pressed(append([]byte("SAP1"), sections(
		section{"ground", w.Fine.EncodeGround(Radius)},
		section{"water", w.Fine.EncodeWater()},
		section{"cover", g.cover()},
		section{"flora", encodeFlora(w.Flora)},
		section{"plan", outline},
	)...))
	if w.Bridges, w.ways, err = ways(outline); err != nil {
		return nil, err
	}
	log.Printf("frontier: made in %.1f s, %d plants, %.1f MB", time.Since(start).Seconds(), len(w.Flora), float64(len(w.base))/1e6)
	if name != "" {
		if err := keep(name, w.base); err != nil {
			log.Printf("frontier: not cached: %v", err) // the next start makes it again
		}
	}
	return w, nil
}

// source is this generator: another one makes another planet.
//
//go:embed *.go
var source embed.FS

// cacheName is the file for what this generator makes of this plan; "" without a place for it.
func cacheName(plan fs.FS) string {
	dir := os.Getenv("SA_PACK_DIR")
	if dir == "" {
		d, err := os.UserCacheDir()
		if err != nil {
			return ""
		}
		dir = filepath.Join(d, "space-adventure")
	}
	h := sha256.New()
	for i, f := range []fs.FS{source, terrain.FineSource, plan} {
		err := fs.WalkDir(f, ".", func(path string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() || strings.HasSuffix(path, "_test.go") || i == 2 && !planned(path) {
				return err
			}
			b, err := fs.ReadFile(f, path)
			fmt.Fprintf(h, "%s %d ", path, len(b))
			h.Write(b)
			return err
		})
		if err != nil {
			return ""
		}
	}
	fmt.Fprint(h, runtime.GOARCH) // it may round differently
	return filepath.Join(dir, "frontier-"+hex.EncodeToString(h.Sum(nil))[:24]+".gz")
}

// planned is whether Load reads that file of a plan.
func planned(path string) bool {
	return path == "world.json" || path == "layouts.json" || path == "flora.json" || strings.HasPrefix(path, "sites/")
}

// wait lets one program make the planet and the others, such as the tests that go
// with it, find it made. It gives up on one that died.
func wait(name string) (done func()) {
	lock := name + ".lock"
	_ = os.MkdirAll(filepath.Dir(name), 0o755)
	for {
		err := os.Mkdir(lock, 0o755)
		if err == nil {
			break
		}
		if !errors.Is(err, fs.ErrExist) {
			return func() {} // nowhere to keep it
		}
		if i, err := os.Stat(lock); err == nil && time.Since(i.ModTime()) > 5*time.Minute {
			os.Remove(lock)
		}
		time.Sleep(100 * time.Millisecond)
	}
	return func() { os.Remove(lock) }
}

// keep writes the file whole or not at all, and forgets those of older generators.
func keep(name string, b []byte) error {
	dir := filepath.Dir(name)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(dir, "frontier-*.tmp")
	if err != nil {
		return err
	}
	_, err = tmp.Write(b)
	if err = errors.Join(err, tmp.Close()); err == nil {
		err = os.Rename(tmp.Name(), name)
	}
	if err != nil {
		os.Remove(tmp.Name())
		return err
	}
	old, _ := filepath.Glob(filepath.Join(dir, "frontier-*.gz"))
	for _, o := range old {
		if i, err := os.Stat(o); err == nil && time.Since(i.ModTime()) > 24*time.Hour {
			os.Remove(o)
		}
	}
	return nil
}

type section struct {
	name string
	body []byte
}

func sections(all ...section) (b []byte) {
	for _, s := range all {
		b = append(append(b, byte(len(s.name))), s.name...)
		b = append(binary.LittleEndian.AppendUint32(b, uint32(len(s.body))), s.body...)
	}
	return b
}

func pressed(b []byte) []byte {
	var out bytes.Buffer
	z, _ := gzip.NewWriterLevel(&out, 7)
	_, _ = z.Write(b)
	_ = z.Close()
	return out.Bytes()
}

// Pack is the whole file, with what the server stood on the ground.
func (w *World) Pack(cs []protocol.Collider, ps []protocol.Prop) (file []byte, sha string) {
	count := func(n int) []byte { return binary.LittleEndian.AppendUint32(nil, uint32(n)) }
	var rows, props []byte
	for i := 0; i < len(cs); i += 1000 { // as in the messages, but for the count
		rows = append(rows, protocol.EncodeColliders(protocol.Colliders{List: cs[i:min(len(cs), i+1000)]})[4:]...)
	}
	for i := 0; i < len(ps); i += 1000 {
		props = append(props, protocol.EncodeProps(protocol.Props{List: ps[i:min(len(ps), i+1000)]})[4:]...)
	}
	file = append(append([]byte(nil), w.base...), pressed(sections( // a second gzip member
		section{"colliders", append(count(len(cs)), rows...)},
		section{"props", append(count(len(ps)), props...)}))...)
	sum := sha256.Sum256(file)
	return file, hex.EncodeToString(sum[:])
}

// ReadPack takes a file apart.
func ReadPack(file []byte) (map[string][]byte, error) {
	z, err := gzip.NewReader(bytes.NewReader(file))
	if err != nil {
		return nil, err
	}
	b, err := io.ReadAll(z)
	if err != nil {
		return nil, err
	}
	if len(b) < 4 || string(b[:4]) != "SAP1" {
		return nil, errors.New("not a world file")
	}
	out := map[string][]byte{}
	for b = b[4:]; len(b) > 0; {
		n := int(b[0])
		if len(b) < 5+n {
			return nil, io.ErrUnexpectedEOF
		}
		size := int(binary.LittleEndian.Uint32(b[1+n:]))
		if len(b) < 5+n+size {
			return nil, io.ErrUnexpectedEOF
		}
		out[string(b[1:1+n])], b = b[5+n:5+n+size], b[5+n+size:]
	}
	return out, nil
}

func (w *World) read() error {
	s, err := ReadPack(w.base)
	if err != nil {
		return err
	}
	if w.Fine, _, err = terrain.DecodeFine(s["ground"], s["water"]); err != nil {
		return fmt.Errorf("ground: %w", err)
	}
	if len(s["flora"]) < 4 {
		return errors.New("no flora")
	}
	w.Flora = decodeFlora(s["flora"])
	w.Bridges, w.ways, err = ways(s["plan"])
	return err
}

// ways reads them and their bridges from the section `plan`: the same from the cache as made new.
func ways(plan []byte) (all []Bridge, ws []*Way, err error) {
	var o struct {
		Bridges []outSpan
		Ways    []outWay
	}
	if err = json.Unmarshal(plan, &o); err != nil {
		return nil, nil, fmt.Errorf("plan: %w", err)
	}
	points := func(l []float64) (pts []Point) {
		for i := 0; i+2 < len(l); i += 3 {
			pts = append(pts, Point{Dir(l[i], l[i+1]), l[i+2]})
		}
		return pts
	}
	for _, b := range o.Bridges {
		p := points(b.Line)
		all = append(all, Bridge{b.Way, p[0], p[1], b.Width, b.Water})
	}
	for _, w := range o.Ways {
		if w.Kind == "yard" || w.Kind == "foot" { // bare ground, no way to anywhere
			continue
		}
		ws = append(ws, &Way{ID: w.ID, Kind: w.Kind, Width: w.Width, Points: points(w.Line)})
	}
	return all, ws, nil
}

// Ways are the roads, tracks, trails and paths, and the lanes of the places.
func (w *World) Ways() []*Way { return w.ways }

// Field is the ground as the server uses it.
func (w *World) Field(seed uint64) *terrain.Field {
	return terrain.WithFine(w.Fine, seed, Radius, Radius)
}

// Solids are the trees and rocks, as things to bump into.
func (w *World) Solids() []protocol.Collider {
	out := make([]protocol.Collider, len(w.Flora))
	parallel(len(w.Flora)/4096+1, func(k int) {
		for i := k * 4096; i < min(len(w.Flora), (k+1)*4096); i++ {
			out[i] = w.kinds[w.Flora[i].Kind].Solid(w.Flora[i], w.Fine)
		}
	})
	return out
}

// Outline is the section `plan`: what the client draws and names.
type Outline struct {
	Nodes   []Node    `json:"nodes"`
	Sites   []outSite `json:"sites"`
	Ways    []outWay  `json:"ways"`
	Bridges []outSpan `json:"bridges"`
	Flora   []Kind    `json:"flora"`
}

type outSite struct {
	Local
	Height float64 `json:"height"`
}

// outWay is a road as it lies: longitude, latitude and metres over the sea of each point, one after the other.
type outWay struct {
	ID    string    `json:"id"`
	Kind  string    `json:"kind"`
	Width float64   `json:"width"`
	Line  []float64 `json:"line"`
}

type outSpan struct {
	Way   string    `json:"way"`
	Width float64   `json:"width"`
	Line  []float64 `json:"line"` // both ends
	Water float64   `json:"water"`
}

// Outline is what the file says of its places and roads.
func (w *World) Outline() (o Outline, err error) {
	s, err := ReadPack(w.base)
	if err == nil {
		err = json.Unmarshal(s["plan"], &o)
	}
	return o, err
}

// Points are the points of a way again.
func (w outWay) Points() (pts []Point) {
	for i := 0; i+2 < len(w.Line); i += 3 {
		pts = append(pts, Point{Dir(w.Line[i], w.Line[i+1]), w.Line[i+2]})
	}
	return pts
}

func line(pts ...Point) (out []float64) {
	r := func(v, k float64) float64 { return math.Round(v*k) / k }
	for _, p := range pts {
		out = append(out, r(math.Atan2(p.Dir[0], p.Dir[1])/deg, 1e5), r(math.Asin(math.Max(-1, math.Min(1, p.Dir[2])))/deg, 1e5), r(p.H, 100))
	}
	return out
}

func (g *gen) outline() (o Outline) {
	o.Nodes, o.Flora = g.Nodes, g.kinds
	for _, l := range g.Locals {
		o.Sites = append(o.Sites, outSite{l, math.Round(g.localH[l.ID]*100) / 100})
	}
	for _, w := range append(g.ways[:len(g.ways):len(g.ways)], g.lanes...) {
		var pts []Point
		for i, p := range w.Points {
			if w.Kind == "lane" || i%2 == 0 || i == len(w.Points)-1 || slices.ContainsFunc(g.Bridges, func(b Bridge) bool { return b.Way == w.ID && (b.A == p || b.B == p) }) {
				pts = append(pts, p)
			}
		}
		o.Ways = append(o.Ways, outWay{w.ID, w.Kind, w.Width, line(pts...)})
	}
	for _, id := range slices.Sorted(maps.Keys(g.Sites)) {
		f, h := g.where(id)
		for _, t := range g.Sites[id].Trod {
			kind := "foot"
			if t.Width > 3 {
				kind = "yard"
			}
			var pts []Point
			for _, p := range t.Points {
				pts = append(pts, Point{f.At(p[0], p[1]), h})
			}
			o.Ways = append(o.Ways, outWay{id, kind, t.Width, line(pts...)})
		}
	}
	for _, b := range g.Bridges {
		o.Bridges = append(o.Bridges, outSpan{b.Way, b.Width, line(b.A, b.B), math.Max(-99, math.Round(b.Water*100)/100)})
	}
	return o
}

// frost is 1 where a site has snow all year, and 0 well outside of it: its edge is 150 m of thinning
// snow, and wanders, so that it is no ring.
func (g *gen) frost(d Vec) float64 { return within(g.frosts, d) }

// within is 1 inside the rings of places, r metres round each, thinning out over 150 m.
func within(places []town, d Vec) (in float64) {
	m := metres(d)
	for _, f := range places {
		if far := f.at.Sub(m).Len(); far < f.r+260 {
			in = math.Max(in, smooth(f.r+150, f.r, far+70*noise(d, 160, 47)+30*noise(d, 50, 48)))
		}
	}
	return in
}

// redden makes the land red and dry, or open and golden, where a site says so.
func (g *gen) redden(d Vec, l land) land {
	if k := within(g.rusts, d); k > 0 {
		l.red, l.wet = math.Max(l.red, .95*k), l.wet*(1-.85*k)
	}
	if k := within(g.opens, d); k > 0 {
		l.wet *= 1 - .75*k
	}
	return l
}

// cover is how wet, how red and how cold the land is, for its colours.
func (g *gen) cover() []byte {
	const n = latticeN + 1
	const all = terrain.NumFaces * n * n
	b := make([]byte, all*3)
	parallel(terrain.NumFaces*n, func(i int) {
		face, row := i/n, i%n
		for col := range n {
			d := terrain.Normalize(terrain.DirOf(face, 2*float64(col)/latticeN-1, 2*float64(row)/latticeN-1))
			x, y := mapPoint(d)
			l := g.redden(d, atlas(x, y, 0))
			k := face*n*n + row*n + col
			b[k], b[all+k], b[2*all+k] = uint8(l.wet*255), uint8(l.red*255), uint8(255*math.Max(smooth(900, 0, l.polar), g.frost(d)))
		}
	})
	return b
}
