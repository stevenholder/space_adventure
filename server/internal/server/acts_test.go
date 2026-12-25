package server

import (
	"math"
	"strconv"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// TestActsAreShown: somebody else is told of a reload, a medkit, a thrown
// charge and work that begins and ends; not of a refused cmd, nor of a
// reload with nothing to load.
func TestActsAreShown(t *testing.T) {
	srv, url := newTestServer(t)
	a, id := joinClient(t, url, "doer")
	ob, _ := joinClient(t, url, "observer")
	b := &pClient{ws: ob}
	c := published(srv, id)
	c.ident.Mutate(func(p *store.Player) {
		for item, n := range map[string]int{"weapon.pulse": 1, "ammo.cell": 100, "consumable.medkit": 1, "throw.frag": 1, "tool.drill": 1} {
			if err := sim.AddItem(p, item, n, srv.reg); err != nil {
				t.Fatal(err)
			}
		}
	})
	seq := uint16(0)
	do := func(op uint16, body string, want uint8) {
		t.Helper()
		seq++
		if r := sendCmd(t, a, seq, op, body); r.Status != want {
			t.Fatalf("op %#x %s: status %d (%s), want %d", op, body, r.Status, r.Data, want)
		}
	}
	next := func(kind uint8, detail string) int {
		t.Helper()
		ev := b.event(t, protocol.EventAct)
		if ev.EntityID != id || len(ev.Data) < 3 || ev.Data[0] != kind || string(ev.Data[3:]) != detail {
			t.Fatalf("act %v of %d, want kind %d %q of %d", ev.Data, ev.EntityID, kind, detail, id)
		}
		return int(ev.Data[1]) | int(ev.Data[2])<<8
	}

	do(protocol.OpEquip, `{"slot":"primary","item":"weapon.pulse"}`, protocol.StatusOK)
	srv.mu.Lock()
	c.entity.Magazine = 3
	c.vitals.Health, c.entity.Health = 40, 40
	srv.mu.Unlock()
	do(protocol.OpReload, `{}`, protocol.StatusOK)
	want := int(math.Ceil(srv.reg.Items["weapon.pulse"].Weapon.ReloadTime * sim.TickHz))
	if got := next(protocol.ActReload, ""); got < want-1 || got > want {
		t.Fatalf("a reload of %d ticks, want %d", got, want)
	}
	srv.mu.Lock()
	c.entity.ReloadUntil = 0 // it is over
	srv.mu.Unlock()
	do(protocol.OpReload, `{}`, protocol.StatusOK) // full: nothing to show
	do(protocol.OpUse, `{"item":"consumable.stim"}`, protocol.StatusRefused)
	do(protocol.OpUse, `{"item":"consumable.medkit"}`, protocol.StatusOK)
	next(protocol.ActUse, "consumable.medkit")
	do(protocol.OpUse, `{"item":"throw.frag"}`, protocol.StatusOK)
	next(protocol.ActThrow, "throw.frag")

	srv.mu.Lock()
	node := uint32(0)
	for nid, e := range srv.world.Ents {
		if e.Kind == sim.EntityKind(protocol.EntityTypeNode) && e.Health > 0 && srv.reg.Nodes[e.Def].Tool == "tool.drill.crude" {
			node = nid
			break
		}
	}
	if !srv.startGather(c, node, 400, true) {
		t.Fatal("no gather")
	}
	srv.mu.Unlock()
	if got := next(protocol.ActWork, "gather"); got < 390 || got > 400 {
		t.Fatalf("%d ticks of work left, want about 400", got)
	}
	do(protocol.OpGatherCancel, `{}`, protocol.StatusOK)
	next(protocol.ActStop, "")

	do(protocol.OpEmote, `{"id":"dance"}`, protocol.StatusOK)
	next(protocol.ActEmote, "dance")
	do(protocol.OpEmote, `{"id":"moonwalk"}`, protocol.StatusRefused)

	// With a tool the detail names it: that is what the others see in the hand.
	do(protocol.OpEquip, `{"slot":"tool","item":"tool.drill"}`, protocol.StatusOK)
	srv.mu.Lock()
	at := sim.Vec(srv.world.Ents[node].Pos)
	srv.mu.Unlock()
	standAt(srv, c, at, c.entity.State.Facing, at.Scale(-1/at.Len())) // on it, looking down
	do(protocol.OpGather, `{"node":`+strconv.Itoa(int(node))+`}`, protocol.StatusOK)
	next(protocol.ActWork, "gather:tool.drill")
	do(protocol.OpEmote, `{"id":"dance"}`, protocol.StatusRefused) // hands full
}

func TestPitchQ(t *testing.T) {
	up := sim.Vec{0, 1, 0}
	for _, c := range []struct {
		dir  sim.Vec
		want int8
	}{{sim.Vec{1, 0, 0}, 0}, {up, 127}, {sim.Vec{0, -1, 0}, -127}, {sim.Vec{math.Sqrt2 / 2, math.Sqrt2 / 2, 0}, 64}} {
		if got := pitchQOf(up, c.dir); got != c.want {
			t.Errorf("pitch of %v is %d, want %d", c.dir, got, c.want)
		}
	}
}

// TestNPCAimsUpAndDown: an NPC's row says how far up it aims while it has a
// target, and level without one.
func TestNPCAimsUpAndDown(t *testing.T) {
	srv, url := newTestServer(t)
	_, id := joinClient(t, url, "target")
	c := published(srv, id)
	srv.mu.Lock()
	defer srv.mu.Unlock()
	var n *npcAI
	for _, o := range srv.npcAI {
		if o.arch.ProjectileSpeed > 0 && !o.arch.Guard && o.ent.Health > 0 {
			n = o
			break
		}
	}
	if n == nil {
		t.Skip("no shooter in the test world")
	}
	srv.stepNPCs(srv.tickNo)
	if n.ent.PitchQ != 0 {
		t.Fatalf("idle and aims at %d", n.ent.PitchQ)
	}
	at := sim.Vec(n.ent.Pos)
	side := sim.Vec{at[1], -at[0], 0}
	c.entity.State.Pos = at.Add(side.Scale(8 / side.Len())).Add(at.Scale(6 / at.Len()))
	for i := 0; i < 40 && n.ent.PitchQ == 0; i++ {
		srv.stepNPCs(srv.tickNo)
	}
	if n.ent.PitchQ < 20 {
		t.Fatalf("a target 6 m up and 8 m away: pitch_q %d", n.ent.PitchQ)
	}
}
