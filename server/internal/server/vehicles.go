// Vehicles are things in the world (docs/VEHICLES.md, GDD "Vehicles"): each has
// a record of its own that names its owner and has its hold, and it stands
// where it was left, whoever is online. Nothing here asks what kind it is; that
// is a row of vehicles.json.
//
// seats.go is getting in and out, parking.go where one is put down.
package server

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"log"
	"math"
	"slices"
	"strings"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const (
	vehicleSave  = 30 * time.Second   // how often one that moves or is sat in is saved
	vehicleRetry = 5 * time.Second    // a removal that was not written is tried again
	vehicleAlone = 10 * time.Second   // empty in open space: saved as away
	vehicleAway  = 24 * time.Hour     // away: towed
	vehicleIdle  = 7 * 24 * time.Hour // nobody sat in it or opened it: towed
	loanStay     = 10 * time.Minute   // one drawn on the frontier, empty and out of sight: removed
	loanFull     = time.Hour          // and with something in its hold
	loanerStay   = time.Minute        // a loaner off its pad and empty: removed; and until the next one stands there
)

// Why a dock does not make another one.
const reasonTooMany = "too_many"

// publicRover is the vehicle that stands at the spawn for everybody.
const publicRover = "vehicle.rover"

// vehicle is one vehicle: its record, and its body while it is in the world.
// Under s.mu.
type vehicle struct {
	// The row. Pos and Quat are the last saved ones while it has a body.
	store.Vehicle
	ent *sim.Ent // nil while away or towed

	// public is nobody's for good and has no row: the rover at the spawn, and
	// the loaner at the station.
	public bool
	// temp goes when it has been empty and off a pad for a minute, and has no
	// row: a loaner, or what a guest without a token left behind.
	temp bool
	// rail is the kind of one that flies by itself and is nobody's to fly:
	// sim.PublicFerry or PublicFreight.
	rail string
	// session: its owner has no row either, a guest without a token.
	session bool

	stored bool // it has a row
	gone   bool // out of the world for good; the row goes with the next write
	dirty  bool // changed since the last write
	handed bool // its crossing is being decided: not written here
	saved  time.Time
	empty  time.Time // since when nobody is aboard; zero while somebody is
	// seen is where it was a second ago, propped that it has not moved from
	// there though it is not grounded (atRest).
	seen    sim.Vec
	propped bool
	rest    resting // whether it needs a step at all (rest.go)
	notes   []store.Note

	// breaker is who breaks into it now, and howling until when its alarm goes on
	// after they stopped; zero when it does not (locks.go).
	breaker *client
	howling time.Time
	alarmed time.Time // when the last attempt ended
	lift    *pad      // the one it is on, while that moves (hangar.go)
	// crew is a copy of everybody's row who arrived in it, until the first
	// save, which is one for all (mesh.go). Under structWriteMu.
	crew []*rowCopy

	convoy  *convoy // a faction's truck or escort on its way (convoy.go)
	shown   load    // the cases in its hold that those who see it know of (load.go)
	fromWar bool    // its hold was filled by the war, whose row was not written since
}

func (v *vehicle) def(reg *defs.Registry) *defs.Vehicle { return reg.Vehicles[v.Def] }

func (v *vehicle) bank() *sim.SeatBank { return v.ent.Data.(sim.Seater).Bank() }

// held is whether its crossing is being decided: nobody gets in or out, and
// nothing goes into the hold.
func (v *vehicle) held() bool { return v.ent != nil && heldShip(v.ent) }

// atRest is standing on something: the ground, a deck, or another hull, which
// the simulation does not call grounded.
func (v *vehicle) atRest() bool {
	return v.ent != nil && (v.ent.Flags&protocol.FlagGrounded != 0 || v.propped) && sim.Vec(v.ent.Vel).Len() < 0.5
}

