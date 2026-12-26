package server

import (
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// benchQueue is how many orders a table works through one after the other
// (bench_queue), and benchStore how many stacks it holds, finished and on order
// together (bench_store). Better workshops are to raise them.
const (
	benchQueue = 5
	benchStore = 40
)

// The client animates from a relative deadline, never its own wall clock.
type benchProgress struct {
	Recipe              string
	Units               int
	Duration, Remaining float64
	// The first order also carries the ones behind it and the table's limit.
	Queue []benchProgress `json:",omitempty"`
	Limit int             `json:",omitempty"`
}

// Extra orders are personal. The tray and training station keep their existing limits.
func workshopLimit(p *store.Player) int {
	level := skillLevel(p, "construction")
	limit := benchQueue
	for _, threshold := range [...]int{15, 30, 50, 75, 99} {
		if level >= threshold {
			limit++
		}
	}
	return limit
}

func progressOf(order *store.BenchOrder, now time.Time, limit int) *benchProgress {
	if order == nil {
		return nil
	}
	var rows []benchProgress
	for _, o := range order.Queue() {
		rows = append(rows, benchProgress{Recipe: o.Recipe, Units: o.Units, Duration: float64(o.ReadyMS-o.StartedMS) / 1000,
			Remaining: float64(max(0, o.ReadyMS-now.UnixMilli())) / 1000})
	}
	head := rows[0]
	head.Queue, head.Limit = rows[1:], limit
	return &head
}

// Stage the entire batch on copies. No input leaves the real bag unless
// every unit can be made. Rolls, grades and UIDs cannot change on retry. It
// starts when the table's last order is ready, or now.
func startBench(reg *defs.Registry, p *store.Player, r defs.Recipe, qty int, pick sim.Pick, now time.Time, bonus func(string) int) error {
	slot := &p.BenchOrder
	if r.Station == "forge" {
		slot = &p.ForgeOrder
	}
	orders := (*slot).Queue()
	start, working, stored := now, 0, 0
	for _, o := range orders {
		stored += len(o.Output)
		if o.ReadyMS > now.UnixMilli() {
			working++
			start = time.UnixMilli(o.ReadyMS)
		}
	}
	if working >= workshopLimit(p) {
		return sim.RefusalError{Reason: "queue_full"}
	}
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
	// An empty table takes a batch of any size, as it always did.
	if len(orders) > 0 && stored+len(tray.Inventory) > benchStore {
		return sim.RefusalError{Reason: "table_full"}
	}
	*slot = store.Requeue(append(orders, store.BenchOrder{Recipe: r.ID, Units: qty, StartedMS: start.UnixMilli(),
		ReadyMS: start.Add(duration).UnixMilli(), Output: tray.Inventory}))
	p.Inventory, p.Equipped = bag.Inventory, bag.Equipped
	return nil
}

// takeTray moves every finished order the bag has room for, the oldest first,
// and leaves the rest and the running queue where they are. An order moves
// whole or not at all. It returns what moved: none is an error.
func takeTray(reg *defs.Registry, p *store.Player, slot **store.BenchOrder, now time.Time) ([]store.BenchOrder, error) {
	var taken, left []store.BenchOrder
	var full error = sim.RefusalError{Reason: "not_ready"}
	bag := p.Clone()
	for _, o := range (*slot).Queue() {
		if o.ReadyMS > now.UnixMilli() {
			left = append(left, o)
			continue
		}
		next := bag.Clone()
		var err error
		for _, st := range o.Output {
			if err = sim.AddStack(&next, st, reg); err != nil {
				break
			}
		}
		if err != nil {
			full = err
			left = append(left, o)
			continue
		}
		bag, taken = next, append(taken, o)
	}
	if len(taken) == 0 {
		return nil, full
	}
	p.Inventory, *slot = bag.Inventory, store.Requeue(left)
	return taken, nil
}

// Starter stations share the player's normal trays. Only new orders are limited.
func starterAllows(id string, r defs.Recipe) bool {
	if id != "structure.fieldbench" && id != "structure.kiln" {
		return true
	}
	if r.Level > 1 {
		return false
	}
	switch r.Output.Item {
	case "mat.ingot.copper", "mat.wiring", "mat.focus":
		return id != "structure.kiln"
	}
	return true
}
