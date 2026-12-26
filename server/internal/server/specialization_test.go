package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
)

func TestSpecializationWeapon(t *testing.T) {
	w, gun, _, _ := gunsmithWorld(t)
	for item, id := range map[string]string{"weapon.pulse": "rifles", "weapon.smg": "smgs", "weapon.dmr": "precision", "weapon.sidearm": "sidearms"} {
		c := &client{}
		c.trainWeapon(w.Reg, item, sim.Hit{Damage: 20, Overkill: 13})
		c.trainWeapon(w.Reg, item, sim.Hit{})
		if len(c.xpPending) != 1 || c.xpPending[id] != 7 || w.Reg.Items[item].Repair == nil {
			t.Errorf("%s: awards %v or missing repair", item, c.xpPending)
		}
	}
	for level, want := range map[int]int{1: 97, 2: 97, 3: 98, 9: 98, 10: 99, 99: 99} {
		p := &store.Player{Inventory: []store.Stack{gun}}
		p.Skills.XP = map[string]int64{"rifles": skills.PointsForLevel(level), "smgs": skills.PointsForLevel(99)}
		p.Inventory[0].DurMax = 100
		p.Inventory[0].Dur = 15
		cost := sim.RepairCost(w.Reg.Items[gun.Item], p.Inventory[0])
		p.Inventory = append(p.Inventory, store.Stack{Item: cost.Item, Qty: cost.Qty})
		st, _, err := sim.Repair(p, gun.UID, w.Reg)
		if err != nil || st.DurMax != want || st.Dur != want {
			t.Errorf("level %d: got %d/%d, want %d (%v)", level, st.Dur, st.DurMax, want, err)
		}
	}
}

func TestSpecializationOfflineAssembler(t *testing.T) {
	s, err := newTestWorld()
	if err != nil {
		t.Fatal(err)
	}
	r := s.reg.Recipes["recipe.comp.receiver"]
	m := &machineState{Jobs: []machineJob{{Recipe: r.ID, Qty: 2, Level: 1, Token: "maker", UnitMs: 5000}}}
	for _, input := range r.Inputs {
		m.In = append(m.In, store.Stack{Item: input.Item, Qty: 2 * input.Qty})
	}
	e := addMachine(s, "structure.assembler", ground(s, sim.Vec{0, 1, 0}), "owner", m)
	s.mu.Lock()
	defer s.mu.Unlock()
	s.stepMachineLocked(e, m, 1000)
	if len(m.XPOwed) > 0 {
		t.Fatal("paid at start")
	}
	s.stepMachineLocked(e, m, 60000)
	s.stepMachineLocked(e, m, 70000)
	xp := m.XPOwed["maker"]
	if len(m.XPOwed) != 1 || len(xp) != 2 || xp[r.Skill] != 2*r.XP || xp["gunsmith"] != 2*r.XP {
		t.Fatalf("offline credit: %v", m.XPOwed)
	}
}

func TestSpecializationIndustry(t *testing.T) {
	w, _, _, _ := gunsmithWorld(t)
	p := w.Player
	p.Skills.XP = map[string]int64{}
	for recipe, id := range map[string]string{"recipe.cells": "munitions", "recipe.weapon.pulse.dune": "gunsmith", "recipe.comp.plating": "armorer", "recipe.vehicle.rover": "vehicles", "recipe.ship.v1": "shipbuilding"} {
		r := w.Reg.Recipes[recipe]
		xp := map[string]int64{}
		awardRecipe(w.Reg, r, 3, func(id string, n int64) { xp[id] += n })
		if r.XP == 0 || len(xp) != 2 || xp[r.Skill] != 3*r.XP || xp[id] != 3*r.XP {
			t.Errorf("%s: %v", recipe, xp)
		}
		p.Skills.XP[id] = skills.PointsForLevel(99)
	}
	p.Skills.XP["construction"] = skills.PointsForLevel(50)
	r := w.Reg.Recipes["recipe.ship.v1"]
	for level, percent := range map[int]int{1: 0, 2: 0, 3: 4, 10: 8, 25: 12, 50: 16, 75: 20, 99: 25} {
		p.Skills.XP["shipbuilding"] = skills.PointsForLevel(level)
		want := r.Seconds * (1 - craftSpeed(w.Reg, p, r.Skill)) * (1 - float64(percent)/100) * timeScale(w.Reg)
		if got := craftDuration(w.Reg, p, r); math.Abs(got-want) > 1e-8 {
			t.Errorf("level %d duration %f want %f", level, got, want)
		}
	}
	r.Seconds = 0.5
	if craftDuration(w.Reg, p, r) != craftMinChannel*timeScale(w.Reg) {
		t.Error("lost minimum channel")
	}
}
