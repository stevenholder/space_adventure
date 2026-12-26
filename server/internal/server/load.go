package server

// How many cases of freight a vehicle has in its hold, for everybody who sees it: a loaded
// truck is seen to be loaded (docs/PROTOCOL.md event `load`). What else is in a hold is not told.

import (
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const loadEvery = 6 // ticks between two looks into the holds

// load is a hold's cases of supply and of raw freight.
type load [2]uint16

func loadOf(hold store.Stacks) (l load) {
	for _, st := range hold {
		for i, good := range []string{"supply", "raw"} {
			if st.Item == freightItem+good {
				l[i] = uint16(min(int(l[i])+st.Qty, 0xffff))
			}
		}
	}
	return l
}

func loadFrame(id uint32, l load) []byte {
	return protocol.EncodeEvent(protocol.Event{EntityID: id, EventID: protocol.EventLoad, Data: appendU16(appendU16(nil, l[0]), l[1])})
}

// loadFrames is what comes after e's spawn: its load, if it has one. Under s.mu.
func (s *Server) loadFrames(e *sim.Ent) [][]byte {
	if sim.VehicleDef(e) == nil {
		return nil
	}
	for _, v := range s.vehicles {
		if v.ent == e {
			if l := loadOf(v.Stacks); l != (load{}) {
				return [][]byte{loadFrame(e.ID, l)}
			}
			break
		}
	}
	return nil
}

// stepLoads tells of every hold whose cases have changed, whoever changed them: a counter, a
// player's hands, the war. After lookAround, so that they know the vehicle. Under s.mu.
func (s *Server) stepLoads(tick uint32) {
	if tick%loadEvery != 0 {
		return
	}
	for _, v := range s.vehicles {
		if v.ent == nil {
			continue
		}
		if l := loadOf(v.Stacks); l != v.shown {
			v.shown = l
			s.tell(v.ent, loadFrame(v.ent.ID, l))
		}
	}
}
