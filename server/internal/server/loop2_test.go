package server

import (
	"context"
	"fmt"
	"math"
	"strings"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Loop polish 2 (2026-12-20): the public spawn rover has a SHARED hold --
// anyone puts, anyone else takes -- so a new player's first haul needs no
// dock; it is not persisted. An owned rover's spawn row names its owner, so
// the client offers a hold only on its own vehicle.
func TestPublicRoverSharedHold(t *testing.T) {
	st := openTestStore(t)
	kade, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, ana)
	var pub *sim.Ent
	s.mu.Lock()
	for _, e := range s.world.Ents {
		if o, ok := ownedVehicle(e); ok && o == "" && e.Kind == sim.EntityKind(protocol.EntityTypeVehicle) {
			pub = e
		}
	}
	s.mu.Unlock()
	if pub == nil {
		t.Fatal("no public rover")
	}
	if got := string(spawnData(pub)); strings.Contains(got, "\x00") {
		t.Fatalf("the public rover's spawn row names an owner: %q", got)
	}
	vp := sim.Vec(pub.Pos)
	up := terrain.Normalize(vp)
	side := terrain.Normalize(terrain.Cross(up, sim.Vec{0, 0, 1}))
	stand := ground(s, vp.Add(side.Scale(4)))
	standAt(s, ca, stand, side.Scale(-1), sim.Vec{})
	give(ca, store.Stack{Item: "mat.ore.iron", Qty: 30})
	got := chestOf(t, a.cmdOK(t, 1, protocol.OpChestPut, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":30}`, pub.ID)))
	if len(got.Chest) != 1 || got.Chest[0].Qty != 30 || count(ca, "mat.ore.iron") != 0 {
		t.Fatalf("put into the shared hold: %+v", got)
	}
	// A stranger sees it and can take it: shared, not safe storage.
	standAt(s, cb, stand, side.Scale(-1), sim.Vec{})
	got = chestOf(t, b.cmdOK(t, 1, protocol.OpChestTake, fmt.Sprintf(`{"structure":%d,"item":"mat.ore.iron","qty":10}`, pub.ID)))
	if len(got.Chest) != 1 || got.Chest[0].Qty != 20 || count(cb, "mat.ore.iron") != 10 {
		t.Fatalf("a stranger's take: %+v, has %d", got, count(cb, "mat.ore.iron"))
	}
	// Never written to the store.
	rows, err := st.ListStructures(t.Context())
	if err != nil {
		t.Fatal(err)
	}
	for _, r := range rows {
		if strings.HasPrefix(r.ID, "cargo:") {
			t.Fatalf("a public hold was persisted: %s", r.ID)
		}
	}

	// An owned rover's row carries its owner's name.
	rover, _ := sim.NewInstance(s.reg, "vehicle.rover", "", "", sim.BaseQuality)
	give(ca, rover)
	s.syncOwnedVehicles(ca)
	s.mu.Lock()
	var mine *sim.Ent
	for _, e := range s.world.Ents {
		if o, ok := ownedVehicle(e); ok && o == kade {
			mine = e
		}
	}
	name := ca.ident.Snapshot().Name
	var data string
	if mine != nil {
		data = string(spawnData(mine))
	}
	s.mu.Unlock()
	if mine == nil || data != mine.Def+"\x00"+name || name == "" {
		t.Fatalf("owned rover spawn row %q, want %q", data, "<def>\\0"+name)
	}
}

// Loop polish 2: quitting while downed in contested space is a death -- the
// bag drops AND worn gear pays the death's durability hit (it used to dodge
// the hit, seen in the 2026-12-20 playtest: gloves 100/100 after the bag drop).
func TestQuitDownedPaysDeathWear(t *testing.T) {
	st := openTestStore(t)
	_, ana, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	b, cb := joinToken(t, s, url, ana)
	pos, f := contestedSpot(t, s)
	standAt(s, cb, pos, f, sim.Vec{})
	gloves, _ := sim.NewInstance(s.reg, "armor.gloves.scout", "", "", sim.BaseQuality)
	give(cb, gloves, store.Stack{Item: "mat.ore.iron", Qty: 3})
	cb.ident.Mutate(func(p *store.Player) { p.Equipped = map[string]store.Stack{"hands": gloves} })
	s.mu.Lock()
	s.hurtPlayer(cb.entity.ID, sim.Strike{Damage: 100, Type: "kinetic", Pen: 1}, sim.ZoneTorso, 0, false, false)
	downed := cb.vitals.Downed()
	s.mu.Unlock()
	if !downed {
		t.Fatal("not downed")
	}
	b.ws.conn.Close()
	var left store.Player
	for i := 0; i < 60; i++ {
		time.Sleep(50 * time.Millisecond)
		if p, err := st.GetPlayer(context.Background(), ana); err == nil && p != nil && len(p.Inventory) == 1 {
			left = *p
			break
		}
	}
	want := gloves.DurMax - max(1, int(math.Ceil(float64(gloves.DurMax)*sim.DeathWear)))
	if got := left.Equipped["hands"]; got.UID != gloves.UID || got.Dur != want {
		t.Fatalf("after quitting downed: worn %+v (dur want %d), bag %+v", got, want, left.Inventory)
	}
}
