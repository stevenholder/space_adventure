package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"strings"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/server"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

// dump runs a JSONL input script through the authoritative sim and emits a
// JSONL trajectory — one output line per input line. This is the shared
// harness for criterion 5 (client-vs-server file diff): the client's Node
// entry point parses the identical script format and must emit byte-identical
// lines.
//
// Script lines (JSONL, one object per line, in order):
//
//	{"state": {"pos": [x,y,z], "vel": [x,y,z], "grounded": true,
//	           "facing": [x,y,z]}}
//	                optional; initial state before the first input line.
//	                Default: the spawn state (GDD "Spawn").
//	{"colliders": [{"kind": 0, "center": [x,y,z], "half": [x,y,z],
//	                "quat": [x,y,z,w]}]}
//	                optional, before the first input line: what the body
//	                meets on every tick.
//	{"input": {"move_x": 1, "move_y": 0, "look": [1,0,0],
//	           "action_mask": 1}}
//	                one per simulated tick (20 Hz); all fields optional,
//	                zero values are the defaults.
//
// Output lines:
//
//	{"tick": 0, "pos": [x,y,z], "vel": [x,y,z], "grounded": true}
//
// tick is 0-based (the first input line is tick 0). Floats are the shortest
// round-trip decimal form, so identical double values print identically on
// both ends.
type scriptLine struct {
	State     *scriptState     `json:"state"`
	Colliders []scriptCollider `json:"colliders"`
	Input     *scriptInput     `json:"input"`
}

type scriptCollider struct {
	Kind   uint8      `json:"kind"`
	Center [3]float32 `json:"center"`
	Half   [3]float32 `json:"half"`
	Quat   [4]float32 `json:"quat"`
}

type scriptState struct {
	Pos      [3]float64 `json:"pos"`
	Vel      [3]float64 `json:"vel"`
	Grounded bool       `json:"grounded"`
	Facing   [3]float64 `json:"facing"`
}

type scriptInput struct {
	MoveX      float64    `json:"move_x"`
	MoveY      float64    `json:"move_y"`
	Look       [3]float64 `json:"look"`
	ActionMask uint16     `json:"action_mask"`
	SprintMult float64    `json:"sprint_mult"`
	Load       uint8      `json:"load"` // Phase 30 encumbrance
}

type dumpLine struct {
	Tick     int        `json:"tick"`
	Pos      [3]float64 `json:"pos"`
	Vel      [3]float64 `json:"vel"`
	Grounded bool       `json:"grounded"`
	Move     uint8      `json:"move"`            // sim.MoveNone, MoveCrouch, ...
	Water    float64    `json:"water,omitempty"` // how deep the feet are, m
}

