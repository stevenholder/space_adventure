// Package gateway is the mesh's one public door (docs/SERVER-MESH.md
// "Connections"). It reads a player's token once, asks the database which host
// has the character, and relays frames between the two. It decides nothing
// about ownership and remembers nothing: losing a gateway loses connections,
// and the players reconnect through another.
package gateway

import (
	"cmp"
	"context"
	"crypto/rand"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"slices"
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
		Help: "Connections ended, by reason: quit, lost, host (it closed), host_lost, no_host, no_room, refused, again (another connection)."}, []string{"reason"})
	players   = promauto.NewGaugeVec(prometheus.GaugeOpts{Name: "space_adventure_players", Help: "Characters in the world, by place."}, []string{"place"})
	idleKicks = promauto.NewCounter(prometheus.CounterOpts{Name: "space_adventure_idle_kicks_total", Help: "Players sent away for being idle while others waited."})
	sent      = promauto.NewCounter(prometheus.CounterOpts{Name: "space_adventure_sent_bytes_total", Help: "Bytes sent to players."})

	loginSeconds = promauto.NewHistogram(prometheus.HistogramOpts{Name: "space_adventure_gateway_login_seconds",
		Help:    "From a player's hello to the world: finding the character's host and what it takes to join there.",
		Buckets: []float64{.025, .05, .1, .25, .5, 1, 2.5, 5, 10}})
	dialErrors = promauto.NewCounter(prometheus.CounterOpts{Name: "space_adventure_gateway_dial_errors_total", Help: "Streams to a host that could not be opened."})

	switches = promauto.NewCounterVec(prometheus.CounterOpts{Name: "space_adventure_gateway_switches_total",
		Help: "Players taken to another stream on the same connection: arrive (a crossing), again (the host was lost or silent)."}, []string{"how"})
)

// Gateway relays players to the hosts of one mesh.
type Gateway struct {
	// IdleEvery is how often idle players are asked to make room for who waits.
	// Set before Run.
	IdleEvery time.Duration
	// Site is the address of the account site's process. Empty: the site of the
	// home place's host. Set before Handler serves.
	Site string

	db     *mesh.DB
	secret []byte
	home   mesh.Place // where guests start, and whose host serves the site if it has no process of its own
	gate   *gate.Gate
	line   *line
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
	return &Gateway{IdleEvery: 10 * time.Second, db: db, secret: secret, home: mesh.Place{ID: home}, gate: gate.New(), streams: map[*stream]struct{}{}, line: newLine(),
		up: websocket.Upgrader{CheckOrigin: gate.CheckOrigin}, dialer: websocket.Dialer{HandshakeTimeout: 3 * time.Second}}, nil
}

// Limit makes g keep to f, except for the accounts named (docs/PLAYER-LIMITS.md).
// Before Handler serves.
func (g *Gateway) Limit(f *limits.File, always []string) {
	g.line.limits, g.always = f, map[string]bool{}
	for _, id := range always {
		if id = strings.TrimSpace(id); id != "" {
			g.always[id] = true
		}
	}
}

// Run looks after the limits and what is said about them, until ctx ends.
func (g *Gateway) Run(ctx context.Context) {
	go g.line.limits.Watch(ctx, "game")
	go func() {
		for every(ctx, g.IdleEvery) {
			if err := g.makeRoom(ctx); err != nil && ctx.Err() == nil {
				log.Printf("gateway: idle players: %v", err)
			}
		}
	}()
	seen := map[string]int{} // places somebody was in, so that an empty one says 0
	for last := (time.Time{}); ; {
		if g.line.size() != 0 || time.Since(last) >= countEvery {
			last = time.Now()
			for place := range seen {
				seen[place] = 0
			}
			in := g.look(ctx)
			for _, place := range in {
				seen[place]++
			}
			for place, n := range seen {
				if in != nil {
					players.WithLabelValues(place).Set(float64(n))
				}
			}
		}
		if !every(ctx, time.Second) {
			return
		}
	}
}

