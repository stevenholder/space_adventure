// Phase 32 weapon customization (docs/GDD.md "Weapon customization",
// docs/PROTOCOL.md ops 0x0022 mod and 0x0023 ammo): fitting and stripping
// attachments, picking the ammo type, the reload channel, and NPCs hearing
// a shot. The numbers come from sim.FoldWeapon / sim.WeaponWith.
package server

import (
	"errors"
	"math"
	"strings"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// heardSeconds is how long a heard shot keeps an NPC listening: its aggro
// radius reaches the shooter (plus heardSlack) for that long, so an NPC in
// line of sight turns on them the way one inside its radius would.
const (
	heardSeconds = 5.0
	heardSlack   = 2.0 // m
)

// fittedTail is the `equipped` event's Phase 32 tail: 0x01 and the fitted
// attachment ids, comma-joined in slot order; "" when nothing is fitted
// (the Phase 29 look exactly).
func fittedTail(st store.Stack) string {
	ids := sim.FittedIDs(st)
	if len(ids) == 0 {
		return ""
	}
	return "\x01" + strings.Join(ids, ",")
}

// gunsmithCmd is OpMod and OpAmmo (cmd.go routes both). The weapon and the
// attachment are bag instances (a worn gun is in the bag too); allowed
// anywhere, refused mid-channel (busy); downed is refused before this runs
// (doCmd's downedRefusal).
func gunsmithCmd(w cmdWorld, op uint16, data []byte, reply func(uint8, []byte) protocol.CmdResult, refuse func(string) protocol.CmdResult) protocol.CmdResult {
	var body struct {
		Weapon int64  `json:"weapon"`
		Slot   string `json:"slot"`
		Attach int64  `json:"attach"`
		Strip  bool   `json:"strip"`
		Type   string `json:"type"`
	}
	if !decodeStrict(data, &body) || body.Weapon == 0 {
		return reply(protocol.StatusMalformed, nil)
	}
	if op == protocol.OpMod && (body.Slot == "" || body.Type != "" || (body.Strip == (body.Attach != 0))) {
		return reply(protocol.StatusMalformed, nil) // exactly one of attach / strip
	}
	if op == protocol.OpAmmo && (body.Type == "" || body.Slot != "" || body.Attach != 0 || body.Strip) {
		return reply(protocol.StatusMalformed, nil)
	}
	if w.Busy != nil && w.Busy() {
		return refuse("busy")
	}
	if w.Vitals != nil {
		if _, dead := w.Vitals(); dead {
			return refuse("dead")
		}
	}
	held := w.Player.Equipped[slotPrimary].UID == body.Weapon
	var gun store.Stack
	var err error
	switch {
	case op == protocol.OpAmmo:
		var was string
		gun, was, err = sim.SetAmmo(w.Player, w.Reg, body.Weapon, body.Type)
		if err == nil && held && w.Ent != nil && was != sim.LoadedAmmo(w.Reg, gun) {
			// The rounds of the old type come out of the gun into the bag
			// (best effort: a full bag loses them); the next reload loads
			// the new type. Never fired as the other type.
			w.withEnt(func(e *entity) {
				e.unload(w, was, e.Magazine)
				e.ReloadUntil = 0
			})
		}
	case body.Strip:
		gun, err = sim.StripAttachment(w.Player, w.Reg, body.Weapon, body.Slot)
	default:
		gun, err = sim.FitAttachment(w.Player, w.Reg, body.Weapon, body.Slot, body.Attach)
	}
	if err != nil {
		var re sim.RefusalError
		if errors.As(err, &re) {
			return refuse(re.Reason)
		}
		return refuse("refused")
	}
	stats, _ := sim.FoldWeapon(w.Reg, gun)
	return reply(protocol.StatusOK, encodeJSON(map[string]any{
		"inventory": store.Stacks(w.Player.Inventory),
		"equipped":  w.Player.Equipped,
		"weapon":    gun,
		"stats":     stats,
	}))
}

// switchMagazine is a freshly switched-to gun's magazine: full of the
// standard round (the Phase 2 rule: equipping resets the magazine), but
// empty when it loads a special type — those rounds only ever come from
// the bag, through a reload.
func switchMagazine(reg *defs.Registry, st store.Stack, wp defs.Weapon) int {
	if def := reg.Items[st.Item].Weapon; def != nil && wp.AmmoItem != def.AmmoItem {
		return 0
	}
	return wp.Magazine
}

// load puts n rounds of item from the bag in the magazine. The caller took
// them out of the bag. Runs under EntLock.
func (e *entity) load(item string, n int) {
	if e.PaidItem != item { // another gun's, which it has no more
		e.Paid, e.PaidItem = 0, item
	}
	e.Magazine += n
	e.Paid += n
}

// unload takes n rounds out of the magazine. Those that came from the bag go
// back to it, not the ones a gun has when it is taken in hand (switchMagazine):
// else equipping and unloading would make rounds. Runs under EntLock.
func (e *entity) unload(w cmdWorld, item string, n int) {
	if back := min(n, e.Paid); back > 0 && e.PaidItem == item {
		_ = sim.AddItem(w.Player, item, back, w.Reg)
		e.Paid -= back
	}
	e.Magazine -= n
	e.Paid = min(e.Paid, e.Magazine)
}

func reloadFactor(reg *defs.Registry, p *store.Player) float64 {
	return 1 - min(0.1, kindBonus(reg, p, "marksmanship", "reload_speed"))
}

// startReload sets the first legal firing tick using the effective reload time.
func startReload(w cmdWorld, e *entity, wp defs.Weapon) {
	if w.Tick == nil || wp.ReloadTime <= 0 {
		return
	}
	e.ReloadUntil = w.Tick() + uint32(math.Ceil(wp.ReloadTime*sim.TickHz-1e-9))
}

// aggroRadius is n's aggro radius this tick: its archetype's, widened to a
// heard shot's distance while it listens. A passive animal (radius 0)
// never turns on a noise.
func (n *npcAI) aggroRadius(tick uint32) float64 {
	r := n.arch.AggroRadius
	if r > 0 && tick < n.heardUntil && n.heardRadius > r {
		return n.heardRadius
	}
	return r
}

// hearShotLocked lets every NPC within the shot's sound radius of the
// shooter hear it (GDD "Weapon customization": a suppressor shrinks the
// radius). Caller holds s.mu.
func (s *Server) hearShotLocked(pos [3]float64, radius float64, tick uint32) {
	if radius <= 0 {
		return
	}
	until := tick + uint32(math.Ceil(heardSeconds*sim.TickHz))
	for _, n := range s.npcAI {
		if n.arch.AggroRadius <= 0 || n.ent.Health <= 0 {
			continue
		}
		d := vecDist(n.ent.Pos, pos)
		if d > radius {
			continue
		}
		if tick >= n.heardUntil {
			n.heardRadius = 0 // the last one is forgotten
		}
		n.heardUntil = until
		n.heardRadius = math.Max(n.heardRadius, d+heardSlack)
	}
}
