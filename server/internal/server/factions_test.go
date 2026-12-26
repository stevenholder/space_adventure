package server

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"fmt"
	"maps"
	"slices"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// putNPC stands an NPC of an archetype at pos, as newWorld does. Under s.mu.
func putNPC(s *Server, def string, pos sim.Vec) *npcAI {
	arch := s.reg.NPCs[def]
	e := &sim.Ent{ID: s.nextWorldID(), Kind: sim.EntityKind(protocol.EntityTypeNPC), Def: def,
		Pos: [3]float64(pos), Quat: [4]float64{0, 0, 0, 1}, Health: arch.MaxHealth}
	n := newNPCAI(e, arch)
	if n != nil {
		e.Data = &sim.NPCState{Archetype: def, Post: e.Pos, PostQuat: e.Quat, MaxHealth: arch.MaxHealth}
		s.npcAI = append(s.npcAI, n)
	}
	s.world.Add(e)
	s.syncWorldEnts()
	return n
}

// aside is d metres beside pos, on the ground.
func aside(s *Server, pos sim.Vec, d float64) sim.Vec {
	ref, _ := yawBasis(terrain.Normalize(pos))
	return ground(s, pos.Add(ref.Scale(d)))
}

func (c *client) with(faction string, standing map[string]int) {
	c.allies = store.Allegiance{Faction: faction, Standing: store.Standing{With: maps.Clone(standing)}}
}

func TestPledge(t *testing.T) {
	st := openTestStore(t)
	kade, _, guest := structureRows(t, st)
	s, url := newStrictWorld(t, st, true)
	a, ca := joinToken(t, s, url, kade)
	pos, f := contestedSpot(t, s)
	standAt(s, ca, pos, f, sim.Vec{})
	s.mu.Lock()
	putNPC(s, "npc.compact.recruiter", pos.Add(terrain.Normalize(pos).Scale(0)))
	compact := s.worldID
	putNPC(s, "npc.league.recruiter", aside(s, pos, 2))
	league := s.worldID
	putNPC(s, "npc.assembly.recruiter", aside(s, pos, 9))
	far := s.worldID
	putNPC(s, "npc.compact.quartermaster", aside(s, pos, 1))
	store0 := s.worldID
	s.mu.Unlock()

	seq := uint16(0)
	pledge := func(npc uint32, join bool) string {
		t.Helper()
		seq++
		time.Sleep(110 * time.Millisecond) // the cmd bucket
		r := a.cmd(t, seq, protocol.OpPledge, fmt.Sprintf(`{"npc":%d,"join":%t}`, npc, join))
		var body struct {
			Reason   string
			Faction  *string
			Standing map[string]int
		}
		if err := json.Unmarshal(r.Data, &body); err != nil {
			t.Fatalf("%d %s: %v", r.Status, r.Data, err)
		}
		if r.Status != protocol.StatusOK {
			return body.Reason
		}
		if body.Faction == nil || len(body.Standing) != 3 {
			t.Fatalf("answer %s", r.Data)
		}
		return "ok:" + *body.Faction
	}
	want := func(what, got, want string) {
		t.Helper()
		if got != want {
			t.Fatalf("%s: %q, want %q", what, got, want)
		}
	}
	set := func(faction string, left int64, standing map[string]int) {
		s.mu.Lock()
		ca.with(faction, standing)
		ca.allies.Left = left
		s.mu.Unlock()
	}
	want("too far", pledge(far, true), "out_of_range")
	want("the quartermaster", pledge(store0, true), "wrong_npc")
	want("nobody", pledge(999999, true), "wrong_npc")
	want("leaving without one", pledge(compact, false), "wrong_npc")
	set("", 0, map[string]int{"compact": -1})
	want("disliked", pledge(compact, true), "standing")
	set("", 0, nil)
	want("joining", pledge(compact, true), "ok:compact")
	want("joining again", pledge(compact, true), "already")
	want("another first", pledge(league, true), "already")
	want("leaving at another's", pledge(league, false), "wrong_npc")
	want("leaving", pledge(compact, false), "ok:")
	s.mu.Lock()
	got := ca.allies.Clone()
	s.mu.Unlock()
	if got.With["compact"] != -30 || time.Since(time.Unix(got.Left, 0)) > time.Minute {
		t.Fatalf("after leaving: %+v", got)
	}
	want("too soon", pledge(league, true), "too_soon")
	set("", time.Now().Add(-pledgeWait-time.Minute).Unix(), nil)
	want("a day later", pledge(league, true), "ok:league")
	if r := a.cmd(t, 99, protocol.OpPledge, `{"npc":1}`); r.Status != protocol.StatusMalformed {
		t.Fatalf("no join: %d %s", r.Status, r.Data)
	}

	// It is on the row at once, on a joiner's screen, and back after a restart.
	if p, err := st.GetPlayer(context.Background(), kade); s.mesh == nil && (err != nil || ca.ident.Snapshot().Allegiance.Faction != "league") {
		t.Fatalf("the row: %+v %v", p, err)
	}
	s.mu.Lock()
	seen := slices.ContainsFunc(lookFrames(ca.entity), func(f []byte) bool {
		return string(f) == string(wornFrame(ca.id, slotFaction, "league"))
	})
	s.addStanding(ca, "league", 60, whyCapture)
	s.addStanding(ca, "assembly", -7, whyDown)
	s.mu.Unlock()
	if !seen {
		t.Error("no worn frame names the faction")
	}
	s.CloseAll()
	s2, url2 := newStrictWorld(t, st, true)
	_, cb := joinToken(t, s2, url2, kade)
	_, cg := joinToken(t, s2, url2, guest)
	s2.mu.Lock()
	defer s2.mu.Unlock()
	if s2.factionOf(cb) != "league" || cb.entity.Faction != "league" || cb.allies.With["league"] != 60 || cb.allies.With["assembly"] != -7 || s2.rankOf(cb) != 50 {
		t.Errorf("after a restart: %+v, rank %d", cb.allies, s2.rankOf(cb))
	}
	if s2.factionOf(cg) != "" || s2.rankOf(cg) != 0 {
		t.Errorf("the guest: %+v", cg.allies)
	}
}

