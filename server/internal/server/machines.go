// Production machines (Phase 33, docs/GDD.md "Machines"): a smelter,
// fabricator, assembler or chem plant is a placed structure (structures.go)
// with an input buffer, an output buffer and a queue of up to 20 jobs. Jobs
// run unattended and while everyone is offline: a unit's end is a wall-clock
// timestamp, so the 1 s machine step — and the first step after a boot —
// lands every unit whose time has come, chaining the next unit from the end
// of the last. The state rides the structure row (store.Structure.Machine,
// migration 010), so a queue survives a restart.
//
// Crafter credit: a job carries the queuing character's name (the maker of
// a unique output), skill level (quality and channel speed, frozen at queue
// time) and token. XP is owed to that token per landed unit and paid when
// that character next opens or works the machine (any machine cmd, or a
// buffer move) — "XP on collection", so an offline crafter's level never
// changes behind the store's back. Picking the machine up is the last touch
// there can be, so it pays everyone still owed (settlePickUp).
//
// Hauling: one linked container feeds the input side (a unit pulls exactly
// what it still needs, by the job's grade pick) and one takes the output
// (every landed unit is pushed). A container is a chest placed by the same
// owner, or the owner's vehicle hold, within machineLinkReach of the
// machine; a hold that has driven off is skipped until it is back.
//
// ponytail: no power grid (a machine runs for free), no conveyors and one
// link per side, no craft_extra bonus unit on a machine, a held unit
// cancelled into a full input buffer overfills it rather than refusing.
package server

