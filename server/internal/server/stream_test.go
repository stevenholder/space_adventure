package server

import (
	"bytes"
	"context"
	"fmt"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/gateway"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/store"
)

var testSecret = []byte("a secret for tests only")

// gated starts a gateway on st's database.
func gated(t *testing.T, st *store.Store) (*gateway.Gateway, string) {
	t.Helper()
	dsn, _ := meshDSN.Load(st)
	db, err := mesh.Open(dsn.(string))
	if err != nil {
		t.Fatal(err)
	}
	g, err := gateway.New(db, testSecret, "haven")
	if err != nil {
		t.Fatal(err)
	}
	ts := httptest.NewServer(g.Handler())
	t.Cleanup(func() { g.Close(); ts.Close(); db.Close() })
	return g, "ws" + strings.TrimPrefix(ts.URL, "http") + "/ws"
}

// gatedRig is a mesh host for Haven behind a gateway, with kade's row.
func gatedRig(t *testing.T) (st *store.Store, s *Server, url, kade string) {
	t.Helper()
	st = openMeshStore(t)
	kade, _, _ = structureRows(t, st)
	s, _ = meshWorld(t, st, "")
	_, url = gated(t, st)
	return st, s, url, kade
}

// lose breaks the connection without a close frame, as a dead line does.
func lose(ws *wsClient) { ws.conn.NetConn().Close() }

// busy sends an input every tick until stop.
func busy(t *testing.T, ws *wsClient) (stop func()) {
	quit, done := make(chan struct{}), make(chan struct{})
	go func() {
		defer close(done)
		for seq := uint16(1); ; seq++ {
			select {
			case <-quit:
				return
			case <-time.After(50 * time.Millisecond):
				ws.conn.SetWriteDeadline(time.Now().Add(testTimeout))
				if err := ws.conn.WriteMessage(websocket.BinaryMessage, protocol.EncodeInput(protocol.Input{LookDir: [3]float32{0, 0, 1}, Seq: seq})); err != nil {
					t.Errorf("playing: %v", err)
					return
				}
			}
		}
	}()
	return func() { close(quit); <-done }
}

func inWorld(s *Server, id uint32) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.clients[id] != nil
}

// F18: the line breaks, or the gateway dies. The character stays where it is,
// and the next login through any gateway carries on with it.
func TestStreamCarriesOn(t *testing.T) {
	st, s, url, kade := gatedRig(t)
	g2, url2 := gated(t, st)
	a, c := joinToken(t, s, url, kade)
	b, _ := joinToken(t, s, url, "tok-ana")
	a.cmdOK(t, 1, protocol.OpPartyInvite, fmt.Sprintf(`{"target":%d}`, b.id))
	b.event(t, protocol.EventPartyInvited)
	b.cmdOK(t, 2, protocol.OpPartyRespond, `{"accept":true}`)
	pos, f := flatSpot(t, s)
	standAt(s, c, pos, f, f)
	s.mu.Lock()
	c.entity.Magazine, c.vitals.Health = 3, 41
	s.mu.Unlock()
	epoch := c.ident.mesh.char.Epoch

	for i, next := range []string{url2, url} {
		if i == 0 {
			lose(a.ws)
		} else {
			g2.Close()
			wantClosedCode(t, a.ws, websocket.CloseGoingAway)
		}
		eventually(t, "the body has no connection", func() bool { return c.link.Load() == nil })
		if !inWorld(s, a.id) {
			t.Fatal("the character left with its connection")
		}
		back, c2 := joinToken(t, s, next, kade)
		if c2 != c || back.id != a.id {
			t.Fatalf("came back as entity %d, was %d", back.id, a.id)
		}
		ev := back.event(t, protocol.EventPartyUpdate)
		if !strings.Contains(string(ev.Data), fmt.Sprint(b.id)) {
			t.Fatalf("the party after coming back: %s", ev.Data)
		}
		s.mu.Lock()
		if c.entity.Magazine != 3 || c.vitals.Health < 41 || sim.Vec(c.entity.State.Pos).Sub(sim.Vec(pos)).Len() > 1 {
			t.Errorf("came back with %d rounds, %d health, at %v (was at %v)", c.entity.Magazine, c.vitals.Health, c.entity.State.Pos, pos)
		}
		s.mu.Unlock()
		if c.ident.mesh.char.Epoch != epoch {
			t.Fatal("a new connection changed the owner's epoch")
		}
		// The new connection plays: its inputs count from one again.
		back.ws.sendFrame(t, protocol.EncodeInput(protocol.Input{LookDir: [3]float32{0, 0, 1}, Seq: 1}))
		eventually(t, "the new inputs are applied", func() bool { return c.ackSeq.Load() == 1 })
		a = back
	}
}

