package server

// The award engine over the wire (C78's core): sprinting trains Athletics,
// buying trains Commerce, damage trains Marksmanship, discovery pays Recon
// once ever, events batch and carry levels, and the sheet answers OpSkills
// with everything persisted.

import (
	"encoding/json"
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/store"
)

func norm3f(v [3]float32) [3]float32 {
	l := float32(sqrt64(float64(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])))
	if l < 1e-9 {
		return v
	}
	return [3]float32{v[0] / l, v[1] / l, v[2] / l}
}

type xpEvent struct {
	Skill   string `json:"skill"`
	XP      int64  `json:"xp"`
	Level   int    `json:"level"`
	NextAt  int64  `json:"next_at"`
	Leveled bool   `json:"leveled"`
}

func TestSkillAwards(t *testing.T) {
	s, url := newTestServer(t)
	if err := s.SetStart("credits=1000"); err != nil { // Phase 22: new characters start broke
		t.Fatal(err)
	}
	a := joinPlayer(t, url, "A")

	// Sprint a real distance first: the shop is 3.6 m from spawn, and
	// Athletics pays per WHOLE 10 m. Three seconds of sprinting one way
	// banks ~20 m before walking back to the counter.
	qm := a.findSpawnByDef(t, "npc.mira")

	// Commerce first, on the proven pattern: walk in and buy (1 XP per 5 cr).
	walkToNPC(t, a, qm)
	a.cmdOK(t, 1, protocol.OpShopBuy, fmt.Sprintf(`{"npc":%d,"item":"weapon.sidearm","qty":1}`, qm)) // Phase 33: the vendor's gun

	// Athletics: sprint a few seconds in the open (paid per whole 10 m).
	for i := 0; i < 80; i++ {
		a.ws.sendFrame(t, protocol.EncodeInput(protocol.Input{
			MoveY: 1, LookDir: [3]float32{1, 0, 0},
			ActionMask: protocol.ActionSprint, Seq: uint16(100 + i),
		}))
		time.Sleep(50 * time.Millisecond)
	}

	// The sweep flushes within a second; collect skill_xp events until both
	// skills have reported (spawn is inside the spawn zone, not a POI, so
	// no recon discovery fires here — the camp is 271 m away).
	deadline := time.Now().Add(5 * time.Second)
	got := map[string]xpEvent{}
	for time.Now().Before(deadline) {
		ev := a.event(t, protocol.EventSkillXP)
		var x xpEvent
		if err := json.Unmarshal(ev.Data, &x); err != nil {
			t.Fatal(err)
		}
		got[x.Skill] = x
		if _, ok := got["athletics"]; ok {
			if _, ok := got["commerce"]; ok {
				break
			}
		}
	}
	ath, commerce := got["athletics"], got["commerce"]
	if ath.XP <= 0 {
		t.Fatalf("athletics xp = %d, want > 0 (sprinted to the shop)", ath.XP)
	}
	// The price is data (Phase 22 moved it); 1 XP per 5 cr moved.
	var price int64
	for _, st := range s.reg.NPCs["npc.mira"].Stock {
		if st.Item == "weapon.sidearm" && st.Skin == "" {
			price = st.Price
		}
	}
	if want := price / 5; price == 0 || commerce.XP != want {
		t.Fatalf("commerce xp = %d, want %d (%d cr at 1/5)", commerce.XP, want, price)
	}
	if ath.Level < 1 || ath.NextAt <= ath.XP {
		t.Fatalf("athletics event shape: %+v", ath)
	}

	// The sheet agrees with the events.
	r := a.cmdOK(t, 2, protocol.OpSkills, `{}`)
	var sheet struct {
		XP     map[string]int64 `json:"xp"`
		Levels map[string]int   `json:"levels"`
	}
	if err := json.Unmarshal(r.Data, &sheet); err != nil {
		t.Fatal(err)
	}
	if sheet.XP["commerce"] != commerce.XP {
		t.Fatalf("sheet commerce = %d, want %d", sheet.XP["commerce"], commerce.XP)
	}
	// >=, not ==: a sweep can flush more sprint metres between the last
	// event we read and the sheet query.
	if sheet.XP["athletics"] < ath.XP {
		t.Fatalf("sheet athletics = %d, below the %d we already saw", sheet.XP["athletics"], ath.XP)
	}
	if len(sheet.Levels) != len(s.reg.Skills) {
		t.Fatalf("levels for %d skills, want all %d", len(sheet.Levels), len(s.reg.Skills))
	}
}

// A sale trains Commerce, taking it back does not.
func TestBuybackTrainsNothing(t *testing.T) {
	s, url := newTestServer(t)
	a := joinPlayer(t, url, "A")
	shop := a.findSpawnByDef(t, "npc.mira")
	walkToNPC(t, a, shop)
	s.mu.Lock()
	c := s.clients[a.id]
	s.mu.Unlock()
	give(c, store.Stack{Item: "mat.ore.iron", Qty: 50})
	xp := func(seq uint16) int64 {
		time.Sleep(1200 * time.Millisecond) // the flush of the awards
		var sheet struct {
			XP map[string]int64 `json:"xp"`
		}
		if err := json.Unmarshal(a.cmdOK(t, seq, protocol.OpSkills, `{}`).Data, &sheet); err != nil {
			t.Fatal(err)
		}
		return sheet.XP["commerce"]
	}
	a.cmdOK(t, 1, protocol.OpShopSell, fmt.Sprintf(`{"npc":%d,"item":"mat.ore.iron","qty":50}`, shop))
	sold := xp(2)
	a.cmdOK(t, 3, protocol.OpShopBuyback, fmt.Sprintf(`{"npc":%d,"item":"mat.ore.iron"}`, shop))
	if after := xp(4); sold == 0 || after != sold {
		t.Fatalf("commerce %d after the sale, %d after the buyback", sold, after)
	}
}
