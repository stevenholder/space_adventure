package protocol

import (
	"math"
	"math/rand/v2"
	"testing"
)

func near(a, b Entity, t *testing.T) {
	t.Helper()
	dot, n := 0.0, 0.0
	for i := range 4 {
		dot += float64(a.Quat[i]) * float64(b.Quat[i])
		n += float64(a.Quat[i]) * float64(a.Quat[i])
	}
	for i := range 4 {
		if n < 0.5 && b.Quat[i] != 0 || n > 0.5 && math.Abs(float64(a.Quat[i])-math.Copysign(1, dot)*float64(b.Quat[i])) > 8e-5 {
			t.Fatalf("rotation %v became %v", a.Quat, b.Quat)
		}
	}
	for i := range 3 {
		if math.Abs(float64(a.Pos[i]-b.Pos[i])) > posStep/2+1e-9 || math.Abs(float64(a.Vel[i]-b.Vel[i])) > velStep/2+1e-9 {
			t.Fatalf("%v became %v", a, b)
		}
	}
	a.Pos, a.Vel, a.Quat = b.Pos, b.Vel, b.Quat
	if a != b {
		t.Fatalf("%+v became %+v", a, b)
	}
}

func someEntity(rng *rand.Rand, id uint32) Entity {
	e := Entity{ID: id, ParentID: rng.Uint32N(3), Seat: uint16(rng.UintN(4)), Health: uint16(rng.UintN(300)), Flags: uint8(rng.UintN(256)), PitchQ: int8(rng.IntN(255) - 127)}
	for i := range 3 {
		e.Pos[i], e.Vel[i] = float32(rng.NormFloat64()*2000), float32(rng.NormFloat64()*30)
	}
	var n float64
	for i := range 4 {
		e.Quat[i] = float32(rng.NormFloat64())
		n += float64(e.Quat[i]) * float64(e.Quat[i])
	}
	for i := range 4 {
		e.Quat[i] /= float32(math.Sqrt(n))
	}
	switch rng.UintN(8) {
	case 0:
		e.Pos[1] = 150_000.5 // open space
	case 1:
		e.Vel[2] = -2000 // cruising
	case 2:
		e.Quat = [4]float32{} // things that never turn say nothing
	case 3:
		e.Quat = [4]float32{0, 0, 0, -1}
	}
	return e
}

// A client that is told only the changes has the same world as one that is
// told everything, tick after tick, with things coming, going and changing.
func TestSnapshotTable(t *testing.T) {
	rng := rand.New(rand.NewPCG(1, 2))
	world, was := map[uint32]Entity{}, map[uint32]PackedEntity{}
	var table SnapshotTable
	for tick := uint32(1); tick <= 400; tick++ {
		for range 6 {
			id := 1 + rng.Uint32N(40) + rng.Uint32N(2)<<20
			if rng.UintN(4) == 0 {
				delete(world, id)
			} else {
				world[id] = someEntity(rng, id)
			}
		}
		own := someEntity(rng, 7)
		world[7] = own
		full := tick%50 == 1
		var gone, rows []byte
		ng, nr := 0, 0
		now := map[uint32]PackedEntity{}
		for id, e := range world {
			now[id] = Pack(e)
			before, ok := was[id]
			if full {
				before, ok = PackedEntity{}, false
			}
			if !ok || now[id] != before {
				rows = AppendPacked(rows, id, now[id], before)
				nr++
			}
		}
		for id := range was {
			if _, ok := now[id]; !ok && !full {
				gone = AppendID(gone, id)
				ng++
			}
		}
		was = now
		kind := SnapshotDelta
		if full {
			kind = SnapshotFull
		}
		b := AppendDeltaHeader(nil, tick, 9, kind, []Entity{own})
		b = append(append(putU16(b, uint16(ng)), gone...), append(putU16(nil, uint16(nr)), rows...)...)
		s, ok, err := table.Apply(b[2:])
		if err != nil || !ok || s.Tick != tick || s.AckSeq != 9 {
			t.Fatalf("tick %d: %v %v", tick, ok, err)
		}
		if len(s.Entities) != len(world) || s.Entities[0] != own {
			t.Fatalf("tick %d: %d rows of %d, ours %+v", tick, len(s.Entities), len(world), s.Entities[0])
		}
		for _, e := range s.Entities[1:] {
			near(world[e.ID], e, t)
		}
		if _, _, err := new(SnapshotTable).Apply(b[2 : len(b)-1]); err == nil && full && nr > 0 {
			t.Fatal("a short frame passed")
		}
	}
	// One is missing: nothing until the next full one.
	b := append(AppendDeltaHeader(nil, 402, 0, SnapshotDelta, nil), 0, 0, 0, 0)
	if _, ok, err := table.Apply(b[2:]); ok || err != nil {
		t.Fatal("built on a snapshot it does not have")
	}
	b = append(AppendDeltaHeader(nil, 403, 0, SnapshotDelta, nil), 0, 0, 0, 0)
	if _, ok, _ := table.Apply(b[2:]); ok {
		t.Fatal("went on after a gap")
	}
	b = append(AppendDeltaHeader(nil, 404, 0, SnapshotFull, nil), 0, 0, 0, 0)
	if s, ok, _ := table.Apply(b[2:]); !ok || len(s.Entities) != 0 {
		t.Fatal("a full one starts anew")
	}
}

func FuzzSnapshotTable(f *testing.F) {
	f.Add(append(AppendDeltaHeader(nil, 1, 0, SnapshotFull, []Entity{{ID: 1}}), 0, 0, 1, 0, 5, 0xff)[2:])
	f.Fuzz(func(t *testing.T, b []byte) { _, _, _ = new(SnapshotTable).Apply(b) })
}
