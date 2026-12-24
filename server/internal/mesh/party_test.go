package mesh

import (
	"errors"
	"fmt"
	"strings"
	"sync"
	"testing"
	"time"

	"space-adventure/server/internal/store"
)

func TestParty(t *testing.T) {
	w := newWorld(t)
	for _, name := range []string{"ana", "bo", "cy", "di"} {
		w.ok(w.st.PutPlayer(ctx, &store.Player{Token: "tok-" + name, CharacterID: name, Name: name, AccountID: "acc", Planet: "haven"}))
	}
	h, err := w.db.Register(ctx, HostInfo{Addr: "a", DataHash: "d", Capacity: 9})
	w.ok(err)
	w.ok(h.TakePlace(ctx, haven))
	// who is in one party with name, in order, "-" before those nobody plays
	party := func(name string) string {
		t.Helper()
		got, err := h.Parties(ctx, []string{name})
		w.ok(err)
		var out []string
		for _, ms := range got {
			for _, m := range ms {
				if !m.Online {
					m.Name = "-" + m.Name
				}
				out = append(out, m.Name)
			}
		}
		return strings.Join(out, " ")
	}
	want := func(name, all string) {
		t.Helper()
		if got := party(name); got != all {
			t.Errorf("%s is with %q, want %q", name, got, all)
		}
	}
	for _, name := range []string{"kade", "vex"} {
		_, err := h.TakeCharacter(ctx, "tok-"+name, haven)
		w.ok(err)
	}
	w.ok(h.JoinParty(ctx, "kade", "vex"))
	w.ok(h.JoinParty(ctx, "vex", "ana"))
	w.ok(h.JoinParty(ctx, "vex", "ana")) // again changes nothing
	want("kade", "kade vex -ana")

	// Two want the last seat: one gets it.
	var wg sync.WaitGroup
	errs := make([]error, 2)
	for i, name := range []string{"bo", "cy"} {
		wg.Go(func() { errs[i] = h.JoinParty(ctx, "kade", name) })
	}
	wg.Wait()
	if errors.Is(errs[0], ErrPartyFull) == errors.Is(errs[1], ErrPartyFull) || errs[0] != nil && errs[1] != nil {
		t.Errorf("both for one seat: %v", errs)
	}
	// Into another party is out of this one.
	w.ok(h.JoinParty(ctx, "di", "ana"))
	want("ana", "-di -ana")
	w.ok(h.LeaveParty(ctx, "ana"))
	want("di", "") // alone is no party
	if err := h.JoinParty(ctx, "nobody", "ana"); !errors.Is(err, ErrNoCharacter) {
		t.Errorf("joining nobody: %v", err)
	}
	want("ana", "")

	// Nobody has played bo or cy for three minutes, vex left just now.
	ago := func(name string, d time.Duration) {
		_, err := w.st.DB.Exec(fmt.Sprintf(`UPDATE player SET updated_ms = %d WHERE character_id = $1`, time.Now().Add(-d).UnixMilli()), name)
		w.ok(err)
		_, err = w.st.DB.Exec(`UPDATE mesh_party SET joined_ms = 1`)
		w.ok(err)
	}
	ago("bo", 3*time.Minute)
	ago("cy", 3*time.Minute)
	ago("kade", 3*time.Minute) // plays, and was not saved for long
	ago("vex", time.Minute)
	w.ok(h.SweepParties(ctx, 2*time.Minute))
	want("kade", "kade vex")
	_, err = w.st.DB.Exec(`DELETE FROM mesh_party WHERE character_id = 'vex'`) // as the site deletes a character
	w.ok(err)
	w.ok(h.SweepParties(ctx, 2*time.Minute))
	want("kade", "")
}
