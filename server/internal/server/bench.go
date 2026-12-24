package server

import (
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// The client animates from a relative deadline, never its own wall clock.
type benchProgress struct {
	Recipe              string
	Units               int
	Duration, Remaining float64
}

func progressOf(order *store.BenchOrder, now time.Time) *benchProgress {
	if order == nil {
		return nil
	}
	return &benchProgress{order.Recipe, order.Units, float64(order.ReadyMS-order.StartedMS) / 1000,
		float64(max(0, order.ReadyMS-now.UnixMilli())) / 1000}
}

// Stage the entire batch on copies. No input leaves the real bag unless
// every unit can be made. Rolls, grades and UIDs cannot change on retry.
func startBench(reg *defs.Registry, p *store.Player, r defs.Recipe, qty int, pick sim.Pick, now time.Time, bonus func(string) int) error {
	bag := p.Clone()
	tray := store.Player{Name: p.Name, Skills: p.Skills}
	for i := 0; i < qty; i++ {
		taken, err := sim.TakeUnitPick(&bag, r, pick)
		if err != nil {
			return err
		}
		extra := 0
		if bonus != nil {
			extra = bonus(r.Skill)
		}
		if _, err = landCraftUnit(reg, &tray, r, taken, extra); err != nil {
			return err
		}
	}
	duration := time.Duration(float64(time.Second) * craftDuration(reg, p, r) * float64(qty))
	order := &store.BenchOrder{Recipe: r.ID, Units: qty, StartedMS: now.UnixMilli(), ReadyMS: now.Add(duration).UnixMilli(), Output: tray.Inventory}
	if r.Station == "forge" {
		p.ForgeOrder = order
	} else {
		p.BenchOrder = order
	}
	p.Inventory, p.Equipped = bag.Inventory, bag.Equipped
	return nil
}

func takeTray(reg *defs.Registry, p *store.Player, slot **store.BenchOrder) error {
	bag := p.Clone()
	for _, st := range (*slot).Output {
		if err := sim.AddStack(&bag, st, reg); err != nil {
			return err
		}
	}
	p.Inventory, *slot = bag.Inventory, nil
	return nil
}
