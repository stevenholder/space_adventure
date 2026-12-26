package server

import (
	"context"
	"errors"
	"log"
	"time"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// Site is what the account site needs of a mesh when it runs in a process of
// its own (docs/SERVER-MESH.md "The account site"): the start of a new
// character, and the hosts, to end the session of one that is edited.
type Site struct {
	reg    *defs.Registry
	spawn  [3]float64
	store  *store.Store
	db     *mesh.DB
	secret []byte
}

// NewSite is for a mesh whose new characters start on reg's planet.
func NewSite(reg *defs.Registry, st *store.Store, db *mesh.DB, secret []byte) *Site {
	return &Site{reg: reg, spawn: sim.SpawnState(defs.BuildTerrain(reg)).Pos, store: st, db: db, secret: secret}
}

// NewPlayer is a new character as it starts.
func (s *Site) NewPlayer(token, name string) store.Player {
	return defaultPlayer(s.reg, token, name, s.spawn)
}

// StartVehicles gives a character made just now what SA_START says.
func (s *Site) StartVehicles(p store.Player) { startVehicleRows(s.reg, s.store, p) }

// Online is how many players the hosts have.
func (s *Site) Online() int {
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	n, err := mesh.Online(ctx, s.store.DB)
	if err != nil {
		log.Printf("account site: players online: %v", err)
	}
	return n
}

// EditCharacter is Server.EditCharacter without a host of its own.
func (s *Site) EditCharacter(ctx context.Context, token, name, hair, skin, suit, bodyID string) error {
	return editCharacter(ctx, s.db, func(ctx context.Context, at mesh.Route) error {
		return endSession(ctx, s.secret, at)
	}, token, name, hair, skin, suit, bodyID)
}

// EndSessions sends away who plays the characters of tokens, after a full save:
// they are about to be deleted, or their password was changed. A host that does
// not answer sees a deletion by itself, within 5 s.
func (s *Site) EndSessions(ctx context.Context, tokens []string) {
	endAll(ctx, s.db, func(ctx context.Context, at mesh.Route) error { return endSession(ctx, s.secret, at) }, tokens)
}

func endAll(ctx context.Context, db *mesh.DB, end func(context.Context, mesh.Route) error, tokens []string) {
	for _, token := range tokens {
		at, err := db.Owner(ctx, token)
		if err == nil && at.HostUID != "" {
			err = end(ctx, at)
		}
		if err != nil {
			log.Printf("account site: ending a session: %v", err)
		}
	}
}

// editCharacter writes an edit once no host has the character: end asks the
// one that does. ErrHeld: it could not, or the player was back at once each
// time.
func editCharacter(ctx context.Context, db *mesh.DB, end func(context.Context, mesh.Route) error, token, name, hair, skin, suit, bodyID string) error {
	var err error
	for range 3 {
		var at mesh.Route
		if at, err = db.Owner(ctx, token); err != nil {
			return err
		}
		if at.HostUID != "" {
			if ended := end(ctx, at); ended != nil {
				log.Printf("mesh: ending a session before an edit: %v", ended)
			}
		}
		if err = db.EditCharacter(ctx, token, name, hair, skin, suit, bodyID); !errors.Is(err, mesh.ErrHeld) {
			return err
		}
	}
	return err
}

// endSession asks the host at to save its character and send it away.
func endSession(ctx context.Context, secret []byte, at mesh.Route) error {
	ctx, cancel := context.WithTimeout(ctx, storeTimeout)
	defer cancel()
	_, err := callHost(ctx, secret, &mesh.Transfer{ToHost: at.HostUID, ToAddr: at.Addr}, mesh.EndPath, func(c *mesh.Call) { c.Characters = []string{at.CharacterID} })
	return err
}

func startVehicleRows(reg *defs.Registry, st *store.Store, p store.Player) {
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	for _, id := range reg.StartVehicles {
		v := newRow(reg.Vehicles[id])
		v.Owner, v.OwnerName, v.Planet, v.Port, v.Rev = p.CharacterID, p.Name, p.Planet, defs.NoPort, 1
		if err := store.MakeVehicle(ctx, st.DB, &v); err != nil {
			log.Printf("vehicles: a new character's %s: %v", id, err)
		}
	}
}
