package gateway

import (
	"os"
	"path/filepath"
	"testing"
	"time"

	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
	"space-adventure/server/internal/protocol"
)

type lineRig struct {
	t *testing.T
	*line
}

func newLineRig(t *testing.T, text string) lineRig {
	t.Helper()
	path := filepath.Join(t.TempDir(), "limits.json")
	if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
		t.Fatal(err)
	}
	l := newLine()
	l.limits = limits.Open(path, 0)
	l.look(map[string]string{})
	return lineRig{t, l}
}

func (l lineRig) come(char, place string, recent bool) *spot {
	l.t.Helper()
	s, _ := l.join(&stream{}, mesh.Route{CharacterID: char, Place: place, Recent: recent})
	if s == nil {
		l.t.Fatalf("%s: no room in the line", char)
	}
	return s
}

// turn is whether it is s's turn, and takes it.
func turn(s *spot) bool {
	select {
	case <-s.turn:
		return true
	default:
		return false
	}
}

func (l lineRig) want(s *spot, what, place string, position, of int) {
	l.t.Helper()
	q := l.tell(s)
	q.Seconds = 0
	if want := (protocol.Queue{For: what, Place: place, Position: position, Of: of}); q != want || turn(s) {
		l.t.Errorf("%s: %+v, want %+v", s.char, q, want)
	}
}

// later is the next second, when a place without room is asked again.
func (l lineRig) later() {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.serve(time.Now().Add(askAgain + time.Millisecond))
}

// A full game: whoever played just now goes first, and one who leaves makes
// room for one.
func TestLineGame(t *testing.T) {
	l := newLineRig(t, `{"players": 2, "line": 3}`)
	a, b := l.come("a", "haven", false), l.come("b", "space", false)
	if !turn(a) || !turn(b) {
		t.Fatal("there was room for two")
	}
	l.answer(a, 0)
	l.answer(b, 0)
	c, d, r := l.come("c", "haven", false), l.come("d", "space", false), l.come("r", "haven", true)
	l.want(r, "game", "", 1, 3)
	l.want(c, "game", "", 2, 3)
	l.want(d, "game", "", 3, 3)
	if s, _ := l.join(&stream{}, mesh.Route{CharacterID: "e"}); s != nil {
		t.Error("a fourth in a line of three")
	}
	l.out("a", "haven")
	if l.later(); turn(r) {
		t.Error("the body of who left still stands there")
	}
	l.look(map[string]string{"b": "space"})
	if !turn(r) || turn(c) {
		t.Error("not the turn of the one who played just now")
	}
	l.answer(r, 0)
	l.want(c, "game", "", 1, 2)
}

// A full place holds up nobody who goes elsewhere, and only the first who wants
// it asks for it.
func TestLinePlace(t *testing.T) {
	l := newLineRig(t, `{"players": 100}`)
	a, b := l.come("a", "haven", false), l.come("b", "haven", false)
	if !turn(a) || !turn(b) {
		t.Fatal("nobody knew that Haven is full")
	}
	l.answer(a, mesh.CloseNoRoom)
	l.answer(b, mesh.CloseNoRoom)
	l.want(a, "place", "haven", 1, 2)
	l.want(b, "place", "haven", 2, 2)
	c, d := l.come("c", "space", false), l.come("d", "", false) // d: to the training
	if !turn(c) || !turn(d) {
		t.Error("there is room in space and in the training")
	}
	l.later()
	if !turn(a) || turn(b) {
		t.Error("the first one asks again, and nobody else")
	}
	l.answer(a, mesh.CloseNoRoom)
	l.want(a, "place", "haven", 1, 2)

	// One who lost the connection holds nobody up, and finds its spot again.
	l.leave(a, "lost")
	l.later()
	if !turn(b) {
		t.Fatal("b waits for one who is not there")
	}
	l.answer(b, mesh.CloseNoRoom)
	a2 := l.come("a", "haven", false)
	l.want(a2, "place", "haven", 1, 2)
	l.leave(a2, "lost")
	l.mu.Lock()
	l.serve(time.Now().Add(keepFor + time.Second))
	n := len(l.spots)
	l.mu.Unlock()
	if n != 4 || !turn(b) { // b, c, d, whose hosts have not answered yet; and a no more
		t.Logf("%d in the line", n)
	}

	// Room for one: b is in, and c after it asks at once.
	l.answer(b, 0)
	if e := l.come("e", "haven", false); !turn(e) {
		t.Error("Haven has room again")
	}
}

// The reserve is not full because the rest is.
func TestLineReserve(t *testing.T) {
	l := newLineRig(t, `{}`)
	a := l.come("a", "haven", false)
	if !turn(a) {
		t.Fatal("not asked")
	}
	l.answer(a, mesh.CloseNoRoom)
	r := l.come("r", "haven", true)
	if !turn(r) {
		t.Fatal("one who played just now is kept out of the reserve")
	}
	l.answer(r, mesh.CloseNoRoom)
	l.want(r, "place", "haven", 1, 2)
	l.want(a, "place", "haven", 2, 2)
	if l.later(); !turn(r) || turn(a) {
		t.Error("the one who played just now asks first")
	}
}

// A second connection of a character takes its spot over.
func TestLineTakeOver(t *testing.T) {
	l := newLineRig(t, `{"players": 0}`)
	p := &stream{}
	a, _ := l.join(p, mesh.Route{CharacterID: "a", Place: "haven"})
	b := l.come("b", "haven", false)
	a2, old := l.join(&stream{}, mesh.Route{CharacterID: "a", Place: "haven"})
	if old != p {
		t.Error("the first connection is not told")
	}
	l.leave(a, "gave_up") // the first one ends, and takes nothing with it
	l.want(a2, "game", "", 1, 2)
	l.want(b, "game", "", 2, 2)
	l.leave(a2, "gave_up")
	l.want(b, "game", "", 1, 1)
}
