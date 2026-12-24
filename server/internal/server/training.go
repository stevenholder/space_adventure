package server

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"math"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const trainingIdle = 15 * time.Minute
const pulserRecipe = "recipe.weapon.sidearm"

// Only the socket reader mutates a room. No public entity, identity,
// inventory autosave, chat channel or server tick registration exists.
type trainingRoom struct {
	state                           store.Training
	rev                             int64
	replay                          bool
	name                            string
	active, lastMove, due, nextShot time.Time
	x, z, credit                    float64
	aim                             [3]float64
	poseDirty                       bool
	lastSave                        time.Time
	busy                            string
	loaded, reserve                 int
}

type stationRequest struct {
	Action string
	X, Z   float64
	Aim    [3]float64
}

// Send only the station recipe and its item definitions. A public defs
// frame would make the game request a public inventory before deployment.
type stationWorkshop struct {
	Items   map[string]defs.Item `json:"items"`
	Recipes []defs.Recipe        `json:"recipes"`
}

type stationView struct {
	Workshop *stationWorkshop `json:",omitempty"`
	store.Training
	Replay, Reset   bool
	X, Z            float64
	Loaded, Reserve int
	StarterCells    int
	Busy, Notice    string
}

func (s *Server) routeTraining(parent context.Context, c *client, p *store.Player) bool {
	ctx, cancel := context.WithTimeout(parent, storeTimeout)
	defer cancel()
	state, rev, err := s.store.LoadTraining(ctx, p.Token)
	if err != nil {
		c.fail()
		return true
	}
	if state != nil && state.Deployed {
		if !c.replay {
			// The initial read may have raced a previous socket's grant.
			fresh, err := s.store.GetPlayer(ctx, p.Token)
			if err != nil || fresh == nil || fresh.AccountID != p.AccountID {
				c.fail()
				return true
			}
			*p = *fresh
			c.deployed = true
			return false
		}
		state = nil
	}
	if state == nil && !c.replay {
		return false
	}
	if c.replay {
		if state != nil {
			c.refuse()
			return true
		}
		state = &store.Training{Step: "salvage"}
	}
	now := s.stationNow()
	r := &trainingRoom{rev: rev, name: p.Name, replay: c.replay, active: now, lastMove: now, credit: 1}
	if state.Step == "crafting" {
		if len(state.Held) == 0 || len(state.Bag) != 0 {
			c.fail()
			return true
		}
		state.Step, state.Bag, state.Held = "bench", state.Held, nil
	}
	switch state.Step {
	case "salvage":
		r.x, r.z = 8, 18
	case "bench", "equip":
		r.x, r.z = 20, 6
	case "range":
		r.x, r.z = 32, .5
	case "qualified", "skipped":
		r.x, r.z = 36, 18
	default:
		c.fail()
		return true
	}
	// Older saves only have a step. New saves retain the validated deck
	// coordinates even if the player hasn't interacted with anything.
	if p := state.Pose; p != nil {
		if onDeck(p.X, p.Z) {
			r.x, r.z, r.aim = p.X, p.Z, p.Aim
		} else {
			state.Pose = nil
		}
	}
	if !r.save(c, *state) {
		c.fail()
		return true
	}
	s.mu.Lock()
	_, gone := s.kicked[p.Token]
	rooms := 0
	for _, seat := range s.seats {
		if seat.training != nil {
			rooms++
		}
	}
	if s.closing || gone || rooms >= 128 {
		s.mu.Unlock()
		c.refuse()
		return true
	}
	c.training = r
	c.rate = newCmdRate(now)
	s.mu.Unlock()
	c.send(msg{data: protocol.EncodeHelloAck(protocol.HelloAck{ServerVer: protocol.VersionPhase29, TickHz: s.tickHz, EntityID: 1})})
	r.reply(c, true, "")
	return true
}

// stationNow is the clock of the station's timers and movement budget: real
// time, unless a test has moved it on instead of sleeping.
func (s *Server) stationNow() time.Time {
	return time.Now().Add(time.Duration(s.stationSkip.Load()))
}

func (r *trainingRoom) save(c *client, next store.Training) bool {
	if r.poseDirty || r.state.Pose != nil {
		next.Pose = &store.StationPose{X: r.x, Z: r.z, Aim: r.aim}
	}
	if !r.replay {
		ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
		defer cancel()
		if c.srv.store.SaveTraining(ctx, c.seatToken, r.rev, next) != nil {
			return false
		}
	}
	r.lastSave, r.poseDirty = c.srv.stationNow(), false
	r.rev++
	r.state = next
	return true
}

