package defs

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"math"
	"strings"
)

// Yard is a place of a zone that is one rigid body: kit pieces on one plane, level at
// Pos, whatever the ground does under them (docs/WORLDS.md "The launch yards"). All
// other things of a zone follow the ground one by one, which on so small a planet
// bends 70 m of deck by half a metre.
//
// At is metres right, up and ahead of Pos, as the yard is turned: the U, height and V
// of the atlas (docs/visual/homes/launch).
type Yard struct {
	ID  string      `json:"id"`
	Pos [3]float64  `json:"pos"`
	Yaw float64     `json:"yaw"`
	Put []YardPiece `json:"put"`
	// People are its npcs, their places in the yard's frame. They walk on the plane they stand on: one height each.
	People []ZoneEntity `json:"people,omitempty"`
}

type YardPiece struct {
	Asset string     `json:"asset"`
	At    [3]float64 `json:"at"`
	Yaw   float64    `json:"yaw,omitempty"`

	piece Piece
}

// readYards gives the pieces of z's yards their solids: the same files the towns of the
// frontier have theirs from.
func readYards(root fs.FS, kit Kit, z *Zone) error {
	for i := range z.Yards {
		y := &z.Yards[i]
		for _, v := range [...]float64{y.Pos[0], y.Pos[1], y.Pos[2], y.Yaw} {
			if !isFinite(v) {
				return fmt.Errorf("yard %s: a number that is none", y.ID)
			}
		}
		for _, e := range y.People {
			for _, r := range e.Route {
				if r[1] != e.Pos[1] {
					return fmt.Errorf("yard %s: %s walks from %g to %g m: no stairs", y.ID, e.Def, e.Pos[1], r[1])
				}
			}
		}
		for j := range y.Put {
			p := &y.Put[j]
			name, _, _ := strings.Cut(strings.TrimPrefix(p.Asset, "struct."), ".")
			if _, ok := kit[p.Asset]; !ok {
				if err := kit.read(root, "frontier/solids/"+name+".json"); err != nil {
					return err
				}
			}
			var err error
			if p.piece, err = kit.piece(p.Asset); err != nil {
				return fmt.Errorf("yard %s: %w", y.ID, err)
			}
		}
	}
	return nil
}

// read adds the pieces of a file.
func (kit Kit) read(fsys fs.FS, name string) error {
	raw, err := fs.ReadFile(fsys, name)
	if err != nil {
		return fmt.Errorf("defs: %w", err)
	}
	var k Kit
	if err := json.Unmarshal(raw, &k); err != nil {
		return fmt.Errorf("defs: %s: %w", name, err)
	}
	for id, p := range k {
		for _, r := range p.Solids {
			if len(r) != 11 {
				return fmt.Errorf("defs: %s: a solid of %d numbers", id, len(r))
			}
		}
		kit[id] = p
	}
	return nil
}

func (kit Kit) piece(id string) (Piece, error) {
	k, ok := kit[id]
	if !ok {
		return Piece{}, fmt.Errorf("no solids of %q: run node tools/solids.mjs --write in art/", id)
	}
	p := Piece{Asset: id, Points: k.Points}
	for _, r := range k.Solids {
		p.Solids = append(p.Solids, solidOf(r))
	}
	return p, nil
}

func turnY(yaw float64) quat { return quatFromAxisAngle([3]float64{0, 1, 0}, yaw*math.Pi/180) }
