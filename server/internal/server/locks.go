// Locks, breaking in and the alarm (docs/VEHICLES.md "Locks and breaking in").
// A lock keeps out whoever is not its owner's company and stands outside. It
// opens to a breach kit, in contested space, after the vehicle's `lock` seconds;
// from the first of them the vehicle howls and its owner is told.
package server

import (
	"cmp"
	"crypto/rand"
	"math"
	"slices"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/skills"
	"space-adventure/server/internal/store"
)

const (
	breachKit    = "tool.breach"
	breachReach  = 3.0              // m from the hull
	breachWear   = 0.25             // of the kit, for every attempt
	breachMaster = 1.0 / 3          // how much faster at the top level of Engineering
	howlAfter    = 20 * time.Second // the alarm goes on after an attempt
	// alarmStale is how old an alarm may be for the owner's party. The owner
	// reads it whenever they come.
	alarmStale = 2 * time.Minute
)

// States of an alarm: heard by everybody, or told to the owner and their party.
const (
	alarmOn     = "on"
	alarmOff    = "off"
	alarmOpened = "opened"
	alarmFailed = "failed"
)

// breachState is one player's running break-in. Zero value = none.
type breachState struct {
	v     *vehicle
	ticks int
	from  [3]float64 // where they stood
	at    sim.Vec    // where the vehicle did
	began int64      // ms, which names the attempt
}

// ---- the lock ---------------------------------------------------------------

func hasLock(v *vehicle, reg *defs.Registry) bool { return !v.public && v.def(reg).Lock > 0 }

// locked is whether v keeps strangers out. What is nobody's has nobody to lock it.
func (s *Server) locked(v *vehicle) bool { return v.Locked && v.Owner != "" && hasLock(v, s.reg) }

// shutTo is whether the lock keeps c, who stands outside, out.
func (s *Server) shutTo(c *client, v *vehicle) bool {
	return v.convoy != nil || s.locked(v) && !s.together(c, v.Owner)
}

// lockItself is when somebody left v: the last one out shuts the door.
func (s *Server) lockItself(v *vehicle) {
	if v.AutoLock && v.ent != nil && v.bank().Empty() && hasLock(v, s.reg) {
		v.Locked = true
	}
}

func replyTo(req protocol.Cmd, status uint8, data []byte) protocol.CmdResult {
	return protocol.CmdResult{Seq: req.Seq, Opcode: req.Opcode, Status: status, Data: data}
}

func refuseTo(req protocol.Cmd, reason string) protocol.CmdResult {
	return replyTo(req, protocol.StatusRefused, encodeJSON(map[string]string{"reason": reason}))
}

// lockCmd is vehicle_lock: the owner's, from a seat or within reach.
func (s *Server) lockCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	var body struct {
		Vehicle uint32 `json:"vehicle"`
		Locked  *bool  `json:"locked"`
		Auto    *bool  `json:"auto"`
	}
	if !decodeStrict(req.Data, &body) || body.Locked == nil && body.Auto == nil {
		return replyTo(req, protocol.StatusMalformed, nil)
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	v := s.vehicleOf(s.world.Ents[body.Vehicle])
	switch {
	case v == nil:
		return replyTo(req, protocol.StatusNotFound, nil)
	case c.seatVehicle != body.Vehicle && sim.Vec(v.ent.Pos).Sub(c.entity.State.Pos).Len() > boardDist:
		return refuseTo(req, "out_of_range")
	case v.Owner != c.char:
		return refuseTo(req, "not_yours")
	case !hasLock(v, s.reg):
		return refuseTo(req, "no_lock")
	}
	was := [2]bool{v.Locked, v.AutoLock}
	if body.Locked != nil {
		v.Locked = *body.Locked
	}
	if body.Auto != nil {
		v.AutoLock = *body.Auto
	}
	if was != [2]bool{v.Locked, v.AutoLock} {
		s.vehicleChanged(v)
	}
	return replyTo(req, protocol.StatusOK, encodeJSON(map[string]bool{"locked": v.Locked, "auto": v.AutoLock}))
}

// ---- breaking in ------------------------------------------------------------