func (r *trainingRoom) reply(c *client, reset bool, text string) {
	v := stationView{Training: r.state, Reset: reset, Replay: r.replay, X: r.x, Z: r.z,
		Loaded: r.loaded, Reserve: r.reserve, Busy: r.busy, Notice: text}
	if reset {
		reg := c.srv.reg
		recipe := reg.Recipes[pulserRecipe]
		items := map[string]defs.Item{recipe.Output.Item: reg.Items[recipe.Output.Item]}
		for _, part := range recipe.Inputs {
			items[part.Item] = reg.Items[part.Item]
		}
		v.Workshop = &stationWorkshop{Items: items, Recipes: []defs.Recipe{recipe}}
	}
	if !r.replay && (r.state.Step == "qualified" || r.state.Step == "skipped") {
		v.StarterCells = starterCells
	}
	data, _ := json.Marshal(v)
	c.send(msg{data: append(binary.LittleEndian.AppendUint16(nil, protocol.MsgStation), data...)})
}

func (r *trainingRoom) near(x, z, d float64) bool { return math.Hypot(r.x-x, r.z-z) <= d }
func (r *trainingRoom) atLine() bool              { return r.z < 2.4 && r.x > 26.5 && r.x < 37.5 }

// Budget actual displacement in deck metres. Check the segment at each
// bulkhead, including diagonal arrivals at the edge of a pressure door.
func crosses(a, b, u, v, wall, door float64) bool {
	if (a < wall) == (b < wall) {
		return false
	}
	return math.Abs(u+(v-u)*(wall-a)/(b-a)-door) > 1.5
}
func onDeck(x, z float64) bool {
	return x >= 0 && z >= -.98 && x <= 44 && z <= 24 &&
		(x <= 40 || math.Abs(z-18) <= 1.5) && (z >= 0 || x >= 26 && x <= 38)
}

func (r *trainingRoom) move(x, z float64, now time.Time) bool {
	r.credit = math.Min(2.5, r.credit+now.Sub(r.lastMove).Seconds()*3.65)
	r.lastMove = now
	d := math.Hypot(x-r.x, z-r.z)
	if d > r.credit || !onDeck(x, z) {
		return false
	}
	if crosses(r.z, z, r.x, x, 12, 8) && crosses(r.z, z, r.x, x, 12, 36) {
		return false
	}
	if z < 12 {
		if crosses(r.x, x, r.z, z, 14, 6) || crosses(r.x, x, r.z, z, 26, 6) {
			return false
		}
	} else if (r.x < 20) != (x < 20) && (r.state.Step != "skipped" || crosses(r.x, x, r.z, z, 20, 18)) {
		return false
	}
	r.x, r.z = x, z
	r.credit -= d
	if d > .001 {
		r.active = now
	}
	if !r.atLine() {
		r.loaded, r.reserve = 0, 0
	}
	return true
}

