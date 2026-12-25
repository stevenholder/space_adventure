package store

import "slices"

// The existing bench_order JSON column retains its original top-level bench
// fields. A forge can run concurrently and has its own collection deadline.
type stationOrders struct {
	*BenchOrder
	Forge *BenchOrder `json:",omitempty"`
}

// BenchOrder is immutable once submitted. The tray becomes available at
// ReadyMS even if no server is running then. Output includes minted UIDs.
type BenchOrder struct {
	Recipe             string
	Units              int
	StartedMS, ReadyMS int64
	Output             Stacks
	// Next holds the orders placed after this one at the same kind of table, in
	// order: each starts when the one before it is ready. Only the first order
	// of a table carries them (Queue, Requeue).
	Next []BenchOrder `json:",omitempty"`
}

// Queue lists a table's orders, the oldest first, each without its Next.
func (o *BenchOrder) Queue() []BenchOrder {
	if o == nil {
		return nil
	}
	head := *o
	head.Next = nil
	return append([]BenchOrder{head}, o.Next...)
}

// Requeue is Queue's inverse: nil for an empty table.
func Requeue(orders []BenchOrder) *BenchOrder {
	if len(orders) == 0 {
		return nil
	}
	head := orders[0]
	head.Next = append([]BenchOrder(nil), orders[1:]...)
	return &head
}

func (o *BenchOrder) clone() *BenchOrder {
	orders := o.Queue()
	for i := range orders {
		orders[i].Output = slices.Clone(orders[i].Output)
	}
	return Requeue(orders)
}