// hullDist is how far p is from the nearest side of v's hull, 0 inside it.
func hullDist(v *vehicle, reg *defs.Registry, p sim.Vec) float64 {
	box, q := v.def(reg).Hull.Box, v.ent.Quat
	at := sim.Rotate(sim.Quat{-q[0], -q[1], -q[2], q[3]}, p.Sub(sim.Vec(v.ent.Pos))).Sub(sim.Vec(box.Center))
	var out sim.Vec
	for i := range out {
		out[i] = math.Max(0, math.Abs(at[i])-box.Half[i])
	}
	return out.Len()
}

// breachSeconds is how long p takes to break into def.
func breachSeconds(reg *defs.Registry, def *defs.Vehicle, p *store.Player) float64 {
	skill := float64(skillLevel(p, "engineering")-1) / (skills.MaxLevel - 1)
	return def.Lock * (1 - breachMaster*skill) * timeScale(reg)
}

// breachCmd is vehicle_breach: it starts the attempt, wears the kit and sets off
// the alarm.
func (s *Server) breachCmd(c *client, req protocol.Cmd) (res protocol.CmdResult) {
	var body struct {
		Vehicle uint32 `json:"vehicle"`
		UID     int64  `json:"uid"`
	}
	if !decodeStrict(req.Data, &body) || body.UID == 0 {
		return replyTo(req, protocol.StatusMalformed, nil)
	}
	c.ident.Mutate(func(p *store.Player) {
		s.mu.Lock()
		defer s.mu.Unlock()
		v := s.vehicleOf(s.world.Ents[body.Vehicle])
		kit := slices.IndexFunc(p.Inventory, func(st store.Stack) bool { return st.UID == body.UID })
		res = refuseTo(req, "")
		switch {
		case v == nil:
			res = replyTo(req, protocol.StatusNotFound, nil)
		case hullDist(v, s.reg, c.entity.State.Pos) > breachReach:
			res = refuseTo(req, "out_of_range")
		case s.safeAt(v.ent.Pos):
			res = refuseTo(req, "safe_zone")
		case !s.locked(v):
			res = refuseTo(req, "not_locked")
		case s.together(c, v.Owner):
			res = refuseTo(req, "yours")
		case c.seat != 0 || c.vitals.Dead() || s.channelling(c) || v.busy():
			res = refuseTo(req, "busy")
		case v.breaker != nil:
			res = refuseTo(req, "in_progress")
		case kit < 0:
			res = refuseTo(req, sim.ReasonNotOwned)
		case p.Inventory[kit].Item != breachKit:
			res = refuseTo(req, "no_tool")
		case p.Inventory[kit].Dur <= 0:
			res = refuseTo(req, "broken")
		default:
			sim.WearUID(p, body.UID, int(math.Ceil(breachWear*float64(p.Inventory[kit].DurMax))))
			secs := breachSeconds(s.reg, v.def(s.reg), p)
			c.breach = breachState{v: v, ticks: ticksOf(secs), from: c.entity.State.Pos, at: sim.Vec(v.ent.Pos), began: nowMs()}
			v.breaker, v.howling = c, time.Time{}
			s.howl(v, alarmOn)
			s.tellAlarm(v, alarmOn, c.breach.began)
			res = replyTo(req, protocol.StatusOK, encodeJSON(map[string]any{"seconds": secs, "inventory": p.Inventory}))
		}
	})
	return res
}

// stepBreaches runs every break-in one tick. A hit ends one where it lands
// (cancelChannelQueued). Under s.mu.
func (s *Server) stepBreaches() {
	for _, c := range s.clients {
		b := &c.breach
		if b.v == nil {
			continue
		}
		end := channelBroken(b.from, c.entity.State.Pos, c.vitals.Dead() || c.vitals.Downed())
		switch {
		case end != "":
		case b.v.ent == nil || b.v.gone || sim.Vec(b.v.ent.Pos).Sub(b.at).Len() > gatherMoveTol:
			end = "gone"
		case !s.locked(b.v) || s.together(c, b.v.Owner):
			end = "unlocked" // by its owner, or it has a new one
		default:
			if b.ticks--; b.ticks <= 0 {
				end = "done"
			}
		}
		if end != "" {
			s.endBreach(c, end)
		}
	}
}