// parked is whether entity id is a vehicle at rest with nobody at its controls.
// One that is driven gives way to bodies, as its driver's game predicts.
func (s *Server) parked(id uint32) bool {
	v := s.vehicleOf(s.world.Ents[id])
	return v != nil && v.bank().Seats[1] == 0 && v.atRest()
}

// look is once a second: has it moved since the last time?
func (v *vehicle) look() {
	if v.ent == nil {
		v.propped = false
		return
	}
	v.propped = v.ent.Flags&protocol.FlagSpace == 0 && sim.Vec(v.ent.Vel).Len() < 0.5 && sim.Vec(v.ent.Pos).Sub(v.seen).Len() < 0.3
	v.seen = sim.Vec(v.ent.Pos)
}

// vehicleOf is the record of a body, nil for anything that is no vehicle.
func (s *Server) vehicleOf(e *sim.Ent) *vehicle {
	if e == nil {
		return nil
	}
	if b, ok := e.Data.(sim.Seater); ok {
		return s.vehicles[b.Bank().ID]
	}
	return nil
}

func (s *Server) addVehicle(v *vehicle) *vehicle {
	if s.vehicles == nil {
		s.vehicles = map[string]*vehicle{}
	}
	s.vehicles[v.ID] = v
	if s.ferryOf(v) != nil { // stood here, or come over the border with its riders
		v.rail = sim.PublicFerry
	}
	return v
}

// newVehicle makes one that stands nowhere yet.
func (s *Server) newVehicle(def *defs.Vehicle) *vehicle {
	return s.addVehicle(&vehicle{Vehicle: newRow(def)})
}

func newRow(def *defs.Vehicle) store.Vehicle {
	now := nowMs()
	return store.Vehicle{ID: store.NewVehicleID(), Def: def.ID, State: store.VehicleTowed,
		Health: def.Health, Locked: true, AutoLock: true, Stacks: store.Stacks{}, MadeMs: now, UsedMs: now}
}

// giveVehicle makes one that is c's.
func (s *Server) giveVehicle(c *client, def *defs.Vehicle) *vehicle {
	v := s.newVehicle(def)
	v.Owner, v.OwnerName, v.session = c.char, c.entity.Name, c.sessionOnly()
	s.vehicleChanged(v)
	return v
}

// sessionOnly is a guest without a token: nothing of theirs has a row.
func (c *client) sessionOnly() bool { return c.ident == nil || c.ident.token == "" }

// ownerKey is what c's buildings and bank are kept under: the token when the
// session has one, else a key for the session. Vehicles name the character
// (c.char) instead, which is public.
func (c *client) ownerKey() string {
	if !c.sessionOnly() {
		return c.ident.token
	}
	return "session:" + c.entity.Name
}

// nowBuilds notes whose c's buildings are, for the hold of a vehicle that one of
// them is linked to. Under s.mu, for whoever comes, by signing in or across.
func (s *Server) nowBuilds(c *client) {
	if s.builders == nil {
		s.builders = map[string]string{}
	}
	s.builders[c.ownerKey()] = c.char
}

