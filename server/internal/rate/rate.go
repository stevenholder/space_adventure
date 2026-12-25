// Package rate is the token bucket that the gateway and the hosts hold a
// connection to.
package rate

import (
	"math"
	"time"
)

// Bucket is refilled from wall-clock time (not a list of timestamps). Not safe
// for concurrent use: a connection's frames are read by one goroutine.
type Bucket struct {
	tokens float64
	last   time.Time
	hz     float64 // refill per second
	burst  float64 // bucket size, and the starting fill
}

// New is a full bucket.
func New(hz, burst float64, now time.Time) *Bucket {
	return &Bucket{tokens: burst, last: now, hz: hz, burst: burst}
}

// Allow refills for elapsed time then takes one token if available. A caller
// that gets false must not act.
func (b *Bucket) Allow(now time.Time) bool {
	if d := now.Sub(b.last); d > 0 {
		b.tokens = math.Min(b.burst, b.tokens+d.Seconds()*b.hz)
		b.last = now
	}
	if b.tokens < 1 {
		return false
	}
	b.tokens--
	return true
}

// Frames is what one connection may send, of every kind together: ten times
// what a game sends (an input a tick, a shot, a ping), and room for all that a
// stalled line can deliver at once before the silence rule ends it
// (docs/PROTOCOL.md "Limits on what a client sends"). More is no game, and the
// connection is closed.
func Frames(now time.Time) *Bucket { return New(300, 1500, now) }