func TestStandingCaps(t *testing.T) {
	s, url := newTestServer(t)
	_, id := joinClient(t, url, "one")
	c := published(s, id)
	s.mu.Lock()
	defer s.mu.Unlock()
	for range 30 {
		s.addStanding(c, "compact", 1, whyKill)
	}
	s.addStanding(c, "compact", 25, whyHaul)
	s.addStanding(c, "league", 3, whyKill) // a cap of its own
	s.addStanding(c, "compact", 5, whyCapture)
	if w := c.allies.With; w["compact"] != 20+10+5 || w["league"] != 3 {
		t.Fatalf("a day's gains: %v", w)
	}
	c.allies.Day-- // yesterday's
	s.addStanding(c, "compact", 1, whyKill)
	if got := c.allies.With["compact"]; got != 36 || c.allies.Today["kill.compact"] != 1 {
		t.Fatalf("the next day: %d %v", got, c.allies.Today)
	}
	s.addStanding(c, "compact", 500, whyCapture)
	s.addStanding(c, "league", -500, whyExecute)
	s.addStanding(c, "raider", 5, whyCapture)
	s.addStanding(nil, "compact", 5, whyCapture)
	if w := c.allies.With; w["compact"] != 100 || w["league"] != -100 || len(w) != 2 {
		t.Fatalf("the limits: %v", w)
	}
	for _, r := range []struct{ standing, rank int }{{-40, 0}, {24, 0}, {25, 25}, {74, 50}, {75, 75}, {100, 75}} {
		c.with("compact", map[string]int{"compact": r.standing})
		if got := s.rankOf(c); got != r.rank {
			t.Errorf("rank at %d: %d, want %d", r.standing, got, r.rank)
		}
	}
	if c.with("", map[string]int{"compact": 80}); s.rankOf(c) != 0 {
		t.Error("a rank without a faction")
	}
}

