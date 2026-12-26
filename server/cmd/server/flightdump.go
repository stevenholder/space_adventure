// `server flight` — the Go half of the C34 flight-conformance diff
// (test/t25-flight-conformance.mjs), the same shape as `server drive`.
//
// Script lines (JSONL): {"input": {"thrust", "roll", "yaw_rate",
// "pitch_rate", "boost", "cruise"}} — one per tick, from the mirrored start (spawn
// point, facing the spawn bearing, grounded). Output includes quat, ω,
// grounded and the space flag: any carried state the two sims could
// disagree on goes in the diff. The cruise zones are Haven's open space.

package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"os"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// testDeck is the deck both dump tools put over their planet, so that a script
// can walk and land on one (client/simdump TestDeck), and on over to its wing.
var testDeck = terrain.NewDeck(terrain.Vec{0, 4000, 0}, 30, 24, 14, [4]float64{-20, 41, 4, 20}, [4]float64{190, 0, 20, 8})

// sideDeck is another, a third of the way round: its floor is no axis's.
var sideDeck = terrain.NewDeck(terrain.Vec{3464.1016151, -2000, 0}, 30, 24, 14, [4]float64{-20, 41, 4, 20}, [4]float64{190, 0, 20, 8})

type flightScriptLine struct {
	State *struct { // before the inputs: where the flight begins, in space
		Pos  [3]float64 `json:"pos"`
		Vel  [3]float64 `json:"vel"`
		Quat [4]float64 `json:"quat"`
	} `json:"state"`
	Boxes []struct { // what is solid from here on
		Center [3]float32 `json:"center"`
		Half   [3]float32 `json:"half"`
		Quat   [4]float32 `json:"quat"`
	} `json:"boxes"`
	Input *struct {
		Thrust    float64 `json:"thrust"`
		Roll      float64 `json:"roll"`
		YawRate   float64 `json:"yaw_rate"`
		PitchRate float64 `json:"pitch_rate"`
		Boost     bool    `json:"boost"`
		Cruise    bool    `json:"cruise"`
		Lift      float64 `json:"lift"`
		Off       bool    `json:"off"`
		EffMult   float64 `json:"eff_mult"`
	} `json:"input"`
}

type flightDumpLine struct {
	Tick     int        `json:"tick"`
	Pos      [3]float64 `json:"pos"`
	Vel      [3]float64 `json:"vel"`
	Quat     [4]float64 `json:"quat"`
	Omega    [3]float64 `json:"omega"`
	Grounded bool       `json:"grounded"`
	Space    bool       `json:"space"`
	Cruising bool       `json:"cruising"`
	Charge   int        `json:"charge"`
	Water    float64    `json:"water,omitempty"` // how deep the gear is, m
}

func runFlight(args []string) error {
	fs := flag.NewFlagSet("flight", flag.ContinueOnError)
	inputs := fs.String("inputs", "", "JSONL flight script (required)")
	world := worldFlag(fs)
	if err := fs.Parse(args); err != nil {
		return err
	}
	if *inputs == "" {
		return fmt.Errorf("flight: -inputs is required")
	}
	f, err := os.Open(*inputs)
	if err != nil {
		return fmt.Errorf("flight: %w", err)
	}
	defer f.Close()

	reg, field, err := dumpWorld(*world)
	if err != nil {
		return fmt.Errorf("flight: %w", err)
	}
	zones := sim.CruiseZones(reg.System, reg.PlaceByID("space"))
	field.AddDeck(testDeck)
	field.AddDeck(sideDeck)

	start := sim.SpawnState(field)
	up := terrain.Normalize(start.Pos)
	e := &sim.Ent{
		Kind: sim.EntityKind(protocol.EntityTypeShip),
		Pos:  [3]float64(start.Pos),
		Quat: [4]float64(sim.QuatFromBasis(terrain.Cross(up, start.Facing), up, start.Facing)),
		Data: sim.NewShipState(reg.Vehicles[sim.ShipID]),
	}
	st := e.Data.(*sim.ShipState)

	enc := json.NewEncoder(os.Stdout)
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 0, 64*1024), 1024*1024)
	tick := 0
	ctx := sim.StepCtx{Terrain: field, Zones: zones}
	for sc.Scan() {
		raw := bytes.TrimSpace(sc.Bytes())
		if len(raw) == 0 {
			continue
		}
		var l flightScriptLine
		if err := json.Unmarshal(raw, &l); err != nil {
			return fmt.Errorf("flight: tick %d: %w", tick, err)
		}
		if l.State != nil {
			e.Pos, e.Vel, e.Quat = l.State.Pos, l.State.Vel, l.State.Quat
			st.Space, st.Grounded = true, false
		}
		if l.Boxes != nil {
			boxes := []protocol.Collider{}
			for _, b := range l.Boxes {
				boxes = append(boxes, protocol.Collider{Kind: protocol.ColliderBox, Center: b.Center, Half: b.Half, Quat: b.Quat})
			}
			ctx.CollidersFor = func(uint32, sim.Vec) []protocol.Collider { return boxes }
		}
		if l.Input == nil {
			continue
		}
		st.Thrust, st.Roll = l.Input.Thrust, l.Input.Roll
		st.YawRate, st.PitchRate = l.Input.YawRate, l.Input.PitchRate
		st.Boost, st.Cruise = l.Input.Boost, l.Input.Cruise
		st.Lift, st.Power = l.Input.Lift, !l.Input.Off
		st.EffMult = l.Input.EffMult
		sim.StepShip(e, sim.DT, ctx)
		if err := enc.Encode(flightDumpLine{
			Tick: tick, Pos: e.Pos, Vel: e.Vel, Quat: e.Quat,
			Omega: [3]float64(st.Omega), Grounded: st.Grounded, Space: st.Space, Cruising: st.Cruising, Charge: st.Charge, Water: field.Under(e.Pos),
		}); err != nil {
			return fmt.Errorf("flight: %w", err)
		}
		tick++
	}
	if err := sc.Err(); err != nil {
		return fmt.Errorf("flight: %w", err)
	}
	fmt.Fprintf(os.Stderr, "flight: %d ticks (seed %d)\n", tick, field.Seed)
	return nil
}
