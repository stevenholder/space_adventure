// cmd dispatch and the reliable channel's rate limit (docs/PROTOCOL.md,
// "cmd / cmd_result — the reliable channel"; docs/tasks/phase2-wave2.md
// "W2-14"). handleCmd is the pure core: given one decoded request and the
// requester's server-truth state, it returns exactly one cmd_result.
//
// It takes that state as a cmdWorld rather than reaching through *client
// because the identity (store.Player on a connection, W2-15) and NPC
// world-entity plumbing it needs have not landed yet. A thin method on
// *client that builds a cmdWorld and calls handleCmd is the natural home
// for the wiring once they do; this file does not add it, to stay inside
// its two-file budget.
package server

import (
	"bytes"
	"encoding/json"
	"errors"
	"math"
	"space-adventure/server/internal/terrain"
	"time"
	"unicode/utf8"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/rate"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Rate limit (PROTOCOL.md: "10 cmd per connection per second, burst 20").
const (
	cmdRateHz    = 10.0
	cmdRateBurst = 20.0
)

// Interaction constants (GDD "Interaction"): re-validated here against the
// server's own positions — a client's own check is a UI affordance only.
const interactDist = 3.0

// eyeHeightMeters is terrain.EyeHeightMeters — one definition, aliased so
// call sites read locally. A server-authoritative eye position must never
// come from the client, and re-deriving it from a registry would be one
// more place a bad def value could bite.
const eyeHeightMeters = terrain.EyeHeightMeters

// interactCosMin is cos(interact_cone), interact_cone = 20 deg half-angle.
var interactCosMin = math.Cos(20.0 * math.Pi / 180)

func newCmdRate(now time.Time) *rate.Bucket { return rate.New(cmdRateHz, cmdRateBurst, now) }

// cmdWorld is the requester's server-truth state a cmd is validated
// against: their player row, the content registry, their own eye position
// and look direction (for the interaction re-check), and a lookup from a
// shop NPC's entity_id to its archetype and world position.
type cmdWorld struct {
	BenchBonus func(string) int
	Collected  func([]store.BenchOrder) // orders that left a table for the bag
	Player     *store.Player
	Reg        *defs.Registry
	Pos        sim.Vec
	Up         sim.Vec
	Look       sim.Vec
	Eye        float64 // over Pos; 0 is a standing body's
	Swims      bool    // no throw and no reload (docs/FRONTIER.md "Water")
	// Throw launches a thrown charge from the player's hand along Look
	// (use.go). Takes s.mu itself. Nil in fixtures that never throw.
	Throw   func(item string, t defs.Throw)
	FindNPC func(entityID uint32) (npc defs.NPC, pos sim.Vec, ok bool)
	Loot    func(lootRequest, map[string]int) (int, []store.Stack, string)
	// FindNode resolves a resource node (Phase 12): its def, position and
	// remaining yields. Nil in registries that place none.
	FindNode func(entityID uint32) (node defs.Node, pos sim.Vec, health int, ok bool)
	// Gather and Craft start a channel (false = busy; Craft's first unit
	// inputs are already out of Player); CancelGather ends ANY channel and
	// puts a craft unit's inputs back (false = none running); Rand is the
	// server RNG. All take s.mu themselves. Nil in fixtures that never
	// gather or craft.
	Busy         func() bool
	OwnsMany     func() bool // vehicles, too many to make another
	Gather       func(node uint32, ticks int, hand bool) bool
	Craft        func(at uint32, r defs.Recipe, qty, ticks int, pick sim.Pick, taken []store.Stack) bool
	CancelGather func() bool
	Rand         func() float64
	// Phase 13 (use.go): the connection's vitals and cooldowns live under
	// s.mu, and the scan reads the world. All take s.mu themselves.
	// Phase 13 buyback (shop.go): the connection's sale log, under s.mu.
	Buyback       func() []buybackEntry
	PushBuyback   func(buybackEntry)
	PopBuyback    func(item string, uid int64) (buybackEntry, bool)
	Vitals        func() (health int, dead bool)
	Heal          func(n int) (after int)
	CoolingFor    func(item string) (readyIn float64)
	StartCooldown func(item string, secs float64)
	Scan          func(rng float64) []map[string]any

	// Phase 23 (structures.go): placed structures. FindStructure resolves
	// one for this requester (ownership and party access included); Place
	// runs the cap/ground/clearance checks, then take, then adds it;
	// ChestMove runs f on the chest's contents under the world lock and
	// saves them; PickUp starts the pick-up channel ("" or a refusal). All
	// take s.mu themselves. Nil in fixtures without structures.
	FindStructure func(id uint32) (structureInfo, bool)
	Place         func(item string, take func() error) (id uint32, reason string)
	ChestMove     func(id uint32, side string, f func(chest *store.Player) error) ([]store.Stack, error)
	PickUp        func(id uint32) string
	Freight       func(freightReq) (*freightAnswer, error) // the supply war (war.go)
	FactionStore  func(storeReq) (*storeAnswer, error)
	// Phase 24: Deliver moves up to qty of item into a site's bill under
	// the world lock (take moves from Player, returns how many), saves it,
	// and swaps a finished site for what it becomes. qty 0 is a peek.
	Deliver func(id uint32, item string, qty int, take func(item string, n int) ([]store.Stack, error)) (deliverResult, error)
	// Phase 29: Drop puts st on the ground in front of the body (s.mu
	// inside) and returns the loot entity; 0 when there is nowhere to.
	Drop func(st store.Stack) uint32
	// Phase 33 (machines.go): Machine runs one machine request for this
	// requester under the world lock and returns the machine's view;
	// Daily reserves n (1 or more) of item against today's cap, returning
	// what is left and false when n does not fit; DailyBack hands a
	// reservation back; DailyLeft peeks. Nil in fixtures without machines
	// or a vendor cap.
	Machine   func(id uint32, req machineReq) (machineView, error)
	Daily     func(item string, n, limit int) (left int, ok bool)
	DailyBack func(item string, n int)
	DailyLeft func(item string, limit int) int

	// Ent is the requester's own server-side entity, for the rounds
	// currently in the magazine. The magazine lives on the connection
	// rather than on the stored player row: it is per-life state, not
	// something to persist. Touch it only through withEnt.
	Ent *entity
	// EntLock runs f under s.mu, the lock fireLocked spends rounds under,
	// so the magazine has one owner however `fire` and cmds are dispatched.
	// Nil in fixtures: f then runs bare.
	EntLock func(f func())
	// Tick is the server tick (Phase 32: a reload's end); call it under
	// EntLock. Nil in fixtures: tick 0.
	Tick func() uint32
}

// findStructure is FindStructure, false when the fixture has none.
func (w cmdWorld) findStructure(id uint32) (structureInfo, bool) {
	if w.FindStructure == nil {
		return structureInfo{}, false
	}
	return w.FindStructure(id)
}

// withEnt runs f on the requester's entity under EntLock.
func (w cmdWorld) withEnt(f func(e *entity)) {
	if w.EntLock == nil {
		f(w.Ent)
		return
	}
	w.EntLock(func() { f(w.Ent) })
}

// inRange re-validates interact_dist and interact_cone (GDD "Interaction")
// against the requester's own server-truth eye/look, never anything the
// client sent.
// inRange reports whether the requester is close enough to `target` and looking
// near enough at it, per GDD "Interaction".
//
// `target` is an entity ORIGIN, which for a standing character is at its feet.
// The GDD specifies the check against the target's EYE, and the difference is
// not cosmetic: from a 1.7 m eye at 2 m away, the vector to another character's
// feet points ~40 degrees downward — outside the 20 degree cone — so a player
// had to stare at the floor to talk to a shopkeeper standing right in front of
// them. Measured as a live out_of_range refusal at 2.04 m against a 3.0 m
// interact_dist. Raise the target to its own eye height along its own up.
func inRange(w cmdWorld, npc defs.NPC, target sim.Vec) bool {
	return inRangeAt(w, target, npc.EyeHeight())
}

// Aim heights for things that are not a standing person (Phase 12): a
// node is a metre of rock, a bench a slab at 0.9 m. Aiming at 1.7 m above
// either means looking over it, and the middle of the rock falls outside
// the 20° cone from conversation range. The client's Interact mirrors
// these.
const (
	nodeAimHeight  = 0.6
	benchAimHeight = 0.9
)

// aimHeight is where the cone check points on an NPC: a bench or a forge
// (anvil and ledge at ~0.9 m) is aimed at its top, anyone else at their own
// eye (a crawler's is not a person's).
func aimHeight(npc defs.NPC) float64 {
	if npc.Kind == "bench" || npc.Kind == "forge" {
		return benchAimHeight
	}
	return npc.EyeHeight()
}

// inRangeAt is inRange with the target raised by `height` instead of a
// person's eye.
func inRangeAt(w cmdWorld, target sim.Vec, height float64) bool {
	high := w.Eye
	if high == 0 {
		high = eyeHeightMeters
	}
	eye := w.Pos.Add(w.Up.Scale(high))
	targetUp := terrain.Normalize(terrain.Vec(target))
	targetEye := target.Add(sim.Vec(targetUp).Scale(height))
	to := targetEye.Sub(eye)
	d := to.Len()
	if d > interactDist {
		return false
	}
	if d < 1e-9 {
		return true // coincident: any look direction faces it
	}
	return w.Look.Dot(to.Scale(1/d)) >= interactCosMin
}

// handleCmd routes one decoded cmd to its rule and returns the single
// cmd_result it produces (PROTOCOL.md). Order: rate limit first (an
// over-budget cmd is never even parsed, let alone executed), then body
// validity, then the opcode's own rules.
func handleCmd(now time.Time, req protocol.Cmd, w cmdWorld) protocol.CmdResult {
	reply := func(status uint8, data []byte) protocol.CmdResult {
		return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: status, Data: data}
	}
	refuse := func(reason string) protocol.CmdResult {
		return reply(protocol.StatusRefused, encodeJSON(map[string]string{"reason": reason}))
	}
	// refuseErr maps a sim refusal to its reason code, anything else to a
	// bare "refused".
	refuseErr := func(err error) protocol.CmdResult {
		var re sim.RefusalError
		if errors.As(err, &re) {
			return refuse(re.Reason)
		}
		return refuse("refused")
	}

	if len(req.Data) > protocol.MaxCmdBody || !utf8.Valid(req.Data) {
		return reply(protocol.StatusMalformed, nil)
	}

	switch req.Opcode {
	case protocol.OpShopList:
		var body struct {
			NPC uint32 `json:"npc"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		npc, pos, ok := w.FindNPC(body.NPC)
		if !ok {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inRange(w, npc, pos) {
			return refuse("out_of_range")
		}
		if npc.Kind == "board" {
			return refuse(sim.ReasonNoStock)
		}
		out := map[string]any{"stock": npc.Stock}
		if w.DailyLeft != nil { // Phase 33: what today's caps leave this character
			left := map[string]int{}
			for _, st := range npc.Stock {
				if st.Daily > 0 {
					left[st.Item] = w.DailyLeft(st.Item, st.Daily)
				}
			}
			if len(left) > 0 {
				out["daily_left"] = left
			}
		}
		if w.Buyback != nil {
			bb := w.Buyback()
			if bb == nil {
				bb = []buybackEntry{}
			}
			out["buyback"] = bb
		}
		return reply(protocol.StatusOK, encodeJSON(out))

	case protocol.OpShopBuy:
		var body struct {
			NPC  uint32 `json:"npc"`
			Item string `json:"item"`
			Skin string `json:"skin"` // Phase 29: the stock row's look
			Qty  int    `json:"qty"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		npc, pos, ok := w.FindNPC(body.NPC)
		if !ok {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inRange(w, npc, pos) {
			return refuse("out_of_range")
		}
		// Data-driven unlock gates (GDD "Skills"): a purchase below the
		// required level is refused `locked`. Empty at launch.
		for _, u := range w.Reg.Unlocks {
			if u.Item == body.Item && skillLevel(w.Player, u.Skill) < u.Level {
				return refuse("locked")
			}
		}
		if body.Qty < 1 || body.Qty > sim.MaxQty { // before the cap counts it
			return refuse(sim.ReasonBadQty)
		}
		// Commerce: −per_level on buy prices per level (cap −19.6% at 99).
		buyMult := 1 - efficacyBonus(w.Reg, w.Player, "commerce")
		// Phase 33: a stock row with a daily cap sells at most that many
		// units per character per UTC day (Daily reserves them; a refused
		// buy hands them back).
		daily := stockDaily(npc, body.Item, body.Skin)
		left := -1
		if daily > 0 && w.Daily != nil {
			var okDaily bool
			if left, okDaily = w.Daily(body.Item, body.Qty, daily); !okDaily {
				return refuse("daily_limit")
			}
		}
		if err := sim.BuySkin(w.Player, npc, body.Item, body.Skin, body.Qty, w.Reg, buyMult); err != nil {
			if daily > 0 && w.Daily != nil {
				w.DailyBack(body.Item, body.Qty)
			}
			var re sim.RefusalError
			if errors.As(err, &re) {
				return refuse(re.Reason)
			}
			return refuse("refused")
		}
		out := map[string]any{
			"credits":   w.Player.Credits,
			"inventory": w.Player.Inventory,
		}
		if left >= 0 {
			out["daily_left"] = left
		}
		return reply(protocol.StatusOK, encodeJSON(out))

	case protocol.OpEquip:
		var body struct {
			Slot string `json:"slot"`
			Item string `json:"item"`
			UID  int64  `json:"uid"` // Phase 29: the instance; wins over item
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		if err := sim.EquipUID(w.Player, body.Slot, body.Item, body.UID, w.Reg); err != nil {
			var re sim.RefusalError
			if errors.As(err, &re) {
				return refuse(re.Reason)
			}
			return refuse("refused")
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{"equipped": w.Player.Equipped}))

	case protocol.OpMod, protocol.OpAmmo: // Phase 32 (attach.go)
		return gunsmithCmd(w, req.Opcode, req.Data, reply, refuse)

	case protocol.OpInventory:
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"bench":     progressOf(w.Player.BenchOrder, now, workshopLimit(w.Player)),
			"forge":     progressOf(w.Player.ForgeOrder, now, workshopLimit(w.Player)),
			"credits":   w.Player.Credits,
			"inventory": w.Player.Inventory,
			"equipped":  w.Player.Equipped,
		}))

	case protocol.OpReload:
		// Moves carried ammunition into the magazine. Until this landed,
		// `reload` was routed but did nothing, so a player was permanently
		// dry after thirty shots — the only way to get rounds back was to
		// re-equip, because equipping is what resets the magazine.
		if w.Ent == nil {
			return refuse("refused")
		}
		if w.Swims {
			return refuse("swimming")
		}
		wp, ok := sim.WeaponWith(w.Reg, w.Player)
		if !ok {
			return refuse(sim.ReasonNotOwned)
		}

		// Apply proficiency once to a copy, after folding the magazine attachment.
		wp.ReloadTime *= reloadFactor(w.Reg, w.Player)
		// Magazine is read and written under s.mu, as fireLocked does.
		capacity := wp.Magazine
		var mag, reserve int
		why := ""
		w.withEnt(func(e *entity) {
			reserve = sim.CountItem(w.Player, wp.AmmoItem)
			if e.Magazine >= capacity {
				// A mag mod that came off leaves more rounds loaded than the
				// bare rifle holds: clamp on this reload and hand the surplus
				// back to the bag (best effort — a full bag loses them), never
				// empty the magazine (GDD "Weapon mods").
				if surplus := e.Magazine - capacity; surplus > 0 {
					e.unload(w, wp.AmmoItem, surplus)
					reserve = sim.CountItem(w.Player, wp.AmmoItem)
				}
				mag = e.Magazine
				return
			}
			take := min(capacity-e.Magazine, reserve)
			if take <= 0 {
				why = "no_ammo"
				return
			}
			if err := sim.TakeItem(w.Player, wp.AmmoItem, take); err != nil {
				why = "refused"
				return
			}
			e.load(wp.AmmoItem, take)
			mag, reserve = e.Magazine, reserve-take
			startReload(w, e, wp) // Phase 32: the channel; shots wait for it
		})
		if why != "" {
			return refuse(why)
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"magazine":    mag,
			"reserve":     reserve,
			"reload_time": wp.ReloadTime, // Phase 32: effective, attachments in
			"ammo":        wp.AmmoItem,
		}))

	case protocol.OpShopSell:
		var body struct {
			NPC  uint32 `json:"npc"`
			Item string `json:"item"`
			UID  int64  `json:"uid"` // Phase 29: that instance (qty 1)
			Qty  int    `json:"qty"`
			// Phase 33: that grade only (0 = lowest grades first).
			Grade int `json:"grade"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		npc, pos, ok := w.FindNPC(body.NPC)
		if !ok {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inRange(w, npc, pos) {
			return refuse("out_of_range")
		}
		bonus := synergyBonus(w.Reg, w.Player, "sell_bonus", "")
		_, sold, err := sim.SellPick(w.Player, npc, body.Item, body.UID, body.Qty, sim.ParsePick("", body.Grade), w.Reg, bonus)
		if err != nil {
			return refuseErr(err)
		}
		if w.PushBuyback != nil {
			for _, so := range sold {
				w.PushBuyback(buybackEntry{Stack: so.Stack, Price: so.Price})
			}
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"credits": w.Player.Credits, "inventory": w.Player.Inventory,
		}))

	case protocol.OpShopBuyback:
		// The newest sale of that item comes back whole, at what the shop
		// paid; a refusal puts the entry back where it was.
		var body struct {
			NPC  uint32 `json:"npc"`
			Item string `json:"item"`
			UID  int64  `json:"uid"` // Phase 29: that instance
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		npc, pos, ok := w.FindNPC(body.NPC)
		if !ok {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inRange(w, npc, pos) {
			return refuse("out_of_range")
		}
		if npc.Kind != "shop" || w.PopBuyback == nil {
			return refuse(sim.ReasonNoStock)
		}
		e, ok := w.PopBuyback(body.Item, body.UID)
		if !ok {
			return refuse("no_buyback")
		}
		if e.Price > w.Player.Credits {
			w.PushBuyback(e)
			return refuse(sim.ReasonInsufficientCredits)
		}
		// The very stack or instance sold comes back (Phase 29).
		if err := sim.AddStack(w.Player, e.Stack, w.Reg); err != nil {
			w.PushBuyback(e)
			return refuseErr(err)
		}
		w.Player.Credits -= e.Price
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"credits": w.Player.Credits, "inventory": w.Player.Inventory,
		}))

	case protocol.OpCraft:
		// Phase 22: a channel of qty units (craft.go). Order: the station in
		// range (hand recipes need none and ignore npc), busy, the recipe,
		// wrong_station, locked in its skill, the first unit's materials,
		// room for its output.
		var body struct {
			NPC     uint32 `json:"npc"`
			Recipe  string `json:"recipe"`
			Collect bool   `json:"collect"`
			Qty     int    `json:"qty"`
			// Phase 33: which grades the units spend — "low" (default:
			// lowest first, keep the good stuff) or "high".
			Pick string `json:"pick"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		r, known := w.Reg.Recipes[body.Recipe]
		station := "hand"
		if body.NPC != 0 && !(known && r.Station == "hand") {
			if npc, pos, ok := w.FindNPC(body.NPC); ok {
				if !inRangeAt(w, pos, aimHeight(npc)) {
					return refuse("out_of_range")
				}
				station = npc.Kind
			} else if st, ok := w.findStructure(body.NPC); ok {
				// Phase 23: anyone may craft at anyone's placed bench or
				// forge; a chest serves no recipe.
				if !inRangeAt(w, st.Pos, structureAimHeight) {
					return refuse("out_of_range")
				}
				station = st.Item.Station
				if !body.Collect && known && !starterAllows(st.Item.ID, r) {
					return refuse("wrong_station")
				}
				if station == "" {
					station = "chest"
				}
			} else {
				return reply(protocol.StatusNotFound, nil)
			}
		}
		if w.Busy != nil && w.Busy() {
			return refuse("busy")
		}
		slot := &w.Player.BenchOrder
		if station == "forge" {
			slot = &w.Player.ForgeOrder
		}
		if body.Collect {
			if station != "bench" && station != "forge" {
				return refuse("wrong_station")
			}
			taken, err := takeTray(w.Reg, w.Player, slot, now)
			if err != nil {
				return refuseErr(err)
			}
			if w.Collected != nil {
				w.Collected(taken)
			}
			return reply(protocol.StatusOK, encodeJSON(map[string]any{station: progressOf(*slot, now, workshopLimit(w.Player)), "collected": taken[0].Recipe, "orders": len(taken)}))
		}
		if !known {
			return refuse(sim.ReasonUnknownRecipe)
		}
		if r.Station != "hand" && r.Station != station {
			return refuse("wrong_station")
		}
		if body.Qty < 1 || body.Qty > 100 {
			return refuse(sim.ReasonBadQty)
		}
		pick := sim.ParsePick(body.Pick, 0)
		if err := sim.CraftCheckPick(w.Player, r, skillLevel(w.Player, r.Skill), pick, w.Reg); err != nil {
			return refuseErr(err)
		}
		if r.Station == "bench" || r.Station == "forge" {
			if err := startBench(w.Reg, w.Player, r, body.Qty, pick, now, w.BenchBonus); err != nil {
				return refuseErr(err)
			}
			return reply(protocol.StatusOK, encodeJSON(map[string]any{station: progressOf(*slot, now, workshopLimit(w.Player))}))
		}
		if w.Craft == nil {
			return refuse("busy")
		}
		if r.Output.Vehicle != "" && w.OwnsMany != nil && w.OwnsMany() {
			return refuse(reasonTooMany)
		}
		// The first unit starts now: its inputs leave the bag with the reply.
		equipped := make(map[string]store.Stack, len(w.Player.Equipped))
		for k, v := range w.Player.Equipped {
			equipped[k] = v
		}
		taken, err := sim.TakeUnitPick(w.Player, r, pick)
		if err != nil {
			return refuseErr(err)
		}
		duration := craftDuration(w.Reg, w.Player, r)
		if !w.Craft(body.NPC, r, body.Qty, craftTicks(duration), pick, taken) {
			sim.ReturnStacks(w.Player, taken, w.Reg)
			w.Player.Equipped = equipped
			sim.PruneEquipped(w.Player)
			return refuse("busy")
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"recipe": r.ID, "qty": body.Qty, "duration": duration,
		}))

	case protocol.OpGather:
		// Wave 1 skeleton: every refusal the GDD orders before the channel
		// starts, then not_implemented where the channel (task 7) begins.
		var body struct {
			Node uint32 `json:"node"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		if w.FindNode == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		nd, pos, health, ok := w.FindNode(body.Node)
		if !ok {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inRangeAt(w, pos, nodeAimHeight) {
			return refuse("out_of_range")
		}
		if w.Busy != nil && w.Busy() {
			return refuse("busy")
		}
		// Phase 22: no worn tool means the hands (×3, one unit, half XP),
		// except where the tool is the node's gate (copper's mk2).
		worn := w.Player.Equipped["tool"].Item
		hand := !toolSatisfies(w.Reg, worn, nd.Tool)
		if hand && nd.Tool == handRefusedTool {
			return refuse("no_tool")
		}
		mult := handGatherMult
		if !hand {
			mult = 1
			if gm := w.Reg.Items[worn].GatherMult; gm > 0 {
				mult = gm
			}
		}
		if skillLevel(w.Player, nd.Skill) < nd.Level {
			return refuse(sim.ReasonLocked)
		}
		if health <= 0 {
			return refuse("depleted")
		}
		if !sim.CanFit(w.Player, w.Reg, nd.Loot) {
			return refuse(sim.ReasonNoSpace)
		}
		if !gatherUnpinned(w.Reg, w.Player, nd.Loot) {
			return refuse(sim.ReasonPinned) // loop defaults: OVERLOADED yes, PINNED never
		}
		if w.Gather == nil {
			return refuse("busy")
		}
		duration := gatherDuration(w.Reg, w.Player, nd, mult)
		if !w.Gather(body.Node, int(math.Round(duration*sim.TickHz)), hand) {
			return refuse("busy")
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{"node": body.Node, "duration": duration, "hand": hand}))

	case protocol.OpRepair:
		return repairCmd(w, req.Data, reply, refuse)

	case protocol.OpUse:
		var body struct {
			Item string `json:"item"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		return handleUse(w, body.Item, reply, refuse)

	case protocol.OpPlace:
		var body struct {
			Item string `json:"item"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		// A dock is what a site becomes, never put down by hand (Phase 24).
		if it, ok := w.Reg.Items[body.Item]; !ok || it.Kind != "structure" || builtBySite(w.Reg, body.Item) {
			return refuse(sim.ReasonUnknownItem)
		}
		if sim.CountItem(w.Player, body.Item) < 1 {
			return refuse(sim.ReasonNotOwned)
		}
		// A structure outlives the session: only an account character's
		// (a real token, an owning account) can own one.
		if w.Player.AccountID == "" || w.Player.Token == "" {
			return refuse("no_account")
		}
		if w.Place == nil {
			return refuse(reasonNoRoom)
		}
		id, why := w.Place(body.Item, func() error { return sim.TakeItem(w.Player, body.Item, 1) })
		if why != "" {
			return refuse(why)
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"structure": id, "inventory": w.Player.Inventory,
		}))

	case protocol.OpChestPut, protocol.OpChestTake:
		var body struct {
			Structure uint32 `json:"structure"`
			Item      string `json:"item"`
			UID       int64  `json:"uid"` // Phase 29: that instance (qty 1)
			Qty       int    `json:"qty"`
			// Phase 33: that grade only (0 = lowest grades first); on a
			// machine, side "in" or "out" names the buffer (put defaults to
			// in, take to out).
			Grade int    `json:"grade"`
			Side  string `json:"side"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		if body.UID != 0 && body.Qty == 0 {
			body.Qty = 1
		}
		st, ok := w.findStructure(body.Structure)
		if !ok || w.ChestMove == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inReach(w, st) {
			return refuse("out_of_range")
		}
		if (st.Item.Station != "" && st.Item.Machine == nil) || st.Item.Site != nil {
			return refuse("wrong_station") // a bench, forge, dock or site is no chest
		}
		side := ""
		if st.Item.Machine != nil {
			// Phase 33: a machine's buffers open like a chest.
			side = body.Side
			if side == "" {
				side = map[bool]string{true: "in", false: "out"}[req.Opcode == protocol.OpChestPut]
			}
			if side != "in" && side != "out" {
				return reply(protocol.StatusMalformed, nil)
			}
			if side == "out" && req.Opcode == protocol.OpChestPut {
				return refuse("wrong_station") // nothing goes into the output buffer by hand
			}
		} else if body.Side != "" {
			return reply(protocol.StatusMalformed, nil)
		}
		if st.Shut != "" {
			return refuse(st.Shut)
		}
		if !st.Mine && !st.Party && !st.Bag {
			return refuse("not_yours") // a dropped bag is anyone's (Phase 31)
		}
		put := req.Opcode == protocol.OpChestPut
		if put && st.Bag {
			return refuse("wrong_station") // nothing goes INTO a dead body's bag
		}
		// chest_take with no item and qty 0 is a peek (the panel opening):
		// the same access checks, no transfer.
		peek := !put && body.Item == "" && body.UID == 0 && body.Qty == 0
		if !peek && (body.Qty < 1 || body.Qty > 1000) {
			return refuse(sim.ReasonBadQty)
		}
		// Phase 30: a hold takes no more than its vehicle's cargo kg.
		if st.Hold && put && st.HoldKg+movedKg(w, body.Item, body.UID, body.Qty) > st.Item.Cargo+1e-9 {
			return refuse(reasonTooHeavy)
		}
		chest, err := w.ChestMove(body.Structure, side, func(chest *store.Player) error {
			if peek {
				return nil
			}
			from, to := w.Player, chest
			if !put {
				from, to = chest, w.Player
			}
			// Instances move whole; a refusal never leaves one side moved,
			// and whatever left the bag entirely is no longer worn. A bank
			// holds Slots stacks (Phase 31), not the bag's.
			reg := w.Reg
			if put && st.Slots > 0 {
				reg = withSlots(w.Reg, st.Slots)
			}
			if put && side != "" {
				reg = withSlots(w.Reg, machineSlots)
			}
			return sim.TransferPick(from, to, body.Item, body.UID, body.Qty, sim.ParsePick("", body.Grade), reg)
		})
		if errors.Is(err, errStructureGone) {
			return reply(protocol.StatusNotFound, nil)
		}
		if err != nil {
			return refuseErr(err)
		}
		out := map[string]any{"inventory": w.Player.Inventory, "chest": store.Stacks(chest)}
		if side != "" && w.Machine != nil {
			if m, err := w.Machine(body.Structure, machineReq{Action: "peek"}); err == nil {
				out["machine"] = m
			}
		}
		return reply(protocol.StatusOK, encodeJSON(out))

	case protocol.OpFreight:
		var body freightReq
		if !decodeStrict(req.Data, &body) || body.Qty > 1000 || body.Qty < -1000 {
			return reply(protocol.StatusMalformed, nil)
		}
		if w.Freight == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		out, err := w.Freight(body)
		if err != nil {
			return refuseErr(err)
		}
		return reply(protocol.StatusOK, encodeJSON(out))

	case protocol.OpFactionStore:
		var body storeReq
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		if w.FactionStore == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		out, err := w.FactionStore(body)
		if err != nil {
			return refuseErr(err)
		}
		return reply(protocol.StatusOK, encodeJSON(out))

	case protocol.OpPickUp:
		var body struct {
			Structure uint32 `json:"structure"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		st, ok := w.findStructure(body.Structure)
		if !ok || w.PickUp == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		if st.Hold {
			return refuse("wrong_station") // a vehicle is not picked up
		}
		if !inRangeAt(w, st.Pos, structureAimHeight) {
			return refuse("out_of_range")
		}
		if !st.Mine {
			return refuse("not_yours")
		}
		if w.Busy != nil && w.Busy() {
			return refuse("busy")
		}
		// Phase 24: a demolish (a site or a dock) returns nothing, so what
		// a site holds and the bag's room do not matter.
		if !st.Item.Demolish {
			if !st.Empty {
				return refuse("not_empty")
			}
			if err := sim.Fits(w.Player.Inventory, st.Item.ID, 1, w.Reg); err != nil {
				return refuseErr(err)
			}
		}
		if why := w.PickUp(body.Structure); why != "" {
			return refuse(why)
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{"seconds": pickUpSecondsFor(st.Item)}))

	case protocol.OpDeliver:
		// Phase 24: bag -> a building site's bill. Status 5 for an id that
		// is not a site; then out_of_range, not_yours (owner or the owner
		// online in your party), bad_qty, not_wanted, not_owned.
		var body struct {
			Structure uint32 `json:"structure"`
			Item      string `json:"item"`
			Qty       int    `json:"qty"`
			Grade     int    `json:"grade"` // Phase 33: that grade only (0 = lowest first)
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		st, ok := w.findStructure(body.Structure)
		if !ok || w.Deliver == nil || st.Item.Site == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		if !inRangeAt(w, st.Pos, structureAimHeight) {
			return refuse("out_of_range")
		}
		if !st.Mine && !st.Party {
			return refuse("not_yours")
		}
		if body.Qty < 0 || body.Qty > 1000 {
			return refuse(sim.ReasonBadQty)
		}
		pick := sim.ParsePick("", body.Grade)
		res, err := w.Deliver(body.Structure, body.Item, body.Qty, func(item string, n int) ([]store.Stack, error) {
			n = min(n, sim.CountPick(w.Player, item, pick))
			if n <= 0 {
				return nil, sim.RefusalError{Reason: sim.ReasonNotOwned}
			}
			return sim.TakeStacksPick(w.Player, item, n, pick)
		})
		if errors.Is(err, errStructureGone) {
			return reply(protocol.StatusNotFound, nil)
		}
		if err != nil {
			return refuseErr(err)
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"bill": res.Bill, "pct": res.Pct, "inventory": w.Player.Inventory,
		}))

	case protocol.OpLoot:
		var body lootRequest
		if !decodeStrict(req.Data, &body) || body.Target == 0 || !body.valid() {
			return reply(protocol.StatusMalformed, nil)
		}
		if w.Loot == nil {
			return reply(protocol.StatusNotFound, nil)
		}
		if w.Busy != nil && w.Busy() {
			return refuse("busy")
		}
		items := map[string]int{}
		count, contents, reason := w.Loot(body, items)
		if reason != "" {
			return refuse(reason)
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{"inventory": w.Player.Inventory, "equipped": w.Player.Equipped,
			"target": body.Target, "contents": contents, "remaining": len(contents) > 0, "items": items, "collected": count}))

	case protocol.OpDrop:
		// Phase 29: an instance (uid) or qty of a stackable leaves the bag
		// and lands on the ground 2 m ahead as loot, carried whole.
		var body struct {
			Item  string `json:"item"`
			UID   int64  `json:"uid"`
			Qty   int    `json:"qty"`
			Grade int    `json:"grade"` // Phase 33: that grade only (0 = lowest first)
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		if w.Drop == nil {
			return refuse("refused")
		}
		var taken []store.Stack
		if body.UID != 0 {
			st, err := sim.TakeUID(w.Player, body.UID)
			if err != nil {
				return refuseErr(err)
			}
			taken = []store.Stack{st}
		} else {
			var err error
			if taken, err = sim.TakeStacksPick(w.Player, body.Item, body.Qty, sim.ParsePick("", body.Grade)); err != nil {
				return refuseErr(err)
			}
		}
		drops := []uint32{}
		for _, st := range taken {
			drops = append(drops, w.Drop(st))
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{
			"inventory": w.Player.Inventory, "equipped": w.Player.Equipped, "drops": drops,
		}))

	case protocol.OpMachine:
		return machineCmd(w, req.Data, reply, refuse, refuseErr)

	case protocol.OpGatherCancel:
		var body struct{}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		if w.CancelGather == nil || !w.CancelGather() {
			return refuse("not_gathering")
		}
		return reply(protocol.StatusOK, encodeJSON(map[string]any{}))

	default:
		return reply(protocol.StatusUnknownOpcode, nil)
	}
}

// toolSatisfies reports whether the worn tool is `want` or supersedes it
// (GDD "Nodes": a drill mk2 stands in for a drill).
func toolSatisfies(reg *defs.Registry, worn, want string) bool {
	for i := 0; worn != "" && i < 8; i++ {
		if worn == want {
			return true
		}
		worn = reg.Items[worn].Supersedes
	}
	return false
}

// decodeStrict unmarshals data into v, rejecting unknown fields and
// trailing garbage — a syntactically-valid-but-wrong-shape body is
// malformed just as much as broken JSON.
func decodeStrict(data []byte, v any) bool {
	dec := json.NewDecoder(bytes.NewReader(data))
	dec.DisallowUnknownFields()
	if err := dec.Decode(v); err != nil {
		return false
	}
	return !dec.More()
}

// encodeJSON marshals v; a marshal failure here would be a bug in a
// hand-built map literal above, not a runtime condition, so it panics
// rather than threading an error return through every reply.
func encodeJSON(v any) []byte {
	b, err := json.Marshal(v)
	if err != nil {
		panic("server: cmd result failed to marshal: " + err.Error())
	}
	return b
}

// stockDaily is the stock row's daily cap for item in skin (0 = none).
func stockDaily(npc defs.NPC, item, skin string) int {
	for _, st := range npc.Stock {
		if st.Item == item && st.Skin == skin {
			return st.Daily
		}
	}
	return 0
}

// movedKg is what a chest_put of item (or instance uid) × qty from the bag
// weighs.
func movedKg(w cmdWorld, item string, uid int64, qty int) float64 {
	if uid != 0 {
		if st, ok := sim.FindUID(w.Player, uid); ok {
			return w.Reg.Items[st.Item].Weight
		}
		return 0
	}
	return w.Reg.Items[item].Weight * float64(qty)
}