func TestFoes(t *testing.T) {
	s, url := newTestServer(t)
	_, id := joinClient(t, url, "one")
	_, id2 := joinClient(t, url, "two")
	a, b := published(s, id), published(s, id2)
	pos, f := contestedSpot(t, s)
	standAt(s, a, pos, f, sim.Vec{})
	standAt(s, b, aside(s, pos, 3), f, sim.Vec{})
	s.mu.Lock()
	defer s.mu.Unlock()
	s.sided = true
	for _, r := range []struct {
		faction  string
		standing map[string]int
		foes     []string
	}{
		{"", nil, []string{"raider"}},
		{"", map[string]int{"league": -25}, []string{"raider"}},
		{"", map[string]int{"league": -26}, []string{"raider", "league"}},
		{"compact", nil, []string{"raider", "league", "assembly"}},
		{"compact", map[string]int{"league": 90, "compact": -26}, []string{"raider", "compact", "league", "assembly"}},
	} {
		a.with(r.faction, r.standing)
		for _, side := range []string{"raider", "compact", "league", "assembly"} {
			if got := s.foe(side, a, false); got != slices.Contains(r.foes, side) {
				t.Errorf("%q %v: foe of %s %t", r.faction, r.standing, side, got)
			}
			if s.foe(side, a, true) {
				t.Errorf("%q %v: attacked by %s on safe ground", r.faction, r.standing, side)
			}
		}
	}

	// A guest's round makes the guards of that faction its foes, for 60 s.
	a.with("", nil)
	g := putNPC(s, "npc.league.guard", aside(s, pos, 12))
	hit := sim.Strike{Damage: 5, Type: "kinetic", Pen: 6}
	s.hitEntLocked(a, "athletics", g.ent.ID, sim.Vec(g.ent.Pos), hit, sim.ZoneTorso)
	if !s.foe("league", a, true) || s.foe("compact", a, false) || a.foeUntil["league"]-s.tickNo != 1200 {
		t.Errorf("after shooting a guard: %v at %d", a.foeUntil, s.tickNo)
	}
	// So does hurting a member near one, and not one far from any.
	a.foeUntil = nil
	b.with("compact", nil)
	hurt := func() {
		s.hurtPlayer(b.id, hit, sim.ZoneTorso, a.id, false, false)
	}
	b.vitals.InvulnTicks = 0
	hurt()
	if s.foe("compact", a, false) {
		t.Error("hunted for what no guard saw")
	}
	putNPC(s, "npc.compact.guard", aside(s, pos, 20))
	hurt()
	if !s.foe("compact", a, false) || s.foe("assembly", a, false) {
		t.Error("the guards of a member near them look on")
	}

	// On safe ground the guards act against every aggressor, but not against one of
	// their own who comes back from the war.
	for _, r := range []struct {
		who, whom string
		by        []string
	}{
		{"", "", []string{"compact", "league", "assembly"}},
		{"league", "", []string{"compact", "league", "assembly"}},
		{"league", "league", []string{"compact", "league", "assembly"}},
		{"league", "compact", []string{"compact", "assembly"}},
	} {
		a.with(r.who, nil)
		b.with(r.whom, nil)
		a.foeUntil, a.aggressorUntil, a.outlawUntil = nil, 0, 0
		b.vitals.Health, b.vitals.InvulnTicks = 100, 0
		hurt()
		a.foeUntil = nil // whom a guard saw is another matter
		for _, side := range append([]string{raiders}, factions...) {
			if got := s.foe(side, a, true); got != slices.Contains(r.by, side) {
				t.Errorf("%q hurt %q: hunted by %s on safe ground: %t", r.who, r.whom, side, got)
			}
		}
		if s.foe("league", a, false) != (r.who == "compact") {
			t.Errorf("%q hurt %q: hunted by the league everywhere", r.who, r.whom)
		}
		s.tickNo += uint32(aggressorSecs * sim.TickHz)
		if s.foe("compact", a, true) {
			t.Errorf("%q hurt %q: hunted for more than a minute", r.who, r.whom)
		}
	}
	a.with("", nil)

	// A guard's round does nothing to who is no foe.
	a.foeUntil, a.vitals.InvulnTicks = nil, 0
	full := a.vitals.Health
	s.damagePlayer(a.id, hit, sim.ZoneTorso, g.ent.ID)
	if a.vitals.Health != full {
		t.Error("a guard's round hurt a guest")
	}
	a.with("assembly", nil)
	s.damagePlayer(a.id, hit, sim.ZoneTorso, g.ent.ID)
	if a.vitals.Health >= full {
		t.Error("a guard's round did not hurt a foe")
	}
}