import (
	"context"
	"encoding/json"
	"errors"
	"log"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const (
	// machineQueueMax is the job queue's depth.
	machineQueueMax = 20
	// machineSlots is each buffer's size in stacks (no weight limit).
	machineSlots = 20
	// machineLinkReach is how far a linked chest or parked hold may stand
	// from the machine (centre to centre).
	machineLinkReach = 6.0
	// machineStepTicks is the machine step's period: 1 s at 20 Hz.
	machineStepTicks = 20
	// machineCatchUpMax bounds one step's landed units, so a machine left
	// alone for a month cannot stall a tick.
	machineCatchUpMax = 500
)

// machineJob is one queued job.
type machineJob struct {
	Recipe string `json:"recipe"`
	Qty    int    `json:"qty"`
	Done   int    `json:"done"`
	Pick   string `json:"pick,omitempty"`
	Level  int    `json:"level"`
	Maker  string `json:"maker"`
	Token  string `json:"token"`
	UnitMs int64  `json:"unit_ms"`
}

// machineState is a machine's whole state (structureState.Machine).
type machineState struct {
	In   store.Stacks `json:"in"`
	Out  store.Stacks `json:"out"`
	Jobs []machineJob `json:"jobs"`
	// StartMs is when the running unit started (0 = no unit running); Held
	// is what it took from In (its grades make the output's).
	StartMs int64        `json:"start_ms,omitempty"`
	Held    store.Stacks `json:"held,omitempty"`
	// LinkIn / LinkOut are the linked containers' keys: a chest's store row
	// id, or a hold's cargo key.
	LinkIn  string `json:"link_in,omitempty"`
	LinkOut string `json:"link_out,omitempty"`
	// Stalled is why the head job waits: missing_materials, output_full.
	Stalled string `json:"stalled,omitempty"`
	// XPOwed is token -> skill -> XP landed units have earned.
	XPOwed map[string]map[string]int64 `json:"xp_owed,omitempty"`
}

// empty reports whether nothing would be lost picking the machine up.
func (m *machineState) empty() bool {
	return m == nil || (len(m.In) == 0 && len(m.Out) == 0 && len(m.Jobs) == 0 && len(m.Held) == 0)
}

// machineReq is one OpMachine request (PROTOCOL `machine`).
type machineReq struct {
	Action string `json:"action"` // peek | queue | cancel | link
	Recipe string `json:"recipe,omitempty"`
	Qty    int    `json:"qty,omitempty"`
	Pick   string `json:"pick,omitempty"`  // queue: "low" (default) | "high"
	Index  int    `json:"index,omitempty"` // cancel: the job's place in the queue
	Side   string `json:"side,omitempty"`  // link: "in" | "out"
	Target uint32 `json:"target,omitempty"`
}

// machineJobView is a job as the panel shows it.
type machineJobView struct {
	Recipe string `json:"recipe"`
	Qty    int    `json:"qty"`
	Done   int    `json:"done"`
	Maker  string `json:"maker"`
	Level  int    `json:"level"`
	Pick   string `json:"pick,omitempty"`
}

// machineView is the cmd_result body of every machine request.
type machineView struct {
	Structure uint32           `json:"structure"`
	Item      string           `json:"item"`
	Jobs      []machineJobView `json:"jobs"`
	In        store.Stacks     `json:"in"`
	Out       store.Stacks     `json:"out"`
	// Running unit: ms since it started and its whole length (0, 0 idle).
	ElapsedMs int64  `json:"elapsed_ms"`
	UnitMs    int64  `json:"unit_ms"`
	Stalled   string `json:"stalled,omitempty"`
	// LinkIn / LinkOut are the linked containers' entity ids (0 = none, or
	// out of reach right now).
	LinkIn  uint32 `json:"link_in"`
	LinkOut uint32 `json:"link_out"`
	// Paid is the XP this request paid the requester, by skill.
	Paid map[string]int64 `json:"paid,omitempty"`
}

func nowMs() int64 { return time.Now().UnixMilli() }

// machineOf is e's machine state, nil when e is no machine.
func (s *Server) machineOf(e *sim.Ent) *machineState {
	st := structureOf(e)
	if st == nil || s.reg.Items[e.Def].Machine == nil {
		return nil
	}
	if st.Machine == nil {
		st.Machine = &machineState{}
	}
	return st.Machine
}

// machineCmd is OpMachine's rule (cmd.go): decode, then the world does the
// rest under its lock.
func machineCmd(w cmdWorld, data []byte, reply func(uint8, []byte) protocol.CmdResult,
	refuse func(string) protocol.CmdResult, refuseErr func(error) protocol.CmdResult) protocol.CmdResult {
	var body struct {
		Structure uint32 `json:"structure"`
		machineReq
	}
	if !decodeStrict(data, &body) {
		return reply(protocol.StatusMalformed, nil)
	}
	switch body.Action {
	case "peek", "queue", "cancel", "link":
	default:
		return reply(protocol.StatusMalformed, nil)
	}
	st, ok := w.findStructure(body.Structure)
	if !ok || w.Machine == nil || st.Item.Machine == nil {
		return reply(protocol.StatusNotFound, nil)
	}
	if !inRangeAt(w, st.Pos, structureAimHeight) {
		return refuse("out_of_range")
	}
	if !st.Mine && !st.Party {
		return refuse("not_yours")
	}
	if body.Action == "queue" {
		r, known := w.Reg.Recipes[body.Recipe]
		if !known {
			return refuse(sim.ReasonUnknownRecipe)
		}
		if !st.Item.Machine.ServesRecipe(r) {
			return refuse("wrong_station")
		}
		if body.Qty < 1 || body.Qty > 100 {
			return refuse(sim.ReasonBadQty)
		}
		if skillLevel(w.Player, r.Skill) < r.Level {
			return refuse(sim.ReasonLocked)
		}
		if body.Pick != "" && body.Pick != "low" && body.Pick != "high" {
			return reply(protocol.StatusMalformed, nil)
		}
	}
	if body.Action == "link" && body.Side != "in" && body.Side != "out" {
		return reply(protocol.StatusMalformed, nil)
	}
	v, err := w.Machine(body.Structure, body.machineReq)
	if errors.Is(err, errStructureGone) {
		return reply(protocol.StatusNotFound, nil)
	}
	if err != nil {
		return refuseErr(err)
	}
	return reply(protocol.StatusOK, encodeJSON(v))
}

// machineRequest runs req on machine id for c — cmdWorld.Machine. The cmd
// already checked reach, access and the recipe; this re-reads the world
// under s.mu. Called with s.mu NOT held (the cmd path holds c's identity:
// p is that player row).
func (s *Server) machineRequest(c *client, p *store.Player, id uint32, req machineReq) (machineView, error) {
	s.mu.Lock()
	e := s.world.Ents[id]
	m := s.machineOf(e)
	if m == nil {
		s.mu.Unlock()
		return machineView{}, errStructureGone
	}
	st := structureOf(e)
	keys := []string{st.Key}
	now := nowMs()
	keys = append(keys, s.stepMachineLocked(e, m, now)...)
	var err error
	switch req.Action {
	case "queue":
		if len(m.Jobs) >= machineQueueMax {
			err = sim.RefusalError{Reason: "queue_full"}
			break
		}
		r := s.reg.Recipes[req.Recipe]
		unit := int64(craftDuration(s.reg, p, r) * 1000)
		m.Jobs = append(m.Jobs, machineJob{Recipe: r.ID, Qty: req.Qty, Pick: req.Pick,
			Level: skillLevel(p, r.Skill), Maker: p.Name, Token: c.ownerKey(), UnitMs: max(unit, 1)})
		keys = append(keys, s.stepMachineLocked(e, m, now)...)
	case "cancel":
		if req.Index < 0 || req.Index >= len(m.Jobs) {
			err = sim.RefusalError{Reason: "no_job"}
			break
		}
		if req.Index == 0 && m.StartMs != 0 {
			m.In = append(m.In, m.Held...) // the running unit's inputs go back to the buffer
			m.In = mergeStacks(s.reg, m.In)
			m.Held, m.StartMs = nil, 0
		}
		m.Jobs = slices.Delete(m.Jobs, req.Index, req.Index+1)
		m.Stalled = ""
		keys = append(keys, s.stepMachineLocked(e, m, now)...)
	case "link":
		key := ""
		if req.Target != 0 {
			var why string
			if key, why = s.linkTargetLocked(c, e, req.Target); why != "" {
				err = sim.RefusalError{Reason: why}
				break
			}
		}
		if req.Side == "in" {
			m.LinkIn = key
		} else {
			m.LinkOut = key
		}
		keys = append(keys, s.stepMachineLocked(e, m, now)...)
	}
	var v machineView
	if err == nil {
		v = s.machineViewLocked(e, m, now)
		v.Paid = s.payMachineXPLocked(c, m)
	}
	s.mu.Unlock()
	s.persistKeys(keys)
	return v, err
}

// payMachineXPLocked pays c what landed units of c's jobs earned. Under s.mu.
func (s *Server) payMachineXPLocked(c *client, m *machineState) map[string]int64 {
	owed := m.XPOwed[c.ownerKey()]
	if len(owed) == 0 {
		return nil
	}
	select {
	case <-c.done:
		return nil // disconnecting: the final save may be past taking awards
	default:
	}
	delete(m.XPOwed, c.ownerKey())
	for skill, xp := range owed {
		c.awardLocked(skill, xp)
	}
	return owed
}

// storePickUp makes durable what the machine of c's finished pick-up owes,
// then lands the pick-up: the machine leaves the world only once its row holds
// the debt (issue #163). If the store refuses, the machine stays and the
// player is told to try again. Called with no lock held, off the tick.
func (s *Server) storePickUp(c *client, id uint32, key string) {
	row, err := s.persistStructure(key)
	s.mu.Lock()
	if k := &c.pickup; k.structure != id || !k.pending {
		s.mu.Unlock()
		return // cancelled meanwhile
	}
	if err != nil {
		s.endPickUp(c, sim.ReasonNoUID, nil)
		s.mu.Unlock()
		return
	}
	c.pickup.stored = row.Machine
	s.mu.Unlock()
	s.drainPickUps([]*client{c})
}

// settlePickUp pays every queuer what picked-up machine key still owed them
// and deletes its row (issue #163), trying until the store does it or the
// server closes; CloseAll then tries once more, and past that the row still
// holds the debt for the next boot. Called with no lock held.
func (s *Server) settlePickUp(key string, by *client) {
	if s.mesh != nil {
		s.meshSettle(key, by)
		return
	}
	for !s.payPickUp(key, by) && !s.isClosing() {
		time.Sleep(storeTimeout)
	}
}

func (s *Server) isClosing() bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.closing
}

