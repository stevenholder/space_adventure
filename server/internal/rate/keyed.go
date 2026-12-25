package rate

import (
	"sync"
	"time"
)

// Keyed is a bucket for each key, such as a caller's address. Safe for
// concurrent use.
type Keyed struct {
	hz, burst float64

	mu      sync.Mutex
	buckets map[string]*Bucket
	swept   time.Time
}

func NewKeyed(hz, burst float64) *Keyed {
	return &Keyed{hz: hz, burst: burst, buckets: map[string]*Bucket{}}
}

// Allow takes one token from key's bucket.
func (k *Keyed) Allow(key string, now time.Time) bool {
	k.mu.Lock()
	defer k.mu.Unlock()
	// A bucket that has had the time to fill up is the same as none.
	full := time.Duration(k.burst / k.hz * float64(time.Second))
	if now.Sub(k.swept) >= full {
		for id, b := range k.buckets {
			if now.Sub(b.last) >= full {
				delete(k.buckets, id)
			}
		}
		k.swept = now
	}
	b := k.buckets[key]
	if b == nil {
		b = New(k.hz, k.burst, now)
		k.buckets[key] = b
	}
	return b.Allow(now)
}
