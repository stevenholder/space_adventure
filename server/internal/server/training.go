package server

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"math"
	"math/rand"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const trainingIdle = 15 * time.Minute
const pulserRecipe = "recipe.weapon.sidearm"

// Only the socket reader mutates a room. No public entity, identity,
// inventory autosave, chat channel or server tick registration exists.
type trainingRoom struct {
	state                           store.Training
	bloom                           sim.Bloom
	rng                             *rand.Rand
	movingUntil                     time.Time
	rev                             int64
	replay                          bool
	name                            string
	active, lastMove, due, nextShot time.Time
	x, y, z, credit                 float64
	aim                             [3]float64
	poseDirty                       bool
	lastSave                        time.Time
	busy                            string
	module                          int
	duration                        float64
	from                            [3]float64
	loaded, reserve                 int
}

type stationRequest struct {
	Action  string
	Aiming  bool
	Module  int
	Recipe  string
	X, Y, Z float64
	Aim     [3]float64
}

// Send only the training recipes and their item definitions. A public defs
// frame would make the game request a public inventory before deployment.
type stationWorkshop struct {
	Items   map[string]defs.Item `json:"items"`
	Recipes []defs.Recipe        `json:"recipes"`
}

type stationView struct {
	Module   int
	Order    *benchProgress   `json:",omitempty"`
	Workshop *stationWorkshop `json:",omitempty"`
	store.Training
	Replay, Reset   bool
	X, Z            float64
	Loaded, Reserve int
	StarterCells    int
	Busy, Notice    string
	Duration        float64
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
			// Every login of a trained character comes here, wherever it is by now:
			// only a place with the landing pad can land it, any other is an
			// ordinary login. (In space it failed, for good.)
			c.deployed = s.pad.Grounded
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
	r := &trainingRoom{rng: rand.New(rand.NewSource(now.UnixNano())), rev: rev, name: p.Name, replay: c.replay, active: now, lastMove: now, credit: 1}
	// Old channel saves had escrow but no deadline. Refund those only.
	if state.Step == "crafting" && state.Order == nil {
		if len(state.Held) == 0 || len(state.Bag) != 0 {
			c.fail()
			return true
		}
		state.Step, state.Bag, state.Held = "bench", state.Held, nil
	}
	switch state.Step {
	case "salvage":
		// Older checkpoints always collected the motor, then the relay.
		if state.Salvaged == 0 && len(state.Bag) > 0 {
			state.Salvaged = (1 << min(len(state.Bag), 2)) - 1
		}
		// The regulator used to give both the grip and magazine.
		for _, part := range state.Bag {
			if part.Item == "comp.magazine" {
				state.Salvaged |= 1 << shelfModule
			}
		}
		r.x, r.z = 8, 18
	case "bench", "crafting", "equip":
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

// Training fixtures can press a single scrap blank into each component.
// Clone the recipe values, keeping Haven's materials and costs unchanged.
func trainingRecipes(reg *defs.Registry) []defs.Recipe {
	recipes := []defs.Recipe{reg.Recipes[pulserRecipe]}
	for _, id := range []string{"recipe.comp.receiver", "recipe.comp.barrel", "recipe.comp.grip"} {
		part := reg.Recipes[id]
		part.ID = "training." + id
		part.Inputs = []defs.ItemQty{{Item: "mat.scrap", Qty: 1}}
		recipes = append(recipes, part)
	}
	return recipes
}

func (r *trainingRoom) reply(c *client, reset bool, text string) {
	v := stationView{Training: r.state, Order: progressOf(r.state.Order, c.srv.stationNow(), benchQueue), Reset: reset, Replay: r.replay, X: r.x, Z: r.z,
		Loaded: r.loaded, Reserve: r.reserve, Busy: r.busy, Module: r.module, Notice: text, Duration: r.duration}
	if reset {
		reg := c.srv.reg
		recipe := reg.Recipes[pulserRecipe]
		items := map[string]defs.Item{recipe.Output.Item: reg.Items[recipe.Output.Item]}
		for _, part := range recipe.Inputs {
			items[part.Item] = reg.Items[part.Item]
		}
		items["mat.scrap"] = reg.Items["mat.scrap"]
		v.Workshop = &stationWorkshop{Items: items, Recipes: trainingRecipes(reg)}
	}
	if !r.replay && (r.state.Step == "qualified" || r.state.Step == "skipped") {
		v.StarterCells = starterCells
	}
	data, _ := json.Marshal(v)
	c.send(msg{data: append(binary.LittleEndian.AppendUint16(nil, protocol.MsgStation), data...)})
}

func (r *trainingRoom) near(x, z, d float64) bool { return math.Hypot(r.x-x, r.z-z) <= d }

// Motor, satellite, regulator and the loose magazine on the returns rack.
const shelfModule = 3

var salvagePoints = [...]struct{ x, z float64 }{{8, 4.75}, {2.34, 1.5}, {11.28, 1.5}, {12.66, 1.5}}

func (r *trainingRoom) atLine() bool { return r.z < 2.4 && r.x > 26.5 && r.x < 37.5 }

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
	elapsed := now.Sub(r.lastMove).Seconds()
	r.credit = math.Min(2.5, r.credit+elapsed*(sim.SprintSpeed+0.15))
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
	if d > math.Max(.001, elapsed*sim.MovingSpeed) {
		r.movingUntil = now.Add(150 * time.Millisecond)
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
	if !c.rate.Allow(now) {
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
	recoverPart := func(i int) bool {
		item := "mat.scrap"
		if i == shelfModule {
			item = "comp.magazine"
		}
		if sim.AddItem(&p, item, 1, reg) != nil {
			return false
		}
		n.Bag = p.Inventory
		n.Salvaged |= 1 << i
		if n.Salvaged == (1<<len(salvagePoints))-1 {
			n.Step = "bench"
		}
		return true
	}
	deny := func() bool { r.reply(c, false, "Unavailable here"); return true }
	if q.Action == "move" {
		wasAtLine := r.atLine()
		// Jump height is transient. Rejoin on the deck, never in midair.
		// Permit landing on low props but keep the capsule below the roof.
		elapsed := now.Sub(r.lastMove).Seconds()
		if q.Y < -.01 || q.Y > 3.2 || q.Y-r.y > sim.JumpSpeed*elapsed+.25 ||
			!r.move(q.X, q.Z, now) {
			r.y = 0
			r.reply(c, true, "")
			return true
		}
		r.y = math.Max(0, q.Y)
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
	case "gather", "craft", "collect", "equip", "refill", "reload", "fire", "recover", "skip":
		r.active = now
	}
	if r.busy != "" {
		working := r.busy == "gather"
		moved := working && channelBroken(r.from, [3]float64{r.x, r.y, r.z}, false) != ""
		cancel := q.Action == "recover" || moved || r.busy == "reload" && !r.atLine()
		if !cancel && now.Before(r.due) {
			return true
		}
		if !cancel {
			switch r.busy {
			case "gather":
				if !recoverPart(r.module - 1) {
					return false
				}
			case "reload":
				moved := min(w.Magazine-r.loaded, r.reserve)
				if moved > 0 {
					r.loaded += moved
					r.reserve -= moved
					n.Reloaded = true
				}
			}
		}
		r.busy, r.duration, r.module = "", 0, 0
		if !r.save(c, n) {
			return false
		}
		r.reply(c, false, "")
		return true
	}
	start := func(action string, seconds float64) {
		r.busy, r.duration = action, seconds
		r.from = [3]float64{r.x, r.y, r.z}
		r.due = now.Add(time.Duration(seconds * float64(time.Second)))
	}
	dirty := false
	switch q.Action {
	case "poll", "move":
	case "gather":
		// One-based module IDs. Older clients omit the selection.
		i := q.Module - 1
		if q.Module == 0 {
			best := math.Inf(1)
			for j, pt := range salvagePoints {
				if d := math.Hypot(r.x-pt.x, r.z-pt.z); n.Salvaged&(1<<j) == 0 && d < best {
					i, best = j, d
				}
			}
		}
		if n.Step != "salvage" || i < 0 || i >= len(salvagePoints) || n.Salvaged&(1<<i) != 0 || !r.near(salvagePoints[i].x, salvagePoints[i].z, 1.95) {
			return deny()
		}
		if i == shelfModule {
			// The loose magazine is already detached.
			if !recoverPart(i) {
				return false
			}
			dirty = true
			break
		}
		// Pre-cut training panels take one third the work of a full wreck.
		r.module = i + 1
		panel := reg.Nodes["node.wreck"]
		panel.Channel /= 3
		start("gather", gatherDuration(reg, &p, panel, handGatherMult))
	case "craft":
		if q.Recipe != "" && q.Recipe != pulserRecipe {
			for _, part := range trainingRecipes(reg)[1:] {
				if part.ID == q.Recipe {
					recipe = part
					break
				}
			}
			if recipe.ID != q.Recipe || sim.CountItem(&p, recipe.Output.Item) > 0 {
				return deny()
			}
		}
		if n.Step != "bench" || !r.near(20, 3.8, 3.5) || sim.CraftCheck(&p, recipe, 1, reg) != nil {
			return deny()
		}
		if err := startBench(reg, &p, recipe, 1, sim.PickLow, now, nil); err != nil {
			return deny()
		}
		n.Order, n.Bag, n.Step = p.BenchOrder, p.Inventory, "crafting"
		dirty = true
	case "collect":
		if n.Step != "crafting" || n.Order == nil || now.UnixMilli() < n.Order.ReadyMS || !r.near(20, 3.8, 3.5) {
			return deny()
		}
		p.BenchOrder = n.Order
		if _, err := takeTray(reg, &p, &p.BenchOrder, now); err != nil {
			return deny()
		}
		n.Step = "bench"
		if n.Order.Recipe == pulserRecipe {
			n.Step = "equip"
		}
		n.Order, n.Bag = nil, p.Inventory
		dirty = true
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
			stance := sim.Stance{Aiming: q.Aiming, Moving: now.Before(r.movingUntil), Airborne: r.y > .01}
			tick := uint32(now.UnixMilli() * sim.TickHz / 1000)
			cone := r.bloom.Shot(w, tick, stance.Mult(w))
			dir := sim.ShotDirection(q.Aim, cone*math.Pi/180, r.rng)
			dx, dy, dz = dir[0], dir[1], dir[2]
			if dz >= -.01 {
				break
			}
			distance := (-14.68 - r.z) / dz
			for i := 0; i < 3; i++ {
				if distance <= w.MaxRange && math.Abs(r.x+distance*dx-(28.25+3.75*float64(i))) <= 1.05 &&
					math.Abs(r.y+terrain.EyeHeightMeters+distance*dy-2) <= 1.15 {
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
			// Repair missing raw materials without bypassing component fabrication.
			need := 3
			for _, part := range trainingRecipes(reg)[1:] {
				if sim.CountItem(&p, part.Output.Item) > 0 {
					need--
				}
			}
			for item, qty := range map[string]int{"mat.scrap": need, "comp.magazine": 1} {
				if missing := qty - sim.CountItem(&p, item); missing > 0 && sim.AddItem(&p, item, missing, reg) != nil {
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
