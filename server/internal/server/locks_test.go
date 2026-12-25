package server

import (
	"encoding/json"
	"fmt"
	"testing"
	"time"

	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

// kit puts a new breach kit into c's bag.
func (r *ride) kit(c *client) int64 {
	r.t.Helper()
	k, err := sim.NewInstance(r.s.reg, breachKit, "Ana", "", 50)
	if err != nil {
		r.t.Fatal(err)
	}
	c.ident.Mutate(func(p *store.Player) { p.Inventory = append(p.Inventory, k) }) // beside what is there
	return k.UID
}

// steady waits until c stands still: a body put down slides a little.
func (r *ride) steady(c *client) {
	r.t.Helper()
	at, since := sim.Vec{}, time.Now()
	eventually(r.t, "standing still", func() bool {
		r.s.mu.Lock()
		defer r.s.mu.Unlock()
		if pos := c.entity.State.Pos; pos.Sub(at).Len() > 0.01 {
			at, since = pos, time.Now()
		}
		return time.Since(since) > 200*time.Millisecond
	})
}

func (r *ride) breach(p *pClient, uid int64) protocol.CmdResult {
	r.steady(r.ana)
	r.seq++
	return p.cmd(r.t, r.seq, protocol.OpVehicleBreach, fmt.Sprintf(`{"vehicle":%d,"uid":%d}`, r.v.ent.ID, uid))
}

func (r *ride) lock(p *pClient, body string) protocol.CmdResult {
	r.seq++
	return p.cmd(r.t, r.seq, protocol.OpVehicleLock, fmt.Sprintf(`{"vehicle":%d,%s}`, r.v.ent.ID, body))
}

func (r *ride) isLocked() bool {
	r.s.mu.Lock()
	defer r.s.mu.Unlock()
	return r.v.Locked
}

// alarm is the next alarm p hears that is for the owner's company, or, not
// theirs, for everybody.
func (r *ride) alarm(p *pClient, theirs bool) alarm {
	r.t.Helper()
	for {
		var a alarm
		if err := json.Unmarshal(p.event(r.t, protocol.EventVehicleAlarm).Data, &a); err != nil {
			r.t.Fatal(err)
		}
		if (a.ID != "") == theirs {
			return a
		}
	}
}

func (r *ride) scale(k float64) {
	r.s.mu.Lock()
	r.s.reg.TimeScale = k
	r.s.mu.Unlock()
}

func dur(c *client, uid int64) int {
	p := c.ident.Snapshot()
	for _, st := range p.Inventory {
		if st.UID == uid {
			return st.Dur
		}
	}
	return -1
}

// C270, C271: nobody gets into a locked one; with a kit it opens after its full
// time and not before, everybody hears it, and its owner is told.
func TestBreakIn(t *testing.T) {
	eachKind(t, func(r *ride) {
		t := r.t
		r.put(r.contested())
		r.ore(9)
		for _, seat := range []uint16{1, 2} {
			if seat == 2 && r.alone() {
				continue
			}
			if got := r.sit(r.b, seat); got != protocol.SeatLocked {
				t.Fatalf("a stranger in seat %d: %d", seat, got)
			}
		}
		if why := refusal(t, r.hold(r.b, -3)); why != "locked" {
			t.Fatalf("a stranger at the hold: %s", why)
		}
		uid := r.kit(r.ana)
		lock := r.v.def(r.s.reg).Lock
		r.scale(1.5 / lock) // so that it takes 1.5 s
		began := time.Now()
		var got struct{ Seconds float64 }
		if err := json.Unmarshal(r.breach(r.b, uid).Data, &got); err != nil || got.Seconds < 1.49 || got.Seconds > 1.51 {
			t.Fatalf("it takes %v s, %v", got.Seconds, err)
		}
		if a := r.alarm(r.a, true); a.State != alarmOn || a.ID != r.v.ID || a.Def != r.v.Def || a.Entity != r.v.ent.ID || a.Pos == nil || a.Place != r.s.Place() || a.Owner != "Kade" {
			t.Errorf("the owner is told %+v", a)
		}
		if a := r.alarm(r.b, false); a.State != alarmOn || a.Entity != r.v.ent.ID || a.Pos != nil {
			t.Errorf("everybody hears %+v", a)
		}
		if why := refusal(t, r.breach(r.b, uid)); why != "busy" {
			t.Errorf("a second at once: %s", why)
		}
		if !r.isLocked() || r.sit(r.b, 1) != protocol.SeatLocked {
			t.Error("it is open before the time")
		}
		if why := channelEnd(t, r.b); why != "done" {
			t.Fatalf("it ends with %s", why)
		}
		if d := time.Since(began); d < 1400*time.Millisecond || d > 4*time.Second {
			t.Errorf("it took %v", d)
		}
		if a := r.alarm(r.a, true); a.State != alarmOpened {
			t.Errorf("then %+v", a)
		}
		if got := dur(r.ana, uid); got != 75 {
			t.Errorf("the kit is at %d of 100", got)
		}
		r.ownerIs(r.kade) // until somebody takes it
		if why := refusal(t, r.breach(r.b, uid)); why != "not_locked" {
			t.Errorf("again: %s", why)
		}
		if res := r.hold(r.b, -3); res.Status != protocol.StatusOK {
			t.Errorf("the hold: %d %s", res.Status, res.Data)
		}
		if got := r.sit(r.b, 1); got != protocol.SeatGranted {
			t.Fatalf("the controls: %d", got)
		}
		r.ownerIs(r.ana)
		// The lock is the thief's now.
		r.out(r.b)
		if !r.isLocked() || r.sit(r.a, 1) != protocol.SeatLocked {
			t.Error("the thief left it open")
		}
		eventually(t, "the row says so", func() bool { return firstRow(t, r.st).Locked })
	})
}

// C272: what ends an attempt, with the time lost and the kit worn; and a kit is
// good for four.
func TestBreakInEnds(t *testing.T) {
	eachKind(t, func(r *ride) {
		t := r.t
		spot := r.contested()
		uid := r.kit(r.ana)
		r.scale(1)
		ends := []struct {
			how, reason string
			do          func()
		}{
			{"a step", "moved", func() { r.ana.entity.State.Pos = r.ana.entity.State.Pos.Add(sim.Vec{0.6, 0, 0}) }},
			{"a hit", "hit", func() { r.s.hurtPlayer(r.ana.id, sim.Strike{Damage: 5}, sim.ZoneTorso, 0, false, false) }},
			{"it drives off", "gone", func() { r.v.ent.Pos = [3]float64(sim.Vec(r.v.ent.Pos).Add(sim.Vec{0.6, 0, 0})) }},
			{"its owner unlocks it", "unlocked", func() { r.v.Locked = false }},
		}
		for i, e := range ends {
			r.put(spot)
			r.s.mu.Lock()
			r.v.Locked = true
			r.s.mu.Unlock()
			if res := r.breach(r.b, uid); res.Status != protocol.StatusOK {
				t.Fatalf("%s: %d %s", e.how, res.Status, res.Data)
			}
			r.s.mu.Lock()
			e.do()
			r.s.mu.Unlock()
			if why := channelEnd(t, r.b); why != e.reason {
				t.Errorf("%s: it ends with %s", e.how, why)
			}
			if got := dur(r.ana, uid); got != 75-25*i {
				t.Errorf("%s: the kit is at %d", e.how, got)
			}
			for r.alarm(r.a, true).State != alarmFailed {
			}
			r.s.mu.Lock()
			if r.v.breaker != nil || r.s.channelling(r.ana) || r.v.howling.IsZero() {
				t.Errorf("%s: something is left of it", e.how)
			}
			r.s.mu.Unlock()
		}
		r.put(spot)
		r.s.mu.Lock()
		r.v.Locked = true
		r.s.mu.Unlock()
		if why := refusal(t, r.breach(r.b, uid)); why != "broken" {
			t.Errorf("a fifth: %s", why)
		}
		// Quiet at last.
		r.s.mu.Lock()
		r.v.howling = time.Now()
		r.s.mu.Unlock()
		r.b.events = nil
		for r.alarm(r.b, false).State != alarmOff {
		}
	})
}

// The refusals, in their order.
func TestBreakInRefused(t *testing.T) {
	eachKind(t, func(r *ride) {
		t := r.t
		uid := r.kit(r.ana)
		r.put(r.port())
		want := func(what, why string, res protocol.CmdResult) {
			t.Helper()
			if got := refusal(t, res); got != why {
				t.Errorf("%s: %s, want %s", what, got, why)
			}
		}
		want("in a safe zone", "safe_zone", r.breach(r.b, uid))
		spot := r.contested()
		r.put(spot)
		r.s.mu.Lock()
		away := ground(r.s, spot.Add(sim.Vec{0, 0, 20}))
		r.s.mu.Unlock()
		standAt(r.s, r.ana, away, sim.Vec{0, 0, 1}, sim.Vec{})
		want("from afar", "out_of_range", r.breach(r.b, uid))
		r.near(r.ana, spot)
		want("its owner", "yours", r.breach(r.a, 99))
		want("not in the bag", "not_owned", r.breach(r.b, 999999))
		gun, err := sim.NewInstance(r.s.reg, "weapon.pulse", "Ana", "", 50)
		if err != nil {
			t.Fatal(err)
		}
		r.ana.ident.Mutate(func(p *store.Player) { p.Inventory = append(p.Inventory, gun) })
		want("a rifle", "no_tool", r.breach(r.b, gun.UID))
		if got := dur(r.ana, uid); got != 100 {
			t.Errorf("a refusal wore the kit: %d", got)
		}
		// Two at once.
		if res := r.breach(r.b, uid); res.Status != protocol.StatusOK {
			t.Fatalf("breaking in: %s", res.Data)
		}
		for _, name := range []string{"Mia", "Zed"} {
			if err := r.st.PutPlayer(t.Context(), &store.Player{Token: "tok-" + name, Name: name, AccountID: "acc-" + name}); err != nil {
				t.Fatal(err)
			}
		}
		c, mia := joinToken(t, r.s, r.url, "tok-Mia")
		r.near(mia, spot)
		want("somebody else is at it", "in_progress", r.breach(c, r.kit(mia)))
		r.b.cmdOK(t, 900, protocol.OpGatherCancel, `{}`)
		if why := channelEnd(t, r.b); why != "cancel" {
			t.Errorf("given up: %s", why)
		}
		// Whoever comes during the noise hears it.
		d, _ := joinToken(t, r.s, r.url, "tok-Zed")
		if a := r.alarm(d, false); a.State != alarmOn {
			t.Errorf("a newcomer hears %+v", a)
		}
	})
}

// The owner's switches, and who may touch them.
func TestVehicleLock(t *testing.T) {
	eachKind(t, func(r *ride) {
		t := r.t
		r.put(r.contested())
		if why := refusal(t, r.lock(r.b, `"locked":false`)); why != "not_yours" {
			t.Errorf("a stranger: %s", why)
		}
		if res := r.lock(r.a, `"nothing":1`); res.Status != protocol.StatusMalformed {
			t.Errorf("nonsense: %d", res.Status)
		}
		if res := r.lock(r.a, `"locked":false`); res.Status != protocol.StatusOK || string(res.Data) != `{"auto":true,"locked":false}` {
			t.Errorf("unlocking: %d %s", res.Status, res.Data)
		}
		if row := r.list(r.a, 1)[0]; row.Locked || !row.Auto {
			row = r.list(r.a, 1)[0] // the one before was on its way
			if row.Locked || !row.Auto {
				t.Errorf("the list says %+v", row)
			}
		}
		// It locks itself behind the last one out.
		if !r.alone() {
			r.sit(r.b, 2)
		}
		r.sit(r.a, 1)
		r.out(r.a)
		if !r.alone() {
			if r.isLocked() {
				t.Error("it is locked with somebody in it")
			}
			r.out(r.b)
		}
		if !r.isLocked() {
			t.Error("it did not lock itself")
		}
		// Unless its owner does not want that.
		r.lock(r.a, `"locked":false,"auto":false`)
		r.sit(r.a, 1)
		r.out(r.a)
		if r.isLocked() {
			t.Error("it locked itself")
		}
		eventually(t, "the row says so", func() bool { v := firstRow(t, r.st); return v.ID != "" && !v.Locked && !v.AutoLock })
		if r.alone() {
			return // the rest is for two aboard
		}
		// Nobody is locked in, and who sits inside may change seats and steal it.
		r.sit(r.b, 2)
		r.lock(r.a, `"locked":true`)
		if got := r.sit(r.b, 1); got != protocol.SeatGranted {
			t.Fatalf("from inside: %d", got)
		}
		r.ownerIs(r.ana)
		r.s.mu.Lock()
		if !r.v.AutoLock {
			t.Error("the thief has the owner's switch")
		}
		r.s.mu.Unlock()
		r.out(r.b)
	})
}

// C271, offline: the owner reads at the next sign-in that it happened and what
// came of it, once.
func TestAlarmWhileAway(t *testing.T) {
	eachKind(t, func(r *ride) {
		t := r.t
		r.put(r.contested())
		uid := r.kit(r.ana)
		r.leave(r.a, r.kade)
		r.scale(0.5 / r.v.def(r.s.reg).Lock)
		if res := r.breach(r.b, uid); res.Status != protocol.StatusOK {
			t.Fatalf("breaking in: %s", res.Data)
		}
		if why := channelEnd(t, r.b); why != "done" {
			t.Fatalf("it ends with %s", why)
		}
		eventually(t, "both notes are saved", func() bool {
			var n int
			if err := r.st.DB.QueryRow(`SELECT count(*) FROM mesh_inbox WHERE grant_json LIKE '{"alarm":%'`).Scan(&n); err != nil {
				t.Fatal(err)
			}
			return n == 2
		})
		r.s.mu.Lock()
		r.v.howling = time.Time{} // only the notes are left to hear
		r.s.mu.Unlock()
		a, _ := joinToken(t, r.s, r.url, "tok-kade")
		if n := r.alarm(a, true); n.State != alarmOpened || n.ID != r.v.ID || n.Entity != 0 {
			t.Errorf("he reads %+v", n)
		}
		a.cmdOK(t, 1, protocol.OpInventory, `{}`)
		for _, ev := range a.events {
			if ev.EventID == protocol.EventVehicleAlarm {
				t.Errorf("and %s", ev.Data)
			}
		}
	})
}

// A better hand is faster, by a third at most.
func TestBreachSeconds(t *testing.T) {
	s, _ := newTestServer(t)
	def := s.reg.Vehicles[sim.ShipID]
	p := &store.Player{Skills: store.SkillsState{XP: map[string]int64{}}}
	if got := breachSeconds(s.reg, def, p); got != def.Lock {
		t.Errorf("a beginner takes %v s, want %v", got, def.Lock)
	}
	p.Skills.XP["engineering"] = 1 << 40
	if got := breachSeconds(s.reg, def, p); got < def.Lock*2/3-1e-9 || got > def.Lock*2/3+1e-9 {
		t.Errorf("a master takes %v s of %v", got, def.Lock)
	}
}