// StartVehicles gives a character made just now what SA_START says, towed and at no
// port, so that it stands there when they come.
func (s *Server) StartVehicles(p store.Player) {
	if p.Planet != s.Place() { // another host's place, which finds them when they sign in
		startVehicleRows(s.reg, s.store, p)
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.startVehicles(p.CharacterID, p.Name, false)
}

func (s *Server) startVehicles(char, name string, session bool) {
	for _, id := range s.reg.StartVehicles {
		v := s.newVehicle(s.reg.Vehicles[id])
		v.Owner, v.OwnerName, v.session, v.Port = char, name, session, defs.NoPort
		s.vehicleChanged(v)
	}
}

// ownsMany is whether c may not make another one, wherever the others are.
func (s *Server) ownsMany(c *client) bool {
	n := len(s.rowsElsewhere(c))
	for _, v := range s.vehicles {
		if v.Owner == c.char && !v.gone && !v.Loan {
			n++
		}
	}
	return n >= defs.MaxVehicles
}

// ---- whose it is ----------------------------------------------------------

// together is whether char is c, or in c's party. Under s.mu.
func (s *Server) together(c *client, char string) bool {
	if char == "" || c == nil {
		return false
	}
	if c.char == char {
		return true
	}
	if c.party == nil {
		return false
	}
	return slices.ContainsFunc(c.party.members, func(m *client) bool { return m.char == char }) ||
		slices.ContainsFunc(c.party.roster, func(m mesh.PartyMember) bool { return m.CharacterID == char })
}

func (s *Server) clientOf(char string) *client {
	if char != "" {
		for _, c := range s.clients {
			if c.char == char {
				return c
			}
		}
	}
	return nil
}

// shut is why char may not open v's hold (docs/VEHICLES.md "Who may do what"),
// "" when they may; online or not: a machine works for its owner.
func (s *Server) shut(char string, v *vehicle) string {
	c := s.clientOf(char)
	switch {
	case v.convoy != nil:
		return sim.ReasonLocked
	case v.Owner == "" || v.Owner == char || s.together(c, v.Owner):
		return ""
	case s.locked(v) && !(c != nil && c.seat != 0 && c.seatVehicle == v.ent.ID):
		return sim.ReasonLocked
	case s.safeAt(v.ent.Pos):
		return "not_yours"
	}
	return ""
}

// controls is whether c may take v's controls, and whether that makes it
// theirs. inside: from another of its seats.
func (s *Server) controls(c *client, v *vehicle, inside bool) (ok, theirs bool) {
	switch {
	case v.convoy != nil:
		return false, false
	case v.public || s.together(c, v.Owner):
		return true, false
	case v.Owner == "" || !s.safeAt(v.ent.Pos):
		return true, true
	}
	return inside && !v.atRest(), false // nobody is trapped in it
}

// take makes v c's, and tells whose it was.
func (s *Server) take(c *client, v *vehicle) {
	if v.Owner != "" {
		data := string(encodeJSON(takenNote{v.ID, v.Def, c.entity.Name}))
		if old := s.clientOf(v.Owner); old != nil {
			old.sendTaken(data)
		} else if !v.session {
			v.notes = append(v.notes, store.Note{ID: rand.Text(), CharacterID: v.Owner, JSON: string(encodeJSON(ownerNote{Taken: []byte(data)}))})
		}
		s.tellOwner(v.Owner)
	}
	v.temp, v.AutoLock = false, true // what the old owner had set is not theirs to find
	s.setOwner(v, c.char, c.entity.Name)
	v.session = c.sessionOnly()
	log.Printf("vehicle: %s %s is now %s's", v.Def, v.ID, c.char)
}

// setOwner changes the record and what everybody reads on it.
func (s *Server) setOwner(v *vehicle, char, name string) {
	v.Owner, v.OwnerName = char, name
	if v.ent != nil {
		v.bank().Name = name
		if slices.Contains(s.worldEnts, v.ent) { // else they learn of it with the next tick
			s.broadcast(protocol.EncodeDespawn(protocol.Despawn{EntityID: v.ent.ID}))
			s.broadcast(protocol.EncodeSpawn(protocol.Spawn{EntityID: v.ent.ID, EntityType: uint16(v.ent.Kind), Data: spawnData(v.ent)}))
			for _, f := range s.loadFrames(v.ent) {
				s.broadcast(f)
			}
		}
	}
	s.vehicleChanged(v)
}

// ---- what its owner is told -----------------------------------------------

// takenNote is the event vehicle_taken.
type takenNote struct {
	ID  string `json:"id"`
	Def string `json:"def"`
	By  string `json:"by"`
}

// ownerNote is how it waits for an owner who is not here (store.Note).
type ownerNote struct {
	Taken json.RawMessage `json:"taken,omitempty"`
	Alarm json.RawMessage `json:"alarm,omitempty"`
}

func (c *client) sendTaken(data string) {
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{EntityID: c.id, EventID: protocol.EventVehicleTaken, Data: []byte(data)})})
}

