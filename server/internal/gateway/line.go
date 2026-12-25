package gateway

import (
	"slices"
	"sync"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"

	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
)

// The login line (docs/PLAYER-LIMITS.md "Logging in"). It says whose turn it
// is; the host of the place has the last word.

const (
	// keepFor is how long a place in the line outlives its connection.
	keepFor = time.Minute
	// askAgain is how long a place that had no room is left alone.
	askAgain = time.Second
	// tellEvery is how often a waiting player hears something at least.
	tellEvery = 5 * time.Second
	// guessFrom is how much of the past the expected wait is guessed from.
	guessFrom = 10 * time.Minute
)

var (
	waiting = promauto.NewGaugeVec(prometheus.GaugeOpts{Name: "space_adventure_line",
		Help: "Players waiting to log in, by what for: game, or a place."}, []string{"for"})
	waited = promauto.NewHistogram(prometheus.HistogramOpts{Name: "space_adventure_line_wait_seconds",
		Help: "How long those who had to wait did, until they were let in.", Buckets: []float64{1, 5, 15, 30, 60, 120, 300, 600, 1200, 1800, 3600, 7200}})
	lineEnds = promauto.NewCounterVec(prometheus.CounterOpts{Name: "space_adventure_line_ends_total",
		Help: "How waiting in the line ended: in, gave_up, lost (and did not come back), turned_away (no room in the line, or a game that cannot wait), error."}, []string{"how"})
)

// spot is a character's place in the line.
type spot struct {
	char, place string // no place for who goes to the private training
	recent      bool
	since       time.Time
	client      *stream       // nil: it lost the connection, at gone
	gone        time.Time     //
	turn        chan struct{} // gets one when the host may be asked
	asking      bool          // and until it has answered
	waits       bool          // it was told so
	state       protocol.Queue
}

// door is a place as one kind of player finds it: recent ones may use the
// reserve too.
type door struct {
	place  string
	recent bool
}

func (s *spot) door() door { return door{s.place, s.recent} }

// line is all who want in, and all who are in.
type line struct {
	mu     sync.Mutex
	limits *limits.File
	spots  []*spot            // recent players first, each kind in the order it came
	here   map[string]int     // characters with a connection, and those being let in
	world  map[string]string  // characters in the world and their place, as last read
	full   map[door]time.Time // where there was no room, and when to ask again
	let    map[string][]time.Time
	seen   map[string]bool // what `waiting` has a number for
}

func newLine() *line {
	return &line{here: map[string]int{}, full: map[door]time.Time{}, let: map[string][]time.Time{}, seen: map[string]bool{}}
}

// in counts a character that needs no turn, until out.
func (l *line) in(char string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.here[char]++
}

// out is the end of what in, or a granted turn, began. The character is still
// counted until the world is read again: its body stands there for a while.
func (l *line) out(char, place string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.leaveHere(char)
	if _, ok := l.world[char]; !ok && place != "" && l.world != nil {
		l.world[char] = place
	}
	l.serve(time.Now())
}

func (l *line) leaveHere(char string) {
	if l.here[char]--; l.here[char] <= 0 {
		delete(l.here, char)
	}
}

// look takes what the database says about who is in the world.
func (l *line) look(world map[string]string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	if world != nil {
		l.world = world
	}
	l.serve(time.Now())
}

