package store

import (
	"errors"
	"testing"
)

func lotOf(id string, qty int64) FreightLot {
	return FreightLot{ID: id, Faction: "compact", Class: "ammo", Qty: qty, Depot: "C5",
		FreightSpot: FreightSpot{Place: "tidemark", State: "home", SinceMs: 1000}}
}

func TestFreightMovesOnce(t *testing.T) {
	s := openMigrated(t)
	l := lotOf("C-1", 6)
	put := func(place string, row FreightRow) (FreightReceipt, error) {
		t.Helper()
		out, err := s.PutFreight(t.Context(), place, []FreightRow{row})
		if err != nil {
			return FreightReceipt{}, err
		}
		return out[0], nil
	}
	want := func(what string, err, target error) {
		t.Helper()
		if !errors.Is(err, target) {
			t.Fatalf("%s: %v, want %v", what, err, target)
		}
	}
	if _, err := put("tidemark", FreightRow{Make: &l}); err != nil {
		t.Fatal(err)
	}
	other := lotOf("C-1", 5)
	_, err := put("tidemark", FreightRow{Make: &other})
	want("another lot of that name", err, ErrLotBody)

	m := FreightMove{ID: "C-1@1", Lot: "C-1", Rev: 1, AtMs: 2000, To: FreightSpot{Place: "tidemark", State: "lift", Slot: "A1", SinceMs: 2000, DueMs: 62000}}
	_, err = put("frontier", FreightRow{Move: &m})
	want("a host that has not got it", err, ErrLotStale)
	first, err := put("tidemark", FreightRow{Move: &m})
	if err != nil || first.Rev != 2 || first.From != "home" || first.To != "lift" {
		t.Fatalf("%+v, %v", first, err)
	}
	later := m
	later.AtMs, later.To.SinceMs, later.To.DueMs = 9000, 9000, 69000
	again, err := put("tidemark", FreightRow{Move: &later})
	if err != nil || again != first {
		t.Fatalf("asked again: %+v, %v; first %+v", again, err, first)
	}
	else1 := m
	else1.To.State = "origin"
	_, err = put("tidemark", FreightRow{Move: &else1})
	want("the same id for something else", err, ErrLotBody)
	stale := FreightMove{ID: "x", Lot: "C-1", Rev: 1, To: m.To}
	_, err = put("tidemark", FreightRow{Move: &stale})
	want("an old revision", err, ErrLotStale)

	ls, err := ReadLots(t.Context(), s.DB, `id = $1`, "C-1")
	if err != nil || len(ls) != 1 || ls[0].Rev != 2 || ls[0].State != "lift" || ls[0].DueMs != 62000 {
		t.Fatalf("%+v, %v", ls, err)
	}

	// All or none: the second of these is stale.
	l2 := lotOf("C-2", 6)
	if _, err := s.PutFreight(t.Context(), "tidemark", []FreightRow{{Make: &l2}, {Move: &stale}}); !errors.Is(err, ErrLotStale) {
		t.Fatal(err)
	}
	if ls, _ := ReadLots(t.Context(), s.DB, `id = $1`, "C-2"); len(ls) != 0 {
		t.Fatalf("half of it was done: %+v", ls)
	}
}

func TestFreightSerialIsOne(t *testing.T) {
	s := openMigrated(t)
	a, b := lotOf("C-1", 1), lotOf("C-2", 1)
	a.Serial, b.Serial = "T-1", "T-1"
	if _, err := s.PutFreight(t.Context(), "tidemark", []FreightRow{{Make: &a}}); err != nil {
		t.Fatal(err)
	}
	if _, err := s.PutFreight(t.Context(), "tidemark", []FreightRow{{Make: &b}}); err == nil {
		t.Fatal("two lots with one serial")
	}
}

func TestSplitLot(t *testing.T) {
	s := openMigrated(t)
	l := lotOf("C-1", 6)
	tank := lotOf("C-2", 1)
	tank.Serial = "T-1"
	if _, err := s.PutFreight(t.Context(), "tidemark", []FreightRow{{Make: &l}, {Make: &tank}}); err != nil {
		t.Fatal(err)
	}
	split := func(id, lot string, rev int64, sizes ...int64) error {
		tx, err := s.DB.BeginTx(t.Context(), nil)
		if err != nil {
			t.Fatal(err)
		}
		defer tx.Rollback()
		if _, err := SplitLotIn(t.Context(), tx, "tidemark", id, lot, rev, sizes, 5000); err != nil {
			return err
		}
		return tx.Commit()
	}
	for _, bad := range [][]int64{{6}, {5, 2}, {7, -1}, {6, 0}, nil} {
		if err := split("s", "C-1", 1, bad...); !errors.Is(err, ErrLotSplit) {
			t.Errorf("%v: %v", bad, err)
		}
	}
	if err := split("s", "C-2", 1, 1, 0); !errors.Is(err, ErrLotSplit) {
		t.Errorf("a tank: %v", err)
	}
	for range 2 {
		if err := split("s", "C-1", 1, 4, 2); err != nil {
			t.Fatal(err)
		}
	}
	ls, err := ReadLots(t.Context(), s.DB, `state <> $1 AND serial = ''`, LotSplit)
	if err != nil || len(ls) != 2 || ls[0].Qty+ls[1].Qty != 6 || ls[0].Parent != "C-1" || ls[0].State != "home" || ls[0].Depot != "C5" {
		t.Fatalf("%+v, %v", ls, err)
	}
	if err := split("s2", "C-1", 2, 3, 3); !errors.Is(err, ErrLotStale) {
		t.Errorf("split a second time: %v", err)
	}
}
