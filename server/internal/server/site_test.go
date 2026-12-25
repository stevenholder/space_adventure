package server

import (
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/store"
)

// The account site in a process of its own: a character starts as it would on
// Haven, an edit ends the session on the host first, a deletion reaches it by
// itself, and the gateway sends the site there.
func TestSiteWithoutAHost(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	ctx := context.Background()
	dsn, _ := meshDSN.Load(r.st)
	db, err := mesh.Open(dsn.(string))
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	reg.StartVehicles = []string{"ship.v1"}
	site := NewSite(reg, r.st, db, testSecret)

	p := site.NewPlayer("site-new", "Mara")
	if p.Pos != r.haven.StartPosition() || p.Planet != "haven" {
		t.Fatalf("a new character starts at %v on %s, want %v", p.Pos, p.Planet, r.haven.StartPosition())
	}
	p.AccountID = "acc1"
	if err := r.st.CreatePlayer(ctx, &p); err != nil {
		t.Fatal(err)
	}
	site.StartVehicles(p)
	var ships int
	if err := r.st.DB.QueryRow(`SELECT count(*) FROM vehicle WHERE owner = $1 AND state = $2`, p.CharacterID, store.VehicleTowed).Scan(&ships); err != nil || ships != 1 {
		t.Fatalf("%d ships, %v", ships, err)
	}

	fly(t, r.url, "?mesh=1")
	if n := site.Online(); n != 1 {
		t.Fatalf("%d players online", n)
	}
	if err := site.EditCharacter(ctx, pilotToken, "Kade Two", "hair.none", "skin.01", "suit.slate", "char.player"); err != nil {
		t.Fatal(err)
	}
	if q, err := r.st.GetPlayer(ctx, pilotToken); err != nil || q.Name != "Kade Two" || r.haven.pilot() != nil {
		t.Fatalf("after the edit: %+v, %v", q, err)
	}

	f := flyAs(t, r.url, "?mesh=1", p.Token, p.Name)
	site.EndSessions(ctx, []string{p.Token, "nobody"})
	eventually(t, "the session ends", func() bool {
		f.mu.Lock()
		defer f.mu.Unlock()
		return websocket.IsCloseError(f.err, websocket.ClosePolicyViolation)
	})
	flyAs(t, r.url, "?mesh=1", p.Token, p.Name) // back before the deletion
	if err := r.st.DeletePlayer(ctx, p.Token); err != nil {
		t.Fatal(err)
	}
	eventually(t, "the host sends a deleted character away", func() bool { return r.haven.OnlineCount() == 0 })
	if q, err := r.st.GetPlayer(ctx, p.Token); err != nil || q != nil {
		t.Fatalf("after the deletion: %+v, %v", q, err)
	}

	own := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { io.WriteString(w, "the site") }))
	r.gate.Site = strings.TrimPrefix(own.URL, "http://")
	page := strings.TrimSuffix("http"+strings.TrimPrefix(r.url, "ws"), "/ws") + "/api/stats"
	for _, want := range []struct {
		code int
		body string
	}{{200, "the site"}, {503, "The game is restarting. Try again in a moment.\n"}} {
		res, err := http.Get(page)
		if err != nil {
			t.Fatal(err)
		}
		body, _ := io.ReadAll(res.Body)
		res.Body.Close()
		if res.StatusCode != want.code || string(body) != want.body {
			t.Fatalf("the site through the gateway: %d %q, want %d %q", res.StatusCode, body, want.code, want.body)
		}
		own.Close()
	}
}
