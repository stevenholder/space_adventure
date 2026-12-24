package defs

import (
	"fmt"
	"strconv"
	"strings"
)

// ApplyStartOverride replaces items.json's start_credits/start_items with
// spec, "credits=N,item=qty,...": a dev fleet's way back to a funded
// guest now that a new character starts with nothing (Phase 22). Every
// pair is checked before anything changes; credits left out stays 0.
// Phase 33: "item@G=qty" seeds a graded item at grade G (1–5), and a pair
// must fit the bag as it lands — a stackable is one stack (qty <=
// stack_max per id and grade), a unique item qty instances (<= the slots).
func ApplyStartOverride(reg *Registry, spec string) error {
	var credits int64
	var items []StartItem
	var vehicles []string
	for _, pair := range strings.Split(spec, ",") {
		pair = strings.TrimSpace(pair)
		if pair == "" {
			continue
		}
		k, v, ok := strings.Cut(pair, "=")
		k, v = strings.TrimSpace(k), strings.TrimSpace(v)
		n, err := strconv.ParseInt(v, 10, 64)
		if !ok || err != nil || n < 0 {
			return fmt.Errorf("start override: %q is not key=count", pair)
		}
		if k == "credits" {
			credits = n
			continue
		}
		grade := 0
		if id, g, ok := strings.Cut(k, "@"); ok {
			gn, err := strconv.Atoi(g)
			if err != nil || gn < 1 || gn > MaxGrade {
				return fmt.Errorf("start override: %q: grade must be 1-%d", pair, MaxGrade)
			}
			k, grade = id, gn
		}
		if reg.Vehicles[k] != nil && grade == 0 { // towed, so it stands at the port when they join
			if n < 1 || n > MaxVehicles {
				return fmt.Errorf("start override: %s=%d, not 1 to %d", k, n, MaxVehicles)
			}
			for range n {
				vehicles = append(vehicles, k)
			}
			continue
		}
		it, known := reg.Items[k]
		if !known {
			return fmt.Errorf("start override: item %q unknown", k)
		}
		if grade > 0 && !it.Graded() {
			return fmt.Errorf("start override: %s has no grade", k)
		}
		limit := max(it.StackMax, 1)
		if it.Unique {
			limit = max(reg.InvSlots, 1)
		}
		if n < 1 || n > int64(limit) {
			return fmt.Errorf("start override: %s=%d does not fit a bag (at most %d)", k, n, limit)
		}
		items = append(items, StartItem{Item: k, Qty: int(n), Grade: grade})
	}
	reg.StartCredits, reg.StartItems, reg.StartVehicles = credits, items, vehicles
	return nil
}
