package server

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"
	dto "github.com/prometheus/client_model/go"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

// newStrictServer is newTestServer with st and guests wired BEFORE Run and
// the listener start: setting them after would race the join goroutines.
func newStrictServer(t *testing.T, st *store.Store, guests bool) string {
	t.Helper()
	_, url := newStrictWorld(t, st, guests)
	return url
}

func newStrictWorld(t *testing.T, st *store.Store, guests bool) (*Server, string) {
	t.Helper()
	world, err := newTestWorld()
	if err != nil {
		t.Fatal(err)
	}
	return serveStrictWorld(t, world, st, guests)
}

func serveStrictWorld(t *testing.T, world *Server, st *store.Store, guests bool) (*Server, string) {
	t.Helper()
	if st != nil {
		startTestMesh(t, world, st)
		if err := world.SetStore(st); err != nil {
			t.Fatal(err)
		}
	}
	world.SetGuests(guests)
	mux := http.NewServeMux()
	mux.HandleFunc("/ws", world.HandleWS)
	ts := httptest.NewServer(mux)
	t.Cleanup(ts.Close)
	ctx, cancel := context.WithCancel(context.Background())
	t.Cleanup(func() {
		world.CloseAll()
		cancel()
	})
	go world.Run(ctx)
	return world, "ws" + strings.TrimPrefix(ts.URL, "http") + "/ws"
}

// putRows writes an account-owned row (PutPlayer sets account_id on
// insert) and a guest row, returning their tokens.
func putRows(t *testing.T, st *store.Store) (owned, guest string) {
	t.Helper()
	ctx := context.Background()
	if err := st.PutPlayer(ctx, &store.Player{Token: "tok-kade", Name: "Kade", AccountID: "acc1", Body: store.DefaultBody}); err != nil {
		t.Fatalf("PutPlayer owned: %v", err)
	}
	if err := st.PutPlayer(ctx, &store.Player{Token: "tok-guest", Name: "Drifter"}); err != nil {
		t.Fatalf("PutPlayer guest: %v", err)
	}
	return "tok-kade", "tok-guest"
}

// refusedCount reads joinRefused directly (testutil would add a module).
func refusedCount(t *testing.T) float64 {
	t.Helper()
	var m dto.Metric
	if err := joinRefused.Write(&m); err != nil {
		t.Fatal(err)
	}
	return m.GetCounter().GetValue()
}

func hello(t *testing.T, url, token, name string) *wsClient {
	t.Helper()
	ws := dialWS(t, url)
	ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: token, Name: name}))
	return ws
}

// wantRefused reads until the close and demands 1008 with nothing before it.
func wantRefused(t *testing.T, ws *wsClient) {
	t.Helper()
	wantRefusedCode(t, ws, websocket.ClosePolicyViolation)
}

// wantRefusedCode reads until the close and demands code with nothing
// before it.
func wantRefusedCode(t *testing.T, ws *wsClient, code int) {
	t.Helper()
	ws.conn.SetReadDeadline(time.Now().Add(testTimeout))
	_, data, err := ws.conn.ReadMessage()
	if err == nil {
		typ, _, _ := protocol.DecodeServerFrame(data)
		t.Fatalf("got frame %04x, want a %d close before any spawn/hello_ack", typ, code)
	}
	var ce *websocket.CloseError
	if !errors.As(err, &ce) || ce.Code != code {
		t.Fatalf("read err = %v, want close %d", err, code)
	}
}

// wantClosed skips frames (a seated client gets snapshots) until the
// close, and demands it be 1008.
func wantClosed(t *testing.T, ws *wsClient) {
	t.Helper()
	wantClosedCode(t, ws, websocket.ClosePolicyViolation)
}

// wantClosedCode is wantClosed for any close code.
func wantClosedCode(t *testing.T, ws *wsClient, code int) {
	t.Helper()
	ws.conn.SetReadDeadline(time.Now().Add(testTimeout))
	for {
		if _, _, err := ws.conn.ReadMessage(); err != nil {
			var ce *websocket.CloseError
			if !errors.As(err, &ce) || ce.Code != code {
				t.Fatalf("read err = %v, want close %d", err, code)
			}
			return
		}
	}
}

// wantSeated reads hello_ack, then the self spawn, and returns its name.
func wantSeated(t *testing.T, ws *wsClient) string {
	t.Helper()
	ack, err := protocol.DecodeHelloAck(ws.nextOf(t, protocol.MsgHelloAck))
	if err != nil {
		t.Fatalf("hello_ack: %v", err)
	}
	for i := 0; i < 500; i++ {
		sp, err := protocol.DecodeSpawn(ws.nextOf(t, protocol.MsgSpawn))
		if err != nil {
			t.Fatalf("spawn: %v", err)
		}
		if sp.EntityID == ack.EntityID {
			return string(sp.Data)
		}
	}
	t.Fatal("no self spawn")
	return ""
}

