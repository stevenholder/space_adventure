package main

import (
	"math"
	"strings"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
)

func TestDelta(t *testing.T) {
	page := func(a, b, c string) series {
		s, err := parseSeries(strings.NewReader(`# TYPE h histogram
h_bucket{phase="sim",le="0.01"} ` + a + `
h_bucket{phase="sim",le="0.04"} ` + b + `
h_bucket{phase="sim",le="+Inf"} ` + c + `
h_sum{phase="sim"} ` + a + `
h_count{phase="sim"} ` + c + "\n"))
		if err != nil {
			t.Fatal(err)
		}
		return s
	}
	// 100 new samples: 50 up to 10 ms, 40 up to 40 ms, 10 past it.
	h := delta(page("10", "10", "10"), page("60", "100", "110"), "h", `phase="sim"`)
	if h.N != 100 || h.P50 != 10 || h.Over40Pct != 10 || h.P99 != 40 {
		t.Fatalf("%+v", h)
	}
	if h := delta(page("1", "1", "1"), page("1", "1", "1"), "h", `phase="sim"`); h.N != 0 {
		t.Fatalf("nothing new, got %+v", h)
	}
}

func TestFind(t *testing.T) {
	b := protocol.EncodeSnapshot(protocol.Snapshot{Tick: 9, Entities: []protocol.Entity{
		{ID: 4, Pos: [3]float32{1, 2, 3}}, {ID: 7, Pos: [3]float32{4, 5, 6}}}})
	if v, ok := find(b[10:], 7); !ok || v != (terrain.Vec{4, 5, 6}) {
		t.Fatal(v, ok)
	}
	if _, ok := find(b[10:], 8); ok {
		t.Fatal("found a body that is not there")
	}
}

func TestBearing(t *testing.T) {
	for _, p := range []terrain.Vec{{0, 150, 0}, {150, 0, 0}, {80, -90, 40}} {
		v := bearing(p, 1)
		if math.Abs(v.Len()-1) > 1e-9 || math.Abs(v.Dot(p)) > 1e-6 {
			t.Fatalf("at %v: %v is not a unit vector along the ground", p, v)
		}
	}
}

func TestLoopbackOnly(t *testing.T) {
	for host, want := range map[string]bool{"127.0.0.1": true, "::1": true, "localhost": true, "api.sunwarddivide.com": false, "192.168.1.5": false, "": false} {
		if local(host) != want {
			t.Errorf("local(%q) = %v", host, !want)
		}
	}
	if runLoad([]string{"-url", "wss://api.sunwarddivide.com/ws"}) == nil || runLoad([]string{"-url", "ws://127.0.0.1:18080/ws"}) == nil {
		t.Fatal("a load run may not reach a public address or kind")
	}
}
