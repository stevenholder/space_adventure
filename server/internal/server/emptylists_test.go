package server

import (
	"encoding/json"
	"strings"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

// An empty bag is [] on the wire, never null (integration 2026-12-20: a
// character with nothing carried got "inventory": null — a nil Go slice).
func TestEmptyBagIsArray(t *testing.T) {
	p := &store.Player{Credits: 5, Equipped: map[string]store.Stack{}} // Inventory nil
	w := testWorld(p, shopNPC(), 5)
	res := handleCmd(newCmdRate(time.Now()), time.Now(), protocol.Cmd{Seq: 1, Opcode: protocol.OpInventory, Data: []byte(`{}`)}, w)
	if res.Status != protocol.StatusOK {
		t.Fatalf("inventory: status %d", res.Status)
	}
	if !strings.Contains(string(res.Data), `"inventory":[]`) {
		t.Fatalf("empty bag marshalled as %s, want \"inventory\":[]", res.Data)
	}
	// The other stack lists the server sends (machine buffers, a structure's
	// stacks) are store.Stacks too.
	if b, _ := json.Marshal(machineView{}); !strings.Contains(string(b), `"in":[]`) || !strings.Contains(string(b), `"out":[]`) {
		t.Fatalf("machine view with empty buffers: %s", b)
	}
	if b, _ := json.Marshal(machineState{}); !strings.Contains(string(b), `"in":[]`) || strings.Contains(string(b), "held") {
		t.Fatalf("machine state with empty buffers: %s", b)
	}
}
