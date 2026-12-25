package main

import (
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"maps"
	"strings"
	"time"

	_ "github.com/jackc/pgx/v5/stdlib"
)

// books audits the database against what "Must hold after every test" says in
// docs/SERVER-MESH.md. One statement reads everything, so what it sees is one
// moment; a host saves a bag and the hold it filled together, so the totals must
// hold at every such moment, not only at the end. A vehicle and its hold count for
// its owner: no pilot steals. The thief of test/mesh-faults.mjs is not a pilot; for
// that one the audit checks that every item is there once and every arrival is of a
// committed crossing, and the script checks whose ship it is.
type books struct {
	db     *sql.DB
	run    string
	first  map[string]account // each pilot as first seen
	audits int
}

type account struct {
	player  bool
	credits int64
	items   map[string]int // item and grade -> how many; an instance by its uid
}

func openBooks(dsn, run string) (*books, error) {
	db, err := sql.Open("pgx", dsn)
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1)
	return &books{db: db, run: run, first: map[string]account{}}, nil
}

func (b *books) Close()       { b.db.Close() }
func (b *books) Players() int { return len(b.first) }

const everything = `
SELECT 'player', token, credits, inventory::text, '' FROM player
UNION ALL SELECT 'structure', owner, 0, stacks::text, machine::text FROM structure
UNION ALL SELECT 'vehicle', coalesce(p.token, ''), 0, v.stacks::text, json_build_object('item', v.def, 'qty', 1)::text
	FROM vehicle v LEFT JOIN player p ON p.character_id = v.owner
UNION ALL SELECT 'orphan', '', 0, '', '' FROM vehicle v WHERE arrival_id IS NOT NULL
	AND NOT EXISTS (SELECT 1 FROM mesh_transfer t WHERE t.id = v.arrival_id AND t.state = 'committed')
UNION ALL SELECT 'orphan', token, 0, '', '' FROM player p WHERE arrival_id IS NOT NULL
	AND NOT EXISTS (SELECT 1 FROM mesh_transfer t WHERE t.id = p.arrival_id AND t.state = 'committed')
UNION ALL SELECT 'party', character_id, 0, '', '' FROM mesh_party GROUP BY character_id HAVING count(*) > 1`

// Audit says what is wrong now.
func (b *books) Audit() ([]string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	rows, err := b.db.QueryContext(ctx, everything)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var all []record
	for rows.Next() {
		var r record
		if err := rows.Scan(&r.kind, &r.who, &r.credits, &r.stacks, &r.machine); err != nil {
			return nil, err
		}
		all = append(all, r)
	}
	if err := rows.Err(); err != nil {
		return nil, err
	}
	return b.judge(all)
}

type record struct {
	kind, who, stacks, machine string
	credits                    int64
}

// judge compares one moment of the database with the first one.
func (b *books) judge(all []record) ([]string, error) {
	b.audits++
	var faults []string
	uids := map[int64]int{}
	now := map[string]account{}
	for _, r := range all {
		switch r.kind {
		case "orphan":
			faults = append(faults, b.public(r.who)+" has an arrival without a committed transfer")
			continue
		case "party":
			faults = append(faults, "a character is in two parties")
			continue
		}
		a, ok := now[r.who]
		if !ok {
			a.items = map[string]int{}
		}
		if r.kind == "player" {
			a.credits, a.player = r.credits, true
		}
		now[r.who] = a
		for _, doc := range []string{r.stacks, r.machine} {
			if doc == "" {
				continue
			}
			var v any
			if err := json.Unmarshal([]byte(doc), &v); err != nil {
				return nil, fmt.Errorf("%s of %s: %w", r.kind, b.public(r.who), err)
			}
			tally(v, a.items, uids)
		}
	}
	for uid, n := range uids {
		if n > 1 {
			faults = append(faults, fmt.Sprintf("item %d exists %d times", uid, n))
		}
	}
	for who, a := range now {
		if !a.player || !strings.HasPrefix(who, b.run+"-") {
			continue
		}
		was, ok := b.first[who]
		if !ok {
			b.first[who] = a
			continue
		}
		for k, n := range a.items { // a new character's first ship is saved just after them
			if _, had := was.items[k]; !had && strings.HasPrefix(k, "ship.") {
				was.items[k] = n
			}
		}
		if was.credits != a.credits {
			faults = append(faults, fmt.Sprintf("%s: credits %d, were %d", b.public(who), a.credits, was.credits))
		}
		if !maps.Equal(was.items, a.items) {
			faults = append(faults, fmt.Sprintf("%s: %s", b.public(who), difference(was.items, a.items)))
		}
	}
	for who := range b.first {
		if !now[who].player {
			faults = append(faults, b.public(who)+" is gone from the database")
		}
	}
	return faults, nil
}

// public is a name for the report: a token is a credential, even a made-up one.
func (b *books) public(token string) string {
	if i, ok := strings.CutPrefix(token, b.run+"-"); ok {
		return "pilot " + i
	}
	return "another character"
}

// tally adds up every stack in a JSON document, fitted attachments included.
func tally(v any, items map[string]int, uids map[int64]int) {
	switch v := v.(type) {
	case []any:
		for _, e := range v {
			tally(e, items, uids)
		}
	case map[string]any:
		item, _ := v["item"].(string)
		uid, _ := v["uid"].(float64)
		qty, _ := v["qty"].(float64)
		if uid > 0 {
			uids[int64(uid)]++
			items[fmt.Sprintf("%s #%d", item, int64(uid))]++
		} else if item != "" && qty != 0 {
			grade, _ := v["grade"].(float64)
			items[fmt.Sprintf("%s/%d", item, int(grade))] += int(qty)
		}
		for _, e := range v {
			tally(e, items, uids)
		}
	}
}

func difference(was, is map[string]int) string {
	var out []string
	for k, n := range is {
		if was[k] != n {
			out = append(out, fmt.Sprintf("%s %d, was %d", k, n, was[k]))
		}
	}
	for k, n := range was {
		if _, ok := is[k]; !ok {
			out = append(out, fmt.Sprintf("%s 0, was %d", k, n))
		}
	}
	return strings.Join(out, "; ")
}
