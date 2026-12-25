package server

import "github.com/prometheus/client_golang/prometheus"

// tickSeconds is the one number that says whether the sim is keeping up:
// wall time of a full tick (step + encode + fan-out) against the 50 ms
// budget of 20 Hz. The "slow tick" log line in tick() fires past 5 ms;
// this is the same measurement as a distribution instead of an alarm.
//
// Registered on the default registry so cmd/server's /metrics sees it
// without plumbing; the registry is process-global and New() runs many
// times in tests, so the histogram is a package var, not a Server field.
var tickSeconds = prometheus.NewHistogram(prometheus.HistogramOpts{
	Name:    "space_adventure_tick_seconds",
	Help:    "Wall time of one simulation tick (step + encode + fan-out).",
	Buckets: prometheus.ExponentialBuckets(0.0005, 2, 10), // 0.5 ms .. 256 ms
})

// tickPhase splits tickSeconds by what the time went to, so a slow tick
// names its cause. The phases of one tick add up to tickSeconds:
//
//	lock    waiting for the world lock (commands and joins hold it)
//	sim     movement, NPCs, projectiles, vitals, channels
//	encode  the shared snapshot body
//	fanout  queueing the snapshot and events, one copy per client
//	after   machines, and the work done once the lock is dropped
//
// The buckets are finer than tickSeconds' around the 40 ms target and the
// 50 ms budget.
var tickPhase = prometheus.NewHistogramVec(prometheus.HistogramOpts{
	Name:    "space_adventure_tick_phase_seconds",
	Help:    "Wall time of one simulation tick by phase.",
	Buckets: tickBuckets,
}, []string{"phase"})

// tickLate is how long after its scheduled time a tick began: time lost to
// the previous tick, the Go scheduler or a CPU limit, which tickSeconds
// cannot see. A ticker drops the ticks it cannot deliver, so a deadline
// missed outright shows as a tick rate below 20 Hz.
var tickLate = prometheus.NewHistogram(prometheus.HistogramOpts{
	Name:    "space_adventure_tick_late_seconds",
	Help:    "Delay between a tick's scheduled time and its start.",
	Buckets: tickBuckets,
})

var tickBuckets = []float64{.00005, .0001, .0002, .0005, .001, .002, .003, .005, .0075, .01, .015, .02, .03, .04, .05, .075, .1, .25}

// crossings counts ships of the mesh by what became of them here: left,
// arrived, refused_<reason>. freezeSeconds is how long a ship stood still at
// the border until that was known (SERVER-MESH "A crossing": 150 ms at p95).
var (
	crossings = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_mesh_crossings_total",
		Help: "Crossings between hosts of the mesh, by outcome.",
	}, []string{"outcome"})
	freezeSeconds = prometheus.NewHistogram(prometheus.HistogramOpts{
		Name:    "space_adventure_mesh_freeze_seconds",
		Help:    "How long a ship was frozen at a border.",
		Buckets: []float64{.01, .025, .05, .075, .1, .15, .25, .5, 1, 2, 5},
	})
)

// Resolved once: the tick observes all five, twenty times a second.
var (
	phaseLock   = tickPhase.WithLabelValues("lock")
	phaseSim    = tickPhase.WithLabelValues("sim")
	phaseEncode = tickPhase.WithLabelValues("encode")
	phaseFanout = tickPhase.WithLabelValues("fanout")
	phaseAfter  = tickPhase.WithLabelValues("after")
)

// joinRefused counts hellos a strict server closed 1008 (Phase 16): a
// climbing count after a release is a client still joining as a guest.
var joinRefused = prometheus.NewCounter(prometheus.CounterOpts{
	Name: "space_adventure_join_refused_total",
	Help: "Hellos closed 1008 because the token owns no account character.",
})

// chatLines counts accepted chat lines (Phase 20). The count is all the
// server keeps of chat: no text is stored or logged.
var chatLines = prometheus.NewCounter(prometheus.CounterOpts{
	Name: "space_adventure_chat_total",
	Help: "Chat lines accepted and broadcast.",
})

// meshRefused counts characters dropped because the database refused their
// save: edited or deleted on the site while playing, or taken by another host
// (docs/SERVER-MESH.md). Always 0 without the mesh.
var meshRefused = prometheus.NewCounter(prometheus.CounterOpts{
	Name: "space_adventure_mesh_refused_total",
	Help: "Characters dropped because this host no longer owned them.",
})

func init() {
	prometheus.MustRegister(tickSeconds, tickPhase, tickLate, joinRefused, chatLines, meshRefused, crossings, freezeSeconds)
}
