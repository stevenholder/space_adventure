package rate

import (
	"testing"
	"time"
)

func TestBucket(t *testing.T) {
	now := time.Unix(0, 0)
	b := New(10, 20, now)
	take := func(tries int) (n int) {
		for range tries {
			if b.Allow(now) {
				n++
			}
		}
		return n
	}
	for _, c := range []struct {
		after time.Duration
		want  int
	}{{0, 20}, {0, 0}, {500 * time.Millisecond, 5}, {-time.Second, 0}, {time.Hour, 20}} {
		now = now.Add(c.after)
		if got := take(50); got != c.want {
			t.Errorf("after %v: %d, want %d", c.after, got, c.want)
		}
	}
}
