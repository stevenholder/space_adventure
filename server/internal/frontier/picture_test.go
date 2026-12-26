package frontier

import (
	"fmt"
	"image"
	"image/color"
	"image/png"
	"math"
	"os"
	"strings"
	"testing"
	"time"

	"space-adventure/server/data"
	"space-adventure/server/internal/terrain"
)

// TestPicture draws the ground as the map does, for a person to look at:
//
//	SA_PICTURE=/tmp/x.png go test -run Picture -v ./internal/frontier            the whole planet
//	SA_PICTURE=/tmp/x.png SA_PICTURE_AT=60,2,700 go test ...                     700 m around a point
func TestPicture(t *testing.T) {
	out := os.Getenv("SA_PICTURE")
	if out == "" {
		t.Skip("SA_PICTURE is not set")
	}
	start := time.Now()
	p, err := Load(data.Frontier())
	if err != nil {
		t.Fatal(err)
	}
	g := newGen(p)
	t.Log("plan", time.Since(start), len(g.beds), "beds", len(g.pulls), "pulls", len(g.Bridges), "bridges")
	fine := g.lattice()
	t.Log("lattice", time.Since(start), len(fine.Tiles), "tiles")
	for i, view := range append([]string{""}, strings.Fields(os.Getenv("SA_PICTURE_AT"))...) {
		if i == 0 && os.Getenv("SA_PICTURE_AT") != "" {
			continue
		}
		name := out
		if i > 1 {
			name = strings.TrimSuffix(out, ".png") + fmt.Sprint("-", i, ".png")
		}
		draw(fine, view, name)
	}
}

func draw(f *terrain.Fine, view, name string) {
	const size = 1400
	var lon, lat, reach float64
	fmt.Sscanf(view, "%f,%f,%f", &lon, &lat, &reach)
	frame := FrameAt(Dir(lon, lat), 0)
	m := image.NewRGBA(image.Rect(0, 0, size, size))
	parallel(size, func(y int) {
		for x := range size {
			dir := func(x, y float64) Vec {
				if reach > 0 {
					return frame.At((x/size*2-1)*reach, (1-y/size*2)*reach)
				}
				return fromMap(x*2000/size, y*2000/size)
			}
			d := dir(float64(x), float64(y))
			h := f.Sample(d) - Radius
			step := .6
			if reach > 0 {
				step = 1
			}
			e, n := dir(float64(x)+step, float64(y)), dir(float64(x), float64(y)-step)
			se := (f.Sample(e) - Radius - h) / math.Max(1e-9, arc(d, e))
			sn := (f.Sample(n) - Radius - h) / math.Max(1e-9, arc(d, n))
			l := Vec{-se, -sn, 1}
			shade := math.Max(.12, l.Scale(1/l.Len()).Dot(Vec{-.5, .5, .707}))*1.25 + .1
			X, Y := mapPoint(d)
			a := atlas(X, Y, 0)
			c := Vec{170 + 22*a.red - 96*a.wet, 146 - 34*a.red - 31*a.wet, 88 - 16*a.red + 5*a.wet}
			mix := func(to Vec, t float64) { t = math.Max(0, math.Min(1, t)); c = c.Scale(1 - t).Add(to.Scale(t)) }
			mix(Vec{128, 128, 119}, (h-120)/120)
			mix(Vec{226, 235, 232}, (h-330)/80)
			if a.polar < 0 {
				mix(Vec{215, 230, 235}, .9)
			}
			if w := f.WaterAt(d) - Radius; w > -100 && w > h {
				mix(Vec{40, 110, 140}, .8+(w-h)*.05)
				mix(Vec{18, 52, 69}, (w-h)/14)
				shade = 1
			}
			m.Set(x, y, color.RGBA{byte(math.Min(255, c[0]*shade)), byte(math.Min(255, c[1]*shade)), byte(math.Min(255, c[2]*shade)), 255})
		}
	})
	o, _ := os.Create(name)
	png.Encode(o, m)
	o.Close()
}