// payPickUp is one try at settlePickUp; false when the debt is not paid. A
// queuer's open sessions are paid in memory as well, every one of them,
// because each save replaces the whole row; their saves wait from before the
// commit until the sheet has the XP, so none can write a sheet from before it.
//
// A commit whose answer was lost may have landed, so then neither the saves
// nor a join may go on until the store has said which. If the server closes
// first, those sessions are not saved again: their sheets could erase XP.
//
// by (nil for none) picked it up: their bag, now with the item, is written in
// the same transaction (issue #258).
func (s *Server) payPickUp(key string, by *client) bool {
	type paid struct {
		c       *client
		results []xpResult
	}
	var told []paid
	ok := func() bool {
		s.sessionMu.Lock()
		defer s.sessionMu.Unlock()
		s.mu.Lock()
		debt := s.settling[key]
		open := map[*client]map[string]int64{}
		for c := range s.seated {
			if owed := debt[c.ownerKey()]; len(owed) > 0 {
				open[c] = owed
			}
		}
		s.mu.Unlock()
		if debt == nil {
			return true
		}
		for c := range open { // everything else holds one saveMu at a time
			c.ident.saveMu.Lock()
			defer c.ident.saveMu.Unlock()
		}
		err := s.deletePaying(key, debt, by)
		for unknown := errors.Is(err, store.ErrCommitUnknown); unknown && err != nil; {
			time.Sleep(time.Second)
			last := s.isClosing()
			if err = s.deletePaying(key, debt, by); err != nil && last {
				for c := range open {
					c.ident.discarded = true
				}
				log.Printf("machines: settling %s: closing with the payment unconfirmed, %d session(s) not saved", key, len(open))
			}
			if last {
				break
			}
		}
		if err != nil {
			return false
		}
		s.mu.Lock()
		delete(s.settling, key)
		s.mu.Unlock()
		for c, owed := range open {
			told = append(told, paid{c, c.creditXP(func() map[string]int64 { return owed })})
		}
		return true
	}()
	for _, p := range told {
		s.announceXP(p.c, p.results)
	}
	return ok
}