// endBreach ends c's break-in, "done" with the door open. Under s.mu.
func (s *Server) endBreach(c *client, reason string) {
	b := c.breach
	c.breach, b.v.breaker = breachState{}, nil
	target, state := uint32(0), alarmFailed
	if b.v.ent != nil {
		target = b.v.ent.ID
		b.v.howling = time.Now().Add(howlAfter)
		b.v.alarmed = time.Now()
	}
	if reason == "done" {
		state = alarmOpened
		b.v.Locked = false
	}
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{EntityID: c.entity.ID, EventID: protocol.EventChannelEnd,
		Data: encodeJSON(map[string]any{"target": target, "kind": "breach", "reason": reason})})})
	s.tellAlarm(b.v, state, b.began)
	s.vehicleChanged(b.v)
}

// ---- the alarm --------------------------------------------------------------

// alarm is the event vehicle_alarm. Everybody in the place gets the first three
// fields; the rest is for the owner and their party.
type alarm struct {
	State  string `json:"state"`
	Def    string `json:"def"`
	Entity uint32 `json:"entity,omitempty"` // in the reader's world

	ID    string      `json:"id,omitempty"`
	Place string      `json:"place,omitempty"`
	Pos   *[3]float64 `json:"pos,omitempty"`
	Owner string      `json:"owner,omitempty"` // the name
	Ago   int64       `json:"ago,omitempty"`   // s, for who reads it later
}

// alarmNote is an alarm on its way to somebody who is not here (store.Note).
type alarmNote struct {
	alarm
	Char  string `json:"char"`  // the owner's id
	Began int64  `json:"began"` // ms, which names the attempt
	At    int64  `json:"at"`    // ms
}

func (c *client) sendAlarm(entity uint32, a alarm) {
	c.send(msg{data: protocol.EncodeEvent(protocol.Event{EntityID: entity, EventID: protocol.EventVehicleAlarm, Data: encodeJSON(a)})})
}

// howl starts or ends the noise for everybody in the place. Under s.mu.
func (s *Server) howl(v *vehicle, state string) {
	for _, c := range s.clients {
		c.sendAlarm(v.ent.ID, alarm{State: state, Def: v.Def, Entity: v.ent.ID})
	}
}

// quiet is when the noise has gone on long enough.
func (s *Server) quiet(v *vehicle) {
	v.howling = time.Time{}
	if v.ent != nil && v.breaker == nil {
		s.howl(v, alarmOff)
	}
}

// hearAlarms is for who comes while one goes on. Under s.mu.
func (s *Server) hearAlarms(c *client) {
	for _, v := range s.vehicles {
		if v.ent != nil && (v.breaker != nil || !v.howling.IsZero()) {
			c.sendAlarm(v.ent.ID, alarm{State: alarmOn, Def: v.Def, Entity: v.ent.ID})
		}
	}
}

// tellAlarm tells v's owner and their party, those here at once and the others by
// a note. Under s.mu.
func (s *Server) tellAlarm(v *vehicle, state string, began int64) {
	if v.Owner == "" {
		return
	}
	a := alarm{State: state, Def: v.Def, ID: v.ID, Place: s.Place(), Pos: &v.Pos, Owner: v.OwnerName}
	if v.ent != nil {
		a.Entity = v.ent.ID
		pos := v.ent.Pos
		a.Pos = &pos
	}
	var told []string
	for _, c := range s.clients {
		if s.together(c, v.Owner) {
			c.sendAlarm(a.Entity, a)
			told = append(told, c.char)
		}
	}
	if v.session || !s.hasRow(v) {
		return // its owner is here, or nowhere
	}
	a.Entity = 0 // means nothing where it will be read
	note := alarmNote{alarm: a, Char: v.Owner, Began: began, At: nowMs()}
	v.notes = append(v.notes, store.Note{ID: rand.Text(), CharacterID: v.Owner, Party: true, Told: told,
		JSON: string(encodeJSON(ownerNote{Alarm: encodeJSON(note)}))})
	s.saveSoon(v)
}

// sendAlarms reads c the alarms that waited for them, of each attempt only how
// far it had come. No lock held.
func (s *Server) sendAlarms(c *client, notes []alarmNote) {
	slices.SortStableFunc(notes, func(a, b alarmNote) int { return cmp.Compare(a.At, b.At) })
	for i, n := range notes {
		if slices.ContainsFunc(notes[i+1:], func(o alarmNote) bool { return o.ID == n.ID && o.Began == n.Began }) {
			continue
		}
		ago := time.Duration(max(0, nowMs()-n.At)) * time.Millisecond
		if n.Char != c.char && ago > alarmStale {
			continue
		}
		n.Ago = int64(ago.Seconds())
		c.sendAlarm(c.id, n.alarm)
	}
}
