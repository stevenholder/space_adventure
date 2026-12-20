package server

// Phase 33 machines (GDD "Machines"; ROADMAP C239, C240): job timing from
// wall-clock stamps with offline catch-up, a restart mid-queue, the linked
// chest's pull and push, and the cmd over the real wire.

import (
	"context"
	"encoding/json"
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// addMachine puts a machine of item with m at pos into s's world.
func addMachine(s *Server, item string, pos sim.Vec, owner string, m *machineState) *sim.Ent {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.newStructureEnt(item, pos, &structureState{Key: "m_" + item, Owner: owner, OwnerName: "Kade", Machine: m})
	s.world.Add(e)
	return e
}

func addChest(s *Server, key string, pos sim.Vec, owner string, stacks ...store.Stack) *sim.Ent {
	s.mu.Lock()
	defer s.mu.Unlock()
	e := s.newStructureEnt("structure.chest", pos, &structureState{Key: key, Owner: owner, OwnerName: "Kade", Stacks: stacks})
	s.world.Add(e)
	return e
}

func ingotJob(qty int, unitMs int64) machineJob {
	return machineJob{Recipe: "recipe.mat.ingot.iron", Qty: qty, Level: 1, Maker: "Kade", Token: "tok-kade", UnitMs: unitMs}
}

func TestMachineTimingAndOfflineCatchUp(t *testing.T) {
	s, err := New(terrain.Generate(1337), 1337)
	if err != nil {
		t.Fatal(err)
	}
	m := &machineState{In: []store.Stack{{Item: "mat.ore.iron", Qty: 10, Grade: 3}}, Jobs: []machineJob{ingotJob(3, 1000)}}
	e := addMachine(s, "structure.smelter", ground(s, sim.Vec{0, 1, 0}), "tok-kade", m)
	xp := s.reg.Recipes["recipe.mat.ingot.iron"].XP
	const t0 = int64(1_000_000)
	s.mu.Lock()
	defer s.mu.Unlock()
	s.stepMachineLocked(e, m, t0)
	if m.StartMs != t0 || len(m.Held) != 1 || m.Held[0].Qty != 2 || sim.CountItem(&store.Player{Inventory: m.In}, "mat.ore.iron") != 8 {
		t.Fatalf("first unit did not start at t0: start %d held %+v in %+v", m.StartMs, m.Held, m.In)
	}
	s.stepMachineLocked(e, m, t0+999)
	if len(m.Out) != 0 {
		t.Fatal("landed before its time")
	}
	s.stepMachineLocked(e, m, t0+1000)
	if len(m.Out) != 1 || m.Out[0].Qty != 1 || m.Out[0].Grade != 3 || m.StartMs != t0+1000 || m.Jobs[0].Done != 1 {
		t.Fatalf("at 1 s: out %+v start %d done %d (want one grade-3 ingot, the next unit chained at t0+1000)", m.Out, m.StartMs, m.Jobs[0].Done)
	}
	// Nobody steps it for an hour (the owner logged out): the next step
	// lands the other two, each from the end of the last, and the queue
	// empties; the XP waits for the queuer.
	s.stepMachineLocked(e, m, t0+3_600_000)
	if len(m.Jobs) != 0 || m.StartMs != 0 || m.Out[0].Qty != 3 || sim.CountItem(&store.Player{Inventory: m.In}, "mat.ore.iron") != 4 {
		t.Fatalf("catch-up: jobs %d start %d out %+v in %+v", len(m.Jobs), m.StartMs, m.Out, m.In)
	}
	if got := m.XPOwed["tok-kade"]["smithing"]; got != 3*xp {
		t.Fatalf("owed %d smithing XP, want %d", got, 3*xp)
	}
	// A job for more than the buffer holds runs dry and says so.
	m.Jobs = []machineJob{ingotJob(5, 1000)}
	s.stepMachineLocked(e, m, t0+4_000_000)
	s.stepMachineLocked(e, m, t0+4_010_000)
	if m.Jobs[0].Done != 2 || m.Stalled != "missing_materials" || m.StartMs != 0 {
		t.Fatalf("dry: done %d stalled %q start %d", m.Jobs[0].Done, m.Stalled, m.StartMs)
	}
	// Inputs arrive later: the unit starts THEN, not back at the stall.
	m.In = append(m.In, store.Stack{Item: "mat.ore.iron", Qty: 2})
	s.stepMachineLocked(e, m, t0+5_000_000)
	if m.StartMs != t0+5_000_000 || m.Stalled != "" {
		t.Fatalf("restart after a stall: start %d stalled %q", m.StartMs, m.Stalled)
	}
}

func TestMachineLinkedChests(t *testing.T) {
	s, err := New(terrain.Generate(1337), 1337)
	if err != nil {
		t.Fatal(err)
	}
	base := ground(s, sim.Vec{0, 1, 0})
	up := terrain.Normalize(base)
	ref, right := yawBasis(up)
	m := &machineState{Jobs: []machineJob{ingotJob(3, 1000)}, LinkIn: "c_in", LinkOut: "c_out"}
	e := addMachine(s, "structure.smelter", base, "tok-kade", m)
	in := addChest(s, "c_in", ground(s, base.Add(ref.Scale(3))), "tok-kade",
		store.Stack{Item: "mat.ore.iron", Qty: 3}, store.Stack{Item: "mat.ore.iron", Qty: 3, Grade: 2})
	out := addChest(s, "c_out", ground(s, base.Add(right.Scale(3))), "tok-kade")
	far := addChest(s, "c_far", ground(s, base.Add(ref.Scale(12))), "tok-kade", store.Stack{Item: "mat.ore.iron", Qty: 9})
	const t0 = int64(5_000_000)
	s.mu.Lock()
	defer s.mu.Unlock()
	keys := s.stepMachineLocked(e, m, t0)
	// One unit's need (2 ore, lowest grade first) left the chest, no more.
	if left := sim.CountItem(&store.Player{Inventory: structureOf(in).Stacks}, "mat.ore.iron"); left != 4 || len(m.Held) != 1 || m.Held[0].Qty != 2 || sim.GradeOf(m.Held[0]) != 1 {
		t.Fatalf("pull: chest left %d, held %+v", left, m.Held)
	}
	if !containsKey(keys, "c_in") || !containsKey(keys, "m_structure.smelter") {
		t.Fatalf("changed rows %v, want the chest and the machine", keys)
	}
	keys = s.stepMachineLocked(e, m, t0+10_000)
	// All three landed and went straight to the output chest; the last
	// unit mixed grade 1 and 2 ore: floor(1.5) = grade 1... the second
	// pulled 1 + 1 (g1 then g2) — the output grades follow the held ones.
	got := structureOf(out).Stacks
	if sim.CountItem(&store.Player{Inventory: got}, "mat.ore.iron") != 0 || sim.CountItem(&store.Player{Inventory: got}, "mat.ingot.iron") != 3 || len(m.Out) != 0 {
		t.Fatalf("push: out chest %+v, buffer %+v", got, m.Out)
	}
	if !containsKey(keys, "c_out") {
		t.Fatalf("changed rows %v, want the output chest", keys)
	}
	// A chest past the link reach is not a container: no link, no pull.
	m.LinkIn = "c_far"
	m.Jobs = []machineJob{ingotJob(1, 1000)}
	s.stepMachineLocked(e, m, t0+20_000)
	if m.StartMs != 0 || m.Stalled != "missing_materials" || len(structureOf(far).Stacks) != 1 {
		t.Fatalf("far chest fed the machine: start %d stalled %q", m.StartMs, m.Stalled)
	}
	if v := s.machineViewLocked(e, m, t0); v.LinkIn != 0 || v.LinkOut != out.ID {
		t.Fatalf("view links in %d out %d, want 0 and %d", v.LinkIn, v.LinkOut, out.ID)
	}
}

func containsKey(keys []string, k string) bool {
	for _, x := range keys {
		if x == k {
			return true
		}
	}
	return false
}

// C239 at the store: a machine row written mid-queue comes back after a
// restart and lands what its time says, with nobody online.
func TestMachineSurvivesRestart(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	w0, err := New(terrain.Generate(1337), 1337)
	if err != nil {
		t.Fatal(err)
	}
	p := ground(w0, sim.Vec{0, 1, 0})
	now := time.Now().UnixMilli()
	m := &machineState{In: []store.Stack{{Item: "mat.ore.iron", Qty: 4}}, Jobs: []machineJob{ingotJob(3, 1000)},
		StartMs: now - 60_000, Held: []store.Stack{{Item: "mat.ore.iron", Qty: 2, Grade: 4}}}
	m.Jobs[0].Token = kade
	if err := st.PutStructure(ctx, &store.Structure{ID: "s_m", Owner: kade, OwnerName: "Kade", Item: "structure.smelter",
		Pos: p, PlacedMs: 1, Machine: encodeMachine(m)}); err != nil {
		t.Fatal(err)
	}
	s, _ := newStrictWorld(t, st, false)
	s.mu.Lock()
	keys := s.stepMachinesLocked()
	var got *machineState
	for _, e := range s.world.Ents {
		if sst := structureOf(e); sst != nil && sst.Key == "s_m" {
			got = sst.Machine
		}
	}
	s.mu.Unlock()
	if got == nil {
		t.Fatal("the machine did not load")
	}
	if len(got.Jobs) != 0 || len(got.Out) != 2 || sim.CountItem(&store.Player{Inventory: got.Out}, "mat.ingot.iron") != 3 {
		t.Fatalf("after the restart: jobs %+v out %+v", got.Jobs, got.Out)
	}
	s.persistKeys(keys)
	rows, err := st.ListStructures(ctx)
	if err != nil {
		t.Fatal(err)
	}
	var back machineState
	for _, r := range rows {
		if r.ID == "s_m" {
			if err := json.Unmarshal([]byte(r.Machine), &back); err != nil {
				t.Fatal(err)
			}
		}
	}
	if len(back.Jobs) != 0 || back.XPOwed[kade]["smithing"] == 0 {
		t.Fatalf("stored machine %+v", back)
	}
}

// The cmd over the wire: place a smelter, fill its input buffer, queue,
// refusals, the view, a link, collect with the XP paid.
func TestMachineCmd(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	s.SetTimeScale(0.001) // a 3 s smelt is 3 ms
	a, c := joinToken(t, s, url, kade)
	pos, f := flatSpot(t, s)
	standAt(s, c, pos, f, sim.Vec{})
	give(c, store.Stack{Item: "structure.smelter", Qty: 1}, store.Stack{Item: "mat.ore.iron", Qty: 10, Grade: 2},
		store.Stack{Item: "mat.steel", Qty: 1})
	id := placedID(t, a.cmdOK(t, 1, protocol.OpPlace, `{"item":"structure.smelter"}`))
	standAt(s, c, pos, f, aimLook(pos, placeTarget(s, pos, f)))

	machine := func(seq uint16, body string) protocol.CmdResult {
		return a.cmd(t, seq, protocol.OpMachine, fmt.Sprintf(`{"structure":%d,%s}`, id, body))
	}
	if r := refusal(t, machine(2, `"action":"queue","recipe":"recipe.mat.gear","qty":1`)); r != "wrong_station" {
		t.Fatalf("a part at the smelter: %s", r)
	}
	if r := refusal(t, a.cmd(t, 3, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":4,"side":"out"}`, id))); r != "wrong_station" {
		t.Fatalf("a put into the output buffer: %s", r)
	}
	a.cmdOK(t, 4, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":4}`, id))
	var v machineView
	if err := json.Unmarshal(machine(5, `"action":"queue","recipe":"recipe.mat.ingot.iron","qty":2`).Data, &v); err != nil || len(v.Jobs) != 1 {
		t.Fatalf("queue: %+v %v", v, err)
	}
	// Two ingots land within a few machine steps (1 s each).
	var view machineView
	for deadline := time.Now().Add(4 * time.Second); time.Now().Before(deadline); time.Sleep(250 * time.Millisecond) {
		_ = json.Unmarshal(machine(90, `"action":"peek"`).Data, &view)
		if sim.CountItem(&store.Player{Inventory: view.Out}, "mat.ingot.iron") >= 2 {
			break
		}
	}
	if n := sim.CountItem(&store.Player{Inventory: view.Out}, "mat.ingot.iron"); n < 2 || view.Out[0].Grade != 2 {
		t.Fatalf("out buffer %+v, want two grade-2 ingots", view.Out)
	}
	// The cap: twenty stalled jobs (steel wants carbon the buffer lacks;
	// injected — the wire's cmd rate limit is 10/s), then one more is
	// refused.
	s.mu.Lock()
	m := structureOf(s.world.Ents[id]).Machine
	for len(m.Jobs) < machineQueueMax {
		m.Jobs = append(m.Jobs, machineJob{Recipe: "recipe.mat.steel", Qty: 1, Level: 1, Maker: "Kade", UnitMs: 1000})
	}
	s.mu.Unlock()
	if r := refusal(t, machine(6, `"action":"queue","recipe":"recipe.mat.ingot.iron","qty":1`)); r != "queue_full" {
		t.Fatalf("past the cap: %s", r)
	}
	s.mu.Lock()
	m.Jobs, m.Stalled = nil, ""
	s.mu.Unlock()
	if r := refusal(t, machine(91, `"action":"link","side":"in","target":4000000000`)); r != "no_target" {
		t.Fatalf("link to nothing: %s", r)
	}
	r := a.cmdOK(t, 92, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"mat.ingot.iron","qty":2}`, id))
	var took struct {
		Inventory []store.Stack `json:"inventory"`
		Machine   machineView   `json:"machine"`
	}
	_ = json.Unmarshal(r.Data, &took)
	if sim.CountPick(&store.Player{Inventory: took.Inventory}, "mat.ingot.iron", 2) != 2 || took.Machine.Structure != id {
		t.Fatalf("take: %s", r.Data)
	}
	// The queuer's XP was paid on the first touch after the units landed
	// (a peek above, or this take); it lands with the next skills sweep (once a second).
	for deadline := time.Now().Add(3 * time.Second); c.ident.Snapshot().Skills.XP["smithing"] == 0; time.Sleep(50 * time.Millisecond) {
		if time.Now().After(deadline) {
			t.Fatal("the paid smithing XP never reached the sheet")
		}
	}
	// Not empty (ore in its input buffer): the pick-up is refused.
	a.cmdOK(t, 94, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":1}`, id))
	if r := refusal(t, a.cmd(t, 93, protocol.OpPickUp, fmt.Sprintf(`{"structure":%d}`, id))); r != "not_empty" {
		t.Fatalf("pick up a busy machine: %s", r)
	}
}
