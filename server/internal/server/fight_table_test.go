package server

import (
	"fmt"
	"math"
	"sort"
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Loop polish 2 (2026-12-20): the fight table. Every combat archetype's
// damage on a player through each armor set, from the data and the real
// armor formula (sim.Resolve on the strike npcStrike builds), and the
// starter's time to kill each with the Pocket Pulser. `go test -run
// TestFightTable -v` prints it; the asserts are the balance rules:
//
//   - a starter kill target (a starter kill mission's archetype) lets a
//     Scout-armored new player survive >= 10 s of one of them, and dies to
//     a crafted Crude Pocket Pulser in <= 8 s at a 60 % hit rate;
//   - no single camp or outpost raider downs a Scout-armored player in
//     under 6 s (a burst that takes 100 hp in 2 s is a tuning bug).
func TestFightTable(t *testing.T) {
	s, _ := newTestServer(t)
	reg := s.reg
	sets := []struct {
		name  string
		items []string
	}{
		{"none", nil},
		{"scout", []string{"armor.helmet.scout", "armor.suit.scout", "armor.legs.scout", "armor.gloves.scout", "armor.boots.scout"}},
		{"raider", []string{"armor.helmet.raider", "armor.suit.raider", "armor.legs.raider", "armor.boots.scout"}},
		{"bulwark", []string{"armor.helmet.bulwark", "armor.suit.bulwark", "armor.legs.bulwark", "armor.gloves.bulwark", "armor.boots.bulwark"}},
	}
	prot := map[string]sim.Protection{}
	for _, set := range sets {
		eq := map[string]store.Stack{}
		for _, id := range set.items {
			it, ok := reg.Items[id]
			if !ok {
				t.Fatalf("no item %s", id)
			}
			eq[it.Slot] = store.Stack{Item: id, Qty: 1, Quality: sim.BaseQuality}
		}
		prot[set.name] = sim.ProtectionOf(reg, eq)
	}

	// The attacks an archetype makes: mode, damage, cadence, wind-up.
	type attack struct {
		mode             string
		dmg              int
		interval, windup float64
		st               sim.Strike
	}
	attacksOf := func(a defs.NPC) []attack {
		var out []attack
		mw := s.npcMelee(a)
		if a.ProjectileSpeed > 0 {
			out = append(out, attack{"gun", a.AttackDamage, a.AttackInterval, a.AttackWindup, s.npcStrike(a, a.AttackDamage, true)})
			if mw != nil {
				d, iv := mw.Damage, mw.Interval
				if a.MeleeDamage > 0 {
					d = a.MeleeDamage
				}
				if a.MeleeInterval > 0 {
					iv = a.MeleeInterval
				}
				out = append(out, attack{"knife", d, iv, a.AttackWindup, s.npcStrike(a, d, false)})
			}
			return out
		}
		return append(out, attack{"melee", a.AttackDamage, a.AttackInterval, a.AttackWindup, s.npcStrike(a, a.AttackDamage, false)})
	}
	// toDown: seconds of uninterrupted hits until 100 hp is gone.
	toDown := func(at attack, p sim.Protection) (perHit int, secs float64) {
		perHit = sim.Resolve(at.st, sim.ZoneTorso, &p).Damage
		hits := int(math.Ceil(float64(sim.PlayerMaxHealth) / float64(perHit)))
		return perHit, at.windup + float64(hits-1)*at.interval
	}

	// The starter's guns: a level-1 crafted Pocket Pulser (quality 16,
	// Crude) and the vendor's (quality 50); body shots on the torso.
	type gun struct {
		name    string
		item    string
		quality int
	}
	guns := []gun{{"pulser q16", "weapon.sidearm", 16}, {"pulser q50", "weapon.sidearm", 50}, {"rifle q30", "weapon.pulse", 30}}
	ttk := func(g gun, a defs.NPC, hitRate float64) (perHit int, secs float64) {
		w := reg.Items[g.item].Weapon
		st := sim.Strike{Damage: sim.ScaleByQuality(w.Damage, g.quality), Type: w.DamageType, Pen: w.Pen}
		p := sim.NPCProtection(reg, a)
		perHit = sim.Resolve(st, sim.ZoneTorso, &p).Damage
		shots := int(math.Ceil(math.Ceil(float64(a.MaxHealth)/float64(perHit)) / hitRate))
		secs = float64(shots-1) * w.FireInterval
		if mag := w.Magazine; shots > mag {
			secs += float64((shots-1)/mag) * w.ReloadTime
		}
		return perHit, secs
	}

	starter := map[string]bool{}
	for _, m := range reg.Missions {
		if m.Starter && m.Type == "kill" {
			if m.Archetype == "" {
				t.Errorf("starter kill mission %s counts any kill: it must name a winnable archetype", m.ID)
			}
			starter[m.Archetype] = true
		}
	}
	if len(starter) == 0 {
		t.Error("no starter kill mission")
	}
	where := map[string][]string{}
	for zid, z := range reg.Zones {
		for _, e := range z.Entities {
			if e.Type == "npc" {
				where[e.Def] = append(where[e.Def], zid)
			}
		}
	}
	for _, h := range reg.Herds {
		where[h.Def] = append(where[h.Def], "wild")
	}

	ids := make([]string, 0)
	for id, a := range reg.NPCs {
		if a.MaxHealth > 0 && a.AttackDamage > 0 && len(where[id]) > 0 {
			ids = append(ids, id)
		}
	}
	sort.Strings(ids)
	var b strings.Builder
	fmt.Fprintf(&b, "\n%-22s %-8s %-6s | %-16s %-16s %-16s %-16s | hp  | starter TTK (60%% hits) %s / %s / %s\n",
		"npc", "where", "attack", "none dmg/s→down", "scout", "raider", "bulwark", guns[0].name, guns[1].name, guns[2].name)
	for _, id := range ids {
		a := reg.NPCs[id]
		for i, at := range attacksOf(a) {
			fmt.Fprintf(&b, "%-22s %-8s %-6s |", id, strings.Join(dedupe(where[id]), ","), at.mode)
			for _, set := range sets {
				per, secs := toDown(at, prot[set.name])
				fmt.Fprintf(&b, " %3.1f/s→%5.1fs   ", float64(per)/at.interval, secs)
				_ = per
				if set.name == "scout" {
					raider := strings.Contains(strings.Join(where[id], ","), "camp") || strings.Contains(strings.Join(where[id], ","), "outpost")
					if raider && !a.Guard && secs < 6 {
						t.Errorf("%s %s downs a Scout-armored player in %.1f s (< 6 s): a tuning bug", id, at.mode, secs)
					}
					if starter[id] && secs < 10 {
						t.Errorf("starter target %s %s downs a Scout-armored player in %.1f s (< 10 s)", id, at.mode, secs)
					}
				}
			}
			if i == 0 {
				fmt.Fprintf(&b, "| %3d |", a.MaxHealth)
				for _, g := range guns {
					per, secs := ttk(g, a, 0.6)
					fmt.Fprintf(&b, " %2d/hit %4.1fs", per, secs)
					if starter[id] && g.name == "pulser q16" && secs > 8 {
						t.Errorf("starter target %s takes %.1f s with a Crude Pocket Pulser (> 8 s)", id, secs)
					}
				}
			}
			b.WriteString("\n")
		}
	}
	t.Log(b.String())
}

func dedupe(xs []string) []string {
	seen := map[string]bool{}
	var out []string
	for _, x := range xs {
		if !seen[x] {
			seen[x] = true
			out = append(out, x)
		}
	}
	return out
}
