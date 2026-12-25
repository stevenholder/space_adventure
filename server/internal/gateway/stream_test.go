package gateway

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
)

// socket is both ends of a WebSocket.
func socket(t *testing.T) (server, client *websocket.Conn) {
	t.Helper()
	got := make(chan *websocket.Conn, 1)
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		c, err := (&websocket.Upgrader{}).Upgrade(w, r, nil)
		if err != nil {
			t.Error(err)
		}
		got <- c
	}))
	t.Cleanup(s.Close)
	client, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(s.URL, "http"), nil)
	if err != nil {
		t.Fatal(err)
	}
	server = <-got
	t.Cleanup(func() { server.Close(); client.Close() })
	return server, client
}

// A host that is busy, and sends all the while, still hears that the player
// quit: not that the connection broke, which keeps the body in the world.
func TestQuitReachesTheHost(t *testing.T) {
	for _, late := range []bool{false, true} { // late: it quits while it is let in
		player, game := socket(t)
		host, toHost := socket(t)
		p := &stream{client: player, cancel: func() {}}
		frame := protocol.EncodePong(protocol.Pong{})
		done := make(chan string, 1)
		quit := func() {
			_ = game.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
		}
		if late {
			let := make(chan struct{})
			p.wg.Add(1)
			go func() {
				defer p.wg.Done()
				<-let
				p.take(toHost, frame, 0)
			}()
			go func() { p.fromClient(); p.drop(); close(let); p.wg.Wait(); done <- p.why() }()
		} else {
			p.host = &side{conn: toHost}
			go func() { done <- p.relay(frame, nil) }()
		}

		// As the server's own writer: it gives the connection up when it cannot send.
		go func() {
			for host.WriteMessage(websocket.BinaryMessage, frame) == nil {
				time.Sleep(time.Millisecond)
			}
			host.Close()
		}()
		quit()
		time.Sleep(200 * time.Millisecond) // busy
		if _, _, err := host.ReadMessage(); !websocket.IsCloseError(err, websocket.CloseNormalClosure) {
			t.Errorf("late %v: the host saw %v", late, err)
		}
		host.Close()
		select {
		case how := <-done:
			if how != "quit" {
				t.Errorf("late %v: ended with %q", late, how)
			}
		case <-time.After(3 * time.Second):
			t.Errorf("late %v: the stream did not end", late)
		}
	}
}

// A player who sends without end is let go, also one who has no host yet.
func TestFrameBudget(t *testing.T) {
	player, game := socket(t)
	p := &stream{client: player, cancel: func() {}}
	done := make(chan struct{})
	go func() { p.fromClient(); close(done) }()
	go func() {
		for frame := protocol.EncodeInput(protocol.Input{}); game.WriteMessage(websocket.BinaryMessage, frame) == nil; {
		}
	}()
	select {
	case <-done:
		if p.why() != "refused" {
			t.Errorf("ended with %q", p.why())
		}
	case <-time.After(3 * time.Second):
		t.Error("still open")
	}
}
