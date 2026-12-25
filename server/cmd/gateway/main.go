// Command gateway is the public door of a server mesh (docs/SERVER-MESH.md):
// it relays each player to the host that has their character.
//
//	DATABASE_URL       the mesh's Postgres
//	SA_MESH_SECRET     shared with the hosts, 16 characters or more
//	SA_GATEWAY_HOME    the place where new guests start (haven)
//	SA_GATEWAY_SITE    the address of the account site (server site); without
//	                   it, the site is the one on the home place's host
//	SA_LIMITS_FILE     how many players are let in (docs/PLAYER-LIMITS.md)
//	SA_ALWAYS_ADMIT    account IDs that no limit keeps out, with commas
package main

import (
	"cmp"
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"

	"space-adventure/server/internal/gateway"
	"space-adventure/server/internal/limits"
	"space-adventure/server/internal/mesh"
)

// buildID is set at link time, as in cmd/server.
var buildID = "dev"

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "gateway:", err)
		os.Exit(1)
	}
}

func run() error {
	listen := flag.String("listen", ":8080", "public HTTP listen address")
	metrics := flag.String("metrics", ":9100", "private /metrics, /healthz and /readyz (empty disables)")
	flag.Parse()
	db, err := mesh.Open(os.Getenv("DATABASE_URL"))
	if err != nil {
		return err
	}
	defer db.Close()
	g, err := gateway.New(db, []byte(os.Getenv("SA_MESH_SECRET")), cmp.Or(os.Getenv("SA_GATEWAY_HOME"), "haven"))
	if err != nil {
		return err
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	prometheus.MustRegister(db.Collector())
	prometheus.MustRegister(prometheus.NewGaugeFunc(prometheus.GaugeOpts{
		Name:        "space_adventure_build_info",
		Help:        "Always 1; the build label is the git rev of server/.",
		ConstLabels: prometheus.Labels{"build": buildID},
	}, func() float64 { return 1 }))
	g.Limit(limits.Open(os.Getenv("SA_LIMITS_FILE"), 0), strings.Split(os.Getenv("SA_ALWAYS_ADMIT"), ","))
	g.Site = os.Getenv("SA_GATEWAY_SITE")
	go g.Run(ctx)
	errs := make(chan error, 2)
	srv := &http.Server{Addr: *listen, Handler: g.Handler(), ReadHeaderTimeout: 10 * time.Second}
	go func() { errs <- srv.ListenAndServe() }()
	log.Printf("gateway: listening on %s", *listen)
	if *metrics != "" {
		mux := http.NewServeMux()
		mux.Handle("/metrics", promhttp.Handler())
		mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, "ok") })
		mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
			one, cancel := context.WithTimeout(r.Context(), time.Second)
			defer cancel()
			if !g.Ready(one) {
				http.Error(w, "not ready", http.StatusServiceUnavailable)
				return
			}
			fmt.Fprint(w, "ready")
		})
		private := &http.Server{Addr: *metrics, Handler: mux}
		defer private.Close()
		go func() { errs <- private.ListenAndServe() }()
	}
	select {
	case err = <-errs:
		if errors.Is(err, http.ErrServerClosed) {
			err = nil
		}
	case <-ctx.Done():
	}
	g.Close()
	last, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	_ = srv.Shutdown(last)
	return err
}
