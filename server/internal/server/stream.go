// A mesh host behind gateways (docs/SERVER-MESH.md "Connections"): players
// come through one private, signed stream each, and a character outlives its
// connection for a while. Whoever opens the next stream for it carries on
// with the same body.
package server

import (
	"context"
	"errors"
	"io"
	"log"
	"net/http"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

const (
	// streamStay is how long a body stays in the world without a connection.
	streamStay = 10 * time.Second
	// streamQuiet is how long a stream says nothing before it counts as dead:
	// a playing client sends an input every tick.
	streamQuiet = 3 * time.Second
)

// StreamHandler serves gateways on a private listener, never on a public one.
// Call it after StartMesh and SetStore.
func (s *Server) StreamHandler(secret []byte) http.Handler {
	mux := http.NewServeMux()
	s.mu.Lock()
	s.mesh.secret = secret // from now on it can talk to the others
	s.mu.Unlock()
	var up websocket.Upgrader
	mux.HandleFunc("GET "+mesh.StreamPath, func(w http.ResponseWriter, r *http.Request) {
		var h mesh.Stream
		if err := mesh.Verify(secret, r.Header.Get(mesh.SignHeader), s.mesh.host.UID, &h); err != nil {
			http.Error(w, err.Error(), http.StatusForbidden)
			return
		}
		conn, err := up.Upgrade(w, r, nil)
		if err != nil {
			return
		}
		l := newLink(conn, r)
		l.stream, l.char, l.epoch, l.room = true, h.CharacterID, h.Epoch, h.Room
		l.travel, l.queue = r.URL.Query().Get("mesh") == "1", r.URL.Query().Get("queue") == "1"
		if h.Transfer == "" {
			s.serve(l, r)
			return
		}
		l.ahead = true
		waitAhead(l)
		c := &client{srv: s, done: make(chan struct{}), session: context.Background()}
		c.link.Store(l)
		go c.writer(l)
		if !s.ahead(c, h.Transfer, h.CharacterID) {
			c.notOwner()
			return
		}
		c.reader(l)
	})
	mux.HandleFunc("POST "+mesh.ReservePath, s.callHandler(secret, s.expect))
	mux.HandleFunc("POST "+mesh.CancelPath, s.callHandler(secret, whyNot(s.unexpect)))
	mux.HandleFunc("POST "+mesh.PreparePath, s.callHandler(secret, whyNot(s.prepare)))
	mux.HandleFunc("POST "+mesh.NeighboursPath, s.callHandler(secret, whyNot(s.hear)))
	mux.HandleFunc("POST "+mesh.EndPath, s.callHandler(secret, whyNot(s.endSessions)))
	mux.HandleFunc("POST "+mesh.IdlePath, s.serveIdlers(secret))
	mux.HandleFunc("POST "+mesh.GuestPath, func(w http.ResponseWriter, r *http.Request) {
		var g mesh.Guest
		body, err := io.ReadAll(io.LimitReader(r.Body, 4096))
		if err == nil {
			err = mesh.Verify(secret, string(body), s.mesh.host.UID, &g)
		}
		if err != nil || !s.Guests() || g.Token == "" {
			http.Error(w, "no guests", http.StatusForbidden)
			return
		}
		if token, err := s.store.TokenOf(r.Context(), g.Token); err == nil && token == "" {
			http.Error(w, "an old key", http.StatusForbidden)
			return
		}
		if err := s.createGuest(r.Context(), g.Token, g.Name); err != nil {
			log.Printf("mesh: a guest's row: %v", err)
			http.Error(w, "try again", http.StatusServiceUnavailable)
		}
	})
	return mux
}

// createGuest makes the row of a guest (dev fleets) unless there is one: a
// mesh save never inserts.
func (s *Server) createGuest(ctx context.Context, token, name string) error {
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	p := defaultPlayer(s.reg, token, SanitizeName(name, 0), s.StartPosition())
	p.Planet = s.mesh.place.ID
	if err := s.store.CreatePlayer(ctx, &p); err != nil {
		return err
	}
	s.StartVehicles(p)
	return nil
}

// notOwner tells a gateway to look for the character's host again. False:
// this is no gateway's stream.
func (c *client) notOwner() bool {
	l := c.link.Load()
	if l == nil || !l.stream {
		return false
	}
	c.closeCode(mesh.CloseNotOwner)
	c.teardown()
	return true
}

func (l *link) quiet() bool { return time.Since(time.Unix(0, l.last.Load())) >= streamQuiet }

func ended(c *client) bool {
	select {
	case <-c.done:
		return true
	default:
		return false
	}
}

// attach is a hello that came through a gateway. It fills in the token and
// says what to do: carry on with body, or join (nil, true). False: the
// connection is closed.
func (s *Server) attach(ctx context.Context, c *client, l *link, h *protocol.Hello) (body *client, ok bool) {
	if c.entity != nil || c.training != nil || c.seatToken != "" || h.Token != "" {
		c.fail() // a second hello, or a gateway that passes tokens on
		return nil, false
	}
	if h.ClientVer != protocol.VersionPhase29 {
		c.fail()
		return nil, false
	}
	one, cancel := context.WithTimeout(ctx, storeTimeout)
	token, err := s.mesh.host.Token(one, l.char)
	cancel()
	if errors.Is(err, mesh.ErrNoCharacter) {
		c.refuse()
		return nil, false
	}
	if err != nil {
		log.Printf("join: %v", err)
		c.fail()
		return nil, false
	}
	h.Token = token
	// A little longer than it takes to know that the other stream is dead.
	for patience := time.Now().Add(streamQuiet + 200*time.Millisecond); ; time.Sleep(50 * time.Millisecond) {
		s.mu.Lock()
		old := s.seats[token]
		if old == nil || s.closing {
			s.mu.Unlock()
			return nil, true
		}
		on := old.link.Load()
		switch {
		case old.frozen.Load():
			// Its crossing is being decided. Here or there: it is soon known.
		case old.ending || ended(old) || old.entity == nil && old.training == nil:
			// Its last save is under way, or it is still joining.
		case on != nil && !on.stream:
			// Somebody connected past the gateways: as without a mesh.
		case old.training != nil:
			if on.quiet() {
				on.close() // the room ends with its connection, and the seat is free
			}
		case old.ident.mesh == nil || old.ident.mesh.char.Epoch != l.epoch:
			s.mu.Unlock()
			c.notOwner() // the gateway read an older owner
			return nil, false
		case on == nil || on.quiet():
			s.takeOverLocked(old, l)
			old.session = c.session
			s.mu.Unlock()
			s.syncEquipped(old)
			s.offerBounty(old)
			logins.WithLabelValues("back").Inc()
			return old, true
		}
		s.mu.Unlock()
		if time.Now().After(patience) {
			c.refuseSeated()
			return nil, false
		}
	}
}

// takeOverLocked gives c's body the connection l and tells it everything, as
// a join does: whoever is there may be a freshly started game. Under s.mu.
func (s *Server) takeOverLocked(c *client, l *link) {
	on := c.link.Load()
	c.forgetConnection()
	c.link.Store(l)
	if on != nil {
		on.close()
	} else {
		close(c.hand)
	}
	c.send(msg{replay: append(append(s.joinFrames(c), lookFrames(c.entity)...), s.standingFrame(c))})
	c.partyTold = nil
	s.tellParty(c)
}

// forgetConnection drops what belonged to the last connection: its inputs and
// their numbers, and what it was already told. Under srv.mu.
func (c *client) forgetConnection() {
	c.inMu.Lock()
	c.inQ = nil
	c.input.Store(nil)
	c.ackSeq.Store(0)
	c.inMu.Unlock()
	c.cmdTicks = [sim.HistoryTicks]cmdTick{}
	c.gearSent = false
	c.buyback, c.pendingInvite = nil, 0
}

// outlive is called when connection l of a gateway has ended, by its reader.
// True: the body ends too, now. It is false when another connection has the
// body, at once or within streamStay. Who quits takes the body along, except
// out of a fight.
func (c *client) outlive(l *link, quit bool) bool {
	s := c.srv
	c.awaitCrossing()
	s.mu.Lock()
	if c.moved { // another host has the body, and leave does nothing
		s.mu.Unlock()
		return true
	}
	if c.link.Load() != l {
		s.mu.Unlock()
		l.close()
		return false
	}
	if quit && !s.inFight(c) || ended(c) || c.entity == nil || c.training != nil || s.closing {
		s.mu.Unlock()
		return true
	}
	c.link.Store(nil)
	hand := make(chan struct{})
	c.hand = hand
	_, owed := s.cancelChannel(c, "disconnect")
	c.forgetConnection()
	s.mu.Unlock()
	l.close()
	if owed != nil {
		c.ident.Mutate(func(p *store.Player) { sim.ReturnStacks(p, owed, s.reg) })
	}
	return c.linger(hand)
}

// linger keeps a body without a connection in the world for a while. False:
// another connection has it.
func (c *client) linger(hand chan struct{}) bool {
	s := c.srv
	stay := s.streamStay
	if stay == 0 {
		stay = streamStay
	}
	select {
	case <-hand:
		return false
	case <-c.done:
		return true
	case <-time.After(stay):
	}
	c.awaitCrossing()
	s.mu.Lock()
	defer s.mu.Unlock()
	if !c.moved && c.link.Load() != nil {
		return false
	}
	c.ending = true
	return true
}
