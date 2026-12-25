package server

import (
	"context"
	"errors"
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// #284: the site of one host edits a character that plays on another. What it
// drops just before, or tries to after, exists once.
func TestEditThroughAnotherHost(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	ctx := context.Background()
	lying := func() (n int) {
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		for _, e := range r.haven.worldEnts {
			if _, ok := e.Data.(*sim.LootState); ok {
				n++
			}
		}
		return n
	}
	edit := func(name string) error {
		return r.space.EditCharacter(ctx, pilotToken, name, "hair.none", "skin.01", "suit.slate", "char.player")
	}
	f := fly(t, r.url, "?mesh=1")
	c := r.haven.pilot()
	var uid int64
	for _, st := range c.ident.Snapshot().Inventory {
		if st.UID != 0 {
			uid = st.UID
		}
	}
	before := lying()
	f.send(protocol.EncodeCmd(protocol.Cmd{Seq: 1, Opcode: protocol.OpDrop, Data: []byte(fmt.Sprintf(`{"uid":%d}`, uid))}))
	eventually(t, "the drop", func() bool { return lying() == before+1 })
	if err := edit("Kade Two"); err != nil {
		t.Fatal(err)
	}
	p, err := r.st.GetPlayer(ctx, pilotToken)
	if err != nil || p.Name != "Kade Two" {
		t.Fatalf("after the edit: %+v, %v", p, err)
	}
	if has(p.Inventory, uid) || lying() != before+1 {
		t.Fatalf("the rifle is in the bag: %t, and %d more lie there", has(p.Inventory, uid), lying()-before)
	}
	if r.haven.pilot() != nil || owner(t, r.st, pilotToken) != "" {
		t.Fatal("still in the game at the time of the edit")
	}

	// Rejoining and walking over the rifle cannot grant it, even after the drop lock ends.
	f = fly(t, r.url, "?mesh=1")
	c = r.haven.pilot()
	var target uint32
	eventually(t, "the rifle is in reach and ready to loot", func() bool {
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		for _, e := range r.haven.worldEnts {
			if st, ok := e.Data.(*sim.LootState); ok && st.Stack().UID == uid {
				c.entity.State.Pos = e.Pos
				target = e.ID
				return st.HoldTicks == 0
			}
		}
		return false
	})
	r.haven.skillsTick()
	if has(c.ident.Snapshot().Inventory, uid) || lying() != before+1 {
		t.Fatal("walking over the rifle picked it up")
	}
	f.send(protocol.EncodeCmd(protocol.Cmd{Seq: 1, Opcode: protocol.OpLoot, Data: []byte(fmt.Sprintf(`{"target":%d}`, target))}))
	eventually(t, "the rifle is picked up", func() bool {
		return has(c.ident.Snapshot().Inventory, uid) && lying() == before
	})

	// A host that does not answer keeps the character until its lease ends.
	r.scan(new(int), `UPDATE mesh_host SET addr = '127.0.0.1:1' WHERE host_uid = $1 RETURNING 1`, r.haven.mesh.host.UID)
	start := time.Now()
	if err := edit("Kade Three"); !errors.Is(err, mesh.ErrHeld) {
		t.Fatalf("an edit without the host's help: %v", err)
	}
	if d := time.Since(start); d > 3*time.Second {
		t.Fatalf("it took %v", d)
	}
	if p, _ := r.st.GetPlayer(ctx, pilotToken); p.Name != "Kade Two" || r.haven.pilot() == nil {
		t.Fatalf("refused, and yet: %+v", p)
	}
}
