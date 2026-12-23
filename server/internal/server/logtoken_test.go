package server

import (
	"bytes"
	"context"
	"errors"
	"log"
	"strings"
	"testing"

	"space-adventure/server/internal/store"
)

// Issue #259: a token never reaches the log, whatever fails.
func TestLogsHoldNoToken(t *testing.T) {
	const token = "tok-very-secret"
	var out bytes.Buffer
	defer log.SetOutput(log.Writer())
	log.SetOutput(&out)

	st := openTestStore(t)
	s := &Server{store: st, reg: testRegistry(),
		cargo: map[string]*cargoHold{cargoKey(token, "ship.v1"): {Key: cargoKey(token, "ship.v1"), Owner: token, Item: "ship.v1"}},
		banks: map[string]*cargoHold{bankKey(token): {Key: bankKey(token), Owner: token, Item: bankItem}}}
	id := joinIdentity(context.Background(), st, s.reg, token, "Kade", [3]float64{}, nil)
	st.Close() // every call fails from here
	s.persistKeys([]string{cargoKey(token, "ship.v1"), bankKey(token)})
	loadPlayer(context.Background(), st, token)
	id.Close(context.Background())

	for _, want := range []string{"storage: persisting", "identity: load", "identity: save", store.LogID(token), "ship.v1"} {
		if !strings.Contains(out.String(), want) {
			t.Errorf("the log misses %q", want)
		}
	}
	if strings.Contains(out.String(), token) {
		t.Errorf("the token is in the log:\n%s", out.String())
	}
	if _, err := store.Open("postgres-typo://user:hunter2@db/x"); !errors.Is(err, store.ErrUnsupportedScheme) || strings.Contains(err.Error(), "hunter2") {
		t.Errorf("a bad DATABASE_URL prints its password: %v", err)
	}
}