// Nobody comes back: saved, removed, and free for the next host.
func TestStreamLostForGood(t *testing.T) {
	st, s, url, kade := gatedRig(t)
	s.streamStay = 700 * time.Millisecond
	a, c := joinToken(t, s, url, kade)
	c.ident.Mutate(func(p *store.Player) { p.Credits = 77 })
	lose(a.ws)
	time.Sleep(300 * time.Millisecond)
	if !inWorld(s, a.id) || owner(t, st, kade) == "" {
		t.Fatal("gone too soon")
	}
	waitRelease(t, s, kade)
	p, err := st.GetPlayer(context.Background(), kade)
	if err != nil || p.Credits != 77 || inWorld(s, a.id) || owner(t, st, kade) != "" {
		t.Fatalf("after the wait: %+v %v, owner %q", p, err, owner(t, st, kade))
	}
	if b, _ := joinToken(t, s, url, kade); b.id == a.id {
		t.Fatal("the old body is still there")
	}
}

// A player who quits is gone at once, and may come back at once: the next
// login waits for the last save instead of being told "already playing".
func TestStreamQuit(t *testing.T) {
	_, s, url, kade := gatedRig(t)
	a, _ := joinToken(t, s, url, kade)
	for range 5 {
		a.ws.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, "bye"), time.Now().Add(time.Second))
		b, _ := joinToken(t, s, url, kade)
		if b.id == a.id || inWorld(s, a.id) {
			t.Fatal("the character outlived the player who quit")
		}
		a = b
	}
}

// Quitting is no way out of a fight: the body of who was just hurt, or hurt
// somebody, stays as after a lost connection. It can still be hit, and its
// player may come back to it.
func TestStreamQuitInAFight(t *testing.T) {
	_, s, url, kade := gatedRig(t)
	s.streamStay = 1500 * time.Millisecond
	a, ca := joinToken(t, s, url, kade)
	b, cb := joinToken(t, s, url, "tok-ana")
	hurt := func(victim, by uint32, damage int) {
		s.mu.Lock()
		defer s.mu.Unlock()
		s.hurtPlayer(victim, sim.Strike{Damage: damage, Type: "kinetic", Pen: 1}, sim.ZoneTorso, by, false, false)
	}
	quit := func(c *pClient) {
		c.ws.conn.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(websocket.CloseNormalClosure, "bye"), time.Now().Add(time.Second))
	}
	hurt(a.id, 0, 10) // a fall is no fight
	s.mu.Lock()
	if s.inFight(ca) {
		t.Error("a fall is a fight")
	}
	s.mu.Unlock()

	hurt(a.id, b.id, 10)
	quit(a)
	eventually(t, "the body has no connection", func() bool { return ca.link.Load() == nil })
	hurt(a.id, b.id, 10)
	if v := vitalsOf(s, ca); !inWorld(s, a.id) || v.Health > 80 {
		t.Fatalf("the hurt one got away with %d health", v.Health)
	}
	back, c2 := joinToken(t, s, url, kade)
	if c2 != ca || back.id != a.id {
		t.Fatal("came back to another body")
	}

	quit(b) // who hurt a player stays too, and is gone after the wait
	eventually(t, "the attacker has no connection", func() bool { return cb.link.Load() == nil })
	if !inWorld(s, b.id) {
		t.Fatal("the attacker got away")
	}
	eventually(t, "the attacker is gone", func() bool { return !inWorld(s, b.id) })

	s.mu.Lock()
	ca.fightUntil = s.tickNo // the fight is over
	s.mu.Unlock()
	quit(back)
	eventually(t, "gone at once", func() bool { return !inWorld(s, a.id) })
	if ca.link.Load() == nil {
		t.Error("a quit after the fight still left the body waiting")
	}
}

// The same through a gateway, which looks the key up for the host.
func TestStreamAfterNewPassword(t *testing.T) {
	for _, guests := range []bool{false, true} {
		st, s, url, kade := gatedRig(t)
		s.SetGuests(guests)
		a, c := joinToken(t, s, url, kade)
		c.ident.Mutate(func(p *store.Player) { p.Credits = 77 })
		wantOldKeyDead(t, st, s, url, kade, a)
	}
}

