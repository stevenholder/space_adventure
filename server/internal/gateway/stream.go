package gateway

import (
	"context"
	"log"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"

	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
	"space-adventure/server/internal/rate"
)

const (
	// holdFor is how long a held player waits to hear from either host before
	// the gateway asks the database who has the character.
	holdFor = 3 * time.Second
	// quitFor is how long a host has to save a player who quit.
	quitFor = 5 * time.Second
	// keptInputs is how many inputs wait behind the gate: two seconds.
	keptInputs = 40
)

// side is one stream to a host.
type side struct {
	conn *websocket.Conn
	mu   sync.Mutex // one writer
	id   string     // of the transfer it was opened ahead for
}

func (h *side) send(data []byte) error {
	h.mu.Lock()
	defer h.mu.Unlock()
	return send(h.conn, data)
}

// quit tells the host that the player left. The host saves, removes the
// character and closes; until then fromHost reads on. Closing here as well
// would break the connection under what the host still sends, and it could take
// that for a lost player, whose body stays in the world for a while (#534).
func (h *side) quit() {
	sayClose(h.conn, websocket.CloseNormalClosure, "")
	time.AfterFunc(quitFor, func() { h.conn.Close() })
}

// stream is one player: the public connection, and the host that has the
// character. While a ship nears a border there is a second host, next, which
// speaks first when the character is its own (SERVER-MESH "The gate").
//
// A client that did not ask with ?mesh=1 never crosses, and keeps one host
// for life.
type stream struct {
	g         *Gateway
	client    *websocket.Conn
	hello     protocol.Hello // with the token, to find the character again
	ip, query string
	travel    bool
	queue     bool // it can wait
	replay    bool // the training once more, which is in no place
	ctx       context.Context
	cancel    context.CancelFunc // by drop

	char, place string // place: where it logged in
	counted     atomic.Bool

	once   sync.Once
	reason string

	// cw is held while a frame goes to the client, and while host changes: so
	// nothing of the old world follows the arrival in the new one.
	cw sync.Mutex

	mu     sync.Mutex // everything below; taken after cw
	host   *side      // nil while the owner is looked for
	next   *side
	ended  bool
	held   string         // the crossing that closed the gate, "again" for a search
	kept   [][]byte       // inputs behind the gate
	unread string         // the arrival the client has not put up yet: no commands
	wg     sync.WaitGroup // readers of hosts, and searches
}

// end notes why the stream ended. The first reason counts: what follows is
// the other side of it.
func (p *stream) end(reason string) { p.once.Do(func() { p.reason = reason }) }

// why is the reason noted; it is a lost connection if there is none.
func (p *stream) why() string {
	p.end("lost")
	return p.reason
}

// drop ends every side without a word. For a host that is a lost connection.
func (p *stream) drop() {
	p.mu.Lock()
	p.ended = true
	host, next := p.host, p.next
	p.mu.Unlock()
	p.cancel()
	p.client.Close()
	for _, h := range []*side{host, next} {
		if h != nil {
			h.conn.Close()
		}
	}
}

// relay passes frames both ways until one side ends, and says how. s is the
// player's spot in the line, if it has to wait first.
func (p *stream) relay(first []byte, s *spot) string {
	online.Inc()
	defer online.Dec()
	p.client.SetPongHandler(func(data string) error {
		if h := p.now(); h != nil {
			_ = h.conn.WriteControl(websocket.PongMessage, []byte(data), time.Now().Add(time.Second))
		}
		return nil
	})
	p.wg.Add(1)
	if s != nil {
		go func() {
			defer p.wg.Done()
			p.take(p.wait(s))
		}()
	} else {
		if p.say(first) != nil {
			return "lost" // drop tells the host
		}
		go p.fromHost(p.host)
	}
	p.fromClient()
	p.drop() // so the others end as well
	p.wg.Wait()
	return p.why()
}

