package server

import (
	"fmt"
	"reflect"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
)

func TestManufacturingRequirements(t *testing.T) {
	w, _, _, _ := gunsmithWorld(t)
	for id, skill := range map[string]string{
		"weapon.smg.field": "gunsmith", "weapon.pulse.field": "gunsmith",
		"comp.rack": "vehicles", "comp.suspension": "vehicles",
		"comp.bay": "shipbuilding", "comp.controller": "shipbuilding",
	} {
		r := w.Reg.Recipes["recipe."+id]
		if r.Specialist != skill || r.Level != 3 || (r.Rank != 3 && r.Rank != 10) {
			t.Fatalf("%s: %+v", id, r)
		}
		p := &store.Player{}
		for _, in := range r.Inputs {
			p.Inventory = append(p.Inventory, store.Stack{Item: in.Item, Qty: in.Qty})
		}
		p.Skills.XP = map[string]int64{skill: skills.PointsForLevel(r.Rank - 1)}
		if err := sim.CraftCheck(p, r, 99, w.Reg); err == nil || err.Error() != sim.ReasonLocked {
			t.Fatalf("undertrained %s: %v", id, err)
		}
		p.Skills.XP[skill] = skills.PointsForLevel(r.Rank)
		if sim.CanManufacture(p, r, 2) {
			t.Fatal("bypassed core skill")
		}
		if err := sim.CraftCheck(p, r, 3, w.Reg); err != nil {
			t.Fatalf("qualified %s: %v", id, err)
		}
	}
}

func TestManufacturingBuyer(t *testing.T) {
	w, _, _, _ := gunsmithWorld(t)
	for _, base := range []string{"weapon.pulse", "weapon.smg"} {
		for _, q := range []int{20, 50, 95} {
			var standard = &store.Player{}
			var buyer = &store.Player{}
			for id, owner := range map[string]*store.Player{base: standard, base + ".field": buyer} {
				maker := &store.Player{}
				if _, err := sim.LandUnitGraded(maker, w.Reg.Recipes["recipe."+id], 0, w.Reg, "Other", q, 1); err != nil {
					t.Fatal(err)
				}
				owner.Inventory = maker.Inventory
				gun := owner.Inventory[0]
				if err := sim.EquipUID(owner, "primary", id, gun.UID, w.Reg); err != nil {
					t.Fatal(err)
				}
				if owner == buyer && sim.RepairMaterial(w.Reg.Items[id], gun).Item != "mat.scrap" {
					t.Fatal("field repair needs scrap")
				}
			}
			a, ok := sim.WeaponWith(w.Reg, standard)
			b, also := sim.WeaponWith(w.Reg, buyer)
			if !ok || !also || !reflect.DeepEqual(a, b) {
				t.Errorf("%s differs in combat at quality %d", base, q)
			}
		}
	}
	for id, capacity := range map[string]float64{"vehicle.hauler": 550, "vehicle.heavy": 700, "ship.hauler": 600, "ship.heavy": 800} {
		r := w.Reg.Recipes["recipe."+id]
		buyer := &store.Player{}
		for _, in := range r.Inputs {
			buyer.Inventory = append(buyer.Inventory, store.Stack{Item: in.Item, Qty: in.Qty})
		}
		if r.Output.Vehicle != id || w.Reg.Vehicles[id].Cargo != capacity || sim.CraftCheck(buyer, r, 1, w.Reg) != nil {
			t.Errorf("untrained dock buyer: %s", id)
		}
	}
}

func TestManufacturingDockBuyer(t *testing.T) {
	for _, id := range []string{"vehicle.heavy", "ship.heavy"} {
		t.Run(id, func(t *testing.T) {
			st := openTestStore(t)
			kade, ana, _ := structureRows(t, st)
			s, url := newStrictWorld(t, st, false)
			a, c := joinToken(t, s, url, kade)
			pos, f := siteSpot(t, s)
			dock := placeDock(s, pos, f, ana, "Ana")
			standAt(s, c, pos, f, aimLook(pos, placeTarget(s, pos, f)))
			c.ident.Mutate(func(p *store.Player) { p.Skills.XP = map[string]int64{} })
			var parts []store.Stack
			for _, in := range s.reg.Recipes["recipe."+id].Inputs {
				parts = append(parts, store.Stack{Item: in.Item, Qty: in.Qty})
			}
			give(c, parts...)
			a.cmdOK(t, 1, protocol.OpCraft, fmt.Sprintf(`{"npc":%d,"recipe":"recipe.%s","qty":1}`, dock, id))
			s.mu.Lock()
			c.craft.ticks = 1
			s.mu.Unlock()
			if e := nextCraftEnd(t, a); e.Reason != "done" || e.Item != id || len(vehiclesOf(s, c.char, id)) != 1 {
				t.Fatalf("level one assembly: %+v", e)
			}
			for _, in := range s.reg.Recipes["recipe."+id].Inputs {
				if count(c, in.Item) != 0 {
					t.Fatalf("unconsumed module %s", in.Item)
				}
			}
		})
	}
}

func TestManufacturingAssemblerGate(t *testing.T) {
	st := openTestStore(t)
	kade, _, _ := structureRows(t, st)
	s, url := newStrictWorld(t, st, false)
	a, c := joinToken(t, s, url, kade)
	pos, f := flatSpot(t, s)
	standAt(s, c, pos, f, sim.Vec{})
	give(c, store.Stack{Item: "structure.assembler", Qty: 1})
	id := placedID(t, a.cmdOK(t, 1, protocol.OpPlace, `{"item":"structure.assembler"}`))
	standAt(s, c, pos, f, aimLook(pos, placeTarget(s, pos, f)))
	job := fmt.Sprintf(`{"structure":%d,"action":"queue","recipe":"recipe.weapon.smg.field","qty":1}`, id)
	c.ident.Mutate(func(p *store.Player) { p.Skills.XP = map[string]int64{"engineering": skills.PointsForLevel(10)} })
	if got := refusal(t, a.cmd(t, 2, protocol.OpMachine, job)); got != sim.ReasonLocked {
		t.Fatalf("specialist gate: %s", got)
	}
	c.ident.Mutate(func(p *store.Player) { p.Skills.XP["gunsmith"] = skills.PointsForLevel(3) })
	a.cmdOK(t, 3, protocol.OpMachine, job)
}
