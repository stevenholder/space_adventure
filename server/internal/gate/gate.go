// Phase 6 — the LAN-exposure gatekeeper (ROADMAP tasks 7 and 8; C52).
//
// Until now the server trusted its network: kind-local, one player, every
// connection ours. Traefik on the LAN retires that. Three checks, all
// BEFORE the upgrade completes, so a refused caller costs one HTTP
// response and no goroutines:
//
//   - Origin: a native client (ClientWebSocket, the harnesses) sends no
//     Origin header and is allowed; a BROWSER always sends one, and it
//     must be on the SA_ALLOWED_ORIGINS comma-separated allowlist. This
//     retires the "must change together before public exposure" note the
//     upgrader has carried since Phase 2 — the token's own note stands,
//     per the Deferred table ("real accounts when players other than us").
//   - Per-IP connection cap: one machine gets maxConnsPerIP live sockets;
//     more is either a bug loop or a flood, and both starve the players
//     already seated.
//   - Hello/join rate: joins from one IP are token-bucket limited. A
//     reconnecting client is well inside it; a hammering loop is not.

package gate

import (
	"net"
	"net/http"
	"net/netip"
	"os"
	"strings"
	"sync"
	"time"

	"space-adventure/server/internal/rate"
)

const (
	// maxConnsPerIP allows a whole harness sweep from one machine (t7
	// holds ten sockets at once) with headroom; the twenty-first live
	// socket from one address is a flood, not a household.
	maxConnsPerIP = 20
	// joinBurst tokens, refilled at joinPerSec: a client crash-looping at
	// 1 Hz reconnects forever; forty joins in one second does not.
	joinBurst  = 20
	joinPerSec = 2.0
)

// Gate tracks per-IP live connections and join tokens. One per
// public listener; all methods are safe for concurrent use.
type Gate struct {
	mu    sync.Mutex
	conns map[string]int
	joins *rate.Keyed
}

func New() *Gate {
	return &Gate{conns: make(map[string]int), joins: rate.NewKeyed(joinPerSec, joinBurst)}
}

// Admit reports whether a new connection from ip may proceed, counting it
// if so. Callers MUST pair every true with a Release(ip).
func (g *Gate) Admit(ip string, now time.Time) bool {
	g.mu.Lock()
	defer g.mu.Unlock()

	if g.conns[ip] >= maxConnsPerIP {
		return false
	}
	if !g.joins.Allow(ip, now) {
		return false
	}
	g.conns[ip]++
	return true
}

func (g *Gate) Release(ip string) {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.conns[ip] > 1 {
		g.conns[ip]--
	} else {
		delete(g.conns, ip)
	}
}

// ClientIP is the caller's address for the per-IP gate, chosen so a
// public client cannot spoof its way past the caps:
//
//   - CF-Connecting-IP when present: the public path is Cloudflare-
//     proxied, and this is the one header Cloudflare sets to the real
//     client, unforgeable through that path.
//   - else the LAST X-Forwarded-For entry: appended by Traefik, i.e. the
//     peer Traefik actually saw. The first entry is CLIENT-SUPPLIED and
//     trusting it (as this function first did) let anyone rotate fake
//     addresses to dodge the rate limit.
//   - else RemoteAddr (direct connections, kind, tests).
//
// An IPv6 caller is its /64, the network one home or one rented server is
// given: it may use any of the addresses in it.
func ClientIP(r *http.Request) string {
	if cf := strings.TrimSpace(r.Header.Get("CF-Connecting-IP")); cf != "" {
		return caller(cf)
	}
	if xff := r.Header.Get("X-Forwarded-For"); xff != "" {
		parts := strings.Split(xff, ",")
		return caller(strings.TrimSpace(parts[len(parts)-1]))
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return caller(host)
}

// caller is ip, or the first address of its /64. The gateway hands it on to the
// site as an address, so it is one still.
func caller(ip string) string {
	a, err := netip.ParseAddr(ip)
	if err != nil {
		return ip
	}
	if a = a.Unmap(); a.Is4() {
		return a.String()
	}
	return netip.PrefixFrom(a.WithZone(""), 64).Masked().Addr().String()
}

// CheckOrigin is the upgrader's CheckOrigin: no Origin header (native
// clients) passes; a browser origin must be allowlisted.
func CheckOrigin(r *http.Request) bool {
	origin := r.Header.Get("Origin")
	if origin == "" {
		return true
	}
	for _, allowed := range strings.Split(os.Getenv("SA_ALLOWED_ORIGINS"), ",") {
		if allowed != "" && strings.EqualFold(strings.TrimSpace(allowed), origin) {
			return true
		}
	}
	return false
}
