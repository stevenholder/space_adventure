package store

import (
	"context"
	"os"
	"regexp"
	"strings"
	"testing"
)

// tools/release/wipe-characters.sh deletes every character. It refuses to run
// on a table that is in neither of its lists, so a migration that adds one must
// say there whether a wipe takes it.
func TestWipeKnowsEveryTable(t *testing.T) {
	script, err := os.ReadFile("../../../tools/release/wipe-characters.sh")
	if err != nil {
		t.Fatal(err)
	}
	known := map[string]bool{"item_uid": true} // SQLite's stand-in for the sequence
	for _, m := range regexp.MustCompile(`(?m)^(?:WIPED|KEPT)='([a-z_ ]+)'$`).FindAllStringSubmatch(string(script), -1) {
		for _, name := range strings.Fields(m[1]) {
			known[name] = true
			if strings.HasPrefix(m[0], "WIPED") && !strings.Contains(string(script), "DELETE FROM "+name+";") {
				t.Errorf("wipe-characters.sh lists %s as wiped and never deletes it", name)
			}
		}
	}
	rows, err := openMigrated(t).DB.QueryContext(context.Background(),
		`SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'`)
	if err != nil {
		t.Fatal(err)
	}
	defer rows.Close()
	n := 0
	for ; rows.Next(); n++ {
		var name string
		if err := rows.Scan(&name); err != nil {
			t.Fatal(err)
		}
		if !known[name] {
			t.Errorf("table %s: add it to WIPED or KEPT in tools/release/wipe-characters.sh", name)
		}
	}
	if err := rows.Err(); err != nil || n == 0 {
		t.Fatalf("%d tables, %v", n, err)
	}
}
