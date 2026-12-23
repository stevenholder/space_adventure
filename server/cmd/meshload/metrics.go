package main

import (
	"bufio"
	"fmt"
	"io"
	"math"
	"net/http"
	"slices"
	"strconv"
	"strings"
)

// series is a metrics page: the sample's name with its labels, as printed.
type series map[string]float64

func scrape(url string) (series, error) {
	if url == "" {
		return nil, nil
	}
	res, err := http.Get(url)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("%s: %s", url, res.Status)
	}
	return parseSeries(res.Body)
}

func parseSeries(r io.Reader) (series, error) {
	out := series{}
	sc := bufio.NewScanner(r)
	for sc.Scan() {
		line := sc.Text()
		at := strings.LastIndexByte(line, ' ')
		if at < 0 || line[0] == '#' {
			continue
		}
		v, err := strconv.ParseFloat(line[at+1:], 64)
		if err != nil {
			return nil, fmt.Errorf("metrics line %q: %w", line, err)
		}
		out[line[:at]] = v
	}
	return out, sc.Err()
}

// histogram is what one histogram gained between two scrapes, in ms. The
// quantiles are read off the buckets (linear inside one), so they are only
// as fine as the buckets; a value past the last bucket reads as its bound.
type histogram struct {
	N             float64
	Mean          float64
	P50, P95, P99 float64
	Over40Pct     float64 `json:",omitempty"` // past the 40 ms target
}

func delta(before, after series, name, label string) histogram {
	sel := ""
	if label != "" {
		sel = "{" + label + "}"
		label += ","
	}
	n := after[name+"_count"+sel] - before[name+"_count"+sel]
	if n <= 0 {
		return histogram{}
	}
	type bucket struct{ le, n float64 }
	var bs []bucket
	prefix := name + "_bucket{" + label + `le="`
	for k, v := range after {
		if rest, ok := strings.CutPrefix(k, prefix); ok {
			le, err := strconv.ParseFloat(strings.TrimSuffix(rest, `"}`), 64)
			if err == nil {
				bs = append(bs, bucket{le, v - before[k]})
			}
		}
	}
	slices.SortFunc(bs, func(a, b bucket) int {
		if a.le < b.le {
			return -1
		}
		return 1
	})
	at := func(q float64) float64 {
		want, lo, seen := q*n, 0.0, 0.0
		for _, b := range bs {
			if b.n >= want {
				if math.IsInf(b.le, 1) || b.n == seen {
					return round(lo * 1000)
				}
				return round((lo + (b.le-lo)*(want-seen)/(b.n-seen)) * 1000)
			}
			lo, seen = b.le, b.n
		}
		return round(lo * 1000)
	}
	h := histogram{N: n, Mean: round((after[name+"_sum"+sel] - before[name+"_sum"+sel]) / n * 1000),
		P50: at(.5), P95: at(.95), P99: at(.99)}
	for _, b := range bs {
		if b.le == 0.04 {
			h.Over40Pct = round(100 * (n - b.n) / n)
		}
	}
	return h
}

// serverReport is the server's own account of the measured time.
func serverReport(before, after series, secs float64) map[string]any {
	gained := func(k string) float64 { return after[k] - before[k] }
	const tick = "space_adventure_tick_seconds"
	phases := map[string]histogram{}
	for _, p := range []string{"lock", "sim", "encode", "fanout", "after"} {
		phases[p] = delta(before, after, "space_adventure_tick_phase_seconds", `phase="`+p+`"`)
	}
	late := delta(before, after, "space_adventure_tick_late_seconds", "")
	return map[string]any{
		"tick_ms": delta(before, after, tick, ""), "phase_ms": phases, "late_ms": late,
		// The ticker drops what it cannot deliver, so a missed deadline is
		// a tick that never ran. One tick of slack: the scrapes are not
		// aligned to the ticks.
		"missed_ticks_pct":  round(100 * max(0, secs*tickHz-gained(tick+"_count")-1) / (secs * tickHz)),
		"cpu_cores":         round(gained("process_cpu_seconds_total") / secs),
		"rss_mib":           round(after["process_resident_memory_bytes"] / (1 << 20)),
		"gc_per_s":          round(gained("go_gc_duration_seconds_count") / secs),
		"gc_pause_ms_per_s": round(1000 * gained("go_gc_duration_seconds_sum") / secs),
		"alloc_mib_per_s":   round(gained("go_memstats_alloc_bytes_total") / (1 << 20) / secs),
	}
}
