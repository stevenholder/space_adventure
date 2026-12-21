// Buyback (Phase 13, docs/GDD.md "shop_sell"): a stack sold this session
// can be bought back at exactly what the shop paid, from any shop, until
// the list rolls it off or the connection ends. Phase 29: an instance sold
// is held whole and comes back as itself — same uid, quality and maker.
package server

import (
	"encoding/json"

	"space-adventure/server/internal/store"
)

// buybackMax is how many sales the list remembers (WoW keeps 12).
const buybackMax = 12

// buybackEntry is one sale: the stack (or instance) and what it fetched.
type buybackEntry struct {
	Stack store.Stack
	Price int64
}

// MarshalJSON is the stack's own wire shape with "price" beside it
// (PROTOCOL `shop_list` buyback rows).
func (e buybackEntry) MarshalJSON() ([]byte, error) {
	raw, err := json.Marshal(e.Stack)
	if err != nil {
		return nil, err
	}
	var row map[string]any
	if err := json.Unmarshal(raw, &row); err != nil {
		return nil, err
	}
	row["price"] = e.Price
	return json.Marshal(row)
}

// pushBuyback records a sale, dropping the oldest past the cap. Under s.mu.
func (c *client) pushBuyback(e buybackEntry) {
	c.buyback = append(c.buyback, e)
	if len(c.buyback) > buybackMax {
		c.buyback = c.buyback[len(c.buyback)-buybackMax:]
	}
}

// popBuyback removes and returns the NEWEST entry for the instance uid,
// or (uid 0) for item. Under s.mu.
func (c *client) popBuyback(item string, uid int64) (buybackEntry, bool) {
	for i := len(c.buyback) - 1; i >= 0; i-- {
		if st := c.buyback[i].Stack; (uid != 0 && st.UID == uid) || (uid == 0 && st.Item == item) {
			e := c.buyback[i]
			c.buyback = append(c.buyback[:i], c.buyback[i+1:]...)
			return e, true
		}
	}
	return buybackEntry{}, false
}
