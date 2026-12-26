package server

import (
	"strings"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// The people behind a faction's counters are no soldiers in helmets: their hair
// goes out with what they wear.
func TestFactionServiceHair(t *testing.T) {
	reg, err := defs.LoadPlanet("frontier")
	if err != nil {
		t.Fatal(err)
	}
	s := &Server{reg: reg}
	for _, f := range []string{"compact", "league", "assembly"} {
		for _, job := range []string{"recruiter", "quartermaster"} {
			def := "npc." + f + "." + job
			hair := ""
			for _, b := range s.entFrames(nil, &sim.Ent{ID: 7, Kind: sim.EntityKind(protocol.EntityTypeNPC), Def: def}) {
				if ev, err := protocol.DecodeEvent(b[2:]); err == nil && ev.EventID == protocol.EventWorn {
					if v, ok := strings.CutPrefix(string(ev.Data), "hair="); ok {
						hair = v
					}
				}
			}
			if hair == "" {
				t.Errorf("%s has no hair", def)
			}
		}
	}
}
