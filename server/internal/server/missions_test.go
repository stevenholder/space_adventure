package server

// Mission cmd surface over the real wire (C73's cmd half): board listing
// with the starter filter, accept/duplicate/abandon, turn-in refusals, and
// the range gate. Kill and scout progress ride live tests (t32) — they need
// a fight and a walk; the cmd rules are provable here.

import (
	"encoding/json"
	"fmt"
	"maps"
	"testing"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

// walkToNPC drives the player into interact range of the NPC, re-reading
// both positions from live snapshots each step — spawn stands 3.6 m from
// the quartermaster and interact_dist is 3.0 (the t14 lesson), and a blind
// timed walk overshoots.
func walkToNPC(t *testing.T, c *pClient, npc uint32) {
	walkToNPCFrom(t, c, npc, 1)
}

// walkToNPCFrom lets a test that already burned input seqs keep counting
// up — the server ignores stale sequence numbers, so restarting at 1 after
// sixty sprint inputs walks nowhere.
func walkToNPCFrom(t *testing.T, c *pClient, npc uint32, seqStart uint16) {
	t.Helper()
	seq := seqStart
	for i := 0; i < 60; i++ {
		me := c.posOf(t, c.id)
		to := c.posOf(t, npc)
		d := [3]float32{to[0] - me[0], to[1] - me[1], to[2] - me[2]}
		l := float32(0)
		for _, v := range d {
			l += v * v
		}
		dist := float32(sqrt64(float64(l)))
		if l > 0 {
			for j := range d {
				d[j] /= dist
			}
		}
		if dist < 2.4 {
			c.ws.sendFrame(t, protocol.EncodeInput(protocol.Input{LookDir: d, Seq: seq}))
			time.Sleep(120 * time.Millisecond)
			return
		}
		c.ws.sendFrame(t, protocol.EncodeInput(protocol.Input{MoveY: 1, LookDir: d, Seq: seq}))
		seq++
		time.Sleep(50 * time.Millisecond)
	}
	t.Fatal("never reached the NPC")
}

func sqrt64(v float64) float64 {
	x := v
	for i := 0; i < 32; i++ {
		x = (x + v/x) / 2
	}
	return x
}

// findSpawnByDef waits for the spawn frame naming an archetype and returns
// its entity id.
func (c *pClient) findSpawnByDef(t *testing.T, def string) uint32 {
	t.Helper()
	for i := 0; i < 500; i++ {
		typ, payload := c.ws.next(t)
		if typ != protocol.MsgSpawn {
			continue
		}
		sp, err := protocol.DecodeSpawn(payload)
		if err != nil {
			t.Fatal(err)
		}
		if string(sp.Data) == def {
			return sp.EntityID
		}
	}
	t.Fatalf("no spawn for %s", def)
	return 0
}

// posOf reads snapshots until the entity's position appears.
func (c *pClient) posOf(t *testing.T, id uint32) [3]float32 {
	t.Helper()
	for i := 0; i < 500; i++ {
		payload := c.ws.nextOf(t, protocol.MsgSnapshot)
		snap, err := protocol.DecodeSnapshot(payload)
		if err != nil {
			t.Fatal(err)
		}
		for _, e := range snap.Entities {
			if e.ID == id {
				return e.Pos
			}
		}
	}
	t.Fatalf("entity %d never in a snapshot", id)
	return [3]float32{}
}

func TestMissionCmdSurface(t *testing.T) {
	_, url := newTestServer(t)
	a := joinPlayer(t, url, "A")
	qm := a.findSpawnByDef(t, "npc.quartermaster")
	walkToNPC(t, a, qm)

	// The quartermaster is a STARTER board: it lists only the starter
	// missions (mission.first_scrap, mission.cull.wild,
	// mission.scout.outpost). An accept is checked against any board in
	// range, not against the list, so the board-only mission.cull below is
	// still accepted standing here.
	r := a.cmdOK(t, 1, protocol.OpMissionList, fmt.Sprintf(`{"npc":%d}`, qm))
	var list struct {
		Offers []struct {
			ID      string `json:"id"`
			Starter bool   `json:"starter"`
		} `json:"offers"`
	}
	if err := json.Unmarshal(r.Data, &list); err != nil {
		t.Fatal(err)
	}
	if len(list.Offers) == 0 {
		t.Fatal("no offers from the quartermaster")
	}
	for _, o := range list.Offers {
		if !o.Starter {
			t.Fatalf("quartermaster offered non-starter %s", o.ID)
		}
	}

	// Accept, duplicate-accept, abandon, re-abandon.
	a.cmdOK(t, 2, protocol.OpMissionAccept, `{"id":"mission.cull"}`)
	if r := a.cmd(t, 3, protocol.OpMissionAccept, `{"id":"mission.cull"}`); r.Status != protocol.StatusRefused {
		t.Fatalf("duplicate accept: status %d, want refused", r.Status)
	}
	a.cmdOK(t, 4, protocol.OpMissionAbandon, `{"id":"mission.cull"}`)
	if r := a.cmd(t, 5, protocol.OpMissionAbandon, `{"id":"mission.cull"}`); r.Status != protocol.StatusRefused {
		t.Fatalf("re-abandon: status %d, want refused", r.Status)
	}

	// Turn-in gates: a kill mission is not a fetch; a fetch without the
	// items refuses not_enough.
	a.cmdOK(t, 6, protocol.OpMissionAccept, `{"id":"mission.cull"}`)
	if r := a.cmd(t, 7, protocol.OpMissionTurnin, fmt.Sprintf(`{"npc":%d,"id":"mission.cull"}`, qm)); r.Status != protocol.StatusRefused {
		t.Fatalf("turnin kill mission: status %d, want refused", r.Status)
	}
	a.cmdOK(t, 8, protocol.OpMissionAccept, `{"id":"mission.salvage"}`)
	r = a.cmd(t, 9, protocol.OpMissionTurnin, fmt.Sprintf(`{"npc":%d,"id":"mission.salvage"}`, qm))
	var why struct {
		Reason string `json:"reason"`
	}
	json.Unmarshal(r.Data, &why)
	// A fresh character starts with an empty bag (Phase 22), so on this
	// bare server the turn-in is refused not_enough. With a seeded start
	// (SA_START cells, as kind runs) it would succeed and pay instead; both
	// outcomes are checked.
	if r.Status == protocol.StatusOK {
		ev := a.event(t, protocol.EventMissionComplete)
		var done struct {
			ID string `json:"id"`
		}
		json.Unmarshal(ev.Data, &done)
		if done.ID != "mission.salvage" {
			t.Fatalf("complete event for %s, want mission.salvage", done.ID)
		}
	} else if why.Reason != "not_enough" {
		t.Fatalf("fetch turnin: status %d reason %q", r.Status, why.Reason)
	}

	// Unknown mission and the bounty stub.
	if r := a.cmd(t, 10, protocol.OpMissionAccept, `{"id":"mission.nope"}`); r.Status != protocol.StatusNotFound {
		t.Fatalf("unknown mission: status %d, want not found", r.Status)
	}
	if r := a.cmd(t, 11, protocol.OpMissionAccept, `{"id":"mission.bounty.warlord"}`); r.Status != protocol.StatusRefused {
		t.Fatalf("bounty stub: status %d, want refused", r.Status)
	}

	// A board list against something that is not a board.
	tgt := uint32(1048583) // a range target id, definitely not a board
	if r := a.cmd(t, 12, protocol.OpMissionList, fmt.Sprintf(`{"npc":%d}`, tgt)); r.Status != protocol.StatusRefused &&
		r.Status != protocol.StatusNotFound {
		t.Fatalf("list at a target: status %d, want refused/notfound", r.Status)
	}
}

// Sharing: a holder pushes a quest to party members who lack it; the
// recipient gets the full template (they may never have seen a board), a
// re-share reaches nobody, bounties refuse, and the partyless refuse.
func TestMissionShare(t *testing.T) {
	_, url := newTestServer(t)
	a := joinPlayer(t, url, "A")
	b := joinPlayer(t, url, "B")

	// No party yet: sharing has nobody to reach.
	qm := a.findSpawnByDef(t, "npc.quartermaster")
	walkToNPC(t, a, qm)
	a.cmdOK(t, 1, protocol.OpMissionAccept, `{"id":"mission.cull"}`)
	if r := a.cmd(t, 2, protocol.OpMissionShare, `{"id":"mission.cull"}`); r.Status != protocol.StatusRefused {
		t.Fatalf("partyless share: status %d, want refused", r.Status)
	}

	// Party up, share, and the recipient hears the full template.
	b.awaitPublished(t)
	a.cmdOK(t, 3, protocol.OpPartyInvite, fmt.Sprintf(`{"target":%d}`, b.id))
	b.event(t, protocol.EventPartyInvited)
	b.cmdOK(t, 4, protocol.OpPartyRespond, `{"accept":true}`)
	r := a.cmdOK(t, 5, protocol.OpMissionShare, `{"id":"mission.cull"}`)
	var res struct {
		Shared int `json:"shared"`
	}
	json.Unmarshal(r.Data, &res)
	if res.Shared != 1 {
		t.Fatalf("shared = %d, want 1", res.Shared)
	}
	ev := b.event(t, protocol.EventMissionShared)
	var got struct {
		From    string `json:"from"`
		Mission struct {
			ID     string `json:"id"`
			Name   string `json:"name"`
			Count  int    `json:"count"`
			Reward int64  `json:"reward"`
		} `json:"mission"`
	}
	if err := json.Unmarshal(ev.Data, &got); err != nil {
		t.Fatal(err)
	}
	if got.Mission.ID != "mission.cull" || got.Mission.Name == "" || got.Mission.Count == 0 {
		t.Fatalf("shared template = %+v, want the full mission.cull row", got.Mission)
	}

	// Everyone has it now: a re-share reaches nobody.
	r = a.cmdOK(t, 6, protocol.OpMissionShare, `{"id":"mission.cull"}`)
	json.Unmarshal(r.Data, &res)
	if res.Shared != 0 {
		t.Fatalf("re-share = %d, want 0", res.Shared)
	}

	// A mission the sharer does not hold, and the bounty, both refuse.
	if r := a.cmd(t, 7, protocol.OpMissionShare, `{"id":"mission.gunners"}`); r.Status != protocol.StatusRefused {
		t.Fatalf("share unheld: status %d, want refused", r.Status)
	}
	if r := a.cmd(t, 8, protocol.OpMissionShare, `{"id":"mission.bounty.warlord"}`); r.Status != protocol.StatusRefused {
		t.Fatalf("share bounty: status %d, want refused", r.Status)
	}
}

// A mission with a cooldown pays once per cooldown: a player who completed it
// can neither take it again nor be handed it by a party member before that.
func TestMissionCooldown(t *testing.T) {
	s, url := newTestServer(t)
	a := joinPlayer(t, url, "A")
	b := joinPlayer(t, url, "B")
	qm := a.findSpawnByDef(t, "npc.quartermaster")
	walkToNPC(t, a, qm)
	s.mu.Lock()
	ca := s.clients[a.id]
	poi := terrain.Normalize(ca.entity.State.Pos)
	s.reg.Zones = maps.Clone(s.reg.Zones)
	s.reg.Missions = maps.Clone(s.reg.Missions)
	z := defs.Zone{OriginDir: [3]float64(poi)} // everybody stands in it
	s.reg.Zones["test.here"] = z
	s.reg.Missions["mission.test.scout"] = defs.Mission{ID: "mission.test.scout", Type: "scout", Poi: "test.here", Reward: 75, Board: true, CooldownMinutes: 10}
	s.mu.Unlock()
	const job = `{"id":"mission.test.scout"}`
	state := func(c *client) (st store.MissionState, credits int64) {
		c.ident.Mutate(func(p *store.Player) { st, credits = *missionState(p, "mission.test.scout"), p.Credits })
		return st, credits
	}
	_, before := state(ca)

	a.cmdOK(t, 1, protocol.OpMissionAccept, job)
	eventually(t, "the scout is paid", func() bool { st, _ := state(ca); return st.Done == 1 })
	if _, credits := state(ca); credits != before+75 {
		t.Fatalf("paid %d", credits-before)
	}
	r := a.cmd(t, 2, protocol.OpMissionAccept, job)
	var why struct {
		Reason  string  `json:"reason"`
		ReadyIn float64 `json:"ready_in"`
	}
	json.Unmarshal(r.Data, &why)
	if r.Status != protocol.StatusRefused || why.Reason != "cooldown" || why.ReadyIn < 590 || why.ReadyIn > 600 {
		t.Fatalf("a second time: status %d %s", r.Status, r.Data)
	}

	// B holds it and shares: not with A, who still waits.
	b.awaitPublished(t)
	a.cmdOK(t, 3, protocol.OpPartyInvite, fmt.Sprintf(`{"target":%d}`, b.id))
	b.event(t, protocol.EventPartyInvited)
	b.cmdOK(t, 1, protocol.OpPartyRespond, `{"accept":true}`)
	s.mu.Lock()
	cb := s.clients[b.id]
	s.mu.Unlock()
	hold := func() { cb.ident.Mutate(func(p *store.Player) { missionState(p, "mission.test.scout").Active = true }) }
	hold() // no sweep looks at it: the target is not in B's cache
	if r := b.cmdOK(t, 2, protocol.OpMissionShare, job); string(r.Data) != `{"shared":0}` {
		t.Fatalf("shared into the cooldown: %s", r.Data)
	}

	// The time is up.
	ca.ident.Mutate(func(p *store.Player) { missionState(p, "mission.test.scout").ReadyMs = time.Now().UnixMilli() - 1 })
	if r := b.cmdOK(t, 3, protocol.OpMissionShare, job); string(r.Data) != `{"shared":1}` {
		t.Fatalf("after the cooldown: %s", r.Data)
	}
	eventually(t, "the scout is paid again", func() bool { st, _ := state(ca); return st.Done == 2 })
}