// The attach rules for a second login: refused while the first one plays,
// let in once the first has said nothing for three seconds.
func TestStreamSecondLogin(t *testing.T) {
	_, s, url, kade := gatedRig(t)
	a, c := joinToken(t, s, url, kade)
	// It reads all the while, as a game does. Unread, half a megabyte piles up
	// and the end waits behind it for the kernel's next probe of the full
	// window, which took longer than this test in CI (#297).
	over := make(chan struct{})
	a.ws.conn.SetReadDeadline(time.Time{})
	go func() {
		defer close(over)
		for err := error(nil); err == nil; {
			_, _, err = a.ws.conn.ReadMessage()
		}
	}()
	stop := busy(t, a.ws)
	began := time.Now()
	second := hello(t, url, kade, "")
	second.conn.SetReadDeadline(time.Now().Add(3 * streamQuiet))
	if _, _, err := second.conn.ReadMessage(); !websocket.IsCloseError(err, protocol.CloseAlreadyPlaying) {
		t.Fatalf("the second login: %v", err)
	}
	if d := time.Since(began); d < streamQuiet || d > streamQuiet+2*time.Second {
		t.Errorf("refused after %v", d)
	}
	stop()
	if !inWorld(s, a.id) || c.link.Load() == nil {
		t.Fatal("the second login hurt the first")
	}
	// The line is still up, but nobody is there any more.
	time.Sleep(streamQuiet)
	b, c2 := joinToken(t, s, url, kade)
	if c2 != c || b.id != a.id {
		t.Fatal("not the same body")
	}
	select {
	case <-over:
	case <-time.After(testTimeout):
		t.Fatal("the old connection is still open")
	}
	time.Sleep(200 * time.Millisecond) // the old reader has ended
	if !inWorld(s, b.id) || c.link.Load() == nil {
		t.Fatal("the end of the old connection took the body along")
	}
}

// The gateway follows a character to its host, and through the host's death.
func TestStreamFindsTheHost(t *testing.T) {
	st, s, url, kade := gatedRig(t)
	st.DB.Exec(`UPDATE player SET planet = 'space' WHERE token = 'tok-ana'`)
	space, _ := meshWorld(t, st, "space")
	if _, c := joinToken(t, space, url, "tok-ana"); c == nil {
		t.Fatal("ana is not on the host of space")
	}
	a, c := joinToken(t, s, url, kade)
	c.ident.Mutate(func(p *store.Player) { p.Credits = 55 })
	c.ident.save(context.Background())
	crash(s)
	c.link.Load().conn.NetConn().Close() // as the end of the process would
	wantClosedCode(t, a.ws, websocket.CloseGoingAway)
	s.mu.Lock()
	s.closing = true // and nothing answers there
	s.mu.Unlock()
	st.DB.Exec(`UPDATE mesh_host SET lease_until_ms = 1 WHERE host_uid = $1`, s.mesh.host.UID)
	wantClosedCode(t, hello(t, url, kade, ""), websocket.CloseTryAgainLater) // no host has home

	s2, _ := meshWorld(t, st, "")
	if _, c2 := joinToken(t, s2, url, kade); c2.ident.Snapshot().Credits != 55 {
		t.Fatal("not what was saved")
	}
}

// Who is let in: guests only on a guest server, nobody without a character.
func TestStreamGuestsAndStrangers(t *testing.T) {
	st, s, url, kade := gatedRig(t)
	wantClosed(t, hello(t, url, "made-up", "Bo")) // strict
	wantClosed(t, hello(t, url, "", "Bo"))
	s.SetGuests(true)
	a, c := joinToken(t, s, url, "made-up")
	if row, err := st.GetPlayer(context.Background(), "made-up"); err != nil || row == nil || row.Planet != "haven" {
		t.Fatalf("the guest's row: %+v, %v", row, err)
	}
	lose(a.ws)
	if _, c2 := joinToken(t, s, url, "made-up"); c2 != c {
		t.Fatal("a guest did not find their body")
	}
	joinToken(t, s, url, "") // nameless: a row of its own

	ws := hello(t, url, kade, "")
	ws.nextOf(t, protocol.MsgHelloAck)
	ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29, Token: kade}))
	wantClosedCode(t, ws, websocket.CloseProtocolError) // a second hello goes nowhere
	bad := dialWS(t, url)
	bad.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: 1, Token: "tok-ana"}))
	wantClosedCode(t, bad, websocket.CloseProtocolError)
}