func runDump(args []string) error {
	fs := flag.NewFlagSet("dump", flag.ContinueOnError)
	inputs := fs.String("inputs", "", "JSONL input script path")
	world := worldFlag(fs)
	if err := fs.Parse(args); err != nil {
		return err
	}
	if *inputs == "" {
		return fmt.Errorf("dump: -inputs is required")
	}
	f, err := os.Open(*inputs)
	if err != nil {
		return fmt.Errorf("dump: %w", err)
	}
	defer f.Close()

	_, field, err := dumpWorld(*world)
	if err != nil {
		return fmt.Errorf("dump: %w", err)
	}
	var solids *sim.Solids // of a planet with a world file: what is near, as the server has it
	if field.Fine == nil {
		field.AddDeck(testDeck)
		field.AddDeck(sideDeck)
	} else {
		w, err := server.NewPlanet(*world)
		if err != nil {
			return fmt.Errorf("dump: %w", err)
		}
		solids = sim.NewSolids(w.Solid())
	}
	state := sim.SpawnState(field)
	var prevLook sim.Vec
	havePrevLook, inputSeen := false, false
	var colliders []protocol.Collider

	enc := json.NewEncoder(os.Stdout)
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 0, 64*1024), 1024*1024)
	tick := 0
	lineNo := 0
	for sc.Scan() {
		lineNo++
		raw := bytes.TrimSpace(sc.Bytes())
		if len(raw) == 0 {
			continue
		}
		var l scriptLine
		if err := json.Unmarshal(raw, &l); err != nil {
			return fmt.Errorf("dump: line %d: %w", lineNo, err)
		}
		which := 0
		if l.State != nil {
			which++
		}
		if l.Input != nil {
			which++
		}
		if l.Colliders != nil {
			which++
		}
		if which != 1 {
			return fmt.Errorf("dump: line %d: exactly one of state/colliders/input per line", lineNo)
		}
		switch {
		case l.Colliders != nil:
			for _, k := range l.Colliders {
				colliders = append(colliders, protocol.Collider{Kind: k.Kind, Center: k.Center, Half: k.Half, Quat: k.Quat})
			}
		case l.State != nil:
			if inputSeen {
				return fmt.Errorf("dump: line %d: state must precede input lines", lineNo)
			}
			s := l.State
			state = sim.State{
				Pos:      sim.Vec(s.Pos),
				Vel:      sim.Vec(s.Vel),
				Grounded: s.Grounded,
				Facing:   sim.Vec(s.Facing),
			}
		case l.Input != nil:
			inputSeen = true
			in := sim.Input{
				MoveX:      l.Input.MoveX,
				MoveY:      l.Input.MoveY,
				Look:       sim.Vec(l.Input.Look),
				ActionMask: l.Input.ActionMask,
				SprintMult: l.Input.SprintMult,
				Load:       l.Input.Load,
				Colliders:  colliders,
			}
			if solids != nil {
				in.Colliders = solids.Near(nil, state.Pos)
			}
			// Mirror the server's join: the first step's prevLook is the
			// spawn (or script) facing.
			if !havePrevLook {
				prevLook = state.Facing
				havePrevLook = true
			}
			prevLook = sim.Step(&state, in, prevLook, field, sim.DT)
			if err := enc.Encode(dumpLine{
				Tick:     tick,
				Pos:      state.Pos,
				Vel:      state.Vel,
				Grounded: state.Grounded,
				Move:     state.Move,
				Water:    state.Water,
			}); err != nil {
				return fmt.Errorf("dump: %w", err)
			}
			tick++
		}
	}
	if err := sc.Err(); err != nil {
		return fmt.Errorf("dump: %w", err)
	}
	fmt.Fprintf(os.Stderr, "dump: %d ticks (seed %d)\n", tick, field.Seed)
	return nil
}

// worldFlag is every dump tool's choice of world: Haven, or a folder with other
// zones on it (test/world).
func worldFlag(fs *flag.FlagSet) *string {
	return fs.String("world", "", "a folder with the zones, as SA_WORLD (default: Haven), or \"conflict\"")
}

// dumpWorld is the field the server runs on, zone flattening included, after a
// round trip through the wire encoding: so this sim runs on the EXACT quantised
// field a client receives. Without it the Go sim uses f64 radii while the
// client's uses the u16 wire values, and a diff measures that representation
// gap on top of any real divergence — which is precisely what it must not do.
func dumpWorld(dir string) (*defs.Registry, *terrain.Field, error) {
	if dir == "conflict" { // its fine ground is the same on both ends, and has no other form
		reg, err := defs.LoadPlanet(dir)
		if err != nil {
			return nil, nil, err
		}
		return reg, defs.BuildTerrain(reg), nil
	}
	load := defs.Load
	if dir != "" {
		load = func() (*defs.Registry, error) { return defs.LoadWorld(os.DirFS(dir)) }
	}
	reg, err := load()
	if err != nil {
		return nil, nil, fmt.Errorf("loading defs: %w", err)
	}
	q, err := terrain.Decode(defs.BuildTerrain(reg).Encode())
	if err != nil {
		return nil, nil, fmt.Errorf("re-decoding terrain: %w", err)
	}
	q.Seed = reg.Planet.Seed
	return reg, q, nil
}

// runPack writes a planet's world file, as clients download it, and says how high
// the ground is (metres from the centre) at each point of -at.
func runPack(args []string) error {
	fs := flag.NewFlagSet("pack", flag.ContinueOnError)
	world, out := fs.String("world", "conflict", "the planet"), fs.String("out", "", "where to write it")
	at := fs.String("at", "", "longitude,latitude ...")
	if err := fs.Parse(args); err != nil {
		return err
	}
	w, err := server.NewPlanet(*world)
	if err != nil {
		return err
	}
	for _, p := range strings.Fields(*at) {
		var lon, lat float64
		if _, err := fmt.Sscanf(p, "%g,%g", &lon, &lat); err != nil {
			return fmt.Errorf("pack: -at %q: %w", p, err)
		}
		fmt.Println(w.Terrain().SampleRadius(frontier.Dir(lon, lat)))
	}
	return os.WriteFile(*out, w.PackFile(), 0o644)
}
