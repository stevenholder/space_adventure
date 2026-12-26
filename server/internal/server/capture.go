package server

import (
	"maps"
	"math"
	"slices"
	"strings"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// Taking a place, and who guards it (docs/FRONTIER-WAR.md "Taking a place").

const (
	captureEvery = 10 // ticks
	chooseSecs   = 10
	captureHigh  = 8.0 // m over or under the point: another floor
	garrisonNew  = 60  // s in which a new garrison comes
)

// post is where one of a place's garrison stands, and who does now.
type post struct {
	n    *npcAI // nil: nobody yet, or no supply for one
	role string // guard, gunner
	pos  sim.Vec
	quat sim.Quat
	due  uint32 // not before this tick
}

// addPost notes that n is of the garrison of the place with that id. Before the war begins.
func (w *warState) addPost(place string, n *npcAI) {
	i := w.Find(place)
	side := sideOf(n.arch.ID)
	if i < 0 || side == "" {
		return
	}
	w.posts[i] = append(w.posts[i], &post{n: n, role: strings.TrimPrefix(n.arch.ID, "npc."+side+"."), pos: sim.Vec(n.ent.Pos), quat: sim.Quat(n.ent.Quat)})
}

// capturePoint is where place p is taken, and how far round it. A place without a
// site has its node in the middle.
func (w *warState) capturePoint(p int) (at sim.Vec, r float64) {
	r = w.Rules.Capture.Radius
	if m, ok := w.mark(p, "capture"); ok {
		return sim.Vec(m.Pos), r
	}
	return w.middle(p), r
}

// middle is where p's roads meet.
func (w *warState) middle(p int) sim.Vec {
	for i, l := range w.Links {
		if l.A == p {
			return w.roads[i].point(0)
		}
		if l.B == p {
			return w.roads[i].point(l.Length)
		}
	}
	return sim.Vec{}
}

// stepGarrisons sees to it, once a second, that every place has the guards its
// owner and its supply give it. Not from inside stepNPCs. Under s.mu.
func (s *Server) stepGarrisons(tick uint32) {
	w := s.war
	for p := range w.posts {
		posts := w.posts[p]
		if len(posts) == 0 {
			continue
		}
		side := w.Places[p].Owner
		if side == "" {
			side = raiders
		}
		most := int(math.Ceil(w.Garrison(p) * float64(len(posts))))
		at, _ := w.capturePoint(p)
		hot := s.foeNear(side, at, w.Rules.Capture.Near)
		for i, o := range posts {
			if o.n != nil && sideOf(o.n.arch.ID) != side { // taken: they are gone, and others come one by one
				s.removeNPC(o.n)
				o.n, o.due = nil, tick+uint32((i+1)*garrisonNew*sim.TickHz/len(posts))
				if w.begun == 0 {
					o.due = 0 // it was taken before this server started
				}
			}
			if o.n != nil && i >= most && (o.n.ent.Asleep || w.begun == 0) {
				s.removeNPC(o.n)
				o.n = nil
			}
			if o.n == nil && i < most && tick >= o.due && !hot {
				o.n = s.addNPC("npc."+side+"."+o.role, o.pos, o.quat)
			}
			if o.n != nil { // no reinforcements while they are attacked, and none without supply
				o.n.stays = hot || i >= most
			}
		}
	}
	w.begun = tick
}

// foeNear is whether somebody NPCs of side fight stands within r of at. Under s.mu.
func (s *Server) foeNear(side string, at sim.Vec, r float64) bool {
	for _, c := range s.clients {
		if c.vitals.Health > 0 && !c.vitals.Downed() && !c.vitals.Dead() && vecDist(c.entity.State.Pos, at) < r && s.foe(side, c, false) {
			return true
		}
	}
	return false
}

// stepCapture lets people at the capture points take them. Under s.mu.
func (s *Server) stepCapture(tick uint32) {
	w := s.war
	if tick%captureEvery != 0 {
		return
	}
	for p := range w.Places {
		if w.Places[p].Kind == "capital" {
			continue
		}
		at, r := w.capturePoint(p)
		in := func(pos [3]float64) bool {
			d := sim.Vec(pos).Sub(at)
			up := terrain.Normalize(at)
			h := d.Dot(up)
			return math.Abs(h) < captureHigh && d.Sub(up.Scale(h)).Len() < r
		}
		var here map[string]int
		add := func(f string) {
			if here == nil {
				here = map[string]int{}
			}
			here[f]++
		}
		seen := false
		for _, c := range s.clients {
			if vecDist(c.entity.State.Pos, at) > wakeIn {
				continue
			}
			seen = true
			if c.seat == 0 && c.vitals.Health > 0 && !c.vitals.Downed() && !c.vitals.Dead() && in(c.entity.State.Pos) {
				add(s.factionOf(c))
			}
		}
		if seen { // else its garrison is asleep, and nothing happens but the bar coming back
			for _, o := range w.posts[p] {
				if o.n != nil && o.n.alive() && in(o.n.ent.Pos) {
					add(sideOf(o.n.arch.ID))
				}
			}
			for _, c := range w.convoys {
				for _, n := range c.crew {
					if n.alive() && n.ent.In == 0 && in(n.ent.Pos) {
						add(c.job.Faction)
					}
				}
			}
		}
		if id := w.Places[p].ID; !maps.Equal(w.here[id], here) {
			if w.here[id] = here; here == nil {
				delete(w.here, id)
			}
			w.hereNew[id] = true
		}
		if here[raiders] > 0 {
			if len(here) == 1 {
				here = nil // they hold nothing, they only keep others from it
			}
		}
		if w.Stand(p, here, captureEvery*sim.DT) {
			s.changeHands(p, w.Places[p].Owner, at)
		}
	}
}

// changeHands pays those who took place p. Under s.mu.
func (s *Server) changeHands(p int, f string, at sim.Vec) {
	w := s.war
	w.dirty = true
	for _, c := range s.clients {
		if s.factionOf(c) == f && c.vitals.Health > 0 && vecDist(c.entity.State.Pos, at) < w.Rules.Capture.Near {
			s.addStanding(c, f, w.Rules.Capture.Standing, whyCapture)
			w.pay = append(w.pay, c)
		}
	}
}

// payCapture gives out what taking a place brings. s.mu NOT held.
func (s *Server) payCapture(due []*client) {
	for _, c := range due {
		c.ident.Mutate(func(p *store.Player) { p.Credits += int64(s.war.Rules.Capture.Credits) })
	}
}

// ---- coming back, and a vehicle ---------------------------------------------

// ownPlace is place id of c's own faction, where it has supply for something. Under s.mu.
func (s *Server) ownPlace(c *client, id string) (p int, refused string) {
	if s.war == nil {
		return -1, "no_war"
	}
	p = s.war.Find(id)
	switch {
	case p < 0:
		return -1, "not_here"
	case s.factionOf(c) == "" || s.war.Places[p].Owner != s.factionOf(c):
		return -1, "enemy"
	}
	return p, ""
}

// respawnAt chooses where c, who is dead, comes back.
func (s *Server) respawnAt(c *client, place string) (refused string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if !c.vitals.Dead() {
		return "not_dead"
	}
	if place != "" { // "": as without a war, at the nearest safe place
		refused = s.mayRespawn(c, place)
	}
	if refused == "" {
		c.respawnAt, c.chose = place, true
	}
	return refused
}

func (s *Server) mayRespawn(c *client, place string) string {
	p, refused := s.ownPlace(c, place)
	switch {
	case refused != "":
		return refused
	case s.war.State(p) == "out":
		return "out"
	case s.war.Cut(p):
		return "cut"
	}
	return ""
}

// chooses is whether c, whose time to come back this tick would be, still looks at the map:
// a member of a faction gets chooseSecs more, unless it has said where to. Under s.mu.
func (s *Server) chooses(c *client) bool {
	l := c.link.Load()
	if s.war == nil || s.factionOf(c) == "" || l == nil || !l.war || c.chose || c.vitals.DeadTicks != 1 || c.waited >= chooseSecs*sim.TickHz {
		return false
	}
	c.waited++
	return true
}

// warRespawn is where c comes back, if it chose a place and that still can. Under s.mu.
func (s *Server) warRespawn(c *client) (sim.State, bool) {
	place := c.respawnAt
	c.respawnAt, c.chose, c.waited = "", false, 0
	if place == "" || s.mayRespawn(c, place) != "" {
		return sim.State{}, false
	}
	p := s.war.Find(place)
	if !s.war.Take(p, 1) {
		return sim.State{}, false
	}
	return s.warSpawn(p), true
}

// warSpawn is where people come back at place p.
func (s *Server) warSpawn(p int) sim.State {
	m, ok := s.war.mark(p, "spawn")
	if !ok {
		m.Pos = [3]float64(s.war.middle(p))
	}
	st := sim.SpawnStateAt(s.terrain, s.terrain.Dry(terrain.Normalize(sim.Vec(m.Pos))))
	if s.deckAt(sim.Vec(m.Pos)) > 0 {
		st.Pos = sim.Vec(m.Pos)
	}
	return st
}

const (
	drawCost  = 10.0 // supply
	drawClear = 6.0  // m
)

// draw gives c a vehicle on loan at a place of its own, in the free bay nearest to the counter.
func (s *Server) draw(c *client, place, def string) (entity uint32, refused string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p, refused := s.ownPlace(c, place)
	if refused != "" {
		return 0, refused
	}
	w := s.war
	at, _ := w.counter(p)
	if c.seat != 0 || sim.Vec(at.Pos).Sub(c.entity.State.Pos).Len() > counterReach {
		return 0, "out_of_range"
	}
	row := s.reg.Vehicles[def]
	if row == nil || !slices.Contains(w.Rules.Draw, def) {
		return 0, "not_here"
	}
	if w.State(p) != "supplied" {
		return 0, "short"
	}
	for _, v := range s.vehicles {
		if v.Loan && v.Owner == c.char && !v.gone {
			return 0, "one_only"
		}
	}
	var bay *defs.Mark
	for i, m := range w.marks[w.Places[p].ID] {
		if m.ID != "bay" && !strings.HasPrefix(m.ID, "bay.") {
			continue
		}
		if !s.playerNear(m.Pos, row.Hull.Box.Half[2]) && !slices.ContainsFunc(s.worldEnts, func(e *sim.Ent) bool {
			return sim.VehicleDef(e) != nil && vecDist(e.Pos, m.Pos) < drawClear+row.Hull.Box.Half[2]
		}) {
			if near := &w.marks[w.Places[p].ID][i]; bay == nil || vecDist(near.Pos, at.Pos) < vecDist(bay.Pos, at.Pos) {
				bay = near // to be loaded from the counter it has to stand by it
			}
		}
	}
	if bay == nil || !w.Take(p, drawCost) {
		return 0, "no_bay"
	}
	v := s.newVehicle(row)
	v.Owner, v.OwnerName, v.session, v.Loan = c.char, c.entity.Name, c.sessionOnly(), true
	pos := sim.Vec(bay.Pos)
	fwd := sim.Vec(bay.Forward)
	up := terrain.Normalize(pos)
	fwd = terrain.Normalize(fwd.Sub(up.Scale(fwd.Dot(up))))
	return s.stand(v, 0, pos, poseQuat(pos, fwd)).ID, ""
}

// warPlaceCmd is OpDraw and OpRespawnAt.
func (s *Server) warPlaceCmd(c *client, req protocol.Cmd) protocol.CmdResult {
	var body struct {
		Place   string `json:"place"`
		Vehicle string `json:"vehicle"`
	}
	if !decodeStrict(req.Data, &body) {
		return replyTo(req, protocol.StatusMalformed, nil)
	}
	out, refused := map[string]any{}, ""
	if req.Opcode == protocol.OpDraw {
		out["entity"], refused = s.draw(c, body.Place, body.Vehicle)
	} else {
		refused = s.respawnAt(c, body.Place)
	}
	if refused != "" {
		return refuseTo(req, refused)
	}
	return replyTo(req, protocol.StatusOK, encodeJSON(out))
}