// deletePaying is payPickUp's store call. structWriteMu waits out a write of
// the machine's row still in flight, and is let go before any sheet is
// touched: a command holds its identity while it waits to write a structure.
func (s *Server) deletePaying(key string, debt map[string]map[string]int64, by *client) error {
	if s.store == nil {
		return nil
	}
	var row *rowCopy
	if by != nil {
		row = by.ident.copyRow()
	}
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	bag, done := row.begin()
	defer done()
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	err := s.store.DeleteStructurePaying(ctx, key, debt, bag)
	if err == nil {
		row.wrote()
	} else {
		log.Printf("machines: settling %s: %v", key, err)
	}
	return err
}

// machineViewLocked is m as the panel shows it. Under s.mu.
func (s *Server) machineViewLocked(e *sim.Ent, m *machineState, now int64) machineView {
	v := machineView{Structure: e.ID, Item: e.Def, Jobs: []machineJobView{},
		In: append([]store.Stack{}, m.In...), Out: append([]store.Stack{}, m.Out...), Stalled: m.Stalled}
	for _, j := range m.Jobs {
		v.Jobs = append(v.Jobs, machineJobView{Recipe: j.Recipe, Qty: j.Qty, Done: j.Done, Maker: j.Maker, Level: j.Level, Pick: j.Pick})
	}
	if m.StartMs != 0 && len(m.Jobs) > 0 {
		v.UnitMs = m.Jobs[0].UnitMs
		v.ElapsedMs = min(max(0, now-m.StartMs), v.UnitMs)
	}
	if id, _, ok := s.linkedLocked(e, m.LinkIn); ok {
		v.LinkIn = id
	}
	if id, _, ok := s.linkedLocked(e, m.LinkOut); ok {
		v.LinkOut = id
	}
	return v
}

// linkTargetLocked resolves a link target for c: a chest c placed, or c's
// own vehicle hold, within reach of the machine. Returns its key or the
// refusal. Under s.mu.
func (s *Server) linkTargetLocked(c *client, machine *sim.Ent, target uint32) (string, string) {
	t := s.world.Ents[target]
	if t == nil {
		return "", "no_target"
	}
	if sim.Vec(t.Pos).Sub(sim.Vec(machine.Pos)).Len() > machineLinkReach {
		return "", "out_of_range"
	}
	if st := structureOf(t); st != nil {
		it := s.reg.Items[t.Def]
		if st.Bag || it.Station != "" || it.Site != nil || it.Machine != nil {
			return "", "wrong_station" // only a chest is a container
		}
		if st.Owner != structureOf(machine).Owner {
			return "", "not_yours"
		}
		return st.Key, ""
	}
	owner, ok := ownedVehicle(t)
	if !ok {
		return "", "wrong_station"
	}
	if owner != c.ownerKey() {
		return "", "not_yours"
	}
	item := s.vehicleItemOf(t)
	if s.reg.Items[item].Cargo <= 0 {
		return "", "wrong_station"
	}
	return cargoKey(owner, item), ""
}

