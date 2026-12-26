package server

import (
	"slices"
	"strings"
)

// Stand-ins until feat/547-factions is merged.
const (
	raiders    = "raider"
	whyHaul    = "haul"
	whyCapture = "capture"
)

var factions = []string{"compact", "league", "assembly"}

func (s *Server) factionOf(c *client) string                                { return c.testFaction }
func (s *Server) rankOf(c *client) int                                      { return 0 }
func (s *Server) addStanding(c *client, faction string, by int, why string) {}
func (s *Server) markFoe(c *client, side string)                            {}
func (s *Server) foe(side string, c *client, safe bool) bool {
	return !safe && (side == raiders || c.testFaction != "" && c.testFaction != side)
}
func sideOf(def string) string {
	side, _, ok := strings.Cut(strings.TrimPrefix(def, "npc."), ".")
	if ok && (side == raiders || slices.Contains(factions, side)) {
		return side
	}
	return ""
}

func setFaction(c *client, name string) { c.testFaction = name }
