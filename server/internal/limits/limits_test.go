package limits

import (
	"os"
	"path/filepath"
	"testing"
)

func TestParse(t *testing.T) {
	for _, c := range []struct {
		text         string
		capacity     int
		players      int
		haven, space Place
	}{
		{`{}`, 0, 200, Place{96, 12}, Place{128, 32}},
		{`{}`, 4, 200, Place{4, 0}, Place{4, 1}},
		{`{"players": 0}`, 0, 0, Place{96, 12}, Place{128, 32}},
		{`{"players": 300, "places": {"haven": {"cap": 80}, "space": {"reserve": 0}}}`, 0, 300, Place{80, 10}, Place{128, 0}},
		{`{"places": {"haven": {"cap": 100, "reserve": 9}}}`, 7, 200, Place{100, 9}, Place{7, 1}},
	} {
		l, err := parse([]byte(c.text), c.capacity)
		if err != nil || l.Players != c.players || l.Place("haven") != c.haven || l.Place("space") != c.space {
			t.Errorf("%s, %d: %+v, haven %v, space %v, %v", c.text, c.capacity, l, l.Place("haven"), l.Place("space"), err)
		}
	}
	for _, bad := range []string{``, `[]`, `{"player": 5}`, `{"players": -1}`, `{"line": 0}`, `{} {}`,
		`{"places": {"haven": {"cap": 0}}}`, `{"places": {"haven": {"cap": 8, "reserve": 8}}}`, `{"places": {"haven": {"reserve": -1}}}`} {
		if l, err := parse([]byte(bad), 0); err == nil {
			t.Errorf("%s is taken: %+v", bad, l)
		}
	}
}

// L9: a broken file changes nothing, and a good one after it does.
func TestFileKeepsTheLastGoodLimits(t *testing.T) {
	path := filepath.Join(t.TempDir(), "limits.json")
	write := func(s string) {
		if err := os.WriteFile(path, []byte(s), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	f := Open(path, 0) // not there yet
	if f.Now().Players != 200 {
		t.Fatalf("no file: %+v", f.Now())
	}
	write(`{"players": 20}`)
	for _, bad := range []string{`{"players": 2`, `{"players": -2}`} {
		f.read()
		write(bad)
		f.read()
		if f.Now().Players != 20 {
			t.Fatalf("after %s: %+v", bad, f.Now())
		}
		write(`{"players": 20}`)
	}
	write(`{"players": 30}`)
	if f.read(); f.Now().Players != 30 {
		t.Fatalf("%+v", f.Now())
	}
	if (*File)(nil).Now().Place("space").Cap != 128 {
		t.Error("no file at all")
	}
}