// say sends a frame to the player. To one who has just said goodbye it sends
// nothing, and that is no error: fromClient has the goodbye next.
func (p *stream) say(data []byte) error {
	sent.Add(float64(len(data)))
	if err := send(p.client, data); err != websocket.ErrCloseSent {
		return err
	}
	return nil
}

func send(c *websocket.Conn, data []byte) error {
	c.SetWriteDeadline(time.Now().Add(writeTimeout))
	return c.WriteMessage(websocket.BinaryMessage, data)
}

func (p *stream) now() *side {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.host
}

// over is whether the stream has ended; the hosts of a player who quit are read
// to their end even so.
func (p *stream) over() bool {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.ended
}

// fromClient carries the player's frames, through the gate.
func (p *stream) fromClient() {
	frames := rate.Frames(time.Now())
	for {
		_, data, err := p.client.ReadMessage()
		if err != nil {
			if code, _ := closeOf(err); code != 0 {
				p.end("quit")
				p.mu.Lock()
				host, next := p.host, p.next
				p.host, p.next, p.ended = nil, nil, true // drop leaves them open
				p.mu.Unlock()
				// In a crossing it may be either of them.
				for _, h := range []*side{host, next} {
					if h != nil {
						h.quit()
					}
				}
				return
			}
			p.end("lost")
			return // drop closes the host's side without a word
		}
		if protocol.TypeOf(data) == protocol.MsgHello || !frames.Allow(time.Now()) {
			// A hello would have a token in it, and the protocol has only one.
			p.end("refused")
			sayClose(p.client, websocket.CloseProtocolError, "")
			return
		}
		p.client.SetReadDeadline(time.Now().Add(silent))
		if h := p.gate(data); h != nil {
			_ = h.send(data) // its reader sees why
		}
	}
}