// readNotes tells c what happened to its vehicles while it was away. No lock
// held. A mesh host has them from the inbox (takeGrants).
func (s *Server) readNotes(c *client) {
	if s.store == nil || c.sessionOnly() {
		return
	}
	if s.mesh != nil {
		c.ident.mu.Lock()
		notes := c.ident.mesh.notes
		c.ident.mesh.notes = nil
		c.ident.mu.Unlock()
		s.sendNotes(c, notes)
		return
	}
	notes, err := callStore(c.session, "store.notes", func(ctx context.Context) ([]string, error) { return s.store.Notes(ctx, c.char) })
	if err != nil {
		log.Printf("vehicle: reading what character %s missed: %v", c.char, err)
	}
	s.sendNotes(c, notes)
}

func (s *Server) sendNotes(c *client, notes []string) {
	var alarms []alarmNote
	for _, raw := range notes {
		var n ownerNote
		var a alarmNote
		err := json.Unmarshal([]byte(raw), &n)
		switch {
		case err == nil && len(n.Taken) > 0:
			c.sendTaken(string(n.Taken))
		case err == nil && len(n.Alarm) > 0 && json.Unmarshal(n.Alarm, &a) == nil:
			alarms = append(alarms, a)
		default:
			log.Printf("vehicle: a note to character %s is unreadable: %v", c.char, err)
		}
	}
	s.sendAlarms(c, alarms)
}

// tellOwner sends char the list of their vehicles at the end of the tick.
func (s *Server) tellOwner(char string) {
	if char == "" {
		return
	}
	if s.vehicleNews == nil {
		s.vehicleNews = map[string]bool{}
	}
	s.vehicleNews[char] = true
}

// vehicleRow is one vehicle in the event vehicles.
type vehicleRow struct {
	ID     string      `json:"id"`
	Def    string      `json:"def"`
	Entity uint32      `json:"entity,omitempty"`
	Place  string      `json:"place"`
	State  string      `json:"state"`
	Port   string      `json:"port,omitempty"` // where it is stored
	Kg     float64     `json:"kg,omitempty"`   // in its hold
	Pos    *[3]float64 `json:"pos,omitempty"`
	Locked bool        `json:"locked"`
	Auto   bool        `json:"auto"`
}

// same is ==, but for what Pos points to.
func (r vehicleRow) same(o vehicleRow) bool {
	if (r.Pos == nil) != (o.Pos == nil) || r.Pos != nil && *r.Pos != *o.Pos {
		return false
	}
	r.Pos, o.Pos = nil, nil
	return r == o
}

// newsRow is v, which is in place.
func (s *Server) newsRow(v *store.Vehicle, place string) vehicleRow {
	r := vehicleRow{ID: v.ID, Def: v.Def, Place: place, State: v.State, Kg: math.Round(sim.StacksKg(s.reg, v.Stacks)*10) / 10}
	if def := s.reg.Vehicles[v.Def]; def != nil && def.Lock > 0 {
		r.Locked, r.Auto = v.Locked, v.AutoLock
	}
	if v.State != store.VehicleTowed {
		pos := v.Pos
		r.Pos = &pos
	} else if p := s.reg.PortIn(place, v.Port); p != nil {
		r.Port = p.ID
	}
	return r
}

// rowsElsewhere is c's vehicles in other places as last heard (meshNews), but
// for one that has come here since. Under s.mu.
func (s *Server) rowsElsewhere(c *client) []vehicleRow {
	return slices.DeleteFunc(slices.Clone(c.elsewhere), func(r vehicleRow) bool { return s.vehicles[r.ID] != nil })
}

