// The cruise drive's zones and numbers (GDD "Cruise drive"). The rule itself
// is a part of StepShip. Mirrored by client/shared/Sim/Cruise.cs; t25 diffs
// the two, zones included.

package sim

import (
	"math"

	"space-adventure/server/internal/defs"
)

const (
	CruiseVmax    = 2000.0
	CruiseCharge  = 80 // ticks
	CruiseEase    = 8.0
	CruiseUp      = 2.0
	CruiseTurn    = 0.25
	CruiseDrop    = 0.5
	CruiseClear   = 1250.0
	CruiseStation = 1000.0
	CruiseEdge    = 400000.0

	// CruiseFast is where a ship out of cruise counts as still slowing down:
	// a little over what boost reaches, so that no rounding of that does.
	CruiseFast = FlightVmaxBoost + 1
)

// CruiseZone is a ball no ship cruises in.
type CruiseZone struct {
	At Vec
	R  float64
}

// CruiseZones are those of here, in its own coordinates. Nil outside open
// space, where no ship cruises at all.
func CruiseZones(places []defs.Place, here *defs.Place) []CruiseZone {
	if here == nil || !here.Space() {
		return nil
	}
	var out []CruiseZone
	for i := range places {
		if p := &places[i]; !p.Space() {
			out = append(out, CruiseZone{Vec(p.Origin).Sub(Vec(here.Origin)), p.Enter + CruiseClear})
		}
	}
	for _, st := range here.Stations {
		out = append(out, CruiseZone{Vec(st.Pos), CruiseStation})
	}
	return out
}

// cruiseRoom is how far a ship at pos with its nose along fwd may go before
// it has to be slow: to the nearest zone, or to the edge if it flies outward.
func cruiseRoom(zones []CruiseZone, pos, fwd Vec) float64 {
	if len(zones) == 0 {
		return -1
	}
	d := math.Inf(1)
	for _, z := range zones {
		d = math.Min(d, pos.Sub(z.At).Len()-z.R)
	}
	if pos.Dot(fwd) > 0 {
		d = math.Min(d, CruiseEdge-pos.Len())
	}
	return d
}
