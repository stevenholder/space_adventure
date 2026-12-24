package server

// Parties on a mesh host (docs/SERVER-MESH.md "A party"): rows in the
// database, so that one lasts across a border and a lost connection. Every
// host with a member reads them again each second and after each change, and
// what it finds is what holds: nothing here changes a party in memory.

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"log"
	"time"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
)

const (
	// partyStay is how long a party keeps a member nobody plays (Q6).
	partyStay  = 2 * time.Minute
	partyEvery = time.Second
)

// meshPartyCmd answers party_respond and party_leave. No lock held.
func (s *Server) meshPartyCmd(c *client, req protocol.Cmd, reply func(uint8, []byte) protocol.CmdResult, refuse func(string) protocol.CmdResult) protocol.CmdResult {
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	charOf := func(c *client) string {
		if c == nil || c.ident == nil || c.ident.mesh == nil {
			return "" // a connection without a character
		}
		return c.ident.mesh.char.ID
	}
	var err error
	switch req.Opcode {
	case protocol.OpPartyRespond:
		var body struct {
			Accept bool `json:"accept"`
		}
		if !decodeStrict(req.Data, &body) {
			return reply(protocol.StatusMalformed, nil)
		}
		s.mu.Lock()
		asked := c.pendingInvite
		c.pendingInvite = 0
		with, who := charOf(s.clients[asked]), charOf(c)
		s.mu.Unlock()
		switch {
		case asked == 0:
			return refuse("no_invite")
		case !body.Accept:
			return reply(protocol.StatusOK, nil)
		case with == "" || who == "":
			return refuse("inviter_gone")
		}
		err = s.mesh.host.JoinParty(ctx, with, who)
	case protocol.OpPartyLeave:
		s.mu.Lock()
		in := c.party != nil
		s.mu.Unlock()
		if !in {
			return refuse("no_party")
		}
		err = s.mesh.host.LeaveParty(ctx, charOf(c))
	default:
		return reply(protocol.StatusUnknownOpcode, nil)
	}
	switch {
	case errors.Is(err, mesh.ErrPartyFull):
		return refuse("party_full")
	case errors.Is(err, mesh.ErrNoCharacter):
		return refuse("inviter_gone")
	case err != nil:
		log.Printf("party: %v", err)
		return refuse("unavailable")
	}
	s.refreshParties()
	return reply(protocol.StatusOK, nil)
}

// partyUpkeep follows what other hosts and connections do to parties.
func (s *Server) partyUpkeep(ctx context.Context) {
	every := time.NewTicker(partyEvery)
	defer every.Stop()
	for n := 1; ; n++ {
		select {
		case <-ctx.Done():
			return
		case <-every.C:
		}
		if !s.mesh.live() {
			continue
		}
		if n%5 == 0 {
			s.mu.Lock()
			keep := s.mesh.partyStay
			s.mu.Unlock()
			one, cancel := context.WithTimeout(ctx, storeTimeout)
			if err := s.mesh.host.SweepParties(one, keep); err != nil && ctx.Err() == nil {
				log.Printf("party: %v", err)
			}
			cancel()
		}
		s.refreshParties()
	}
}

// refreshParties makes the parties of everyone here what the database says.
// No lock held.
func (s *Server) refreshParties() {
	if s.mesh == nil {
		return
	}
	s.mesh.partyMu.Lock()
	defer s.mesh.partyMu.Unlock()
	here := map[string]*client{}
	var chars []string
	s.mu.Lock()
	for _, c := range s.clients {
		if c.ident != nil && c.ident.mesh != nil {
			here[c.ident.mesh.char.ID] = c
			chars = append(chars, c.ident.mesh.char.ID)
		}
	}
	s.mu.Unlock()
	if len(chars) == 0 {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	parties, err := s.mesh.host.Parties(ctx, chars)
	if err != nil {
		if !s.mesh.dead.Load() {
			log.Printf("party: %v", err) // they stay as they were
		}
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	in := map[*client]*party{}
	for id, roster := range parties {
		p := &party{id: id, roster: roster}
		for _, m := range roster {
			if c := here[m.CharacterID]; c != nil && s.clients[c.id] == c {
				p.members = append(p.members, c)
				in[c] = p
			}
		}
	}
	for _, c := range here {
		if s.clients[c.id] == c {
			c.party = in[c]
			s.tellParty(c)
		}
	}
}

// tellParty sends c its party's roster, if that is news. Under s.mu.
func (s *Server) tellParty(c *client) {
	var f []byte
	if c.party != nil {
		f = s.rosterFrame(c.party)
	}
	if bytes.Equal(f, c.partyTold) {
		return
	}
	c.partyTold = f
	if f == nil {
		f = partyUpdateFrame(nil)
	}
	c.send(msg{data: f})
}

// rosterFrame is party_update with everybody in it: an id only for those this
// host shows, the place of those in another, and away for those nobody plays.
func (s *Server) rosterFrame(p *party) []byte {
	type row struct {
		ID    uint32 `json:"id"`
		Name  string `json:"name"`
		Place string `json:"place,omitempty"`
		Away  bool   `json:"away,omitempty"`
	}
	ids := map[string]uint32{}
	for _, g := range s.mesh.ghosts {
		for _, r := range g.riders {
			ids[r.Char] = r.id
		}
	}
	for _, c := range p.members {
		ids[c.ident.mesh.char.ID] = c.id
	}
	rows := make([]row, 0, len(p.roster))
	for _, m := range p.roster {
		r := row{ID: ids[m.CharacterID], Name: SanitizeName(m.Name, 0), Away: !m.Online}
		if m.Place != s.mesh.place.ID {
			r.Place = m.Place
		}
		rows = append(rows, r)
	}
	data, _ := json.Marshal(map[string]any{"members": rows})
	return protocol.EncodeEvent(protocol.Event{EventID: protocol.EventPartyUpdate, Data: data})
}