func (s *Server) sendVehicleNews() {
	for char := range s.vehicleNews {
		c := s.clientOf(char)
		if c != nil && s.mesh != nil && !c.sessionOnly() && !c.elsewhereKnown {
			if !c.newsAsked {
				c.newsAsked = true
				s.lookForNews()
			}
			continue // a list without the ones in other places would say they are lost
		}
		delete(s.vehicleNews, char)
		if c == nil {
			continue
		}
		rows := append([]vehicleRow{}, s.rowsElsewhere(c)...)
		for _, v := range s.vehicles {
			if v.Owner != char || v.gone {
				continue
			}
			r := s.newsRow(&v.Vehicle, s.Place())
			if v.ent != nil {
				r.Entity = v.ent.ID
			}
			rows = append(rows, r)
		}
		slices.SortFunc(rows, func(a, b vehicleRow) int { return strings.Compare(a.ID, b.ID) })
		c.send(msg{data: protocol.EncodeEvent(protocol.Event{EntityID: c.id, EventID: protocol.EventVehicles, Data: encodeJSON(rows)})})
	}
}

// ---- in and out of the world ----------------------------------------------

// stand puts v into the world. Call syncWorldEnts, or let the tick do it.
// id 0 takes a new one.
func (s *Server) stand(v *vehicle, id uint32, pos sim.Vec, quat sim.Quat) *sim.Ent {
	if id == 0 {
		id = s.nextWorldID()
	}
	def := v.def(s.reg)
	e := &sim.Ent{ID: id, Kind: sim.EntityKind(protocol.EntityTypeVehicle), Pos: [3]float64(pos), Quat: [4]float64(quat),
		Health: v.Health, Def: def.ID}
	if def.Moves == defs.MovesAir {
		e.Kind = sim.EntityKind(protocol.EntityTypeShip)
		sh := sim.NewShipState(def)
		ground := s.terrain.At(pos)
		sh.Grounded = pos.Len()-ground.SampleRadius(terrain.Normalize(pos)) < 0.5
		if sh.Space = !sh.Grounded && s.isSpace(pos); sh.Space {
			e.Flags = protocol.FlagSpace
		}
		if sh.Grounded {
			e.Flags = protocol.FlagGrounded
		}
		e.Data = sh
	} else {
		e.Data = sim.NewVehicleState(def)
	}
	v.ent, v.State, v.Port, v.Pos, v.Quat, v.empty = e, store.VehicleWorld, "", e.Pos, e.Quat, time.Time{}
	b := v.bank()
	b.ID, b.Name, b.Public = v.ID, v.OwnerName, ""
	if v.public {
		b.Public = sim.PublicShared
		if v.temp {
			b.Public = sim.PublicLoaner
		}
		if v.rail != "" {
			b.Public = v.rail
			e.Data.(*sim.ShipState).Rail = true
		}
	}
	s.world.Add(e)
	s.vehicleChanged(v)
	return e
}

// leaveWorld takes v's body away; state says what it is then.
func (s *Server) leaveWorld(v *vehicle, state string) {
	if v.ent != nil {
		v.Pos, v.Quat = v.ent.Pos, v.ent.Quat
		s.world.Remove(v.ent.ID)
		v.ent, v.howling = nil, time.Time{} // whoever drew it hears no more either
	}
	v.State = state
	s.vehicleChanged(v)
}

// removeVehicle ends v, with what is in it.
func (s *Server) removeVehicle(v *vehicle) {
	s.leaveWorld(v, store.VehicleTowed)
	v.gone = true
	if !s.hasRow(v) || !v.stored {
		delete(s.vehicles, v.ID)
	}
}