// linkedLocked finds a linked container by key: its entity id and its
// contents (a pointer the caller may replace), false when it is gone or
// out of reach. Under s.mu.
func (s *Server) linkedLocked(machine *sim.Ent, key string) (uint32, *[]store.Stack, bool) {
	if key == "" {
		return 0, nil, false
	}
	near := func(e *sim.Ent) bool { return sim.Vec(e.Pos).Sub(sim.Vec(machine.Pos)).Len() <= machineLinkReach }
	if h := s.cargo[key]; h != nil || len(key) > 6 && key[:6] == "cargo:" {
		for _, e := range s.world.Ents {
			if owner, ok := ownedVehicle(e); ok && cargoKey(owner, s.vehicleItemOf(e)) == key {
				if !near(e) || !s.holdOpenLocked(owner) {
					return 0, nil, false
				}
				if h == nil {
					h = &cargoHold{Key: key, Owner: owner, Item: s.vehicleItemOf(e)}
					if s.cargo == nil {
						s.cargo = map[string]*cargoHold{}
					}
					s.cargo[key] = h
				}
				return e.ID, &h.Stacks, true
			}
		}
		return 0, nil, false
	}
	for _, e := range s.world.Ents {
		if st := structureOf(e); st != nil && st.Key == key && !st.Bag {
			if !near(e) {
				return 0, nil, false
			}
			return e.ID, &st.Stacks, true
		}
	}
	return 0, nil, false
}

// stepMachinesLocked runs every machine to now; the keys returned are the
// rows that changed (machines and linked containers). Under s.mu.
func (s *Server) stepMachinesLocked() []string {
	now := nowMs()
	var keys []string
	for _, e := range s.world.Ents {
		if m := s.machineOf(e); m != nil && (len(m.Jobs) > 0 || m.StartMs != 0) {
			keys = append(keys, s.stepMachineLocked(e, m, now)...)
		}
	}
	return keys
}

// stepMachineLocked lands every unit of m whose end is at or before now,
// starting the next from the end of the last when its inputs are there (a
// unit that had to wait for inputs starts now). Returns the changed rows'
// keys. Under s.mu.
func (s *Server) stepMachineLocked(e *sim.Ent, m *machineState, now int64) []string {
	st := structureOf(e)
	var keys []string
	changed := false
	touch := func(k string) {
		if k != "" && !slices.Contains(keys, k) {
			keys = append(keys, k)
		}
	}
	// moved marks both ends of a haul: the container k and the machine, even
	// when the stall reason stays the same (issue #162).
	moved := func(k string) {
		if k != "" {
			touch(k)
			changed = true
		}
	}
	reg := withSlots(s.reg, machineSlots)
	var chain int64 // the last landed unit's end, where the next one starts
	for range machineCatchUpMax {
		if len(m.Jobs) == 0 {
			if m.StartMs != 0 || m.Stalled != "" {
				m.StartMs, m.Stalled, changed = 0, "", true
			}
			break
		}
		j := &m.Jobs[0]
		r, ok := s.reg.Recipes[j.Recipe]
		if !ok || j.Done >= j.Qty {
			m.Jobs = m.Jobs[1:] // a recipe gone from the data, or finished
			changed = true
			continue
		}
		pick := sim.ParsePick(j.Pick, 0)
		if m.StartMs == 0 {
			moved(s.machinePullLocked(e, m, r, pick, reg))
			box := store.Player{Inventory: m.In}
			taken, err := sim.TakeUnitPick(&box, r, pick)
			if err != nil {
				if m.Stalled != sim.ReasonMissingMaterials {
					m.Stalled, changed = sim.ReasonMissingMaterials, true
				}
				break
			}
			m.In, m.Held = box.Inventory, taken
			m.StartMs = now
			if chain != 0 {
				m.StartMs = chain
			}
			m.Stalled, changed = "", true
		}
		end := m.StartMs + j.UnitMs
		if now < end {
			break
		}
		// Land the unit: quality and grade from the queuer's frozen level
		// and the held inputs' grades (the hand craft's own formulas).
		box := store.Player{Inventory: m.Out}
		grade := sim.OutputGrade(s.reg, m.Held)
		quality := sim.GradedQuality(j.Level, sim.MeanGrade(s.reg, m.Held))
		if _, err := sim.LandUnitGraded(&box, r, 0, reg, j.Maker, quality, grade); err != nil {
			moved(s.machinePushLocked(e, m))
			box = store.Player{Inventory: m.Out}
			if _, err := sim.LandUnitGraded(&box, r, 0, reg, j.Maker, quality, grade); err != nil {
				if m.Stalled != "output_full" {
					m.Stalled, changed = "output_full", true
				}
				break
			}
		}
		m.Out, m.Held, m.StartMs, m.Stalled = box.Inventory, nil, 0, ""
		chain = end
		if j.Token != "" && r.XP > 0 {
			if m.XPOwed == nil {
				m.XPOwed = map[string]map[string]int64{}
			}
			if m.XPOwed[j.Token] == nil {
				m.XPOwed[j.Token] = map[string]int64{}
			}
			m.XPOwed[j.Token][r.Skill] += r.XP
		}
		j.Done++
		if j.Done >= j.Qty {
			m.Jobs = m.Jobs[1:]
		}
		changed = true
		moved(s.machinePushLocked(e, m))
	}
	if changed {
		touch(st.Key)
	}
	return keys
}

