package server

import (
	"encoding/json"
	"io"
	"math"
	"net/http"
	"slices"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
)

// Players who have been idle for long make room while others wait
// (docs/PLAYER-LIMITS.md "Logging in"). The gateway knows who waits and picks;
// the host knows who is idle, warns them, and sends them away.

const (
	idleWarning = time.Minute
	// idleAgain: not picked for so long, the last warning is forgotten.
	idleAgain = 45 * time.Second
	idleText  = "Others are waiting to play, and you have been idle. Move, or you go back to the character select in a minute."
)

// stir notes that the player did something.
func (c *client) stir() { c.active.Store(time.Now().UnixMilli()) }

// sameLook: a look that moved by less, in each part, did not move. The client
// works it out every tick from where it stands, and it flickers by 1e-7.
const sameLook = 1e-4

// noteInput is stir, if in asks for anything else than the last input that did.
// Reader only.
func (c *client) noteInput(in protocol.Input) {
	was := c.lastInput
	in.Seq = 0
	same := true
	for i, v := range in.LookDir {
		same = same && math.Abs(float64(v-was.LookDir[i])) < sameLook
	}
	was.LookDir = in.LookDir
	if !same || in != was {
		c.lastInput = in
		c.stir()
	}
}

// idleFor is how long c has done nothing; 0 for who is on the way somewhere.
// Under s.mu.
func (s *Server) idleFor(c *client) time.Duration {
	i := slices.IndexFunc(s.worldEnts, func(e *sim.Ent) bool { return c.seatVehicle != 0 && e.ID == c.seatVehicle })
	if i >= 0 && sim.Vec(s.worldEnts[i].Vel).Len() > 0.5 || c.active.Load() == 0 {
		c.stir()
	}
	return time.Since(time.UnixMilli(c.active.Load()))
}

// idlers answers a gateway: who is idle here. Those it picked are warned, or
// sent away a minute after that.
func (s *Server) idlers(pick []string) []mesh.Idler {
	after := s.mesh.limits.Now().Idle
	warning := s.idleWarning
	if warning == 0 {
		warning = idleWarning
	}
	now := time.Now()
	idle := []mesh.Idler{}
	var away []*client
	s.mu.Lock()
	for _, c := range s.clients {
		d := s.idleFor(c)
		if after == 0 || d < after || c.link.Load() == nil || c.ident == nil || c.ident.mesh == nil {
			c.warned = time.Time{}
			continue
		}
		id := c.ident.mesh.char.ID
		idle = append(idle, mesh.Idler{ID: id, Seconds: d.Seconds()})
		if !slices.Contains(pick, id) {
			continue
		}
		if c.warned.IsZero() || now.Sub(c.picked) > idleAgain {
			c.warned = now
			c.send(msg{data: chatFrame(0, "SERVER", idleText)})
		} else if now.Sub(c.warned) >= warning {
			away = append(away, c)
		}
		c.picked = now
	}
	s.mu.Unlock()
	for _, c := range away {
		c.closeReason(protocol.CloseIdle, "idle")
		c.teardown()
	}
	return idle
}

func (s *Server) serveIdlers(secret []byte) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var q mesh.Idle
		body, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
		if err == nil {
			err = mesh.Verify(secret, string(body), s.mesh.host.UID, &q)
		}
		if err != nil {
			http.Error(w, err.Error(), http.StatusForbidden)
			return
		}
		_ = json.NewEncoder(w).Encode(s.idlers(q.Pick))
	}
}
