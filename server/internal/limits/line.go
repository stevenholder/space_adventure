package limits

import (
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"
)

// What the lines count: the gateway's of those who log in, and each host's of
// the ships that want into its place.
var (
	Waiting = promauto.NewGaugeVec(prometheus.GaugeOpts{Name: "space_adventure_line",
		Help: "Who waits, by what for: to log in, game or a place (gateway); ships that want in, arrival (host)."}, []string{"for"})
	Waited = promauto.NewHistogram(prometheus.HistogramOpts{Name: "space_adventure_line_wait_seconds",
		Help: "How long those who had to wait did, until they were let in.", Buckets: []float64{1, 5, 15, 30, 60, 120, 300, 600, 1200, 1800, 3600, 7200}})
	LineEnds = promauto.NewCounterVec(prometheus.CounterOpts{Name: "space_adventure_line_ends_total",
		Help: "How waiting in a line ended: in, gave_up, lost (and did not come back; a ship that turned away), turned_away (no room in the line, or a game that cannot wait), error."}, []string{"how"})
)

// paceOf is how much of the past the expected wait is guessed from.
const paceOf = 10 * time.Minute

// Pace is when a line let somebody in, of late.
type Pace []time.Time

// Wait is how many seconds it is until it is the turn of who stands at
// position. 0: too little happened to say.
func (p *Pace) Wait(position int, now time.Time) int {
	for len(*p) > 0 && now.Sub((*p)[0]) > paceOf {
		*p = (*p)[1:]
	}
	if len(*p) < 3 {
		return 0
	}
	return max(1, int(now.Sub((*p)[0]).Seconds()/float64(len(*p))*float64(position)))
}
