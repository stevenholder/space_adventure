package rate

import (
	"testing"
	"time"
)

func TestKeyed(t *testing.T) {
	now := time.Unix(0, 0)
	k := NewKeyed(0.2, 5)
	for i := range 7 {
		if got, want := k.Allow("a", now), i < 5; got != want {
			t.Errorf("try %d: %v, want %v", i+1, got, want)
		}
	}
	if !k.Allow("b", now) {
		t.Error("one address used up another's tries")
	}
	// Addresses that went away are forgotten, one that keeps trying is not.
	for range 10 {
		now = now.Add(5 * time.Second)
		k.Allow("a", now)
		k.Allow("a", now)
	}
	if k.Allow("a", now) || len(k.buckets) != 1 {
		t.Errorf("%d buckets kept, want a's, and a's empty", len(k.buckets))
	}
}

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
