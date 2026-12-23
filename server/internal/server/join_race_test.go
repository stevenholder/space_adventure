package server

import (
	"fmt"
	"sync"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// Two hellos in the same instant: each joiner must learn the other's spawn,
// whichever of them the server seats first (#241).
func TestJoin_SimultaneousPairsSeeEachOther(t *testing.T) {
	st := openTestStore(t)
	owned, _ := putRows(t, st)
	w, url := newStrictWorld(t, st, true)
	sees := func(ws *wsClient, id uint32) bool {
		ws.conn.SetReadDeadline(time.Now().Add(2 * time.Second))
		for {
			_, data, err := ws.conn.ReadMessage()
			if err != nil {
				return false
			}
			typ, payload, _ := protocol.DecodeServerFrame(data)
			if sp, err := protocol.DecodeSpawn(payload); typ == protocol.MsgSpawn && err == nil && sp.EntityID == id {
				return true
			}
		}
	}
	for i := 0; i < 200; i++ {
		// Alternate an account character with a guest, and two guests.
		tokens := [2]string{fmt.Sprintf("race-a-%d", i), fmt.Sprintf("race-b-%d", i)}
		if i%2 == 0 {
			tokens[0] = owned
		}
		w.gate.mu.Lock()
		clear(w.gate.rate) // 400 dials from one address: not the gate's test
		w.gate.mu.Unlock()
		var pair [2]*wsClient
		for j := range pair {
			pair[j] = dialWS(t, url)
		}
		var wg sync.WaitGroup
		start := make(chan struct{})
		for j, ws := range pair {
			wg.Add(1)
			go func() {
				defer wg.Done()
				<-start
				ws.conn.WriteMessage(2, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: tokens[j], Name: "R"}))
			}()
		}
		close(start)
		wg.Wait()
		var ids [2]uint32
		for j, ws := range pair {
			ack, err := protocol.DecodeHelloAck(ws.nextOf(t, protocol.MsgHelloAck))
			if err != nil {
				t.Fatalf("pair %d: hello_ack: %v", i, err)
			}
			ids[j] = ack.EntityID
		}
		for j, ws := range pair {
			if !sees(ws, ids[1-j]) {
				t.Fatalf("pair %d: joiner %d (entity %d) never got the spawn of entity %d", i, j, ids[j], ids[1-j])
			}
		}
		for _, ws := range pair {
			ws.conn.Close()
		}
		if i%2 == 0 {
			waitRelease(t, w, owned)
		}
	}
}

// A join replays every entity in the world. As one queue entry per frame a
// built-up world overflowed the joiner's queue, and an overflow closes the
// connection, so nobody could join it.
func TestJoinLargeWorld(t *testing.T) {
	s, url := newStrictWorld(t, nil, true)
	const extra = 4 * outQueue
	s.mu.Lock()
	for range extra {
		s.world.Add(&sim.Ent{ID: s.nextWorldID(), Kind: sim.EntityKind(protocol.EntityTypeTarget), Pos: [3]float64{0, -150, 0}, Quat: [4]float64{0, 0, 0, 1}, Health: 1, Def: "target"})
	}
	s.syncWorldEnts()
	s.mu.Unlock()
	ws := hello(t, url, "", "Kade")
	ack, err := protocol.DecodeHelloAck(ws.nextOf(t, protocol.MsgHelloAck))
	if err != nil {
		t.Fatal(err)
	}
	spawns := map[uint32]bool{}
	for !spawns[ack.EntityID] {
		sp, err := protocol.DecodeSpawn(ws.nextOf(t, protocol.MsgSpawn))
		if err != nil {
			t.Fatal(err)
		}
		spawns[sp.EntityID] = true
	}
	if len(spawns) <= extra {
		t.Fatalf("own spawn after %d others, want more than %d", len(spawns)-1, extra)
	}
	ws.nextOf(t, protocol.MsgSnapshot) // still connected
}
