package defs

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"math"
	"path"
	"slices"
	"strings"
	"sync"

	"space-adventure/server/internal/frontier"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/terrain"
	"space-adventure/server/internal/war"
)

// A site file (docs/FRONTIER.md "Who does what") lays out one place of the
// frontier. Its ground is internal/frontier's; what stands on it and who lives
// there becomes a Zone here, so everything that knows zones knows it.

// Piece is one kit piece: a model and what is solid of it, in one frame.
type Piece struct {
	Asset  string
	Pos    [3]float64 // as a ZoneProp's
	Yaw    float64
	Solids []PieceSolid
	Points []PiecePoint
}

// PieceSolid is a solid in its piece's own frame.
type PieceSolid struct {
	Kind   string
	Center [3]float64
	Half   [3]float64
	Quat   [4]float64
}

// PiecePoint is a named spot of a piece: door, bay, stock.N, post.N, work.N, capture, spawn, roof.
type PiecePoint struct {
	Name string     `json:"name"`
	Pos  [3]float64 `json:"pos"`
	Yaw  float64    `json:"yaw"`
}

// Kit is what is solid of every piece, and its points, by id. The art pipeline
// writes it (art/tools/solids.mjs --write), one file a kit.
type Kit map[string]struct {
	Solids [][]float64  `json:"solids"` // 0 box or 1 tread, middle, half, quaternion: eleven numbers
	Points []PiecePoint `json:"points"`
}

type siteFile struct {
	Put []struct {
		ID               string
		East, North, Yaw float64
		Height           *float64 // metres over the node; without one it stands on the ground
	}
	People []struct {
		Def              string
		East, North, Yaw float64
		Height           *float64
		Route            [][]float64
		Jobs             []struct {
			Stop   int
			Action string
			Face   []float64
			When   string
		}
	}
	Nodes []struct {
		Def         string
		East, North float64
		Grade       int
	}
	Marks []struct {
		ID          string
		East, North float64
		Yaw         float64
		Height      *float64
	}
}

// Mark is a spot with a name in a place: where it is captured, where a truck
// stands (docs/FRONTIER-WAR.md "In a site's file").
type Mark struct {
	ID      string
	Pos     [3]float64
	Forward [3]float64
}

// MarkEntity is the type of a zone's entity that is only a mark.
const MarkEntity = "mark"

// War is what the supply war is played with, of a world that has one.
type War struct {
	Rules *war.Rules
	Sites []war.Site
	Links []war.Link // Length is the server's to say: it knows the roads
	Ways  []string   // of each link, as the world file names it
}

// loadWar reads the war's rules for a world whose plan has places to hold.
func loadWar(root, world fs.FS, reg *Registry) error {
	if _, err := fs.Stat(world, "world.json"); err != nil {
		return nil
	}
	w := &War{Rules: new(war.Rules)}
	if err := readJSON(root, "war.json", w.Rules); err != nil {
		return err
	}
	plan, err := frontier.Load(world)
	if err != nil {
		return err
	}
	at := map[string]int{}
	for i, n := range plan.Nodes {
		at[n.ID] = i
		w.Sites = append(w.Sites, war.Site{ID: n.ID, Kind: n.Type, Owner: n.Owner})
	}
	for _, e := range plan.Edges {
		w.Links = append(w.Links, war.Link{A: at[e.A], B: at[e.B], Kind: e.Type})
		w.Ways = append(w.Ways, e.A+"-"+e.B)
	}
	reg.War = w
	reg.Made = sync.OnceValues(func() (*frontier.World, error) { return frontier.Of(world) })
	return nil
}

// markNPC is who of a capital's faction stands at a mark (docs/FRONTIER-WAR.md
// "In a site's file").
var markNPC = map[string]string{"recruit": "recruiter", "store": "quartermaster"}

// onGround marks the height of what stands on the terrain, whatever it is there.
var onGround = math.Inf(-1)