func (r *trainingRoom) handle(c *client, payload []byte, now time.Time) bool {
	var q stationRequest
	if len(payload) > 512 || json.Unmarshal(payload, &q) != nil {
		return false
	}
	if !c.rate.allow(now) {
		return true
	}
	reg := c.srv.reg
	recipe := reg.Recipes[pulserRecipe]
	gun := store.Stack{Item: recipe.Output.Item}
	if r.state.Equipped {
		if len(r.state.Bag) != 1 || r.state.Bag[0].Item != gun.Item || r.state.Bag[0].UID == 0 {
			return false
		}
		gun = r.state.Bag[0]
	}
	w, ok := sim.FoldWeapon(reg, gun)
	if !ok {
		return false
	}
	n := r.state
	p := store.Player{Name: r.name, Inventory: slices.Clone(n.Bag), Equipped: map[string]store.Stack{}}
	deny := func() bool { r.reply(c, false, "Unavailable here"); return true }
	if q.Action == "move" {
		wasAtLine := r.atLine()
		if !r.move(q.X, q.Z, now) {
			r.reply(c, true, "")
			return true
		}
		dx, dy, dz := q.Aim[0], q.Aim[1], q.Aim[2]
		if math.Abs(dx*dx+dy*dy+dz*dz-1) < .01 {
			r.aim = q.Aim
		}
		r.poseDirty = true
		// Coalesce movement writes. The reader also flushes on disconnect.
		if now.Sub(r.lastSave) >= 2*time.Second && !r.save(c, r.state) {
			return false
		}
		if r.busy == "" && (!wasAtLine || r.atLine() || r.state.Step != "range") {
			return true
		}
	}
	switch q.Action {
	case "gather", "craft", "equip", "refill", "reload", "fire", "recover", "skip":
		r.active = now
	}
	if r.busy != "" {
		cancel := q.Action == "recover" || r.busy == "gather" && !r.near(8, 3.8, 3.5) ||
			r.busy == "craft" && !r.near(20, 3.8, 3.5) || r.busy == "reload" && !r.atLine()
		if !cancel && now.Before(r.due) {
			return true
		}
		if cancel {
			if n.Step == "crafting" {
				n.Bag, n.Held, n.Step = n.Held, nil, "bench"
			}
		} else {
			switch r.busy {
			case "gather":
				for _, in := range recipe.Inputs {
					if sim.AddItem(&p, in.Item, in.Qty, reg) != nil {
						return false
					}
				}
				n.Bag, n.Step = p.Inventory, "bench"
			case "craft":
				quality := sim.GradedQuality(1, sim.MeanGrade(reg, n.Held))
				if _, err := sim.LandUnitGraded(&p, recipe, 0, reg, r.name, quality, sim.OutputGrade(reg, n.Held)); err != nil {
					return false
				}
				n.Bag, n.Held, n.Step = p.Inventory, nil, "equip"
			case "reload":
				moved := min(w.Magazine-r.loaded, r.reserve)
				if moved > 0 {
					r.loaded += moved
					r.reserve -= moved
					n.Reloaded = true
				}
			}
		}
		r.busy = ""
		if !r.save(c, n) {
			return false
		}
		r.reply(c, false, "")
		return true
	}
	start := func(action string, seconds float64) {
		r.busy = action
		r.due = now.Add(time.Duration(seconds * float64(time.Second)))
	}
	dirty := false
	switch q.Action {
	case "poll", "move":
	case "gather":
		if n.Step != "salvage" || !r.near(8, 3.8, 3.5) {
			return deny()
		}
		start("gather", 2)
	case "craft":
		if n.Step != "bench" || !r.near(20, 3.8, 3.5) || sim.CraftCheck(&p, recipe, 1, reg) != nil {
			return deny()
		}
		held, err := sim.TakeUnitPick(&p, recipe, sim.PickLow)
		if err != nil {
			return deny()
		}
		n.Held, n.Bag, n.Step = held, p.Inventory, "crafting"
		dirty = true
		start("craft", craftDuration(reg, &p, recipe))
	case "equip":
		if n.Step != "equip" || sim.Equip(&p, "primary", recipe.Output.Item, reg) != nil {
			return deny()
		}
		n.Equipped, n.Step = true, "range"
		dirty = true
	case "refill":
		if n.Step != "range" || !r.atLine() {
			return deny()
		}
		r.reserve = 2*w.Magazine - r.loaded
	case "reload":
		if n.Step != "range" || !r.atLine() || r.loaded >= w.Magazine || r.reserve == 0 {
			return deny()
		}
		start("reload", w.ReloadTime)
	case "fire":
		if n.Step != "range" || !r.atLine() || r.loaded == 0 || now.Before(r.nextShot) {
			return deny()
		}
		r.loaded--
		r.nextShot = now.Add(time.Duration(w.FireInterval * float64(time.Second)))
		// Intersect the validated sight ray with the three stationary target faces.
		dx, dy, dz := q.Aim[0], q.Aim[1], q.Aim[2]
		if dz < -.01 && math.Abs(dx*dx+dy*dy+dz*dz-1) < .01 {
			distance := (-14.68 - r.z) / dz
			for i := 0; i < 3; i++ {
				if distance <= w.MaxRange && math.Abs(r.x+distance*dx-(28.25+3.75*float64(i))) <= 1.05 &&
					math.Abs(1.65+distance*dy-2) <= 1.15 {
					n.Hits |= 1 << i
					dirty = n.Hits != r.state.Hits
				}
			}
		}
		if n.Hits == 7 && n.Reloaded {
			n.Step = "qualified"
			r.loaded, r.reserve = 0, 0
		}
	case "recover":
		r.loaded, r.reserve = 0, 0
		if n.Step == "bench" {
			p.Inventory = nil
			for _, in := range recipe.Inputs {
				if sim.AddItem(&p, in.Item, in.Qty, reg) != nil {
					return false
				}
			}
			n.Bag = p.Inventory
			dirty = true
		}
	case "board":
		if r.replay || n.Step != "qualified" && n.Step != "skipped" || !r.near(39, 18, 3.5) {
			return deny()
		}
		r.active = now
		return c.srv.boardStation(c, r)
	case "skip":
		if !r.near(20, 18, 3) || n.Step == "qualified" || n.Step == "skipped" {
			return deny()
		}
		n = store.Training{Step: "skipped"}
		r.loaded, r.reserve = 0, 0
		dirty = true
	default:
		return deny()
	}
	if dirty && !r.save(c, n) {
		return false
	}
	r.reply(c, false, "")
	return true
}