// Guards aim at whom they may, fight raiders and each other, and spare their own.
func TestGuardsFight(t *testing.T) {
	s, url := newTestServer(t)
	_, id := joinClient(t, url, "one")
	a := published(s, id)
	pos, f := contestedSpot(t, s)
	standAt(s, a, pos, f, sim.Vec{})
	s.mu.Lock()
	defer s.mu.Unlock()
	s.sided, s.npcAI = true, nil // only these
	run := func(ticks int) {
		for range ticks {
			s.stepNPCs(s.tickNo)
			ev := []protocol.Event{}
			s.world.Step(sim.DT, sim.StepCtx{Events: &ev, World: s.world, Terrain: s.terrain, Along: s.inTheWay, DefOf: s.entityDef, Bodies: s.liveBodies(),
				HitBody: func(id, by uint32, st sim.Strike, z sim.Zone) { s.damagePlayer(id, st, z, by) }, Protect: s.protectEnt, Spares: s.spares})
			s.tickNo++
		}
	}
	a.vitals.InvulnTicks = 0
	g := putNPC(s, "npc.compact.guard", aside(s, pos, 14))
	run(60)
	if g.brain.TargetID != 0 || a.vitals.Health != 100 {
		t.Fatalf("a guard attacks a guest: %+v", g.brain)
	}
	a.with("league", nil)
	run(60)
	if g.brain.TargetID != a.id || a.vitals.Health == 100 {
		t.Fatalf("a guard leaves a member of another faction alone: %+v, health %d", g.brain, a.vitals.Health)
	}
	a.with("compact", nil)
	a.vitals.Health = 100
	run(20)
	own := a.vitals.Health

	mate := putNPC(s, "npc.compact.guard", aside(s, pos, 12))
	raider := putNPC(s, "npc.raider.guard", aside(s, pos, 24))
	died := false
	for range 60 {
		run(20)
		if raider.ent.Health <= 0 {
			died = true
			break
		}
	}
	if !died || raider.ent.Flags&protocol.FlagDowned != 0 {
		t.Fatalf("two guards do not kill a raider: %d", raider.ent.Health)
	}
	if g.ent.Health == 100 && mate.ent.Health == 100 {
		t.Error("the raider did not shoot back")
	}
	if g.ent.Health <= 0 && mate.ent.Health <= 0 {
		t.Error("one raider beat two guards")
	}
	_ = own
	if s.rivals(g.ent, mate.ent) || !s.spares(g.ent.ID, mate.ent) || s.spares(a.id, mate.ent) {
		t.Error("guards of one faction are in each other's way")
	}
	if len(a.allies.With) != 0 {
		t.Errorf("standing for what others killed: %v", a.allies.With)
	}

	// Nowhere else: without a world file nothing of this happens.
	s.sided = false
	if s.foesNow(s.npcCandidates()) != nil || s.spares(g.ent.ID, mate.ent) {
		t.Error("factions fight on a planet without a world file")
	}
}