// gate says where a client's frame goes now; nil if it waits or is dropped.
func (p *stream) gate(data []byte) *side {
	if protocol.TypeOf(data) == protocol.MsgTransferReady {
		// It can be back before arrive has let go of the frame it answers, and
		// would be lost: no command would get through until the next crossing.
		p.cw.Lock()
		p.cw.Unlock() //nolint:staticcheck // only waits for arrive
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	switch protocol.TypeOf(data) {
	case protocol.MsgInput:
		if p.held == "" {
			return p.host
		}
		p.kept = append(p.kept, data)
		if n := len(p.kept); n > keptInputs {
			p.kept = p.kept[n-keptInputs:]
		}
		return nil
	case protocol.MsgFire, protocol.MsgCmd, protocol.MsgBoard, protocol.MsgDisembark:
		if p.held != "" || p.unread != "" {
			return nil
		}
	case protocol.MsgTransferReady:
		if id, err := protocol.DecodeTransferReady(data[2:]); err == nil && id == p.unread {
			p.unread = ""
		}
		return nil // it is between the client and the gate
	case protocol.MsgPing:
		if p.host == nil {
			if ping, err := protocol.DecodePing(data[2:]); err == nil {
				go p.tell(nil, protocol.EncodePong(protocol.Pong{TSMs: ping.TSMs}))
			}
		}
	}
	return p.host
}

// tell passes a frame of h to the client, if h still has the player.
func (p *stream) tell(h *side, data []byte) bool {
	p.cw.Lock()
	defer p.cw.Unlock()
	if p.now() != h {
		return true
	}
	if p.say(data) != nil {
		p.end("lost")
		p.client.Close()
		return p.now() != h // it quit just now: h is read to its end
	}
	return true
}

// open lets the kept inputs through to the host there is now. Under p.mu.
func (p *stream) open() {
	h, kept := p.host, p.kept
	p.held, p.kept = "", nil
	if h == nil {
		return
	}
	for _, data := range kept { // before any newer one: gate waits for p.mu
		if h.send(data) != nil {
			return
		}
	}
}

// fromHost carries one host's frames until its stream ends.
func (p *stream) fromHost(h *side) {
	defer p.wg.Done()
	defer h.conn.Close()
	// The host measures the way to the player with WebSocket pings, and
	// judges shots by it: they go through, and so do the answers. One that is
	// still ahead only wants to know that somebody listens.
	h.conn.SetPingHandler(func(data string) error {
		h.conn.SetReadDeadline(time.Now().Add(silent))
		to, kind := p.client, websocket.PingMessage
		if p.now() != h {
			to, kind = h.conn, websocket.PongMessage
		}
		_ = to.WriteControl(kind, []byte(data), time.Now().Add(time.Second))
		return nil
	})
	for {
		_, data, err := h.conn.ReadMessage()
		if err != nil {
			p.hostEnded(h, err)
			return
		}
		h.conn.SetReadDeadline(time.Now().Add(silent))
		typ := protocol.TypeOf(data)
		if typ == protocol.MsgTransfer {
			if t, err := protocol.DecodeTransfer(data[2:]); err != nil || !p.crossing(h, t, data) {
				return
			}
			continue
		}
		if typ == protocol.MsgPlaceData {
			p.mu.Lock()
			from := h
			if p.next == h {
				from = p.host // it goes to the client as it is
			}
			p.mu.Unlock()
			if !p.tell(from, data) {
				return
			}
			continue
		}
		if !p.tell(h, data) {
			return
		}
	}
}

// crossing is a transfer frame of host h. False: the client is gone.
func (p *stream) crossing(h *side, t protocol.Transfer, data []byte) bool {
	p.mu.Lock()
	mine, ahead := p.host == h, p.next == h
	p.mu.Unlock()
	switch {
	case ahead && t.Phase == protocol.PhaseArrive && t.ID == h.id:
		return p.arrive(h, t, data)
	case !mine:
		return true // of a host that no longer has the player
	}
	switch t.Phase {
	case protocol.PhaseApproach:
		p.wg.Add(1)
		go p.openAhead(h, t)
	case protocol.PhaseHold:
		p.mu.Lock()
		p.held = t.ID
		p.mu.Unlock()
		time.AfterFunc(holdFor, func() { p.searchIf(t.ID) })
	}
	if !p.tell(h, data) {
		return false
	}
	if t.Phase == protocol.PhaseCancel || t.Phase == protocol.PhaseRefused {
		p.mu.Lock()
		if p.next != nil && p.next.id == t.ID {
			p.next.conn.Close()
			p.next = nil
		}
		if p.held != "" && p.held == t.ID {
			p.open()
		}
		p.mu.Unlock()
	}
	return true
}

// openAhead opens the stream to the place the ship is flying to. Without it
// the player still arrives, by a search.
func (p *stream) openAhead(from *side, t protocol.Transfer) {
	defer p.wg.Done()
	ctx, cancel := context.WithTimeout(context.Background(), dbTimeout)
	defer cancel()
	to, err := p.g.db.HostOf(ctx, mesh.Place{ID: t.Place})
	var who mesh.Route
	if err == nil {
		who, err = p.g.db.Locate(ctx, p.hello.Token)
	}
	if err != nil {
		log.Printf("gateway: ahead to %s: %v", t.Place, err)
		return
	}
	to.CharacterID, to.Epoch = who.CharacterID, who.Epoch
	as := mesh.NewStream(to, p.ip)
	as.Transfer = t.ID
	conn, err := p.g.dial(ctx, to, as, p.query)
	if err != nil {
		log.Printf("gateway: ahead to %s: %v", t.Place, err)
		return
	}
	h := &side{conn: conn, id: t.ID}
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.ended || p.host != from {
		conn.Close()
		return
	}
	if p.next != nil {
		p.next.conn.Close()
	}
	p.next = h
	p.wg.Add(1)
	go p.fromHost(h)
}

// arrive makes h the player's host: it has the character now.
func (p *stream) arrive(h *side, t protocol.Transfer, data []byte) bool {
	p.cw.Lock()
	defer p.cw.Unlock()
	if p.over() {
		return true
	}
	if p.say(data) != nil {
		p.end("lost")
		p.client.Close()
		return false
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.ended {
		return true
	}
	old := p.host
	p.host, p.next, p.unread = h, nil, t.ID
	p.open()
	if old != nil {
		old.conn.Close()
	}
	switches.WithLabelValues("arrive").Inc()
	return true
}

// hostEnded is the end of a host's stream.
func (p *stream) hostEnded(h *side, err error) {
	code, text := closeOf(err)
	p.mu.Lock()
	if p.next == h {
		p.next = nil
	}
	if p.host != h || p.ended {
		p.mu.Unlock()
		return // nobody is waiting for it
	}
	search := p.travel && (code == 0 || code == websocket.CloseGoingAway || code == mesh.CloseNotOwner)
	if search {
		p.host = nil
		// In a crossing the other host may have the player already, and says
		// so; the hold's own clock looks after the rest.
		wait := p.held != "" && p.next != nil
		if p.held == "" {
			p.held = "again"
		}
		id := p.held
		p.mu.Unlock()
		if !wait {
			p.searchIf(id)
		}
		return
	}
	p.mu.Unlock()
	switch code {
	case 0:
		// The game reconnects, and is taken to whoever has the character.
		p.end("host_lost")
		code = websocket.CloseGoingAway
	case mesh.CloseNotOwner:
		code = websocket.CloseTryAgainLater
	case protocol.CloseIdle:
		idleKicks.Inc()
	}
	p.end("host")
	sayClose(p.client, code, text)
	p.client.Close()
}

// searchIf looks for the character's owner in the database, if the gate is
// still closed for id, and takes the player there with a full join.
func (p *stream) searchIf(id string) {
	p.cw.Lock()
	p.mu.Lock()
	if p.held != id || p.ended {
		p.mu.Unlock()
		p.cw.Unlock()
		return
	}
	p.held = "searching"
	old, next := p.host, p.next
	p.host, p.next = nil, nil
	p.wg.Add(1)
	p.mu.Unlock()
	p.cw.Unlock()
	go func() {
		defer p.wg.Done()
		for _, h := range []*side{old, next} {
			if h != nil {
				h.conn.Close()
			}
		}
		conn, first, code := p.g.attach(p.ctx, p.hello, p.ip, p.query)
		if code == mesh.CloseNoRoom { // its body is gone, and others have the room
			p.uncount()
			var s *spot
			conn, first, s, code = p.login()
			if s != nil && p.queue {
				conn, first, code = p.wait(s)
			} else if s != nil {
				p.g.line.leave(s, "turned_away")
			}
		}
		if p.take(conn, first, code) {
			switches.WithLabelValues("again").Inc()
		}
	}()
}

// tooLate gives back h, which let the player in while the stream ended.
func (p *stream) tooLate(h *side) {
	if p.why() != "quit" {
		h.conn.Close()
		return
	}
	h.quit()
	p.wg.Add(1)
	go p.fromHost(h)
}

// take makes conn the player's host, with a full join. False: there is none, or
// nobody to have it.
func (p *stream) take(conn *websocket.Conn, first []byte, code int) bool {
	if conn == nil {
		if code == mesh.CloseNoRoom {
			code = websocket.CloseTryAgainLater
		}
		p.end("no_host")
		sayClose(p.client, code, "")
		p.client.Close()
		return false
	}
	h := &side{conn: conn}
	p.cw.Lock()
	defer p.cw.Unlock()
	if p.over() {
		p.tooLate(h)
		return false
	}
	if p.say(first) != nil {
		conn.Close()
		p.end("lost")
		p.client.Close()
		return false
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.ended {
		p.tooLate(h)
		return false
	}
	p.host, p.kept, p.unread = h, nil, "" // the inputs were for a world that is over
	p.open()
	p.wg.Add(1)
	go p.fromHost(h)
	return true
}