// machinePullLocked moves what one unit of r still lacks from the linked
// input container into m.In, by pick. Returns the container's key when
// anything moved. Under s.mu.
func (s *Server) machinePullLocked(e *sim.Ent, m *machineState, r defs.Recipe, pick sim.Pick, reg *defs.Registry) string {
	_, src, ok := s.linkedLocked(e, m.LinkIn)
	if !ok {
		return ""
	}
	from := store.Player{Inventory: *src}
	to := store.Player{Inventory: m.In}
	moved := false
	for _, in := range r.Inputs {
		need := in.Qty - sim.CountPick(&to, in.Item, pick)
		if need <= 0 {
			continue
		}
		n := min(need, sim.CountPick(&from, in.Item, pick))
		if n <= 0 {
			continue
		}
		if sim.TransferPick(&from, &to, in.Item, 0, n, pick, reg) == nil {
			moved = true
		}
	}
	if !moved {
		return ""
	}
	*src, m.In = from.Inventory, to.Inventory
	return m.LinkIn
}

// machinePushLocked moves m.Out into the linked output container, stack by
// stack, as far as it takes them (a chest's slots, a hold's kg). Returns
// the container's key when anything moved. Under s.mu.
func (s *Server) machinePushLocked(e *sim.Ent, m *machineState) string {
	_, dst, ok := s.linkedLocked(e, m.LinkOut)
	if !ok || len(m.Out) == 0 {
		return ""
	}
	cap := -1.0 // a hold's room in kg; -1 = a chest (slots only)
	if h := s.cargo[m.LinkOut]; h != nil {
		cap = s.reg.Items[h.Item].Cargo - sim.StacksKg(s.reg, *dst)
	}
	to := store.Player{Inventory: *dst}
	var left []store.Stack
	moved := false
	for _, st := range m.Out {
		kg := s.reg.Items[st.Item].Weight * float64(max(st.Qty, 1))
		if cap >= 0 && kg > cap+1e-9 {
			left = append(left, st)
			continue
		}
		if sim.AddStack(&to, st, s.reg) != nil {
			left = append(left, st)
			continue
		}
		if cap >= 0 {
			cap -= kg
		}
		moved = true
	}
	if !moved {
		return ""
	}
	*dst, m.Out = to.Inventory, left
	return m.LinkOut
}

// mergeStacks folds stackables of one item and grade together (a held unit
// returned to the input buffer).
func mergeStacks(reg *defs.Registry, stacks []store.Stack) []store.Stack {
	box := store.Player{}
	for _, st := range stacks {
		if err := sim.AddStack(&box, st, withSlots(reg, len(stacks)+1)); err != nil {
			box.Inventory = append(box.Inventory, st)
		}
	}
	return box.Inventory
}

// encodeMachine is m's store column text ("" for none).
func encodeMachine(m *machineState) string {
	if m == nil {
		return ""
	}
	b, err := json.Marshal(m)
	if err != nil {
		log.Printf("machines: encoding: %v", err)
		return ""
	}
	return string(b)
}

// decodeMachine reads the store column back, migrating its stacks.
func (s *Server) decodeMachine(raw string) (*machineState, error) {
	m := &machineState{}
	if raw == "" {
		return m, nil
	}
	if err := json.Unmarshal([]byte(raw), m); err != nil {
		return nil, err
	}
	for _, list := range []*store.Stacks{&m.In, &m.Out, &m.Held} {
		box := store.Player{Inventory: *list}
		if err := sim.Normalize(&box, s.reg); err != nil {
			return nil, err
		}
		*list = box.Inventory
	}
	return m, nil
}
