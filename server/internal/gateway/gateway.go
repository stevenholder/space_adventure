// Package gateway is the mesh's one public door (docs/SERVER-MESH.md
// "Connections"). It reads a player's token once, asks the database which host
// has the character, and relays frames between the two. It decides nothing
// about ownership and remembers nothing: losing a gateway loses connections,
// and the players reconnect through another.
package gateway

import (
	"bytes"
	"context"
	"crypto/rand"
	"errors"
	"fmt"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
	"sync"
	"time"

	"github.com/gorilla/websocket"
	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"

	"space-adventure/server/internal/gate"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
)

const (
	// silent is how long either side may say nothing: a client sends inputs
	// or pings, a host pings every 3 s.
	silent       = 10 * time.Second
	writeTimeout = 10 * time.Second
	dbTimeout    = 3 * time.Second
	// tries is how often an owner is looked up before the player is told to
	// come back later, and between how long it waits in between.
	tries   = 5
	between = 500 * time.Millisecond
)

var (
	online = promauto.NewGauge(prometheus.GaugeOpts{Name: "space_adventure_gateway_streams", Help: "Players relayed to a host now."})
	ends   = promauto.NewCounterVec(prometheus.CounterOpts{Name: "space_adventure_gateway_ends_total",
		Help: "Connections ended, by reason: quit, lost, host (it closed), host_lost, no_host, refused."}, []string{"reason"})
)

// Gateway relays players to the hosts of one mesh.
type Gateway struct {
	db     *mesh.DB
	secret []byte
	home   mesh.Place // where guests start, and whose host serves the site
	gate   *gate.Gate
	up     websocket.Upgrader
	dialer websocket.Dialer

	mu      sync.Mutex
	streams map[*stream]struct{}
	closing bool
	wg      sync.WaitGroup
}

// stream is one player: the public side and the private one.
type stream struct {
	client, host *websocket.Conn
	once         sync.Once
	reason       string
}

// end notes why the stream ended. The first reason counts: what follows is
// the other side of it.
func (p *stream) end(reason string) { p.once.Do(func() { p.reason = reason }) }

// drop ends both sides without a word. For the host that is a lost connection.
func (p *stream) drop() {
	p.client.Close()
	p.host.Close()
}

// New makes a gateway on db for hosts that share secret.
func New(db *mesh.DB, secret []byte, home string) (*Gateway, error) {
	if len(secret) < mesh.MinSecret {
		return nil, fmt.Errorf("SA_MESH_SECRET needs at least %d characters", mesh.MinSecret)
	}
	return &Gateway{db: db, secret: secret, home: mesh.Place{ID: home}, gate: gate.New(), streams: map[*stream]struct{}{},
		up: websocket.Upgrader{CheckOrigin: gate.CheckOrigin}, dialer: websocket.Dialer{HandshakeTimeout: 3 * time.Second}}, nil
}

// Handler is the public side: /ws, and everything else to the account site on
// the host of the home place.
func (g *Gateway) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/ws", g.serveWS)
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "ok") })
	mux.HandleFunc("/mesh/", http.NotFound) // between gateways and hosts
	mux.HandleFunc("/", g.serveSite)
	return mux
}

// Ready is whether players can be let in: the database answers.
func (g *Gateway) Ready(ctx context.Context) bool {
	g.mu.Lock()
	closing := g.closing
	g.mu.Unlock()
	return !closing && g.db.Ping(ctx) == nil
}

// Close sends everybody away. Their characters stay in the world for a moment
// and are found there through another gateway.
func (g *Gateway) Close() {
	g.mu.Lock()
	g.closing = true
	for p := range g.streams {
		sayClose(p.client, websocket.CloseGoingAway, "")
		p.drop()
	}
	g.mu.Unlock()
	g.wg.Wait()
}

