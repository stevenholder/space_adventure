package server

import (
	"math"
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/sim"
	"space-adventure/server/internal/terrain"
)

func TestHavenWorld(t *testing.T) {
	s, err := NewHaven()
	if err != nil {
		t.Fatal(err)
	}
	defer s.CloseAll()
	if s.reg.Planet.ID != "haven" || s.reg.Planet.Seed != s.seed || !s.pad.Grounded {
		t.Fatal("Haven requires its own seeded world and grounded arrival")
	}
	// The farthest point from the relay must still be within the safe sphere.
	hub := s.reg.Zones["relay"]
	if hub.Security != "safe" || hub.SafeRadius < math.Pi*s.reg.Planet.Radius || !s.safeAt([3]float64{0, -terrain.HavenRadius, 0}) {
		t.Fatal("incomplete planet-wide protection")
	}
	a, b := &client{}, &client{}
	s.seats = map[string]*client{"a": a, "b": b}
	if !s.reserveLanding(a) || !s.reserveLanding(b) || a.landing.Pos.Sub(b.landing.Pos).Len() < 2*sim.BodyRadius {
		t.Fatal("overlapping shuttle arrivals")
	}
	for _, id := range []string{"c", "d", "e", "f", "g", "h"} {
		c := &client{}
		s.seats[id] = c
		if !s.reserveLanding(c) {
			t.Fatalf("no arrival for pilot %s", id)
		}
		for key, other := range s.seats {
			if key != id && other.landing.Pos.Sub(c.landing.Pos).Len() < 2*sim.BodyRadius {
				t.Fatalf("overlapping arrivals %s and %s", key, id)
			}
		}
	}
	s.seats = map[string]*client{}
	// A player can place a starter structure on the south common.
	lot := terrain.Normalize(sim.Vec{0, terrain.HavenRadius, -22})
	if !s.roomAtLocked(lot.Scale(s.terrain.SampleRadius(lot)), sim.Vec{1, 0, 0}) {
		t.Fatal("south common blocked")
	}
	for id, want := range map[string]float64{"outpost": 420, "camp": 520} {
		site := terrain.Normalize(s.reg.Zones[id].OriginDir)
		if math.Abs(math.Acos(site[1])*s.reg.Planet.Radius-want) > .1 {
			t.Errorf("unexpected scout distance for %s", id)
		}
	}
	for _, id := range []string{"compact", "league", "assembly"} {
		zone := s.reg.Zones[id]
		if zone.Planet != "haven" || len(zone.Entities) == 0 || zone.SafeRadius <= 0 {
			t.Fatalf("missing settlement %s", id)
		}
		bearing := terrain.Vec(zone.OriginDir)
		distance := math.Acos(bearing[1]) * s.reg.Planet.Radius
		if math.Abs(distance-map[string]float64{"compact": 1200, "league": 1500, "assembly": 1400}[id]) > 0.1 {
			t.Fatalf("%s at %g m", id, distance)
		}
		// Check the terrain between the port perimeter and each approach.
		for i := 25; i <= int(distance)-10; i++ {
			dir := terrain.Normalize(terrain.SpawnDir.Scale(math.Sin((distance - float64(i)) / terrain.HavenRadius)).Add(bearing.Scale(math.Sin(float64(i) / terrain.HavenRadius))))
			if !s.terrain.Walkable(dir) {
				t.Errorf("%s trail blocked by slope at %dm", id, i)
				break
			}
		}
	}
	for _, z := range s.reg.Zones {
		for _, e := range z.Entities {
			switch e.Type {
			case "npc":
				if _, ok := s.reg.NPCs[e.Def]; !ok {
					t.Errorf("unknown NPC %s", e.Def)
				}
			case "node":
				if _, ok := s.reg.Nodes[e.Def]; !ok {
					t.Errorf("unknown resource %s", e.Def)
				}
			}
		}
	}
	for _, m := range s.reg.Missions {
		if m.Poi != "" {
			if _, ok := s.reg.Zones[m.Poi]; !ok {
				t.Fatalf("missing %s", m.Poi)
			}
		}
		if m.Type == "kill" {
			count := 0
			for _, h := range s.reg.Herds {
				if h.Def == m.Archetype {
					count += h.Count
				}
			}
			if count < m.Count {
				t.Fatalf("not enough wildlife for %s", m.ID)
			}
		}
	}
	home, err := defs.Load()
	if err != nil || home.Planet.ID != "home" || home.Zones["relay"].SafeRadius >= math.Pi*150 {
		t.Fatal("prototype leaked into Home")
	}
}
