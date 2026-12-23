package server

import (
	"context"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// A restart warns the players while the world still runs, then saves them and
// closes 1001.
func TestRestartWarnsSavesAndCloses(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)

	warned := make(chan time.Duration, 1)
	start := time.Now()
	go func() { s.WarnRestart(1200 * time.Millisecond); warned <- time.Since(start) }()
	for {
		ev, err := protocol.DecodeEvent(a.ws.nextOf(t, protocol.MsgEvent))
		if err != nil {
			t.Fatal(err)
		}
		if ev.EventID != protocol.EventChat {
			continue
		}
		if ev.EntityID != 0 || !strings.HasPrefix(string(ev.Data), "SERVER\x00Restarting in 2 seconds") {
			t.Fatalf("notice from entity %d: %q", ev.EntityID, ev.Data)
		}
		break
	}
	a.ws.nextOf(t, protocol.MsgSnapshot) // still ticking
	give(ca, store.Stack{Item: "mat.ore.iron", Qty: 7})
	if d := <-warned; d < 1100*time.Millisecond {
		t.Fatalf("the warning lasted %s", d)
	}

	s.CloseAll()
	p, err := st.GetPlayer(context.Background(), kade)
	if err != nil || sim.CountItem(p, "mat.ore.iron") != 7 {
		t.Fatalf("the last change was not saved: %+v %v", p, err)
	}
	a.ws.conn.SetReadDeadline(time.Now().Add(2 * time.Second))
	for {
		if _, _, err := a.ws.conn.ReadMessage(); err != nil {
			if !websocket.IsCloseError(err, websocket.CloseGoingAway) {
				t.Fatalf("closed with %v, want 1001", err)
			}
			return
		}
	}
}

// Nobody online, or the last player gone: nothing to wait for.
func TestRestartDoesNotWaitForNobody(t *testing.T) {
	s, url := newStrictWorld(t, nil, true)
	start := time.Now()
	s.WarnRestart(time.Minute)
	ws, _ := joinClient(t, url, "Kade")
	time.AfterFunc(300*time.Millisecond, func() { ws.conn.Close() })
	s.WarnRestart(time.Minute)
	if d := time.Since(start); d > 5*time.Second {
		t.Fatalf("waited %s", d)
	}
}
