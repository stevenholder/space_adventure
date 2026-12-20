// The vendor's daily caps (Phase 33, docs/GDD.md "The vendor"): a stock row
// with `daily` sells at most that many units to one character per UTC day.
//
// ponytail: the counts live in memory, keyed by the character's owner key —
// a reconnect keeps them, a server restart forgets them (at worst one more
// day's worth of grade-1 basics). A column on the player row when that
// matters.
package server

import "time"

// vendorDay is one character's purchases on one UTC day.
type vendorDay struct {
	Day    string
	Bought map[string]int
}

// dayOf is t's UTC date, the cap's window.
func dayOf(t time.Time) string { return t.UTC().Format("2006-01-02") }

// dailyDayLocked is owner's tally for today, reset when the day turned.
// Under s.mu.
func (s *Server) dailyDayLocked(owner string, now time.Time) *vendorDay {
	if s.vendorDaily == nil {
		s.vendorDaily = map[string]*vendorDay{}
	}
	d := s.vendorDaily[owner]
	if d == nil || d.Day != dayOf(now) {
		d = &vendorDay{Day: dayOf(now), Bought: map[string]int{}}
		s.vendorDaily[owner] = d
	}
	return d
}

// dailyLeftLocked is how many of item owner may still buy today under
// limit. Under s.mu.
func (s *Server) dailyLeftLocked(owner, item string, limit int, now time.Time) int {
	return max(0, limit-s.dailyDayLocked(owner, now).Bought[item])
}

// dailyTakeLocked reserves n units of item against owner's cap (a negative
// n hands units back after a refused buy). False, nothing reserved, when n
// would pass the limit. Returns what is left after. Under s.mu.
func (s *Server) dailyTakeLocked(owner, item string, n, limit int, now time.Time) (int, bool) {
	d := s.dailyDayLocked(owner, now)
	if n > 0 && d.Bought[item]+n > limit {
		return max(0, limit-d.Bought[item]), false
	}
	d.Bought[item] = max(0, d.Bought[item]+n)
	return max(0, limit-d.Bought[item]), true
}
