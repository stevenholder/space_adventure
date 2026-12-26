package mesh

import (
	"context"

	"space-adventure/server/internal/store"
)

// PutFreight changes the lots that p has, if h still has p
// (docs/INTERPLANETARY.md "How it moves").
func (h *Host) PutFreight(ctx context.Context, p Place, rows []store.FreightRow) (out []store.FreightReceipt, err error) {
	err = h.db.tx(ctx, "moving freight", func(t *tx) (err error) {
		if err = t.fence(h, p); err != nil {
			return err
		}
		if out, err = store.PutFreightIn(t.ctx, t.Tx, p.ID, rows); err != nil {
			return err
		}
		return t.live(h.UID)
	})
	return out, err
}
