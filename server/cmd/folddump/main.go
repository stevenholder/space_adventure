// Command folddump prints sim.FoldWeapon's effective weapon table for a
// list of weapon instances (Phase 32): the Go side of
// test/tools/fold-parity.mjs, which diffs it against the C# mirror
// (`SimDump --fold`). Input: a JSON array of
// {item, quality, dur, dur_max, uid, mods:[{item, quality, slot}], ammo};
// output: one JSON object per line with the fold's numbers.
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

type modIn struct {
	Item    string `json:"item"`
	Quality int    `json:"quality"`
	Slot    string `json:"slot"`
}

type caseIn struct {
	Item    string  `json:"item"`
	Quality int     `json:"quality"`
	Dur     int     `json:"dur"`
	DurMax  int     `json:"dur_max"`
	UID     int64   `json:"uid"`
	Mods    []modIn `json:"mods"`
	Ammo    string  `json:"ammo"`
}

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: folddump <cases.json>")
		os.Exit(2)
	}
	raw, err := os.ReadFile(os.Args[1])
	if err != nil {
		fail(err)
	}
	var cases []caseIn
	if err := json.Unmarshal(raw, &cases); err != nil {
		fail(err)
	}
	reg, err := defs.Load()
	if err != nil {
		fail(err)
	}
	out := json.NewEncoder(os.Stdout)
	for _, c := range cases {
		st := store.Stack{Item: c.Item, Qty: 1, UID: c.UID, Quality: c.Quality, Dur: c.Dur, DurMax: c.DurMax, Ammo: c.Ammo}
		var mods []store.Stack
		for i, m := range c.Mods {
			mods = append(mods, store.Stack{Item: m.Item, Qty: 1, UID: int64(1000 + i), Quality: m.Quality, Slot: m.Slot})
		}
		w, ok := sim.FoldWeapon(reg, st.WithFitted(mods))
		if !ok {
			fail(fmt.Errorf("%s: no weapon table", c.Item))
		}
		_ = out.Encode(map[string]any{
			"damage": w.Damage, "magazine": w.Magazine, "reload_time": w.ReloadTime, "ammo_item": w.AmmoItem, "pen": w.Pen,
			"falloff_start": w.FalloffStart, "falloff_end": w.FalloffEnd, "spread_base": w.SpreadBase, "spread_max": w.SpreadMax,
			"spread_per_shot": w.SpreadPerShot, "spread_ads": w.SpreadAds, "spread_hip": w.SpreadHip, "recoil_v": w.RecoilV,
			"recoil_h": w.RecoilH, "sound_radius": w.SoundRadius, "ads_time": w.AdsTime, "zoom": w.Zoom, "no_flash": w.NoFlash, "laser": w.Laser,
		})
	}
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, "folddump:", err)
	os.Exit(1)
}
