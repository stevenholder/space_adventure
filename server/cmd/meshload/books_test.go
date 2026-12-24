package main

import (
	"strings"
	"testing"
)

// An audit that cannot fail proves nothing.
func TestBooks(t *testing.T) {
	const bag = `[{"item":"ammo.cell","qty":120},{"item":"weapon.dmr","qty":1,"uid":7,"mods":[{"item":"attach.scope","qty":1,"uid":8}]}]`
	good := []record{{kind: "player", who: "run-1", credits: 5, stacks: bag}, {kind: "player", who: "run-2", credits: 5, stacks: `[]`}}
	ship := record{kind: "vehicle", who: "run-1", stacks: `[]`, machine: `{"item":"ship.v1","qty":1}`}
	for name, c := range map[string]struct {
		after []record
		want  string // "" is no fault
	}{
		"unchanged": {good, ""},
		"moved to the hold": {[]record{{kind: "player", who: "run-1", credits: 5, stacks: `[{"item":"ammo.cell","qty":100}]`},
			{kind: "vehicle", who: "run-1", stacks: `[{"item":"ammo.cell","qty":20},{"item":"weapon.dmr","qty":1,"uid":7,"mods":[{"item":"attach.scope","qty":1,"uid":8}]}]`}, good[1]}, ""},
		"first ship":  {append([]record{ship}, good...), ""},
		"ship copied": {append([]record{ship, ship}, good...), "ship.v1/0 2, was 1"},
		"ship lost":   {good, "ship.v1/0 0, was 1"},
		"copied":      {append([]record{{kind: "structure", who: "run-1", stacks: `[{"item":"weapon.dmr","qty":1,"uid":7}]`}}, good...), "item 7 exists 2 times"},
		"a fitted one copied": {append([]record{{kind: "structure", who: "x", machine: `{"in":[{"item":"attach.scope","qty":1,"uid":8}]}`}}, good...),
			"item 8 exists 2 times"},
		"cells lost":      {[]record{{kind: "player", who: "run-1", credits: 5, stacks: strings.Replace(bag, "120", "119", 1)}, good[1]}, "ammo.cell/0 119, was 120"},
		"rifle lost":      {[]record{{kind: "player", who: "run-1", credits: 5, stacks: `[{"item":"ammo.cell","qty":120}]`}, good[1]}, "weapon.dmr #7 0, was 1"},
		"paid twice":      {[]record{{kind: "player", who: "run-1", credits: 10, stacks: bag}, good[1]}, "credits 10, were 5"},
		"character lost":  {[]record{good[0]}, "pilot 2 is gone"},
		"no such journey": {append([]record{{kind: "orphan", who: "run-1"}}, good...), "arrival without a committed transfer"},
	} {
		b := &books{run: "run", first: map[string]account{}}
		if f, err := b.judge(good); err != nil || len(f) > 0 {
			t.Fatal(f, err)
		}
		if strings.HasPrefix(name, "ship") {
			b.judge(append([]record{ship}, good...))
		}
		f, err := b.judge(c.after)
		if err != nil {
			t.Fatal(err)
		}
		if all := strings.Join(f, "; "); (c.want == "") != (all == "") || !strings.Contains(all, c.want) {
			t.Errorf("%s: %q, want %q", name, all, c.want)
		}
	}
}

func TestSafeTarget(t *testing.T) {
	for url, want := range map[string][2]bool{ // without and with -remote
		"ws://127.0.0.1:18400/ws":             {true, true},
		"ws://127.0.0.1:18080/ws":             {false, false},
		"ws://gateway.mesh-load.svc:8080/ws":  {false, true},
		"wss://api.sunwarddivide.com/ws":      {false, false},
		"ws://api.sunwarddivide.com/ws":       {false, false},
		"ws://server.space-adventure:8080/ws": {false, false},
		"nonsense":                            {false, false},
	} {
		for i, remote := range []bool{false, true} {
			if err := safeTarget(url, remote); (err == nil) != want[i] {
				t.Errorf("%s remote=%v: %v", url, remote, err)
			}
		}
	}
}
