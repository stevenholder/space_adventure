package frontier

import (
	"fmt"
	"math"
	"os"
	"slices"
	"strings"
	"sync"
	"testing"

	"space-adventure/server/data"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

var made = sync.OnceValues(func() (*gen, *terrain.Fine) {
	p, err := Load(data.Frontier())
	if err != nil {
		panic(err)
	}
	g := newGen(p)
	return g, g.lattice()
})

// Every place stands on dry, level ground at the height the plan gives it.
func TestPlacesAreDryAndLevel(t *testing.T) {
	t.Parallel()
	g, f := made()
	field := terrain.WithFine(f, 1, Radius, Radius)
	for _, n := range g.Nodes {
		if n.ID == "X1" || g.Layouts[n.ID].Heights {
			continue // a bridge, or a road over the plan's zero
		}
		d := g.frame(n.ID).Up
		if h := f.Sample(d) - Radius; math.Abs(h-n.Height) > 3 {
			t.Errorf("%s %s: ground at %.1f m, plan says %.1f", n.ID, n.Name, h, n.Height)
		}
		if w := field.WaterDepth(d); w > 0 {
			t.Errorf("%s %s: %.1f m under water", n.ID, n.Name, w)
		}
	}
	for _, l := range g.Locals {
		d := Dir(l.Lon, l.Lat)
		if w := field.WaterDepth(d); w > 0 {
			t.Errorf("%s: %.1f m under water", l.ID, w)
		}
		if s := field.Slope(d) / deg; s > 18 {
			t.Errorf("%s: slope %.0f degrees", l.ID, s)
		}
	}
}

// A truck can drive every road: on its ground, not too steep along, not leaning,
// and not wet, but for where there is a bridge.
func TestRoadsCanBeDriven(t *testing.T) {
	t.Parallel()
	g, f := made()
	field := terrain.WithFine(f, 1, Radius, Radius)
	onBridge := func(id string, d Vec) bool {
		for site, s := range g.Sites { // a city brings its own
			if g.node[site] == nil {
				continue
			}
			f := g.frame(site)
			for _, p := range s.Put {
				if (strings.Contains(p.ID, "bridge") || strings.Contains(p.ID, "viaduct") || strings.Contains(p.ID, "boardwalk_long")) && arc(d, f.At(p.East, p.North)) < 66 {
					return true
				}
			}
		}
		for _, b := range g.Bridges {
			if b.Way == id {
				if s, _ := toLine(metres(d), metres(b.A.Dir), metres(b.B.Dir)); s < 14 {
					return true
				}
			}
		}
		return false
	}
	bad := map[string]int{}
	where := map[string]string{}
	for _, w := range g.ways {
		for i, p := range w.Points[:len(w.Points)-1] {
			q := w.Points[i+1]
			if onBridge(w.ID, p.Dir) {
				continue
			}
			run := math.Max(1, arc(p.Dir, q.Dir))
			if s := math.Abs(q.H-p.H) / run; s > grades[w.Kind]*1.5+.03 {
				bad["steep "+w.Kind+" "+w.ID]++
			}
			if h := f.Sample(p.Dir) - Radius; math.Abs(h-p.H) > 2 {
				x, y := math.Atan2(p.Dir[0], p.Dir[1])/deg, math.Asin(p.Dir[2])/deg
				where["off its bed "+w.Kind+" "+w.ID] = fmt.Sprintf("%d/%d %.2f,%.2f ground %.1f way %.1f", i, len(w.Points), x, y, h, p.H)
				bad["off its bed "+w.Kind+" "+w.ID]++
			}
			if field.WaterDepth(p.Dir) > .2 {
				bad["wet "+w.Kind+" "+w.ID]++
				where["wet "+w.Kind+" "+w.ID] = fmt.Sprintf("%.3f,%.3f way %.1f", math.Atan2(p.Dir[0], p.Dir[1])/deg, math.Asin(p.Dir[2])/deg, p.H)
			}
		}
	}
	for k, n := range bad {
		// Where two pads or two ways of the plan meet at different heights a few points give way.
		allowed := 5
		if strings.Contains(k, " trail ") {
			allowed = 30 // the stairs of the crossings
		} else if strings.Contains(k, " road ") {
			allowed = 2
		}
		if n > allowed {
			t.Errorf("%s: %d points %s", k, n, where[k])
		} else {
			t.Logf("%s: %d points %s", k, n, where[k])
		}
	}
	for _, b := range g.Bridges {
		t.Logf("bridge %s %.0f m, %.1f over the water", b.Way, arc(b.A.Dir, b.B.Dir), math.Min(b.A.H, b.B.H)-b.Water)
	}
}

// Two faces agree on the edge they share, and so do two blocks.
func TestNoSeams(t *testing.T) {
	t.Parallel()
	_, f := made()
	for i := range 40000 {
		s, c := math.Sincos(float64(i) * 2.399963)
		z := 1 - 2*(float64(i)+.5)/40000
		r := math.Sqrt(1 - z*z)
		d := Vec{r * c, r * s, z}
		face, u, v := terrain.FaceOf(d)
		// on the lattice's line between two blocks, or two faces
		u = math.Round((u+1)*16)/16 - 1
		a := terrain.Normalize(terrain.DirOf(face, u-1e-7, v))
		b := terrain.Normalize(terrain.DirOf(face, u+1e-7, v))
		if x, y := f.Sample(a), f.Sample(b); math.Abs(x-y) > .06 {
			t.Fatalf("a step of %.2f m at %v", x-y, d)
		}
	}
}

func TestFineRoundTrip(t *testing.T) {
	t.Parallel()
	_, f := made()
	g, datum, err := terrain.DecodeFine(f.EncodeGround(Radius), f.EncodeWater())
	if err != nil || datum != Radius || len(g.Tiles) != len(f.Tiles) {
		t.Fatal(err, datum)
	}
	for i := range 2000 {
		s, c := math.Sincos(float64(i) * 2.4)
		z := 1 - float64(i)/1000
		d := terrain.Normalize(Vec{c, s, z})
		if g.Sample(d) != f.Sample(d) || g.WaterAt(d) != f.WaterAt(d) {
			t.Fatal("not the same at", d)
		}
	}
}

// The file of one start is the file of the next, and holds what the server has.
func TestMain(m *testing.M) { // not what an earlier run left
	dir, err := os.MkdirTemp("", "frontier")
	if err != nil {
		panic(err)
	}
	os.Setenv("SA_PACK_DIR", dir)
	code := m.Run()
	os.RemoveAll(dir)
	os.Exit(code)
}

func TestPack(t *testing.T) {
	t.Parallel()
	w, err := Open()
	if err != nil {
		t.Fatal(err)
	}
	solids := w.Solids()
	file, sha := w.Pack(solids[:3000], []protocol.Prop{{Asset: "x", Scale: 1}})
	if _, again := w.Pack(solids[:3000], []protocol.Prop{{Asset: "x", Scale: 1}}); again != sha {
		t.Fatal("the same world is another file")
	}
	s, err := ReadPack(file)
	if err != nil {
		t.Fatal(err)
	}
	size := map[string]int{}
	for k, v := range s {
		size[k] = len(v)
	}
	t.Logf("%.1f MB, %d plants, %v", float64(len(file))/1e6, len(w.Flora), size)
	c := &World{Plan: w.Plan, base: file}
	if err := c.read(); err != nil {
		t.Fatal(err)
	}
	if !slices.Equal(c.Flora, w.Flora) || !slices.Equal(c.Solids(), solids) {
		t.Fatal("not the same trees")
	}
	count := map[string]int{}
	for _, p := range w.Flora {
		count[w.kinds[p.Kind].ID]++
	}
	t.Log(count)
}

// A place with "frost" lies in snow one with "rust" in red dust, one with "open" has no trees, and that changes no colour and no tree of any other place.
func TestFrostStaysHome(t *testing.T) {
	t.Parallel()
	g, _ := made()
	bare := *g
	bare.frosts, bare.rusts, bare.opens = nil, nil, nil
	if len(g.frosts) == 0 || len(g.rusts) == 0 || len(g.opens) == 0 {
		t.Fatal("no place has frost, or none has rust, or none is open")
	}
	home := func(d Vec) bool {
		for _, f := range slices.Concat(g.frosts, g.rusts, g.opens) {
			if f.at.Sub(metres(d)).Len() < f.r+260 {
				return true
			}
		}
		return false
	}
	const n = latticeN + 1
	with, without, changed := g.cover(), bare.cover(), 0
	for i := range terrain.NumFaces * n * n {
		d := terrain.Normalize(terrain.DirOf(i/n/n, 2*float64(i%n)/latticeN-1, 2*float64(i/n%n)/latticeN-1))
		for k := range 3 {
			if j := k*terrain.NumFaces*n*n + i; with[j] != without[j] {
				if changed++; !home(d) {
					t.Fatalf("frost changes the land %.0f m from its place", g.frosts[0].at.Sub(metres(d)).Len())
				}
			}
		}
		if x, y := mapPoint(d); i%7 == 0 && !home(d) {
			l := atlas(x, y, 0)
			k, c := g.habitat(d, 20, l)
			if k2, c2 := bare.habitat(d, 20, l); k != k2 || c != c2 {
				t.Fatalf("frost changes the trees %.0f m from its place", g.frosts[0].at.Sub(metres(d)).Len())
			}
		}
	}
	for _, f := range g.frosts {
		if c := g.frost(terrain.Normalize(f.at)); c != 1 || changed == 0 {
			t.Errorf("no snow in the middle of it: %v, %d changed", c, changed)
		}
	}
}