// join puts a player in the line, at the place its character had there if it
// had one; old is the connection that had it. Nil: the line is full.
func (l *line) join(p *stream, r mesh.Route) (s *spot, old *stream) {
	s = &spot{char: r.CharacterID, place: r.Place, recent: r.Recent, client: p, since: time.Now(), turn: make(chan struct{}, 1)}
	if r.Training {
		s.place = ""
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	if i := slices.IndexFunc(l.spots, func(o *spot) bool { return o.char == s.char }); i >= 0 {
		o := l.spots[i]
		s.recent, s.since, s.waits = o.recent, o.since, o.waits
		l.spots[i], old = s, o.client
	} else {
		if len(l.spots) >= l.limits.Now().Line {
			lineEnds.WithLabelValues("turned_away").Inc()
			return nil, nil
		}
		at := len(l.spots)
		if s.recent {
			if at = slices.IndexFunc(l.spots, func(o *spot) bool { return !o.recent }); at < 0 {
				at = len(l.spots)
			}
		}
		l.spots = slices.Insert(l.spots, at, s)
	}
	l.serve(time.Now())
	return s, old
}

// answer is what the host said to a spot whose turn it was. Room: the player
// is in, and counted until out. No room: it waits on where it was.
func (l *line) answer(s *spot, code int) {
	l.mu.Lock()
	defer l.mu.Unlock()
	now := time.Now()
	s.asking = false
	switch code {
	case 0:
		delete(l.full, s.door())
		delete(l.full, door{s.place, true}) // room for anybody is room for them
		l.remove(s)
		if s.waits {
			lineEnds.WithLabelValues("in").Inc()
			waited.Observe(now.Sub(s.since).Seconds())
			l.let[""] = append(l.let[""], now)
			if s.place != "" {
				l.let[s.place] = append(l.let[s.place], now)
			}
		}
	case mesh.CloseNoRoom:
		l.leaveHere(s.char)
		l.full[s.door()] = now.Add(askAgain)
		l.full[door{s.place, false}] = now.Add(askAgain) // no reserve, no room
	default:
		l.leaveHere(s.char)
		l.remove(s)
		if s.waits {
			lineEnds.WithLabelValues("error").Inc()
		}
	}
	l.serve(now)
}

// leave takes a player out who has no turn. One who only lost the connection
// can come back to its spot for a while.
func (l *line) leave(s *spot, how string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	select {
	case <-s.turn: // it came in this very moment
		l.leaveHere(s.char)
		s.asking = false
	default:
	}
	if how == "lost" {
		s.client, s.gone = nil, time.Now()
	} else if l.remove(s) {
		lineEnds.WithLabelValues(how).Inc()
	}
	l.serve(time.Now())
}

func (l *line) remove(s *spot) bool {
	i := slices.Index(l.spots, s)
	if i < 0 {
		return false // another connection has it
	}
	l.spots = slices.Delete(l.spots, i, i+1)
	return true
}

// serve gives turns to those there is room for, and tells everybody else what
// they wait for. Under l.mu.
func (l *line) serve(now time.Time) {
	l.spots = slices.DeleteFunc(l.spots, func(s *spot) bool {
		late := s.client == nil && now.Sub(s.gone) > keepFor
		if late {
			lineEnds.WithLabelValues("lost").Inc()
		}
		return late
	})
	n := len(l.here)
	for char := range l.world {
		if l.here[char] == 0 {
			n++
		}
	}
	most := l.limits.Now().Players
	asked := map[string]bool{} // places without room that somebody asks already
	for _, s := range l.spots {
		asked[s.place] = asked[s.place] || s.asking
	}
	all := map[protocol.Queue]int{}
	for _, s := range l.spots {
		if s.asking {
			continue
		}
		_, there := l.world[s.char]
		if n >= most && !there {
			what := protocol.Queue{For: protocol.QueueGame}
			all[what]++
			s.state = what
			s.state.Position = all[what]
			continue
		}
		if again, ok := l.full[s.door()]; s.client == nil || ok && (asked[s.place] || now.Before(again)) {
			what := protocol.Queue{For: protocol.QueuePlace, Place: s.place}
			all[what]++
			s.state = what
			s.state.Position = all[what]
			if s.client != nil {
				asked[s.place] = true // nobody goes before the first
			}
			continue
		}
		asked[s.place] = true
		s.asking = true
		if l.here[s.char]++; l.here[s.char] == 1 && !there {
			n++
		}
		s.turn <- struct{}{}
	}
	for what := range l.seen {
		waiting.WithLabelValues(what).Set(0)
	}
	for what, of := range all {
		name := what.For
		if what.Place != "" {
			name = what.Place
		}
		l.seen[name] = true
		waiting.WithLabelValues(name).Set(float64(of))
	}
	for _, s := range l.spots {
		if !s.asking {
			s.state.Of = all[protocol.Queue{For: s.state.For, Place: s.state.Place}]
			s.state.Seconds = l.guess(s.state, now)
		}
	}
}

// guess is how long until it is the turn of who stands there, from how fast
// the line moved of late. 0: too little happened to say.
func (l *line) guess(q protocol.Queue, now time.Time) int {
	let := l.let[q.Place]
	for len(let) > 0 && now.Sub(let[0]) > guessFrom {
		let = let[1:]
	}
	l.let[q.Place] = let
	if len(let) < 3 {
		return 0
	}
	return max(1, int(now.Sub(let[0]).Seconds()/float64(len(let))*float64(q.Position)))
}

// tell is what a waiting player is told now.
func (l *line) tell(s *spot) protocol.Queue {
	l.mu.Lock()
	defer l.mu.Unlock()
	s.waits = true
	return s.state
}

// first is what the first in the line waits for, and how many with it: a place,
// or "" for the game. 0: nobody waits.
func (l *line) first() (place string, n int) {
	l.mu.Lock()
	defer l.mu.Unlock()
	for _, s := range l.spots {
		if !s.asking && s.client != nil && s.waits {
			return s.state.Place, s.state.Of
		}
	}
	return "", 0
}

// size is how many are in the line; -1 before the world was looked at.
func (l *line) size() int {
	l.mu.Lock()
	defer l.mu.Unlock()
	if l.world == nil {
		return -1
	}
	return len(l.spots)
}
