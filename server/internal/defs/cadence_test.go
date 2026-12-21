package defs

import (
	"math"
	"testing"
)

// tickHz mirrors sim.TickHz (defs cannot import sim). The server rounds a
// weapon's cadence to whole ticks (server.go intervalTicks), so a
// fire_interval of 0.075 s fired at 10/s while the sheet said 13.3/s. Every
// cadence in the data must be a whole number of ticks so data, server and
// client (which paces its trigger by fire_interval) agree.
const tickHz = 20

func TestFireIntervalWholeTicks(t *testing.T) {
	reg, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	whole := func(sec float64) bool {
		n := sec * tickHz
		return n >= 1 && math.Abs(n-math.Round(n)) < 1e-9
	}
	for id, it := range reg.Items {
		if it.Weapon != nil && !whole(it.Weapon.FireInterval) {
			t.Errorf("%s: fire_interval %v s is %.3f ticks at %d Hz; use a multiple of %.2f s", id, it.Weapon.FireInterval, it.Weapon.FireInterval*tickHz, tickHz, 1.0/tickHz)
		}
		if it.Melee != nil && !whole(it.Melee.Interval) {
			t.Errorf("%s: melee interval %v s is %.3f ticks", id, it.Melee.Interval, it.Melee.Interval*tickHz)
		}
	}
}
