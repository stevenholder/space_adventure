package store

// BenchOrder is immutable once submitted. The tray becomes available at
// ReadyMS even if no server is running then. Output includes minted UIDs.
type BenchOrder struct {
	Recipe             string
	Units              int
	StartedMS, ReadyMS int64
	Output             Stacks
}
