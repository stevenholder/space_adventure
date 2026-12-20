package server

import (
	"bytes"
	"encoding/json"
	"testing"

	"space-adventure/server/internal/terrain"
)

// Playtest 2026-12-20: the depleted countdown read the def's respawn while
// the server ran it at SA_TIME_SCALE. defs constants.time_scale carries the
// scale (absent at 1, prod), and the encoded `defs` frame a joiner gets
// carries it too.
func TestDefsCarryTimeScale(t *testing.T) {
	s, err := New(terrain.Generate(1337), 1337)
	if err != nil {
		t.Fatal(err)
	}
	scale := func() (float64, bool) {
		var p struct {
			Constants map[string]any `json:"constants"`
		}
		if err := json.Unmarshal(s.reg.Payload, &p); err != nil {
			t.Fatal(err)
		}
		v, ok := p.Constants["time_scale"].(float64)
		return v, ok
	}
	if v, ok := scale(); ok {
		t.Fatalf("time_scale %v present at scale 1, want absent", v)
	}
	s.SetTimeScale(0.1)
	if v, ok := scale(); !ok || v != 0.1 {
		t.Fatalf("time_scale %v (present %v), want 0.1", v, ok)
	}
	if !bytes.Contains(s.defsF, []byte(`"time_scale":0.1`)) {
		t.Fatal("the defs frame a joiner gets does not carry time_scale")
	}
}
