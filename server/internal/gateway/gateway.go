// Package gateway is the mesh's one public door (docs/SERVER-MESH.md
// "Connections"). It reads a player's token once, asks the database which host
// has the character, and relays frames between the two. It decides nothing
// about ownership and remembers nothing: losing a gateway loses connections,
// and the players reconnect through another.
package gateway

import (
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
	"space-adventure/server/internal/limits"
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
	// countEvery is how often the players of each place are counted.
	countEvery = 5 * time.Second
)

var (
	online = promauto.NewGauge(prometheus.GaugeOpts{Name: "space_adventure_gateway_streams", Help: "Players relayed to a host now."})
	ends   = promauto.NewCounterVec(prometheus.CounterOpts{Name: "space_adventure_gateway_ends_total",
		Help: "Connections ended, by reason: quit, lost, host (it closed), host_lost, no_host, refused."}, []string{"reason"})
	players = promauto.NewGaugeVec(prometheus.GaugeOpts{Name: "space_adventure_players", Help: "Characters in the world, by place."}, []string{"place"})
	sent    = promauto.NewCounter(prometheus.CounterOpts{Name: "space_adventure_sent_bytes_total", Help: "Bytes sent to players."})

	loginSeconds = promauto.NewHistogram(prometheus.HistogramOpts{Name: "space_adventure_gateway_login_seconds",
		Help:    "From a player's hello to the world: finding the character's host and what it takes to join there.",
		Buckets: []float64{.025, .05, .1, .25, .5, 1, 2.5, 5, 10}})
	dialErrors = promauto.NewCounter(prometheus.CounterOpts{Name: "space_adventure_gateway_dial_errors_total", Help: "Streams to a host that could not be opened."})

	switches = promauto.NewCounterVec(prometheus.CounterOpts{Name: "space_adventure_gateway_switches_total",
		Help: "Players taken to another stream on the same connection: arrive (a crossing), again (the host was lost or silent)."}, []string{"how"})
)

// Gateway relays players to the hosts of one mesh.
type Gateway struct {
	db     *mesh.DB
	secret []byte
	home   mesh.Place // where guests start, and whose host serves the site
	gate   *gate.Gate
	limits *limits.File
	always map[string]bool // accounts that no limit keeps out
	up     websocket.Upgrader
	dialer websocket.Dialer

	mu      sync.Mutex
	streams map[*stream]struct{}
	closing bool
	wg      sync.WaitGroup
}

// New makes a gateway on db for hosts that share secret.
func New(db *mesh.DB, secret []byte, home string) (*Gateway, error) {
	if len(secret) < mesh.MinSecret {
		return nil, fmt.Errorf("SA_MESH_SECRET needs at least %d characters", mesh.MinSecret)
	}
	return &Gateway{db: db, secret: secret, home: mesh.Place{ID: home}, gate: gate.New(), streams: map[*stream]struct{}{},
		up: websocket.Upgrader{CheckOrigin: gate.CheckOrigin}, dialer: websocket.Dialer{HandshakeTimeout: 3 * time.Second}}, nil
}

// Limit makes g keep to f, except for the accounts named (docs/PLAYER-LIMITS.md).
// Before Handler serves.
func (g *Gateway) Limit(f *limits.File, always []string) {
	g.limits, g.always = f, map[string]bool{}
	for _, id := range always {
		if id = strings.TrimSpace(id); id != "" {
			g.always[id] = true
		}
	}
}

// Run looks after the limits and what is said about them, until ctx ends.
func (g *Gateway) Run(ctx context.Context) {
	go g.limits.Watch(ctx, "game")
	seen := map[string]int{} // places somebody was in, so that an empty one says 0
	for t := time.NewTicker(countEvery); ; {
		one, cancel := context.WithTimeout(ctx, dbTimeout)
		in, err := g.db.Players(one)
		cancel()
		if err == nil {
			for place := range seen {
				seen[place] = 0
			}
			for _, place := range in {
				seen[place]++
			}
			for place, n := range seen {
				players.WithLabelValues(place).Set(float64(n))
			}
		} else if ctx.Err() == nil {
			log.Printf("gateway: %v", err)
		}
		select {
		case <-ctx.Done():
			t.Stop()
			return
		case <-t.C:
		}
	}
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
		go p.drop()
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

	p := &stream{g: g, client: c, hello: hello, ip: ip, query: r.URL.RawQuery, travel: r.URL.Query().Get("mesh") == "1"}
	if hello.Token == "" {
		p.hello.Token = "anon-" + rand.Text() // only a guest server lets it in
	}
	began := time.Now()
	h, first, code := g.attach(r.Context(), p.hello, ip, p.query)
	if h == nil {
		reason := "refused"
		if code == websocket.CloseTryAgainLater {
			reason = "no_host"
		}
		ends.WithLabelValues(reason).Inc()
		sayClose(c, code, "")
		return
	}
	loginSeconds.Observe(time.Since(began).Seconds())
	p.host = &side{conn: h}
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
		as := mesh.NewStream(to, ip)
		if g.always[to.AccountID] {
			as.Room = mesh.RoomAlways
		}
		h, err := g.dial(ctx, to, as, query)
		if err != nil {
			dialErrors.Inc()
			log.Printf("gateway: host %s: %v", to.HostUID, err)
			continue
		}
		h.SetWriteDeadline(time.Now().Add(writeTimeout))
		if err = h.WriteMessage(websocket.BinaryMessage, first); err == nil {
			var data []byte
			if _, data, err = h.ReadMessage(); err == nil {
				return h, data, 0
			}
		}
		h.Close()
		code, _ := closeOf(err)
		if code == mesh.CloseNoRoom {
			return nil, nil, websocket.CloseTryAgainLater
		}
		if code != 0 && code != mesh.CloseNotOwner {
			return nil, nil, code // 1008, 4001: the host's word is final
		}
	}
	return nil, nil, websocket.CloseTryAgainLater
}

// dial opens a player's stream to a host.
func (g *Gateway) dial(ctx context.Context, to mesh.Route, as mesh.Stream, query string) (*websocket.Conn, error) {
	h, _, err := g.dialer.DialContext(ctx, "ws://"+to.Addr+mesh.StreamPath+"?"+query, http.Header{mesh.SignHeader: {mesh.Sign(g.secret, as)}})
	if err != nil {
		return nil, err
	}
	h.SetReadLimit(protocol.MaxServerMessageSize)
	h.SetReadDeadline(time.Now().Add(silent))
	return h, nil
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