// The private side takes only what a gateway of this mesh signed for this
// host, and never sees a token.
func TestStreamIsPrivate(t *testing.T) {
	var logged bytes.Buffer
	log.SetOutput(&logged)
	defer log.SetOutput(os.Stderr)
	st, s, url, kade := gatedRig(t)
	uid := s.mesh.host.UID
	route := mesh.Route{CharacterID: "x", HostUID: uid}
	old := mesh.NewStream(route, "1.2.3.4")
	old.Expires = time.Now().Add(-time.Second).UnixMilli()
	for name, head := range map[string]string{
		"nothing":       "",
		"garbage":       "a.b",
		"other secret":  mesh.Sign([]byte("another secret, as long"), mesh.NewStream(route, "")),
		"another host":  mesh.Sign(testSecret, mesh.NewStream(mesh.Route{CharacterID: "x", HostUID: "other"}, "")),
		"expired":       mesh.Sign(testSecret, old),
		"another's sum": strings.Split(mesh.Sign(testSecret, old), ".")[0] + "." + strings.Split(mesh.Sign(testSecret, mesh.NewStream(route, "")), ".")[1],
	} {
		_, res, err := websocket.DefaultDialer.Dial("ws://"+s.mesh.host.Info.Addr+mesh.StreamPath, http.Header{mesh.SignHeader: {head}})
		if err == nil || res == nil || res.StatusCode != http.StatusForbidden {
			t.Errorf("%s: %v", name, err)
		}
	}
	res, err := http.Post("http://"+s.mesh.host.Info.Addr+mesh.GuestPath, "", strings.NewReader("a.b"))
	if err != nil || res.StatusCode != http.StatusForbidden {
		t.Errorf("a guest nobody signed: %v %v", res, err)
	}
	res, err = http.Get(strings.Replace(strings.TrimSuffix(url, "/ws"), "ws", "http", 1) + mesh.StreamPath)
	if err != nil || res.StatusCode != http.StatusNotFound {
		t.Errorf("the gateway passes on %s: %v %v", mesh.StreamPath, res, err)
	}
	// A header with an old epoch: the host sends the gateway to look again.
	var id string
	st.DB.QueryRow(`SELECT character_id FROM player WHERE token = $1`, kade).Scan(&id)
	joinToken(t, s, url, kade)
	h := http.Header{mesh.SignHeader: {mesh.Sign(testSecret, mesh.NewStream(mesh.Route{CharacterID: id, Epoch: 99, HostUID: uid}, ""))}}
	conn, _, err := websocket.DefaultDialer.Dial("ws://"+s.mesh.host.Info.Addr+mesh.StreamPath, h)
	if err != nil {
		t.Fatal(err)
	}
	ws := &wsClient{t: t, conn: conn}
	ws.sendFrame(t, protocol.EncodeHello(protocol.Hello{ClientVer: protocol.VersionPhase29}))
	wantClosedCode(t, ws, mesh.CloseNotOwner)
	if strings.Contains(logged.String(), kade) {
		t.Error("the token is in the log")
	}
}

// Shots are judged by the host's own measure of the way to the player, which
// has to reach through the gateway.
func TestStreamMeasuresThePlayer(t *testing.T) {
	_, s, url, kade := gatedRig(t)
	a, c := joinToken(t, s, url, kade)
	const lag = 200 * time.Millisecond
	a.ws.conn.SetPingHandler(func(data string) error {
		time.AfterFunc(lag, func() {
			_ = a.ws.conn.WriteControl(websocket.PongMessage, []byte(data), time.Now().Add(time.Second))
		})
		return nil
	})
	defer busy(t, a.ws)()
	for deadline := time.Now().Add(rttPingInterval + 2*time.Second); c.oneWayTicks() == 0; a.ws.next(t) {
		if time.Now().After(deadline) {
			t.Fatal("no round trip was measured")
		}
	}
	if got := c.oneWayTicks(); got != 2 {
		t.Fatalf("one way is %d ticks, want 2 (100 ms)", got)
	}
}

// Orbital training runs behind a gateway too, and ends with its connection.
func TestStreamTraining(t *testing.T) {
	st, s, url, kade := gatedRig(t)
	if _, err := st.DB.Exec(`INSERT INTO training (token, revision, checkpoint) VALUES ($1, 0, '{"Step":"salvage"}')`, kade); err != nil {
		t.Fatal(err)
	}
	for range 2 {
		ws := hello(t, url, kade, "")
		ws.nextOf(t, protocol.MsgHelloAck)
		stationRead(t, ws)
		lose(ws)
		waitRelease(t, s, kade)
	}
}