// sweepVehicles looks at every vehicle once a second: who is saved, who is
// towed, who is gone. Under s.mu.
func (s *Server) sweepVehicles(tick uint32) {
	if tick%uint32(sim.TickHz) != 0 {
		return
	}
	now := time.Now()
	s.keepLoaner(now)
	s.sweepPorts(now)
	for _, v := range s.vehicles {
		if v.gone && v.dirty && !v.handed && now.Sub(v.saved) >= vehicleRetry {
			s.saveSoon(v) // its row could not be dropped
		}
		if v.gone || v.handed || v.busy() || v.convoy != nil || v.rail != "" {
			continue
		}
		v.look()
		if !v.howling.IsZero() && now.After(v.howling) {
			s.quiet(v)
		}
		used := now.Sub(time.UnixMilli(v.UsedMs))
		switch {
		case v.ent == nil:
			if v.State == store.VehicleAway && used >= vehicleAway {
				s.leaveWorld(v, store.VehicleTowed)
			}
		case !v.bank().Empty():
			v.UsedMs, v.empty = now.UnixMilli(), time.Time{}
		case v.empty.IsZero():
			v.empty = now
		case v.temp:
			if now.Sub(v.empty) >= loanerStay && !s.onAnyPad(v) {
				s.removeVehicle(v)
				continue
			}
		case v.public:
		case v.ent.Flags&protocol.FlagSpace != 0:
			if now.Sub(v.empty) >= vehicleAlone {
				s.leaveWorld(v, store.VehicleAway)
			}
		case v.Loan:
			stay := loanStay
			if len(v.Stacks) > 0 {
				stay = loanFull
			}
			if now.Sub(v.empty) >= stay && !s.playerNear(v.ent.Pos, wreckSeen) {
				s.removeVehicle(v)
				continue
			}
		case v.Owner == "" && s.war != nil && used >= wreckStay && !s.playerNear(v.ent.Pos, wreckSeen):
			s.leaveWorld(v, store.VehicleTowed)
		case used >= vehicleIdle:
			s.leaveWorld(v, store.VehicleTowed)
		}
		if v.State == store.VehicleTowed && v.Owner == "" {
			s.removeVehicle(v) // nobody comes for it
			continue
		}
		if now.Sub(v.saved) >= vehicleSave && (v.dirty || v.ent != nil && (!v.bank().Empty() || sim.Vec(v.ent.Pos).Sub(sim.Vec(v.Pos)).Len() > 0.5)) {
			s.saveSoon(v)
		}
	}
}

// ---- the hold -------------------------------------------------------------

// reasonTooHeavy refuses a put that would take a hold past its cargo kg.
const reasonTooHeavy = "too_heavy"

// holdOf is the vehicle e is, if it has a hold that can be opened now.
func (s *Server) holdOf(e *sim.Ent) *vehicle {
	v := s.vehicleOf(e)
	if v == nil || v.busy() || v.public && v.temp || v.def(s.reg).Cargo <= 0 {
		return nil
	}
	return v
}

// holdInfo is structureFor for a vehicle: its hold as a chest. Under s.mu.
func (s *Server) holdInfo(c *client, e *sim.Ent) (structureInfo, bool) {
	v := s.holdOf(e)
	if v == nil {
		return structureInfo{}, false
	}
	def := v.def(s.reg)
	shut := s.shut(c.char, v)
	return structureInfo{Item: defs.Item{ID: def.ID, Name: def.Name, Kind: "vehicle", Cargo: def.Cargo}, Pos: sim.Vec(e.Pos),
		Hold: true, Reach: boardDist, Mine: shut == "", Shut: shut,
		Empty: len(v.Stacks) == 0, HoldKg: sim.StacksKg(s.reg, v.Stacks)}, true
}

// holdMove is chestMove for a vehicle's hold: f runs on its contents. Returns
// them afterwards, and the key to write. Under s.mu.
func (s *Server) holdMove(c *client, e *sim.Ent, f func(chest *store.Player) error) ([]store.Stack, string, error) {
	v := s.holdOf(e)
	if v == nil || s.shut(c.char, v) != "" { // it was asked before, but not under this lock
		return nil, "", errStructureGone
	}
	chest := store.Player{Inventory: slices.Clone(v.Stacks)}
	if err := f(&chest); err != nil {
		return nil, "", err
	}
	v.Stacks, v.UsedMs = chest.Inventory, nowMs()
	s.tellOwner(v.Owner) // how full it is
	return slices.Clone(v.Stacks), v.ID, nil
}

// ---- writing --------------------------------------------------------------

