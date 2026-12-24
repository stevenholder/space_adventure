package server

import (
	"context"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
	"space-adventure/server/internal/terrain"
)

const starterCells = 24

// Reserve before touching persistence. findSpawn includes pending arrivals.
// Called under s.mu. Disconnect releases the reservation with the owned seat.
func (s *Server) reserveLanding(c *client) bool {
	if s.closing || !s.pad.Grounded {
		return false
	}
	spot, ok := s.findSpawn(0, s.pad)
	if !ok || !spot.Grounded || !s.safeAt(spot.Pos) {
		return false
	}
	up := terrain.Normalize(spot.Pos)
	mast := terrain.Vec(s.reg.Zones["relay"].OriginDir)
	spot.Facing = terrain.Normalize(mast.Sub(up.Scale(mast.Dot(up))))
	c.landing = &spot
	return true
}

func (s *Server) boardStation(c *client, r *trainingRoom) bool {
	s.mu.Lock()
	if !s.reserveLanding(c) {
		s.mu.Unlock()
		r.reply(c, false, "Landing area busy. Try boarding again.")
		return true
	}
	pos := c.landing.Pos
	s.mu.Unlock()

	// Allocate skip UIDs outside the transaction. A block refill can need the DB.
	var gun store.Stack
	item := s.reg.Recipes[pulserRecipe].Output.Item
	if r.state.Step == "qualified" {
		if !r.state.Equipped || len(r.state.Bag) != 1 {
			return false
		}
		gun = r.state.Bag[0]
		if gun.Item != item || gun.UID == 0 || gun.Qty != 1 || gun.Mods != nil || gun.Ammo != "" {
			return false
		}
	} else {
		var err error
		gun, err = sim.NewInstance(s.reg, item, "", "", sim.GradedQuality(1, 1))
		if err != nil {
			return false
		}
	}
	s.sessionMu.RLock() // from here until the row's session is seated
	defer s.sessionMu.RUnlock()
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	row, err := s.store.DeployTraining(ctx, c.seatToken, r.rev, r.state.Step, func(p *store.Player) error {
		p.Pos = pos
		if sim.CountItem(p, item) == 0 {
			if err := sim.AddStack(p, gun, s.reg); err != nil {
				return err
			}
		}
		if p.Equipped["primary"].Item == "" {
			if err := sim.Equip(p, "primary", item, s.reg); err != nil {
				return err
			}
		}
		if missing := starterCells - sim.CountItem(p, "ammo.cell"); missing > 0 {
			return sim.AddItem(p, "ammo.cell", missing, s.reg)
		}
		return nil
	})
	// An ambiguous commit must be resolved by loading the durable receipt.
	if err != nil {
		return false
	}
	row, ok := s.takeCharacter(ctx, c, c.seatToken, "", row)
	if !ok {
		return false
	}
	s.mu.Lock()
	_, gone := s.kicked[c.seatToken]
	if gone || s.closing {
		s.mu.Unlock()
		return false
	}
	select {
	case <-c.done:
		s.mu.Unlock()
		return false
	default:
	}
	c.training = nil
	c.deployed = true
	s.joinPublic(c.session, c, protocol.Hello{Token: c.seatToken}, row)
	return true
}
