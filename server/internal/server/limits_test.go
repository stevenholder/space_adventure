package server

import (
	"errors"
	"slices"
	"sync"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/protocol"
)

// limit sets how many players the sector takes.
func (x *sector) limit(n int) {
	x.mu.Lock()
	defer x.mu.Unlock()
	x.mesh.limits = limits.Open("", n)
}

// knock logs in and says how it was closed, 0 for let in.
func knock(t *testing.T, url, token, name string) (int, *websocket.Conn) {
	t.Helper()
	conn, _, err := websocket.DefaultDialer.Dial(url+"?mesh=1", nil)
	if err != nil {
		t.Error(err)
		return -1, nil
	}
	t.Cleanup(func() { conn.Close() })
	_ = conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: token, Name: name}))
	conn.SetReadDeadline(time.Now().Add(testTimeout))
	if _, _, err = conn.ReadMessage(); err == nil {
		return 0, conn
	}
	var ce *websocket.CloseError
	if errors.As(err, &ce) {
		return ce.Code, conn
	}
	t.Error(err)
	return -1, conn
}

// A login counts against its place's cap, but for the accounts that are always
// let in; and whoever stands there already is, full or not.
func TestLoginFull(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	r.character("tok-wren", "Wren", "haven")
	r.character("tok-sol", "Sol", "haven")
	r.haven.limit(1)
	f := fly(t, r.url, "?mesh=1")
	if code, _ := knock(t, r.url, "tok-wren", "Wren"); code != websocket.CloseTryAgainLater {
		t.Fatalf("a full place: closed with %d", code)
	}
	eventually(t, "one player and one seat after a refusal", func() bool { // the seat goes after the close
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		return len(r.haven.clients) == 1 && len(r.haven.seats) == 1
	})
	var owner string
	r.scan(&owner, `SELECT COALESCE(owner_host, '') FROM player WHERE token = 'tok-wren'`)
	if owner != "" {
		t.Error("the host took the character it had no room for")
	}

	var account string
	r.scan(&account, `SELECT account_id FROM player WHERE token = 'tok-sol'`)
	r.gate.Limit(nil, []string{" " + account})
	if code, _ := knock(t, r.url, "tok-sol", "Sol"); code != 0 {
		t.Errorf("one who is always let in: closed with %d", code)
	}

	f.conn.Close() // lost, not left: the body still stands there
	if code, _ := knock(t, r.url, pilotToken, "Kade"); code != 0 {
		t.Errorf("one who only lost the connection: closed with %d", code)
	}

	r.haven.limit(3)
	time.Sleep(1100 * time.Millisecond) // a place without room is left alone for a second
	if code, _ := knock(t, r.url, "tok-wren", "Wren"); code != 0 {
		t.Errorf("the limit was raised: closed with %d", code)
	}
}

// L1: several at once for the last one's room.
func TestLoginRace(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	tokens := []string{"tok-a", "tok-b", "tok-c", "tok-d"}
	for i, tok := range tokens {
		r.character(tok, string(rune('A'+i))+"nna", "haven")
	}
	r.haven.limit(2)
	codes := make([]int, len(tokens))
	var wg sync.WaitGroup
	for i, tok := range tokens {
		wg.Go(func() { codes[i], _ = knock(t, r.url, tok, "x") })
	}
	wg.Wait()
	slices.Sort(codes)
	if !slices.Equal(codes, []int{0, 0, websocket.CloseTryAgainLater, websocket.CloseTryAgainLater}) {
		t.Errorf("four for two places: %v", codes)
	}
}

// The reserve is for those who come back, for a ship to space, and for the shuttle.
func TestReserve(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	for _, c := range []struct {
		x     *sector
		n     int
		whole bool
		want  bool
	}{
		{r.haven, 84, false, true}, {r.haven, 85, false, false}, {r.haven, 96, true, true}, {r.haven, 97, true, false},
		{r.space, 96, false, true}, {r.space, 97, false, false}, {r.space, 128, true, true}, {r.space, 129, true, false},
	} {
		c.x.mu.Lock()
		got := c.x.hasRoom(c.n, c.whole)
		c.x.mu.Unlock()
		if got != c.want {
			t.Errorf("%s: room for %d, %v: %v", c.x.Place(), c.n, c.whole, got)
		}
	}
}
