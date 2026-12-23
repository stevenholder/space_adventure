package store

import (
	"context"
	"path/filepath"
	"testing"
)

func TestStationCheckpointAtomicity(t *testing.T) {
	ctx := context.Background()
	s, err := Open("sqlite://" + filepath.Join(t.TempDir(), "training.db"))
	if err != nil {
		t.Fatal(err)
	}
	defer s.Close()
	if err = s.Migrate(ctx); err != nil {
		t.Fatal(err)
	}
	p := Player{Token: "solo", Name: "Solo", AccountID: "owner", Credits: 71}
	if _, err = s.DB.Exec("CREATE TRIGGER bad BEFORE INSERT ON training BEGIN SELECT RAISE(ABORT,'test'); END"); err != nil {
		t.Fatal(err)
	}
	if s.CreateTrainee(ctx, &p) == nil {
		t.Fatal("expected insert failure")
	}
	if got, err := s.GetPlayer(ctx, p.Token); err != nil || got != nil {
		t.Fatal("partial player commit")
	}
	if _, err = s.DB.Exec("DROP TRIGGER bad"); err != nil {
		t.Fatal(err)
	}
	if err = s.CreateTrainee(ctx, &p); err != nil {
		t.Fatal(err)
	}
	p.Credits = 0
	if s.CreateTrainee(ctx, &p) == nil {
		t.Fatal("duplicate enrollment")
	}
	if got, err := s.GetPlayer(ctx, p.Token); err != nil || got.Credits != 71 {
		t.Fatal("overwrote live credits")
	}
	state, rev, err := s.LoadTraining(ctx, p.Token)
	if err != nil || state.Step != "salvage" {
		t.Fatal(err)
	}
	state.Step = "bench"
	state.Bag = []Stack{{Item: "comp.receiver", Qty: 1}}
	if err = s.SaveTraining(ctx, p.Token, rev, *state); err != nil {
		t.Fatal(err)
	}
	if s.SaveTraining(ctx, p.Token, rev, Training{Step: "skipped"}) == nil {
		t.Fatal("stale write accepted")
	}
	got, _, err := s.LoadTraining(ctx, p.Token)
	if err != nil || got.Step != "bench" || len(got.Bag) != 1 {
		t.Fatal("lost checkpoint")
	}
	if _, err = s.DeleteAccount(ctx, p.AccountID); err != nil {
		t.Fatal(err)
	}
	if got, _, err = s.LoadTraining(ctx, p.Token); err != nil || got != nil {
		t.Fatal("deleted account kept station")
	}
}