func TestStandingForKills(t *testing.T) {
	s, url := newTestServer(t)
	_, id := joinClient(t, url, "one")
	_, id2 := joinClient(t, url, "two")
	a, b := published(s, id), published(s, id2)
	pos, f := contestedSpot(t, s)
	standAt(s, a, pos, f, sim.Vec{})
	standAt(s, b, aside(s, pos, 3), f, sim.Vec{})
	s.mu.Lock()
	defer s.mu.Unlock()
	s.sided = true
	a.with("compact", nil)
	hard := sim.Strike{Damage: 500, Type: "kinetic", Pen: 6}
	kill := func(def string) {
		n := putNPC(s, def, aside(s, pos, 12))
		for range 2 { // down, then dead
			s.hitEntLocked(a, "athletics", n.ent.ID, sim.Vec(n.ent.Pos), hard, sim.ZoneTorso)
			n.ent.Health = max(n.ent.Health, 1)
		}
	}
	want := func(what string, n int) {
		t.Helper()
		if got := a.allies.With["compact"]; got != n || len(a.allies.With) > 1 {
			t.Errorf("%s: %v, want %d", what, a.allies.With, n)
		}
	}
	kill("npc.league.guard")
	want("another's guard", 1)
	kill("npc.raider.guard")
	want("a raider", 2)
	kill("npc.grunt")
	want("nobody's", 2)
	kill("npc.compact.guard")
	want("one's own", -3)
	b.with("compact", nil)
	b.vitals.InvulnTicks = 0
	s.hurtPlayer(b.id, sim.Strike{Damage: 110, Type: "kinetic", Pen: 6}, sim.ZoneTorso, a.id, false, false)
	if !b.vitals.Downed() {
		t.Fatal("not down")
	}
	want("a member down", -8)
	s.hurtPlayer(b.id, hard, sim.ZoneTorso, a.id, true, false)
	want("and executed", -18)
	s.sided = false
	kill("npc.compact.guard")
	want("elsewhere", -18)
}

// Only the capitals are safe on the frontier, and each has whom the contract says.
func TestFrontierCapitals(t *testing.T) {
	reg, err := defs.LoadPlanet("conflict")
	if err != nil {
		t.Fatal(err)
	}
	var safe []string
	for id, z := range reg.Zones {
		if z.Security == "safe" {
			safe = append(safe, id)
		}
	}
	for zone, f := range map[string]string{"watch": "compact", "crossing": "league", "vigil": "assembly"} {
		for _, def := range []string{"npc." + f + ".recruiter", "npc." + f + ".quartermaster"} {
			if !slices.ContainsFunc(reg.Zones[zone].Entities, func(e defs.ZoneEntity) bool { return e.Def == def }) {
				t.Errorf("%s has no %s", zone, def)
			}
		}
	}
	slices.Sort(safe)
	if !slices.Equal(safe, []string{"crossing", "vigil", "watch"}) {
		t.Errorf("safe zones: %v", safe)
	}
}

func TestStandingTravels(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	fly := fly(t, r.url, "?mesh=1")
	c := r.haven.pilot()
	r.haven.mu.Lock()
	c.with("assembly", map[string]int{"assembly": 40})
	c.entity.Faction, c.standDirty = "assembly", true
	r.haven.mu.Unlock()
	r.launch(r.haven, up.Scale(2790), up, 40)
	fly.await(protocol.PhaseArrive, 1)
	n := r.space.pilot()
	if n == nil {
		t.Fatal("the pilot is not in space")
	}
	r.space.mu.Lock()
	if n.allies.Faction != "assembly" || n.allies.With["assembly"] != 40 || n.entity.Faction != "assembly" {
		t.Errorf("arrived with %+v", n.allies)
	}
	r.space.mu.Unlock()
	eventually(t, "Haven let go", func() bool { return r.haven.pilot() == nil })

	// Earned at Haven after it had left: it comes after it, onto the sheet and the row.
	var char string
	r.scan(&char, `SELECT character_id FROM player WHERE token = $1`, pilotToken)
	r.haven.structWriteMu.Lock()
	r.haven.meshWrite(nil, nil, lateGrant(char, map[string]int{"assembly": 1, "league": -5}))
	r.haven.structWriteMu.Unlock()
	eventually(t, "the late standing", func() bool {
		r.space.mu.Lock()
		defer r.space.mu.Unlock()
		return n.allies.With["assembly"] == 41 && n.allies.With["league"] == -5
	})
	if row := n.ident.Snapshot().Allegiance; row.Faction != "assembly" || row.With["assembly"] != 41 || row.With["league"] != -5 {
		t.Errorf("the row that is saved next: %+v", row)
	}
}

func lateGrant(char string, standing map[string]int) []mesh.Grant {
	return []mesh.Grant{{ID: rand.Text(), CharacterID: char, JSON: string(encodeJSON(meshXP{Standing: standing}))}}
}
