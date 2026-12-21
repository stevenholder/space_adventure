// Item uids from the store (Phase 29, GDD "Item instances"): a block of
// store.UIDBlock uids is reserved from the database sequence at a time and
// handed out from memory, so minting an instance under s.mu almost never
// waits on the database. The next block is fetched in the background once
// the current one is nine-tenths spent; only a fully spent block (a burst
// past that) reads synchronously.
package server

import (
	"context"
	"log"
	"sync"

	"space-adventure/server/internal/store"
)

type uidBlocks struct {
	st *store.Store

	mu       sync.Mutex
	next     int64 // the next uid to hand out
	end      int64 // one past the current block
	prefetch int64 // a reserved next block's start, 0 when none
	fetching bool
}

// reserve reads one block start from the store.
func (b *uidBlocks) reserve() (int64, error) {
	ctx, cancel := context.WithTimeout(context.Background(), storeTimeout)
	defer cancel()
	return b.st.ReserveUIDs(ctx)
}

// take is reg.NewUID: the next uid, 0 when the store cannot be reached
// (the grant then refuses try_again).
func (b *uidBlocks) take() int64 {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.next >= b.end {
		start := b.prefetch
		b.prefetch = 0
		if start == 0 {
			var err error
			if start, err = b.reserve(); err != nil {
				log.Printf("uids: %v", err)
				return 0
			}
		}
		b.next, b.end = start, start+store.UIDBlock
	}
	uid := b.next
	b.next++
	if !b.fetching && b.prefetch == 0 && b.end-b.next < store.UIDBlock/10 {
		b.fetching = true
		go func() {
			start, err := b.reserve()
			b.mu.Lock()
			defer b.mu.Unlock()
			b.fetching = false
			if err != nil {
				log.Printf("uids: prefetch: %v", err)
				return
			}
			b.prefetch = start
		}()
	}
	return uid
}
