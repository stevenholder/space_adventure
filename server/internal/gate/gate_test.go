package gate

import (
	"net/http"
	"testing"
	"time"
)

func TestGatekeeperConnCap(t *testing.T) {
	g := New()
	now := time.Now()
	for i := 0; i < maxConnsPerIP; i++ {
		// Space admits a second apart so the rate bucket never interferes
		// with what this test measures.
		now = now.Add(time.Second)
		if !g.Admit("10.0.0.1", now) {
			t.Fatalf("admit %d refused under the cap", i+1)
		}
	}
	if g.Admit("10.0.0.1", now.Add(time.Second)) {
		t.Fatal("admit over the cap succeeded")
	}
	// A different address is unaffected.
	if !g.Admit("10.0.0.2", now) {
		t.Fatal("second IP refused")
	}
	// Releasing one frees one slot.
	g.Release("10.0.0.1")
	if !g.Admit("10.0.0.1", now.Add(2*time.Second)) {
		t.Fatal("admit after release refused")
	}
}

func TestGatekeeperJoinRate(t *testing.T) {
	g := New()
	now := time.Now()
	admitted := 0
	for i := 0; i < joinBurst*3; i++ {
		if g.Admit("10.0.0.9", now) {
			admitted++
			g.Release("10.0.0.9") // short-lived: the conn cap never binds
		}
	}
	if admitted != joinBurst {
		t.Fatalf("flood at one instant admitted %d, want the burst %d", admitted, joinBurst)
	}
	// A reconnecting client at 1 Hz is inside the refill forever.
	for i := 0; i < 30; i++ {
		now = now.Add(time.Second)
		if !g.Admit("10.0.0.9", now) {
			t.Fatalf("1 Hz reconnect refused at second %d", i)
		}
		g.Release("10.0.0.9")
	}
}

func TestCheckOrigin(t *testing.T) {
	t.Setenv("SA_ALLOWED_ORIGINS", "https://game.example, http://lan.local")
	mk := func(origin string) *http.Request {
		r, _ := http.NewRequest("GET", "/ws", nil)
		if origin != "" {
			r.Header.Set("Origin", origin)
		}
		return r
	}
	if !CheckOrigin(mk("")) {
		t.Fatal("native client (no Origin) refused")
	}
	if !CheckOrigin(mk("https://game.example")) {
		t.Fatal("allowlisted origin refused")
	}
	if !CheckOrigin(mk("HTTP://LAN.LOCAL")) {
		t.Fatal("case-folded allowlisted origin refused")
	}
	if CheckOrigin(mk("https://evil.example")) {
		t.Fatal("unlisted origin accepted")
	}
	t.Setenv("SA_ALLOWED_ORIGINS", "")
	if CheckOrigin(mk("https://game.example")) {
		t.Fatal("browser origin accepted with an empty allowlist")
	}
	if !CheckOrigin(mk("")) {
		t.Fatal("native client refused with an empty allowlist")
	}
}

func TestClientIPUnspoofable(t *testing.T) {
	r, _ := http.NewRequest("GET", "/ws", nil)
	r.RemoteAddr = "10.42.0.7:51234"
	if ip := ClientIP(r); ip != "10.42.0.7" {
		t.Fatalf("remote addr ip = %q", ip)
	}
	// The LAST XFF entry is Traefik-appended (the peer it saw); the first
	// is client-supplied and must never win — a spoofer sends
	// "X-Forwarded-For: <random>" to rotate identities.
	r.Header.Set("X-Forwarded-For", "6.6.6.6, 192.168.1.50")
	if ip := ClientIP(r); ip != "192.168.1.50" {
		t.Fatalf("xff ip = %q, want the Traefik-appended last hop", ip)
	}
	// Behind Cloudflare the real client is CF-Connecting-IP; XFF's last
	// entry would be a Cloudflare edge (useless for per-client limits).
	r.Header.Set("CF-Connecting-IP", "203.0.113.9")
	if ip := ClientIP(r); ip != "203.0.113.9" {
		t.Fatalf("cf ip = %q", ip)
	}
}

// A home has a /64 of IPv6 addresses to pick from: they are one caller, and the
// site, which gets the answer from the gateway, reads it the same way.
func TestClientIPv6(t *testing.T) {
	for in, want := range map[string]string{
		"2001:db8:1:2:aaaa::1": "2001:db8:1:2::",
		"2001:db8:1:2:bbbb::9": "2001:db8:1:2::",
		"2001:db8:1:2::":       "2001:db8:1:2::",
		"2001:db8:1:3::1":      "2001:db8:1:3::",
		"::ffff:203.0.113.9":   "203.0.113.9",
		"203.0.113.9":          "203.0.113.9",
	} {
		r, _ := http.NewRequest("GET", "/ws", nil)
		r.Header.Set("CF-Connecting-IP", in)
		if got := ClientIP(r); got != want {
			t.Errorf("%s = %q, want %q", in, got, want)
		}
	}
}
