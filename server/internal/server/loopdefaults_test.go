package server

import (
	"context"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Loop defaults (2026-12-20), item 1: a gather never lands a unit that
// would take the carrier past the pinned weight (1.5 × capacity). It may
// still make the body OVERLOADED. The cmd refuses `pinned` when not even
// one unit fits; a yield that would cross the line lands only what fits.
func TestGatherStopsAtPinned(t *testing.T) {
	// The bag: scrap (1 kg each, one stack ≤ 50) and iron (1 kg) on top.
	iron := func(n int) []store.Stack {
		scrap := min(n, 50)
		out := []store.Stack{{Item: "mat.scrap", Qty: scrap}}
		if n > scrap {
			out = append(out, store.Stack{Item: "mat.ore.iron", Qty: n - scrap})
		}
		return out
	}
	p := &store.Player{Inventory: iron(41), Equipped: map[string]store.Stack{"tool": {Item: "tool.drill", Qty: 1}}}
	w := artisanWorld(p, shopNPC(), 5)
	w.Reg.InvSlots = 40
	it := w.Reg.Items["mat.ore.iron"]
	it.Weight = 1
	w.Reg.Items["mat.ore.iron"] = it
	sc := w.Reg.Items["mat.scrap"]
	sc.Weight = 1
	w.Reg.Items["mat.scrap"] = sc
	lookAt(&w, nodeAimHeight)
	w.Gather = func(uint32, int, bool) bool { return true }
	capacity := sim.CarryOf(w.Reg, p, skillLevel(p, "athletics")).Capacity // 40.3 at Athletics 1
	pinnedAt := capacity * sim.OverloadAt                                  // 60.45

	// Over capacity (OVERLOADED) is still gatherable.
	if c := sim.CarryOf(w.Reg, p, 1); c.Load != sim.LoadOver {
		t.Fatalf("41 kg should be overloaded, got load %d (cap %.2f)", c.Load, capacity)
	}
	if st, m := run(w, protocol.OpGather, `{"node":3}`); st != protocol.StatusOK {
		t.Fatalf("overloaded gather: %d %v", st, m)
	}
	// One more unit still fits under the pinned line: the channel starts.
	p.Inventory = iron(int(pinnedAt) - 1)
	if st, m := run(w, protocol.OpGather, `{"node":3}`); st != protocol.StatusOK {
		t.Fatalf("one unit short of pinned: %d %v", st, m)
	}
	// Not one unit fits: refused `pinned`.
	p.Inventory = iron(int(pinnedAt))
	if st, m := run(w, protocol.OpGather, `{"node":3}`); st != protocol.StatusRefused || m["reason"] != sim.ReasonPinned {
		t.Fatalf("at the pinned line: %d %v, want refused pinned", st, m)
	}

	// The yield: 2 units due with room for 1 lands 1 ("done", qty 1);
	// the next yield lands nothing and ends `pinned`, no XP.
	s, a, c := craftClient(t, iron(int(pinnedAt)-1))
	room := sim.CarryOf(s.reg, ptr(c.ident.Snapshot()), 1)
	if room.Load != sim.LoadOver || room.PinnedRoom() < 1 || room.PinnedRoom() >= 2 {
		t.Fatalf("fixture: %+v room %.2f (the real data's iron and scrap must weigh 1 kg)", room, room.PinnedRoom())
	}
	nd := defs.Node{ID: "node.test", Skill: "mining", XP: 25}
	due := func() {
		s.mu.Lock()
		c.gather = gatherState{node: 999, ticks: 1}
		s.mu.Unlock()
		s.drainYields([]yield{{c: c, node: 999, def: nd, items: []defs.ItemQty{{Item: "mat.ore.iron", Qty: 2}}}})
	}
	end := func() map[string]any {
		var m map[string]any
		if err := json.Unmarshal(a.event(t, protocol.EventGatherEnd).Data, &m); err != nil {
			t.Fatal(err)
		}
		return m
	}
	due()
	if m := end(); m["reason"] != "done" || m["qty"].(float64) != 1 {
		t.Fatalf("partial yield: %v", m)
	}
	if n := count(c, "mat.ore.iron") + count(c, "mat.scrap"); n != int(pinnedAt) {
		t.Fatalf("after the partial yield: %d kg, want %d", n, int(pinnedAt))
	}
	xp := c.ident.Snapshot().Skills.XP["mining"]
	due()
	if m := end(); m["reason"] != sim.ReasonPinned {
		t.Fatalf("full yield past pinned: %v", m)
	}
	if n := count(c, "mat.ore.iron") + count(c, "mat.scrap"); n != int(pinnedAt) {
		t.Fatalf("a unit landed past pinned: %d kg", n)
	}
	if got := c.ident.Snapshot().Skills.XP["mining"]; got != xp {
		t.Fatalf("XP paid for nothing: %d → %d", xp, got)
	}
	if l := sim.CarryOf(s.reg, ptr(c.ident.Snapshot()), 1).Load; l == sim.LoadPinned {
		t.Fatal("the gatherer is pinned")
	}
}

// Loop defaults (2026-12-20), item 2: a dead wildlife herd member does not
// respawn while a living player stands within its aggro radius of its
// post; it respawns the first ticks after the area is clear. A zone NPC
// (camp, outpost) respawns on its timer whoever stands there.
func TestHerdRespawnWaitsForClearPost(t *testing.T) {
	s, url := newTestServer(t)
	a := joinPlayer(t, url, "looter")
	a.awaitPublished(t)
	s.mu.Lock()
	c := s.clients[a.id]
	var yeti, grunt *npcAI
	for _, n := range s.npcAI {
		switch {
		case n.herd && n.ent.Def == "mob.big.yeti":
			yeti = n
		case !n.herd && grunt == nil && n.arch.AggroRadius > 0 && !n.arch.Guard:
			grunt = n
		}
	}
	s.mu.Unlock()
	if yeti == nil || grunt == nil {
		t.Fatalf("fixture: yeti %v zone npc %v", yeti != nil, grunt != nil)
	}
	post := func(n *npcAI) sim.Vec {
		s.mu.Lock()
		defer s.mu.Unlock()
		return sim.Vec(n.ent.Data.(*sim.NPCState).Post)
	}
	// kill puts n dead with `left` ticks on its respawn timer.
	kill := func(n *npcAI, left int) {
		t.Helper()
		s.mu.Lock()
		n.ent.Health = 0
		s.mu.Unlock()
		deadline := time.Now().Add(2 * time.Second)
		for {
			s.mu.Lock()
			dead := n.ent.Flags&protocol.FlagDead != 0
			if dead {
				n.ent.Data.(*sim.NPCState).RespawnTicks = left
			}
			s.mu.Unlock()
			if dead {
				return
			}
			if time.Now().After(deadline) {
				t.Fatal("never died")
			}
			time.Sleep(10 * time.Millisecond)
		}
	}
	dead := func(n *npcAI) bool {
		s.mu.Lock()
		defer s.mu.Unlock()
		return n.ent.Flags&protocol.FlagDead != 0
	}
	stand := func(at sim.Vec) {
		up := terrain.Normalize(at)
		f := terrain.Normalize(terrain.Cross(up, sim.Vec{0, 0, 1}))
		standAt(s, c, ground(s, at.Add(f.Scale(2))), f, sim.Vec{})
	}

	// A herd member with a player on its post: held well past its timer.
	stand(post(yeti))
	kill(yeti, 4)
	time.Sleep(600 * time.Millisecond) // 12 ticks: the timer had 4
	if !dead(yeti) {
		pp := post(yeti)
		s.mu.Lock()
		d := sim.Vec(c.entity.State.Pos).Sub(pp).Len()
		h := c.vitals.Health
		s.mu.Unlock()
		t.Fatalf("the herd member respawned on top of a player standing at its post (player %.1f m off, health %d, aggro %.0f)", d, h, yeti.arch.AggroRadius)
	}
	// The player walks off past the aggro radius: it respawns at once.
	far := post(yeti).Add(terrain.Normalize(terrain.Cross(terrain.Normalize(post(yeti)), sim.Vec{0, 0, 1})).Scale(yeti.arch.AggroRadius + 15))
	standAt(s, c, ground(s, far), sim.Vec{1, 0, 0}, sim.Vec{})
	time.Sleep(300 * time.Millisecond)
	if dead(yeti) {
		t.Fatal("the herd member stayed dead after the area cleared")
	}

	// A zone NPC is not held.
	stand(post(grunt))
	kill(grunt, 4)
	time.Sleep(600 * time.Millisecond)
	if dead(grunt) {
		t.Fatalf("zone NPC %s held its respawn", grunt.ent.Def)
	}
}

// Loop defaults (2026-12-20), item 4: a gun's progress toward its next
// wear point lives on the instance, so shots fired across a reconnect and
// a server restart still add up: 30 + 10 + 10 shots cost the rifle 1
// durability (it used to be a per-connection counter, reset each join).
func TestGunWearSurvivesReconnect(t *testing.T) {
	singleHostOnly(t, "it brings its own stores")
	t.Run("sqlite", func(t *testing.T) { gunWearAcrossSessions(t, openTestStore(t)) })
	t.Run("postgres", func(t *testing.T) {
		dsn := os.Getenv("TEST_DATABASE_URL")
		if dsn == "" {
			t.Skip("TEST_DATABASE_URL not set; run `make test-pg` or point it at a throwaway Postgres")
		}
		st, err := store.Open(dsn)
		if err != nil {
			t.Fatal(err)
		}
		wipe := func() { st.DB.Exec(`DROP SCHEMA public CASCADE`); st.DB.Exec(`CREATE SCHEMA public`) }
		wipe()
		t.Cleanup(func() { wipe(); st.Close() })
		if err := st.Migrate(context.Background()); err != nil {
			t.Fatal(err)
		}
		gunWearAcrossSessions(t, st)
	})
}

func gunWearAcrossSessions(t *testing.T, st *store.Store) {
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	rifle, err := sim.NewInstance(s.reg, "weapon.pulse", "", "", sim.BaseQuality)
	if err != nil {
		t.Fatal(err)
	}
	give(ca, rifle, store.Stack{Item: "ammo.cell", Qty: 300})
	a.cmdOK(t, 1, protocol.OpEquip, fmt.Sprintf(`{"slot":"primary","uid":%d}`, rifle.UID))

	shoot := func(s *Server, c *client, n int) {
		t.Helper()
		time.Sleep(500 * time.Millisecond) // the shooter's rewind history fills
		for i := 0; i < n; i++ {
			s.mu.Lock()
			c.entity.LastFireTick, c.entity.ReloadUntil, c.entity.Magazine = 0, 0, 30
			up := terrain.Normalize(sim.Vec(c.entity.State.Pos))
			s.mu.Unlock()
			s.fire(c, protocol.Fire{Seq: 1, Dir: [3]float32{float32(up[0]), float32(up[1]), float32(up[2])}})
		}
		time.Sleep(time.Duration(2*gearSweepTicks) * time.Second / sim.TickHz) // two sweeps
	}
	durOf := func(c *client) int {
		st, _ := sim.FindUID(ptr(c.ident.Snapshot()), rifle.UID)
		return st.Dur
	}
	leave := func(p *pClient, c *client) {
		t.Helper()
		p.ws.conn.Close()
		deadline := time.Now().Add(3 * time.Second)
		for c.ident.Snapshot().Token != "" && time.Now().Before(deadline) {
			time.Sleep(20 * time.Millisecond)
			if pl, err := st.GetPlayer(context.Background(), kade); err == nil && pl != nil {
				if _, ok := sim.FindUID(pl, rifle.UID); ok {
					break
				}
			}
		}
		time.Sleep(300 * time.Millisecond) // the final save
	}

	shoot(s, ca, 30)
	if d := durOf(ca); d != rifle.DurMax {
		t.Fatalf("30 shots already wore the rifle: %d/%d", d, rifle.DurMax)
	}
	leave(a, ca)
	a, ca = joinToken(t, s, url, kade) // reconnect, same server
	shoot(s, ca, 10)
	if d := durOf(ca); d != rifle.DurMax {
		t.Fatalf("40 shots wore the rifle: %d/%d", d, rifle.DurMax)
	}
	leave(a, ca)
	s2, url2 := newStrictWorld(t, st, false) // a restart: a fresh process on the same store
	_, cb := joinToken(t, s2, url2, kade)
	shoot(s2, cb, 10)
	if d := durOf(cb); d != rifle.DurMax-1 {
		t.Fatalf("50 shots over three sessions: rifle at %d/%d, want %d", d, rifle.DurMax, rifle.DurMax-1)
	}
}

// Loop defaults (2026-12-20), item 5: a starter kill mission pays at least
// four times the cells a new player burns on it. The run: a Crude Pocket
// Pulser (quality 16, as TestFightTable), body shots, one cell a shot at
// the quartermaster's price, and the playtest's hit rate of one in three
// (it spent about 24 cells, 48 CR, on the four blobs).
func TestStarterCullPaysForItsAmmo(t *testing.T) {
	s, _ := newTestServer(t)
	reg := s.reg
	var price int64
	for _, row := range reg.NPCs["npc.quartermaster"].Stock {
		if row.Item == "ammo.cell" {
			price = row.Price
		}
	}
	w := reg.Items["weapon.sidearm"].Weapon
	if price <= 0 || w == nil || w.AmmoItem != "ammo.cell" {
		t.Fatalf("fixture: cell price %d, sidearm %+v", price, w)
	}
	st := sim.Strike{Damage: sim.ScaleByQuality(w.Damage, 16), Type: w.DamageType, Pen: w.Pen}
	n := 0
	for _, m := range reg.Missions {
		if !m.Starter || m.Type != "kill" {
			continue
		}
		n++
		a := reg.NPCs[m.Archetype]
		p := sim.NPCProtection(reg, a)
		per := sim.Resolve(st, sim.ZoneTorso, &p).Damage
		hits := (a.MaxHealth + per - 1) / per
		for _, rate := range []float64{0.6, 1.0 / 3} {
			shots := m.Count * int(math.Ceil(float64(hits)/rate-1e-9))
			cost := int64(shots) * price
			t.Logf("%s: %d × %s (%d hp, %d a hit): %d shots at %.0f %% hits = %d CR of %d (%.0f %%)",
				m.ID, m.Count, m.Archetype, a.MaxHealth, per, shots, rate*100, cost, m.Reward, 100*float64(cost)/float64(m.Reward))
			if 4*cost > m.Reward {
				t.Errorf("%s: %d CR of cells at %.0f %% hits is over a quarter of its %d CR reward", m.ID, cost, rate*100, m.Reward)
			}
		}
	}
	if n == 0 {
		t.Fatal("no starter kill mission")
	}
}