func (g *Gateway) serveSite(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), dbTimeout)
	to, err := g.db.HostOf(ctx, g.home)
	cancel()
	if err != nil {
		w.Header().Set("Retry-After", "5")
		http.Error(w, "The game is restarting. Try again in a moment.", http.StatusServiceUnavailable)
		return
	}
	ip := gate.ClientIP(r)
	(&httputil.ReverseProxy{Rewrite: func(p *httputil.ProxyRequest) {
		p.SetURL(&url.URL{Scheme: "http", Host: to.Addr})
		p.Out.Host = p.In.Host
		// The site limits logins by address, and believes these headers.
		p.Out.Header.Del("CF-Connecting-IP")
		p.Out.Header.Set("X-Forwarded-For", ip)
		for _, h := range []string{"X-Forwarded-Proto", "X-Forwarded-Host"} {
			if v := p.In.Header.Get(h); v != "" {
				p.Out.Header.Set(h, v)
			}
		}
	}}).ServeHTTP(w, r)
}

func sayClose(c *websocket.Conn, code int, text string) {
	_ = c.WriteControl(websocket.CloseMessage, websocket.FormatCloseMessage(code, text), time.Now().Add(time.Second))
}

func (g *Gateway) serveWS(w http.ResponseWriter, r *http.Request) {
	ip := gate.ClientIP(r)
	if !g.gate.Admit(ip, time.Now()) {
		http.Error(w, "too many connections from this address", http.StatusTooManyRequests)
		return
	}
	defer g.gate.Release(ip)
	c, err := g.up.Upgrade(w, r, nil)
	if err != nil {
		return
	}
	defer c.Close()
	c.SetReadLimit(protocol.MaxMessageSize)
	c.SetReadDeadline(time.Now().Add(silent))
	_, data, err := c.ReadMessage()
	if err != nil {
		return
	}
	typ, payload, err := protocol.DecodeFrame(data)
	var hello protocol.Hello
	if err == nil && typ == protocol.MsgHello {
		hello, err = protocol.DecodeHello(payload)
	}
	if err != nil || typ != protocol.MsgHello {
		sayClose(c, websocket.CloseProtocolError, "")
		return
	}

	h, first, code := g.attach(r.Context(), hello, ip, r.URL.RawQuery)
	if h == nil {
		reason := "refused"
		if code == websocket.CloseTryAgainLater {
			reason = "no_host"
		}
		ends.WithLabelValues(reason).Inc()
		sayClose(c, code, "")
		return
	}
	p := &stream{client: c, host: h}
	defer p.drop()
	g.mu.Lock()
	if g.closing {
		g.mu.Unlock()
		sayClose(c, websocket.CloseGoingAway, "")
		return
	}
	g.streams[p] = struct{}{}
	g.wg.Add(1)
	g.mu.Unlock()
	online.Inc()
	defer func() {
		online.Dec()
		g.mu.Lock()
		delete(g.streams, p)
		g.mu.Unlock()
		g.wg.Done()
	}()
	ends.WithLabelValues(p.relay(first)).Inc()
}

// attach finds the character's host and opens its stream there. It returns the
// host's first frame, or the code to close the client with.
func (g *Gateway) attach(ctx context.Context, hello protocol.Hello, ip, query string) (*websocket.Conn, []byte, int) {
	token := hello.Token
	if token == "" {
		token = "anon-" + rand.Text() // only a guest server lets it in
	}
	hello.Token = ""
	first := protocol.EncodeHello(hello) // no host is told the token
	for try := range tries {
		if try > 0 {
			select {
			case <-ctx.Done():
				return nil, nil, websocket.CloseGoingAway
			case <-time.After(between):
			}
		}
		one, cancel := context.WithTimeout(ctx, dbTimeout)
		to, err := g.db.Locate(one, token)
		if errors.Is(err, mesh.ErrNoCharacter) {
			var known bool
			if known, err = g.guest(one, token, hello.Name); err == nil && !known {
				cancel()
				return nil, nil, websocket.ClosePolicyViolation
			}
			if err == nil {
				to, err = g.db.Locate(one, token)
			}
		}
		cancel()
		if err != nil {
			log.Printf("gateway: %v", err)
			continue
		}
		if to.HostUID == "" {
			continue // its host is gone and no other has the place yet
		}
		head := http.Header{mesh.SignHeader: {mesh.Sign(g.secret, mesh.NewStream(to, ip))}}
		h, _, err := g.dialer.DialContext(ctx, "ws://"+to.Addr+mesh.StreamPath+"?"+query, head)
		if err != nil {
			log.Printf("gateway: host %s: %v", to.HostUID, err)
			continue
		}
		h.SetReadLimit(protocol.MaxServerMessageSize)
		h.SetReadDeadline(time.Now().Add(silent))
		h.SetWriteDeadline(time.Now().Add(writeTimeout))
		if err = h.WriteMessage(websocket.BinaryMessage, first); err == nil {
			var data []byte
			if _, data, err = h.ReadMessage(); err == nil {
				return h, data, 0
			}
		}
		h.Close()
		if code, _ := closeOf(err); code != 0 && code != mesh.CloseNotOwner {
			return nil, nil, code // 1008, 4001: the host's word is final
		}
	}
	return nil, nil, websocket.CloseTryAgainLater
}