// hasRow is whether v is kept in the database.
func (s *Server) hasRow(v *vehicle) bool {
	return s.store != nil && !v.public && !v.temp && (v.stored || !v.session)
}

// vehicleChanged: v is written soon, and its owner told.
func (s *Server) vehicleChanged(v *vehicle) {
	s.saveSoon(v)
	s.tellOwner(v.Owner)
}

func (s *Server) saveSoon(v *vehicle) {
	v.dirty = true
	if s.hasRow(v) && !slices.Contains(s.vehiclesDue, v.ID) {
		s.vehiclesDue = append(s.vehiclesDue, v.ID)
	}
}

// writeVehicles writes those of ids that have changed. s.mu NOT held.
func (s *Server) writeVehicles(ids []string) {
	s.structWriteMu.Lock()
	defer s.structWriteMu.Unlock()
	s.mu.Lock()
	ids = slices.DeleteFunc(ids, func(id string) bool { return s.vehicles[id] == nil || !s.vehicles[id].dirty })
	s.mu.Unlock()
	if len(ids) > 0 {
		s.writeMoveLocked(nil, ids...)
	}
}

// lastVehicles writes every vehicle that is not as it was saved, at the end.
func (s *Server) lastVehicles() {
	var ids []string
	s.mu.Lock()
	for _, v := range s.vehicles {
		if s.hasRow(v) && (v.dirty || v.ent != nil && v.ent.Pos != v.Pos) {
			v.dirty = true
			ids = append(ids, v.ID)
		}
	}
	s.mu.Unlock()
	for _, id := range ids { // one by one: one that is refused stops no other
		s.writeVehicles([]string{id})
	}
}

// vehicleWrite is the vehicles' part of one write.
type vehicleWrite struct {
	mk, put, drop []store.Vehicle
	notes         []store.Note
	of            []*vehicle
	noted         []int
}

// add takes v as it is now, under its next number. Under structWriteMu and
// s.mu.
func (w *vehicleWrite) add(s *Server, v *vehicle) {
	if !s.hasRow(v) || v.handed || slices.Contains(w.of, v) {
		return
	}
	v.Rev++
	v.dirty, v.saved = false, time.Now()
	if v.ent != nil {
		v.Pos, v.Quat = v.ent.Pos, v.ent.Quat
	}
	row := v.Vehicle
	row.Planet, row.Stacks = s.Place(), slices.Clone(v.Stacks)
	if v.session {
		row.Owner, row.OwnerName = "", ""
	}
	switch {
	case v.gone:
		w.drop = append(w.drop, row)
	case v.stored:
		w.put = append(w.put, row)
	default:
		w.mk = append(w.mk, row)
	}
	w.of, w.noted = append(w.of, v), append(w.noted, len(v.notes))
	w.notes = append(w.notes, v.notes...)
}

