package server

import (
	"context"
	"encoding/json"
	"fmt"
	"testing"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// A second arrival can stay on the pad while the first pilot walks to Vex.
// After a restart Vex must still show the pilot's chosen job as active.
func TestHavenMissionReturn(t *testing.T) {
	ctx := context.Background()
	st := openTestStore(t)
	start := func() (*Server, string) {
		t.Helper()
		s, err := NewHaven()
		if err != nil {
			t.Fatal(err)
		}
		return serveStrictWorld(t, s, st, false)
	}
	s, url := start()
	join := func(name string) *wsClient {
		t.Helper()
		p := store.Player{Token: name, Name: name, AccountID: "owner" + name, Planet: s.Place()}
		if err := st.CreateTrainee(ctx, &p); err != nil {
			t.Fatal(err)
		}
		if err := st.SaveTraining(ctx, name, 0, store.Training{Step: "skipped"}); err != nil {
			t.Fatal(err)
		}
		ws, _ := stationJoin(t, url, name)
		return ws
	}
	public := func(ws *wsClient) *pClient {
		t.Helper()
		ack, err := protocol.DecodeHelloAck(ws.nextOf(t, protocol.MsgHelloAck))
		if err != nil {
			t.Fatal(err)
		}
		return &pClient{ws: ws, id: ack.EntityID}
	}
	position := func(c *pClient) sim.Vec {
		t.Helper()
		p := c.posOf(t, c.id)
		return sim.Vec{float64(p[0]), float64(p[1]), float64(p[2])}
	}

	a, b := join("Alba"), join("Bex")
	stationSend(t, a, stationRequest{Action: "board"})
	stationSend(t, b, stationRequest{Action: "board"})
	pilot, idle := public(a), public(b)
	visit := func(c *pClient, active bool) (sim.Vec, uint32) {
		t.Helper()
		vex := c.findSpawnByDef(t, "npc.quartermaster")
		pad := position(c)
		c.awaitPublished(t)
		walkToNPC(t, c, vex)
		board := c.cmdOK(t, 1, protocol.OpMissionList, fmt.Sprintf(`{"npc":%d}`, vex))
		var list struct {
			Offers []struct{ ID string }
			State  map[string]store.MissionState
		}
		if err := json.Unmarshal(board.Data, &list); err != nil {
			t.Fatal(err)
		}
		offers := map[string]bool{}
		for _, offer := range list.Offers {
			offers[offer.ID] = true
		}
		if !offers["mission.first_scrap"] || !offers["mission.cull.wild"] {
			t.Fatalf("missing starter activity at Vex: %s", board.Data)
		}
		if list.State["mission.first_scrap"].Active != active || list.State["mission.cull.wild"].Active {
			t.Fatalf("unexpected mission state at Vex: %+v", list.State)
		}
		return pad, vex
	}
	other := position(idle)
	pad, vex := visit(pilot, false)
	if pad.Sub(other).Len() < 2*sim.BodyRadius {
		t.Fatal("arrivals overlap")
	}
	const job = `{"id":"mission.first_scrap"}`
	pilot.cmdOK(t, 2, protocol.OpMissionAccept, job)
	if pilot.cmd(t, 3, protocol.OpShopList, fmt.Sprintf(`{"npc":%d}`, vex)).Status == protocol.StatusOK {
		t.Fatal("mission contact opened a shop")
	}
	stop := position(pilot)
	if stop.Sub(pad).Len() < 1 || s.OnlineCount() != 2 {
		t.Fatal("expected a walk away from the pad with both players online")
	}
	a.conn.Close()
	b.conn.Close()
	waitRelease(t, s, "Alba")
	waitRelease(t, s, "Bex")
	s.CloseAll()

	next, addr := start()
	back := public(hello(t, addr, "Alba", "ignored"))
	visit(back, true)
	journal := back.cmdOK(t, 2, protocol.OpMissionList, `{"npc":0}`)
	var personal struct{ Offers []struct{ ID string } }
	if err := json.Unmarshal(journal.Data, &personal); err != nil || len(personal.Offers) != 1 || personal.Offers[0].ID != "mission.first_scrap" {
		t.Fatalf("journal after rejoin: %s", journal.Data)
	}
	back.ws.conn.Close()
	waitRelease(t, next, "Alba")
	peer, err := st.GetPlayer(ctx, "Bex")
	if err != nil {
		t.Fatal(err)
	}
	if m := peer.Missions["mission.first_scrap"]; m != nil && m.Active {
		t.Fatal("idle pilot inherited the other player's job")
	}
}
