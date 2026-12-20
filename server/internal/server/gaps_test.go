package server

// Gap fixes (2026-12-20): stats the sheet shows must do something.

import (
	"fmt"
	"math"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// A worn Rabbit's Foot adds its loot_extra to the wearer's kill extra-roll
// chance; taking it off takes it away.
func TestCharmLootExtra(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, ca := joinToken(t, s, url, kade)
	charm, err := sim.NewInstance(s.reg, "charm.rabbit", "", "", sim.BaseQuality)
	if err != nil {
		t.Fatal(err)
	}
	give(ca, charm)
	a.cmdOK(t, 1, protocol.OpEquip, fmt.Sprintf(`{"slot":"accessory1","uid":%d}`, charm.UID))
	lastGear(t, a, func(g gearBody) bool { return g.Equipped["accessory1"].UID == charm.UID })
	s.mu.Lock()
	got := c0(ca.lootCharm)
	s.mu.Unlock()
	if got != 0.05 {
		t.Fatalf("lootCharm %v with the charm on, want 0.05", got)
	}
	// The kill path itself (Phase 31: softdeath.go killLocked, which both a
	// straight kill and a downed NPC's bleed-out reach) stashes the charm on
	// the victim for its loot roll.
	if got, base := killStash(t, s, ca); c0(got-base) != 0.05 {
		t.Fatalf("kill stashed loot_extra %v over the skill's %v with the charm on, want +0.05", got, base)
	}
	a.cmdOK(t, 2, protocol.OpEquip, `{"slot":"accessory1","item":""}`)
	lastGear(t, a, func(g gearBody) bool { _, on := g.Equipped["accessory1"]; return !on })
	s.mu.Lock()
	got = ca.lootCharm
	s.mu.Unlock()
	if got != 0 {
		t.Fatalf("lootCharm %v with the charm off, want 0", got)
	}
	if got, base := killStash(t, s, ca); c0(got-base) != 0 {
		t.Fatalf("kill stashed loot_extra %v over the skill's %v with the charm off, want +0", got, base)
	}
}

// killStash kills the first NPC through killLocked under c and returns the
// loot_extra stashed on it and the skill-only share it should sit on.
func killStash(t *testing.T, s *Server, c *client) (got, base float64) {
	t.Helper()
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.npcAI) == 0 {
		t.Fatal("no NPCs in the world to kill")
	}
	n := s.npcAI[0]
	n.lootExtra = -1
	s.killLocked(c, "marksmanship", n.ent.ID)
	base = c.lootExtra
	if s.inDiscoveredPOI(c, n.ent.Pos) {
		base = c.lootExtraPOI
	}
	return n.lootExtra, base
}

func c0(v float64) float64 { return math.Round(v*1e9) / 1e9 }

// Recon's discovery_range stretches the discovery radius: level 1 is the
// fixed 84 m, a trained scout finds a POI from farther out.
func TestReconDiscoveryRange(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	_, ca := joinToken(t, s, url, kade)
	if r := s.discoveryMeters(ca); r != scoutDiscoveryMeters {
		t.Fatalf("untrained radius %v, want %v", r, scoutDiscoveryMeters)
	}
	ca.ident.Mutate(func(p *store.Player) { p.Skills.XP["recon"] = 1 << 40 })
	s.refreshSkillMults(ca)
	if r := s.discoveryMeters(ca); r <= scoutDiscoveryMeters {
		t.Fatalf("trained radius %v, want > %v", r, scoutDiscoveryMeters)
	}
}