func TestStrictJoin_AccountsOnly(t *testing.T) {
	st := openTestStore(t)
	owned, guest := putRows(t, st)
	url := newStrictServer(t, st, false)
	before := refusedCount(t)

	wantRefused(t, hello(t, url, "made-up-token", "Mallory"))
	wantRefused(t, hello(t, url, guest, "Drifter"))
	wantRefused(t, hello(t, url, "", "NoToken"))
	if got := refusedCount(t) - before; got != 3 {
		t.Errorf("join_refused grew by %v, want 3", got)
	}

	if name := wantSeated(t, hello(t, url, owned, "ignored-name")); name != "Kade" {
		t.Errorf("character seated as %q, want the row's name Kade", name)
	}
}

func TestStrictJoin_GuestsAllowed(t *testing.T) {
	st := openTestStore(t)
	owned, guest := putRows(t, st)
	url := newStrictServer(t, st, true)

	if name := wantSeated(t, hello(t, url, owned, "ignored-name")); name != "Kade" {
		t.Errorf("character seated as %q, want Kade", name)
	}
	// A guest row keeps today's behaviour: the hello name, not the row's.
	if name := wantSeated(t, hello(t, url, guest, "Wanderer")); name != "Wanderer" {
		t.Errorf("guest seated as %q, want its hello name", name)
	}
	if name := wantSeated(t, hello(t, url, "made-up-token", "Newbie")); name != "Newbie" {
		t.Errorf("new guest seated as %q, want its hello name", name)
	}
}

// After a new password the old key seats nobody, not even as a guest, and the
// new one opens the same character. Who was playing is sent away, saved.
func TestJoinAfterNewPassword(t *testing.T) {
	for _, guests := range []bool{false, true} {
		st := openTestStore(t)
		kade, _, _ := structureRows(t, st)
		s, url := newStrictWorld(t, st, guests)
		a, c := joinToken(t, s, url, kade)
		c.ident.Mutate(func(p *store.Player) { p.Credits = 77 })
		wantOldKeyDead(t, st, s, url, kade, a)
	}
}

// wantOldKeyDead changes the password of kade's account while a plays it.
func wantOldKeyDead(t *testing.T, st *store.Store, s *Server, url, kade string, a *pClient) {
	t.Helper()
	ctx := context.Background()
	row, err := st.GetPlayer(ctx, kade)
	if err != nil {
		t.Fatal(err)
	}
	if err := st.SetPassword(ctx, row.AccountID, "new", ""); err != nil {
		t.Fatal(err)
	}
	s.EndSessions(ctx, []string{kade})
	wantClosedCode(t, a.ws, websocket.ClosePolicyViolation)
	eventually(t, "the body is gone", func() bool { return !inWorld(s, a.id) })
	eventually(t, "it is saved, and the seat is free", func() bool {
		s.mu.Lock()
		defer s.mu.Unlock()
		return s.seats[kade] == nil
	})
	wantClosedCode(t, hello(t, url, kade, "Kade"), websocket.ClosePolicyViolation)

	keys, err := st.LoginKeys(ctx, row.AccountID)
	if err != nil || keys[kade] == kade {
		t.Fatalf("keys %v, %v", keys, err)
	}
	_, c := joinToken(t, s, url, keys[kade])
	if p := c.ident.Snapshot(); p.Token != kade || p.Credits != 77 {
		t.Fatalf("the new key opened %q with %d credits", p.Name, p.Credits)
	}
}

func TestStrictJoin_NoStoreSeatsAnyone(t *testing.T) {
	url := newStrictServer(t, nil, false)
	if name := wantSeated(t, hello(t, url, "made-up-token", "Bare")); name != "Bare" {
		t.Errorf("storeless join seated as %q, want Bare", name)
	}
}

// TestJoin_OneSeatPerToken: every token is seated at most once (#210,
// #217) — an account character on a strict server and a guest token on a
// guests server alike. The second hello is closed 4001 before any frame
// (#216); the first keeps the seat; once it leaves the token is free again.
// An empty token names nobody and is never seated.
func TestJoin_OneSeatPerToken(t *testing.T) {
	st := openTestStore(t)
	owned, guest := putRows(t, st)
	for _, tc := range []struct {
		name   string
		guests bool
		token  string
	}{
		{"account character", false, owned},
		{"account character, guests on", true, owned},
		{"guest row", true, guest},
		{"new guest token", true, "fresh-guest-token"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			w, url := newStrictWorld(t, st, tc.guests)
			first := hello(t, url, tc.token, "First")
			wantSeated(t, first)
			wantRefusedCode(t, hello(t, url, tc.token, "Second"), protocol.CloseAlreadyPlaying)
			w.mu.Lock()
			holder := w.seats[tc.token]
			w.mu.Unlock()
			if holder == nil || w.OnlineCount() != 1 {
				t.Fatalf("after the refusal: seat holder %v, online %d; want the first, 1", holder != nil, w.OnlineCount())
			}
			first.conn.Close()
			waitRelease(t, w, tc.token)
			wantSeated(t, hello(t, url, tc.token, "Third"))
		})
	}
	t.Run("empty token is never seated", func(t *testing.T) {
		w, url := newStrictWorld(t, st, true)
		wantSeated(t, hello(t, url, "", "A"))
		wantSeated(t, hello(t, url, "", "B"))
		w.mu.Lock()
		n := len(w.seats)
		w.mu.Unlock()
		if n != 0 {
			t.Fatalf("%d seats for anonymous sessions, want 0", n)
		}
	})
}