// done is what became of the write. s.mu NOT held.
func (w *vehicleWrite) done(s *Server, err error) {
	if len(w.of) == 0 {
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if err == nil && s.mesh == nil { // a mesh host looks into the inbox again by itself
		for _, n := range w.notes {
			if c := s.clientOf(n.CharacterID); c != nil { // they came while it was being written
				go s.readNotes(c)
			}
		}
	}
	for i, v := range w.of {
		if err != nil {
			v.dirty = true // the sweep tries again
			continue
		}
		v.stored = true
		v.notes = v.notes[w.noted[i]:]
		// Removed while an ordinary write was on its way: the next one drops it.
		dropped := slices.ContainsFunc(w.drop, func(d store.Vehicle) bool { return d.ID == v.ID })
		if dropped && s.vehicles[v.ID] == v {
			delete(s.vehicles, v.ID)
		}
	}
}

// ---- start ----------------------------------------------------------------

// ConvertVehicles turns the ships and rovers that are items in a database from
// before into vehicles, once. Call it after the migrations and before
// StartMesh and SetStore.
func (s *Server) ConvertVehicles(ctx context.Context, st *store.Store) error {
	kinds := map[string]int{}
	for id, v := range s.reg.Vehicles {
		kinds[id] = v.Health
	}
	did, err := st.ConvertVehicles(ctx, kinds)
	if err == nil && did.Done {
		log.Printf("vehicles: converted %d item(s) and %d hold(s) into %d vehicle(s)", did.Items, did.Holds, did.Vehicles)
	}
	return err
}

// loadVehicles puts every stored vehicle of this place back where it was
// (SetStore, before serving).
func (s *Server) loadVehicles(ctx context.Context) error {
	var rows []store.Vehicle
	var err error
	if s.mesh != nil {
		rows, err = s.mesh.host.Vehicles(ctx, s.mesh.place)
	} else {
		rows, err = store.ReadVehicles(ctx, s.store.DB, `planet = $1`, s.Place())
	}
	if err != nil {
		return err
	}
	builders, err := s.store.Builders(ctx)
	if err != nil {
		return err
	}
	s.mu.Lock()
	s.builders = builders
	for _, r := range rows {
		if r.ArrivalID != "" {
			s.mesh.arriving = append(s.mesh.arriving, r) // with its crew: RecoverArrivals
			continue
		}
		if err = s.loadVehicle(r); err != nil {
			break
		}
	}
	s.syncWorldEnts()
	s.mu.Unlock()
	if err != nil {
		return err
	}
	if len(rows) > 0 {
		log.Printf("vehicles: loaded %d", len(rows))
	}
	return s.abandonLost(ctx)
}

func (s *Server) loadVehicle(r store.Vehicle) error {
	if s.reg.Vehicles[r.Def] == nil {
		log.Printf("vehicles: skipping %s: no such vehicle as %q", r.ID, r.Def)
		return nil
	}
	v := &vehicle{Vehicle: r, stored: true, saved: time.Now()}
	if err := s.normalizeHold(v); err != nil {
		return err
	}
	moved := s.unbury(v)
	s.addVehicle(v)
	if moved {
		s.vehicleChanged(v)
	}
	if v.State == store.VehicleWorld {
		s.stand(v, 0, sim.Vec(r.Pos), sim.Quat(r.Quat))
		v.dirty = false
	}
	return nil
}

func (s *Server) normalizeHold(v *vehicle) error {
	hold := store.Player{Inventory: v.Stacks}
	if err := sim.Normalize(&hold, s.reg); err != nil {
		return err
	}
	v.Stacks = hold.Inventory
	return nil
}

// abandonLost leaves the vehicles of characters that are no more to nobody.
// The delete did it to the rows; this is for the ones in memory, and for a
// save that was on its way then. No lock held.
//
// ponytail: asks for every owner in the place, on a mesh host every 5 s; a column
// for the delete's time would ask only for the new ones.
func (s *Server) abandonLost(ctx context.Context) error {
	if s.store == nil {
		return nil
	}
	s.mu.Lock()
	owners := map[string]bool{}
	for _, v := range s.vehicles {
		if v.Owner != "" && !v.session {
			owners[v.Owner] = true
		}
	}
	for _, c := range s.clients {
		delete(owners, c.char) // a new guest has no row yet
	}
	s.mu.Unlock()
	ids := make([]string, 0, len(owners))
	for id := range owners {
		ids = append(ids, id)
	}
	have, err := s.store.Characters(ctx, ids)
	if err != nil {
		return err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, v := range s.vehicles {
		if owners[v.Owner] && !have[v.Owner] && s.clientOf(v.Owner) == nil {
			v.Rev++ // the delete counted one
			s.setOwner(v, "", "")
		}
	}
	return nil
}

// ownerLeft is what becomes of the vehicles of a guest without a token when
// they go. Under s.mu.
func (s *Server) ownerLeft(c *client) {
	for _, v := range s.vehicles {
		if v.session && v.Owner == c.char {
			v.session, v.temp = false, !v.stored
			s.setOwner(v, "", "")
		}
	}
}