// guest asks the home place for a guest's row. False: no guests there.
func (g *Gateway) guest(ctx context.Context, token, name string) (bool, error) {
	to, err := g.db.HostOf(ctx, g.home)
	if err != nil {
		return false, err
	}
	body := mesh.Sign(g.secret, mesh.NewGuest(token, name, to.HostUID))
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, "http://"+to.Addr+mesh.GuestPath, strings.NewReader(body))
	if err != nil {
		return false, err
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return false, err
	}
	res.Body.Close()
	switch res.StatusCode {
	case http.StatusOK:
		return true, nil
	case http.StatusForbidden:
		return false, nil
	}
	return false, fmt.Errorf("a guest's row: %s", res.Status)
}

// closeOf is the close frame in err. 0: there was none, the connection broke.
func closeOf(err error) (int, string) {
	var ce *websocket.CloseError
	if !errors.As(err, &ce) || ce.Code == websocket.CloseAbnormalClosure {
		return 0, ""
	}
	if ce.Code == websocket.CloseNoStatusReceived {
		return websocket.CloseNormalClosure, ""
	}
	return ce.Code, ce.Text
}

// relay passes frames both ways until one side ends, and says how.
func (p *stream) relay(first []byte) string {
	// The host measures the way to the player with WebSocket pings, and
	// judges shots by it: they go through, and so do the answers.
	p.host.SetPingHandler(func(data string) error {
		p.host.SetReadDeadline(time.Now().Add(silent))
		_ = p.client.WriteControl(websocket.PingMessage, []byte(data), time.Now().Add(time.Second))
		return nil
	})
	p.client.SetPongHandler(func(data string) error {
		_ = p.host.WriteControl(websocket.PongMessage, []byte(data), time.Now().Add(time.Second))
		return nil
	})
	if send(p.client, first) != nil {
		return "lost" // drop tells the host
	}
	done := make(chan struct{})
	go func() { p.toHost(); close(done) }()
	p.toClient()
	p.drop() // so toHost ends as well
	<-done
	return p.reason
}

func send(c *websocket.Conn, data []byte) error {
	c.SetWriteDeadline(time.Now().Add(writeTimeout))
	return c.WriteMessage(websocket.BinaryMessage, data)
}

// toHost carries the player's frames.
func (p *stream) toHost() {
	hello := []byte{byte(protocol.MsgHello), byte(protocol.MsgHello >> 8)}
	for {
		_, data, err := p.client.ReadMessage()
		if err != nil {
			if code, _ := closeOf(err); code != 0 {
				p.end("quit")
				// The host saves, removes the character and closes.
				sayClose(p.host, websocket.CloseNormalClosure, "")
				return
			}
			p.end("lost")
			p.host.Close() // without a word
			return
		}
		if bytes.HasPrefix(data, hello) {
			// It would have a token in it, and the protocol has only one.
			p.end("refused")
			sayClose(p.client, websocket.CloseProtocolError, "")
			p.drop()
			return
		}
		p.client.SetReadDeadline(time.Now().Add(silent))
		if send(p.host, data) != nil {
			return // toClient sees why
		}
	}
}

// toClient carries the host's frames.
func (p *stream) toClient() {
	for {
		_, data, err := p.host.ReadMessage()
		if err != nil {
			code, text := closeOf(err)
			switch code {
			case 0:
				// The game reconnects, and is taken to whoever has the character.
				p.end("host_lost")
				code = websocket.CloseGoingAway
			case mesh.CloseNotOwner:
				code = websocket.CloseTryAgainLater
			}
			p.end("host")
			sayClose(p.client, code, text)
			return
		}
		p.host.SetReadDeadline(time.Now().Add(silent))
		if send(p.client, data) != nil {
			p.end("lost")
			return
		}
	}
}
