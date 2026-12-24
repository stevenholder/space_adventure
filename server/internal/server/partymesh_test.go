package server

import (
	"encoding/json"
	"fmt"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/protocol"
)

func rosterText(data []byte) string {
	var v struct {
		Members []struct {
			ID    uint32
			Name  string
			Place string
			Away  bool
		}
	}
	if err := json.Unmarshal(data, &v); err != nil {
		return err.Error()
	}
	var out []string
	for _, m := range v.Members {
		s := m.Name
		if m.ID != 0 {
			s += fmt.Sprintf("@%d", m.ID)
		}
		if m.Place != "" {
			s += ">" + m.Place
		}
		if m.Away {
			s += "-"
		}
		out = append(out, s)
	}
	return strings.Join(out, " ")
}

func (f *flyer) wantParty(what, want string) {
	f.t.Helper()
	got := ""
	for end := time.Now().Add(12 * time.Second); time.Now().Before(end); time.Sleep(20 * time.Millisecond) {
		f.mu.Lock()
		got = f.party
		f.mu.Unlock()
		if got == want {
			return
		}
	}
	f.t.Fatalf("%s: the party is %q, want %q", what, got, want)
}

func (f *flyer) quit() {
	f.wmu.Lock()
	defer f.wmu.Unlock()
	f.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""), time.Now().Add(time.Second))
}

// A party stays one across a border, through a lost connection and a new
// login, and ends when somebody has been away too long.
func TestPartyAcrossPlaces(t *testing.T) {
	r := newTravelRig(t, MeshOptions{})
	for _, s := range []*sector{r.haven, r.space} {
		s.mu.Lock()
		s.mesh.partyStay = 4 * time.Second
		s.mu.Unlock()
	}
	r.character("tok-wren", "Wren", "haven")
	f, w := fly(t, r.url, "?mesh=1"), flyAs(t, r.url, "?mesh=1", "tok-wren", "Wren")
	cmd := func(x *flyer, op uint16, body string) {
		x.send(protocol.EncodeCmd(protocol.Cmd{Seq: 1, Opcode: op, Data: []byte(body)}))
	}
	cmd(f, protocol.OpPartyInvite, fmt.Sprintf(`{"target":%d}`, w.id))
	eventually(t, "the invitation", func() bool {
		c := r.haven.player("tok-wren")
		r.haven.mu.Lock()
		defer r.haven.mu.Unlock()
		return c.pendingInvite != 0
	})
	cmd(w, protocol.OpPartyRespond, `{"accept":true}`)
	both := fmt.Sprintf("Kade@%d Wren@%d", f.id, w.id)
	f.wantParty("Kade", both)
	w.wantParty("Wren", both)

	// Kade leaves. Wren still has the ship, and so its pilot, in sight.
	at := f.id
	r.launch(r.haven, up.Scale(r.haven.mesh.here.Leave-60), up, 40)
	f.await(protocol.PhaseArrive, 1)
	w.wantParty("Kade is in space", fmt.Sprintf("Kade@%d>space Wren@%d", at, w.id))
	f.mu.Lock()
	id := f.id
	f.mu.Unlock()
	f.wantParty("Wren is at Haven", fmt.Sprintf("Kade@%d Wren>haven", id))
	r.launch(r.space, offset().Add(up.Scale(r.haven.mesh.here.Leave+1000)), up, 40)
	w.wantParty("Kade is out of sight", fmt.Sprintf("Kade>space Wren@%d", w.id))

	// Wren quits, and is back in time.
	w.quit()
	f.wantParty("Wren has quit", fmt.Sprintf("Kade@%d Wren>haven-", id))
	w = flyAs(t, r.url, "?mesh=1", "tok-wren", "Wren")
	w.wantParty("Wren is back", fmt.Sprintf("Kade>space Wren@%d", w.id))
	f.wantParty("Wren is back", fmt.Sprintf("Kade@%d Wren>haven", id))

	// And too late.
	w.quit()
	f.wantParty("Wren was away too long", "")
	r.space.mu.Lock()
	defer r.space.mu.Unlock()
	for _, c := range r.space.clients {
		if c.party != nil {
			t.Error("Kade is in a party of one")
		}
	}
}