// every waits for d. False: ctx is over.
func every(ctx context.Context, d time.Duration) bool {
	select {
	case <-ctx.Done():
		return false
	case <-time.After(d):
		return true
	}
}

// look counts who is in the world, and moves the line on. Nil: nobody knows.
func (g *Gateway) look(ctx context.Context) map[string]string {
	ctx, cancel := context.WithTimeout(ctx, dbTimeout)
	defer cancel()
	in, err := g.db.Players(ctx)
	if err != nil && ctx.Err() != context.Canceled {
		log.Printf("gateway: %v", err)
	}
	g.line.look(in)
	return in
}

// makeRoom picks the players who have been idle longest, one for each who waits
// for the same as the first in the line, and only where that helps it. The hosts
// warn them, and send them away when they are picked again later.
func (g *Gateway) makeRoom(ctx context.Context) error {
	place, n := g.line.first()
	if n == 0 || g.line.limits.Now().Idle == 0 {
		return nil
	}
	ctx, cancel := context.WithTimeout(ctx, 2*dbTimeout)
	defer cancel()
	hosts, err := g.db.Hosts(ctx)
	if err != nil {
		return err
	}
	type idler struct {
		mesh.Idler
		at string
	}
	var idle []idler
	for at := range hosts {
		if place != "" && at != place {
			continue
		}
		there, err := g.idlers(ctx, hosts[at], nil)
		if err != nil {
			log.Printf("gateway: idle players of %s: %v", at, err)
			continue
		}
		for _, i := range there {
			idle = append(idle, idler{i, at})
		}
	}
	slices.SortFunc(idle, func(a, b idler) int { return cmp.Compare(b.Seconds, a.Seconds) })
	pick := map[string][]string{}
	for _, i := range idle[:min(n, len(idle))] {
		pick[i.at] = append(pick[i.at], i.ID)
	}
	for at, ids := range pick {
		if _, err = g.idlers(ctx, hosts[at], ids); err != nil {
			log.Printf("gateway: idle players of %s: %v", at, err)
		}
	}
	return nil
}

func (g *Gateway) idlers(ctx context.Context, to mesh.Route, pick []string) (idle []mesh.Idler, err error) {
	res, err := g.post(ctx, to, mesh.IdlePath, mesh.NewIdle(to.HostUID, pick))
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return nil, errors.New(res.Status)
	}
	return idle, json.NewDecoder(res.Body).Decode(&idle)
}

// post sends a host something signed.
func (g *Gateway) post(ctx context.Context, to mesh.Route, path string, what any) (*http.Response, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, "http://"+to.Addr+path, strings.NewReader(mesh.Sign(g.secret, what)))
	if err != nil {
		return nil, err
	}
	return http.DefaultClient.Do(req)
}

// Handler is the public side: /ws, and everything else to the account site.
func (g *Gateway) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/ws", g.serveWS)
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "ok") })
	mux.HandleFunc("/mesh/", http.NotFound) // between gateways and hosts
	mux.HandleFunc("GET /pack/{place}/{sha}", g.servePack)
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

// servePack passes a place's world file on from its host (docs/FRONTIER.md).
func (g *Gateway) servePack(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), dbTimeout)
	to, err := g.db.HostOf(ctx, mesh.Place{ID: r.PathValue("place")})
	cancel()
	if err != nil {
		http.NotFound(w, r)
		return
	}
	(&httputil.ReverseProxy{ErrorHandler: func(w http.ResponseWriter, _ *http.Request, err error) {
		http.Error(w, "The place is restarting. Try again in a moment.", http.StatusServiceUnavailable)
	}, Rewrite: func(p *httputil.ProxyRequest) {
		p.SetURL(&url.URL{Scheme: "http", Host: to.Addr})
	}}).ServeHTTP(w, r)
}

