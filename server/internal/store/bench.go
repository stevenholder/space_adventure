package store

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
}