// loadSites turns world's site files into zones. A zone file at the same spot
// keeps its id, its security and its colliderless rest; its buildings and people go.
func loadSites(world fs.FS, reg *Registry) error {
	files, err := fs.Glob(world, "sites/*.json")
	if err != nil || len(files) == 0 {
		return err
	}
	plan, err := frontier.Load(world)
	if err != nil {
		return err
	}
	kit := Kit{}
	reg.kit = kit
	kits, err := fs.Glob(world, "solids/*.json")
	if err != nil {
		return err
	}
	for _, name := range kits {
		var k Kit
		if err := readJSON(world, name, &k); err != nil {
			return err
		}
		for id, p := range k {
			for _, r := range p.Solids {
				if len(r) != 11 {
					return fmt.Errorf("defs: %s: a solid of %d numbers", id, len(r))
				}
			}
			kit[id] = p
		}
	}
	for _, name := range files {
		id := strings.TrimSuffix(path.Base(name), ".json")
		var s siteFile
		if err := readJSON(world, name, &s); err != nil {
			return err
		}
		i := slices.IndexFunc(plan.Nodes, func(n frontier.Node) bool { return n.ID == id })
		var n frontier.Node
		if i >= 0 {
			n = plan.Nodes[i]
		} else if i = slices.IndexFunc(plan.Locals, func(l frontier.Local) bool { return l.ID == id }); i >= 0 {
			n.Lon, n.Lat = plan.Locals[i].Lon, plan.Locals[i].Lat
		} else {
			return fmt.Errorf("defs: %s: no such place in world.json", name)
		}
		up := frontier.Dir(n.Lon, n.Lat)
		z := Zone{ID: strings.ToLower(id), OriginDir: up, Planet: reg.Planet.ID, Small: n.ID == ""}
		for _, have := range reg.Zones {
			if o := terrain.Normalize(terrain.Vec(have.OriginDir)); o.Dot(up) > math.Cos(60/reg.Planet.Radius) {
				z = have
				z.Colliders, z.Props, z.Entities, z.Layout = nil, nil, nil, nil
			}
		}
		z.Even = true
		z.Place = id
		if n.ID != "" { // a small place is as high as the generator levels its middle
			level := reg.Planet.Radius + n.Height
			z.Level = &level
		}
		at := func(e, n float64, h *float64) [3]float64 {
			if h == nil {
				return [3]float64{e, onGround, n}
			}
			return [3]float64{e, *h, n}
		}
		spot := func(p []float64) ([3]float64, error) {
			switch len(p) {
			case 2:
				return at(p[0], p[1], nil), nil
			case 3:
				return at(p[0], p[1], &p[2]), nil
			}
			return [3]float64{}, fmt.Errorf("defs: %s: a spot with %d numbers", name, len(p))
		}
		for _, p := range s.Put {
			k, ok := kit[p.ID]
			if !ok {
				return fmt.Errorf("defs: %s: no solids of %q: run node tools/solids.mjs --write in art/", name, p.ID)
			}
			piece := Piece{Asset: p.ID, Pos: at(p.East, p.North, p.Height), Yaw: p.Yaw}
			piece.Points = k.Points
			for _, r := range k.Solids {
				piece.Solids = append(piece.Solids, solidOf(r))
			}
			z.Pieces = append(z.Pieces, piece)
		}
		for _, p := range s.People {
			e := ZoneEntity{Type: "npc", Def: p.Def, Pos: at(p.East, p.North, p.Height), Yaw: p.Yaw}
			for _, r := range p.Route {
				q, err := spot(r)
				if err != nil {
					return err
				}
				e.Route = append(e.Route, q)
			}
			for _, j := range p.Jobs {
				q, err := spot(j.Face)
				if err != nil {
					return err
				}
				if !slices.Contains([]string{"", "raw", "supply", "work"}, j.When) {
					return fmt.Errorf("defs: %s: a job when %q", name, j.When)
				}
				if j.Stop < len(e.Route) { // one who stands still has no stop to work at
					e.Jobs = append(e.Jobs, ResidentJob{Stop: j.Stop, Action: j.Action, Face: q, When: j.When})
				}
			}
			z.Entities = append(z.Entities, e)
		}
		for _, m := range s.Marks {
			z.Entities = append(z.Entities, ZoneEntity{Type: MarkEntity, Def: m.ID, Pos: at(m.East, m.North, m.Height)})
			if who := markNPC[m.ID]; who != "" && n.Owner != "" {
				z.Entities = append(z.Entities, ZoneEntity{Type: "npc", Def: "npc." + n.Owner + "." + who, Pos: at(m.East, m.North, m.Height), Yaw: m.Yaw})
			}
		}
		for _, p := range s.Nodes {
			z.Entities = append(z.Entities, ZoneEntity{Type: "node", Def: p.Def, Pos: at(p.East, p.North, nil), Grade: p.Grade})
		}
		reg.Zones[z.ID] = z
	}
	return nil
}

// solidOf reads a row of Kit.
func solidOf(r []float64) PieceSolid {
	kind := "box"
	if r[0] == 1 {
		kind = "tread"
	}
	return PieceSolid{kind, [3]float64(r[1:4]), [3]float64(r[4:7]), [4]float64(r[7:11])}
}

// stand is the piece in the world, turned by q: what is solid of it, and what is drawn.
func (p Piece) stand(pos [3]float64, q quat) (cs []protocol.Collider, prop protocol.Prop) {
	f3 := func(v [3]float64) [3]float32 { return [3]float32{float32(v[0]), float32(v[1]), float32(v[2])} }
	f4 := func(v quat) [4]float32 { return [4]float32{float32(v[0]), float32(v[1]), float32(v[2]), float32(v[3])} }
	for _, c := range p.Solids {
		kind := protocol.ColliderBox
		if c.Kind == "tread" {
			kind = protocol.ColliderTread
		}
		cs = append(cs, protocol.Collider{Kind: uint8(kind), Center: f3(vAdd(pos, q.turn(c.Center))), Half: f3(c.Half), Quat: f4(quatMul(q, c.Quat))})
	}
	return cs, protocol.Prop{Asset: p.Asset, Scale: 1, Pos: f3(pos), Quat: f4(q)}
}

func readJSON(fsys fs.FS, name string, v any) error {
	raw, err := fs.ReadFile(fsys, name)
	if err == nil {
		err = json.Unmarshal(raw, v)
	}
	if err != nil && !errors.Is(err, fs.ErrNotExist) {
		return fmt.Errorf("defs: %s: %w", name, err)
	}
	return err
}