func (g *Gateway) serveSite(w http.ResponseWriter, r *http.Request) {
	away := func(w http.ResponseWriter, _ *http.Request, err error) {
		if r.Context().Err() == nil {
			log.Printf("gateway: the account site: %v", err)
		}
		w.Header().Set("Retry-After", "5")
		http.Error(w, "The game is restarting. Try again in a moment.", http.StatusServiceUnavailable)
	}
	addr := g.Site
	if addr == "" {
		ctx, cancel := context.WithTimeout(r.Context(), dbTimeout)
		to, err := g.db.HostOf(ctx, g.home)
		cancel()
		if err != nil {
			away(w, r, err)
			return
		}
		addr = to.Addr
	}
	ip := gate.ClientIP(r)
	(&httputil.ReverseProxy{ErrorHandler: away, Rewrite: func(p *httputil.ProxyRequest) {
		p.SetURL(&url.URL{Scheme: "http", Host: addr})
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

	q := r.URL.Query()
	p := &stream{g: g, client: c, hello: hello, ip: ip, query: r.URL.RawQuery, travel: q.Get("mesh") == "1", queue: q.Get("queue") == "1", replay: q.Get("replay") == "1"}
	if hello.Token == "" {
		p.hello.Token = "anon-" + rand.Text() // only a guest server lets it in
	}
	p.ctx, p.cancel = context.WithCancel(context.Background())
	g.mu.Lock()
	if g.closing {
		g.mu.Unlock()
		sayClose(c, websocket.CloseGoingAway, "")
		return
	}
	g.streams[p] = struct{}{}
	g.wg.Add(1)
	g.mu.Unlock()
	defer func() {
		p.drop()
		p.uncount()
		g.mu.Lock()
		delete(g.streams, p)
		g.mu.Unlock()
		g.wg.Done()
	}()

	began := time.Now()
	h, first, s, code := p.login()
	switch {
	case code == mesh.CloseNoRoom && s != nil && p.queue:
		ends.WithLabelValues(p.relay(nil, s)).Inc()
	case code != 0:
		if s != nil {
			g.line.leave(s, "turned_away")
		}
		p.refuse(code)
	default:
		loginSeconds.Observe(time.Since(began).Seconds())
		p.host = &side{conn: h}
		ends.WithLabelValues(p.relay(first, nil)).Inc()
	}
}

// refuse ends a login with code.
func (p *stream) refuse(code int) {
	reason := "refused"
	switch code {
	case mesh.CloseNoRoom:
		reason, code = "no_room", websocket.CloseTryAgainLater
	case websocket.CloseTryAgainLater:
		reason = "no_host"
	}
	p.end(reason)
	ends.WithLabelValues(reason).Inc()
	sayClose(p.client, code, "")
}

// login lets the player in if that is possible without waiting. If not, the code
// is mesh.CloseNoRoom, with its spot in the line if there was one left.
func (p *stream) login() (h *websocket.Conn, first []byte, s *spot, code int) {
	g := p.g
	r, code := g.route(p.ctx, p.hello)
	if code != 0 {
		return nil, nil, nil, code
	}
	p.char, p.place = r.CharacterID, r.Place
	if r.Playing || g.always[r.AccountID] {
		p.count()
		if h, first, code = g.attach(p.ctx, p.hello, p.ip, p.query); code != mesh.CloseNoRoom {
			return h, first, nil, code
		}
		p.uncount() // it left just now
	}
	if g.line.size() < 0 {
		g.look(p.ctx) // the first login of all
	}
	r.Training = r.Training || p.replay
	s, old := g.line.join(p, r)
	if old != nil {
		old.end("again")
		sayClose(old.client, protocol.CloseAlreadyPlaying, "already playing")
		old.drop()
	}
	if s == nil {
		return nil, nil, nil, mesh.CloseNoRoom
	}
	select {
	case <-s.turn:
		h, first, code = p.ask(s)
		if code != mesh.CloseNoRoom {
			return h, first, nil, code
		}
	default:
	}
	return nil, nil, s, mesh.CloseNoRoom
}

// ask is what a turn in the line is for.
func (p *stream) ask(s *spot) (h *websocket.Conn, first []byte, code int) {
	h, first, code = p.g.attach(p.ctx, p.hello, p.ip, p.query)
	if code == 0 {
		p.counted.Store(true) // by the turn
	}
	p.g.line.answer(s, code)
	return h, first, code
}

// wait stands in the line until the player is in or it is over.
func (p *stream) wait(s *spot) (h *websocket.Conn, first []byte, code int) {
	var told protocol.Queue
	var at time.Time
	t := time.NewTicker(time.Second)
	defer t.Stop()
	for {
		q := p.g.line.tell(s)
		now := q
		now.Seconds = 0 // a guess alone is no news
		if now != told || time.Since(at) >= tellEvery {
			told, at = now, time.Now()
			p.tell(nil, protocol.EncodeQueue(q))
		}
		select {
		case <-p.ctx.Done():
			how := "gave_up"
			if p.why() == "lost" {
				how = "lost"
			}
			p.g.line.leave(s, how)
			return nil, nil, websocket.CloseGoingAway
		case <-s.turn:
			if h, first, code = p.ask(s); code != mesh.CloseNoRoom {
				return h, first, code
			}
		case <-t.C:
		}
	}
}

// count and uncount say that the player is in, or may be.
func (p *stream) count() {
	if !p.counted.Swap(true) {
		p.g.line.in(p.char)
	}
}

func (p *stream) uncount() {
	if p.counted.Swap(false) {
		p.g.line.out(p.char, p.place)
	}
}

// locate finds the character's host. A guest's row is made if there is none.
func (g *Gateway) locate(ctx context.Context, hello protocol.Hello) (to mesh.Route, code int, err error) {
	ctx, cancel := context.WithTimeout(ctx, dbTimeout)
	defer cancel()
	to, err = g.db.Locate(ctx, hello.Token)
	if errors.Is(err, mesh.ErrNoCharacter) {
		var known bool
		if known, err = g.guest(ctx, hello.Token, hello.Name); err == nil && !known {
			return to, websocket.ClosePolicyViolation, nil
		}
		if err == nil {
			to, err = g.db.Locate(ctx, hello.Token)
		}
	}
	return to, 0, err
}

// route is locate, tried a few times.
func (g *Gateway) route(ctx context.Context, hello protocol.Hello) (mesh.Route, int) {
	for try := range tries {
		if try > 0 && !every(ctx, between) {
			return mesh.Route{}, websocket.CloseGoingAway
		}
		to, code, err := g.locate(ctx, hello)
		if err == nil {
			return to, code
		}
		log.Printf("gateway: %v", err)
	}
	return mesh.Route{}, websocket.CloseTryAgainLater
}

// attach finds the character's host and opens its stream there. It returns the
// host's first frame, or the code to close the client with; mesh.CloseNoRoom if
// the place is full.
func (g *Gateway) attach(ctx context.Context, hello protocol.Hello, ip, query string) (*websocket.Conn, []byte, int) {
	quiet := hello
	quiet.Token = ""
	first := protocol.EncodeHello(quiet) // no host is told the token
	for try := range tries {
		if try > 0 && !every(ctx, between) {
			return nil, nil, websocket.CloseGoingAway
		}
		to, code, err := g.locate(ctx, hello)
		if code != 0 {
			return nil, nil, code
		}
		if err != nil {
			log.Printf("gateway: %v", err)
			continue
		}
		if to.HostUID == "" {
			continue // its host is gone and no other has the place yet
		}
		as := mesh.NewStream(to, ip)
		if to.Recent {
			as.Room = mesh.RoomRecent
		}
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
		if code, _ = closeOf(err); code != 0 && code != mesh.CloseNotOwner {
			return nil, nil, code // 4412, 1008, 4001: the host's word is final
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
	res, err := g.post(ctx, to, mesh.GuestPath, mesh.NewGuest(token, name, to.HostUID))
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
