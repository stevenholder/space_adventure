// Package limits is how many players the game and each of its places take
// (docs/PLAYER-LIMITS.md "Settings"): a file that the gateway and every host
// read again and again, so that a limit changes without a restart.
package limits

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"sync"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"
)

const (
	// Defaults, open to review (docs/PLAYER-LIMITS.md "The limits").
	defaultPlayers = 150
	defaultLine    = 1000
	defaultPlanet  = 64
	defaultSpace   = 128
	defaultIdle    = 15 // minutes

	every = 10 * time.Second
)

var (
	inForce = promauto.NewGaugeVec(prometheus.GaugeOpts{Name: "space_adventure_limit",
		Help: "How many players may be in a place; place=\"game\" is all of them together."}, []string{"place"})
	broken = promauto.NewCounter(prometheus.CounterOpts{Name: "space_adventure_limits_file_errors_total",
		Help: "Readings of the limits file that were not usable. The last good limits stay."})
)

// Place is the room in one place. The reserve is the part of the cap that
// ordinary logins, and ships to a planet, do not get.
type Place struct {
	Cap     int
	Reserve int
}

// Limits is all of them at one moment.
type Limits struct {
	Players int // 0 lets nobody new in
	Line    int
	Idle    time.Duration // without doing anything, before a player makes room for who waits; 0 is never
	places  map[string]Place
	cap     int // SA_MESH_CAPACITY, for a place the file does not name
}

// Place is the room in place id.
func (l Limits) Place(id string) Place {
	if p, ok := l.places[id]; ok {
		return p
	}
	return l.usual(id, l.cap)
}

// usual is a place with n as its cap, 0 for the default, and the usual
// reserve: an eighth, and in space a quarter.
func (l Limits) usual(id string, n int) Place {
	usual, share := defaultPlanet, 8
	if id == "space" {
		usual, share = defaultSpace, 4
	}
	if n == 0 {
		n = usual
	}
	return Place{n, n / share}
}

// parse reads the file's text on top of the defaults.
func parse(text []byte, capacity int) (Limits, error) {
	l := Limits{Players: defaultPlayers, Line: defaultLine, Idle: defaultIdle * time.Minute, places: map[string]Place{}, cap: capacity}
	var doc struct {
		Players *int     `json:"players"`
		Line    *int     `json:"line"`
		Idle    *float64 `json:"idle_minutes"`
		Places  map[string]struct {
			Cap     *int `json:"cap"`
			Reserve *int `json:"reserve"`
		} `json:"places"`
	}
	d := json.NewDecoder(bytes.NewReader(text))
	d.DisallowUnknownFields() // a typo would leave a default in force unseen
	if err := d.Decode(&doc); err != nil {
		return l, err
	}
	if _, err := d.Token(); !errors.Is(err, io.EOF) {
		return l, errors.New("something follows the object")
	}
	if doc.Players != nil {
		l.Players = *doc.Players
	}
	if doc.Line != nil {
		l.Line = *doc.Line
	}
	if doc.Idle != nil {
		l.Idle = time.Duration(*doc.Idle * float64(time.Minute))
	}
	if l.Players < 0 || l.Line < 1 || l.Idle < 0 {
		return l, fmt.Errorf("players %d, line %d, idle %v", l.Players, l.Line, l.Idle)
	}
	for id, p := range doc.Places {
		n := capacity
		if p.Cap != nil {
			if n = *p.Cap; n < 1 {
				return l, fmt.Errorf("%s: cap %d", id, n)
			}
		}
		q := l.usual(id, n)
		if p.Reserve != nil {
			q.Reserve = *p.Reserve
		}
		if q.Reserve < 0 || q.Reserve >= q.Cap {
			return l, fmt.Errorf("%s: a reserve of %d in a cap of %d", id, q.Reserve, q.Cap)
		}
		l.places[id] = q
	}
	return l, nil
}

// File is the limits in force. A nil one has the defaults.
type File struct {
	path     string
	capacity int
	mu       sync.Mutex
	now      Limits
	bad      string // the last complaint, so that it is logged once
}

// Open reads path, "" for no file. capacity is the cap of a place the file does not
// name, 0 for the default. An unusable file leaves the defaults in force.
func Open(path string, capacity int) *File {
	f := &File{path: path, capacity: capacity}
	f.now, _ = parse([]byte("{}"), capacity)
	f.read()
	return f
}

// Now is the limits in force.
func (f *File) Now() Limits {
	if f == nil {
		l, _ := parse([]byte("{}"), 0)
		return l
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.now
}

// read takes the file as it is now, or keeps what was.
func (f *File) read() {
	if f == nil || f.path == "" {
		return
	}
	text, err := os.ReadFile(f.path)
	var l Limits
	if err == nil {
		l, err = parse(text, f.capacity)
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	if err != nil {
		broken.Inc()
		if f.bad != err.Error() {
			f.bad = err.Error()
			log.Printf("limits: %s: %v; the last good limits stay", f.path, err)
		}
		return
	}
	f.now, f.bad = l, ""
}

// Watch reads the file every ten seconds until ctx ends, and shows the limit of
// place, or the game's for "game".
func (f *File) Watch(ctx context.Context, place string) {
	t := time.NewTicker(every)
	defer t.Stop()
	for {
		l := f.Now()
		n := l.Players
		if place != "game" {
			n = l.Place(place).Cap
		}
		inForce.WithLabelValues(place).Set(float64(n))
		select {
		case <-ctx.Done():
			return
		case <-t.C:
			f.read()
		}
	}
}
